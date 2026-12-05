"""Scratch-only implementation of docs/exhibition-identity-idempotency-design-
proposal.md's mechanism 2a (durable creation evidence as the sole create gate)
and mechanism 2b (stripped-ID / resemblance detection, informational only).

FENCED FROM PRODUCTION, same class as scripts/exhibition_identity_lifecycle.py's
own legacy/safe paths: every path in this module is proven only against
disposable scratch bare-git repos in this project's own tests (see
tests/test_exhibition_identity_creation_evidence.py). None of it writes the
real exhibition_identity_registry.json, is reachable from any registered
route, or runs under any production cron/workflow. Promoting any of it to a
real production writer requires its own separate, explicit owner review and
approval -- nothing here pre-authorizes that. No backfill: this module never
retroactively assigns evidence or an exhibition_id to any existing row.

This module deliberately composes mechanism 1's existing, already-reviewed
create path (build_add_mutate()) rather than reimplementing idempotency --
the evidence gate below runs strictly BEFORE delegating to it, and never
duplicates its create_request_id/fingerprint bookkeeping or its orphan scan.
"""
from scripts.exhibition_identity_lifecycle import (
    _fingerprint_fields,
    _scan_for_orphaned_idempotency_fields,
    build_add_mutate,
)

# Closed, fixed namespace for submission-ID "kind" prefixes -- see design doc
# section 2a point 1's "Namespace" bullet. Not caller-chosen free text: a new
# source system requires its own explicit addition here, not an ad-hoc string.
SUBMISSION_KIND_ALLOWLIST = frozenset({"github_issue", "review_tool"})

_TRUSTED_ACTOR_TYPES = frozenset({"User"})

# Repo-scoping (explicit, not merely assumed because this project happens to
# have only one repo today): a submission_id's "<kind>:<reference>" shape
# (design doc section 2a point 1) is, by itself, ambiguous across repos for
# kind="github_issue" -- issue #151 is not a globally unique identifier, only
# a per-repo one. REGISTRY_REPO is validated as its own explicit, separate
# fact on every piece of evidence (not folded into submission_id's own
# string, which must stay exactly the "<kind>:<reference>" shape the
# already-merged design doc specifies) -- so a reference copied from a
# different repo's issue tracker, or evidence intended for a future second
# repo this registry does not represent, is rejected rather than silently
# accepted as if repo were a don't-care dimension.
REGISTRY_REPO = "taiwan-chodofu/taiwan-art-now"


class InvalidSubmissionIdError(ValueError):
    """Raised when a submission_id is not a string, is empty/whitespace-only,
    has no "<kind>:<reference>" colon shape, or its kind prefix is not in
    SUBMISSION_KIND_ALLOWLIST. Fail closed at request-shape time, before any
    registry read -- mirrors build_add_mutate()'s own create_request_id
    well-formedness check (scripts/exhibition_identity_lifecycle.py)."""


class SubmissionNotRepoScopedError(ValueError):
    """Raised when a piece of submission evidence's `repo` field is missing
    or does not equal REGISTRY_REPO -- repo-scoping is validated as its own
    explicit fact, independent of submission_id's own "<kind>:<reference>"
    shape, so a reference that happens to look well-formed but was actually
    minted for (or copied from) a different repo's issue tracker is never
    silently accepted as if it belonged to this registry."""


class UntrustedApprovalSourceError(ValueError):
    """Raised when an approval record fails any of the trusted-approval-
    source checks from design doc section 2a point 1: approved_by/
    authenticated_actor missing or not a string, the authenticated actor is
    not type "User" (a bot/automated actor can never satisfy the human-
    reviewer requirement), approved_by does not match authenticated_actor
    (a self-reported field that the system's own authenticated-actor record
    for the approving action does not corroborate), or authenticated_actor
    is not a member of the caller-supplied reviewer_allowlist."""


class SelfApprovalActionError(ValueError):
    """Raised when the approval's own action_kind is identical to the
    submission's creation_action_kind -- i.e. a single atomic action is
    being treated as both creating the submission and approving it. Per
    the design doc's "Owner self-submission review policy" clarification,
    identity-based separation (different accounts) is not required for a
    single-maintainer project, but act-based separation always is: approval
    must be a distinct, deliberate action, separate in kind from whatever
    action brought the submission into existence, even when the same person
    performs both."""


