"""Commits an identity snapshot change back to git -- the only persistence
boundary this repo actually has (Render's web service has no disk per
render.yaml; a write only survives past the next deploy/restart once it is
a commit on the tracked branch). Mirrors the existing, already-proven
archive-expired.yml pattern exactly, rather than introducing a new one.
Never pushes anything if nothing is actually staged.
"""
import os
import subprocess
from pathlib import Path


class StagingGuardError(RuntimeError):
    """The git index is not exactly what this commit is allowed to contain (or cannot be read).
    Raised BEFORE anything is committed/reset; the index is never touched by the guard."""


def _git_out(run, args):
    r = run(args)
    if getattr(r, "returncode", 1) != 0 or not isinstance(getattr(r, "stdout", None), str):
        raise StagingGuardError(f"cannot inspect the git index ({' '.join(args[1:])}): fail closed")
    return r.stdout


def staged_names(run):
    """Names currently staged (relative to the repo root). Any git failure raises StagingGuardError."""
    return {n for n in _git_out(run, ["git", "diff", "--cached", "--name-only", "-z"]).split("\0") if n}


def assert_index_clean(run):
    """Strict-mode preflight: nothing at all may be pre-staged (an unrelated staged file would otherwise be
    swallowed by the next `git commit`, or destroyed by a retry's `git reset --hard`)."""
    names = staged_names(run)
    if names:
        raise StagingGuardError("refusing: the index already holds staged changes: " + ", ".join(sorted(names)))


def _allowed_names(run, paths):
    top = os.path.realpath(_git_out(run, ["git", "rev-parse", "--show-toplevel"]).strip())
    out = set()
    for p in paths:
        p = str(p)
        rel = os.path.relpath(os.path.realpath(p), top) if os.path.isabs(p) else os.path.normpath(p)
        out.add(rel.replace(os.sep, "/"))
    return out


def commit_and_push(path, message, *, extra_paths=(), strict_staging=False, run=subprocess.run):
    """`extra_paths` (default none: behaviour unchanged for every existing caller) are staged in the
    SAME `git add` as `path`, so the registry and the publication file it projects into land in ONE
    commit, or (if any path cannot be staged) none of them is staged and nothing is committed.
    `strict_staging=True` (default False: legacy callers unchanged) additionally requires an EMPTY index
    before `git add`, and that the staged set after `git add` is a subset of exactly {path, *extra_paths}
    before committing; any violation, or any failure to read the index, raises StagingGuardError (fail
    closed) and nothing is committed or pushed."""
    path = Path(path)
    if strict_staging:
        assert_index_clean(run)
    run(["git", "add", str(path), *(str(p) for p in extra_paths)], check=True)
    if strict_staging:
        extra = staged_names(run) - _allowed_names(run, [path, *extra_paths])
        if extra:
            raise StagingGuardError("refusing to commit: staged paths outside the allowed set: " + ", ".join(sorted(extra)))
    staged = run(["git", "diff", "--cached", "--quiet"])
    if strict_staging and staged.returncode not in (0, 1):
        # `--quiet` exits 0 (nothing staged) or 1 (something staged); anything else is a git error,
        # which the legacy code reads as "has changes" and commits. Strict mode fails closed instead.
        raise StagingGuardError(f"git diff --cached --quiet failed (rc={staged.returncode}): fail closed")
    if staged.returncode == 0:
        return {"status": "no_changes"}
    run(["git",
         "-c", "user.name=github-actions[bot]",
         "-c", "user.email=github-actions[bot]@users.noreply.github.com",
         "commit", "-m", message], check=True)
    run(["git", "push"], check=True)
    return {"status": "pushed"}
