"""REVIEW-ONLY, INERT. Minimal real-layout driver for ONE genuinely new exhibition (design: CC2GPT-0030;
acceptance corrections: CC2GPT-0032, owner GO 2026-12-13).

Nothing imports this module, there is no CLI and no workflow references it. It never pushes to main, never
runs `git reset`/`git clean`, never retries blindly, and works ONLY in a fresh, empty directory it clones itself
(so unrelated and ignored files cannot exist there). It builds ONE local commit on a `mint/...` branch whose
diff is exactly an append to exhibition_identity_registry.json + manual_exhibitions.json; `publish()` can push
that branch (never main) only after it has RE-DERIVED, from the injected `fetch`, the merge evidence and the
branch-protection/ruleset evidence, re-verified the exact base, the approved payload binding and the diff, and
bound the destination to the canonical repository. Creating the PR and merging it are separate owner acts;
`verify_mint_pr()` / `verify_merged_result()` check the PR head/base before the merge and the merged tree after.

`fetch(path) -> parsed JSON` (the same contract as merge_record_from_public_api) is a CALLER-SUPPLIED
transport. Tests inject fixtures; a fixture is NOT production evidence. Branch protection and rulesets are not
readable without an owner-authenticated fetch, so without one `publish()` stays fail-closed. The scratch pilot
(exhibition_identity_editorial_pilot) keeps refusing the real layout; this driver does the opposite and refuses
the scratch layout. WRITER_RETIRED is untouched.
"""
import json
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
REAL_OWNER_ID = 272108177
REAL_REPO = "taiwan-art-now"
REAL_URLS = frozenset({"https://github.com/taiwan-chodofu/taiwan-art-now", "https://github.com/taiwan-chodofu/taiwan-art-now.git"})
REAL_POLICY = {"approvers": frozenset({REAL_OWNER_LOGIN}), "write_permissions": ap.POLICY["write_permissions"]}
REAL_PERMISSION_BASIS = "public-api:owner-of-user-repo"  # the only evidence merge_record_from_public_api() emits
MAX_ITEMS = 1
BRANCH_PREFIX = "mint/"
COMMIT_IDENTITY = ("-c", "user.name=taiwan-chodofu", "-c", "user.email=ucyuu.no.arukikata@gmail.com")
ACCEPTED_MERGE_METHODS = ("squash", "merge")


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


class ReplayMismatch(DriverRefused):
    """The batch looks (partly) minted on main but does not match the approved batch exactly."""


class WrongDestination(DriverRefused):
    """The clone source / effective fetch or push URL is not the canonical repository, or a URL rewrite exists."""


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


def _envelope(doc):
    return {k: v for k, v in doc.items() if k != "exhibitions"}


def _norm_url(u):
    return str(u).rstrip("/")


# ------------------------------------------------------------------ destination binding (fix 6)
def check_rewrites(run):
    """Refuse outright when ANY url.<base>.insteadOf / pushInsteadOf exists in any config scope visible from this
    working directory: a rewrite can silently redirect a fetch or push away from what `remote -v` reports."""
    r = run(["git", "config", "--get-regexp", r"^url\..*\.(insteadof|pushinsteadof)$"], check=False)
    if r.returncode == 0:
        raise WrongDestination("a url.*.insteadOf/pushInsteadOf rewrite is configured: " + (r.stdout or "").strip()[:200])
    if r.returncode != 1:
        raise WrongDestination(f"could not inspect git url rewrites (rc={r.returncode}): fail closed")


def check_destination(run, allowed_urls, remote="origin"):
    check_rewrites(run)
    allowed = {_norm_url(u) for u in allowed_urls}
    for label, args in (("fetch", ["remote", "get-url", remote]), ("push", ["remote", "get-url", "--push", remote])):
        r = run(["git", *args], check=False)
        url = (r.stdout or "").strip() if r.returncode == 0 else None
        if url is None or _norm_url(url) not in allowed:
            raise WrongDestination(f"effective {label} URL of {remote!r} is {url!r}, not the canonical repository")


