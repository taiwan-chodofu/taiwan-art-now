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
from scripts.exhibition_identity_git_commit import commit_and_push


def attempt_with_retry(path, mutate, message, *, max_attempts=3, extra_paths=(), run=subprocess.run):
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")
    path = Path(path)
    last_error = None
    for attempt in range(max_attempts):
        if attempt > 0:
            run(["git", "fetch"], check=True)
            run(["git", "reset", "--hard", "@{u}"], check=True)
        records = transaction(path, mutate)
        try:
            result = commit_and_push(path, message, extra_paths=extra_paths, run=run)
        except subprocess.CalledProcessError as e:
            last_error = e
            continue
        return dict(result, attempts=attempt + 1, records=records)
    raise last_error
