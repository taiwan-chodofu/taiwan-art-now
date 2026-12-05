"""Offline editorial lifecycle. Persists through exhibition_identity_transaction's
exclusive lock -- never calls load_snapshot/save_snapshot directly, since that
would let a concurrent writer interleave an unguarded read-modify-write and
silently lose one side's change."""
from scripts.exhibition_identity_transaction import transaction
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity_editor import update_record

def add_exhibition(path, fields):
    captured = {}
    transaction(path, build_add_mutate(fields, captured))
    return captured["record"]

def edit_exhibition(path, identity, changes):
    if "identity_lifecycle" in changes:
        raise ValueError("Use explicit lifecycle operation")
    return _change(path, identity, changes)

def archive_exhibition(path, identity):
    return _change(path, identity, {"identity_lifecycle":"archived"})

def _change(path, identity, changes):
    captured = {}
    transaction(path, build_change_mutate(identity, changes, captured))
    return captured["record"]

def build_add_mutate(fields, captured=None):
    """Returns a transaction()-compatible mutate(records)->records closure
    implementing "add one exhibition" -- the exact same mutation logic
    add_exhibition() uses internally. Exposed as its own function (rather
    than only inlined inside add_exhibition) so a caller that needs the
    git-commit/push/retry stack
    (scripts/exhibition_identity_commit_with_retry.attempt_with_retry) can
    drive this identical mutation without going through add_exhibition's
    own local-only transaction() call: nesting two transaction() calls
    against the same lock file would deadlock, since flock() is held for
    the duration of the outer call. If `captured` is supplied, the minted
    record is written into captured["record"] once the closure runs."""
    if captured is None:
        captured = {}
    def mutate(records):
        new, rejected = bootstrap([fields])
        if rejected or len(new) != 1:
            raise ValueError("Invalid new exhibition")
        record = new[0]
        record["identity_lifecycle"] = "active"
        captured["record"] = record
        return records + [record]
    return mutate

def build_change_mutate(identity, changes, captured=None):
    """Same purpose as build_add_mutate(), for the edit/archive case (both
    are a field-level change keyed by exhibition_id) -- the exact same
    mutation logic edit_exhibition()/archive_exhibition() use internally
    via _change(), exposed so a caller can drive it through
    attempt_with_retry() instead of _change()'s local-only transaction()
    call."""
    if captured is None:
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
    return mutate