# ------------------------------------------------------------------ pure checks
def verify_exact_append(old_reg, new_reg, old_manual, new_manual, old_archive, new_archive,
                        old_reg_env=None, new_reg_env=None):
    """Pure. Raises DiffViolation unless the change is EXACTLY: one record appended to the registry (all existing
    records byte-identical, in order), one row appended at the END of manual (all existing rows identical, no
    other key of the document changed), the row carrying that record's id, archive untouched, and the registry /
    manual / archive envelopes (every key except `exhibitions`) unchanged."""
    bad = []
    if not (isinstance(old_reg, list) and isinstance(new_reg, list)):
        raise DiffViolation("registry is not a list")
    if new_reg[:len(old_reg)] != old_reg:
        bad.append("an existing registry record was changed, removed or reordered")
    if len(new_reg) != len(old_reg) + 1:
        bad.append(f"registry grew by {len(new_reg) - len(old_reg)} records, expected exactly 1")
    if old_reg_env is not None and old_reg_env != new_reg_env:
        bad.append("registry envelope (a top-level key other than `exhibitions`) changed")
    rec = new_reg[-1] if len(new_reg) > len(old_reg) else None
    if rec is not None:
        old_ids = {r.get("exhibition_id") for r in old_reg}
        if not valid_id(rec.get("exhibition_id")) or rec.get("exhibition_id") in old_ids:
            bad.append("new record has a missing/invalid/duplicate exhibition_id")
        if "editorial_approval" not in rec or not str(rec.get("create_request_id", "")).startswith("editorial:"):
            bad.append("new record is not an editorial-approved record")
    om, nm = old_manual["exhibitions"], new_manual["exhibitions"]
    if _envelope(new_manual) != _envelope(old_manual):
        bad.append("manual_exhibitions.json: a top-level key other than `exhibitions` changed")
    if nm[:len(om)] != om:
        bad.append("manual_exhibitions.json: an existing row was changed, removed or reordered (appends go at the END)")
    if len(nm) != len(om) + 1:
        bad.append(f"manual_exhibitions.json grew by {len(nm) - len(om)} rows, expected exactly 1")
    elif rec is not None:
        row = nm[-1]
        if row.get("exhibition_id") != rec.get("exhibition_id"):
            bad.append("appended manual row does not carry the new record's exhibition_id")
        try:
            if row != ap.publication_row(rec):
                bad.append("appended manual row is not exactly the publication projection of the record")
        except ap.IncompletePublicationPayload as e:
            bad.append(f"record is not publishable: {e}")
    if new_archive != old_archive:
        bad.append("archive.json changed (it must not)")
    if bad:
        raise DiffViolation("; ".join(bad))


def museum_ids(doc):
    rows = doc.get("museums") if isinstance(doc, dict) else doc
    if not isinstance(rows, list):
        raise WrongLayout("museums_master.json has an unexpected shape")
    return {m.get("id") for m in rows if isinstance(m, dict) and m.get("id")}


def check_museums(items, museums_doc):
    ids = museum_ids(museums_doc)
    missing = sorted({i["payload"].get("museum") for i in items} - ids, key=str)
    if missing:
        raise DriverRefused(f"museum id(s) not present in museums_master.json: {missing}")


def verify_binding(items, approval, base_reg, new_reg, new_manual_row):
    """Pure. The new record and the manual row must be EXACTLY what the approved batch derives to: the expected record
    is re-derived from the approved items through the same builder on a copy of the base registry and compared in
    full (the random exhibition_id aside); the manual row must be exactly the projection of that record."""
    captured = {}
    derive = ap.build_batch_mint_mutate(items, approval, "/nonexistent/manual.json", captured, project=lambda mp, recs: None)
    try:
        derive(deepcopy(base_reg))
    except ap.ApprovalRejected as e:
        raise DiffViolation(f"approved batch does not derive on the base registry: {e}") from e
    if len(captured.get("records", [])) != 1 or len(new_reg) != len(base_reg) + 1:
        raise DiffViolation("derived record count differs from the built one")
    actual, expected = new_reg[-1], deepcopy(captured["records"][0])
    expected["exhibition_id"] = actual.get("exhibition_id")
    if actual != expected:
        diff = sorted(k for k in set(actual) | set(expected) if actual.get(k) != expected.get(k))
        raise DiffViolation(f"new record is not the approved batch's payload/stamp (differs on {diff})")
    row = ap.publication_row(actual)
    if new_manual_row != row:
        raise DiffViolation("manual row is not the projection of the approved record")


