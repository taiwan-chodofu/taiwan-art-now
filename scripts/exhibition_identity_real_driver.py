"""REVIEW-ONLY, INERT. Minimal real-layout driver for ONE genuinely new exhibition (design: CC2GPT-0030).

Nothing imports this module, there is no CLI and no workflow references it. It never pushes to main, never
runs `git reset`/`git clean`, never retries blindly, and works ONLY in a fresh, empty directory it clones itself
(so unrelated and ignored files cannot exist there). It builds ONE local commit on a `mint/...` branch whose
diff is exactly an append to exhibition_identity_registry.json + manual_exhibitions.json; `publish()` can push
that branch (never main) and only after the base, the approval and the diff are re-verified AND the branch
protection is shown to require up-to-date checks. Creating the PR and merging it are separate owner acts that
this module does not perform. The scratch pilot (exhibition_identity_editorial_pilot) keeps refusing the real
layout; this driver does the opposite and refuses the scratch layout. WRITER_RETIRED is untouched.
"""
import json
import os
import subprocess
from copy import deepcopy
from pathlib import Path

from scripts import exhibition_identity_editorial_approval as ap
from scripts import exhibition_identity_editorial_pilot as pilot
from scripts.exhibition_identity import valid_id
from scripts.exhibition_identity_git_commit import StagingGuardError, staged_names, worktree_changed_paths
from scripts.exhibition_identity_transaction import transaction

REAL_REGISTRY = "exhibition_identity_registry.json"
SCRATCH_REGISTRY = "registry.json"
MANUAL, ARCHIVE, MUSEUMS = "manual_exhibitions.json", "archive.json", "museums_master.json"
SIDECARS = (REAL_REGISTRY + ".lock", REAL_REGISTRY + ".backup")  # transaction()'s own, untracked, never committed
REAL_OWNER_LOGIN = "taiwan-chodofu"
REAL_POLICY = {"approvers": frozenset({REAL_OWNER_LOGIN}), "write_permissions": ap.POLICY["write_permissions"]}
REAL_PERMISSION_BASIS = "public-api:owner-of-user-repo"  # the only evidence merge_record_from_public_api() emits
MAX_ITEMS = 1
BRANCH_PREFIX = "mint/"
COMMIT_IDENTITY = ("-c", "user.name=taiwan-chodofu", "-c", "user.email=ucyuu.no.arukikata@gmail.com")


class DriverRefused(ap.ApprovalRejected):
    """Known refusal; nothing was pushed."""


class WrongLayout(DriverRefused):
    pass


class DiffViolation(DriverRefused):
    pass


class StaleBase(DriverRefused):
    """origin/main moved (or the approval/diff no longer verifies): fail closed, rebuild in a NEW directory."""


class ProtectionUnverified(DriverRefused):
    pass


class LocalFailure(DriverRefused):
    """A local git step failed BEFORE any push: a known local state, not an unknown remote outcome."""


class PushRejected(DriverRefused):
    """The remote answered with a definite non-fast-forward / fetch-first refusal of the branch."""


class PushOutcomeUnknown(DriverRefused):
    """The push errored and the remote could not be read: do NOT assume either outcome and do NOT retry."""


def _git(run, *args, check=True):
    r = run(["git", *args], check=False)
    if check and r.returncode != 0:
        raise LocalFailure(f"git {' '.join(args[:2])} failed (rc={r.returncode}): {(r.stderr or '').strip()[:300]}")
    return r


def _out(run, *args):
    return _git(run, *args).stdout.strip()


def branch_name(batch_id):
    return BRANCH_PREFIX + batch_id.replace(":", "-")


def _show_json(run, rev, path):
    return json.loads(_git(run, "show", f"{rev}:{path}").stdout)