class SubmissionEvidenceFingerprintMismatchError(ValueError):
    """Raised when the approval's payload_fingerprint does not match
    _fingerprint_fields(fields) for the create request currently being
    evaluated -- the approval was bound to different content than what is
    being created now, so the binding is broken and this must fail closed
    rather than proceed on a stale approval (design doc section 2a point
    1's "bound to the exact payload" requirement)."""


class SubmissionBijectionConflictError(ValueError):
    """Raised when the strict one-to-one mapping between submission_id and
    create_request_id (design doc section 2a point 1's "One-to-one mapping
    to create_request_id") would be violated: this submission_id is already
    bound, anywhere in the registry, to a DIFFERENT create_request_id; or
    this create_request_id is already bound to a DIFFERENT submission_id.
    Never silently picks a side or overwrites the earlier binding -- routes
    to the same fail-closed outcome as ambiguous evidence, per design doc
    section 2a point 6 ("Conflict... must fail closed... a human must
    determine whether this is a genuine attempted reuse")."""


class DuplicateResolutionRequiredError(ValueError):
    """Raised when mechanism 2b's detection flags a fresh submission as a
    likely duplicate (exact or fuzzy match) and the caller did not supply
    an explicit duplicate_resolution of "confirmed_new" or
    "actually_duplicate". Per design doc section 2b point 3, there is no
    default/implicit third outcome -- an unrecorded choice must remain in
    the same fail-closed state as missing/ambiguous evidence."""


class ConfirmedDuplicateRequiresReattachError(ValueError):
    """Raised when the caller's explicit duplicate_resolution is
    "actually_duplicate" -- the create must NOT proceed; the design doc
    (section 2b point 3) requires the submission's evidence to instead be
    used to reattach the EXISTING record's exhibition_id to this row
    (mechanism 3's pending_review resolution path), never to mint a second
    identity for content that already has one. This module does not
    implement that reattachment path (mechanism 3 remains proposal-only,
    unimplemented, per the design doc) -- raising here is this module's
    entire contribution: taking zero identity action and surfacing the
    reattachment requirement to the caller, who must route it to a human,
    exactly as a missing/ambiguous-evidence row would be routed today."""


def parse_submission_id(submission_id):
    """Validates and splits a submission_id into (kind, reference). Raises
    InvalidSubmissionIdError for anything malformed. Splits on the FIRST
    colon only -- a reference value is allowed to contain colons of its own
    (e.g. a hash-like opaque id); only the kind prefix is namespace-
    controlled."""
    if not isinstance(submission_id, str) or not submission_id.strip():
        raise InvalidSubmissionIdError(
            f"submission_id must be a non-empty, non-whitespace-only string, "
            f"got {submission_id!r}"
        )
    if ":" not in submission_id:
        raise InvalidSubmissionIdError(
            f"submission_id must have the shape \"<kind>:<reference>\", got "
            f"{submission_id!r} (no colon)"
        )
    kind, _, reference = submission_id.partition(":")
    if kind not in SUBMISSION_KIND_ALLOWLIST:
        raise InvalidSubmissionIdError(
            f"submission_id kind {kind!r} is not in the fixed allowlist "
            f"{sorted(SUBMISSION_KIND_ALLOWLIST)!r} -- a new source system "
            "requires its own explicit addition to SUBMISSION_KIND_ALLOWLIST, "
            "not an ad-hoc string"
        )
    if not reference.strip():
        raise InvalidSubmissionIdError(
            f"submission_id {submission_id!r} has an empty/whitespace-only "
            "reference after the kind prefix"
        )
    return kind, reference


