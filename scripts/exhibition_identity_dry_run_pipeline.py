"""End-to-end dry run only. Runs bootstrap() -> attempt_with_retry() (which
itself runs transaction() -> commit_and_push()) -> sitemap_candidates()
against a disposable scratch git repository created in a temp directory
and destroyed afterward -- never the real manual_exhibitions.json, never
this project's own repository, never a real remote. Nothing here is a
production write; see docs/exhibition-identity-cutover-gates.md: "Never
reuse dry-run IDs."

This exists because every piece of the identity pipeline (bootstrap,
transaction, commit_and_push, attempt_with_retry, sitemap_candidates) had
been validated in isolation, but nothing had run them all together,
even against a throwaway repository. This closes that gap -- it still
authorizes no bootstrap of the real registry and no production release."""
import json
import subprocess
from pathlib import Path
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity_commit_with_retry import attempt_with_retry
from scripts.exhibition_identity_lifecycle import (
    build_add_mutate, build_add_mutate_legacy, build_change_mutate,
)
from scripts.exhibition_identity_creation_evidence import (
    SubmissionBijectionConflictError, build_add_mutate_with_evidence,
)
from scripts.exhibition_identity_mechanism3_reattach import (
    ReattachmentEvidenceReuseError, build_reattach_mutate,
)
from scripts.exhibition_identity_migration import sitemap_candidates
from scripts.exhibition_identity_snapshot import load_snapshot, save_snapshot


def _new_scratch_repo(scratch_dir, *, name="remote.git", work_name="work"):
    """Shared plumbing for every scenario below: a throwaway bare remote +
    working clone, seeded with an empty, schema-valid registry.json and
    pushed once so later commits have an upstream to push against. Returns
    (registry_path, run) where run(args) executes git inside the clone."""
    scratch_dir = Path(scratch_dir)
    bare = scratch_dir / name
    work = scratch_dir / work_name
    subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)
    subprocess.run(["git", "clone", str(bare), str(work)], check=True, capture_output=True)
    registry = work / "registry.json"

    def _run(args, check=False):
        return subprocess.run(args, cwd=work, check=check, capture_output=True, text=True)

    save_snapshot(registry, [], initialize=True)
    _run(["git", "add", "registry.json"], check=True)
    _run(["git", "-c", "user.name=dry-run", "-c", "user.email=dry-run@example.invalid",
          "commit", "-m", "seed"], check=True)
    _run(["git", "push", "-u", "origin", "main"], check=True)
    return registry, _run, bare, work


def run_dry_run(records, *, scratch_dir):
    """records: real or synthetic source rows, read-only. scratch_dir: an
    empty, caller-owned temp directory (not this project's repo) where a
    throwaway bare remote + working clone are created and left for the
    caller to inspect or clean up."""
    bootstrapped, rejected = bootstrap(records)
    registry, _run, bare, work = _new_scratch_repo(scratch_dir)

    commit_result = attempt_with_retry(registry, lambda _previous: bootstrapped,
                                        "dry run bootstrap", run=_run)
    final = load_snapshot(registry)
    paths, invalid_paths = sitemap_candidates(final)

    return {
        "source_count": len(records),
        "bootstrapped_count": len(bootstrapped),
        "rejected_indices": rejected,
        "commit_status": commit_result["status"],
        "commit_attempts": commit_result["attempts"],
        "sitemap_path_count": len(paths),
        "sitemap_rejected_ids": invalid_paths,
        "scratch_remote": str(bare),
        "scratch_work": str(work),
        "production_write": False,
    }


def run_dry_run_edit(records, *, scratch_dir):
    """Scenario: edit. Seeds one or more records (same as run_dry_run), then
    edits a mutable field (title_zh) on the first one, driven through the
    SAME retry-wrapped commit stack as run_dry_run() -- attempt_with_retry()
    -> transaction() -> commit_and_push() -- not a bare
    edit_exhibition()-then-commit_and_push() call. This matters because
    edit_exhibition() takes only the local-file transaction() lock and
    never touches git; a caller that bolted commit_and_push() on afterward
    (as this function used to) would skip attempt_with_retry()'s re-fetch-
    and-rerun behavior entirely on a push rejection. build_change_mutate()
    from exhibition_identity_lifecycle is the exact same mutation logic
    edit_exhibition() calls internally -- not a reimplementation -- just
    exposed so attempt_with_retry() can drive it directly instead of
    through edit_exhibition()'s own transaction() call (nesting two
    transaction() calls on the same lock file would deadlock). Same
    throwaway-repo discipline as run_dry_run(); still no production write.
    See tests/test_exhibition_identity_scratch_pilot.py's
    test_edit_survives_concurrent_push_rejection for the forced-rejection
    case this now makes possible to test."""
    bootstrapped, rejected = bootstrap(records)
    registry, _run, bare, work = _new_scratch_repo(scratch_dir)

    seed_result = attempt_with_retry(registry, lambda _previous: bootstrapped,
                                      "dry run seed", run=_run)
    before = load_snapshot(registry)
    target = before[0]
    identity = target["exhibition_id"]
    new_title = (target.get("title_zh") or "") + " (edited)"
    captured = {}
    edit_commit = attempt_with_retry(
        registry, build_change_mutate(identity, {"title_zh": new_title}, captured),
        "dry run edit", run=_run,
    )
    edited = captured["record"]
    after = load_snapshot(registry)

    return {
        "source_count": len(records),
        "rejected_indices": rejected,
        "seed_commit_status": seed_result["status"],
        "edit_commit_status": edit_commit["status"],
        "edit_commit_attempts": edit_commit["attempts"],
        "exhibition_id": identity,
        "edited_title_zh": edited.get("title_zh"),
        "before_ids": sorted(r["exhibition_id"] for r in before),
        "after_ids": sorted(r["exhibition_id"] for r in after),
        "scratch_remote": str(bare),
        "scratch_work": str(work),
        "production_write": False,
    }


