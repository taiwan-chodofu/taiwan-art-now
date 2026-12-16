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


def build_batch_mint_mutate(items, approval, manual_path, captured, project=project_manual):
    """All-or-nothing: every item is minted in ONE mutation (one transaction,
    one commit), or the mutation raises and nothing is written. `project` is
    the publication projection (default: revision 2's list-format toy;
    FinalGapCheckTests passes the real-format, archive-aware one)."""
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
        project(manual_path, out)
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


# ===================================================================
# FINAL BOUNDED GAP CHECK (doc section 15). The REAL daily writer on main is
# .github/workflows/archive-expired.yml -> `python archive_expired.py`, which
# moves ended rows from manual_exhibitions.json to archive.json and plain
# `git push`es as github-actions[bot] (no retry). Here the UNMODIFIED
# archive_expired.py from this checkout is copied into scratch clones and
# run as a subprocess, followed by the workflow's own commit/push commands.
# The workflow YAML itself is not copied or executed. validate_exhibitions.py
# is not run (it only adds validation_log.txt). Rows carry no `link`, so the
# script's network recheck returns early and nothing leaves the machine.
# Seed dates are relative to the real Taiwan "today" the script uses:
# ended = 2026.10-11, active = 2027 (valid while 2026-11-30 < today < 2027).
# ===================================================================
import shutil  # noqa: E402
import sys  # noqa: E402
from scripts.exhibition_identity_lifecycle import _detect_likely_duplicate  # noqa: E402

ARCHIVE_SCRIPT = REAL_REGISTRY_PATH.parent / "archive_expired.py"
BOT = ["-c", "user.name=github-actions[bot]", "-c", "user.email=github-actions[bot]@users.noreply.github.com"]
ROW_UNRELATED = {"museum": "u1", "title_zh": "無関係の現行展", "title_en": "Unrelated", "title_ja": "",
                 "dates": "2027.01.01 - 2027.03.01", "description": "触れてはいけない行", "status": "current"}
ROW_ENDING = {"museum": "u2", "title_zh": "期限切れ未登録展", "dates": "2026.10.01 - 2026.11.15", "status": "current"}
ROW_ARCHIVED = {"museum": "a1", "title_zh": "過去の展示", "dates": "2026.01.01 - 2026.02.01", "status": "ended"}


class UnregisteredDuplicateRefused(ApprovalRejected):
    """Exact match against a manual/archive row that has no permanent ID yet:
    minting it would be a backfill (doc section 9). Never overridable."""


def dump_like_archive_job(data):
    # byte-for-byte the serializer archive_expired.py uses (and that real main uses today)
    return json.dumps(data, ensure_ascii=False, indent=2)


def write_like_archive_job(path, data):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".manual-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(dump_like_archive_job(data))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def project_manual_real(manual_path, records, archive_path=None):
    """Real-format projection ({"generated", "exhibitions": [...]}), preserving
    every existing row and key order. archive_path=None reproduces revision 2's
    archive-blind behaviour (negative control); with it, an ID that already
    lives in archive.json is never re-published."""
    doc = json.loads(Path(manual_path).read_text(encoding="utf-8"))
    present = {r.get("exhibition_id") for r in doc["exhibitions"] if r.get("exhibition_id")}
    if archive_path is not None and Path(archive_path).exists():
        present |= {r.get("exhibition_id") for r in json.loads(Path(archive_path).read_text(encoding="utf-8"))["exhibitions"]
                    if r.get("exhibition_id")}
    added = False
    for rec in records:
        if rec.get("editorial_approval") and rec["exhibition_id"] not in present:
            row = {k: rec[k] for k in ("museum", "title_zh", "dates") if k in rec}
            row["exhibition_id"] = rec["exhibition_id"]
            doc["exhibitions"].append(row)
            added = True
    if added:
        write_like_archive_job(manual_path, doc)


def guard_against_unregistered_rows(items, manual_path, archive_path):
    """Duplicate detection the registry cannot do: rows in manual_exhibitions.json
    or archive.json that carry no exhibition_id are invisible to build_add_mutate.
    Reuses PR #166's own _detect_likely_duplicate(). Exact -> refuse outright
    (backfill); fuzzy -> fail closed unless the reviewed batch file itself says
    duplicate_review_confirmed: true.

    Item 8 (doc 15.14): the label decision below is unchanged. When it
    refuses, the exception now also carries `duplicate_diffs` (the
    field-by-field diff against every candidate row, from
    duplicate_guard_report()) and the rendered diff is in its message."""
    legacy = [r for r in json.loads(Path(manual_path).read_text(encoding="utf-8"))["exhibitions"] if not r.get("exhibition_id")]
    if Path(archive_path).exists():
        legacy += [r for r in json.loads(Path(archive_path).read_text(encoding="utf-8"))["exhibitions"] if not r.get("exhibition_id")]
    for item in items:
        label = _detect_likely_duplicate(item["payload"], legacy)
        if label == "exact_match_candidate":
            exc_type, msg = UnregisteredDuplicateRefused, "exactly matches an unidentified manual/archive row"
        elif label == "fuzzy_match_candidate" and item.get("duplicate_review_confirmed") is not True:
            exc_type, msg = LikelyDuplicateRequiresReviewError, "resembles an unidentified manual/archive row"
        else:
            continue
        entries = duplicate_guard_report([item], manual_path, archive_path)
        exc = exc_type(f"item {item['key']} {msg}\n" + "\n".join(e["text"] for e in entries))
        exc.duplicate_diffs = entries
        raise exc


# ---- item 8 (doc 15.14): field-by-field diff display for duplicate candidates
import difflib  # noqa: E402
import unicodedata  # noqa: E402

DIFF_PRIMARY_FIELDS = ("museum", "title_zh", "title_en", "dates")
DIFF_IGNORED_FIELDS = frozenset({"exhibition_id"})
_DASHES = dict.fromkeys(map(ord, "‐‑‒–—―−～〜~"), "-")


def _normalize_for_diff(value):
    """Formatting-insensitive form used ONLY to label a difference as
    'formatting_only'. NFKC (full-width -> half-width, full-width space ->
    space), dash/tilde variants -> '-', spacing around '-' and runs of
    whitespace collapsed, ends trimmed. Never used to decide a duplicate."""
    if isinstance(value, str):
        s = unicodedata.normalize("NFKC", value).translate(_DASHES)
        s = re.sub(r"\s*-\s*", " - ", s)
        return re.sub(r"\s+", " ", s).strip()
    if isinstance(value, list):
        return [_normalize_for_diff(v) for v in value]
    return value


def describe_duplicate_diff(new_item, candidate_item):
    """Field-by-field comparison of a new submission payload with one
    near-duplicate candidate row. Pure function; reads nothing, writes
    nothing. Each field gets one status:
      same              -- byte-identical value
      formatting_only   -- differs only in whitespace / full-width / dash form
      differs           -- a real difference in value
      only_in_new / only_in_candidate -- the field exists on one side only
    `substantive` is True if any field `differs`, or the NEW item carries a
    PRIMARY field (museum, title_zh, title_en, dates) the candidate lacks.
    Candidate-only fields (title_en, description, status, ... on a real row)
    are listed but are not substantive: a new payload normally carries only a
    few fields, and leaving a field out does not contradict the candidate."""
    keys = set(new_item) | set(candidate_item)
    order = [f for f in DIFF_PRIMARY_FIELDS if f in keys] + sorted(keys - set(DIFF_PRIMARY_FIELDS) - DIFF_IGNORED_FIELDS)
    fields, buckets = {}, {s: [] for s in ("same", "formatting_only", "differs", "only_in_new", "only_in_candidate")}
    for f in order:
        if f not in candidate_item:
            status = "only_in_new"
        elif f not in new_item:
            status = "only_in_candidate"
        elif new_item[f] == candidate_item[f]:
            status = "same"
        elif _normalize_for_diff(new_item[f]) == _normalize_for_diff(candidate_item[f]):
            status = "formatting_only"
        else:
            status = "differs"
        fields[f] = {"status": status, "new": new_item.get(f), "candidate": candidate_item.get(f)}
        buckets[status].append(f)
    t_new = new_item.get("title_zh") or new_item.get("title_en") or ""
    t_cand = candidate_item.get("title_zh") or candidate_item.get("title_en") or ""
    similarity = round(difflib.SequenceMatcher(None, t_new, t_cand).ratio(), 3) if t_new and t_cand else None
    substantive = bool(buckets["differs"]) or any(f in DIFF_PRIMARY_FIELDS for f in buckets["only_in_new"])
    return dict(buckets, fields=fields, substantive=substantive, title_similarity=similarity)