def verify_replay(items, approval, reg, manual_rows, archive_rows):
    """The batch is already on base: it must be EXACTLY the approved batch (every stamp field, payload, source) and
    published, and the whole registry must scan clean. A create_request_id prefix alone proves nothing."""
    prefix = f"editorial:{approval['batch_id']}/"
    mine = [r for r in reg if str(r.get("create_request_id", "")).startswith(prefix)]
    if len(mine) != len(items):
        raise ReplayMismatch(f"{len(mine)} record(s) carry this batch prefix, the approved batch has {len(items)}")
    published = {r.get("exhibition_id") for r in list(manual_rows) + list(archive_rows)}
    for item in items:
        found = [r for r in mine if r["create_request_id"] == prefix + item["key"]]
        if len(found) != 1:
            raise ReplayMismatch(f"item {item['key']}: expected exactly one record, found {len(found)}")
        r = found[0]
        if r.get("editorial_approval") != dict(approval, submission_id=f"{approval['batch_id']}/{item['key']}"):
            raise ReplayMismatch(f"item {item['key']}: the stamp is not the approved batch's (digest/merge commit/merger)")
        if any(r.get(k) != v for k, v in item["payload"].items()):
            raise ReplayMismatch(f"item {item['key']}: the payload differs from the approved item")
        if r.get("source") != ap.item_source(approval["batch_id"], item):
            raise ReplayMismatch(f"item {item['key']}: the source differs from the approved item's")
        if r["exhibition_id"] not in published:
            raise ReplayMismatch(f"item {item['key']}: the record is not published in manual/archive")
    try:
        ap.scan_registry_integrity(reg)
    except ap.EditorialConsistencyError as e:
        raise ReplayMismatch(f"registry integrity scan failed: {e}") from e


# ------------------------------------------------------------------ evidence (fixes 1, 5, 7)
def fresh_merge_record(fetch, owner, repo_name, pr, workdir, policy=REAL_POLICY):
    """Derive the approval evidence NOW from `fetch`, then bind it to the real owner (numeric id), the public-API
    derivation and the merge method. Returns (record, items, approval)."""
    record = ap.merge_record_from_public_api(fetch, owner, repo_name, pr)
    if record.get("merged_by_id") != REAL_OWNER_ID or record.get("merged_by") != REAL_OWNER_LOGIN:
        raise ap.UnauthorizedApprover(f"merger is not the real owner (login {record.get('merged_by')!r}, id {record.get('merged_by_id')!r})")
    if record.get("permission_basis") != REAL_PERMISSION_BASIS:
        raise ap.UnauthorizedApprover("merge record was not derived from the public API (permission_basis)")
    items, approval = ap.verify_batch_merge(workdir, record, pr, policy=policy)
    method = ap.classify_merge_method(workdir, record)  # raises RebaseMergeRejected / AmbiguousApproval
    if method not in ACCEPTED_MERGE_METHODS:
        raise ap.AmbiguousApproval(f"merge method {method!r} is not accepted")
    return record, items, approval


def _classic_protection(fetch, owner, repo_name, branch="main"):
    """Fresh evidence only (fetch must be OWNER-authenticated: the public API does not expose protection). Fails closed
    unless the branch provably (a) requires status checks AND up-to-date branches, (b) applies to admins (no bypass),
    (c) has no PR-review bypass allowance, (d) blocks force pushes/deletions, and (e) no active ruleset has bypass actors."""
    base = f"/repos/{owner}/{repo_name}"
    try:
        prot = fetch(f"{base}/branches/{branch}/protection")
        rulesets = fetch(f"{base}/rulesets")
        details = [fetch(f"{base}/rulesets/{rs['id']}") for rs in (rulesets or []) if rs.get("enforcement") == "active"]
    except ap.PublicApiUnavailable as e:
        raise ProtectionUnverified(f"branch protection/rulesets unreadable: {e}") from e
    if not isinstance(prot, dict):
        raise ProtectionUnverified("branch protection is absent")
    rsc = prot.get("required_status_checks")
    if not isinstance(rsc, dict) or rsc.get("strict") is not True:
        raise ProtectionUnverified("required_status_checks.strict is not true: a stale branch could merge")
    if not (rsc.get("contexts") or rsc.get("checks")):
        raise ProtectionUnverified("no required status checks are configured")
    if (prot.get("enforce_admins") or {}).get("enabled") is not True:
        raise ProtectionUnverified("enforce_admins is not enabled: an administrator can bypass the protection (no owner acceptance of bypass has been granted)")
    for flag in ("allow_force_pushes", "allow_deletions"):
        if (prot.get(flag) or {}).get("enabled") is True:
            raise ProtectionUnverified(f"{flag} is enabled on {branch}")
    allow = ((prot.get("required_pull_request_reviews") or {}).get("bypass_pull_request_allowances") or {})
    if any(allow.get(k) for k in ("users", "teams", "apps")):
        raise ProtectionUnverified("pull-request review bypass allowances exist")
    for d in details:
        if d.get("bypass_actors"):
            raise ProtectionUnverified(f"active ruleset {d.get('name')!r} has bypass actors")
    return {"checks": rsc.get("contexts") or rsc.get("checks"), "rulesets": len(details)}


