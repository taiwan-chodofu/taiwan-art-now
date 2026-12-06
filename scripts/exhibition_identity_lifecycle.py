"""Offline editorial lifecycle. Persists through exhibition_identity_transaction's
exclusive lock -- never calls load_snapshot/save_snapshot directly, since that
would let a concurrent writer interleave an unguarded read-modify-write and
silently lose one side's change.

FENCED FROM PRODUCTION: every path in this module (the safe idempotent path
AND the legacy path) is proven only against disposable scratch bare-git
repos in this project's own tests. None of it writes the real
exhibition_identity_registry.json, is reachable from any registered route,
or runs under any production cron/workflow today. Promoting any of it to a
real production writer requires its own separate, explicit owner review and
approval -- nothing here pre-authorizes that."""
import hashlib
import json
import re
from copy import deepcopy
from scripts.exhibition_identity_transaction import transaction
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity_editor import update_record


class InvalidCreateRequestError(ValueError):
    """Raised by the safe create path (build_add_mutate()/add_exhibition())
    when create_request_id is not a non-empty string -- None, an empty
    string, or any non-string type (int, list, ...). This path has no
    implicit/legacy fallback: omitting the key, or passing something that
    isn't a valid key, is a required-argument violation, not a signal to
    silently behave like the old no-idempotency code path. Callers that
    want the pre-idempotency manual-entry behavior must call
    add_exhibition_legacy()/build_add_mutate_legacy() explicitly instead --
    see those functions' docstrings."""


class IdempotencyConflictError(ValueError):
    """Raised when a create request's create_request_id already maps to an
    existing record whose creation payload fingerprint differs from this
    request's fields -- i.e. the caller is reusing an idempotency key for a
    logically different request. Never silently returns the stale record
    and never silently mints a second one in this case; the caller must
    resolve the conflict (new key, or confirm/correct the payload)."""


class CreateNotAuthorizedError(ValueError):
    """Raised when a create request's create_request_id does not resolve to
    any existing record AND the caller did not pass authorize_create=True
    explicitly. An absent/unresolved idempotency mapping must never, by
    itself, authorize minting a new record -- this generalizes the same
    principle PR #138's Scenario5AmbiguousIdentityTest established for a
    missing exhibition_id on an existing row ("missing ID alone must never
    authorize minting") to the request-identity case: missing MAPPING alone
    must never authorize minting either.

    authorize_create defaults to False (changed from an earlier, incorrect
    default of True that let authorization be skipped by omission -- opt-in
    safety is not explicit authorization). The caller must pass
    authorize_create=True explicitly, every time it actually intends to
    mint a genuinely new record."""


class CorruptIdempotencyRecordError(ValueError):
    """Raised when the registry's create_request_id/create_request_fingerprint
    bookkeeping cannot be trusted enough to resolve safely: a record whose
    stored fingerprint is missing or not a string, more than one record
    claiming the same create_request_id, or any record carrying exactly one
    of the two fields (an "orphaned" key or fingerprint -- see
    _scan_for_orphaned_idempotency_fields()). Fail closed rather than
    silently treating a corrupt/ambiguous mapping as "no prior request"
    (which would risk minting a duplicate) or as "an automatic match"
    (which would risk resolving to the wrong record).

    This detects specific, structurally-recognizable corruption shapes. It
    is NOT independent, out-of-band provenance verification and cannot
    detect corruption that happens to still look internally consistent
    (e.g. a fingerprint that was recomputed to match tampered fields, or a
    key/fingerprint pair copied verbatim onto the wrong record). Treat a
    clean pass through this check as "no corruption of the shapes this
    function knows how to recognize," not as a general correctness proof."""