def run_dry_run_archive(records, *, scratch_dir):
    """Scenario: archive. Seeds records, then archives the first one,
    driven through the SAME retry-wrapped commit stack as run_dry_run()
    and run_dry_run_edit() -- attempt_with_retry() -> transaction() ->
    commit_and_push() -- not a bare archive_exhibition()-then-
    commit_and_push() call (see run_dry_run_edit()'s docstring for why
    that matters). build_change_mutate() is the exact same mutation logic
    archive_exhibition() calls internally. Same throwaway-repo discipline
    as run_dry_run(); still no production write."""
    bootstrapped, rejected = bootstrap(records)
    registry, _run, bare, work = _new_scratch_repo(scratch_dir)

    seed_result = attempt_with_retry(registry, lambda _previous: bootstrapped,
                                      "dry run seed", run=_run)
    before = load_snapshot(registry)
    target = before[0]
    identity = target["exhibition_id"]
    captured = {}
    archive_commit = attempt_with_retry(
        registry, build_change_mutate(identity, {"identity_lifecycle": "archived"}, captured),
        "dry run archive", run=_run,
    )
    archived = captured["record"]
    after = load_snapshot(registry)

    return {
        "source_count": len(records),
        "rejected_indices": rejected,
        "seed_commit_status": seed_result["status"],
        "archive_commit_status": archive_commit["status"],
        "archive_commit_attempts": archive_commit["attempts"],
        "exhibition_id": identity,
        "identity_lifecycle": archived.get("identity_lifecycle"),
        "before_ids": sorted(r["exhibition_id"] for r in before),
        "after_ids": sorted(r["exhibition_id"] for r in after),
        "scratch_remote": str(bare),
        "scratch_work": str(work),
        "production_write": False,
    }


def run_dry_run_concurrent_race(fields_a, fields_b, *, scratch_dir):
    """Scenario: concurrent race. Two independent clones of the same
    scratch remote each add one exhibition through attempt_with_retry().
    Writer B runs to completion first and pushes; writer A's clone is
    already stale by the time it tries to push, so its first push is
    rejected and attempt_with_retry() must re-fetch, reset to the new
    remote tip, and re-run its mutation from scratch -- exercising the
    actual cross-host retry path (not just the happy path). Nothing here
    is a production write; both writers only ever touch their own clone
    of the scratch bare remote."""
    scratch_dir = Path(scratch_dir)
    bare = scratch_dir / "remote.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)

    def _clone(name):
        work = scratch_dir / name
        subprocess.run(["git", "clone", str(bare), str(work)], check=True, capture_output=True)
        registry = work / "registry.json"

        def _run(args, check=False):
            return subprocess.run(args, cwd=work, check=check, capture_output=True, text=True)
        return registry, _run, work

    registry_seed, run_seed, work_seed = _clone("work_seed")
    save_snapshot(registry_seed, [], initialize=True)
    run_seed(["git", "add", "registry.json"], check=True)
    run_seed(["git", "-c", "user.name=dry-run", "-c", "user.email=dry-run@example.invalid",
              "commit", "-m", "seed"], check=True)
    run_seed(["git", "push", "-u", "origin", "main"], check=True)

    # Both writers clone AFTER the seed exists, but BEFORE either one's
    # own mutation lands -- this is what makes writer A's first push a
    # genuine non-fast-forward rejection rather than a contrived error.
    registry_a, run_a, work_a = _clone("work_a")
    registry_b, run_b, work_b = _clone("work_b")

    # build_add_mutate_legacy() is the same mutation logic
    # add_exhibition_legacy() uses internally
    # (scripts/exhibition_identity_lifecycle.py) -- reused here rather than
    # re-implemented, so this and run_dry_run_edit()/run_dry_run_archive()
    # all drive the identical mutate(records)->records contract through
    # attempt_with_retry(). This scenario races two DIFFERENT, unrelated
    # creates (no shared create_request_id), so it uses the legacy
    # no-idempotency path -- see
    # run_dry_run_same_request_concurrent_creation() for the stricter
    # same-request case that exercises the safe create path instead.
    result_b = attempt_with_retry(registry_b, build_add_mutate_legacy(fields_b), "add B", run=run_b)
    # Writer A still has the pre-B remote state cached locally; its first
    # attempt will build on stale `previous` and its push will be rejected.
    result_a = attempt_with_retry(registry_a, build_add_mutate_legacy(fields_a), "add A", run=run_a)

    run_a(["git", "fetch"], check=True)
    run_a(["git", "reset", "--hard", "@{u}"], check=True)
    final = load_snapshot(registry_a)

    return {
        "attempts_b": result_b["attempts"],
        "attempts_a": result_a["attempts"],
        "titles_present": sorted(r.get("title_zh") for r in final),
        "final_ids": sorted(r["exhibition_id"] for r in final),
        "final_count": len(final),
        "scratch_remote": str(bare),
        "production_write": False,
    }