# The seven CI checks that run on every pull request (not path filtered) and are named in the design (CC2GPT-0041).
# `identity-full-suite` is path filtered and must NEVER be a required check: it would block unrelated PRs.
RULESET_REQUIRED_CHECKS = frozenset({"audit", "browser", "seo", "venue-python", "holiday-tests",
                                     "venue-browser (chromium)", "venue-browser (webkit)"})
GITHUB_ACTIONS_APP_ID = 15368  # the GitHub Actions app: a required check bound to it cannot be satisfied by another app
RULESET_PAGE = 100  # fetch() returns parsed JSON only (no Link header), so a full page is treated as possibly truncated


def _ruleset_protection(fetch, owner, repo_name, branch="main"):
    """Alternative evidence path: the repository is protected by GitHub RULESETS, not by classic branch protection.
    Fresh (never cached) evidence only, and every doubt fails closed:
      * the EFFECTIVE rules on `branch` (authoritative for what applies) must contain exactly one `pull_request` rule
        that allows ONLY the merge-commit method, exactly one `required_status_checks` rule with the strict up-to-date
        policy and EXACTLY the seven named contexts, each bound to the GitHub Actions app, plus `deletion` and
        `non_fast_forward`;
      * every ruleset that contributes a rule must be listed as active, and EVERY active ruleset (not only the ones
        that apply to `branch`, deliberately conservative) must show an empty `bypass_actors` list and
        `current_user_can_bypass == "never"` for the authenticated reader;
      * an unreadable, malformed, ambiguous (duplicate rule types) or possibly truncated (a full page) answer is a
        refusal, and so is a missing field: nothing is inferred from absence.
    Merge-method semantics: the squash/merge acceptance in ACCEPTED_MERGE_METHODS belongs to the editorial APPROVAL PR
    (merged earlier, outside any window). The MINT PR is merged inside the temporary window, which allows the merge-commit
    method only, so the merged tree is the tested tree; this function therefore requires ["merge"] for the window."""
    base = f"/repos/{owner}/{repo_name}"
    try:
        effective = fetch(f"{base}/rules/branches/{branch}?per_page={RULESET_PAGE}")
        listing = fetch(f"{base}/rulesets?per_page={RULESET_PAGE}&includes_parents=true")
    except ap.PublicApiUnavailable as e:
        raise ProtectionUnverified(f"effective rules/rulesets unreadable: {e}") from e
    for label, data in (("effective rules", effective), ("ruleset list", listing)):
        if not isinstance(data, list) or not all(isinstance(x, dict) for x in data):
            raise ProtectionUnverified(f"{label} are malformed (not a list of objects)")
        if len(data) >= RULESET_PAGE:
            raise ProtectionUnverified(f"{label} fill a whole page: possibly truncated, refusing to infer from it")
    active = {}
    for rs in listing:
        if rs.get("enforcement") == "active":
            if type(rs.get("id")) is not int:
                raise ProtectionUnverified("an active ruleset has no integer id")
            active[rs["id"]] = rs
    if not active:
        raise ProtectionUnverified("no active ruleset")
    details = {}
    for rid in active:
        try:
            d = fetch(f"{base}/rulesets/{rid}")
        except ap.PublicApiUnavailable as e:
            raise ProtectionUnverified(f"ruleset {rid} unreadable: {e}") from e
        if not isinstance(d, dict) or d.get("id") != rid or d.get("enforcement") != "active":
            raise ProtectionUnverified(f"ruleset {rid} detail is malformed or no longer active")
        if not isinstance(d.get("bypass_actors"), list):
            raise ProtectionUnverified(f"ruleset {rid} does not report bypass_actors (cannot show there is no bypass)")
        if d["bypass_actors"]:
            raise ProtectionUnverified(f"active ruleset {d.get('name')!r} has bypass actors")
        if d.get("current_user_can_bypass") != "never":
            raise ProtectionUnverified(f"ruleset {rid}: current_user_can_bypass is {d.get('current_user_can_bypass')!r}, not 'never'")
        details[rid] = d
    by_type = {}
    for rule in effective:
        t = rule.get("type")
        if not isinstance(t, str):
            raise ProtectionUnverified("an effective rule has no type")
        if rule.get("ruleset_id") not in active:
            raise ProtectionUnverified(f"effective rule {t!r} comes from a ruleset that is not listed as active")
        by_type.setdefault(t, []).append(rule)
    for t in ("deletion", "non_fast_forward"):
        if len(by_type.get(t, [])) != 1:
            raise ProtectionUnverified(f"effective rule {t!r} is absent or ambiguous ({len(by_type.get(t, []))})")
    pr_rules, rsc_rules = by_type.get("pull_request", []), by_type.get("required_status_checks", [])
    if len(pr_rules) != 1:
        raise ProtectionUnverified(f"pull-request requirement is absent or ambiguous ({len(pr_rules)} rules)")
    if len(rsc_rules) != 1:
        raise ProtectionUnverified(f"required status checks rule is absent or ambiguous ({len(rsc_rules)} rules)")
    if (pr_rules[0].get("parameters") or {}).get("allowed_merge_methods") != ["merge"]:
        raise ProtectionUnverified("the pull_request rule does not allow the merge-commit method ONLY (the mint window needs exactly ['merge'])")
    params = rsc_rules[0].get("parameters") or {}
    if params.get("strict_required_status_checks_policy") is not True:
        raise ProtectionUnverified("strict_required_status_checks_policy is not true: a stale branch could merge")
    checks = params.get("required_status_checks")
    if not isinstance(checks, list) or not all(isinstance(c, dict) for c in checks):
        raise ProtectionUnverified("required_status_checks is malformed")
    contexts = [c.get("context") for c in checks]
    if len(contexts) != len(set(contexts)) or set(contexts) != RULESET_REQUIRED_CHECKS:
        raise ProtectionUnverified(f"required contexts are not exactly the seven named checks: {sorted(map(str, contexts))}")
    for c in checks:
        if type(c.get("integration_id")) is not int or c["integration_id"] != GITHUB_ACTIONS_APP_ID:
            raise ProtectionUnverified(f"check {c.get('context')!r} is not bound to the GitHub Actions app (integration_id {c.get('integration_id')!r})")
    return {"mode": "ruleset", "checks": sorted(contexts), "rulesets": sorted(active)}


