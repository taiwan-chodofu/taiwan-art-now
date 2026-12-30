"""Reviewed home of the editorial-approval / batch-mint logic used by
scripts/exhibition_identity_editorial_pilot.py.

Promoted VERBATIM (no behaviour change) from the test-local prototype in
tests/test_exhibition_identity_editorial_approval_verification.py, which now imports
these names back from here so the existing tests keep exercising the same code.
SCRATCH/REVIEW ONLY: nothing here is wired to the real registry, a production writer
or any workflow; WRITER_RETIRED is untouched. The one intended behaviour change
relative to the prototype is in mint_final(): the publication file is now staged by
commit_and_push(extra_paths=...) in the same `git add` as the registry instead of by
the test-local stage_manual_too() wrapper.
"""
import difflib
import hashlib
import json
import os
import re
import subprocess
import tempfile
import unicodedata
import warnings
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from scripts.exhibition_identity import valid_id
from scripts.exhibition_identity_commit_with_retry import attempt_with_retry
from scripts.exhibition_identity_git_commit import assert_worktree_clean
from scripts.exhibition_identity_lifecycle import (
    CorruptIdempotencyRecordError,
    LikelyDuplicateRequiresReviewError,
    _detect_likely_duplicate,
    _scan_for_orphaned_idempotency_fields,
    build_add_mutate,
)

POLICY = {"approvers": frozenset({"owner-login"}), "write_permissions": frozenset({"admin", "maintain", "write"})}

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

def project_manual(manual_path, records):
    """Publication rows for editorially-approved records are a deterministic
    projection of the registry: append a row for every approved record not yet
    present by exhibition_id. Legacy rows (no exhibition_id) are untouched."""
    rows = json.loads(Path(manual_path).read_text(encoding="utf-8"))
    present = {r.get("exhibition_id") for r in rows if r.get("exhibition_id")}
    changed = False
    for rec in records:
        if rec.get("editorial_approval") and rec["exhibition_id"] not in present:
            rows.append(publication_row(rec))
            changed = True
    if changed:
        atomic_write_json(manual_path, rows)

BATCH_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")

class EditorialConsistencyError(ApprovalRejected):
    """A registry (or a mutation result) violates the editorial invariant of design section 6.1: a record
    carries an `editorial_approval` stamp if and only if its `create_request_id` is an `editorial:` id, and
    every stamp is well-formed. This is a DEFINITE finding about records we hold -- never "could not tell"
    (that is the pilot's separate "unknown" state). `.violations` lists every finding."""
    def __init__(self, violations):
        self.violations = list(violations)
        super().__init__("editorial consistency violated: " + "; ".join(self.violations[:20])
                         + (f" (+{len(self.violations) - 20} more)" if len(self.violations) > 20 else ""))

_BATCH_ID_RE = re.compile(r"github_pr:[1-9][0-9]{0,9}")          # verify_batch_merge: f"github_pr:{pr_number}"
_DIGEST_RE = re.compile(r"[0-9a-f]{64}")                          # batch_sha256 hexdigest (same schema as the lifecycle fingerprint)
_COMMIT_RE = re.compile(r"[0-9a-f]{40}")                          # git merge commit sha
_STAMP_FIELDS = ("batch_id", "merge_commit", "merged_by", "batch_sha256", "submission_id")


def scan_editorial_consistency(records):
    """Pure, read-only. Returns None when consistent, raises EditorialConsistencyError listing every violation.
    Presence is tested with key membership and types are validated explicitly: an empty/None/{}/non-dict
    stamp is a PRESENT stamp that fails validation -- it can never pass as "absent" through truthiness.
    Legacy records (no stamp, no `editorial:` id) are untouched by every rule."""
    bad, by_batch, by_commit, by_batch_field = [], {}, {}, {}
    if not isinstance(records, list):
        raise EditorialConsistencyError([f"records is {type(records).__name__}, not a list"])
    for i, r in enumerate(records):
        if not isinstance(r, dict):
            bad.append(f"record #{i}: not an object")
            continue
        who = f"record #{i} ({r.get('exhibition_id')!r})"
        has_stamp = "editorial_approval" in r
        cid = r.get("create_request_id")
        is_ed = isinstance(cid, str) and cid.startswith("editorial:")
        if has_stamp and not is_ed:
            bad.append(f"{who}: has editorial_approval but create_request_id {cid!r} is not an editorial: id")
        if is_ed and not has_stamp:
            bad.append(f"{who}: editorial: create_request_id {cid!r} without editorial_approval")
        if not has_stamp:
            continue
        ea = r["editorial_approval"]
        if not isinstance(ea, dict):
            bad.append(f"{who}: editorial_approval is {type(ea).__name__}, not an object")
            continue
        for f in _STAMP_FIELDS:
            if not isinstance(ea.get(f), str) or not ea[f].strip():
                bad.append(f"{who}: editorial_approval.{f} missing or not a non-empty string")
        bid, digest, mc = ea.get("batch_id"), ea.get("batch_sha256"), ea.get("merge_commit")
        if isinstance(bid, str) and not _BATCH_ID_RE.fullmatch(bid):
            bad.append(f"{who}: batch_id {bid!r} is not github_pr:<number>")
        if isinstance(digest, str) and not _DIGEST_RE.fullmatch(digest):
            bad.append(f"{who}: batch_sha256 is not 64 lowercase hex")
        if isinstance(mc, str) and not _COMMIT_RE.fullmatch(mc):
            bad.append(f"{who}: merge_commit is not 40 lowercase hex")
        if is_ed and isinstance(bid, str):
            rest = cid[len("editorial:"):]
            want_prefix = bid + "/"
            key = rest[len(want_prefix):] if rest.startswith(want_prefix) else None
            if key is None or not BATCH_KEY_RE.fullmatch(key):
                bad.append(f"{who}: create_request_id {cid!r} does not match editorial:{bid}/<key>")
            elif ea.get("submission_id") != f"{bid}/{key}":
                bad.append(f"{who}: submission_id {ea.get('submission_id')!r} != {bid}/{key}")
        if isinstance(bid, str) and isinstance(digest, str):
            by_batch.setdefault(bid, set()).add(digest)
        if isinstance(bid, str):  # ONE merge = ONE merge commit and ONE merger, for every record of the batch
            for f in ("merge_commit", "merged_by"):
                if isinstance(ea.get(f), str):
                    by_batch_field.setdefault((bid, f), set()).add(ea[f])
        if isinstance(mc, str) and isinstance(bid, str):
            by_commit.setdefault(mc, set()).add(bid)
    for bid, digests in by_batch.items():
        if len(digests) > 1:
            bad.append(f"batch {bid}: records disagree on batch_sha256 ({len(digests)} different digests)")
    for (bid, f), vals in sorted(by_batch_field.items()):
        if len(vals) > 1:
            bad.append(f"batch {bid}: records disagree on {f} ({len(vals)} different values)")
    for mc, bids in by_commit.items():
        if len(bids) > 1:
            bad.append(f"merge_commit {mc[:10]} is stamped on more than one batch ({sorted(bids)}): replayed approval")
    if bad:
        raise EditorialConsistencyError(bad)