def validate_trusted_approval(approval, *, reviewer_allowlist, fields):
    """Validates an approval record dict against design doc section 2a
    point 1's trusted-approval-source and authenticated-reviewer
    requirements. `approval` is expected to carry:
      - approved_by: str, the identity the approval record claims performed
        the approval (the self-reported field).
      - authenticated_actor: str, the identity the system's OWN API
        reported as having actually performed the specific approving
        action (e.g. GitHub's authenticated actor for a PR review approval
        or an approval comment) -- never a free-text field anyone could
        fill in.
      - authenticated_actor_type: str, "User" or "Bot" -- whatever the
        same authenticated-actor record reports for that identity's type.
        A "Bot" actor can never satisfy this check: an automated action is
        not a human reviewer, regardless of what account name it used.
      - payload_fingerprint: str, claimed to be _fingerprint_fields(fields)
        for the exact content being approved.
    Raises UntrustedApprovalSourceError or
    SubmissionEvidenceFingerprintMismatchError; returns None on success."""
    approved_by = approval.get("approved_by")
    authenticated_actor = approval.get("authenticated_actor")
    actor_type = approval.get("authenticated_actor_type")
    fingerprint = approval.get("payload_fingerprint")

    if not isinstance(approved_by, str) or not approved_by.strip():
        raise UntrustedApprovalSourceError(
            f"approval.approved_by must be a non-empty string, got {approved_by!r}"
        )
    if not isinstance(authenticated_actor, str) or not authenticated_actor.strip():
        raise UntrustedApprovalSourceError(
            f"approval.authenticated_actor must be a non-empty string, got "
            f"{authenticated_actor!r}"
        )
    if actor_type not in _TRUSTED_ACTOR_TYPES:
        raise UntrustedApprovalSourceError(
            f"approval.authenticated_actor_type must be one of "
            f"{sorted(_TRUSTED_ACTOR_TYPES)!r} -- a bot/automated actor can never "
            f"satisfy the human-reviewer requirement, got {actor_type!r}"
        )
    if approved_by != authenticated_actor:
        raise UntrustedApprovalSourceError(
            f"approval.approved_by={approved_by!r} does not match "
            f"approval.authenticated_actor={authenticated_actor!r} -- a "
            "self-reported approver field the system's own authenticated-actor "
            "record for the approving action does not corroborate is never trusted"
        )
    if authenticated_actor not in reviewer_allowlist:
        raise UntrustedApprovalSourceError(
            f"authenticated_actor={authenticated_actor!r} is not in the "
            f"caller-supplied reviewer_allowlist -- only an explicitly "
            "designated reviewer may approve a create"
        )
    expected_fingerprint = _fingerprint_fields(fields)
    if fingerprint != expected_fingerprint:
        raise SubmissionEvidenceFingerprintMismatchError(
            f"approval.payload_fingerprint={fingerprint!r} does not match the "
            f"content currently being created -- the approval is bound to "
            "different content than this request; the binding is broken and "
            "this must fail closed, not proceed on a stale approval"
        )


def _scan_for_submission_bijection_violations(records):
    """Whole-registry scan building the two directions of the submission_id
    <-> create_request_id bijection (design doc section 2a point 1). Returns
    (submission_to_request, request_to_submission) dicts built from every
    record that carries a submission_id -- NOT scoped to the current
    request's own keys, same discipline as
    _scan_for_orphaned_idempotency_fields() in
    scripts/exhibition_identity_lifecycle.py: a conflicting binding living
    under an unrelated key would never be found by a key-scoped lookup
    alone. Raises SubmissionBijectionConflictError immediately if the
    registry itself already contains two different records that violate the
    bijection (e.g. hand-edited data) -- this should be unreachable if every
    writer goes through build_add_mutate_with_evidence()'s own checks below,
    but a corrupt/hand-edited registry must never be silently resolved."""
    submission_to_request = {}
    request_to_submission = {}
    for record in records:
        submission_id = record.get("submission_id")
        if submission_id is None:
            continue
        create_request_id = record.get("create_request_id")
        if create_request_id is None:
            raise SubmissionBijectionConflictError(
                f"record {record.get('exhibition_id')!r} has a submission_id "
                f"{submission_id!r} with no create_request_id -- the evidence "
                "gate only ever writes both together"
            )
        if submission_id in submission_to_request and submission_to_request[submission_id] != create_request_id:
            raise SubmissionBijectionConflictError(
                f"submission_id={submission_id!r} is bound to more than one "
                f"create_request_id in the registry: "
                f"{submission_to_request[submission_id]!r} and {create_request_id!r}"
            )
        if create_request_id in request_to_submission and request_to_submission[create_request_id] != submission_id:
            raise SubmissionBijectionConflictError(
                f"create_request_id={create_request_id!r} is bound to more than "
                f"one submission_id in the registry: "
                f"{request_to_submission[create_request_id]!r} and {submission_id!r}"
            )
        submission_to_request[submission_id] = create_request_id
        request_to_submission[create_request_id] = submission_id
    return submission_to_request, request_to_submission


def _canonical_title(ex):
    return ex.get("title_zh") or ex.get("title_en") or ""