def render_duplicate_diff(diff, *, header=""):
    """Plain-text rendering for a dry-run report or a PR body."""
    lines = [header] if header else []
    for f, d in diff["fields"].items():
        s = d["status"]
        if s == "same":
            continue
        tag = {"differs": "DIFFERS", "formatting_only": "FORMATTING ONLY", "only_in_new": "ONLY IN NEW",
               "only_in_candidate": "ONLY IN CANDIDATE"}[s]
        lines.append(f"  {tag:<17} {f}: new={d['new']!r} candidate={d['candidate']!r}")
    lines.append(f"  same: {', '.join(diff['same']) or '(none)'}")
    lines.append(f"  title similarity: {diff['title_similarity']}  substantive difference: "
                 f"{'yes' if diff['substantive'] else 'NO (formatting only / identical)'}")
    return "\n".join(lines)


def duplicate_guard_report(items, manual_path, archive_path):
    """Read-only dry-run report: for every item, every unidentified
    manual/archive row that _detect_likely_duplicate() (PR #166, unchanged)
    labels as a candidate when compared on its own, with the field-by-field
    diff. Also lists items whose fuzzy match the reviewed file already
    confirmed, so a reviewer sees the diff BEFORE trusting the confirmation."""
    sources = [("manual_exhibitions.json", manual_path), ("archive.json", archive_path)]
    out = []
    for item in items:
        for fname, path in sources:
            if not Path(path).exists():
                continue
            for idx, row in enumerate(json.loads(Path(path).read_text(encoding="utf-8"))["exhibitions"]):
                if row.get("exhibition_id"):
                    continue
                label = _detect_likely_duplicate(item["payload"], [row])
                if label is None:
                    continue
                diff = describe_duplicate_diff(item["payload"], row)
                confirmed = item.get("duplicate_review_confirmed") is True
                header = (f"item {item['key']} vs {fname} row #{idx}: {label}"
                          f" (duplicate_review_confirmed in reviewed file: {'yes' if confirmed else 'no'})")
                out.append({"key": item["key"], "label": label, "file": fname, "index": idx,
                            "confirmed": confirmed, "diff": diff, "text": render_duplicate_diff(diff, header=header)})
    return out


def before_first_push(action):
    """run_wrap: perform `action` (a racing writer) right after the mint has
    committed locally and right before its first `git push`."""
    def wrap(run):
        fired = []

        def wrapped(args, check=False):
            if args[:2] == ["git", "push"] and not fired:
                fired.append(True)
                action()
            return run(args, check=check)
        return wrapped
    return wrap


def mint_final(clone, pr, record, *, run_wrap=None, revalidate=True, archive_aware=True, guard=True, max_attempts=3,
               message=None, item_gate=None):
    """mint_batch() plus the three things this gap check found missing:
    per-attempt revalidation of the approved batch blob against the base the
    attempt writes on, the unregistered-row duplicate guard (also per
    attempt), and an archive-aware real-format projection. Each can be
    switched off to serve as a negative control. `item_gate(items, records)`,
    if given, also runs on every attempt (the pilot's override-evidence gate,
    doc section 17); default None leaves behavior unchanged."""
    clone = Path(clone)
    git(clone, "fetch")
    git(clone, "merge", "--ff-only", "origin/main")
    items, approval = verify_batch_merge(clone, record, pr)
    mc = approval["merge_commit"]
    path = [p for p in git(clone, "diff", "--name-only", "--diff-filter=A", f"{mc}^", mc, "--", PENDING_DIR).stdout.splitlines() if p][0]
    blob = git(clone, "rev-parse", f"{mc}:{path}").stdout.strip()
    manual, archive = clone / "manual_exhibitions.json", clone / "archive.json"
    captured, attempts_seen = {}, []
    inner = build_batch_mint_mutate(
        items, approval, manual, captured,
        project=lambda mp, recs: project_manual_real(mp, recs, archive if archive_aware else None))

    def mutate(records):  # re-run by attempt_with_retry() on EVERY attempt, after fetch + reset --hard @{u}
        attempts_seen.append(git(clone, "rev-parse", "HEAD").stdout.strip())
        if revalidate and git(clone, "rev-parse", f"HEAD:{path}", check=False).stdout.strip() != blob:
            raise StaleApproval("approved batch blob is not on the base this attempt would write on")
        if item_gate is not None:
            item_gate(items, records)
        if guard:
            guard_against_unregistered_rows(items, manual, archive)
        return inner(records)
    run = stage_manual_too(runner(clone), manual)
    if run_wrap:
        run = run_wrap(run)
    result = attempt_with_retry(clone / "registry.json", mutate,
                                message or f"identity: create batch {approval['batch_id']}", run=run,
                                max_attempts=max_attempts)
    return captured["records"], dict(result, bases=attempts_seen)


