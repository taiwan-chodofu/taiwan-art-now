"""Composes transaction() + commit_and_push() with retry semantics correct
for this architecture: on a push rejection, two writers raced, and the
registry is structured data, not free text, so a git-level rebase of the
diff could silently merge conflicting edits wrong. The safe retry is to
discard the local attempt, pull the now-current remote state, and RE-RUN
the mutation against it from scratch -- exactly what transaction() already
does for a single attempt, repeated.

Still research-only: nothing calls attempt_with_retry() in production.
Preconditions on the real git repository (not needed for the injected-run
unit tests): the branch already has an upstream configured (`@{u}`
resolves), and `mutate` is safe to call more than once with different
`previous` each time (exhibition_identity_lifecycle's add/edit/archive
closures already satisfy this -- they only read `previous` as input, they
never assume it is the actual current remote state)."""
import subprocess
from pathlib import Path
from scripts.exhibition_identity_transaction import transaction
from scripts.exhibition_identity_git_commit import StagingGuardError, commit_and_push, assert_index_clean, assert_worktree_clean, staged_names


def attempt_with_retry(path, mutate, message, *, max_attempts=3, extra_paths=(), strict_staging=False, run=subprocess.run):
    """SCRATCH/DISPOSABLE-CLONE ASSUMPTION: every retry runs `git reset --hard @{u}`, which silently discards
    ANY uncommitted work in the working tree. Legacy default (strict_staging=False): nothing protects it, so
    the caller must hand this function a clean clone. strict_staging=True REFUSES (StagingGuardError, nothing
    mutated, reset, committed or pushed, the offending files untouched) when anything outside this call's own
    files is modified, staged or untracked -- checked before any mutation and again before every reset. Only
    the registry, `extra_paths` and transaction()'s `.lock`/`.backup` sidecars may be dirty on a retry. A
    `git commit` failure with paths still staged is a refusal, not a retry; only a rejected push (clean
    index, local commit present) is retried."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")
    path = Path(path)
    sidecars = [path.with_name(path.name + ".lock"), path.with_name(path.name + ".backup")]  # transaction()'s own files
    if strict_staging:
        assert_index_clean(run)  # BEFORE any mutation/fetch/`reset --hard`: a pre-staged file must survive a refusal
        assert_worktree_clean(run, allowed=sidecars)  # ... and so must ANY unstaged or untracked work: refuse, never discard
    last_error = None
    for attempt in range(max_attempts):
        if attempt > 0:
            run(["git", "fetch"], check=True)
            if strict_staging:
                assert_index_clean(run)  # re-checked: never `reset --hard` over staged work we did not stage
                # only OUR files (registry, publication, transaction sidecars) may be dirty here; anything else
                # (e.g. appeared while we were pushing) is someone's work and reset --hard would destroy it
                assert_worktree_clean(run, allowed=[path, *extra_paths, *sidecars])
            run(["git", "reset", "--hard", "@{u}"], check=True)
        records = transaction(path, mutate)
        try:
            result = commit_and_push(path, message, extra_paths=extra_paths, strict_staging=strict_staging, run=run)
        except subprocess.CalledProcessError as e:
            if strict_staging and staged_names(run):
                # `git commit` itself failed (hook, identity, ...): our own paths are still staged and no
                # commit exists. That is NOT a push race, so a retry (fetch + reset --hard) is wrong:
                # refuse, leave the index exactly as it is, and let the operator look.
                raise StagingGuardError("git commit failed with paths still staged; refusing to retry/reset: "
                                        + ", ".join(sorted(staged_names(run)))) from e
            last_error = e  # push rejected: the local commit exists, index is clean -> retry is safe
            continue
        return dict(result, attempts=attempt + 1, records=records)
    raise last_error
