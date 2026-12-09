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
import difflib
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


class InvalidSourceError(ValueError):
    """Phase 2A (owner-approved scratch-only increment, 2026-12-09): raised
    by add_exhibition_for_submission() -- and by build_add_mutate()/
    add_exhibition() whenever a caller supplies a non-None `source` that is
    structurally malformed -- when `source` is missing or does not have the
    shape {"kind": <one of _SOURCE_KINDS>, "reference": <non-empty str>}.
    Same family/fail-closed posture as InvalidCreateRequestError, kept as a
    distinct class so a caller can tell "bad request id" apart from "bad
    source reference" programmatically.

    `source` is deliberately OPTIONAL on build_add_mutate()/add_exhibition()
    itself (default None, never validated when None) so every pre-existing
    caller and test of those two functions keeps working completely
    unchanged -- this increment does not retrofit a new required parameter
    onto the general-purpose safe-create path. The NEW, stricter
    requirement ("a new editorial submission must carry a source") lives
    only in the new, separate add_exhibition_for_submission() entry point
    below, which requires source unconditionally and then simply forwards
    it into build_add_mutate(). Existing registry records minted before
    this increment existed, which have no `source` field at all, are
    unaffected either way: absence of the field is never treated as
    malformance by _is_well_formed_source() (that function is only ever
    called on a caller-supplied value about to be used in a NEW create
    request, never against a stored record's possibly-absent field)."""


class DuplicateSourceError(ValueError):
    """Phase 2A: raised when a create request's `source` value already
    appears, verbatim, on another existing record -- even under a
    DIFFERENT create_request_id than the one that minted that record. This
    is a cross-request check, deliberately broader than mechanism 1's
    existing same-create_request_id idempotency (which only recognizes a
    retried create_request_id, not a reused source under a fresh one):
    the same submission must not be able to mint twice merely because the
    caller (or a retrying/confused client) generated a new
    create_request_id for what is, by its own cited source, the identical
    submission. Fails closed -- never silently mints a second record, never
    silently returns the pre-existing one (the caller passed a different
    create_request_id, so this is a reported conflict for a human to
    resolve, not an automatic resolution either way)."""


class LikelyDuplicateRequiresReviewError(ValueError):
    """Phase 2A: raised when a create request's `fields` resemble an
    existing record closely enough (exact museum+title+dates match, or a
    conservative fuzzy title match within the same museum and dates) that
    _detect_likely_duplicate() flags it, and the caller did not pass the
    explicit `duplicate_review_confirmed=True` acknowledgement. Mirrors
    docs/exhibition-identity-idempotency-design-proposal.md section 2b:
    detection is informational and never authorizes or denies a create by
    itself -- it only ever forces an explicit, recorded human choice before
    the create may proceed. Passing duplicate_review_confirmed=True records
    that choice and allows the create to continue despite the resemblance;
    the absence of that explicit flag fails closed to this error rather
    than silently creating or silently rejecting."""


_SOURCE_KINDS = frozenset({"github_issue", "manual_review"})


def _is_well_formed_source(value):
    """A `source` reference is well-formed only if it is a dict with
    exactly the two keys {"kind", "reference"}, `kind` is one of the fixed,
    closed _SOURCE_KINDS set (not caller-chosen free text), and `reference`
    is a non-empty, non-whitespace-only string. This is PROVENANCE
    METADATA, not authenticated proof -- nothing here verifies that the
    cited github_issue number or manual_review reference actually exists
    or was actually approved; it only records what the caller asserts, the
    same way docs/exhibition-identity-idempotency-design-proposal.md's
    "Minimal next increment: durable source authorization" section
    describes. Deliberately does NOT implement that document's larger,
    separate section 2a (fingerprint-bound, authenticated-reviewer,
    allowlisted approval records) -- that remains its own, separate,
    unimplemented, future increment."""
    if not isinstance(value, dict):
        return False
    if set(value.keys()) != {"kind", "reference"}:
        return False
    if value.get("kind") not in _SOURCE_KINDS:
        return False
    reference = value.get("reference")
    return isinstance(reference, str) and bool(reference.strip())