class FinalGapCheckTests(_Guard):
    squash_merge_batch = BatchTests.squash_merge_batch

    def setUp(self):
        super().setUp()
        w = self.s.work
        write_like_archive_job(w / "manual_exhibitions.json",
                               {"generated": "2026-12-01T00:00:00+08:00", "exhibitions": [ROW_UNRELATED, ROW_ENDING]})
        write_like_archive_job(w / "archive.json", {"exhibitions": [ROW_ARCHIVED]})
        git(w, "add", "manual_exhibitions.json", "archive.json")
        git(w, *GIT_ID, "commit", "-m", "real-format seed")
        git(w, "push")
        self.seed_commit = git(w, "rev-parse", "HEAD").stdout.strip()

    # ---------- helpers
    def archive_job(self, name, *, push=True, clone=None):
        """archive_expired.py (unmodified copy) + the workflow's commit/push step."""
        c = clone or self.s.clone(name)
        shutil.copy(ARCHIVE_SCRIPT, c / "archive_expired.py")  # untracked; never added
        subprocess.run([sys.executable, "archive_expired.py"], cwd=c, capture_output=True, text=True,
                       env=dict(os.environ, MESSENGER_PAGE_TOKEN=""))  # `|| true` in the workflow
        git(c, "add", "manual_exhibitions.json", "archive.json")
        if git(c, "diff", "--cached", "--quiet", check=False).returncode == 0:
            return c, None
        git(c, *BOT, "commit", "-m", "Auto-archive expired exhibitions")
        return c, (git(c, "push", check=False) if push else None)

    def at(self, commit, path):
        shown = git(self.s.bare, "show", f"{commit}:{path}", check=False)
        if shown.returncode != 0:
            return None
        data = json.loads(shown.stdout)
        return data["exhibitions"] if isinstance(data, dict) else data

    def tip(self):
        return self.s.remote_commits()[0]

    def files_in(self, commit):
        return sorted(git(self.s.bare, "show", "--name-only", "--format=", commit).stdout.split())

    def mint_commits(self):
        return [c for c in self.s.remote_commits()
                if git(self.s.bare, "log", "-1", "--format=%s", c).stdout.startswith("identity: create batch")]

    def assert_real_invariant_every_commit(self):
        """approved IDs == IDs published in manual ∪ archive, each exactly once."""
        for c in self.s.remote_commits():
            reg = json.loads(git(self.s.bare, "show", f"{c}:registry.json").stdout)["exhibitions"]
            rows = (self.at(c, "manual_exhibitions.json") or []) + (self.at(c, "archive.json") or [])
            ids = [r["exhibition_id"] for r in rows if r.get("exhibition_id")]
            self.assertEqual(len(ids), len(set(ids)), f"ID published twice at {c[:10]}")
            self.assertEqual({r["exhibition_id"] for r in reg if r.get("editorial_approval")}, set(ids), f"split-brain at {c[:10]}")

    def assert_mint_commits_two_files_archive_untouched_pure_append(self):
        for c in self.mint_commits():
            self.assertEqual(self.files_in(c), ["manual_exhibitions.json", "registry.json"], "exact two-file staging")
            self.assertEqual(git(self.s.bare, "diff", f"{c}^", c, "--", "archive.json").stdout, "", "archive continuity")
            diff = git(self.s.bare, "diff", "-U0", f"{c}^", c, "--", "manual_exhibitions.json").stdout.splitlines()
            removed = [l for l in diff if l.startswith("-") and not l.startswith("---")]
            self.assertIn(removed, ([], ["-    }"]), "mint may only append rows (at most the old last '}' gains a ',')")
            old, new = self.at(f"{c}^", "manual_exhibitions.json"), self.at(c, "manual_exhibitions.json")
            self.assertEqual(new[:len(old)], old, "every pre-existing row unchanged and in place")
            self.assertTrue(all(r.get("exhibition_id") for r in new[len(old):]), "only ID-bearing rows appended")

    def assert_zero_action(self, exc, fn):
        """No mint commit and an unchanged remote registry (a racing writer's
        own commit may legitimately land meanwhile)."""
        mints, reg = self.mint_commits(), git(self.s.bare, "show", "main:registry.json").stdout
        with self.assertRaises(exc):
            fn()
        self.assertEqual(self.mint_commits(), mints, "no mint commit may be pushed")
        self.assertEqual(git(self.s.bare, "show", "main:registry.json").stdout, reg, "remote registry unchanged")

    # ---------- scenario 1: stale push (archive job / manual edit lands between approval and push)
    def test_archive_job_lands_between_mint_commit_and_push_retry_rebases_on_it_and_loses_nothing(self):
        mc = self.squash_merge_batch(90, items_for(2, "b90"))
        bot_commit = {}

        def race():
            c, push = self.archive_job("bot")
            self.assertEqual(push.returncode, 0)
            bot_commit["sha"] = git(c, "rev-parse", "HEAD").stdout.strip()
        recs, res = mint_final(self.s.clone("a"), 90, merge_record(90, mc), run_wrap=before_first_push(race))
        self.assertEqual(res["attempts"], 2, "first push must be rejected (stale), second lands")
        self.assertEqual(res["bases"][1], bot_commit["sha"], "attempt 2 re-ran the mutate on top of the archive commit")
        tip = self.tip()
        self.assertEqual(git(self.s.bare, "rev-parse", f"{tip}^").stdout.strip(), bot_commit["sha"])
        manual, archive = self.at(tip, "manual_exhibitions.json"), self.at(tip, "archive.json")
        self.assertEqual(git(self.s.bare, "show", f"{tip}:archive.json").stdout,
                         git(self.s.bare, "show", f"{bot_commit['sha']}:archive.json").stdout, "archive result kept")
        self.assertNotIn(ROW_ENDING["title_zh"], [r["title_zh"] for r in manual], "archive job's removal kept")
        self.assertEqual(archive[0], ROW_ARCHIVED)
        self.assertEqual(archive[1], dict(ROW_ENDING, status="ended"))
        self.assertEqual(manual[0], ROW_UNRELATED, "unrelated row byte-identical in value and position")
        self.assertEqual({r["exhibition_id"] for r in recs}, {r.get("exhibition_id") for r in manual} - {None})
        self.assert_mint_commits_two_files_archive_untouched_pure_append()
        self.assert_real_invariant_every_commit()

    def test_mint_lands_while_archive_job_is_running_archive_push_is_rejected_and_next_run_catches_up(self):
        mc = self.squash_merge_batch(91, items_for(2, "b91"))
        bot = self.s.clone("bot")  # job checked out main before the mint
        mint_final(self.s.clone("a"), 91, merge_record(91, mc))
        minted_tip = self.tip()
        _, push = self.archive_job("bot", clone=bot)
        self.assertNotEqual(push.returncode, 0, "plain `git push` in the workflow is rejected: the job goes red")
        self.assertEqual(self.tip(), minted_tip, "the archive job cannot clobber the mint")
        _, push2 = self.archive_job("bot-next-day")
        self.assertEqual(push2.returncode, 0)
        manual = self.at(self.tip(), "manual_exhibitions.json")
        self.assertEqual(len([r for r in manual if r.get("exhibition_id")]), 2, "minted rows survive the next archive run")
        self.assertEqual(self.at(self.tip(), "archive.json")[1], dict(ROW_ENDING, status="ended"))
        self.assert_real_invariant_every_commit()

    def test_manual_edit_lands_between_mint_commit_and_push_is_preserved(self):
        mc = self.squash_merge_batch(92, items_for(1, "b92"))

        def race():
            e = self.s.clone("editor")
            doc = json.loads((e / "manual_exhibitions.json").read_text(encoding="utf-8"))
            doc["exhibitions"][0]["description"] = "A0で訂正"
            write_like_archive_job(e / "manual_exhibitions.json", doc)
            git(e, *GIT_ID, "commit", "-am", "A0 content fix")
            git(e, "push")
        _, res = mint_final(self.s.clone("a"), 92, merge_record(92, mc), run_wrap=before_first_push(race))
        self.assertEqual(res["attempts"], 2)
        self.assertEqual(self.at(self.tip(), "manual_exhibitions.json")[0]["description"], "A0で訂正")
        self.assert_mint_commits_two_files_archive_untouched_pure_append()
        self.assert_real_invariant_every_commit()

    def test_batch_retired_on_main_during_retry_GAP_without_per_attempt_blob_revalidation(self):
        def retire(pr):
            def race():
                r = self.s.clone(f"retire-{pr}")
                git(r, "rm", "-q", f"{PENDING_DIR}batch-{pr}.json")
                git(r, *GIT_ID, "commit", "-m", f"retire batch {pr}")
                git(r, "push")
            return race
        # negative control: revision 2's flow verifies the blob ONCE, before attempt_with_retry()
        mc93 = self.squash_merge_batch(93, items_for(1, "b93"))
        _, res = mint_final(self.s.clone("a"), 93, merge_record(93, mc93), run_wrap=before_first_push(retire(93)),
                            revalidate=False)
        self.assertEqual(res["attempts"], 2)
        reg, _ = self.s.remote_state()
        self.assertTrue([r for r in reg if str(r.get("create_request_id", "")).startswith("editorial:github_pr:93/")],
                        "GAP confirmed: a batch retired on main mid-retry still mints")
        # fix: the same check inside the mutate, i.e. on every attempt, fails closed
        mc94 = self.squash_merge_batch(94, items_for(1, "b94"))
        self.assert_zero_action(StaleApproval, lambda: mint_final(
            self.s.clone("b"), 94, merge_record(94, mc94), run_wrap=before_first_push(retire(94))))
        reg, _ = self.s.remote_state()
        self.assertFalse([r for r in reg if str(r.get("create_request_id", "")).startswith("editorial:github_pr:94/")])

    # ---------- scenario 2 + 3: an exhibition the archive job ends keeps its ID; archive continuity
    def test_minted_row_archived_by_real_job_keeps_its_id_and_is_not_republished(self):
        items = [{"key": "01", "payload": {"museum": "n1", "title_zh": "終了済み新展", "dates": "2026.11.01 - 2026.11.30"}},
                 {"key": "02", "payload": {"museum": "n2", "title_zh": "開催中新展", "dates": "2027.02.01 - 2027.04.01"}}]
        mc = self.squash_merge_batch(95, items)
        recs, _ = mint_final(self.s.clone("a"), 95, merge_record(95, mc))
        ended_id = next(r["exhibition_id"] for r in recs if r["title_zh"] == "終了済み新展")
        before_job = self.tip()
        _, push = self.archive_job("bot")
        self.assertEqual(push.returncode, 0)
        job = self.tip()
        self.assertEqual(git(self.s.bare, "show", f"{before_job}:registry.json").stdout,
                         git(self.s.bare, "show", f"{job}:registry.json").stdout,
                         "archive job never touches the registry, so editorial_approval cannot change")
        archived = [r for r in self.at(job, "archive.json") if r.get("exhibition_id") == ended_id]
        self.assertEqual(len(archived), 1)
        self.assertEqual(archived[0]["status"], "ended")
        self.assertNotIn(ended_id, [r.get("exhibition_id") for r in self.at(job, "manual_exhibitions.json")])
        self.assertEqual(self.at(job, "archive.json")[0], ROW_ARCHIVED, "pre-existing archive row untouched")
        self.assert_real_invariant_every_commit()

        # GAP (negative control): revision 2's archive-blind projection re-publishes the archived ID
        mc96 = self.squash_merge_batch(96, items_for(1, "b96"))
        mint_final(self.s.clone("b"), 96, merge_record(96, mc96), archive_aware=False)
        self.assertIn(ended_id, [r.get("exhibition_id") for r in self.at(self.tip(), "manual_exhibitions.json")],
                      "GAP confirmed: an ended, archived exhibition is re-published as current")
        _, push = self.archive_job("bot2")  # the next nightly run drops it again by identity, no duplicate archive row
        self.assertEqual(len([r for r in self.at(self.tip(), "archive.json") if r.get("exhibition_id") == ended_id]), 1)
        self.assertNotIn(ended_id, [r.get("exhibition_id") for r in self.at(self.tip(), "manual_exhibitions.json")])

        # fix: archive-aware projection keeps it archived
        mc97 = self.squash_merge_batch(97, items_for(1, "b97"))
        mint_final(self.s.clone("c"), 97, merge_record(97, mc97))
        self.assertNotIn(ended_id, [r.get("exhibition_id") for r in self.at(self.tip(), "manual_exhibitions.json")])
        self.assertEqual(git(self.s.bare, "diff", f"{self.tip()}^", self.tip(), "--", "archive.json").stdout, "")

    # ---------- duplicate detection vs unidentified manual rows and archived rows
    def test_unregistered_manual_or_archived_duplicate_GAP_without_guard(self):
        mc = self.squash_merge_batch(98, [{"key": "01", "payload": {k: ROW_UNRELATED[k] for k in ("museum", "title_zh", "dates")}}])
        mint_final(self.s.clone("a"), 98, merge_record(98, mc), guard=False)
        manual = self.at(self.tip(), "manual_exhibitions.json")
        self.assertEqual(len([r for r in manual if r["title_zh"] == ROW_UNRELATED["title_zh"]]), 2,
                         "GAP confirmed: build_add_mutate only sees the registry, so a duplicate publication row lands")

    def test_unregistered_duplicate_guard_fails_closed_exact_and_fuzzy_on_manual_and_archive(self):
        def key3(row, **over):
            return dict({k: row[k] for k in ("museum", "title_zh", "dates")}, **over)
        cases = [
            (100, [{"key": "01", "payload": key3(ROW_UNRELATED)}], UnregisteredDuplicateRefused),
            (101, [{"key": "01", "payload": key3(ROW_ARCHIVED)}], UnregisteredDuplicateRefused),
            (102, [{"key": "01", "payload": key3(ROW_ARCHIVED), "duplicate_review_confirmed": True}], UnregisteredDuplicateRefused),
            (103, items_for(1, "b103") + [{"key": "02", "payload": key3(ROW_UNRELATED, title_zh="無関係の現行展。")}],
             LikelyDuplicateRequiresReviewError),
            (104, [{"key": "01", "payload": key3(ROW_ARCHIVED, title_zh="過去の展示会")}], LikelyDuplicateRequiresReviewError),
        ]
        for pr, items, exc in cases:
            mc = self.squash_merge_batch(pr, items)
            self.assert_zero_action(exc, lambda pr=pr, mc=mc: mint_final(self.s.clone(f"m{pr}"), pr, merge_record(pr, mc)))
        # an explicit, reviewed "not a duplicate" on a FUZZY match is the only way through
        mc = self.squash_merge_batch(105, [{"key": "01", "payload": key3(ROW_UNRELATED, title_zh="無関係の現行展。"),
                                            "duplicate_review_confirmed": True}])
        recs, _ = mint_final(self.s.clone("m105"), 105, merge_record(105, mc))
        self.assertEqual(len(recs), 1)
        self.assert_real_invariant_every_commit()

    def test_duplicate_guard_is_revalidated_on_retry_against_a_row_published_mid_race(self):
        item = {"museum": "n3", "title_zh": "競合中に公開された展示", "dates": "2027.05.01 - 2027.06.01"}
        mc = self.squash_merge_batch(106, [{"key": "01", "payload": item}])

        def race():  # an A0 PR publishes the same exhibition, without an ID, between commit and push
            e = self.s.clone("editor")
            doc = json.loads((e / "manual_exhibitions.json").read_text(encoding="utf-8"))
            doc["exhibitions"].append(dict(item))
            write_like_archive_job(e / "manual_exhibitions.json", doc)
            git(e, *GIT_ID, "commit", "-am", "A0 publishes the same exhibition")
            git(e, "push")
        self.assert_zero_action(UnregisteredDuplicateRefused, lambda: mint_final(
            self.s.clone("a"), 106, merge_record(106, mc), run_wrap=before_first_push(race)))


