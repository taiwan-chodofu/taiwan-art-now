"""Offline editorial lifecycle. Persists through exhibition_identity_transaction's
exclusive lock -- never calls load_snapshot/save_snapshot directly, since that
would let a concurrent writer interleave an unguarded read-modify-write and
silently lose one side's change."""
import hashlib
import json
from copy import deepcopy
from scripts.exhibition_identity_transaction import transaction
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity_editor import update_record


class IdempotencyConflictError(ValueError):
    """Raised when a create request's create_request_id already maps to an
    existing record whose creation payload fingerprint differs from this
    request's fields -- i.e. the caller is reusing an idempotency key for a
    logically different request. Never silently returns the stale record
    and never silently mints a second one in this case; the caller must
    resolve the conflict (new key, or confirm/correct the payload)."""


class CreateNotAuthorizedError(ValueError):
    """Raised when a create request's create_request_id does not resolve to
    any existing record AND the caller passed authorize_create=False. An
    absent/unresolved idempotency mapping must never, by itself, authorize
    minting a new record -- this generalizes the same principle PR #138's
    Scenario5AmbiguousIdentityTest established for a missing exhibition_id
    on an existing row ("missing ID alone must never authorize minting")
    to the request-identity case: missing MAPPING alone must never
    authorize minting either. The caller must explicitly assert
    authorize_create=True to mint when no prior record for this key exists."""


class CorruptIdempotencyRecordError(ValueError):
    """Raised when a record matching this create_request_id exists but its
    stored fingerprint is missing, not a string, or more than one record
    claims the same create_request_id. Fail closed rather than silently
    treating a corrupt/ambiguous mapping as "no prior request" (which would
    risk minting a duplicate) or as "an automatic match" (which would risk
    resolving to the wrong record)."""


def _fingerprint_fields(fields):
    """Deterministic content fingerprint of a create request's payload,
    used only to detect same-key/different-payload reuse of an idempotency
    key -- never used as the identity key itself (see
    docs/exhibition-identity-idempotency-design-proposal.md's explicit
    "avoid content-based identity inference": the identity key is the
    caller-supplied create_request_id, not this fingerprint)."""
    canonical = json.dumps(fields, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def add_exhibition(path, fields, *, create_request_id=None, authorize_create=True):
    captured = {}
    transaction(path, build_add_mutate(
        fields, captured, create_request_id=create_request_id, authorize_create=authorize_create,
    ))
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

def build_add_mutate(fields, captured=None, *, create_request_id=None, authorize_create=True):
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
    (or idempotently-resolved) record is written into captured["record"]
    once the closure runs.

    Everyday manual exhibition entry is unaffected: calling this (or
    add_exhibition()) with no create_request_id, as every existing caller
    still does, skips the idempotency block entirely and mints exactly as
    it always has -- no new required argument, no new failure mode for
    the simple case.

    create_request_id (optional, caller-supplied, never derived from
    `fields`): an opaque token identifying "this logical create request",
    reused by the caller on every retry of what it considers the SAME
    request. Deliberately NOT content-based -- two legitimately different
    exhibitions can share identical title/dates at the same venue (the
    live registry's duplicate-UUID audit confirmed this happens), so
    content can never be used to infer "this is the same request". The
    mapping from create_request_id to the resulting exhibition_id is
    stored directly on the minted record itself (as create_request_id and
    create_request_fingerprint fields), not in a separate sidecar file or
    a separate commit -- so it is written atomically with the registry
    record it describes, by construction: there is no save_snapshot() call
    that can persist one without the other, and the existing
    transaction()/save_snapshot() "cannot remove identities" invariant
    already covers it too, since the mapping cannot outlive the record it
    is a field of.

    When create_request_id is supplied, mutate(records) resolves it
    against every existing record's own create_request_id field before
    ever calling bootstrap():
      - No record carries this create_request_id yet:
          - authorize_create=True (the default): mint a new record exactly
            as the no-key path does, then stamp it with create_request_id
            and a fingerprint of `fields` for future retries to match
            against.
          - authorize_create=False: raise CreateNotAuthorizedError. An
            unresolved create_request_id must never, by itself, authorize
            minting -- see CreateNotAuthorizedError's docstring.
      - Exactly one record carries this create_request_id:
          - Its stored fingerprint is missing or not a string: raise
            CorruptIdempotencyRecordError (fail closed; never guess).
          - Its stored fingerprint matches fingerprint(fields): this is an
            idempotent replay of the same request (including one where the
            caller never observed the first attempt's actual outcome, e.g.
            an ambiguous/lost push response) -- resolve to the existing
            record, mint nothing, return `records` unchanged.
          - Its stored fingerprint differs: raise IdempotencyConflictError
            -- the caller is reusing a key for a different logical request.
      - More than one record carries this create_request_id: raise
        CorruptIdempotencyRecordError. This should be unreachable if every
        caller of this function goes through the fail-closed paths above,
        but a corrupt/hand-edited registry must never be silently resolved
        by picking one arbitrarily.

    authorize_create is unused when create_request_id is None -- there is
    nothing to authorize against; the no-key path's existing "calling this
    function at all is the authorization" semantics (unchanged, see the
    everyday-manual-entry note above) still apply."""
    if captured is None:
        captured = {}

    def mutate(records):
        if create_request_id is not None:
            matches = [r for r in records if r.get("create_request_id") == create_request_id]
            if len(matches) > 1:
                raise CorruptIdempotencyRecordError(
                    f"multiple records share create_request_id={create_request_id!r}"
                )
            if matches:
                prior = matches[0]
                prior_fingerprint = prior.get("create_request_fingerprint")
                if not isinstance(prior_fingerprint, str) or not prior_fingerprint:
                    raise CorruptIdempotencyRecordError(
                        f"record for create_request_id={create_request_id!r} has no valid "
                        "create_request_fingerprint -- cannot safely resolve this retry"
                    )
                if prior_fingerprint != _fingerprint_fields(fields):
                    raise IdempotencyConflictError(
                        f"create_request_id={create_request_id!r} was already used for a "
                        "different create payload"
                    )
                captured["record"] = deepcopy(prior)
                return records
            if not authorize_create:
                raise CreateNotAuthorizedError(
                    f"create_request_id={create_request_id!r} has no existing record and "
                    "authorize_create=False -- refusing to mint"
                )
        new, rejected = bootstrap([fields])
        if rejected or len(new) != 1:
            raise ValueError("Invalid new exhibition")
        record = new[0]
        record["identity_lifecycle"] = "active"
        if create_request_id is not None:
            record["create_request_id"] = create_request_id
            record["create_request_fingerprint"] = _fingerprint_fields(fields)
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