def require_up_to_date_protection(fetch, owner, repo_name, branch="main"):
    """Fresh evidence only (fetch must be OWNER-authenticated: the public API does not expose protection).

    The pilot-specific RULESET evidence (_ruleset_protection) is MANDATORY on every call: the seven exact GitHub
    Actions checks, strict up-to-date policy, merge-commit-only pull request rule, deletion / non-fast-forward
    prohibition and no bypass. Classic branch protection can never substitute for it: it does not prove the seven
    checks, the merge-only rule or the GitHub Actions source, and a classic success is therefore not a way past a
    missing or invalid ruleset. Classic protection and a classic 403/absence are not decision inputs either way (a
    weak classic rule cannot weaken an independently proven ruleset); the classic result is only reported."""
    evidence = _ruleset_protection(fetch, owner, repo_name, branch)
    try:
        _classic_protection(fetch, owner, repo_name, branch)
        evidence["classic"] = "also proven (informational only)"
    except Exception as e:  # informational: must never change the decision, whatever shape classic evidence has
        evidence["classic"] = f"not proven, ignored: {type(e).__name__}"
    return evidence


# ------------------------------------------------------------------ build (local only)
def _fresh_clone(origin, workdir, allowed_urls):
    workdir = Path(workdir)
    if workdir.exists() and any(workdir.iterdir()):
        raise DriverRefused(f"{workdir} is not empty: the driver only works in a fresh empty directory and touches nothing else")
    if _norm_url(origin) not in {_norm_url(u) for u in allowed_urls}:
        raise WrongDestination(f"clone source {str(origin)!r} is not the canonical repository")
    workdir.mkdir(parents=True, exist_ok=True)
    check_rewrites(lambda args, check=False: subprocess.run(args, cwd=workdir, capture_output=True, text=True))  # before clone
    r = subprocess.run(["git", "clone", "--quiet", str(origin), str(workdir)], capture_output=True, text=True)
    if r.returncode != 0:
        raise LocalFailure(f"git clone failed: {(r.stderr or '').strip()[:300]}")