def _normalize_source(value):
    """Bounded review-fix round (owner-approved, 2026-12-09, item 1): the
    one place in this module that validates AND normalizes a caller-supplied
    `source` reference. build_add_mutate() and add_exhibition_for_submission()
    both call this instead of calling _is_well_formed_source() directly, so
    a stored/compared `source` is always already in its canonical form.

    Normalization: `reference` has surrounding whitespace trimmed. For
    kind="github_issue", `reference` may be given as a bare non-negative
    integer string or the same thing '#'-prefixed (e.g. "151", "#151", or
    " #151 "); all three canonicalize to the same bare-digit string
    ("151"). Without this, "#151" and "151" would wrongly look like two
    DIFFERENT sources to the cross-request duplicate-source check
    (DuplicateSourceError) and the idempotent-replay source-consistency
    check, letting the same real submission mint twice merely because one
    call happened to spell its issue reference differently than another. A
    kind="github_issue" reference that does not reduce to digits after
    stripping an optional leading '#' is REJECTED (InvalidSourceError) -- a
    deliberate tightening versus this module's prior behavior, which
    accepted any non-empty string reference for this kind regardless of
    shape. kind="manual_review" only has its reference trimmed; no numeric
    constraint applies to that kind.

    Raises InvalidSourceError for anything not well-formed even after
    normalization, including value=None -- so this function alone is
    sufficient for add_exhibition_for_submission()'s "source is
    unconditionally required" check. Returns the normalized
    {"kind", "reference"} dict on success; never mutates `value` itself."""
    if not isinstance(value, dict) or set(value.keys()) != {"kind", "reference"}:
        raise InvalidSourceError(
            "source must be a dict with exactly the keys {'kind', 'reference'}, "
            f"got {value!r}"
        )
    kind = value.get("kind")
    if kind not in _SOURCE_KINDS:
        raise InvalidSourceError(
            f"source['kind'] must be one of {sorted(_SOURCE_KINDS)!r}, got {kind!r}"
        )
    reference = value.get("reference")
    if not isinstance(reference, str):
        raise InvalidSourceError(f"source['reference'] must be a string, got {reference!r}")
    reference = reference.strip()
    if not reference:
        raise InvalidSourceError("source['reference'] must not be empty or whitespace-only")
    if kind == "github_issue":
        digits = reference[1:] if reference.startswith("#") else reference
        if not digits.isdigit():
            raise InvalidSourceError(
                "source['reference'] for kind='github_issue' must be a bare or "
                f"'#'-prefixed non-negative integer after trimming, got {value.get('reference')!r}"
            )
        reference = str(int(digits))
    return {"kind": kind, "reference": reference}


def _legacy_key(fields):
    """Same (museum, title, dates) tuple shape
    sync_exhibition_identity_registry.py's own _legacy_key() already uses
    for its dedup matching -- reused here only for the exact-match half of
    _detect_likely_duplicate()'s informational check, never imported from
    that module directly (this lifecycle module stays independent of the
    retired writer; duplicating this 2-line tuple shape locally is cheaper
    and safer than adding a cross-module import to a module that is
    explicitly fenced off from any further changes in this increment)."""
    title = fields.get("title_zh") or fields.get("title_en") or ""
    return (fields.get("museum"), title, fields.get("dates"))


_FUZZY_TITLE_SIMILARITY_THRESHOLD = 0.8


def _detect_likely_duplicate(fields, records):
    """Conservative, INFORMATIONAL-ONLY duplicate-likelihood check run
    against existing records before a genuinely new mint. Returns
    "exact_match_candidate", "fuzzy_match_candidate", or None. Never
    authorizes or denies anything by itself -- see
    LikelyDuplicateRequiresReviewError's docstring and
    docs/exhibition-identity-idempotency-design-proposal.md section 2b,
    whose sequencing/labels this mirrors in miniature (full detection
    pipeline deliberately out of scope here; this is the smallest version
    that can still gate a create on an explicit human choice).

    KNOWN LIMITATION (documented per owner-approved bounded review-fix
    round, 2026-12-09, item 3): both branches below require the
    candidate's `dates` string to be EXACTLY equal to an existing record's
    stored `dates` string (see the `existing.get("dates") != candidate_dates`
    guard in the fuzzy branch, and _legacy_key()'s tuple shape for the exact
    branch). An exhibition whose dates were corrected by ordinary editorial
    review -- even a trivial change such as extending an end date by one
    day -- will no longer be recognized as resembling its own earlier
    submission by either branch, even with an identical or near-identical
    title. This is a deliberate, accepted limitation, not a bug to work
    around here: it is the smallest version of this check that can still
    gate a create on an explicit human choice, and extending it to
    recognize overlapping-but-not-identical date ranges (or to re-run
    detection after an edit) would be a new matching subsystem -- explicitly
    out of scope for this bounded increment. A submission whose dates were
    corrected after the fact is expected to be caught by ordinary human
    editorial review of the submission queue, not by a smarter automated
    matcher. See FuzzyDuplicateDetectionLimitationTests for a
    characterization test locking in this exact behavior."""
    candidate_key = _legacy_key(fields)
    for existing in records:
        if _legacy_key(existing) == candidate_key:
            return "exact_match_candidate"
    candidate_title = candidate_key[1]
    candidate_museum = fields.get("museum")
    candidate_dates = fields.get("dates")
    if not candidate_title or not candidate_museum:
        return None
    for existing in records:
        if existing.get("museum") != candidate_museum:
            continue
        if existing.get("dates") != candidate_dates:
            continue
        existing_title = existing.get("title_zh") or existing.get("title_en") or ""
        if not existing_title or existing_title == candidate_title:
            continue
        ratio = difflib.SequenceMatcher(None, candidate_title, existing_title).ratio()
        if ratio >= _FUZZY_TITLE_SIMILARITY_THRESHOLD:
            return "fuzzy_match_candidate"
    return None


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