def _seed_two_and_race(seed_fields_a, seed_fields_b, competitor_mutate, racer_mutate,
                        competitor_message, racer_message, *, scratch_dir):
    """Shared plumbing for run_dry_run_edit_concurrent_race() and
    run_dry_run_archive_concurrent_race(): seeds two records (A, B) via
    attempt_with_retry(), then races two independent clones -- "competitor"
    (a mutation to record B) lands and pushes to completion first;
    "racer" (a mutation to record A, the one actually under test) was
    cloned before competitor's push landed, so its first push is rejected
    by the now-stale remote and attempt_with_retry() must re-fetch, reset
    to the new tip, and re-apply its mutation on top of competitor's
    already-landed change. Returns identities plus the FINAL REMOTE state
    read from a brand-new, independent clone made after both mutations
    have landed -- not the working tree of either racing clone -- so
    callers assert against what is actually on the remote, not an
    in-memory view that might happen to agree with it."""
    scratch_dir = Path(scratch_dir)
    bare = scratch_dir / "remote.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)

    def _clone(name):
        work = scratch_dir / name
        subprocess.run(["git", "clone", str(bare), str(work)], check=True, capture_output=True)
        registry = work / "registry.json"

        def _run(args, check=False):
            return subprocess.run(args, cwd=work, check=check, capture_output=True, text=True)
        return registry, _run, work

    registry_seed, run_seed, work_seed = _clone("work_seed")
    bootstrapped, rejected = bootstrap([seed_fields_a, seed_fields_b])
    if rejected:
        raise ValueError(f"seed rows rejected: {rejected}")
    save_snapshot(registry_seed, [], initialize=True)
    run_seed(["git", "add", "registry.json"], check=True)
    run_seed(["git", "-c", "user.name=dry-run", "-c", "user.email=dry-run@example.invalid",
              "commit", "-m", "seed"], check=True)
    run_seed(["git", "push", "-u", "origin", "main"], check=True)
    attempt_with_retry(registry_seed, lambda _previous: bootstrapped, "seed A and B", run=run_seed)
    identity_a = bootstrapped[0]["exhibition_id"]
    identity_b = bootstrapped[1]["exhibition_id"]

    # Both workers clone AFTER the seed exists, but BEFORE either
    # mutation lands -- same discipline as run_dry_run_concurrent_race().
    registry_racer, run_racer, work_racer = _clone("work_racer")
    registry_competitor, run_competitor, work_competitor = _clone("work_competitor")

    competitor_result = attempt_with_retry(
        registry_competitor, competitor_mutate(identity_b), competitor_message, run=run_competitor,
    )
    # racer's clone still has the pre-competitor remote state cached
    # locally; its first attempt builds on stale `previous` and its push
    # is rejected, forcing the real retry-and-rerun path.
    racer_result = attempt_with_retry(
        registry_racer, racer_mutate(identity_a), racer_message, run=run_racer,
    )

    # Verify against a FRESH clone made after both mutations landed, not
    # the working tree of either racing clone.
    registry_verify, _run_verify, work_verify = _clone("work_verify")
    final = load_snapshot(registry_verify)
    final_by_id = {r["exhibition_id"]: r for r in final}

    return {
        "identity_a": identity_a,
        "identity_b": identity_b,
        # The exact as-seeded records, keyed by the SAME identities the
        # pipeline actually minted and used below -- callers must compare
        # pre/post public_path() against these, not against a second,
        # independent bootstrap() call: bootstrap() mints a fresh uuid4()
        # on every call (see AdditionalGapAndSafetyTests' KNOWN_GAP #1),
        # so "the same input fields" bootstrapped twice yields two
        # different exhibition_ids and a naive before/after comparison
        # would silently compare two unrelated records.
        "seeded_record_a": bootstrapped[0],
        "seeded_record_b": bootstrapped[1],
        "competitor_attempts": competitor_result["attempts"],
        "racer_attempts": racer_result["attempts"],
        "final_by_id": final_by_id,
        "final_ids": sorted(final_by_id.keys()),
        "scratch_remote": str(bare),
        "production_write": False,
    }


def run_dry_run_edit_concurrent_race(seed_fields_a, seed_fields_b, *, new_title_a, competitor_title_b, scratch_dir):
    """Scenario: edit survives a concurrent push rejection. Seeds two
    records (A, B); a competing writer edits B's title and lands first;
    the writer under test edits A's title through attempt_with_retry() +
    build_change_mutate() -- the exact mutation logic edit_exhibition()
    uses internally -- and must retry past the resulting push rejection.
    Both A's edit and B's competing edit must survive in the final,
    independently-re-cloned remote state; untouched fields (exhibition_id,
    slugs/public path) for both records must be exactly as seeded."""
    captured_a, captured_b = {}, {}

    def competitor_mutate(identity_b):
        return build_change_mutate(identity_b, {"title_zh": competitor_title_b}, captured_b)

    def racer_mutate(identity_a):
        return build_change_mutate(identity_a, {"title_zh": new_title_a}, captured_a)

    result = _seed_two_and_race(
        seed_fields_a, seed_fields_b, competitor_mutate, racer_mutate,
        "competitor edit B", "racer edit A", scratch_dir=scratch_dir,
    )
    result["edited_title_a"] = captured_a.get("record", {}).get("title_zh")
    result["edited_title_b"] = captured_b.get("record", {}).get("title_zh")
    return result