def _title_similarity(a, b):
    """Conservative, dependency-free similarity in [0, 1]: the Jaccard
    index of each title's character set. Deliberately crude -- this is a
    proposed scratch characterization of design doc section 2b point 1's
    "fuzzy content match", not a production NLP component; a real
    implementation would need its own separate review of whatever
    similarity measure it actually picks."""
    set_a, set_b = set(a), set(b)
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


_FUZZY_TITLE_SIMILARITY_THRESHOLD = 0.6


def _legacy_key(ex):
    return (ex.get("museum"), _canonical_title(ex), ex.get("dates"))


def detect_resemblance(fields, records):
    """Pure function: (candidate_row, registry_records) -> label, one of
    "exact_match_candidate", "fuzzy_match_candidate", or None. Never reads
    or writes exhibition_identity_registry.json or manual_exhibitions.json
    directly -- `records` is passed in by the caller, exactly like every
    other pure mutate-closure helper in this project (mirrors
    test_stable_key_orphaning_scratch.py's pattern per design doc section
    2b point 5). Never consumed automatically by anything -- this is
    informational only, surfaced to a human reviewer; see design doc
    section 2b points 2-4 and
    build_add_mutate_with_evidence()'s own docstring for how it is actually
    used (never itself a create gate)."""
    key = _legacy_key(fields)
    for record in records:
        if _legacy_key(record) == key:
            return "exact_match_candidate"
    candidate_museum = fields.get("museum")
    candidate_title = _canonical_title(fields)
    for record in records:
        if record.get("museum") != candidate_museum:
            continue
        if _legacy_key(record) == key:
            continue  # already caught as an exact match above
        record_title = _canonical_title(record)
        if _title_similarity(candidate_title, record_title) >= _FUZZY_TITLE_SIMILARITY_THRESHOLD:
            return "fuzzy_match_candidate"
    return None