# ------------------------------------------------------------------ pure diff check
def verify_exact_append(old_reg, new_reg, old_manual, new_manual, old_archive, new_archive):
    """Pure. Raises DiffViolation unless the change is EXACTLY: one record appended to the registry (all existing
    records byte-identical, in order), one row appended at the END of manual (all existing rows identical, no
    other key of the document changed), the row carrying that record's id, and archive untouched."""
    bad = []
    if not (isinstance(old_reg, list) and isinstance(new_reg, list)):
        raise DiffViolation("registry is not a list")
    if new_reg[:len(old_reg)] != old_reg:
        bad.append("an existing registry record was changed, removed or reordered")
    if len(new_reg) != len(old_reg) + 1:
        bad.append(f"registry grew by {len(new_reg) - len(old_reg)} records, expected exactly 1")
    rec = new_reg[-1] if len(new_reg) > len(old_reg) else None
    if rec is not None:
        old_ids = {r.get("exhibition_id") for r in old_reg}
        if not valid_id(rec.get("exhibition_id")) or rec.get("exhibition_id") in old_ids:
            bad.append("new record has a missing/invalid/duplicate exhibition_id")
        if "editorial_approval" not in rec or not str(rec.get("create_request_id", "")).startswith("editorial:"):
            bad.append("new record is not an editorial-approved record")
    om, nm = old_manual["exhibitions"], new_manual["exhibitions"]
    if {k: v for k, v in new_manual.items() if k != "exhibitions"} != {k: v for k, v in old_manual.items() if k != "exhibitions"}:
        bad.append("manual_exhibitions.json: a top-level key other than `exhibitions` changed")
    if nm[:len(om)] != om:
        bad.append("manual_exhibitions.json: an existing row was changed, removed or reordered (appends go at the END)")
    if len(nm) != len(om) + 1:
        bad.append(f"manual_exhibitions.json grew by {len(nm) - len(om)} rows, expected exactly 1")
    elif rec is not None:
        row = nm[-1]
        if row.get("exhibition_id") != rec.get("exhibition_id"):
            bad.append("appended manual row does not carry the new record's exhibition_id")
        for k in ("museum", "title_zh", "dates"):
            if row.get(k) != rec.get(k):
                bad.append(f"appended manual row differs from the record on {k}")
    if new_archive != old_archive:
        bad.append("archive.json changed (it must not)")
    if bad:
        raise DiffViolation("; ".join(bad))


# ------------------------------------------------------------------ branch protection
def require_up_to_date_protection(protection):
    """`protection` = parsed GET /branches/main/protection, or None when it could not be read (the token used
    for review cannot read it). Fails closed unless it provably forces PR branches to be up to date with main."""
    if not isinstance(protection, dict):
        raise ProtectionUnverified("branch protection is unreadable/absent: cannot guarantee up-to-date merges")
    rsc = protection.get("required_status_checks")
    if not isinstance(rsc, dict) or rsc.get("strict") is not True:
        raise ProtectionUnverified("required_status_checks.strict is not true: a stale branch could merge")
    if not (rsc.get("contexts") or rsc.get("checks")):
        raise ProtectionUnverified("no required status checks are configured")
    if (protection.get("allow_force_pushes") or {}).get("enabled") is True:
        raise ProtectionUnverified("force pushes are allowed on main")


# ------------------------------------------------------------------ build (local only)
def _fresh_clone(origin, workdir):
    workdir = Path(workdir)
    if workdir.exists() and any(workdir.iterdir()):
        raise DriverRefused(f"{workdir} is not empty: the driver only works in a fresh empty directory and touches nothing else")
    workdir.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["git", "clone", "--quiet", str(origin), str(workdir)], capture_output=True, text=True)
    if r.returncode != 0:
        raise LocalFailure(f"git clone failed: {(r.stderr or '').strip()[:300]}")


