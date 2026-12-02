"""Offline snapshot storage. Caller must provide exclusive writer access.
Not connected to production or user storage.
"""
import json
import os
import tempfile
from pathlib import Path
from scripts.exhibition_identity import IdentityRegistry

def load_snapshot(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != 1 or not isinstance(data.get("exhibitions"), list):
        raise ValueError("Invalid snapshot schema")
    IdentityRegistry(data["exhibitions"])
    return data["exhibitions"]

def save_snapshot(path, records, *, initialize=False):
    path = Path(path)
    if path.exists():
        if initialize:
            raise FileExistsError(path)
        previous = load_snapshot(path)
        if not {r["exhibition_id"] for r in previous} <= {r.get("exhibition_id") for r in records}:
            raise ValueError("Snapshot must preserve existing identities")
    elif not initialize:
        raise FileNotFoundError(path)
    IdentityRegistry(records)
    payload = json.dumps({"schema_version":1,"exhibitions":records}, ensure_ascii=False, allow_nan=False)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".identity-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        load_snapshot(temp)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