# ===================================================================
# OWNER DECISIONS 2026-12-10 (doc section 15.12), scratch only. Adds, on
# top of mint_final() (unchanged apart from an optional message= hook):
#   - item 4: squash merges and merge commits are accepted; rebase merges
#     are REJECTED (fail closed). This is a practical default pending the
#     owner's explicit confirmation, not a final decision;
#   - item 10: the mint commit message carries a copy of the merge record;
#   - item 12: a soft, NON-blocking warning near the daily archive window.
# Item 6 (all-or-nothing) is already covered by BatchTests /
# FinalGapCheckTests and is not rebuilt. Items 5 and 8 are NOT resolved here.
# ===================================================================
import warnings  # noqa: E402

ARCHIVE_WINDOW_UTC = ((16, 45), (17, 30))  # Taiwan ~00:45-01:30; archive-expired.yml is cron `0 17 * * *` UTC


class RebaseMergeRejected(AmbiguousApproval):
    """The merge commit's first-parent diff is not the whole PR (rebase merge)."""


class ArchiveWindowWarning(UserWarning):
    pass


def _raw_changes(repo, a, b):
    """{(status, path, new blob)} between two commits (renames off)."""
    out = git(repo, "diff", "--raw", "--no-abbrev", "--no-renames", a, b).stdout
    changes = set()
    for line in out.splitlines():
        meta, path = line.split("\t", 1)
        parts = meta.split()
        changes.add((parts[4][0], path, parts[3]))
    return changes


def classify_merge_method(repo, record):
    """Structural check from git alone plus the PR head SHA GitHub reports
    (pulls/{n} `head.sha`). 2 parents -> merge commit (2nd parent must be the
    PR head). 1 parent -> squash, only if the merge commit's first-parent diff
    is exactly the PR's whole diff; otherwise it is a rebase merge -> reject.
    LIMITATION: a single-commit PR merged by rebase is structurally identical
    to a squash (its first-parent diff IS the whole PR), so it is classified as
    squash; the binding is intact in that case."""
    mc, head = record["merge_commit_sha"], record.get("head_sha")
    if not head:
        raise AmbiguousApproval("merge record lacks the PR head SHA; cannot tell squash/merge from rebase")
    parents = git(repo, "rev-list", "--parents", "-n", "1", mc).stdout.split()[1:]
    if len(parents) == 2:
        if parents[1] != head:
            raise AmbiguousApproval("merge commit's second parent is not the PR head")
        return "merge"
    if len(parents) != 1:
        raise AmbiguousApproval(f"unexpected parent count {len(parents)} for the merge commit")
    base = git(repo, "merge-base", parents[0], head).stdout.strip()
    if _raw_changes(repo, parents[0], mc) != _raw_changes(repo, base, head):
        raise RebaseMergeRejected("first-parent diff of the merge commit is not the whole PR (rebase merge)")
    return "squash"