def add_exhibition(
    path, fields, *, create_request_id=None, authorize_create=False,
    source=None, duplicate_review_confirmed=False,
):
    """Safe create path. Requires create_request_id to be a non-empty
    string (raises InvalidCreateRequestError otherwise, including when
    omitted/None/empty/wrong-typed) and defaults to denying authorization
    to mint a genuinely new record (authorize_create defaults to False;
    see CreateNotAuthorizedError). For the pre-idempotency manual-entry
    behavior, call add_exhibition_legacy() instead -- see its docstring.

    Phase 2A additions (both default to an inert no-op, so every
    pre-existing caller is unaffected): `source`, an optional structured
    provenance reference (see _is_well_formed_source()'s docstring --
    provenance metadata, not authenticated proof); and
    `duplicate_review_confirmed`, an explicit acknowledgement required only
    when _detect_likely_duplicate() flags the candidate as resembling an
    existing record. See add_exhibition_for_submission() for the dedicated,
    source-required entry point new editorial submissions should actually
    use."""
    captured = {}
    transaction(path, build_add_mutate(
        fields, captured, create_request_id=create_request_id, authorize_create=authorize_create,
        source=source, duplicate_review_confirmed=duplicate_review_confirmed,
    ))
    return captured["record"]


def add_exhibition_for_submission(
    path, fields, *, create_request_id, source, authorize_create=False,
    duplicate_review_confirmed=False,
):
    """Phase 2A (owner-approved scratch-only increment, 2026-12-09): the
    one entry point intended for an actual new editorial submission --
    "ordinary recorded GitHub editorial approval ... deliberate manual
    invocation" per the directive, not a scheduled/automatic writer (the
    retired cron stays retired; this function is never called from any
    workflow, route, or schedule in this change). Unlike add_exhibition()/
    build_add_mutate(), `source` here is UNCONDITIONALLY REQUIRED -- a
    missing or malformed source fails closed with InvalidSourceError before
    anything else is checked, including before create_request_id/
    authorize_create validation, since a submission with no provenance
    reference at all should never reach this specific entry point in the
    first place. Callers that genuinely have no submission reference should
    use add_exhibition() instead, where source stays optional.

    Still scratch-only, still fenced from production, same as every other
    function in this module: this does not write the real
    exhibition_identity_registry.json, is not reachable from any registered
    route, and does not reinstate or modify the retired writer
    (sync_exhibition_identity_registry.py / WRITER_RETIRED) in any way.
    Promoting this to a real production entry point requires its own
    separate, explicit owner review and approval, same as every other path
    in this module."""
    source = _normalize_source(source)
    return add_exhibition(
        path, fields, create_request_id=create_request_id, authorize_create=authorize_create,
        source=source, duplicate_review_confirmed=duplicate_review_confirmed,
    )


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