def run_dry_run_archive_concurrent_race(seed_fields_a, seed_fields_b, *, competitor_title_b, scratch_dir):
    """Scenario: archive survives a concurrent push rejection. Seeds two
    records (A, B); a competing writer edits B's title and lands first;
    the writer under test archives A through attempt_with_retry() +
    build_change_mutate() -- the exact mutation logic archive_exhibition()
    uses internally -- and must retry past the resulting push rejection.
    Both A's archive and B's competing edit must survive in the final,
    independently-re-cloned remote state; A's exhibition_id and public
    path must be unchanged by being archived, and B must be untouched by
    A's archive."""
    captured_a, captured_b = {}, {}

    def competitor_mutate(identity_b):
        return build_change_mutate(identity_b, {"title_zh": competitor_title_b}, captured_b)

    def racer_mutate(identity_a):
        return build_change_mutate(identity_a, {"identity_lifecycle": "archived"}, captured_a)

    result = _seed_two_and_race(
        seed_fields_a, seed_fields_b, competitor_mutate, racer_mutate,
        "competitor edit B", "racer archive A", scratch_dir=scratch_dir,
    )
    result["archived_lifecycle_a"] = captured_a.get("record", {}).get("identity_lifecycle")
    result["edited_title_b"] = captured_b.get("record", {}).get("title_zh")
    return result


def _ambiguous_push_once(inner_run):
    """Wraps an existing cwd-bound git runner (e.g. one of _new_scratch_repo's
    or _clone's `_run` closures) so that the FIRST `git push` it executes
    actually runs to completion against the real scratch remote -- the push
    genuinely lands -- but is reported back to the caller as a failure
    regardless. This is the "ambiguous push outcome" case
    docs/exhibition-identity-idempotency-design-proposal.md's acceptance
    test 1 describes: the connection drops, or the process is killed, after
    the server has accepted the push but before the client observes
    success. Every call after the first `git push` (including any later
    push, and fetch/reset calls attempt_with_retry() issues on retry)
    behaves exactly like `inner_run`, with nothing injected."""
    state = {"fired": False}

    def wrapped(args, check=False):
        if not state["fired"] and len(args) >= 2 and args[0] == "git" and args[1] == "push":
            state["fired"] = True
            result = inner_run(args, check=False)
            if result.returncode != 0:
                # A genuine failure, not the ambiguous-success case under
                # test -- propagate faithfully, inject nothing.
                if check:
                    raise subprocess.CalledProcessError(
                        result.returncode, args, result.stdout, result.stderr,
                    )
                return result
            # The push actually succeeded on the remote. Report it to the
            # caller as if it failed anyway -- this IS the scenario under
            # test, not a real error.
            raise subprocess.CalledProcessError(
                1, args, "", "simulated ambiguous push outcome: connection lost after server-side success",
            )
        return inner_run(args, check=check)

    return wrapped


def run_dry_run_create_idempotent_retry(fields, *, create_request_id, scratch_dir):
    """Scenario: retry after an ambiguous push outcome (idempotency design
    proposal, proposed acceptance test 1). A create request's first
    attempt_with_retry() push genuinely lands on the remote, but the
    client-side git invocation is made to look like it failed (see
    _ambiguous_push_once) instead of a clean non-fast-forward rejection.
    attempt_with_retry() reacts exactly as it already does to a real
    rejection -- no code change to attempt_with_retry() itself was needed
    for this -- it fetches, resets to the new remote tip (which already
    contains the just-landed create, since the push really succeeded), and
    re-runs the SAME create_request_id-bearing mutate closure from
    build_add_mutate(). That closure must recognize its own already-landed
    record (same create_request_id, matching fingerprint) and resolve to
    it instead of minting a duplicate. authorize_create=True is passed
    explicitly here: this call IS the genuinely-new-record case (no prior
    record exists for this key before the test runs), so the safe create
    path's default-deny would otherwise refuse the very first attempt --
    this is not a bypass of the authorization check, it is the one call in
    this scenario where minting is actually intended. Returns attempts > 1
    and, verified against a FRESH CLONE of final remote state (not the
    working tree attempt_with_retry() happened to leave behind), exactly
    one record for this create_request_id."""
    registry, _run, bare, work = _new_scratch_repo(scratch_dir)
    ambiguous_run = _ambiguous_push_once(_run)
    captured = {}
    result = attempt_with_retry(
        registry,
        build_add_mutate(fields, captured, create_request_id=create_request_id, authorize_create=True),
        "idempotent create under ambiguous push", run=ambiguous_run,
    )

    # Fresh-remote verification: clone the bare remote again, independent
    # of `registry` (which is _new_scratch_repo()'s own working clone and
    # could in principle diverge from what was actually pushed). Mirrors
    # _seed_two_and_race()'s "work_verify" clone technique.
    verify_dir = Path(scratch_dir) / "work_verify_ambiguous"
    subprocess.run(["git", "clone", str(bare), str(verify_dir)], check=True, capture_output=True)
    final = load_snapshot(verify_dir / "registry.json")

    return {
        "attempts": result["attempts"],
        "final_count": len(final),
        "final_ids": sorted(r["exhibition_id"] for r in final),
        "exhibition_id": captured["record"]["exhibition_id"],
        "scratch_remote": str(bare),
        "scratch_work": str(work),
        "production_write": False,
    }