def mint_commit_message(record, approval, method):
    if not record.get("merged_at"):
        raise MissingApproval("merge record lacks merged_at")
    return "\n".join([
        f"identity: create batch {approval['batch_id']}",
        "",
        "Editorial approval (copied from the GitHub merge record):",
        f"pr: #{record['pr_number']}",
        f"merge_commit_sha: {record['merge_commit_sha']}",
        f"merged_by: {record['merged_by']}",
        f"merged_at: {record['merged_at']}",
        f"merge_method: {method}",
        f"batch_sha256: {approval['batch_sha256']}",
    ])


def archive_window_warning(now_utc):
    """Operational guidance only (item 12): warn, never raise or block."""
    (h1, m1), (h2, m2) = ARCHIVE_WINDOW_UTC
    if (h1, m1) <= (now_utc.hour, now_utc.minute) < (h2, m2):
        msg = (f"mint started at {now_utc:%H:%M} UTC, inside the daily archive window "
               f"({h1:02d}:{m1:02d}-{h2:02d}:{m2:02d} UTC); the owner decided to avoid it. Not blocking.")
        warnings.warn(msg, ArchiveWindowWarning, stacklevel=2)
        return msg
    return None


def mint_owner(clone, pr, record, *, now_utc=None, **kw):
    clone = Path(clone)
    git(clone, "fetch")
    archive_window_warning(now_utc or datetime.now(timezone.utc))
    _, approval = verify_batch_merge(clone, record, pr)
    method = classify_merge_method(clone, record)
    return mint_final(clone, pr, record, message=mint_commit_message(record, approval, method), **kw)


def owner_record(pr, mc, head, **over):
    return merge_record(pr, mc, head_sha=head, merged_at="2026-12-10T03:00:00Z", **over)


class OwnerDecisionTests(_Guard):
    tip = FinalGapCheckTests.tip
    at = FinalGapCheckTests.at
    files_in = FinalGapCheckTests.files_in
    mint_commits = FinalGapCheckTests.mint_commits
    assert_real_invariant_every_commit = FinalGapCheckTests.assert_real_invariant_every_commit
    assert_mint_commits_two_files_archive_untouched_pure_append = \
        FinalGapCheckTests.assert_mint_commits_two_files_archive_untouched_pure_append
    assert_zero_action = FinalGapCheckTests.assert_zero_action

    def setUp(self):
        super().setUp()
        w = self.s.work  # same real-format seed as FinalGapCheckTests
        write_like_archive_job(w / "manual_exhibitions.json",
                               {"generated": "2026-12-01T00:00:00+08:00", "exhibitions": [ROW_UNRELATED, ROW_ENDING]})
        write_like_archive_job(w / "archive.json", {"exhibitions": [ROW_ARCHIVED]})
        git(w, "add", "manual_exhibitions.json", "archive.json")
        git(w, *GIT_ID, "commit", "-m", "real-format seed")
        git(w, "push")

    def merge_pr(self, pr, commits, method):
        """PR branch with one commit per dict {relpath: items}, pushed (GitHub
        keeps the PR head), then merged into main by `method`."""
        sub = self.s.submitter
        git(sub, "fetch")
        git(sub, "checkout", "-B", f"pr-{pr}", "origin/main")
        for n, files in enumerate(commits, 1):
            for rel, items in files.items():
                f = sub / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(json.dumps({"items": items}, ensure_ascii=False), encoding="utf-8")
            git(sub, "add", "submissions")
            git(sub, *GIT_ID, "commit", "-m", f"pr {pr} commit {n}")
        head = git(sub, "rev-parse", "HEAD").stdout.strip()
        git(sub, "push", "-f", "origin", f"pr-{pr}")
        git(sub, "checkout", "-B", "main", "origin/main")
        if method == "squash":
            git(sub, "merge", "--squash", f"pr-{pr}")
            git(sub, *GIT_ID, "commit", "-m", f"Squash merge PR #{pr}")
        elif method == "merge":
            git(sub, *GIT_ID, "merge", "--no-ff", "-m", f"Merge pull request #{pr}", f"pr-{pr}")
        elif method == "rebase":  # GitHub rewrites every commit (new committer) and fast-forwards main
            git(sub, "checkout", "-B", f"rebased-{pr}", f"pr-{pr}")
            git(sub, "-c", "user.name=github-rebase", "-c", "user.email=rebase@example.invalid",
                "rebase", "--force-rebase", "origin/main")
            git(sub, "checkout", "main")
            git(sub, "merge", "--ff-only", f"rebased-{pr}")
        else:
            raise ValueError(method)
        git(sub, "push", "origin", "main")
        return git(sub, "rev-parse", "HEAD").stdout.strip(), head

    # ---------- item 4: merge method
    def test_squash_and_merge_commit_are_accepted_and_mint(self):
        for pr, method in ((200, "squash"), (201, "merge")):
            items = items_for(2, f"b{pr}")
            path = f"{PENDING_DIR}batch-{pr}.json"
            mc, head = self.merge_pr(pr, [{path: items[:1]}, {path: items}], method)  # 2-commit PR
            self.assertEqual(classify_merge_method(self.s.clone(f"k{pr}"), owner_record(pr, mc, head)), method)
            recs, res = mint_owner(self.s.clone(f"m{pr}"), pr, owner_record(pr, mc, head),
                                   now_utc=datetime(2026, 12, 10, 3, 0, tzinfo=timezone.utc))
            self.assertEqual(res["status"], "pushed")
            self.assertEqual(len(recs), 2)
            self.assertIn(f"merge_method: {method}", git(self.s.bare, "log", "-1", "--format=%B", self.tip()).stdout)
        self.assertEqual(len(self.mint_commits()), 2)
        self.assert_mint_commits_two_files_archive_untouched_pure_append()
        self.assert_real_invariant_every_commit()

    def test_rebase_merge_is_rejected_fail_closed(self):
        # A 2-commit PR adding TWO batch files. Squash would show both and be
        # refused ("exactly one file"); a rebase merge hides the first one.
        pr = 210
        mc, head = self.merge_pr(pr, [{f"{PENDING_DIR}batch-210a.json": items_for(1, "b210a")},
                                      {f"{PENDING_DIR}batch-210b.json": items_for(1, "b210b")}], "rebase")
        rec = owner_record(pr, mc, head)
        probe = self.s.clone("probe")
        items, _ = verify_batch_merge(probe, rec, pr)  # negative control: revision 2/3 checks alone accept it
        self.assertEqual(items, items_for(1, "b210b"))
        self.assert_zero_action(RebaseMergeRejected, lambda: mint_owner(
            self.s.clone("m210"), pr, rec, now_utc=datetime(2026, 12, 10, 3, 0, tzinfo=timezone.utc)))
        reg, _ = self.s.remote_state()
        self.assertFalse([r for r in reg if str(r.get("create_request_id", "")).startswith(f"editorial:github_pr:{pr}/")])

    def test_merge_record_must_name_the_pr_head(self):
        pr = 220
        mc, head = self.merge_pr(pr, [{f"{PENDING_DIR}batch-{pr}.json": items_for(1, f"b{pr}")}], "merge")
        c = self.s.clone("m220")
        for bad in (owner_record(pr, mc, None), owner_record(pr, mc, mc)):  # missing head / 2nd parent != head
            self.assert_zero_action(AmbiguousApproval, lambda bad=bad: mint_owner(
                c, pr, bad, now_utc=datetime(2026, 12, 10, 3, 0, tzinfo=timezone.utc)))

    def test_single_commit_rebase_is_indistinguishable_from_squash_LIMITATION(self):
        pr = 230
        mc, head = self.merge_pr(pr, [{f"{PENDING_DIR}batch-{pr}.json": items_for(1, f"b{pr}")}], "rebase")
        self.assertEqual(len(git(self.s.bare, "rev-list", "--parents", "-n", "1", mc).stdout.split()), 2, "one parent")
        # classified as squash: its first-parent diff is the whole (single-commit) PR, so the binding holds
        self.assertEqual(classify_merge_method(self.s.clone("k230"), owner_record(pr, mc, head)), "squash")

    # ---------- item 10: merge record copied into the mint commit message
    def test_mint_commit_message_copies_the_merge_record(self):
        pr = 240
        mc, head = self.merge_pr(pr, [{f"{PENDING_DIR}batch-{pr}.json": items_for(2, f"b{pr}")}], "squash")
        rec = owner_record(pr, mc, head)
        _, res = mint_owner(self.s.clone("m240"), pr, rec, now_utc=datetime(2026, 12, 10, 3, 0, tzinfo=timezone.utc))
        self.assertEqual(res["status"], "pushed")
        body = git(self.s.bare, "log", "-1", "--format=%B", self.tip()).stdout.splitlines()
        self.assertEqual(body[0], f"identity: create batch github_pr:{pr}", "subject unchanged (audit keys on it)")
        for line in (f"pr: #{pr}", f"merge_commit_sha: {mc}", "merged_by: owner-login",
                     "merged_at: 2026-12-10T03:00:00Z", "merge_method: squash",
                     f"batch_sha256: {batch_sha256(f'github_pr:{pr}', items_for(2, f'b{pr}'))}"):
            self.assertIn(line, body)
        tip = self.tip()
        _, res2 = mint_owner(self.s.clone("m240b"), pr, rec, now_utc=datetime(2026, 12, 10, 3, 0, tzinfo=timezone.utc))
        self.assertEqual((res2["status"], self.tip()), ("no_changes", tip), "replay adds no commit")
        self.assert_zero_action(MissingApproval, lambda: mint_owner(
            self.s.clone("m240c"), pr, dict(rec, merged_at=None), now_utc=datetime(2026, 12, 10, 3, 0, tzinfo=timezone.utc)))

    # ---------- item 12: archive window = soft warning, never a block
    def test_archive_window_warning_boundaries(self):
        def warned(h, m):
            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter("always")
                archive_window_warning(datetime(2026, 12, 10, h, m, tzinfo=timezone.utc))
            return any(issubclass(x.category, ArchiveWindowWarning) for x in w)
        self.assertEqual([warned(*t) for t in ((16, 44), (16, 45), (17, 0), (17, 29), (17, 30), (3, 0))],
                         [False, True, True, True, False, False])

    def test_mint_inside_archive_window_warns_but_is_not_blocked(self):
        pr = 250
        mc, head = self.merge_pr(pr, [{f"{PENDING_DIR}batch-{pr}.json": items_for(1, f"b{pr}")}], "squash")
        with self.assertWarns(ArchiveWindowWarning):
            recs, res = mint_owner(self.s.clone("m250"), pr, owner_record(pr, mc, head),
                                   now_utc=datetime(2026, 12, 10, 16, 50, tzinfo=timezone.utc))
        self.assertEqual(res["status"], "pushed")
        self.assertEqual(len(recs), 1)
        self.assert_real_invariant_every_commit()


