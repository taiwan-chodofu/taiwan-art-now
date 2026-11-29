"""Offline editorial lifecycle; caller owns exclusive writer access."""
from scripts.exhibition_identity_snapshot import load_snapshot, save_snapshot
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity_editor import update_record

def add_exhibition(path, fields):
    records = load_snapshot(path)
    new, rejected = bootstrap([fields])
    if rejected or len(new) != 1:
        raise ValueError("Invalid new exhibition")
    record = new[0]
    record["identity_lifecycle"] = "active"
    save_snapshot(path, records + [record])
    return record

def edit_exhibition(path, identity, changes):
    if "identity_lifecycle" in changes:
        raise ValueError("Use explicit lifecycle operation")
    return _change(path, identity, changes)

def archive_exhibition(path, identity):
    return _change(path, identity, {"identity_lifecycle":"archived"})

def _change(path, identity, changes):
    records = load_snapshot(path)
    for i, record in enumerate(records):
        if record["exhibition_id"] == identity:
            updated = update_record(record, changes)
            records[i] = updated
            save_snapshot(path, records)
            return updated
    raise KeyError(identity)
