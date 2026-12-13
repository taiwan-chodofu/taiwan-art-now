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
from scripts.exhibition_identity_git_commit import commit_and_push, assert_index_clean


def attempt_with_retry(path, mutate, message, *, max_attempts=3, extra_paths=(), strict_staging=False, run=subprocess.run):
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")
    path = Path(path)
    if strict_staging:
        assert_index_clean(run)  # BEFORE any mutation/fetch/`reset --hard`: a pre-staged file must survive a refusal
    last_error = None
    for attempt in range(max_attempts):
        if attempt > 0:
            run(["git", "fetch"], check=True)
            if strict_staging:
                assert_index_clean(run)  # re-checked: never `reset --hard` over staged work we did not stage
            run(["git", "reset", "--hard", "@{u}"], check=True)
        records = transaction(path, mutate)
        try:
            result = commit_and_push(path, message, extra_paths=extra_paths, strict_staging=strict_staging, run=run)
        except subprocess.CalledProcessError as e:
            last_error = e
            continue
        return dict(result, attempts=attempt + 1, records=records)
    raise last_error