# ===================================================================
# OWNER DECISIONS 2026-12-10, round 2 (doc section 15.14), scratch only.
#   - item 8: field-by-field diff display (describe_duplicate_diff() etc.,
#     defined next to guard_against_unregistered_rows() above);
#   - 6.3: token-free merger-permission check from UNAUTHENTICATED public
#     REST responses. Empirically (2026-12-10, real curl against this repo):
#     /collaborators/{u}/permission, /collaborators, /branches/main/protection
#     -> 401 without auth; GraphQL -> 403 without auth. /repos/{o}/{r},
#     /pulls/{n}, /issues/{n}/events, /commits/{sha}, /branches/main -> 200.
#     So the prototype does NOT read a permission level. It derives "admin"
#     only for the one case GitHub's permission model fixes it: the merger is
#     the owner (same numeric user id) of a PUBLIC, USER-owned repository.
#     Every other case fails closed. Tests inject dicts shaped like those
#     real responses; nothing here touches the network.
# ===================================================================
class PermissionUndeterminable(UnauthorizedApprover):
    """The public API cannot establish the merger's write access."""


class PublicApiUnavailable(ApprovalRejected):
    """A public GET failed (401/403/404/429, rate limit, network)."""


def merge_record_from_public_api(fetch, owner, repo, pr_number):
    """fetch(path) -> parsed JSON for GET https://api.github.com{path}, or raises
    PublicApiUnavailable. Returns a merge record in the shape
    verify_batch_merge()/mint_owner() already consume, with
    merged_by_permission DERIVED (never read). Raises on anything it cannot
    establish."""
    base = f"/repos/{owner}/{repo}"
    meta = fetch(base)
    pr = fetch(f"{base}/pulls/{pr_number}")
    if meta.get("private") is not False or meta.get("visibility") != "public":
        raise PermissionUndeterminable("repository is not public; the public-API reasoning does not apply")
    if (meta.get("owner") or {}).get("type") != "User":
        raise PermissionUndeterminable("repository is not owned by a personal account; owner != merger is possible")
    if not pr.get("merged"):
        raise MissingApproval(f"PR {pr_number} is not merged")
    if (pr.get("base") or {}).get("ref") != meta.get("default_branch"):
        raise AmbiguousApproval("PR was not merged into the default branch")
    merger = pr.get("merged_by") or {}
    if merger.get("type") != "User":
        raise UnauthorizedApprover("merged_by is not a user account")
    if merger.get("id") is None or merger.get("id") != meta["owner"].get("id"):
        raise PermissionUndeterminable(
            "merger is not the repository owner; a collaborator's permission level is not readable without auth (401)")
    mc = pr.get("merge_commit_sha")
    merged_events = [e for e in fetch(f"{base}/issues/{pr_number}/events") if e.get("event") == "merged"]
    if len(merged_events) != 1:
        raise AmbiguousApproval(f"expected exactly one 'merged' event, found {len(merged_events)}")
    ev = merged_events[0]
    if (ev.get("actor") or {}).get("id") != merger["id"] or ev.get("commit_id") != mc:
        raise AmbiguousApproval("'merged' event actor/commit disagree with the pull request")
    commit = fetch(f"{base}/commits/{mc}")
    ver = (commit.get("commit") or {}).get("verification") or {}
    if not ver.get("verified") or (commit.get("committer") or {}).get("login") != "web-flow":
        raise AmbiguousApproval("merge commit was not created and signed by GitHub (web-flow)")
    return {
        "pr_number": pr_number, "merged": True, "merged_by": merger["login"],
        "merged_by_permission": "admin",  # derived: owner of a public user-owned repo
        "permission_basis": "public-api:owner-of-user-repo",
        "performed_via_github_app": ev.get("performed_via_github_app"),
        "merge_commit_sha": mc, "head_sha": (pr.get("head") or {}).get("sha"), "merged_at": pr.get("merged_at"),
    }