def build_mint_branch(origin, workdir, pr, record, *, run_wrap=None, policy=REAL_POLICY):
    """Clone `origin` into the EMPTY `workdir`, verify the approval, and create ONE local commit on mint/<batch>."""
    workdir = Path(workdir)
    _fresh_clone(origin, workdir)
    run = (lambda args, check=False: subprocess.run(args, cwd=workdir, check=check, capture_output=True, text=True))
    if run_wrap:
        run = run_wrap(run)
    if (workdir / SCRATCH_REGISTRY).exists() or not (workdir / REAL_REGISTRY).exists() or not (workdir / MANUAL).exists():
        raise WrongLayout("not the real layout (needs exhibition_identity_registry.json + manual_exhibitions.json and no scratch registry.json)")
    if _out(run, "rev-parse", "--abbrev-ref", "HEAD") != "main":
        raise WrongLayout("the clone is not on main")
    if _git(run, "status", "--porcelain", "--ignored").stdout.strip():
        raise DriverRefused("fresh clone is not pristine (status --ignored is not empty)")
    base = _out(run, "rev-parse", "HEAD")
    if record.get("permission_basis") != REAL_PERMISSION_BASIS:
        raise ap.UnauthorizedApprover("merge record was not derived from the public API (permission_basis)")
    items, approval = ap.verify_batch_merge(workdir, record, pr, policy=policy)
    if len(items) != MAX_ITEMS:
        raise DriverRefused(f"this driver mints exactly {MAX_ITEMS} new exhibition per batch (got {len(items)})")
    batch_id = approval["batch_id"]
    reg_before = _show_json(run, "HEAD", REAL_REGISTRY)["exhibitions"]
    prefix = f"editorial:{batch_id}/"
    if any(str(r.get("create_request_id", "")).startswith(prefix) for r in reg_before):
        return {"status": "already_minted", "base": base, "binding": approval}  # replay: nothing to build, nothing written
    man_before, arc_before = _show_json(run, "HEAD", MANUAL), (_show_json(run, "HEAD", ARCHIVE) if (workdir / ARCHIVE).exists() else None)
    gate = pilot.make_override_gate(str(workdir / MUSEUMS), str(workdir / MANUAL), str(workdir / ARCHIVE)) if (workdir / MUSEUMS).exists() else None
    manual, archive, captured = workdir / MANUAL, workdir / ARCHIVE, {}
    inner = ap.build_batch_mint_mutate(items, approval, manual, captured,
                                       project=lambda mp, recs: ap.project_manual_real(mp, recs, archive))

    def mutate(records):
        if gate is not None:
            gate(items, records)
        ap.guard_against_unregistered_rows(items, manual, archive)
        return inner(records)
    _git(run, "checkout", "-q", "-b", branch_name(batch_id))
    transaction(workdir / REAL_REGISTRY, mutate)
    reg_after = json.loads((workdir / REAL_REGISTRY).read_text(encoding="utf-8"))["exhibitions"]
    man_after = json.loads(manual.read_text(encoding="utf-8"))
    arc_after = json.loads(archive.read_text(encoding="utf-8")) if archive.exists() else None
    verify_exact_append(reg_before, reg_after, man_before, man_after, arc_before, arc_after)
    ap.scan_registry_integrity(reg_after)
    changed = {p for p in worktree_changed_paths(run) if p not in SIDECARS}
    if changed != {REAL_REGISTRY, MANUAL}:
        raise DiffViolation(f"changed paths {sorted(changed)} != exactly [{REAL_REGISTRY}, {MANUAL}]")
    _git(run, "add", REAL_REGISTRY, MANUAL)
    if staged_names(run) != {REAL_REGISTRY, MANUAL}:
        raise StagingGuardError("staged set is not exactly the two files")
    c = run(["git", *COMMIT_IDENTITY, "commit", "-q", "-m", f"identity: create batch {batch_id}"], check=False)
    if c.returncode != 0:
        raise LocalFailure(f"git commit failed (rc={c.returncode}); NOTHING was pushed; the directory is left as is: {(c.stderr or '').strip()[:300]}")
    return {"status": "built", "workdir": str(workdir), "branch": branch_name(batch_id), "base": base,
            "commit": _out(run, "rev-parse", "HEAD"), "binding": approval, "record": record,
            "records": captured["records"], "added": {"registry": 1, "manual": 1}}


# ------------------------------------------------------------------ publish (branch only, never main)
def _remote_branch_sha(run, branch):
    r = run(["git", "ls-remote", "--heads", "origin", f"refs/heads/{branch}"], check=False)
    if r.returncode != 0 or not isinstance(r.stdout, str):
        return "unreadable"
    line = r.stdout.strip()
    return line.split()[0] if line else None