def build_mint_branch(origin, workdir, pr, *, fetch, owner=REAL_OWNER_LOGIN, repo_name=REAL_REPO,
                      allowed_urls=REAL_URLS, run_wrap=None, policy=REAL_POLICY):
    """Clone `origin` into the EMPTY `workdir`, derive and verify the approval from `fetch`, and create ONE local
    commit on mint/<batch>."""
    workdir = Path(workdir)
    _fresh_clone(origin, workdir, allowed_urls)
    run = (lambda args, check=False: subprocess.run(args, cwd=workdir, check=check, capture_output=True, text=True))
    if run_wrap:
        run = run_wrap(run)
    check_destination(run, allowed_urls)
    needed = (REAL_REGISTRY, MANUAL, ARCHIVE, MUSEUMS)
    if (workdir / SCRATCH_REGISTRY).exists() or not all((workdir / n).exists() for n in needed):
        raise WrongLayout(f"not the real layout (needs {', '.join(needed)} and no scratch registry.json)")
    if _out(run, "rev-parse", "--abbrev-ref", "HEAD") != "main":
        raise WrongLayout("the clone is not on main")
    if _git(run, "status", "--porcelain", "--ignored").stdout.strip():
        raise DriverRefused("fresh clone is not pristine (status --ignored is not empty)")
    base = _out(run, "rev-parse", "HEAD")
    record, items, approval = fresh_merge_record(fetch, owner, repo_name, pr, workdir, policy)
    if len(items) != MAX_ITEMS:
        raise DriverRefused(f"this driver mints exactly {MAX_ITEMS} new exhibition per batch (got {len(items)})")
    check_museums(items, _show_json(run, "HEAD", MUSEUMS))
    reg_doc = _show_json(run, "HEAD", REGISTRY_PATH := REAL_REGISTRY)
    reg_before, man_before, arc_before = reg_doc["exhibitions"], _show_json(run, "HEAD", MANUAL), _show_json(run, "HEAD", ARCHIVE)
    prefix = f"editorial:{approval['batch_id']}/"
    if any(str(r.get("create_request_id", "")).startswith(prefix) for r in reg_before):
        verify_replay(items, approval, reg_before, man_before["exhibitions"], arc_before["exhibitions"])
        return {"status": "already_minted", "base": base, "binding": approval}  # verified replay: nothing built, nothing written
    gate = pilot.make_override_gate(str(workdir / MUSEUMS), str(workdir / MANUAL), str(workdir / ARCHIVE))
    manual, archive, captured = workdir / MANUAL, workdir / ARCHIVE, {}
    inner = ap.build_batch_mint_mutate(items, approval, manual, captured,
                                       project=lambda mp, recs: ap.project_manual_real(mp, recs, archive))

    def mutate(records):
        gate(items, records)
        ap.guard_against_unregistered_rows(items, manual, archive)
        return inner(records)
    _git(run, "checkout", "-q", "-b", branch_name(approval["batch_id"]))
    transaction(workdir / REAL_REGISTRY, mutate)
    reg_after_doc = json.loads((workdir / REAL_REGISTRY).read_text(encoding="utf-8"))
    man_after, arc_after = json.loads(manual.read_text(encoding="utf-8")), json.loads(archive.read_text(encoding="utf-8"))
    verify_exact_append(reg_before, reg_after_doc["exhibitions"], man_before, man_after, arc_before, arc_after,
                        _envelope(reg_doc), _envelope(reg_after_doc))
    verify_binding(items, approval, reg_before, reg_after_doc["exhibitions"], man_after["exhibitions"][-1])
    ap.scan_registry_integrity(reg_after_doc["exhibitions"])
    changed = {p for p in worktree_changed_paths(run) if p not in SIDECARS}
    if changed != {REAL_REGISTRY, MANUAL}:
        raise DiffViolation(f"changed paths {sorted(changed)} != exactly [{REAL_REGISTRY}, {MANUAL}]")
    _git(run, "add", REAL_REGISTRY, MANUAL)
    if staged_names(run) != {REAL_REGISTRY, MANUAL}:
        raise StagingGuardError("staged set is not exactly the two files")
    c = run(["git", *COMMIT_IDENTITY, "commit", "-q", "-m", f"identity: create batch {approval['batch_id']}"], check=False)
    if c.returncode != 0:
        raise LocalFailure(f"git commit failed (rc={c.returncode}); NOTHING was pushed; the directory is left as is: {(c.stderr or '').strip()[:300]}")
    return {"status": "built", "workdir": str(workdir), "branch": branch_name(approval["batch_id"]), "base": base,
            "commit": _out(run, "rev-parse", "HEAD"), "binding": approval, "record": record, "pr": pr,
            "owner": owner, "repo_name": repo_name, "allowed_urls": sorted(allowed_urls),
            "records": captured["records"], "added": {"registry": 1, "manual": 1}}