def scan_registry_integrity(records):
    """Pure, read-only. The editorial scan PLUS the registry-wide invariants it does not own: every
    `exhibition_id` is a valid UUIDv4 and unique, and `create_request_id` is unique and travels with its
    fingerprint (the lifecycle's own scan, reused, not re-implemented). Raises EditorialConsistencyError
    listing every violation; returns None when consistent."""
    bad = []
    try:
        scan_editorial_consistency(records)
    except EditorialConsistencyError as e:
        bad.extend(e.violations)
    if isinstance(records, list):
        seen = {}
        for i, r in enumerate(records):
            if not isinstance(r, dict):
                continue  # already reported by the editorial scan
            eid = r.get("exhibition_id")
            if not valid_id(eid):
                bad.append(f"record #{i}: exhibition_id missing or invalid ({eid!r})")
            elif eid in seen:
                bad.append(f"record #{i}: duplicate exhibition_id {eid!r} (also record #{seen[eid]})")
            else:
                seen[eid] = i
        try:
            _scan_for_orphaned_idempotency_fields([r for r in records if isinstance(r, dict)])
        except CorruptIdempotencyRecordError as e:
            bad.append(f"idempotency fields: {e}")
    if bad:
        raise EditorialConsistencyError(bad)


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
        scan_editorial_consistency(records)  # BEFORE mutation: never build on a registry that already violates 6.1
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
        scan_editorial_consistency(out)  # AFTER mutation, BEFORE the publication projection writes anything
        project(manual_path, out)
        return out
    return mutate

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

# PROPOSAL (isolated prototype): ONE shared definition of what an approved record publishes. Every field is
# copied from the approved payload (bound by batch_sha256); nothing is invented at mint time.
PUBLICATION_FIELDS = ("museum", "title_zh", "title_en", "title_ja", "dates", "location", "link",
                      "description", "description_en", "description_ja", "artists", "curator", "added_at")
REQUIRED_PUBLICATION = ("museum", "title_zh", "dates", "link", "added_at")   # validate_exhibitions.py required + added_at
RECORD_ONLY_KEYS = frozenset(("exhibition_id", "slugs", "create_request_id", "create_request_fingerprint",
                              "source", "editorial_approval", "identity_lifecycle"))

class IncompletePublicationPayload(ApprovalRejected):
    """The approved payload cannot be published as-is (a required field is missing/empty, or it carries a key
    that is neither published nor record-only). Raised BEFORE anything is written; never auto-filled."""

def publication_row(rec):
    bad = [k for k in REQUIRED_PUBLICATION if not (isinstance(rec.get(k), str) and rec[k].strip())]
    extra = sorted(k for k in rec if k not in PUBLICATION_FIELDS and k not in RECORD_ONLY_KEYS)
    if bad or extra:
        raise IncompletePublicationPayload(f"required field(s) missing/empty: {bad}; unpublishable key(s): {extra}")
    row = {k: rec[k] for k in PUBLICATION_FIELDS if k in rec}
    row["exhibition_id"] = rec["exhibition_id"]
    return row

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
            doc["exhibitions"].append(publication_row(rec))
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
    # Strict preflight BEFORE `merge --ff-only` and any mutation: anything dirty here is someone's work that the
    # retry loop's `reset --hard` would destroy. transaction()'s own sidecars are ours and may be left over.
    assert_worktree_clean(runner(clone), allowed=[clone / "registry.json.lock", clone / "registry.json.backup"])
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
    run = runner(clone)
    if run_wrap:
        run = run_wrap(run)
    result = attempt_with_retry(clone / "registry.json", mutate,
                                message or f"identity: create batch {approval['batch_id']}", run=run,
                                max_attempts=max_attempts, extra_paths=[manual], strict_staging=True)
    return captured["records"], dict(result, bases=attempts_seen)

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
        "merged_by_id": merger["id"], "merged_by_permission": "admin",  # derived: owner of a public user-owned repo
        "permission_basis": "public-api:owner-of-user-repo",
        "performed_via_github_app": ev.get("performed_via_github_app"),
        "merge_commit_sha": mc, "head_sha": (pr.get("head") or {}).get("sha"), "merged_at": pr.get("merged_at"),
    }