def run_dry_run_same_request_concurrent_creation(fields, *, create_request_id, scratch_dir):
    """Scenario: same-request concurrent creation (idempotency design
    proposal, proposed acceptance test 2) -- stricter than
    run_dry_run_concurrent_race(), which proves two DIFFERENT mutations
    both land with no lost update. Here two independent clones submit the
    LITERAL SAME create request (identical create_request_id AND identical
    fields) at the same time. Writer "first" completes and pushes first;
    writer "second" was cloned before "first"'s push landed, so its own
    first push attempt is genuinely rejected (non-fast-forward) --
    attempt_with_retry() fetches, resets to the new tip (which already
    contains "first"'s landed record, bearing this exact
    create_request_id), and re-runs "second"'s identical mutate closure,
    which must recognize the match and resolve to "first"'s exhibition_id
    rather than minting a duplicate. Both callers must end up pointing at
    the SAME single record; the registry must contain exactly one."""
    scratch_dir = Path(scratch_dir)
    bare = scratch_dir / "remote.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)

    def _clone(name):
        work = scratch_dir / name
        subprocess.run(["git", "clone", str(bare), str(work)], check=True, capture_output=True)
        registry = work / "registry.json"

        def _run(args, check=False):
            return subprocess.run(args, cwd=work, check=check, capture_output=True, text=True)
        return registry, _run, work

    registry_seed, run_seed, work_seed = _clone("work_seed")
    save_snapshot(registry_seed, [], initialize=True)
    run_seed(["git", "add", "registry.json"], check=True)
    run_seed(["git", "-c", "user.name=dry-run", "-c", "user.email=dry-run@example.invalid",
              "commit", "-m", "seed"], check=True)
    run_seed(["git", "push", "-u", "origin", "main"], check=True)

    # Both callers clone AFTER the seed exists, but BEFORE either
    # mutation lands -- same discipline as run_dry_run_concurrent_race().
    registry_first, run_first, work_first = _clone("work_first")
    registry_second, run_second, work_second = _clone("work_second")

    # authorize_create=True: both callers believe they may be the one
    # minting a genuinely new record for this key (neither has observed
    # the other's result yet) -- this is the intended, legitimate
    # new-record case the safe path's default-deny exists to gate, not a
    # bypass of it.
    captured_first, captured_second = {}, {}
    result_first = attempt_with_retry(
        registry_first,
        build_add_mutate(fields, captured_first, create_request_id=create_request_id, authorize_create=True),
        "first caller create", run=run_first,
    )
    # "second" still has the pre-"first" remote state cached locally; its
    # first push is rejected, forcing the real retry-and-rerun path -- on
    # retry it sees "first"'s already-landed record for this exact
    # create_request_id and resolves to it instead of minting a duplicate.
    result_second = attempt_with_retry(
        registry_second,
        build_add_mutate(fields, captured_second, create_request_id=create_request_id, authorize_create=True),
        "second caller create", run=run_second,
    )

    # Verify against a FRESH clone made after both calls landed, not the
    # working tree of either racing clone.
    registry_verify, _run_verify, work_verify = _clone("work_verify")
    final = load_snapshot(registry_verify)

    return {
        "attempts_first": result_first["attempts"],
        "attempts_second": result_second["attempts"],
        "exhibition_id_first": captured_first["record"]["exhibition_id"],
        "exhibition_id_second": captured_second["record"]["exhibition_id"],
        "final_count": len(final),
        "final_ids": sorted(r["exhibition_id"] for r in final),
        "scratch_remote": str(bare),
        "production_write": False,
    }


def run_dry_run_same_submission_concurrent_creation(
    fields, *, create_request_id, creation_event_id, submission_id, approval,
    creation_action_kind, reviewer_allowlist, scratch_dir,
):
    """Scenario: same-submission concurrent creation through the mechanism
    2a/2b evidence gate (scripts/exhibition_identity_creation_evidence.py's
    build_add_mutate_with_evidence()) -- the evidence-gated analogue of
    run_dry_run_same_request_concurrent_creation() above. Two independent
    clones submit the literal same evidence-backed request (identical
    create_request_id, submission_id, and fields) at the same time. Writer
    "first" lands first; writer "second" was cloned before "first"'s push
    landed, so its own first push is genuinely rejected -- on retry it must
    recognize the bijection as already satisfied by itself (same
    submission_id -> same create_request_id) and resolve to "first"'s
    exhibition_id via mechanism 1's own fingerprint-matching replay, rather
    than raising a bijection conflict or minting a duplicate. Both callers
    must end up pointing at the SAME single record; the registry must
    contain exactly one, and it must carry the bound submission_id."""
    scratch_dir = Path(scratch_dir)
    bare = scratch_dir / "remote.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)

    def _clone(name):
        work = scratch_dir / name
        subprocess.run(["git", "clone", str(bare), str(work)], check=True, capture_output=True)
        registry = work / "registry.json"

        def _run(args, check=False):
            return subprocess.run(args, cwd=work, check=check, capture_output=True, text=True)
        return registry, _run, work

    registry_seed, run_seed, work_seed = _clone("work_seed")
    save_snapshot(registry_seed, [], initialize=True)
    run_seed(["git", "add", "registry.json"], check=True)
    run_seed(["git", "-c", "user.name=dry-run", "-c", "user.email=dry-run@example.invalid",
              "commit", "-m", "seed"], check=True)
    run_seed(["git", "push", "-u", "origin", "main"], check=True)

    registry_first, run_first, work_first = _clone("work_first")
    registry_second, run_second, work_second = _clone("work_second")

    captured_first, captured_second = {}, {}
    mutate_kwargs = dict(
        create_request_id=create_request_id, creation_event_id=creation_event_id,
        submission_id=submission_id, approval=approval,
        creation_action_kind=creation_action_kind,
        reviewer_allowlist=reviewer_allowlist,
    )
    result_first = attempt_with_retry(
        registry_first,
        build_add_mutate_with_evidence(fields, captured=captured_first, **mutate_kwargs),
        "first caller evidence-gated create", run=run_first,
    )
    result_second = attempt_with_retry(
        registry_second,
        build_add_mutate_with_evidence(fields, captured=captured_second, **mutate_kwargs),
        "second caller evidence-gated create", run=run_second,
    )

    registry_verify, _run_verify, work_verify = _clone("work_verify")
    final = load_snapshot(registry_verify)

    return {
        "attempts_first": result_first["attempts"],
        "attempts_second": result_second["attempts"],
        "exhibition_id_first": captured_first["record"]["exhibition_id"],
        "exhibition_id_second": captured_second["record"]["exhibition_id"],
        "final_count": len(final),
        "final_ids": sorted(r["exhibition_id"] for r in final),
        "final_submission_ids": sorted(r.get("submission_id") for r in final),
        "scratch_remote": str(bare),
        "production_write": False,
    }


