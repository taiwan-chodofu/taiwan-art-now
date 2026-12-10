"""Throwaway verification for
docs/exhibition-identity-simplified-editorial-approval.md (design only).

SCRATCH ONLY. Every git repository here is a disposable bare remote + clones
created under tempfile.TemporaryDirectory(); the project's real
exhibition_identity_registry.json and manual_exhibitions.json are only ever
READ (to assert they are byte-identical before/after). Nothing here talks to
GitHub: "approval events" are plain dicts shaped like the GitHub REST API
objects a future verifier would fetch (pull request review / issue comment +
the collaborator-permission lookup), injected directly.

The approval verifier and mint wrapper below are TEST-LOCAL PROTOTYPES of the
design, not production code. They are deliberately composed from the existing
primitives -- build_add_mutate() (PR #166 `source`, create_request_id
idempotency, duplicate-review gate), transaction() (flock + .backup),
save_snapshot() (temp+fsync+replace), attempt_with_retry() (fetch+reset+rerun)
-- with exactly one test-local addition that the design document calls out as
a required production change: staging manual_exhibitions.json in the same
commit as the registry (commit_and_push() only stages one path today).
"""
import hashlib
import json
import multiprocessing
import os
import re
import subprocess
import tempfile
import threading
import unittest
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity_commit_with_retry import attempt_with_retry
from scripts.exhibition_identity_dry_run_pipeline import _new_scratch_repo, _ambiguous_push_once
from scripts.exhibition_identity_lifecycle import (
    DuplicateSourceError,
    IdempotencyConflictError,
    LikelyDuplicateRequiresReviewError,
    build_add_mutate,
    build_change_mutate,
)
from scripts.exhibition_identity_snapshot import load_snapshot, save_snapshot
from scripts.exhibition_identity_transaction import transaction
from tests.test_exhibition_identity_scratch_pilot import REAL_REGISTRY_PATH, _REAL_REGISTRY_BYTES_AT_IMPORT

REAL_MANUAL_PATH = REAL_REGISTRY_PATH.with_name("manual_exhibitions.json")
_REAL_MANUAL_BYTES_AT_IMPORT = REAL_MANUAL_PATH.read_bytes()

GIT_ID = ["-c", "user.name=scratch", "-c", "user.email=scratch@example.invalid"]
TOKEN_PREFIX = "IDENTITY-CREATE-APPROVE"
TOKEN_RE = re.compile(
    r"^IDENTITY-CREATE-APPROVE submission=(github_pr:[1-9][0-9]*) commit=([0-9a-f]{40}) "
    r"sha256=([0-9a-f]{64})( confirm-not-duplicate=yes)?$"
)
POLICY = {"approvers": frozenset({"owner-login"}), "write_permissions": frozenset({"admin", "maintain", "write"})}


# ---------------------------------------------------------------- errors
class ApprovalRejected(ValueError):
    pass


class MissingApproval(ApprovalRejected):
    pass


class UnauthorizedApprover(ApprovalRejected):
    pass


class StaleApproval(ApprovalRejected):
    pass


class PayloadMismatch(ApprovalRejected):
    pass


class AmbiguousApproval(ApprovalRejected):
    pass


class ReplayedApproval(ApprovalRejected):
    pass


class EditedApproval(ApprovalRejected):
    pass


