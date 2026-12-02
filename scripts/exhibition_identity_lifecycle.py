"""Offline editorial lifecycle. Persists through exhibition_identity_transaction's
exclusive lock -- never calls load_snapshot/save_snapshot directly, since that
would let a concurrent writer interleave an unguarded read-modify-write and
silently lose one side's change."""
from scripts.exhibition_identity_transaction import transaction
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity_editor import update_record

def add_exhibition(path, fields):
    captured = {}
    def mutate(records):
        new, rejected = bootstrap([fields])
        if rejected or len(new) != 1:
            raise ValueError("Invalid new exhibition")
        record = new[0]
        record["identity_lifecycle"] = "active"
        captured["record"] = record
        return records + [record]
    transaction(path, mutate)
    return captured["record"]

def edit_exhibition(path, identity, changes):
    if "identity_lifecycle" in changes:
        raise ValueError("Use explicit lifecycle operation")
    return _change(path, identity, changes)

def archive_exhibition(path, identity):
    return _change(path, identity, {"identity_lifecycle":"archived"})

def _change(path, identity, changes):
    captured = {}
    def mutate(records):
        for i, record in enumerate(records):
            if record["exhibition_id"] == identity:
                updated = update_record(record, changes)
                captured["record"] = updated
                records = list(records)
                records[i] = updated
                return records
        raise KeyError(identity)
    transaction(path, mutate)
    return captured["record"]
