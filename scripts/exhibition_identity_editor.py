"""Pure editorial operations; callers must persist results transactionally."""
from copy import deepcopy
from uuid import uuid4
from scripts.exhibition_identity import valid_id

def create_record(fields, reserved_ids):
    if "exhibition_id" in fields:
        raise ValueError("New record must not supply an identity")
    record = deepcopy(fields)
    identity = str(uuid4())
    if identity in reserved_ids:
        raise ValueError("Generated identity already reserved")
    record["exhibition_id"] = identity
    return record

_IMMUTABLE_IDEMPOTENCY_FIELDS = ("create_request_id", "create_request_fingerprint")

# Phase 2A (owner-approved scratch-only increment, 2026-12-09): `source` is
# a create-time provenance reference (see
# scripts/exhibition_identity_lifecycle.py's _is_well_formed_source()) and
# gets the exact same immutability protection as the pre-existing
# idempotency fields -- an ordinary edit/archive must never add, change, or
# strip it, even to set the same value it already has.
#
# `editorial_approval` (the stamp the batch mint writes: batch_id, merge_commit, batch_sha256, ...)
# is added to the same list: it is written once by the mint (which sets it directly on the new
# record, not through update_record) and ordinary edits/archives must never add, change or strip it.
_IMMUTABLE_PROVENANCE_FIELDS = ("source", "editorial_approval")

def update_record(original, changes):
    identity = original.get("exhibition_id")
    if not valid_id(identity):
        raise ValueError("Existing record has no valid identity")
    if "exhibition_id" in changes and changes["exhibition_id"] != identity:
        raise ValueError("Identity is immutable")
    if 'slugs' in changes and changes['slugs'] != original.get('slugs'):
        raise ValueError('Stored slugs require a separate migration')
    for field in _IMMUTABLE_IDEMPOTENCY_FIELDS + _IMMUTABLE_PROVENANCE_FIELDS:
        if field in changes:
            raise ValueError(
                f"{field} is immutable once set by the create path -- ordinary "
                "edits/archives must never touch it, even to set the same value"
            )
    record = deepcopy(original)
    record.update(deepcopy(changes))
    return record