def run_dry_run_submission_bijection_race(
    fields_first, fields_second, *, create_request_id_first, create_request_id_second,
    creation_event_id_first, creation_event_id_second,
    submission_id, approval_first, approval_second, creation_action_kind,
    reviewer_allowlist, scratch_dir,
):
    """Scenario: atomic bijection under real concurrency. Two independent
    clones submit DIFFERENT create requests (different create_request_id,
    different fields) that both claim the SAME submission_id -- a genuine
    attempted reuse of one piece of creation evidence for two different
    mutations, design doc section 2a point 6's "Conflict" case, exercised
    under the same push-rejection-then-retry race every other concurrent
    scenario in this module uses. Writer "first" lands first and mints,
    binding submission_id to create_request_id_first. Writer "second" was
    cloned before "first"'s push landed; its own first push is genuinely
    rejected, forcing a real retry -- on retry it must see "first"'s
    already-landed binding and raise SubmissionBijectionConflictError, not
    silently mint a second record or silently overwrite the binding.
    attempt_with_retry() itself does not catch this (it is not a push
    rejection -- it is this module's own mutate() closure raising on a
    valid, re-fetched snapshot), so this function expects "second"'s call
    to attempt_with_retry() to raise, and captures that outcome rather than
    treating it as a harness failure. The registry must end up containing
    EXACTLY "first"'s record and nothing from "second" -- zero identity
    action taken for the rejected conflict, verified against a fresh
    clone, not either racing clone's own working tree.

    approval_first and approval_second are separate (not a single shared
    approval) because each must now be bound (bound_create_request_id) to
    its OWN create_request_id -- a single approval object cannot validly
    bind to two different create_request_ids at once per PR #157's review.
    This scenario's actual point is that the registry-level bijection scan,
    not request-shape validation, is what catches "second"'s conflict --
    each approval must independently pass its own caller's request-shape
    checks for that to be true."""
    scratch_dir = Path(scratch_dir)
    bare = scratch_dir / "remote.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)

    def _clone(name):
        work = scratch_dir / name
        subprocess.run(["git", "clone", str(bare), str(work)], check=True, capture_output=True)
        registry = work / "registry.json"

        def _run(args, check=False):
            return subprocess.run(args, cwd=work, check=check, capture_output=True, text=True)
        return registry, _run, work

    registry_seed, run_seed, work_seed = _clone("work_seed")
    save_snapshot(registry_seed, [], initialize=True)
    run_seed(["git", "add", "registry.json"], check=True)
    run_seed(["git", "-c", "user.name=dry-run", "-c", "user.email=dry-run@example.invalid",
              "commit", "-m", "seed"], check=True)
    run_seed(["git", "push", "-u", "origin", "main"], check=True)

    registry_first, run_first, work_first = _clone("work_first")
    registry_second, run_second, work_second = _clone("work_second")

    captured_first, captured_second = {}, {}
    result_first = attempt_with_retry(
        registry_first,
        build_add_mutate_with_evidence(
            fields_first, captured=captured_first, create_request_id=create_request_id_first,
            creation_event_id=creation_event_id_first,
            submission_id=submission_id, approval=approval_first,
            creation_action_kind=creation_action_kind, reviewer_allowlist=reviewer_allowlist,
        ),
        "first caller claims submission_id", run=run_first,
    )

    conflict_error = None
    try:
        attempt_with_retry(
            registry_second,
            build_add_mutate_with_evidence(
                fields_second, captured=captured_second, create_request_id=create_request_id_second,
                creation_event_id=creation_event_id_second,
                submission_id=submission_id, approval=approval_second,
                creation_action_kind=creation_action_kind, reviewer_allowlist=reviewer_allowlist,
            ),
            "second caller attempts to reuse the same submission_id", run=run_second,
        )
    except SubmissionBijectionConflictError as exc:
        conflict_error = str(exc)

    registry_verify, _run_verify, work_verify = _clone("work_verify")
    final = load_snapshot(registry_verify)

    return {
        "attempts_first": result_first["attempts"],
        "exhibition_id_first": captured_first["record"]["exhibition_id"],
        "second_raised_bijection_conflict": conflict_error is not None,
        "second_conflict_message": conflict_error,
        "second_captured_record": captured_second.get("record"),
        "final_count": len(final),
        "final_ids": sorted(r["exhibition_id"] for r in final),
        "scratch_remote": str(bare),
        "production_write": False,
    }