# ---------------------------------------------------------------- helpers
def canonical_digest(submission):
    """sha256 over submission_id + payload + source, so a digest can never be
    reused for a different submission ID."""
    body = {k: submission[k] for k in ("submission_id", "payload", "source")}
    return hashlib.sha256(
        json.dumps(body, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")
    ).hexdigest()


def atomic_write_json(path, data):
    """Same temp+fsync+os.replace pattern as save_snapshot(), for the toy
    manual_exhibitions.json (which is not a schema_version snapshot)."""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".manual-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, ensure_ascii=False, sort_keys=True))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def git(cwd, *args, check=True):
    return subprocess.run(["git", *args], cwd=cwd, check=check, capture_output=True, text=True)


def runner(cwd):
    def _run(args, check=False):
        return subprocess.run(args, cwd=cwd, check=check, capture_output=True, text=True)
    return _run


def stage_manual_too(inner_run, manual_path):
    """THE ONE TEST-LOCAL ADDITION: whenever commit_and_push() stages the
    registry, also stage manual_exhibitions.json, so both land in the same
    commit. attempt_with_retry() itself is unchanged; its `git reset --hard
    @{u}` on retry reverts BOTH files and the mutate re-derives both."""
    def wrapped(args, check=False):
        result = inner_run(args, check=check)
        if args[:2] == ["git", "add"]:
            inner_run(["git", "add", str(manual_path)], check=True)
        return result
    return wrapped


def project_manual(manual_path, records):
    """Publication rows for editorially-approved records are a deterministic
    projection of the registry: append a row for every approved record not yet
    present by exhibition_id. Legacy rows (no exhibition_id) are untouched."""
    rows = json.loads(Path(manual_path).read_text(encoding="utf-8"))
    present = {r.get("exhibition_id") for r in rows if r.get("exhibition_id")}
    changed = False
    for rec in records:
        if rec.get("editorial_approval") and rec["exhibition_id"] not in present:
            row = {k: rec[k] for k in ("museum", "title_zh", "dates") if k in rec}
            row["exhibition_id"] = rec["exhibition_id"]
            rows.append(row)
            changed = True
    if changed:
        atomic_write_json(manual_path, rows)


def _parse_time(value):
    return datetime.fromisoformat(value)


# ------------------------------------------------- prototype verifier
def submission_files_in_pr(repo, base_commit, head_commit):
    out = git(repo, "diff", "--name-only", "--diff-filter=AMR", base_commit, head_commit, "--", "submissions/").stdout
    return [line for line in out.splitlines() if line.strip()]


def load_pr_submission(repo, pr_number, base_commit, head_commit):
    files = submission_files_in_pr(repo, base_commit, head_commit)
    if len(files) != 1:
        raise AmbiguousApproval(f"PR must add/modify exactly one submission file, found {files!r}")
    submission = json.loads(git(repo, "show", f"{head_commit}:{files[0]}").stdout)
    if submission.get("submission_id") != f"github_pr:{pr_number}":
        raise AmbiguousApproval("submission_id inside the file does not name this PR")
    return submission


def verify_editorial_approval(events, submission, *, head_commit, head_commit_time, pr_number, policy=POLICY):
    """Returns the single accepted approval, or raises a specific
    ApprovalRejected subclass. Invalid/stale tokens are ignored when a later
    valid one exists (that is how a fresh approval supersedes a stale one);
    if no valid token exists, the most recent token's failure is raised."""
    sid = submission["submission_id"]
    digest = canonical_digest(submission)
    tokens = []
    for event in events:
        lines = [l.strip() for l in (event.get("body") or "").splitlines() if l.strip().startswith(TOKEN_PREFIX)]
        if not lines:
            continue
        if len(lines) > 1:
            raise AmbiguousApproval(f"event {event['event_id']} contains more than one approval token")
        m = TOKEN_RE.fullmatch(lines[0])
        if not m:
            raise AmbiguousApproval(f"event {event['event_id']} has a malformed approval token")
        if m.group(1) != sid:
            raise AmbiguousApproval(f"event {event['event_id']} approves {m.group(1)}, not {sid}")
        tokens.append((event, m))
    if not tokens:
        raise MissingApproval(f"no approval token for {sid}")

    valid, failures = [], []
    for event, m in tokens:
        try:
            if event.get("pr_number") != pr_number:
                raise ReplayedApproval("approval event belongs to a different PR")
            if event.get("performed_via_github_app") is not None:
                raise UnauthorizedApprover("approval posted via a GitHub App, not a user session")
            if event["actor_login"] not in policy["approvers"]:
                raise UnauthorizedApprover(f"{event['actor_login']} is not a designated approver")
            if event.get("actor_permission") not in policy["write_permissions"]:
                raise UnauthorizedApprover(f"{event['actor_login']} lacks write access")
            if event["updated_at"] != event["created_at"]:
                raise EditedApproval("approval text was edited after posting")
            if event["kind"] == "pull_request_review" and event.get("commit_id") != m.group(2):
                raise AmbiguousApproval("review commit_id and token commit disagree")
            if m.group(2) != head_commit:
                raise StaleApproval("approval names a commit that is not the current PR head")
            if m.group(3) != digest:
                raise PayloadMismatch("approval digest does not match the submission at that commit")
            if _parse_time(event["created_at"]) <= _parse_time(head_commit_time):
                raise StaleApproval("approval predates the commit it names (act separation)")
        except ApprovalRejected as exc:
            failures.append((event["created_at"], exc))
            continue
        valid.append({
            "event_id": event["event_id"],
            "actor_login": event["actor_login"],
            "commit": m.group(2),
            "payload_sha256": m.group(3),
            "confirm_not_duplicate": bool(m.group(4)),
            "created_at": event["created_at"],
        })
    if valid:
        return min(valid, key=lambda v: v["created_at"])
    raise max(failures, key=lambda f: f[0])[1]


def build_editorial_mint_mutate(submission, approval, manual_path, captured):
    sid = submission["submission_id"]
    digest = canonical_digest(submission)
    inner = build_add_mutate(
        deepcopy(submission["payload"]), captured,
        create_request_id="editorial:" + sid, authorize_create=True,
        source=submission["source"], duplicate_review_confirmed=approval["confirm_not_duplicate"],
    )
    stamp = {
        "submission_id": sid, "approval_event_id": approval["event_id"],
        "approver_login": approval["actor_login"], "approved_commit": approval["commit"],
        "payload_sha256": digest,
    }

    def mutate(records):
        for r in records:
            ea = r.get("editorial_approval")
            if ea and ea["approval_event_id"] == approval["event_id"] and ea["submission_id"] != sid:
                raise ReplayedApproval("approval event already consumed by another submission")
        before = {r["exhibition_id"] for r in records}
        out = inner(records)
        rec = captured["record"]
        if rec["exhibition_id"] in before:
            ea = rec.get("editorial_approval") or {}
            if ea.get("submission_id") != sid or ea.get("payload_sha256") != digest:
                raise IdempotencyConflictError("existing record for this submission has a different approved payload")
        else:
            out[-1]["editorial_approval"] = stamp
            captured["record"] = deepcopy(out[-1])
        project_manual(manual_path, out)
        return out
    return mutate


# ------------------------------------------------- scratch environment
class Scratch:
    """bare remote + minter clone (via the existing _new_scratch_repo) +
    a submitter clone that opens 'PR' branches."""

    def __init__(self, d):
        self.d = Path(d)
        self.registry, self._run, self.bare, self.work = _new_scratch_repo(self.d)
        self.manual = self.work / "manual_exhibitions.json"
        seeded, rejected = bootstrap([
            {"museum": "m1", "title_zh": "既存A", "dates": "2026.01.01 - 2026.02.01"},
            {"museum": "m2", "title_zh": "既存B", "dates": "2026.03.01 - 2026.04.01"},
        ])
        assert not rejected
        save_snapshot(self.registry, seeded)
        atomic_write_json(self.manual, [
            {"museum": "m1", "title_zh": "既存A", "dates": "2026.01.01 - 2026.02.01"},
            {"museum": "m2", "title_zh": "既存B", "dates": "2026.03.01 - 2026.04.01"},
            {"museum": "m3", "title_zh": "未登録の手動行", "dates": "2026.05.01 - 2026.06.01"},
        ])
        git(self.work, "add", "registry.json", "manual_exhibitions.json")
        git(self.work, *GIT_ID, "commit", "-m", "seed")
        git(self.work, "push")
        self.seed_records = {r["exhibition_id"]: r for r in load_snapshot(self.registry)}
        self.submitter = self.d / "submitter"
        git(self.d, "clone", str(self.bare), str(self.submitter))

    def clone(self, name):
        path = self.d / name
        git(self.d, "clone", str(self.bare), str(path))
        return path

    def open_pr(self, pr_number, payload, source, *, extra_file=False):
        git(self.submitter, "fetch")
        git(self.submitter, "checkout", "-B", f"pr-{pr_number}", "origin/main")
        base = git(self.submitter, "rev-parse", "HEAD").stdout.strip()
        return base, self._commit_submission(pr_number, payload, source, extra_file=extra_file)

    def amend_pr(self, pr_number, payload, source):
        return self._commit_submission(pr_number, payload, source)

    def _commit_submission(self, pr_number, payload, source, *, extra_file=False):
        sub_dir = self.submitter / "submissions" / "pending"
        sub_dir.mkdir(parents=True, exist_ok=True)
        submission = {"submission_id": f"github_pr:{pr_number}", "payload": payload, "source": source}
        (sub_dir / f"github_pr-{pr_number}.json").write_text(json.dumps(submission, ensure_ascii=False), encoding="utf-8")
        if extra_file:
            (sub_dir / f"github_pr-{pr_number}-b.json").write_text(json.dumps(submission, ensure_ascii=False), encoding="utf-8")
        git(self.submitter, "add", "submissions")
        git(self.submitter, *GIT_ID, "commit", "-m", f"submission {pr_number}")
        git(self.submitter, "push", "-f", "origin", f"pr-{pr_number}")
        return git(self.submitter, "rev-parse", "HEAD").stdout.strip()

    def commit_time(self, commit):
        git(self.work, "fetch")
        return git(self.work, "log", "-1", "--format=%cI", commit).stdout.strip()

    def remote_state(self, ref="main"):
        """Registry + manual at a remote ref, read from a FRESH clone."""
        fresh = self.d / f"fresh-{os.urandom(4).hex()}"
        git(self.d, "clone", "-q", "-b", ref, str(self.bare), str(fresh))
        return load_snapshot(fresh / "registry.json"), json.loads((fresh / "manual_exhibitions.json").read_text(encoding="utf-8"))

    def remote_commits(self):
        return git(self.bare, "rev-list", "main").stdout.split()

    def state_at(self, commit):
        reg = json.loads(git(self.bare, "show", f"{commit}:registry.json").stdout)["exhibitions"]
        shown = git(self.bare, "show", f"{commit}:manual_exhibitions.json", check=False)
        manual = json.loads(shown.stdout) if shown.returncode == 0 else []  # initial empty-registry seed commit
        return reg, manual


def approval_event(scratch, pr_number, head_commit, submission, *, event_id, actor="owner-login",
                   permission="admin", kind="issue_comment", minutes_after=1, edited=False,
                   commit_override=None, digest_override=None, sid_override=None, app=None,
                   event_pr=None, confirm_not_duplicate=False, review_commit=None):
    created = _parse_time(scratch.commit_time(head_commit)) + timedelta(minutes=minutes_after)
    token = (f"{TOKEN_PREFIX} submission={sid_override or submission['submission_id']} "
             f"commit={commit_override or head_commit} sha256={digest_override or canonical_digest(submission)}")
    if confirm_not_duplicate:
        token += " confirm-not-duplicate=yes"
    return {
        "event_id": event_id, "kind": kind, "pr_number": event_pr or pr_number,
        "actor_login": actor, "actor_permission": permission, "performed_via_github_app": app,
        "commit_id": review_commit or head_commit if kind == "pull_request_review" else None,
        "body": "Looks right.\n" + token,
        "created_at": created.isoformat(),
        "updated_at": (created + timedelta(minutes=5)).isoformat() if edited else created.isoformat(),
    }


def mint(scratch, clone_path, pr_number, base, head, events, *, run_wrap=None, max_attempts=3):
    """Full prototype pipeline in one clone: fetch, load the single PR
    submission at the exact head commit, verify approval, then
    attempt_with_retry() a mint that lands registry+manual in one commit."""
    clone_path = Path(clone_path)
    git(clone_path, "fetch")
    submission = load_pr_submission(clone_path, pr_number, base, head)
    head_time = git(clone_path, "log", "-1", "--format=%cI", head).stdout.strip()
    approval = verify_editorial_approval(events, submission, head_commit=head, head_commit_time=head_time,
                                         pr_number=pr_number)
    captured = {}
    run = stage_manual_too(runner(clone_path), clone_path / "manual_exhibitions.json")
    if run_wrap:
        run = run_wrap(run)
    result = attempt_with_retry(
        clone_path / "registry.json",
        build_editorial_mint_mutate(submission, approval, clone_path / "manual_exhibitions.json", captured),
        f"identity: create for {submission['submission_id']} (approval {approval['event_id']})",
        run=run, max_attempts=max_attempts,
    )
    return captured["record"], result


SRC = {"kind": "github_issue", "reference": "900"}
PAYLOAD_X = {"museum": "m9", "title_zh": "新展X", "dates": "2027.01.01 - 2027.02.01"}
PAYLOAD_Y = {"museum": "m8", "title_zh": "新展Y", "dates": "2027.03.01 - 2027.04.01"}


class _Guard(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.s = Scratch(self._tmp.name)

    def tearDown(self):
        self.assertEqual(REAL_REGISTRY_PATH.read_bytes(), _REAL_REGISTRY_BYTES_AT_IMPORT)
        self.assertEqual(REAL_MANUAL_PATH.read_bytes(), _REAL_MANUAL_BYTES_AT_IMPORT)

    def submission(self, pr, payload, source=SRC):
        return {"submission_id": f"github_pr:{pr}", "payload": payload, "source": source}

    def assert_invariant_every_commit(self):
        for commit in self.s.remote_commits():
            reg, manual = self.s.state_at(commit)
            approved = {r["exhibition_id"] for r in reg if r.get("editorial_approval")}
            published = {r["exhibition_id"] for r in manual if r.get("exhibition_id")}
            self.assertEqual(approved, published, f"split-brain at remote commit {commit[:10]}")


# =============================== P2 + rejection matrix
class ApprovalVerificationTests(_Guard):
    def _pr(self, pr=42, payload=PAYLOAD_X):
        base, head = self.s.open_pr(pr, payload, SRC)
        return base, head, self.submission(pr, payload)

    def _registry_bytes(self, clone):
        return (Path(clone) / "registry.json").read_bytes()

    def assert_rejected_with_zero_identity_action(self, exc_type, events, base, head, pr=42):
        minter = self.s.clone("minter-" + os.urandom(4).hex())
        before_remote = self.s.remote_commits()
        before_bytes = self._registry_bytes(minter)
        with self.assertRaises(exc_type):
            mint(self.s, minter, pr, base, head, events)
        self.assertEqual(self.s.remote_commits(), before_remote, "nothing may be pushed on rejection")
        self.assertEqual(self._registry_bytes(minter), before_bytes)
        self.assertFalse((minter / "registry.json.backup").exists(), "transaction() must not even start")

    def test_missing_approval_rejected(self):
        base, head, sub = self._pr()
        self.assert_rejected_with_zero_identity_action(MissingApproval, [], base, head)

    def test_non_token_comment_is_not_approval(self):
        base, head, sub = self._pr()
        ev = approval_event(self.s, 42, head, sub, event_id="c1")
        ev["body"] = "LGTM, approved!"
        self.assert_rejected_with_zero_identity_action(MissingApproval, [ev], base, head)

    def test_stale_approval_after_payload_change_rejected_then_fresh_approval_accepted(self):
        base, c1, sub1 = self._pr()
        stale = approval_event(self.s, 42, c1, sub1, event_id="c1")
        changed = dict(PAYLOAD_X, title_zh="新展X（改）")
        c2 = self.s.amend_pr(42, changed, SRC)
        sub2 = self.submission(42, changed)
        self.assertNotEqual(c1, c2)
        self.assert_rejected_with_zero_identity_action(StaleApproval, [stale], base, c2)
        fresh = approval_event(self.s, 42, c2, sub2, event_id="c2", minutes_after=2)
        rec, _ = mint(self.s, self.s.clone("minter2"), 42, base, c2, [stale, fresh])
        self.assertEqual(rec["title_zh"], "新展X（改）")
        self.assertEqual(rec["editorial_approval"]["approval_event_id"], "c2")
        self.assertEqual(rec["editorial_approval"]["approved_commit"], c2)

    def test_changed_payload_digest_mismatch_rejected(self):
        base, head, sub = self._pr()
        ev = approval_event(self.s, 42, head, sub, event_id="c1", digest_override="0" * 64)
        self.assert_rejected_with_zero_identity_action(PayloadMismatch, [ev], base, head)

    def test_ambiguous_two_submission_files_rejected(self):
        base, head = self.s.open_pr(43, PAYLOAD_X, SRC, extra_file=True)
        ev = approval_event(self.s, 43, head, self.submission(43, PAYLOAD_X), event_id="c1")
        self.assert_rejected_with_zero_identity_action(AmbiguousApproval, [ev], base, head, pr=43)

    def test_ambiguous_token_for_other_submission_rejected(self):
        base, head, sub = self._pr()
        ev = approval_event(self.s, 42, head, sub, event_id="c1", sid_override="github_pr:41")
        self.assert_rejected_with_zero_identity_action(AmbiguousApproval, [ev], base, head)

    def test_ambiguous_two_tokens_in_one_event_rejected(self):
        base, head, sub = self._pr()
        ev = approval_event(self.s, 42, head, sub, event_id="c1")
        ev["body"] += "\n" + ev["body"].splitlines()[-1]
        self.assert_rejected_with_zero_identity_action(AmbiguousApproval, [ev], base, head)

    def test_replayed_approval_from_another_pr_rejected(self):
        base, head, sub = self._pr()
        ev = approval_event(self.s, 42, head, sub, event_id="c1", event_pr=41)
        self.assert_rejected_with_zero_identity_action(ReplayedApproval, [ev], base, head)

    def test_replayed_approval_event_already_consumed_rejected_under_lock(self):
        base, head, sub = self._pr()
        ev = approval_event(self.s, 42, head, sub, event_id="c-shared")
        mint(self.s, self.s.clone("first"), 42, base, head, [ev])
        base2, head2, sub2 = self._pr(pr=44, payload=PAYLOAD_Y)
        forged = approval_event(self.s, 44, head2, sub2, event_id="c-shared")
        self.assert_rejected_with_zero_identity_action(ReplayedApproval, [forged], base2, head2, pr=44)

    def test_unauthorized_actor_rejected(self):
        base, head, sub = self._pr()
        for kwargs in ({"actor": "stranger"}, {"permission": "read"}, {"app": {"slug": "some-connector"}}):
            ev = approval_event(self.s, 42, head, sub, event_id="c1", **kwargs)
            self.assert_rejected_with_zero_identity_action(UnauthorizedApprover, [ev], base, head)

    def test_edited_approval_rejected(self):
        base, head, sub = self._pr()
        ev = approval_event(self.s, 42, head, sub, event_id="c1", edited=True)
        self.assert_rejected_with_zero_identity_action(EditedApproval, [ev], base, head)

    def test_approval_predating_commit_rejected(self):
        base, head, sub = self._pr()
        ev = approval_event(self.s, 42, head, sub, event_id="c1", minutes_after=-10)
        self.assert_rejected_with_zero_identity_action(StaleApproval, [ev], base, head)

    def test_review_commit_id_disagreeing_with_token_rejected(self):
        base, head, sub = self._pr()
        ev = approval_event(self.s, 42, head, sub, event_id="r1", kind="pull_request_review",
                            review_commit=base)
        self.assert_rejected_with_zero_identity_action(AmbiguousApproval, [ev], base, head)

    def test_valid_approval_mints_and_records_binding(self):
        base, head, sub = self._pr()
        ev = approval_event(self.s, 42, head, sub, event_id="r1", kind="pull_request_review")
        rec, result = mint(self.s, self.s.clone("minter"), 42, base, head, [ev])
        self.assertEqual(result["status"], "pushed")
        self.assertEqual(rec["create_request_id"], "editorial:github_pr:42")
        self.assertEqual(rec["source"], SRC)
        self.assertEqual(rec["editorial_approval"], {
            "submission_id": "github_pr:42", "approval_event_id": "r1", "approver_login": "owner-login",
            "approved_commit": head, "payload_sha256": canonical_digest(sub)})


# =============================== P1 double-mint prevention
class DoubleMintPreventionTests(_Guard):
    def _approved(self, pr=42, payload=PAYLOAD_X, event_id="c1"):
        base, head = self.s.open_pr(pr, payload, SRC)
        sub = {"submission_id": f"github_pr:{pr}", "payload": payload, "source": SRC}
        return base, head, [approval_event(self.s, pr, head, sub, event_id=event_id)]

    def _count_for(self, records, sid):
        return [r for r in records if (r.get("editorial_approval") or {}).get("submission_id") == sid]

    def test_same_submission_minted_twice_sequentially_yields_one_id(self):
        base, head, evs = self._approved()
        r1, _ = mint(self.s, self.s.clone("a"), 42, base, head, evs)
        r2, res2 = mint(self.s, self.s.clone("b"), 42, base, head, evs)
        self.assertEqual(r1["exhibition_id"], r2["exhibition_id"])
        self.assertEqual(res2["status"], "no_changes")
        reg, _ = self.s.remote_state()
        self.assertEqual(len(self._count_for(reg, "github_pr:42")), 1)

    def test_second_valid_approval_for_same_submission_does_not_mint_again(self):
        base, head, evs = self._approved()
        r1, _ = mint(self.s, self.s.clone("a"), 42, base, head, evs)
        sub = {"submission_id": "github_pr:42", "payload": PAYLOAD_X, "source": SRC}
        later = [approval_event(self.s, 42, head, sub, event_id="c-later", minutes_after=9)]
        r2, _ = mint(self.s, self.s.clone("b"), 42, base, head, later)
        self.assertEqual(r1["exhibition_id"], r2["exhibition_id"])
        self.assertEqual(r2["editorial_approval"]["approval_event_id"], "c1", "original binding kept")
        reg, _ = self.s.remote_state()
        self.assertEqual(len(self._count_for(reg, "github_pr:42")), 1)

    def test_ambiguous_push_retry_yields_one_id(self):
        base, head, evs = self._approved()
        rec, result = mint(self.s, self.s.clone("a"), 42, base, head, evs, run_wrap=_ambiguous_push_once)
        self.assertGreater(result["attempts"], 1)
        reg, manual = self.s.remote_state()
        self.assertEqual([r["exhibition_id"] for r in self._count_for(reg, "github_pr:42")], [rec["exhibition_id"]])
        self.assertEqual(sum(1 for m in manual if m.get("exhibition_id") == rec["exhibition_id"]), 1)

    def test_stale_clone_race_same_submission_yields_one_id(self):
        base, head, evs = self._approved()
        a, b = self.s.clone("a"), self.s.clone("b")
        ra, res_a = mint(self.s, a, 42, base, head, evs)
        rb, res_b = mint(self.s, b, 42, base, head, evs)
        self.assertEqual(res_a["attempts"], 1)
        self.assertGreater(res_b["attempts"], 1, "b's first push must really be rejected")
        self.assertEqual(ra["exhibition_id"], rb["exhibition_id"])
        reg, _ = self.s.remote_state()
        self.assertEqual(len(self._count_for(reg, "github_pr:42")), 1)

    def test_threaded_race_two_clones_same_submission_yields_one_id(self):
        base, head, evs = self._approved()
        clones = [self.s.clone(f"t{i}") for i in range(3)]
        results, errors = [], []

        def worker(c):
            try:
                results.append(mint(self.s, c, 42, base, head, evs, max_attempts=6)[0]["exhibition_id"])
            except Exception as e:  # recorded and asserted below
                errors.append(e)
        threads = [threading.Thread(target=worker, args=(c,)) for c in clones]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(set(results)), 1)
        reg, _ = self.s.remote_state()
        self.assertEqual(len(self._count_for(reg, "github_pr:42")), 1)

    def test_same_payload_resubmitted_under_new_pr_cannot_mint_again(self):
        base, head, evs = self._approved()
        mint(self.s, self.s.clone("a"), 42, base, head, evs)
        base2, head2, evs2 = self._approved(pr=45, event_id="c45")
        with self.assertRaises((LikelyDuplicateRequiresReviewError, DuplicateSourceError)):
            mint(self.s, self.s.clone("b"), 45, base2, head2, evs2)
        reg, _ = self.s.remote_state()
        self.assertEqual(len([r for r in reg if r.get("title_zh") == "新展X"]), 1)


# =============================== P3 concurrent updates
class ConcurrentUpdateTests(_Guard):
    def test_mint_edit_mint_race_across_clones_preserves_all_ids(self):
        b0, hx = self.s.open_pr(42, PAYLOAD_X, SRC)
        evx = [approval_event(self.s, 42, hx, {"submission_id": "github_pr:42", "payload": PAYLOAD_X, "source": SRC}, event_id="cx")]
        b1, hy = self.s.open_pr(43, PAYLOAD_Y, SRC | {"reference": "901"})
        suby = {"submission_id": "github_pr:43", "payload": PAYLOAD_Y, "source": SRC | {"reference": "901"}}
        evy = [approval_event(self.s, 43, hy, suby, event_id="cy")]
        a, b, c = self.s.clone("a"), self.s.clone("b"), self.s.clone("c")  # all stale vs. each other
        seed_a_id = next(i for i, r in self.s.seed_records.items() if r["title_zh"] == "既存A")

        rx, _ = mint(self.s, a, 42, b0, hx, evx)
        edit_result = attempt_with_retry(
            b / "registry.json", build_change_mutate(seed_a_id, {"title_zh": "既存A（訂正）"}),
            "edit A", run=stage_manual_too(runner(b), b / "manual_exhibitions.json"))
        ry, ry_res = mint(self.s, c, 43, b1, hy, evy)
        self.assertGreater(edit_result["attempts"], 1)
        self.assertGreater(ry_res["attempts"], 1)

        reg, manual = self.s.remote_state()
        by_id = {r["exhibition_id"]: r for r in reg}
        self.assertEqual(set(by_id), set(self.s.seed_records) | {rx["exhibition_id"], ry["exhibition_id"]})
        self.assertEqual(by_id[seed_a_id]["title_zh"], "既存A（訂正）")
        for sid, seed in self.s.seed_records.items():
            if sid != seed_a_id:
                self.assertEqual(by_id[sid], seed, "untouched seed record must be byte-for-byte unchanged")
        self.assertEqual(by_id[rx["exhibition_id"]], rx)
        self.assertEqual(by_id[ry["exhibition_id"]], ry)
        self.assertEqual(len([m for m in manual if "exhibition_id" not in m]), 3, "legacy rows untouched")
        self.assert_invariant_every_commit()

    def test_threads_in_one_checkout_serialize_through_flock(self):
        subs = []
        for i in range(6):
            payload = {"museum": f"t{i}", "title_zh": f"並行{i}", "dates": "2027.05.01 - 2027.06.01"}
            subs.append(({"submission_id": f"github_pr:{100+i}", "payload": payload,
                          "source": {"kind": "github_issue", "reference": str(700 + i)}},
                         {"event_id": f"e{i}", "actor_login": "owner-login", "commit": "0" * 40,
                          "confirm_not_duplicate": False}))
        seed_a_id = next(iter(self.s.seed_records))
        errors = []

        def worker(fn):
            try:
                fn()
            except Exception as e:
                errors.append(e)
        jobs = [lambda s=s, a=a: transaction(self.s.registry, build_editorial_mint_mutate(s, a, self.s.manual, {}))
                for s, a in subs]
        jobs.append(lambda: transaction(self.s.registry, build_change_mutate(seed_a_id, {"title_zh": "並行編集"})))
        threads = [threading.Thread(target=worker, args=(j,)) for j in jobs]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        final = load_snapshot(self.s.registry)
        self.assertEqual(len(final), 2 + 6)
        self.assertTrue(set(self.s.seed_records) <= {r["exhibition_id"] for r in final})
        manual = json.loads(self.s.manual.read_text(encoding="utf-8"))
        self.assertEqual({r["exhibition_id"] for r in final if r.get("editorial_approval")},
                         {m["exhibition_id"] for m in manual if m.get("exhibition_id")})


# =============================== P4 single atomic commit
class AtomicCommitTests(_Guard):
    def test_mint_commit_contains_registry_and_manual_together(self):
        base, head = self.s.open_pr(42, PAYLOAD_X, SRC)
        evs = [approval_event(self.s, 42, head, {"submission_id": "github_pr:42", "payload": PAYLOAD_X, "source": SRC}, event_id="c1")]
        rec, _ = mint(self.s, self.s.clone("a"), 42, base, head, evs, run_wrap=_ambiguous_push_once)
        tip = self.s.remote_commits()[0]
        files = git(self.s.bare, "show", "--name-only", "--format=", tip).stdout.split()
        self.assertEqual(sorted(files), ["manual_exhibitions.json", "registry.json"])
        reg, manual = self.s.state_at(tip)
        self.assertIn(rec["exhibition_id"], {r["exhibition_id"] for r in reg})
        self.assertIn(rec["exhibition_id"], {m.get("exhibition_id") for m in manual})
        self.assert_invariant_every_commit()

    def test_negative_control_stock_commit_and_push_splits_the_two_files(self):
        """Without the second-path staging, the EXISTING commit_and_push()
        commits only registry.json: the remote ends up with an approved ID
        that has no publication row. This is why the design requires that
        change before any real wiring."""
        base, head = self.s.open_pr(42, PAYLOAD_X, SRC)
        sub = {"submission_id": "github_pr:42", "payload": PAYLOAD_X, "source": SRC}
        a = self.s.clone("a")
        git(a, "fetch")
        approval = verify_editorial_approval(
            [approval_event(self.s, 42, head, sub, event_id="c1")], sub, head_commit=head,
            head_commit_time=git(a, "log", "-1", "--format=%cI", head).stdout.strip(), pr_number=42)
        attempt_with_retry(a / "registry.json", build_editorial_mint_mutate(sub, approval, a / "manual_exhibitions.json", {}),
                           "mint without manual staging", run=runner(a))
        tip = self.s.remote_commits()[0]
        self.assertEqual(git(self.s.bare, "show", "--name-only", "--format=", tip).stdout.split(), ["registry.json"])
        reg, manual = self.s.state_at(tip)
        approved = {r["exhibition_id"] for r in reg if r.get("editorial_approval")}
        published = {m["exhibition_id"] for m in manual if m.get("exhibition_id")}
        self.assertTrue(approved and not published, "confirmed split-brain with the unmodified primitive")


# =============================== P5 crash and recover
def _crash_child(clone, pr, base, head, events, point, registry_path):
    real_replace = os.replace

    def replace_then_maybe_die(src, dst):
        if point == "before_registry_replace" and Path(dst) == Path(registry_path):
            os._exit(137)
        return real_replace(src, dst)

    def wrap(run):
        def wrapped(args, check=False):
            if point == "before_commit" and "commit" in args:
                os._exit(137)
            result = run(args, check=check)
            if point == "after_push_landed" and args[:2] == ["git", "push"]:
                os._exit(137)
            return result
        return wrapped
    with patch("os.replace", side_effect=replace_then_maybe_die):
        mint(None, clone, pr, base, head, events, run_wrap=wrap)
    os._exit(0)


class CrashRecoveryTests(_Guard):
    def _crash_and_recover(self, point):
        b0, h0 = self.s.open_pr(41, PAYLOAD_Y, SRC | {"reference": "899"})
        sub0 = {"submission_id": "github_pr:41", "payload": PAYLOAD_Y, "source": SRC | {"reference": "899"}}
        prior, _ = mint(self.s, self.s.clone("prior"), 41, b0, h0, [approval_event(self.s, 41, h0, sub0, event_id="c0")])
        issued_before, _ = self.s.remote_state()
        issued_before = {r["exhibition_id"]: r for r in issued_before}

        base, head = self.s.open_pr(42, PAYLOAD_X, SRC)
        sub = {"submission_id": "github_pr:42", "payload": PAYLOAD_X, "source": SRC}
        evs = [approval_event(self.s, 42, head, sub, event_id="c1")]
        victim = self.s.clone("victim")
        ctx = multiprocessing.get_context("fork")
        p = ctx.Process(target=_crash_child, args=(victim, 42, base, head, evs, point, victim / "registry.json"))
        p.start()
        p.join(120)
        self.assertEqual(p.exitcode, 137, "child must have been killed at the injection point")

        landed_reg, _ = self.s.remote_state()
        landed = [r for r in landed_reg if (r.get("editorial_approval") or {}).get("submission_id") == "github_pr:42"]

        # Recovery procedure (scratch clone only): discard local attempt, re-sync, re-run.
        git(victim, "fetch")
        git(victim, "reset", "--hard", "@{u}")
        rec, _ = mint(self.s, victim, 42, base, head, evs)

        final, manual = self.s.remote_state()
        by_id = {r["exhibition_id"]: r for r in final}
        for i, r in issued_before.items():
            self.assertEqual(by_id.get(i), r, f"previously issued ID {i} lost or altered after recovery")
        mine = [r for r in final if (r.get("editorial_approval") or {}).get("submission_id") == "github_pr:42"]
        self.assertEqual(len(mine), 1)
        if landed:
            self.assertEqual(mine[0]["exhibition_id"], landed[0]["exhibition_id"],
                             "recovery must re-use the ID that already landed, not mint a new one")
        self.assertIn(prior["exhibition_id"], by_id)
        self.assert_invariant_every_commit()
        return landed

    def test_crash_after_manual_write_before_registry_replace(self):
        self.assertEqual(self._crash_and_recover("before_registry_replace"), [])

    def test_crash_after_both_files_written_before_commit(self):
        self.assertEqual(self._crash_and_recover("before_commit"), [])

    def test_crash_after_push_landed_before_caller_observed_it(self):
        self.assertEqual(len(self._crash_and_recover("after_push_landed")), 1)

    def test_working_clone_total_loss_recovers_every_id_from_remote(self):
        base, head = self.s.open_pr(42, PAYLOAD_X, SRC)
        sub = {"submission_id": "github_pr:42", "payload": PAYLOAD_X, "source": SRC}
        a = self.s.clone("a")
        rec, _ = mint(self.s, a, 42, base, head, [approval_event(self.s, 42, head, sub, event_id="c1")])
        expected = {r["exhibition_id"] for r in load_snapshot(a / "registry.json")}
        subprocess.run(["rm", "-rf", str(a)], check=True)
        reg, _ = self.s.remote_state()
        self.assertEqual({r["exhibition_id"] for r in reg}, expected)


# =============================== .backup limitation (characterization)
class BackupLimitationTests(_Guard):
    def test_backup_is_local_untracked_single_generation_same_filesystem(self):
        reg = self.s.registry
        backup = reg.with_name(reg.name + ".backup")
        original = load_snapshot(reg)
        transaction(reg, lambda rows: rows + bootstrap([{"museum": "b", "title_zh": "一"}])[0])
        after_first = load_snapshot(reg)
        transaction(reg, lambda rows: rows + bootstrap([{"museum": "b", "title_zh": "二"}])[0])
        self.assertEqual(load_snapshot(backup), after_first, "backup holds only the previous generation")
        self.assertNotEqual(load_snapshot(backup), original, "the original state is no longer in .backup")
        self.assertEqual(os.stat(backup).st_dev, os.stat(reg).st_dev, "same filesystem as the primary")
        self.assertEqual(backup.parent, reg.parent)
        git(self.s.work, "add", "registry.json")
        git(self.s.work, *GIT_ID, "commit", "-m", "two more")
        git(self.s.work, "push")
        tree = git(self.s.bare, "ls-tree", "--name-only", "main").stdout.split()
        self.assertNotIn("registry.json.backup", tree, ".backup never reaches the remote via commit_and_push")
        self.assertIn("registry.json.backup", git(self.s.work, "status", "--porcelain").stdout,
                      ".backup is an untracked local file")


# =============================== known gaps / stripped-ID (characterization)
class KnownGapAndStrippedIdTests(_Guard):
    def _mint_x(self):
        base, head = self.s.open_pr(42, PAYLOAD_X, SRC)
        sub = {"submission_id": "github_pr:42", "payload": PAYLOAD_X, "source": SRC}
        return mint(self.s, self.s.clone("a"), 42, base, head, [approval_event(self.s, 42, head, sub, event_id="c1")])[0]

    def test_editorial_approval_is_NOT_yet_immutable_under_update_record_KNOWN_GAP(self):
        rec = self._mint_x()
        a = self.s.d / "a"
        transaction(a / "registry.json", build_change_mutate(rec["exhibition_id"], {"editorial_approval": {"forged": True}}))
        after = {r["exhibition_id"]: r for r in load_snapshot(a / "registry.json")}
        self.assertEqual(after[rec["exhibition_id"]]["editorial_approval"], {"forged": True},
                         "documented gap: _IMMUTABLE_PROVENANCE_FIELDS must gain editorial_approval")

    def test_stripped_id_resubmission_same_content_new_pr_blocked_without_explicit_confirmation(self):
        self._mint_x()
        source2 = {"kind": "github_issue", "reference": "950"}
        base, head = self.s.open_pr(46, PAYLOAD_X, source2)
        sub = {"submission_id": "github_pr:46", "payload": PAYLOAD_X, "source": source2}
        with self.assertRaises(LikelyDuplicateRequiresReviewError):
            mint(self.s, self.s.clone("b"), 46, base, head, [approval_event(self.s, 46, head, sub, event_id="c46")])

    def test_stripped_id_resubmission_with_wrong_human_confirmation_mints_duplicate_RESIDUAL_RISK(self):
        self._mint_x()
        source2 = {"kind": "github_issue", "reference": "951"}
        base, head = self.s.open_pr(47, PAYLOAD_X, source2)
        sub = {"submission_id": "github_pr:47", "payload": PAYLOAD_X, "source": source2}
        mint(self.s, self.s.clone("b"), 47, base, head,
             [approval_event(self.s, 47, head, sub, event_id="c47", confirm_not_duplicate=True)])
        reg, _ = self.s.remote_state()
        self.assertEqual(len([r for r in reg if r.get("title_zh") == "新展X"]), 2,
                         "a human who wrongly confirms 'not a duplicate' still causes a duplicate ID")

    def test_original_submission_replayed_returns_original_id(self):
        rec = self._mint_x()
        base = git(self.s.submitter, "merge-base", "pr-42", "origin/main").stdout.strip()
        head = git(self.s.submitter, "rev-parse", "pr-42").stdout.strip()
        sub = {"submission_id": "github_pr:42", "payload": PAYLOAD_X, "source": SRC}
        again, _ = mint(self.s, self.s.clone("c"), 42, base, head, [approval_event(self.s, 42, head, sub, event_id="c1")])
        self.assertEqual(again["exhibition_id"], rec["exhibition_id"])


# ===================================================================
# BATCH REVISION (doc section 3B): one merged PR = one reviewed batch of
# many exhibitions. Approval = GitHub's own merge record for that PR (no
# hand-typed SHA/digest); binding = the batch file blob at the merge commit.
# Only the genuinely new batch failure modes are tested here; the persistence
# properties (P1/P3/P4/P5 above) are reused unchanged by the batch mint.
# ===================================================================
BATCH_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
PENDING_DIR = "submissions/pending/"


class BatchConflict(ApprovalRejected):
    pass


def batch_sha256(batch_id, items):
    body = {"batch_id": batch_id, "items": sorted(items, key=lambda i: i["key"])}
    return hashlib.sha256(
        json.dumps(body, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")
    ).hexdigest()


def item_source(batch_id, item):
    """An item with no natural source of its own gets a per-item derived one.
    A source shared by two items would trip PR #166's DuplicateSourceError."""
    return item.get("source") or {"kind": "manual_review", "reference": f"{batch_id}/{item['key']}"}


def verify_batch_merge(repo, merge_record, pr_number, policy=POLICY):
    """merge_record is shaped like GET /repos/{o}/{r}/pulls/{n} (merged,
    merged_by, merge_commit_sha) + the merged_by collaborator permission."""
    if not merge_record.get("merged"):
        raise MissingApproval(f"PR {pr_number} is not merged")
    if merge_record.get("pr_number") != pr_number:
        raise ReplayedApproval("merge record belongs to a different PR")
    if merge_record.get("performed_via_github_app") is not None:
        raise UnauthorizedApprover("merged via a GitHub App")
    if merge_record.get("merged_by") not in policy["approvers"]:
        raise UnauthorizedApprover(f"{merge_record.get('merged_by')} is not a designated approver")
    if merge_record.get("merged_by_permission") not in policy["write_permissions"]:
        raise UnauthorizedApprover("merger lacks write access")
    mc = merge_record["merge_commit_sha"]
    if git(repo, "merge-base", "--is-ancestor", mc, "origin/main", check=False).returncode != 0:
        raise AmbiguousApproval("merge commit is not on main")
    added = [p for p in git(repo, "diff", "--name-only", "--diff-filter=A", f"{mc}^", mc, "--", PENDING_DIR).stdout.splitlines() if p]
    modified = [p for p in git(repo, "diff", "--name-only", "--diff-filter=MR", f"{mc}^", mc, "--", PENDING_DIR).stdout.splitlines() if p]
    if len(added) != 1 or modified:
        raise AmbiguousApproval(f"merge must ADD exactly one batch file and modify none: added={added} modified={modified}")
    path = added[0]
    if git(repo, "rev-parse", f"origin/main:{path}", check=False).stdout.strip() != git(repo, "rev-parse", f"{mc}:{path}").stdout.strip():
        raise StaleApproval("batch file on main differs from (or is gone since) the merged, reviewed version")
    items = json.loads(git(repo, "show", f"{mc}:{path}").stdout)["items"]
    keys = [i.get("key") for i in items]
    if not items or len(set(keys)) != len(keys) or not all(isinstance(k, str) and BATCH_KEY_RE.match(k) for k in keys):
        raise AmbiguousApproval("batch items must have unique, well-formed keys")
    batch_id = f"github_pr:{pr_number}"
    return items, {"batch_id": batch_id, "merge_commit": mc, "merged_by": merge_record["merged_by"],
                   "batch_sha256": batch_sha256(batch_id, items)}


def build_batch_mint_mutate(items, approval, manual_path, captured):
    """All-or-nothing: every item is minted in ONE mutation (one transaction,
    one commit), or the mutation raises and nothing is written."""
    bid = approval["batch_id"]
    prefix = f"editorial:{bid}/"
    want = {prefix + i["key"] for i in items}

    def mutate(records):
        have = {r["create_request_id"] for r in records if str(r.get("create_request_id", "")).startswith(prefix)}
        if have and (have != want or any(
                r["editorial_approval"]["batch_sha256"] != approval["batch_sha256"]
                for r in records if r.get("create_request_id") in have)):
            raise BatchConflict(f"{bid} is already (partly) minted with a different item set/payload")
        for r in records:
            ea = r.get("editorial_approval") or {}
            if ea.get("merge_commit") == approval["merge_commit"] and ea.get("batch_id") != bid:
                raise ReplayedApproval("this merge approval was already consumed by another batch")
        out, captured["records"] = records, []
        for item in sorted(items, key=lambda i: i["key"]):
            cap = {}
            before = len(out)
            out = build_add_mutate(
                deepcopy(item["payload"]), cap, create_request_id=prefix + item["key"], authorize_create=True,
                source=item_source(bid, item), duplicate_review_confirmed=item.get("duplicate_review_confirmed") is True,
            )(out)
            if len(out) > before:
                out[-1]["editorial_approval"] = dict(approval, submission_id=f"{bid}/{item['key']}")
                cap["record"] = deepcopy(out[-1])
            captured["records"].append(cap["record"])
        project_manual(manual_path, out)
        return out
    return mutate


def merge_record(pr, sha, **over):
    rec = {"pr_number": pr, "merged": True, "merged_by": "owner-login", "merged_by_permission": "admin",
           "performed_via_github_app": None, "merge_commit_sha": sha}
    rec.update(over)
    return rec


def mint_batch(clone, pr, record, *, max_attempts=3):
    clone = Path(clone)
    git(clone, "fetch")
    items, approval = verify_batch_merge(clone, record, pr)
    captured = {}
    result = attempt_with_retry(
        clone / "registry.json",
        build_batch_mint_mutate(items, approval, clone / "manual_exhibitions.json", captured),
        f"identity: create batch {approval['batch_id']} ({len(items)} items, merge {approval['merge_commit'][:10]})",
        run=stage_manual_too(runner(clone), clone / "manual_exhibitions.json"), max_attempts=max_attempts,
    )
    return captured["records"], result


def items_for(n, tag):
    return [{"key": f"{i:02d}", "payload": {"museum": f"{tag}-m{i}", "title_zh": f"{tag}展{i}",
                                             "dates": "2027.07.01 - 2027.08.01"}} for i in range(1, n + 1)]


class BatchTests(_Guard):
    def squash_merge_batch(self, pr, items, *, path=None):
        """Simulate: PR branch adds one batch file, owner merges (squash)."""
        sub = self.s.submitter
        git(sub, "fetch")
        git(sub, "checkout", "-B", f"pr-{pr}", "origin/main")
        f = sub / (path or f"{PENDING_DIR}batch-{pr}.json")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"items": items}, ensure_ascii=False), encoding="utf-8")
        git(sub, "add", "submissions")
        git(sub, *GIT_ID, "commit", "-m", f"batch {pr}")
        git(sub, "checkout", "-B", "main", "origin/main")
        git(sub, "merge", "--squash", f"pr-{pr}")
        git(sub, *GIT_ID, "commit", "-m", f"Squash merge PR #{pr}")
        git(sub, "push", "origin", "main")
        return git(sub, "rev-parse", "HEAD").stdout.strip()

    def assert_zero_identity_action(self, exc, clone, pr, record):
        before_remote = self.s.remote_commits()
        before = (Path(clone) / "registry.json").read_bytes()
        with self.assertRaises(exc):
            mint_batch(clone, pr, record)
        git(clone, "reset", "--hard", "@{u}")
        self.assertEqual(self.s.remote_commits(), before_remote, "nothing may be pushed")
        reg, _ = self.s.remote_state()
        self.assertFalse([r for r in reg if str(r.get("create_request_id", "")).startswith(f"editorial:github_pr:{pr}/")],
                         "no item of a rejected batch may be minted")
        return before

    def test_24_item_batch_mints_all_in_one_commit_with_distinct_per_item_ids(self):
        mc = self.squash_merge_batch(50, items_for(24, "b50"))
        recs, res = mint_batch(self.s.clone("a"), 50, merge_record(50, mc))
        self.assertEqual(res["status"], "pushed")
        self.assertEqual(len({r["exhibition_id"] for r in recs}), 24)
        self.assertEqual({r["create_request_id"] for r in recs}, {f"editorial:github_pr:50/{i:02d}" for i in range(1, 25)})
        self.assertEqual({r["editorial_approval"]["batch_sha256"] for r in recs}, {batch_sha256("github_pr:50", items_for(24, "b50"))})
        self.assertEqual({r["editorial_approval"]["merge_commit"] for r in recs}, {mc})
        tip = self.s.remote_commits()[0]
        self.assertEqual(sorted(git(self.s.bare, "show", "--name-only", "--format=", tip).stdout.split()),
                         ["manual_exhibitions.json", "registry.json"])
        self.assert_invariant_every_commit()
        again, res2 = mint_batch(self.s.clone("b"), 50, merge_record(50, mc))  # replay of the same approval
        self.assertEqual(res2["status"], "no_changes")
        self.assertEqual([r["exhibition_id"] for r in again], [r["exhibition_id"] for r in recs])

    def test_partial_failure_rejects_whole_batch_then_corrected_batch_mints(self):
        items = items_for(5, "b60")
        items[2]["payload"] = {"museum": "m1", "title_zh": "既存A", "dates": "2026.01.01 - 2026.02.01"}  # dup of seed
        mc = self.squash_merge_batch(60, items)
        self.assert_zero_identity_action(LikelyDuplicateRequiresReviewError, self.s.clone("a"), 60, merge_record(60, mc))
        # recovery = a NEW reviewed batch (PR 61) without the bad row; batch 60 can never mint
        fixed = [i for i in items if i["key"] != "03"]
        mc61 = self.squash_merge_batch(61, fixed)
        recs, _ = mint_batch(self.s.clone("b"), 61, merge_record(61, mc61))
        self.assertEqual(len(recs), 4)
        self.assert_invariant_every_commit()

    def test_shared_source_across_items_is_rejected_but_derived_per_item_source_works(self):
        shared = [dict(i, source={"kind": "manual_review", "reference": "sweep-2026-12"}) for i in items_for(3, "b62")]
        mc = self.squash_merge_batch(62, shared)
        self.assert_zero_identity_action(DuplicateSourceError, self.s.clone("a"), 62, merge_record(62, mc))
        mc63 = self.squash_merge_batch(63, items_for(3, "b63"))
        recs, _ = mint_batch(self.s.clone("b"), 63, merge_record(63, mc63))
        self.assertEqual(sorted(r["source"]["reference"] for r in recs), [f"github_pr:63/{i:02d}" for i in (1, 2, 3)])

    def test_same_exhibition_twice_in_one_batch_rejects_whole_batch(self):
        items = items_for(3, "b64")
        items[2]["payload"] = dict(items[0]["payload"])
        mc = self.squash_merge_batch(64, items)
        self.assert_zero_identity_action(LikelyDuplicateRequiresReviewError, self.s.clone("a"), 64, merge_record(64, mc))

    def test_row_changed_on_main_after_merge_is_stale_and_mint_is_refused(self):
        mc = self.squash_merge_batch(65, items_for(3, "b65"))
        sub = self.s.submitter
        f = sub / f"{PENDING_DIR}batch-65.json"
        data = json.loads(f.read_text(encoding="utf-8"))
        data["items"][1]["payload"]["title_zh"] = "後から改変"
        f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        git(sub, *GIT_ID, "commit", "-am", "edit approved batch after merge")
        git(sub, "push", "origin", "main")
        self.assert_zero_identity_action(StaleApproval, self.s.clone("a"), 65, merge_record(65, mc))

    def test_altered_or_extended_batch_after_mint_is_batch_conflict(self):
        mc = self.squash_merge_batch(66, items_for(2, "b66"))
        a = self.s.clone("a")
        mint_batch(a, 66, merge_record(66, mc))
        items, approval = verify_batch_merge(a, merge_record(66, mc), 66)
        before = (a / "registry.json").read_bytes()
        for altered in (items + items_for(3, "b66")[2:], [dict(items[0], payload=dict(items[0]["payload"], title_zh="改"))] + items[1:]):
            appr = dict(approval, batch_sha256=batch_sha256("github_pr:66", altered))
            with self.assertRaises((BatchConflict, IdempotencyConflictError)):
                transaction(a / "registry.json", build_batch_mint_mutate(altered, appr, a / "manual_exhibitions.json", {}))
            self.assertEqual((a / "registry.json").read_bytes(), before)

    def test_old_or_foreign_approval_cannot_be_replayed_for_another_batch(self):
        mc70 = self.squash_merge_batch(70, items_for(2, "b70"))
        mc71 = self.squash_merge_batch(71, items_for(2, "b71"))
        a = self.s.clone("a")
        self.assert_zero_identity_action(ReplayedApproval, a, 71, merge_record(70, mc70))  # PR 70's record for 71
        for bad in ({"merged": False}, {"merged_by": "stranger"}, {"merged_by_permission": "read"},
                    {"performed_via_github_app": {"slug": "x"}}):
            exc = MissingApproval if "merged" in bad else UnauthorizedApprover
            self.assert_zero_identity_action(exc, a, 71, merge_record(71, mc71, **bad))
        # right PR number, but pointing at PR 70's merge commit: that commit
        # added batch-70.json, so 70's approval would be consumed by 71 -> refused
        mint_batch(self.s.clone("b"), 70, merge_record(70, mc70))
        self.assert_zero_identity_action(ReplayedApproval, self.s.clone("c"), 71, merge_record(71, mc70))

    def test_concurrent_overlapping_batches_from_stale_clones_second_rejected_whole(self):
        shared = {"museum": "ov-m", "title_zh": "重複展", "dates": "2027.09.01 - 2027.10.01"}
        a_items = items_for(2, "b80") + [{"key": "03", "payload": shared}]
        b_items = items_for(2, "b81") + [{"key": "03", "payload": shared}]
        mc80, mc81 = self.squash_merge_batch(80, a_items), self.squash_merge_batch(81, b_items)
        a, b = self.s.clone("a"), self.s.clone("b")  # both stale w.r.t. each other's mint
        mint_batch(a, 80, merge_record(80, mc80))
        with self.assertRaises(LikelyDuplicateRequiresReviewError):
            mint_batch(b, 81, merge_record(81, mc81))
        reg, _ = self.s.remote_state()
        self.assertEqual(len([r for r in reg if r.get("title_zh") == "重複展"]), 1)
        self.assertFalse([r for r in reg if str(r.get("create_request_id", "")).startswith("editorial:github_pr:81/")])
        self.assert_invariant_every_commit()


if __name__ == "__main__":
    unittest.main()