# ------------------------------------------------------------------ publish (branch only, never main)
def _remote_branch_sha(run, branch):
    r = run(["git", "ls-remote", "--heads", "origin", f"refs/heads/{branch}"], check=False)
    if r.returncode != 0 or not isinstance(r.stdout, str):
        return "unreadable"
    line = r.stdout.strip()
    return line.split()[0] if line else None


def _verify_commit(run, workdir, report, fetch, policy):
    """Everything that must hold about `report['commit']` right now, from FRESH evidence. Returns (record, items, approval)."""
    owner, repo_name, pr = report["owner"], report["repo_name"], report["pr"]
    check_destination(run, report["allowed_urls"])
    _git(run, "fetch", "-q", "origin")
    if _out(run, "rev-parse", "origin/main") != report["base"]:
        raise StaleBase("origin/main moved since the branch was built (a concurrent archive run, mint or merge): rebuild in a NEW directory")
    if _out(run, "rev-parse", "HEAD") != report["commit"] or _out(run, "rev-parse", "HEAD^") != report["base"]:
        raise StaleBase("the local commit is not the one that was built on the verified base")
    record, items, approval = fresh_merge_record(fetch, owner, repo_name, pr, workdir, policy)
    if approval != report["binding"] or record.get("merge_commit_sha") != report["record"].get("merge_commit_sha") \
            or record.get("merged_by_id") != report["record"].get("merged_by_id"):
        raise StaleBase("the approval evidence changed since the build (merge commit / merger / batch digest)")
    names = set(_git(run, "diff", "--name-only", "origin/main", "HEAD").stdout.split())
    if names != {REAL_REGISTRY, MANUAL}:
        raise DiffViolation(f"branch differs from origin/main in {sorted(names)}")
    reg_old_doc, reg_new_doc = _show_json(run, "origin/main", REAL_REGISTRY), _show_json(run, "HEAD", REAL_REGISTRY)
    man_old, man_new = _show_json(run, "origin/main", MANUAL), _show_json(run, "HEAD", MANUAL)
    arc_old, arc_new = _show_json(run, "origin/main", ARCHIVE), _show_json(run, "HEAD", ARCHIVE)
    verify_exact_append(reg_old_doc["exhibitions"], reg_new_doc["exhibitions"], man_old, man_new, arc_old, arc_new,
                        _envelope(reg_old_doc), _envelope(reg_new_doc))
    check_museums(items, _show_json(run, "origin/main", MUSEUMS))
    verify_binding(items, approval, reg_old_doc["exhibitions"], reg_new_doc["exhibitions"], man_new["exhibitions"][-1])
    return record, items, approval