def run_dry_run_reattachment_submission_race(
    fields, *, submission_id, target_exhibition_id_first, target_exhibition_id_second,
    approval_first, approval_second, creation_event_id_first, creation_event_id_second,
    creation_action_kind, reviewer_allowlist, candidate_ids, registry_snapshot_hash,
    scratch_dir,
):
    """Scenario: mechanism 3's reattachment path (build_reattach_mutate())
    under real concurrency -- the reattach-path analogue of
    run_dry_run_submission_bijection_race() above, added per round 4's
    review ("add real bare-git retry/concurrency tests for reattach and
    cross-path races"). Two independent clones submit the SAME
    submission_id, reattaching it onto two DIFFERENT existing targets
    (target_exhibition_id_first vs target_exhibition_id_second) -- a
    genuine attempted reuse of one piece of reattachment evidence for two
    different mutations. The registry is seeded with BOTH targets already
    present, with content identical to `fields` on both, so a reviewer
    genuinely faced an ambiguous two-candidate resemblance set and
    candidate_ids (shared by both callers, the exact set the reviewer
    looked at) legitimately contains both.

    Writer "first" lands first and reattaches submission_id onto
    target_exhibition_id_first. Writer "second" was cloned before
    "first"'s push landed, so its own first push (reattaching onto
    target_exhibition_id_second) is genuinely rejected by git -- on retry,
    re-fetching the post-"first" snapshot, build_reattach_mutate()'s own
    scan (scripts.exhibition_identity_reattachment_scan.
    scan_reattachment_events()) must find submission_id already bound to
    target_exhibition_id_first and raise ReattachmentEvidenceReuseError,
    not silently reattach onto target_exhibition_id_second too.
    attempt_with_retry() itself does not catch this (it is not a push
    rejection -- it is this module's own mutate() closure raising on a
    valid, re-fetched snapshot), so "second"'s call is expected to raise,
    captured as an outcome rather than a harness failure. The registry
    must end up with EXACTLY "first"'s reattachment evidence on
    target_exhibition_id_first and nothing from "second"."""
    scratch_dir = Path(scratch_dir)
    bare = scratch_dir / "remote.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)

    def _clone(name):
        work = scratch_dir / name
        subprocess.run(["git", "clone", str(bare), str(work)], check=True, capture_output=True)
        registry = work / "registry.json"

        def _run(args, check=False):
            return subprocess.run(args, cwd=work, check=check, capture_output=True, text=True)
        return registry, _run, work

    seed_records = [
        dict(fields, exhibition_id=target_exhibition_id_first),
        dict(fields, exhibition_id=target_exhibition_id_second),
    ]
    registry_seed, run_seed, work_seed = _clone("work_seed")
    save_snapshot(registry_seed, seed_records, initialize=True)
    run_seed(["git", "add", "registry.json"], check=True)
    run_seed(["git", "-c", "user.name=dry-run", "-c", "user.email=dry-run@example.invalid",
              "commit", "-m", "seed"], check=True)
    run_seed(["git", "push", "-u", "origin", "main"], check=True)

    registry_first, run_first, work_first = _clone("work_first")
    registry_second, run_second, work_second = _clone("work_second")

    captured_first, captured_second = {}, {}
    result_first = attempt_with_retry(
        registry_first,
        build_reattach_mutate(
            fields, target_exhibition_id=target_exhibition_id_first, submission_id=submission_id,
            approval=approval_first, creation_event_id=creation_event_id_first,
            creation_action_kind=creation_action_kind, reviewer_allowlist=reviewer_allowlist,
            candidate_ids=candidate_ids, registry_snapshot_hash=registry_snapshot_hash,
            captured=captured_first,
        ),
        "first caller reattaches submission onto target_first", run=run_first,
    )

    reuse_error = None
    try:
        attempt_with_retry(
            registry_second,
            build_reattach_mutate(
                fields, target_exhibition_id=target_exhibition_id_second, submission_id=submission_id,
                approval=approval_second, creation_event_id=creation_event_id_second,
                creation_action_kind=creation_action_kind, reviewer_allowlist=reviewer_allowlist,
                candidate_ids=candidate_ids, registry_snapshot_hash=registry_snapshot_hash,
                captured=captured_second,
            ),
            "second caller attempts to reuse the same submission_id onto target_second", run=run_second,
        )
    except ReattachmentEvidenceReuseError as exc:
        reuse_error = str(exc)

    registry_verify, _run_verify, work_verify = _clone("work_verify")
    final = load_snapshot(registry_verify)
    final_first = next(r for r in final if r["exhibition_id"] == target_exhibition_id_first)
    final_second = next(r for r in final if r["exhibition_id"] == target_exhibition_id_second)

    return {
        "attempts_first": result_first["attempts"],
        "second_raised_reuse_conflict": reuse_error is not None,
        "second_conflict_message": reuse_error,
        "second_captured_record": captured_second.get("record"),
        "final_target_first_evidence_count": len(final_first.get("reattachment_evidence", [])),
        "final_target_second_evidence_count": len(final_second.get("reattachment_evidence", [])),
        "scratch_remote": str(bare),
        "production_write": False,
    }