def build_add_mutate_with_evidence(
    fields,
    *,
    create_request_id,
    submission_id,
    approval,
    creation_action_kind,
    reviewer_allowlist,
    repo=REGISTRY_REPO,
    duplicate_resolution=None,
    captured=None,
):
    """Returns a transaction()-compatible mutate(records)->records closure
    gating mechanism 1's existing safe create path
    (scripts.exhibition_identity_lifecycle.build_add_mutate) behind design
    doc mechanism 2a (durable creation evidence) and mechanism 2b (stripped-
    ID / resemblance detection, informational only). This is this module's
    entire contribution; it introduces no parallel create path of its own.

    Request-shape validation (submission_id well-formedness, approval trust,
    payload-fingerprint binding, act-based creator/approver separation) runs
    BEFORE any registry read, at build_add_mutate_with_evidence() call time
    -- mirrors build_add_mutate()'s own create_request_id/authorize_create
    well-formedness checks. Registry-state validation (the bijection scan,
    detection, duplicate resolution) runs inside the returned mutate()
    closure, under transaction()'s exclusive lock, so it sees a consistent
    snapshot and composes correctly with concurrent retries via
    attempt_with_retry() exactly the way mechanism 1's own closures do.

    duplicate_resolution must be None, "confirmed_new", or
    "actually_duplicate". It is only consulted when detect_resemblance()
    actually flags this fields as resembling an existing record AND this is
    not a replay of an already-bound submission_id (a replay never re-asks
    the reviewer a question already answered for this exact submission).

    repo (defaults to REGISTRY_REPO, this registry's own fixed scope) must
    equal REGISTRY_REPO exactly or SubmissionNotRepoScopedError is raised --
    repo-scoping is validated as its own explicit fact, independent of
    submission_id's own "<kind>:<reference>" shape, so evidence minted for
    (or copied from) a different repo's issue tracker is never silently
    accepted. Stamped onto the minted record alongside submission_id.

    KNOWN GAP, explicitly unchanged by this layer: a create_request_id that
    already exists in the registry WITHOUT a bound submission_id (e.g. a
    record minted by mechanism 1's build_add_mutate() directly, before this
    evidence gate existed, or by a caller that bypasses this module) is
    treated the same way build_add_mutate()'s own fingerprint-matching
    replay would resolve it -- but this module has no submission evidence
    to validate in that case and does not attempt to retroactively attach
    any. See
    tests/test_exhibition_identity_creation_evidence.py's
    KnownGapsUnchangedByThisLayerTests for a characterization test; closing
    this (deciding whether a legacy mechanism-1-only record should ever be
    allowed to acquire evidence after the fact) is its own separate,
    explicit, future owner-reviewed decision -- not something this
    increment resolves, same discipline as every prior gap note in this
    pipeline."""
    if captured is None:
        captured = {}

    # Request-shape checks: before any registry read, same discipline
    # build_add_mutate() already uses for its own well-formedness checks.
    parse_submission_id(submission_id)
    if repo != REGISTRY_REPO:
        raise SubmissionNotRepoScopedError(
            f"repo={repo!r} does not match this registry's own scope "
            f"({REGISTRY_REPO!r}) -- a reference belonging to a different "
            "repo's issue tracker is never accepted as evidence for this one"
        )
    if not isinstance(creation_action_kind, str) or not creation_action_kind.strip():
        raise InvalidSubmissionIdError(
            f"creation_action_kind must be a non-empty string, got "
            f"{creation_action_kind!r}"
        )
    approval_action_kind = approval.get("approval_action_kind")
    if not isinstance(approval_action_kind, str) or not approval_action_kind.strip():
        raise UntrustedApprovalSourceError(
            f"approval.approval_action_kind must be a non-empty string, got "
            f"{approval_action_kind!r}"
        )
    if approval_action_kind == creation_action_kind:
        raise SelfApprovalActionError(
            f"approval.approval_action_kind={approval_action_kind!r} is identical "
            f"to creation_action_kind={creation_action_kind!r} -- approval must be "
            "a distinct, deliberate action, separate in kind from whatever action "
            "created the submission, even when the same person performs both"
        )
    if duplicate_resolution not in (None, "confirmed_new", "actually_duplicate"):
        raise ValueError(
            f"duplicate_resolution must be None, 'confirmed_new', or "
            f"'actually_duplicate', got {duplicate_resolution!r}"
        )
    validate_trusted_approval(approval, reviewer_allowlist=reviewer_allowlist, fields=fields)

    def mutate(records):
        _scan_for_orphaned_idempotency_fields(records)
        submission_to_request, request_to_submission = _scan_for_submission_bijection_violations(records)

        bound_submission_for_this_request = request_to_submission.get(create_request_id)
        if bound_submission_for_this_request is not None and bound_submission_for_this_request != submission_id:
            raise SubmissionBijectionConflictError(
                f"create_request_id={create_request_id!r} is already bound to "
                f"submission_id={bound_submission_for_this_request!r} -- cannot "
                f"rebind it to {submission_id!r}"
            )
        bound_request_for_this_submission = submission_to_request.get(submission_id)
        if bound_request_for_this_submission is not None and bound_request_for_this_submission != create_request_id:
            raise SubmissionBijectionConflictError(
                f"submission_id={submission_id!r} is already bound to "
                f"create_request_id={bound_request_for_this_submission!r} -- "
                f"cannot also bind it to {create_request_id!r}"
            )

        is_replay = bound_request_for_this_submission == create_request_id and bound_request_for_this_submission is not None

        if not is_replay:
            label = detect_resemblance(fields, records)
            if label is not None:
                if duplicate_resolution is None:
                    raise DuplicateResolutionRequiredError(
                        f"detection flagged this submission as {label!r}; an "
                        "explicit reviewer choice (confirmed_new/actually_duplicate) "
                        "is required before create may proceed"
                    )
                if duplicate_resolution == "actually_duplicate":
                    raise ConfirmedDuplicateRequiresReattachError(
                        "reviewer confirmed this is a duplicate -- route to "
                        "mechanism 3's pending_review reattachment path instead "
                        "of minting a new record"
                    )

        before_count = len(records)
        inner_mutate = build_add_mutate(
            fields, captured, create_request_id=create_request_id, authorize_create=True,
        )
        new_records = inner_mutate(records)
        minted_fresh = len(new_records) == before_count + 1
        if minted_fresh:
            captured["record"]["submission_id"] = submission_id
            captured["record"]["repo"] = repo
        elif not is_replay:
            # build_add_mutate() itself resolved this as a mechanism-1-level
            # replay (matching create_request_id + fingerprint) even though
            # no submission_id was bound for this create_request_id in the
            # registry yet -- a legacy mechanism-1-only record. See this
            # function's own "KNOWN GAP" docstring section above.
            raise SubmissionBijectionConflictError(
                f"create_request_id={create_request_id!r} already resolves to an "
                "existing record with no bound submission_id (a legacy "
                "mechanism-1-only create) -- this evidence gate does not "
                "retroactively attach evidence to a pre-existing record"
            )
        return new_records

    return mutate