def fake_public_api(owner_login="owner-login", owner_id=1001, *, mc, head, pr_number, merger=None,
                    private=False, owner_type="User", merged=True, base_ref="main", events=None,
                    verified=True, committer="web-flow", fail_path=None):
    """Dicts shaped like the real unauthenticated responses observed for this
    repo (PR #166 on 2026-12-10), trimmed to the fields used."""
    merger = merger or {"login": owner_login, "id": owner_id, "type": "User"}
    if events is None:
        events = [{"event": "ready_for_review", "actor": merger, "commit_id": None, "performed_via_github_app": None},
                  {"event": "merged", "actor": merger, "commit_id": mc, "performed_via_github_app": None},
                  {"event": "closed", "actor": merger, "commit_id": None, "performed_via_github_app": None}]
    base = f"/repos/{owner_login}/repo"
    responses = {
        base: {"private": private, "visibility": "private" if private else "public", "default_branch": "main",
               "owner": {"login": owner_login, "id": owner_id, "type": owner_type}},
        f"{base}/pulls/{pr_number}": {"merged": merged, "merged_at": "2026-12-10T03:00:00Z" if merged else None,
                                     "merge_commit_sha": mc, "merged_by": merger if merged else None,
                                     "head": {"sha": head}, "base": {"ref": base_ref}},
        f"{base}/issues/{pr_number}/events": events,
        f"{base}/commits/{mc}": {"sha": mc, "committer": {"login": committer},
                                 "commit": {"verification": {"verified": verified, "reason": "valid" if verified else "unsigned"}}},
    }
    calls = []

    def fetch(path):
        calls.append(path)
        if path == fail_path:
            raise PublicApiUnavailable(f"GET {path}: 403 rate limit exceeded")
        if path not in responses:
            raise PublicApiUnavailable(f"GET {path}: 404")
        return deepcopy(responses[path])
    fetch.calls = calls
    return fetch


def _seed_real_format(w):
    """Same real-format seed FinalGapCheckTests/OwnerDecisionTests write."""
    write_like_archive_job(w / "manual_exhibitions.json",
                           {"generated": "2026-12-01T00:00:00+08:00", "exhibitions": [ROW_UNRELATED, ROW_ENDING]})
    write_like_archive_job(w / "archive.json", {"exhibitions": [ROW_ARCHIVED]})
    git(w, "add", "manual_exhibitions.json", "archive.json")
    git(w, *GIT_ID, "commit", "-m", "real-format seed")
    git(w, "push")


class DuplicateDiffDisplayTests(unittest.TestCase):
    """Item 8: pure-function behaviour of describe_duplicate_diff()."""
    BASE = {"museum": "m1", "title_zh": "春の展覧会", "dates": "2027.01.01 - 2027.03.01"}

    def tearDown(self):
        self.assertEqual(REAL_REGISTRY_PATH.read_bytes(), _REAL_REGISTRY_BYTES_AT_IMPORT)
        self.assertEqual(REAL_MANUAL_PATH.read_bytes(), _REAL_MANUAL_BYTES_AT_IMPORT)

    def test_dates_only_difference(self):
        d = describe_duplicate_diff(self.BASE, dict(self.BASE, dates="2027.01.01 - 2027.04.30"))
        self.assertEqual((d["differs"], d["same"], d["formatting_only"]), (["dates"], ["museum", "title_zh"], []))
        self.assertTrue(d["substantive"])
        self.assertEqual(d["fields"]["dates"], {"status": "differs", "new": "2027.01.01 - 2027.03.01",
                                                "candidate": "2027.01.01 - 2027.04.30"})
        self.assertEqual(d["title_similarity"], 1.0)

    def test_venue_only_difference(self):
        d = describe_duplicate_diff(self.BASE, dict(self.BASE, museum="m2"))
        self.assertEqual((d["differs"], d["same"]), (["museum"], ["title_zh", "dates"]))
        self.assertTrue(d["substantive"])

    def test_multiple_fields_differ(self):
        cand = {"museum": "m2", "title_zh": "春の展覧会II", "dates": "2027.02.01 - 2027.03.01"}
        d = describe_duplicate_diff(self.BASE, cand)
        self.assertEqual(d["differs"], ["museum", "title_zh", "dates"])
        self.assertEqual(d["same"], [])
        self.assertLess(d["title_similarity"], 1.0)
        text = render_duplicate_diff(d, header="hdr")
        for f in ("museum", "title_zh", "dates"):
            self.assertIn(f"DIFFERS           {f}:", text)
        self.assertIn("substantive difference: yes", text)

    def test_whitespace_and_formatting_only_is_not_substantive(self):
        cand = {"museum": "m1", "title_zh": "春の展覧会　", "dates": "２０２７.01.01–2027.03.01"}
        d = describe_duplicate_diff(self.BASE, cand)
        self.assertEqual(d["differs"], [])
        self.assertEqual(d["formatting_only"], ["title_zh", "dates"])
        self.assertEqual(d["same"], ["museum"])
        self.assertFalse(d["substantive"])
        text = render_duplicate_diff(d)
        self.assertIn("FORMATTING ONLY   title_zh:", text)
        self.assertIn("substantive difference: NO", text)

    def test_identical_rows(self):
        d = describe_duplicate_diff(self.BASE, dict(self.BASE))
        self.assertEqual((d["same"], d["differs"], d["substantive"]), (["museum", "title_zh", "dates"], [], False))

    def test_one_sided_fields(self):
        real_row = dict(self.BASE, description="説明", status="current", exhibition_id="ignored")
        d = describe_duplicate_diff(dict(self.BASE), real_row)
        self.assertEqual(d["only_in_candidate"], ["description", "status"], "exhibition_id is ignored")
        self.assertFalse(d["substantive"], "candidate-only fields are listed, not substantive")
        d2 = describe_duplicate_diff(dict(self.BASE, title_en="Spring"), self.BASE)
        self.assertEqual(d2["only_in_new"], ["title_en"])
        self.assertTrue(d2["substantive"], "a primary field only the new item carries is substantive")
        d3 = describe_duplicate_diff(self.BASE, dict(self.BASE, title_en="Spring"))
        self.assertEqual((d3["only_in_candidate"], d3["substantive"]), (["title_en"], False))

    def test_list_fields_compare_by_value(self):
        d = describe_duplicate_diff(dict(self.BASE, artists=["王 小明"]), dict(self.BASE, artists=["王　小明 "]))
        self.assertEqual(d["formatting_only"], ["artists"])
        d = describe_duplicate_diff(dict(self.BASE, artists=["王小明"]), dict(self.BASE, artists=["李小華"]))
        self.assertEqual(d["differs"], ["artists"])