def build_add_mutate(
    fields, captured=None, *, create_request_id=None, authorize_create=False,
    source=None, duplicate_review_confirmed=False,
):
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
        by picking one arbitrarily.

    Phase 2A additions (owner-approved scratch-only increment, 2026-12-09),
    both OPTIONAL here -- default None/False, never checked when absent, so
    every pre-existing caller/test of this function is completely
    unaffected. For the dedicated, source-required entry point, see
    add_exhibition_for_submission() instead.
      - source: if not None, must be well-formed (_is_well_formed_source())
        or this raises InvalidSourceError immediately, at call time, same
        as create_request_id/authorize_create. On the "no existing match"
        mint branch, a non-None source is additionally checked against
        every OTHER existing record's own stored `source` field (not just
        the one matching create_request_id): an exact match anywhere raises
        DuplicateSourceError -- the same submission must not mint twice
        merely because a second call used a fresh create_request_id. On the
        "matches an existing record" replay branch, a stored source that
        differs from the one just supplied raises IdempotencyConflictError
        (source is part of what must stay consistent across a true replay
        of create_request_id, same spirit as the existing fields-fingerprint
        check, implemented as a separate equality check rather than folding
        source into _fingerprint_fields() itself, which would have changed
        that function's existing hash shape for every pre-existing caller).
      - duplicate_review_confirmed: only consulted on the "no existing
        match" mint branch, and ONLY when source is not None (bounded
        review-fix round, 2026-12-09, item 2 -- confines this gate to
        submission-style calls so a plain, source-less add_exhibition()
        call never trips it). When source is not None, _detect_likely_duplicate()
        runs first; if it flags the candidate and duplicate_review_confirmed
        is not literally True, raises LikelyDuplicateRequiresReviewError
        rather than silently minting or silently refusing. See that class's
        docstring, and _detect_likely_duplicate()'s own docstring for a
        documented limitation (exact-dates-only matching)."""
    if captured is None:
        captured = {}
    if source is not None:
        source = _normalize_source(source)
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
            # Phase 2A: a true replay of the same create_request_id must
            # also carry the same source -- source is not folded into
            # _fingerprint_fields() (that would change its hash shape for
            # every pre-existing caller), so it is checked separately here.
            if prior.get("source") != source:
                raise IdempotencyConflictError(
                    f"create_request_id={create_request_id!r} was already used with a "
                    f"different source ({prior.get('source')!r} vs {source!r})"
                )
            captured["record"] = deepcopy(prior)
            return records
        if authorize_create is not True:
            raise CreateNotAuthorizedError(
                f"create_request_id={create_request_id!r} has no existing record and "
                "authorize_create was not explicitly True -- refusing to mint"
            )
        # Bounded review-fix round (owner-approved, 2026-12-09, item 2): the
        # likely-duplicate review gate and the cross-request duplicate-source
        # check both apply ONLY when source is not None -- i.e. only to
        # submission-style calls (add_exhibition_for_submission() always
        # supplies source; add_exhibition()/build_add_mutate() leave it None
        # by default, and no pre-Phase-2A caller of this function ever
        # supplied source at all). Gating on source's presence exactly
        # confines this round's new failure modes to the new submission
        # path, leaving every existing source-less caller's behavior
        # completely unaffected. The PRIOR round's mistake (now fixed here)
        # was running _detect_likely_duplicate() unconditionally, which
        # could raise LikelyDuplicateRequiresReviewError for a plain,
        # pre-existing add_exhibition() call that never opted into source
        # tracking at all -- see
        # LikelyDuplicateReviewGateTests.test_source_less_call_is_never_subject_to_duplicate_review_gate.
        if source is not None:
            duplicate_label = _detect_likely_duplicate(fields, records)
            if duplicate_label is not None and duplicate_review_confirmed is not True:
                raise LikelyDuplicateRequiresReviewError(
                    f"candidate resembles an existing record ({duplicate_label}); pass "
                    "duplicate_review_confirmed=True explicitly to proceed anyway, or "
                    "resolve it as an actual duplicate instead of minting a new record"
                )
            for existing in records:
                if existing.get("source") is not None and existing.get("source") == source:
                    raise DuplicateSourceError(
                        f"source={source!r} already appears on record "
                        f"{existing.get('exhibition_id')!r} -- the same submission must "
                        "not mint twice under a different create_request_id"
                    )
        new, rejected = bootstrap([fields])
        if rejected or len(new) != 1:
            raise ValueError("Invalid new exhibition")
        record = new[0]
        record["identity_lifecycle"] = "active"
        record["create_request_id"] = create_request_id
        record["create_request_fingerprint"] = _fingerprint_fields(fields)
        if source is not None:
            record["source"] = source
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
