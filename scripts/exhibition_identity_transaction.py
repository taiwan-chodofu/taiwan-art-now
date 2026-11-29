"""Linux single-host offline transaction; all writers must use this lock."""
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
