"""Linux single-host offline transaction; all writers must use this lock.

The "single-host" scope here is deliberate, not a gap: this project has no
long-running writer process and no shared filesystem between writers --
every real writer is a separate GitHub Actions job on its own ephemeral
runner VM, checking out its own copy of the registry file. flock() can
only ever see other writers on the SAME filesystem, so it protects against
two callers racing within one checkout (e.g. two threads, or two processes
sharing a runner). The cross-host race -- two separate CI jobs' checkouts
both trying to land their own commit -- is a different problem, solved at
a different layer: scripts/exhibition_identity_commit_with_retry.py's
attempt_with_retry() re-fetches and re-runs the mutation against the
losing writer's now-stale local copy. Making this lock distributed would
solve a race this architecture does not actually have."""
import fcntl
import os
from pathlib import Path
from scripts.exhibition_identity_snapshot import load_snapshot, save_snapshot

def transaction(path, mutate):
    path=Path(path)
    with open(path.with_name(path.name+".lock"),"a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        previous=load_snapshot(path)
        backup=path.with_name(path.name+".backup")
        # Never overwrite the recovery snapshot before validating the mutation.
        from copy import deepcopy
        from scripts.exhibition_identity import IdentityRegistry
        updated=mutate(deepcopy(previous))
        IdentityRegistry(updated)
        if not {r["exhibition_id"] for r in previous} <= {r["exhibition_id"] for r in updated}:
            raise ValueError("Cannot remove identities")
        save_snapshot(backup,previous,initialize=not backup.exists())
        save_snapshot(path,updated)
        fd=os.open(path.parent,os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return updated