def publish(report, *, protection, run_wrap=None, policy=REAL_POLICY, allow_publish=False):
    """Revalidate EXACT base, approval and diff, require up-to-date protection, then push ONE branch, ONCE.
    No retry of any kind: a stale base, a rejection or an unknown outcome is surfaced, never worked around."""
    if not allow_publish:
        raise DriverRefused("publish() needs allow_publish=True, which only a separate explicit owner GO may set")
    if report.get("status") != "built":
        raise DriverRefused(f"nothing to publish (status={report.get('status')})")
    branch, workdir = report["branch"], Path(report["workdir"])
    if branch == "main" or not branch.startswith(BRANCH_PREFIX):
        raise DriverRefused("only mint/* branches may be pushed, never main")
    require_up_to_date_protection(protection)
    run = (lambda args, check=False: subprocess.run(args, cwd=workdir, check=check, capture_output=True, text=True))
    if run_wrap:
        run = run_wrap(run)
    _git(run, "fetch", "-q", "origin")
    if _out(run, "rev-parse", "origin/main") != report["base"]:
        raise StaleBase("origin/main moved since the branch was built (a concurrent archive run, mint or merge): rebuild in a NEW directory")
    if _out(run, "rev-parse", "HEAD") != report["commit"] or _out(run, "rev-parse", "HEAD^") != report["base"]:
        raise StaleBase("the local commit is not the one that was built on the verified base")
    ap.verify_batch_merge(workdir, report["record"], int(report["binding"]["batch_id"].split(":")[1]), policy=policy)
    names = set(_git(run, "diff", "--name-only", "origin/main", "HEAD").stdout.split())
    if names != {REAL_REGISTRY, MANUAL}:
        raise DiffViolation(f"branch differs from origin/main in {sorted(names)}")
    verify_exact_append(_show_json(run, "origin/main", REAL_REGISTRY)["exhibitions"], _show_json(run, "HEAD", REAL_REGISTRY)["exhibitions"],
                        _show_json(run, "origin/main", MANUAL), _show_json(run, "HEAD", MANUAL),
                        _show_json(run, "origin/main", ARCHIVE), _show_json(run, "HEAD", ARCHIVE))
    existing = _remote_branch_sha(run, branch)
    if existing == report["commit"]:
        return {"status": "already_published", "branch": branch, "commit": report["commit"]}
    if existing is not None:
        raise PushRejected(f"remote branch {branch} already exists at {existing}: refusing to touch it")
    p = run(["git", "push", "--porcelain", "origin", f"HEAD:refs/heads/{branch}"], check=False)
    out = (p.stdout or "") if isinstance(p.stdout, str) else ""
    if p.returncode == 0 and any(l.startswith(("*", " ", "=")) and branch in l for l in out.splitlines()):
        return {"status": "pushed", "branch": branch, "commit": report["commit"], "pr_body": render_pr_body(report)}
    if any(l.startswith("!") and "[rejected]" in l and ("fetch first" in l or "non-fast-forward" in l) for l in out.splitlines()):
        raise PushRejected(f"remote rejected {branch} as non-fast-forward; no retry")
    seen = _remote_branch_sha(run, branch)  # ambiguous error: ask the remote, do not guess
    if seen == report["commit"]:
        return {"status": "landed_despite_error", "branch": branch, "commit": report["commit"], "pr_body": render_pr_body(report)}
    if seen == "unreadable":
        raise PushOutcomeUnknown(f"push errored (rc={p.returncode}) and the remote could not be read: outcome UNKNOWN; do not retry; a human must check {branch}")
    raise PushOutcomeUnknown(f"push errored (rc={p.returncode}); remote {branch} is {'absent' if seen is None else 'at ' + seen} at this moment; "
                             "not retried (it may still land if the transport was merely slow)")


def render_pr_body(report):
    b = report["binding"]
    return (f"Mint PR for {b['batch_id']} (ONE new exhibition).\n\nbase main: {report['base']}\nhead: {report['commit']}\n"
            f"approval merge_commit: {b['merge_commit']} merged_by: {b['merged_by']} batch_sha256: {b['batch_sha256']}\n"
            f"diff: exactly {REAL_REGISTRY} (+1 record) and {MANUAL} (+1 row at the end); {ARCHIVE} untouched.\n"
            "Merge ONLY if the branch is up to date with main (required by branch protection); otherwise close and rebuild.")
