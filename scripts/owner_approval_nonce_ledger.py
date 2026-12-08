"""
Scratch extension to owner_approval_prototype.py: a durable, atomic,
restart-surviving nonce ledger, replacing that module's in-memory
VerifierState._consumed dict.

Still a prototype. No real key material. Not wired into any production
path. Reuses, rather than reinvents, the exact lock/atomic-write primitive
scripts/exhibition_identity_transaction.py already established for #157's
own single-host offline-writer problem: an flock()-held exclusive lock
around a read-mutate-write cycle, with the final write made durable via
os.fsync() on the containing directory fd. That file's own docstring
explains why this lock scope (single filesystem, single host) is
sufficient here and does not need to be distributed -- the same
reasoning applies unchanged to this ledger, since the verifier process
checking a nonce is the single-host case that file's docstring describes.

Linux/macOS only (imports fcntl), same as that file -- this is a known,
already-documented, pre-existing limitation of this subsystem on
Windows, not something newly introduced here.
"""
from __future__ import annotations

import fcntl
import json
import os
from pathlib import Path
from typing import Any


class NonceConflict(Exception):
    """Same nonce, different payload digest -- not a replay, a conflict."""


def _load(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read().strip()
    return json.loads(raw) if raw else {}


def _save_durably(path: Path, data: dict[str, Any]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, sort_keys=True, separators=(",", ":")))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def check_and_record(path, nonce: str, digest_hex: str, payload: dict[str, Any]) -> dict[str, Any]:
    """
    Atomic (lock-guarded) check-and-record of one nonce against the
    on-disk ledger at `path`. Returns the accepted payload.

      - unseen nonce: records (digest_hex, payload), returns payload
      - seen nonce, same digest_hex: exact replay, returns the
        previously-recorded payload unchanged (idempotent)
      - seen nonce, different digest_hex: raises NonceConflict

    The entire read-check-write sequence happens while holding a single
    flock() exclusive lock, so two processes racing on the same nonce
    cannot both observe "unseen" and both write -- exactly the race the
    in-memory dict in owner_approval_prototype.VerifierState cannot
    protect against once there is more than one verifier process, and
    cannot survive at all once the process restarts.
    """
    path = Path(path)
    lock_path = path.with_name(path.name + ".lock")
    with open(lock_path, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            ledger = _load(path)
            existing = ledger.get(nonce)
            if existing is not None:
                if existing["digest"] == digest_hex:
                    return existing["payload"]
                raise NonceConflict(nonce)
            ledger[nonce] = {"digest": digest_hex, "payload": payload}
            _save_durably(path, ledger)
            return payload
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