def _fingerprint_fields(fields):
    """Deterministic content fingerprint of a create request's payload,
    used only to detect same-key/different-payload reuse of an idempotency
    key -- never used as the identity key itself (see
    docs/exhibition-identity-idempotency-design-proposal.md's explicit
    "avoid content-based identity inference": the identity key is the
    caller-supplied create_request_id, not this fingerprint)."""
    canonical = json.dumps(fields, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _is_well_formed_key(value):
    """A create_request_id is well-formed if it is a string with at least
    one non-whitespace character. A string that is merely non-empty but
    entirely whitespace (e.g. "   ") is NOT well-formed -- it is visually
    indistinguishable from "no key" to anyone editing the registry by hand
    but would still pass a bare `bool(value)` check, which is exactly the
    gap this stricter check closes."""
    return isinstance(value, str) and bool(value.strip())


_SHA256_HEX_PATTERN = re.compile(r"^[0-9a-f]{64}$")


def _is_well_formed_fingerprint(value):
    """A create_request_fingerprint is well-formed only if it is exactly a
    64-character lowercase hex SHA256 digest -- the precise shape
    _fingerprint_fields() always produces via hashlib.sha256(...).hexdigest().
    Anything else (wrong length, uppercase, non-hex characters, non-string)
    is rejected as malformed, not merely "present but unchecked".

    THIRD HOLD fix: this used to call .match(value) with a pattern
    anchored by ^...$. Without re.MULTILINE, Python's bare $ matches both
    at the absolute end of the string AND immediately before a single
    trailing newline -- so "<64 valid hex chars>\n" incorrectly passed.
    .fullmatch() has no such exception (confirmed empirically: a 64-hex
    string followed by "\n" fails fullmatch() regardless of whether the
    pattern itself still carries the now-redundant ^/$ anchors)."""
    return isinstance(value, str) and bool(_SHA256_HEX_PATTERN.fullmatch(value))


def _scan_for_orphaned_idempotency_fields(records):
    """Fail-closed integrity scan across the WHOLE records list (not just
    whatever record happens to match the current lookup key -- an orphaned
    or duplicated field living under a DIFFERENT key would never be found
    by the key-based match at all, so that match-scoped check alone cannot
    catch either). Called unconditionally by build_add_mutate()'s closure,
    since that path always requires a create_request_id and must not
    resolve against a registry it cannot trust.

    HOLD fix: this used to compare two VALIDITY booleans
    (_is_valid_fingerprint(key) != _is_valid_fingerprint(fingerprint)) to
    decide whether a record was "orphaned". That conflated "field absent"
    with "field present but malformed" -- both produced False under the
    old check, so a record where BOTH fields were present-but-invalid
    (e.g. a stray int instead of a string) looked identical to a record
    where both fields were legitimately absent, and silently passed the
    scan undetected. This version checks PRESENCE independently of
    well-formedness:

    THIRD HOLD fix: presence used to be checked with
    `record.get(key) is not None`, which conflates "key not in the dict
    at all" with "key is in the dict with an explicit JSON null value" --
    both return None from .get() and both fail `is not None`. But an
    explicitly-null field (key present, value null) is a PRESENT-but-
    invalid field, not an absent one -- it should be caught by the
    well-formedness check below, not silently treated as "no idempotency
    metadata yet". Presence is now checked via dict membership
    (`key in record`), which correctly treats an explicit null as
    present; the well-formedness checks already correctly reject None
    (both _is_well_formed_key() and _is_well_formed_fingerprint() start
    with an isinstance(value, str) check, so None fails immediately):
      - both absent: a legacy/untouched record -- fine, nothing to
        validate, continue to the next record.
      - exactly one present: always corrupt (an "orphaned" field), since
        the safe create path only ever writes both together in the same
        save_snapshot() call.
      - both present: each must independently be well-formed (a
        non-whitespace-only string key; a 64-char lowercase SHA256 hex
        fingerprint) or this is corrupt too -- "both present" no longer
        gets a free pass just because neither triggered the absence
        mismatch.
      - any create_request_id value seen on more than one record anywhere
        in the registry (regardless of whether it matches the key the
        CURRENT request is resolving) is corrupt: duplicate idempotency
        keys are never resolved by silently picking one. This subsumes,
        but does not replace, the len(matches) > 1 check further down in
        build_add_mutate()'s own closure, kept there as defense-in-depth
        the same way the matched-record fingerprint check is."""
    seen_keys = {}
    for record in records:
        key = record.get("create_request_id")
        fingerprint = record.get("create_request_fingerprint")
        key_present = "create_request_id" in record
        fingerprint_present = "create_request_fingerprint" in record
        if key_present != fingerprint_present:
            raise CorruptIdempotencyRecordError(
                f"record {record.get('exhibition_id')!r} has an orphaned idempotency "
                f"field -- exactly one of create_request_id={key!r}, "
                f"create_request_fingerprint={fingerprint!r} is present; the safe "
                "create path only ever writes both together, so one present without "
                "the other is corruption, not a legitimate 'no idempotency metadata "
                "yet' state"
            )
        if not key_present:
            continue
        if not _is_well_formed_key(key):
            raise CorruptIdempotencyRecordError(
                f"record {record.get('exhibition_id')!r} has a malformed "
                f"create_request_id (must be a non-empty, non-whitespace-only "
                f"string): {key!r}"
            )
        if not _is_well_formed_fingerprint(fingerprint):
            raise CorruptIdempotencyRecordError(
                f"record {record.get('exhibition_id')!r} has a malformed "
                f"create_request_fingerprint (must be a 64-character lowercase "
                f"SHA256 hex digest): {fingerprint!r}"
            )
        if key in seen_keys:
            raise CorruptIdempotencyRecordError(
                f"create_request_id={key!r} is shared by records {seen_keys[key]!r} "
                f"and {record.get('exhibition_id')!r} -- duplicate idempotency keys "
                "anywhere in the registry are never resolved by silently picking one"
            )
        seen_keys[key] = record.get("exhibition_id")


def add_exhibition(path, fields, *, create_request_id=None, authorize_create=False):
    """Safe create path. Requires create_request_id to be a non-empty
    string (raises InvalidCreateRequestError otherwise, including when
    omitted/None/empty/wrong-typed) and defaults to denying authorization
    to mint a genuinely new record (authorize_create defaults to False;
    see CreateNotAuthorizedError). For the pre-idempotency manual-entry
    behavior, call add_exhibition_legacy() instead -- see its docstring."""
    captured = {}
    transaction(path, build_add_mutate(
        fields, captured, create_request_id=create_request_id, authorize_create=authorize_create,
    ))
    return captured["record"]


def add_exhibition_legacy(path, fields):
    """Pre-idempotency manual-entry path: mints an exhibition from `fields`
    unconditionally, with no idempotency bookkeeping and no authorization
    check at all -- calling this function IS the authorization, exactly as
    add_exhibition() behaved before create_request_id/authorize_create
    existed. This is the explicit, intentional entry point for the common,
    simple case (everyday manual exhibition entry): a caller must choose
    this function BY NAME. There is no way to reach this behavior through
    add_exhibition()/build_add_mutate() by merely omitting their optional
    keyword arguments -- those now always require a valid create_request_id
    and always default-deny authorization for an unresolved key.

    FENCED FROM PRODUCTION. This legacy path exists ONLY to preserve
    today's simple-manual-entry behavior inside this research/scratch
    pipeline's own tests and dry-run scenarios, where it predates
    create_request_id/authorize_create entirely. It is not, by its
    existence here, a sanctioned entry point for any future production
    identity pilot -- promoting EITHER this legacy path OR the safe
    idempotent path (add_exhibition()/build_add_mutate()) to write the
    real exhibition_identity_registry.json, to be reachable from a
    registered route, or to run under any production cron/workflow
    requires its own separate, explicit owner review and approval. Nothing
    in this module should be read as pre-authorizing that."""
    captured = {}
    transaction(path, build_add_mutate_legacy(fields, captured))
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


def build_add_mutate_legacy(fields, captured=None):
    """Mutate closure for the legacy (pre-idempotency) add path -- the
    unconditional-mint logic add_exhibition_legacy() uses, with no
    create_request_id/authorize_create concept at all. Exposed separately
    (same rationale as build_add_mutate()'s own docstring) so a caller
    needing the git-retry stack (attempt_with_retry) can drive this path
    too, without nesting two transaction() locks. See
    add_exhibition_legacy()'s docstring: fenced from production, not a
    sanctioned entry point for any future production identity pilot."""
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


def build_add_mutate(fields, captured=None, *, create_request_id=None, authorize_create=False):
    """Returns a transaction()-compatible mutate(records)->records closure
    implementing the SAFE create path -- the exact same mutation logic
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

    THIS PATH REQUIRES EXPLICIT AUTHORIZATION, DEFAULT DENY. An earlier
    version of this function let create_request_id=None silently skip all
    idempotency/authorization logic and mint unconditionally -- that was
    opt-in safety (safe only if the caller remembered to pass a key), not
    explicit authorization. It is fixed as follows:
      - create_request_id must be a non-empty, non-whitespace-only string.
        None, "", "   ", or any non-string value (an int, a list, ...)
        raises InvalidCreateRequestError immediately, at build_add_mutate()
        call time (before any transaction()/lock is even taken) -- there is
        no implicit fallback to the old no-key behavior. Everyday manual
        exhibition entry that wants that behavior must call
        add_exhibition_legacy()/build_add_mutate_legacy() explicitly
        instead; it is a completely separate function with zero
        idempotency/authorization machinery, not reachable by omitting
        keyword arguments here.
      - authorize_create defaults to False and is STRICTLY type-checked:
        only the literal boolean True authorizes a mint, and only the
        literal boolean False is accepted as an explicit deny -- anything
        else (the string 'false', the string 'true', 1, 0, None, ...)
        raises InvalidCreateRequestError rather than being coerced.
        SECOND HOLD fix: an earlier version of this check used bare
        truthiness (`if not authorize_create`), under which the STRING
        'false' -- truthy in Python -- would have silently been treated as
        authorized. That could never happen with a fail-closed raise
        instead of a truthiness test. A create request whose key does not
        resolve to any existing record is REFUSED (CreateNotAuthorizedError)
        unless the caller explicitly passes the literal authorize_create=True.
        This applies even when create_request_id is also missing/invalid --
        "no key" alone no longer bypasses the authorization check the way
        it used to; key validation happens first and raises
        InvalidCreateRequestError, so the no-key + authorize_create=False
        combination is denied for being an invalid key, not silently
        treated as "nothing to authorize."

    create_request_id (caller-supplied, never derived from `fields`): an
    opaque token identifying "this logical create request", reused by the
    caller on every retry of what it considers the SAME request.
    Deliberately NOT content-based. (Correction, 2026-12-05: an earlier
    version of this docstring claimed the live registry's duplicate-UUID
    audit "confirmed" two legitimately different exhibitions share
    identical title/dates "in practice" -- that audit actually found the
    opposite, zero such duplicates across 155 entries; see
    docs/exhibition-identity-idempotency-design-proposal.md's mechanism-1
    section for the corrected citation.) The real reason content can never
    be used to infer "this is the same request" is simpler and doesn't
    depend on any observed duplicate: an ordinary edit to an already-minted
    record's title or dates would change a content-derived key, breaking
    the mapping between a retry and its original attempt -- true
    regardless of whether duplicate content has ever actually occurred.
    The
    mapping from create_request_id to the resulting exhibition_id is
    stored directly on the minted record itself (as create_request_id and
    create_request_fingerprint fields), not in a separate sidecar file or
    a separate commit -- so it is written atomically with the registry
    record it describes, by construction: there is no save_snapshot() call
    that can persist one without the other, and the existing
    transaction()/save_snapshot() "cannot remove identities" invariant
    already covers it too, since the mapping cannot outlive the record it
    is a field of. These two fields are immutable once set: update_record()
    (scripts/exhibition_identity_editor.py) refuses any edit payload that
    touches either field, the same way it already refuses to touch
    exhibition_id or mutate stored slugs.

    mutate(records) always runs _scan_for_orphaned_idempotency_fields()
    first, across the WHOLE records list -- not just whatever happens to
    match create_request_id -- then resolves create_request_id against
    every existing record's own create_request_id field before ever
    calling bootstrap():
      - No record carries this create_request_id yet:
          - authorize_create=True: mint a new record exactly as the legacy
            path does, then stamp it with create_request_id and a
            fingerprint of `fields` for future retries to match against.
          - authorize_create=False (the default): raise
            CreateNotAuthorizedError. See that class's docstring.
      - Exactly one record carries this create_request_id:
          - Its stored fingerprint is missing or not a string: raise
            CorruptIdempotencyRecordError (fail closed; never guess). In
            practice this is already caught by the orphan scan above, but
            kept here too as defense-in-depth on the specific matched
            record.
          - Its stored fingerprint matches fingerprint(fields): this is an
            idempotent replay of the same request (including one where the
            caller never observed the first attempt's actual outcome, e.g.
            an ambiguous/lost push response) -- resolve to the existing
            record, mint nothing, return `records` unchanged. authorize_create
            is irrelevant here: nothing new is being minted.
          - Its stored fingerprint differs: raise IdempotencyConflictError
            -- the caller is reusing a key for a different logical request.
      - More than one record carries this create_request_id: raise
        CorruptIdempotencyRecordError. This should be unreachable if every
        caller of this function goes through the fail-closed paths above,
        but a corrupt/hand-edited registry must never be silently resolved
        by picking one arbitrarily."""
    if captured is None:
        captured = {}
    if not _is_well_formed_key(create_request_id):
        raise InvalidCreateRequestError(
            f"create_request_id must be a non-empty, non-whitespace-only string on "
            f"the safe create path, got {create_request_id!r}. Use "
            "add_exhibition_legacy()/build_add_mutate_legacy() for the "
            "pre-idempotency manual-entry path instead -- it has no "
            "create_request_id/authorize_create concept at all."
        )
    if not isinstance(authorize_create, bool):
        raise InvalidCreateRequestError(
            f"authorize_create must be the literal boolean True or False, got "
            f"{authorize_create!r} ({type(authorize_create).__name__}). HOLD fix: "
            "this used to be checked with a bare truthiness test (`if not "
            "authorize_create`), so a caller accidentally passing the STRING "
            "'false' -- truthy in Python -- would have been treated as authorized. "
            "Truthy-but-non-bool values (the string 'false'/'true', 1, 0, ...) must "
            "never silently authorize or deny a mint; pass an actual bool."
        )

    def mutate(records):
        _scan_for_orphaned_idempotency_fields(records)
        matches = [r for r in records if r.get("create_request_id") == create_request_id]
        if len(matches) > 1:
            raise CorruptIdempotencyRecordError(
                f"multiple records share create_request_id={create_request_id!r}"
            )
        if matches:
            prior = matches[0]
            prior_fingerprint = prior.get("create_request_fingerprint")
            if not _is_well_formed_fingerprint(prior_fingerprint):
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
        if authorize_create is not True:
            raise CreateNotAuthorizedError(
                f"create_request_id={create_request_id!r} has no existing record and "
                "authorize_create was not explicitly True -- refusing to mint"
            )
        new, rejected = bootstrap([fields])
        if rejected or len(new) != 1:
            raise ValueError("Invalid new exhibition")
        record = new[0]
        record["identity_lifecycle"] = "active"
        record["create_request_id"] = create_request_id
        record["create_request_fingerprint"] = _fingerprint_fields(fields)
        captured["record"] = record
        return records + [record]
    return mutate

def build_change_mutate(identity, changes, captured=None):
    """Same purpose as build_add_mutate()/build_add_mutate_legacy(), for the
    edit/archive case (both are a field-level change keyed by
    exhibition_id) -- the exact same mutation logic
    edit_exhibition()/archive_exhibition() use internally via _change(),
    exposed so a caller can drive it through attempt_with_retry() instead
    of _change()'s local-only transaction() call. update_record()
    (scripts/exhibition_identity_editor.py) is the single shared
    implementation both this function and _change() funnel through, and it
    refuses any `changes` payload that touches create_request_id or
    create_request_fingerprint -- those fields are immutable once the
    create path sets them, the same way exhibition_id and stored slugs
    already are."""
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