def run_dry_run_cross_path_event_reuse_race(
    fields_create, fields_reattach, *, target_exhibition_id, create_request_id,
    submission_id_create, submission_id_reattach, approval_create, approval_reattach,
    shared_creation_event_id, creation_action_kind, reviewer_allowlist, candidate_ids,
    registry_snapshot_hash, scratch_dir,
):
    """Scenario: cross-path event reuse under real concurrency -- round 4's
    review explicitly asked for this in addition to the same-path race
    above ("add real bare-git retry/concurrency tests for reattach and
    cross-path races"). One clone CREATES a brand new record (mechanism
    2a's build_add_mutate_with_evidence()); a second, independent clone
    simultaneously REATTACHES an unrelated submission onto an existing
    target (mechanism 3's build_reattach_mutate()) -- but the two
    requests, by caller error or a genuine same-real-world-event
    collision, carry the SAME shared_creation_event_id. The same
    real-world event can never authorize two different mutations, whether
    a create or a reattach -- see ReattachmentEvidenceReuseError's and
    ApprovalEventReuseError's cross-path checks (both now backed by the
    shared leaf scan scripts.exhibition_identity_reattachment_scan).

    Writer "creator" lands first, binding shared_creation_event_id to
    create_request_id. Writer "reattacher" was cloned before "creator"'s
    push landed, so its own first push is genuinely rejected -- on retry,
    re-fetching the post-"creator" snapshot, build_reattach_mutate()'s own
    cross-path check (via
    scripts.exhibition_identity_creation_evidence._scan_for_approval_event_id_reuse())
    must find shared_creation_event_id already bound to create_request_id
    and raise ReattachmentEvidenceReuseError, not silently reattach using
    an event a create already consumed."""
    scratch_dir = Path(scratch_dir)
    bare = scratch_dir / "remote.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)

    def _clone(name):
        work = scratch_dir / name
        subprocess.run(["git", "clone", str(bare), str(work)], check=True, capture_output=True)
        registry = work / "registry.json"

        def _run(args, check=False):
            return subprocess.run(args, cwd=work, check=check, capture_output=True, text=True)
        return registry, _run, work

    seed_records = [dict(fields_reattach, exhibition_id=target_exhibition_id)]
    registry_seed, run_seed, work_seed = _clone("work_seed")
    save_snapshot(registry_seed, seed_records, initialize=True)
    run_seed(["git", "add", "registry.json"], check=True)
    run_seed(["git", "-c", "user.name=dry-run", "-c", "user.email=dry-run@example.invalid",
              "commit", "-m", "seed"], check=True)
    run_seed(["git", "push", "-u", "origin", "main"], check=True)

    registry_create, run_create, work_create = _clone("work_create")
    registry_reattach, run_reattach, work_reattach = _clone("work_reattach")

    captured_create, captured_reattach = {}, {}
    result_create = attempt_with_retry(
        registry_create,
        build_add_mutate_with_evidence(
            fields_create, create_request_id=create_request_id,
            creation_event_id=shared_creation_event_id, submission_id=submission_id_create,
            approval=approval_create, creation_action_kind=creation_action_kind,
            reviewer_allowlist=reviewer_allowlist, captured=captured_create,
        ),
        "creator claims shared_creation_event_id", run=run_create,
    )

    reuse_error = None
    try:
        attempt_with_retry(
            registry_reattach,
            build_reattach_mutate(
                fields_reattach, target_exhibition_id=target_exhibition_id,
                submission_id=submission_id_reattach, approval=approval_reattach,
                creation_event_id=shared_creation_event_id, creation_action_kind=creation_action_kind,
                reviewer_allowlist=reviewer_allowlist, candidate_ids=candidate_ids,
                registry_snapshot_hash=registry_snapshot_hash, captured=captured_reattach,
            ),
            "reattacher attempts to reuse the creator's shared_creation_event_id", run=run_reattach,
        )
    except ReattachmentEvidenceReuseError as exc:
        reuse_error = str(exc)

    registry_verify, _run_verify, work_verify = _clone("work_verify")
    final = load_snapshot(registry_verify)
    final_target = next(r for r in final if r["exhibition_id"] == target_exhibition_id)

    return {
        "attempts_create": result_create["attempts"],
        "exhibition_id_created": captured_create["record"]["exhibition_id"],
        "reattacher_raised_reuse_conflict": reuse_error is not None,
        "reattacher_conflict_message": reuse_error,
        "reattacher_captured_record": captured_reattach.get("record"),
        "final_count": len(final),
        "final_target_evidence_count": len(final_target.get("reattachment_evidence", [])),
        "scratch_remote": str(bare),
        "production_write": False,
    }


def main():
    import argparse
    import tempfile
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Exhibition dataset to read (never written to).")
    args = parser.parse_args()
    data = json.loads(args.source.read_text(encoding="utf-8"))
    records = data if isinstance(data, list) else data["exhibitions"]
    with tempfile.TemporaryDirectory() as d:
        report = run_dry_run(records, scratch_dir=d)
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