class DuplicateDiffGuardWiringTests(_Guard):
    """Item 8: the diff reaches the existing guard's refusal and a read-only
    dry-run report, in the real-format seed (FinalGapCheckTests' rows)."""
    squash_merge_batch = BatchTests.squash_merge_batch
    tip = FinalGapCheckTests.tip
    mint_commits = FinalGapCheckTests.mint_commits
    assert_zero_action = FinalGapCheckTests.assert_zero_action
    def setUp(self):
        super().setUp()
        _seed_real_format(self.s.work)

    @staticmethod
    def key3(row, **over):
        return dict({k: row[k] for k in ("museum", "title_zh", "dates")}, **over)

    def test_fuzzy_refusal_carries_field_by_field_diff(self):
        items = items_for(1, "b300") + [{"key": "02", "payload": self.key3(ROW_UNRELATED, title_zh="無関係の現行展。")}]
        mc = self.squash_merge_batch(300, items)
        caught = {}

        def run():
            try:
                mint_final(self.s.clone("m300"), 300, merge_record(300, mc))
            except LikelyDuplicateRequiresReviewError as e:
                caught["e"] = e
                raise
        self.assert_zero_action(LikelyDuplicateRequiresReviewError, run)
        [entry] = caught["e"].duplicate_diffs
        self.assertEqual((entry["key"], entry["label"], entry["file"], entry["index"], entry["confirmed"]),
                         ("02", "fuzzy_match_candidate", "manual_exhibitions.json", 0, False))
        self.assertEqual(entry["diff"]["differs"], ["title_zh"])
        self.assertEqual(entry["diff"]["same"], ["museum", "dates"])
        self.assertIn("DIFFERS           title_zh: new='無関係の現行展。' candidate='無関係の現行展'", str(caught["e"]))

    def test_exact_refusal_against_archive_shows_identical_diff(self):
        mc = self.squash_merge_batch(301, [{"key": "01", "payload": self.key3(ROW_ARCHIVED)}])
        caught = {}

        def run():
            try:
                mint_final(self.s.clone("m301"), 301, merge_record(301, mc))
            except UnregisteredDuplicateRefused as e:
                caught["e"] = e
                raise
        self.assert_zero_action(UnregisteredDuplicateRefused, run)
        [entry] = caught["e"].duplicate_diffs
        self.assertEqual((entry["file"], entry["label"]), ("archive.json", "exact_match_candidate"))
        self.assertEqual(entry["diff"]["differs"], [])
        self.assertEqual(entry["diff"]["only_in_candidate"], ["status"])
        self.assertFalse(entry["diff"]["substantive"])

    def test_formatting_only_near_duplicate_is_labelled_as_such(self):
        mc = self.squash_merge_batch(302, [{"key": "01", "payload": self.key3(ROW_UNRELATED, title_zh="無関係の現行展 ")}])
        caught = {}

        def run():
            try:
                mint_final(self.s.clone("m302"), 302, merge_record(302, mc))
            except LikelyDuplicateRequiresReviewError as e:
                caught["e"] = e
                raise
        self.assert_zero_action(LikelyDuplicateRequiresReviewError, run)
        d = caught["e"].duplicate_diffs[0]["diff"]
        self.assertEqual((d["formatting_only"], d["differs"], d["substantive"]), (["title_zh"], [], False))
        self.assertIn("substantive difference: NO", str(caught["e"]))

    def test_dry_run_report_shows_diff_for_confirmed_item_and_is_read_only(self):
        items = [{"key": "01", "payload": self.key3(ROW_UNRELATED, title_zh="無関係の現行展。"), "duplicate_review_confirmed": True},
                 {"key": "02", "payload": {"museum": "z9", "title_zh": "完全新規", "dates": "2027.05.01 - 2027.06.01"}}]
        c = self.s.clone("dry")
        before = {p: (c / p).read_bytes() for p in ("manual_exhibitions.json", "archive.json", "registry.json")}
        report = duplicate_guard_report(items, c / "manual_exhibitions.json", c / "archive.json")
        self.assertEqual({p: (c / p).read_bytes() for p in before}, before, "report is read-only")
        self.assertEqual([(e["key"], e["confirmed"]) for e in report], [("01", True)], "new item has no candidate")
        self.assertIn("duplicate_review_confirmed in reviewed file: yes", report[0]["text"])
        guard_against_unregistered_rows(items, c / "manual_exhibitions.json", c / "archive.json")  # confirmed -> passes

    def test_dates_or_venue_only_difference_is_not_surfaced_by_guard_LIMITATION(self):
        """describe_duplicate_diff() handles these, but PR #166's detector
        (unchanged) requires equal museum AND dates for a fuzzy match, so the
        guard never reports them; they are only caught by human review."""
        c = self.s.clone("lim")
        for payload in (self.key3(ROW_UNRELATED, dates="2027.01.01 - 2027.03.31"),
                        self.key3(ROW_UNRELATED, museum="u9")):
            self.assertEqual(duplicate_guard_report([{"key": "01", "payload": payload}],
                                                    c / "manual_exhibitions.json", c / "archive.json"), [])


class PublicPermissionCheckTests(_Guard):
    """6.3: token-free merger-permission check from unauthenticated public API shapes."""
    tip = FinalGapCheckTests.tip
    mint_commits = FinalGapCheckTests.mint_commits
    assert_zero_action = FinalGapCheckTests.assert_zero_action
    merge_pr = OwnerDecisionTests.merge_pr
    def setUp(self):
        super().setUp()
        _seed_real_format(self.s.work)
    NOON = datetime(2026, 12, 10, 3, 0, tzinfo=timezone.utc)

    def _merged(self, pr, method="squash"):
        return self.merge_pr(pr, [{f"{PENDING_DIR}batch-{pr}.json": items_for(1, f"b{pr}")}], method)

    def test_owner_merge_derives_admin_and_mints_without_any_token(self):
        pr = 400
        mc, head = self._merged(pr)
        fetch = fake_public_api(mc=mc, head=head, pr_number=pr)
        rec = merge_record_from_public_api(fetch, "owner-login", "repo", pr)
        self.assertEqual((rec["merged_by"], rec["merged_by_permission"], rec["permission_basis"]),
                         ("owner-login", "admin", "public-api:owner-of-user-repo"))
        self.assertEqual((rec["head_sha"], rec["merge_commit_sha"]), (head, mc))
        self.assertFalse([p for p in fetch.calls if "collaborators" in p], "no permission endpoint is called")
        recs, res = mint_owner(self.s.clone("m400"), pr, rec, now_utc=self.NOON)
        self.assertEqual((res["status"], len(recs)), ("pushed", 1))

    def test_real_shape_of_pr_166_derives_owner_admin(self):
        """Values copied from the real unauthenticated responses (2026-12-10)."""
        mc, head = "f4086ea120080f7e039ce6efa84dc443c5594c90", "5bd28aae2f2255fdfbf3c0ed3a51ef06d1314573"
        fetch = fake_public_api("taiwan-chodofu", 272108177, mc=mc, head=head, pr_number=166)
        rec = merge_record_from_public_api(fetch, "taiwan-chodofu", "repo", 166)
        self.assertEqual((rec["merged_by"], rec["merged_by_permission"]), ("taiwan-chodofu", "admin"))

    def test_every_undeterminable_or_inconsistent_case_fails_closed(self):
        pr = 401
        mc, head = self._merged(pr)
        collaborator = {"login": "helper", "id": 2002, "type": "User"}
        bot = {"login": "owner-login", "id": 1001, "type": "Bot"}
        renamed_impostor = {"login": "owner-login", "id": 9999, "type": "User"}
        app = {"slug": "x"}
        cases = [
            ({"private": True}, PermissionUndeterminable),
            ({"owner_type": "Organization"}, PermissionUndeterminable),
            ({"merger": collaborator}, PermissionUndeterminable),
            ({"merger": renamed_impostor}, PermissionUndeterminable),
            ({"merger": bot}, UnauthorizedApprover),
            ({"merged": False}, MissingApproval),
            ({"base_ref": "release"}, AmbiguousApproval),
            ({"events": []}, AmbiguousApproval),
            ({"events": [{"event": "merged", "actor": collaborator, "commit_id": mc, "performed_via_github_app": None}]},
             AmbiguousApproval),
            ({"events": [{"event": "merged", "actor": {"id": 1001}, "commit_id": head, "performed_via_github_app": None}]},
             AmbiguousApproval),
            ({"verified": False}, AmbiguousApproval),
            ({"committer": "owner-login"}, AmbiguousApproval),
            ({"fail_path": "/repos/owner-login/repo/pulls/401"}, PublicApiUnavailable),
            ({"fail_path": "/repos/owner-login/repo/issues/401/events"}, PublicApiUnavailable),
        ]
        for over, exc in cases:
            with self.subTest(over=over):
                fetch = fake_public_api(mc=mc, head=head, pr_number=pr, **over)
                self.assert_zero_action(exc, lambda f=fetch: mint_owner(
                    self.s.clone(f"m{os.urandom(3).hex()}"), pr, merge_record_from_public_api(f, "owner-login", "repo", pr),
                    now_utc=self.NOON))
        # merged via a GitHub App: derivation passes it through, verify_batch_merge() refuses it
        fetch = fake_public_api(mc=mc, head=head, pr_number=pr, events=[
            {"event": "merged", "actor": {"login": "owner-login", "id": 1001, "type": "User"}, "commit_id": mc,
             "performed_via_github_app": app}])
        self.assert_zero_action(UnauthorizedApprover, lambda: mint_owner(
            self.s.clone("mapp"), pr, merge_record_from_public_api(fetch, "owner-login", "repo", pr), now_utc=self.NOON))


if __name__ == "__main__":
    unittest.main()