def publish(report, *, fetch, run_wrap=None, policy=REAL_POLICY, allow_publish=False):
    """Re-derive ALL evidence, then push ONE branch, ONCE. No retry of any kind: a stale base, a rejection or an unknown
    outcome is surfaced, never worked around."""
    if not allow_publish:
        raise DriverRefused("publish() needs allow_publish=True, which only a separate explicit owner GO may set")
    if report.get("status") != "built":
        raise DriverRefused(f"nothing to publish (status={report.get('status')})")
    branch, workdir = report["branch"], Path(report["workdir"])
    if branch == "main" or not branch.startswith(BRANCH_PREFIX):
        raise DriverRefused("only mint/* branches may be pushed, never main")
    run = (lambda args, check=False: subprocess.run(args, cwd=workdir, check=check, capture_output=True, text=True))
    if run_wrap:
        run = run_wrap(run)
    require_up_to_date_protection(fetch, report["owner"], report["repo_name"])
    _verify_commit(run, workdir, report, fetch, policy)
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


# ------------------------------------------------------------------ the owner's merge (fix 7): final exact head/base
def verify_mint_pr(report, *, fetch):
    """Before the owner merges the mint PR: its head is EXACTLY the verified commit, its base is still the verified base
    (not behind), and the protection that makes a stale merge impossible is still in force. A head that differs
    (e.g. after GitHub's 'Update branch') is unverified: close and rebuild."""
    pr_number = report.get("mint_pr")
    if not isinstance(pr_number, int):
        raise DriverRefused("report has no mint_pr number")
    base = f"/repos/{report['owner']}/{report['repo_name']}"
    try:
        pr = fetch(f"{base}/pulls/{pr_number}")
    except ap.PublicApiUnavailable as e:
        raise StaleBase(f"cannot read the mint PR: {e}") from e
    if pr.get("state") != "open" or pr.get("merged"):
        raise DriverRefused("mint PR is not open")
    if (pr.get("head") or {}).get("sha") != report["commit"]:
        raise StaleBase("PR head is not the verified commit (branch updated or force-pushed): unverified, close and rebuild")
    if (pr.get("base") or {}).get("ref") != "main" or (pr.get("base") or {}).get("sha") != report["base"]:
        raise StaleBase("PR base is not the verified base commit of main")
    if pr.get("mergeable_state") in ("behind", "dirty", "unknown", None):
        raise StaleBase(f"PR mergeable_state is {pr.get('mergeable_state')!r}: not provably up to date")
    require_up_to_date_protection(fetch, report["owner"], report["repo_name"])


def verify_merged_result(report, run, *, fetch):
    """After the owner's merge: the merge commit's first parent is the verified base and its TREE is byte-for-byte the
    verified commit's tree (so nothing else, e.g. a concurrent archive change or an 'Update branch', rode along)."""
    pr_number = report.get("mint_pr")
    base = f"/repos/{report['owner']}/{report['repo_name']}"
    pr = fetch(f"{base}/pulls/{pr_number}")
    mc = pr.get("merge_commit_sha")
    if not pr.get("merged") or not mc or (pr.get("merged_by") or {}).get("id") != REAL_OWNER_ID:
        raise DriverRefused("mint PR is not merged by the real owner")
    _git(run, "fetch", "-q", "origin")
    if _out(run, "rev-parse", f"{mc}^") != report["base"]:
        raise StaleBase("merge commit's parent is not the verified base: something landed in between")
    if _out(run, "rev-parse", f"{mc}^{{tree}}") != _out(run, "rev-parse", f"{report['commit']}^{{tree}}"):
        raise StaleBase("merged tree differs from the verified commit's tree")
    return mc


def render_pr_body(report):
    b = report["binding"]
    return (f"Mint PR for {b['batch_id']} (ONE new exhibition).\n\nbase main: {report['base']}\nhead: {report['commit']}\n"
            f"approval merge_commit: {b['merge_commit']} merged_by: {b['merged_by']} batch_sha256: {b['batch_sha256']}\n"
            f"diff: exactly {REAL_REGISTRY} (+1 record) and {MANUAL} (+1 row at the end); {ARCHIVE} untouched.\n"
            "Do NOT use 'Update branch'. Merge ONLY if the PR head is exactly the commit above and the base is exactly the base above "
            "(verify_mint_pr); otherwise close and rebuild. After merging run verify_merged_result.")
