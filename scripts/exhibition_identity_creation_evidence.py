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

REVIEW ROUND 2 (PR #157 HOLD), addressed in this revision: a GitHub-authenticated
"User" actor type does not, by itself, prove a human directly performed the
approving action -- a connector/app can post an API call attributed to that
same User account (this is exactly how a review-automation connector acting
as the repo owner's own account looks from the API), so actor type alone was
an insufficient trust signal. Fixed by requiring an explicit, declared
`performed_via_app` fact on every approval (never defaulted, never inferred)
checked against a fixed, non-caller-supplied trusted-attribution policy
(_TRUSTED_APP_ATTRIBUTIONS); by binding the approval to an immutable
`event_id` distinct from whatever event created the submission, rather than
trusting two arbitrary, caller-chosen action-kind strings to prove two
distinct real-world events happened; by binding the approval explicitly to
THIS exact submission_id/repo/create_request_id tuple (previously only the
content fingerprint was bound); by requiring an explicit literal `decision`
field and a recognized `policy_id` (reject unknown provenance); by freezing
`fields`/`approval`/`duplicate_resolution` via deep copy before any
validation runs, so a caller cannot mutate them between validation and the
returned closure's later execution; by binding mechanism 2b's human
duplicate_resolution to the exact candidate record ids and a registry
snapshot hash the reviewer actually looked at, invalidating it if either has
moved by the time the closure actually runs; by making the `actually_duplicate`
resolution block minting UNCONDITIONALLY rather than only when fresh
detection still happens to agree (the exact bug the review caught: the
original code skipped that check entirely whenever label was None); by
persisting a durable approval-evidence snapshot onto the minted record
itself, not only submission_id/repo; by extending the whole-registry
integrity scan to validate every existing record's submission_id/repo
well-formedness (not merely bijection-level duplication, which only ever
catches two conflicting VALUES, not one malformed one); and by canonicalizing
github_issue references to bare digits so "151" and "#151" are recognized as
the same real-world evidence rather than two different-looking submission_ids
that could otherwise straddle the bijection guarantee undetected. Mechanism 3
(stripped-ID re-mint) remains entirely separate and unimplemented -- none of
this closes that gap, same as every prior revision of this module."""
import copy
import hashlib
import json
import re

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

# Trusted app-attribution policy, fixed at module level -- NOT a per-call
# argument, deliberately. GitHub reports authenticated_actor_type="User" for
# an API action performed via an installation/OAuth token on that user's
# behalf just as readily as for a human's own direct web-UI click; a
# connector/automation acting "as" the repo owner's own account is
# indistinguishable from a genuine human click by actor type alone. None
# (meaning the approving action's own API record declares no app/connector
# performed it -- a direct authenticated-User action) is the only value this
# gate currently trusts as equivalent to "a human reviewer acted". Trusting
# any specific named app/connector as an acceptable proxy for a human
# reviewer requires its own separate, explicit, owner-reviewed addition here
# -- never a caller-supplied value, which would let any caller simply assert
# its own app is trusted.
_TRUSTED_APP_ATTRIBUTIONS = frozenset({None})

# Fixed, recognized approval-policy identifiers. An approval naming a
# `policy_id` this gate does not recognize is rejected outright -- "reject
# unknown provenance" rather than silently accepting whatever policy name a
# caller happens to supply, which would make the policy check meaningless.
_KNOWN_POLICY_IDS = frozenset({"owner_v1"})

_REQUIRED_APPROVAL_DECISION = "approve"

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

# Canonical shape for a github_issue submission_id's reference: an optional
# leading "#" followed by one or more digits. Canonicalized to the bare
# digits (no "#") so "github_issue:151" and "github_issue:#151" -- two
# different-looking strings a human might type for the exact same real
# issue -- are recognized as identical evidence rather than two submission
# ids that could otherwise straddle the submission_id<->create_request_id
# bijection undetected. A full URL or any other shape is rejected rather
# than silently accepted.
_GITHUB_ISSUE_REFERENCE_PATTERN = re.compile(r"^#?(\d+)$")


class InvalidSubmissionIdError(ValueError):
    """Raised when a submission_id is not a string, is empty/whitespace-only,
    has no "<kind>:<reference>" colon shape, its kind prefix is not in
    SUBMISSION_KIND_ALLOWLIST, or (for kind="github_issue" specifically) its
    reference is not a canonical bare issue number, optionally prefixed with
    "#". Fail closed at request-shape time, before any registry read --
    mirrors build_add_mutate()'s own create_request_id well-formedness check
    (scripts/exhibition_identity_lifecycle.py)."""


class SubmissionNotRepoScopedError(ValueError):
    """Raised when a piece of submission evidence's `repo` field is missing
    or does not equal REGISTRY_REPO -- repo-scoping is validated as its own
    explicit fact, independent of submission_id's own "<kind>:<reference>"
    shape, so a reference that happens to look well-formed but was actually
    minted for (or copied from) a different repo's issue tracker is never
    silently accepted as if it belonged to this registry. Also raised by the
    whole-registry integrity scan when an EXISTING record's own repo field
    is malformed or mismatched, not only for the current request's own repo
    argument."""


class UntrustedApprovalSourceError(ValueError):
    """Raised when an approval record fails any of the trusted-approval-
    source checks from design doc section 2a point 1, extended per PR #157's
    review: approved_by/authenticated_actor missing or not a string, the
    authenticated actor is not type "User" (a bot/automated actor can never
    satisfy the human-reviewer requirement), approved_by does not match
    authenticated_actor, authenticated_actor is not a member of the
    caller-supplied reviewer_allowlist, reviewer_allowlist is not itself a
    frozen (immutable) policy object, the approval's own performed_via_app
    fact is absent or not in the fixed _TRUSTED_APP_ATTRIBUTIONS set (an app/
    connector acted on the user's behalf, which this gate does not currently
    trust as equivalent to a direct human action), the approval's event_id
    is missing/non-string, the approval's policy_id is not a recognized,
    fixed policy, the approval's decision is not the required literal
    "approve", or the approval is not explicitly bound (via
    bound_submission_id/bound_repo/bound_create_request_id) to the exact
    submission_id/repo/create_request_id of the request currently being
    evaluated."""


class SelfApprovalActionError(ValueError):
    """Raised when the approval cannot be proven to be a distinct event from
    whatever action created the submission. Two checks, both required:
    (1) approval.event_id must differ from the request's creation_event_id
    -- this is the authoritative check, since two different, arbitrary,
    caller-chosen action-kind STRINGS do not themselves prove two distinct
    real-world approval EVENTS occurred (the exact gap PR #157's review
    flagged); (2) as a secondary, defense-in-depth signal, the approval's own
    action_kind must also differ from creation_action_kind. Per the design
    doc's "Owner self-submission review policy" clarification, identity-based
    separation (different accounts) is not required for a single-maintainer
    project, but act-based separation always is: approval must be a
    distinct, deliberate action, separate from whatever action brought the
    submission into existence, even when the same person performs both."""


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
    Also raised by the whole-registry integrity scan when an existing
    record's own submission_id is malformed (fails parse_submission_id()),
    which is a distinct failure mode from a merely-duplicated/conflicting
    value -- a corrupt/hand-edited registry must never be silently resolved
    either way. Never silently picks a side or overwrites the earlier
    binding -- routes to the same fail-closed outcome as ambiguous evidence,
    per design doc section 2a point 6 ("Conflict... must fail closed... a
    human must determine whether this is a genuine attempted reuse")."""


class DuplicateResolutionRequiredError(ValueError):
    """Raised when mechanism 2b's detection flags a fresh submission as a
    likely duplicate (exact or fuzzy match) and the caller did not supply
    an explicit duplicate_resolution. Per design doc section 2b point 3,
    there is no default/implicit third outcome -- an unrecorded choice must
    remain in the same fail-closed state as missing/ambiguous evidence."""


class ConfirmedDuplicateRequiresReattachError(ValueError):
    """Raised whenever the caller's explicit duplicate_resolution has
    resolution="actually_duplicate" -- the create must NOT proceed. This
    check is UNCONDITIONAL: it does not depend on live detect_resemblance()
    still agreeing that a resemblance exists. This is a deliberate fix for
    PR #157's review finding: the prior revision only ever consulted this
    branch when detection's `label` was not None, so a reviewer's explicit
    "this is a duplicate" decision could be silently bypassed the moment
    live detection no longer found (or never found) the same match --
    whether because the resembling row was concurrently deleted, detection's
    crude heuristic simply missed it, or a caller supplied a stale/forged
    resolution. Raising here is maximally safe regardless of staleness: it
    never mints either way. The design doc (section 2b point 3) requires
    the submission's evidence to instead be used to reattach the EXISTING
    record's exhibition_id to this row (mechanism 3's pending_review
    resolution path), never to mint a second identity for content that
    already has one. This module does not implement that reattachment path
    (mechanism 3 remains proposal-only, unimplemented, per the design doc)
    -- raising here is this module's entire contribution: taking zero
    identity action and surfacing the reattachment requirement to the
    caller, who must route it to a human, exactly as a missing/ambiguous-
    evidence row would be routed today."""


class StaleDuplicateResolutionError(ValueError):
    """Raised when an explicit duplicate_resolution with
    resolution="confirmed_new" was bound, by whoever made that decision, to
    a set of candidate record ids and/or a registry snapshot hash that no
    longer matches what detect_resemblance() finds against the actual
    records snapshot this mutation is about to write, inside transaction()'s
    exclusive lock. The registry (or the live resemblance set) moved between
    when a human looked and decided and when this mutation actually runs --
    the decision no longer provably covers the state it is about to
    authorize, so this fails closed exactly like a missing/ambiguous
    decision would, rather than trusting a decision made against stale
    state. (This check does not apply to resolution="actually_duplicate",
    which blocks minting unconditionally regardless of staleness -- see
    ConfirmedDuplicateRequiresReattachError.)"""


def parse_submission_id(submission_id):
    """Validates, splits, and canonicalizes a submission_id into
    (kind, canonical_reference). Raises InvalidSubmissionIdError for
    anything malformed. Splits on the FIRST colon only -- a reference value
    is allowed to contain colons of its own (e.g. a hash-like opaque id);
    only the kind prefix is namespace-controlled. For kind="github_issue"
    specifically, the reference is additionally required to be a bare issue
    number (optionally "#"-prefixed) and is canonicalized to the bare digits
    -- "151" and "#151" both parse to ("github_issue", "151"), so the same
    real-world issue can never present as two different-looking submission
    ids that straddle the submission_id<->create_request_id bijection
    undetected. Other kinds (e.g. "review_tool") have no canonicalization
    applied beyond the generic non-empty check -- their reference shape is
    opaque to this registry."""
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
    reference = reference.strip()
    if not reference:
        raise InvalidSubmissionIdError(
            f"submission_id {submission_id!r} has an empty/whitespace-only "
            "reference after the kind prefix"
        )
    if kind == "github_issue":
        match = _GITHUB_ISSUE_REFERENCE_PATTERN.fullmatch(reference)
        if not match:
            raise InvalidSubmissionIdError(
                f"submission_id {submission_id!r} has kind 'github_issue' but "
                f"its reference {reference!r} is not a canonical bare issue "
                "number (optionally '#'-prefixed) -- a full URL or other shape "
                "is rejected rather than silently accepted, so two different-"
                "looking references can never collide on (or fail to collide "
                "on) the same real issue"
            )
        reference = match.group(1)  # canonical: bare digits, no leading '#'
    return kind, reference


def canonicalize_submission_id(submission_id):
    """Convenience wrapper reconstructing the canonical "<kind>:<reference>"
    string from parse_submission_id()'s validated, canonicalized parts --
    this is the form build_add_mutate_with_evidence() uses for every
    downstream bijection/storage purpose, never the caller's original,
    possibly-non-canonical string."""
    kind, canonical_reference = parse_submission_id(submission_id)
    return f"{kind}:{canonical_reference}"


def validate_trusted_approval(approval, *, reviewer_allowlist, fields,
                               submission_id, repo, create_request_id):
    """Validates an approval record dict against design doc section 2a
    point 1's trusted-approval-source and authenticated-reviewer
    requirements, extended per PR #157's review. `approval` is expected to
    carry:
      - approved_by: str, the identity the approval record claims performed
        the approval (the self-reported field).
      - authenticated_actor: str, the identity the system's OWN API
        reported as having actually performed the specific approving
        action -- never a free-text field anyone could fill in.
      - authenticated_actor_type: str, "User" or "Bot" -- whatever the same
        authenticated-actor record reports for that identity's type. A
        "Bot" actor can never satisfy this check.
      - performed_via_app: an explicit, declared fact (never defaulted) --
        None if the approving action's own API record attributes it
        directly to the authenticated User with no app/connector/
        installation-token layer in between, or a description of whichever
        app performed it on that user's behalf. Must be a member of the
        fixed _TRUSTED_APP_ATTRIBUTIONS set (currently only {None}) -- actor
        type "User" alone does not prove a human directly clicked anything,
        since a connector acting as that same account also reports as
        "User". The key itself must be present -- an approval that simply
        omits performed_via_app is rejected, not treated as if it were None.
      - event_id: str, an immutable identifier of this specific approval
        event, distinct from whatever event created the submission (checked
        in build_add_mutate_with_evidence(), not here, since that check also
        needs creation_event_id).
      - policy_id: str, must be one of the fixed _KNOWN_POLICY_IDS -- an
        unrecognized policy name is rejected outright ("reject unknown
        provenance") rather than silently accepted.
      - decision: str, must equal the literal _REQUIRED_APPROVAL_DECISION
        ("approve") -- an explicit decision marker, not merely implied by
        the evidence record's existence.
      - bound_submission_id / bound_repo / bound_create_request_id: must
        equal, respectively, the submission_id/repo/create_request_id of
        THIS exact request being evaluated. Previously only the content
        fingerprint was bound to the approval; an approval that is valid for
        one submission_id/repo/create_request_id tuple must never be reused,
        even with a matching fingerprint, for a different tuple.
      - payload_fingerprint: str, claimed to be _fingerprint_fields(fields)
        for the exact content being approved.
    reviewer_allowlist must itself be a frozenset -- a caller-supplied
    mutable set/list is rejected as "not a trusted, frozen policy object",
    distinct from checking its CONTENTS.
    Raises UntrustedApprovalSourceError or
    SubmissionEvidenceFingerprintMismatchError; returns None on success."""
    if not isinstance(reviewer_allowlist, frozenset):
        raise UntrustedApprovalSourceError(
            f"reviewer_allowlist must be a frozenset (an explicit, immutable "
            f"policy object), got {type(reviewer_allowlist).__name__} -- a "
            "caller-supplied mutable set/list is not a trusted policy"
        )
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
    if "performed_via_app" not in approval:
        raise UntrustedApprovalSourceError(
            "approval.performed_via_app must be explicitly declared (even if "
            "None) -- an approval that omits this fact entirely is rejected, "
            "never silently treated as if the action were performed directly"
        )
    performed_via_app = approval.get("performed_via_app")
    try:
        is_trusted_app_attribution = performed_via_app in _TRUSTED_APP_ATTRIBUTIONS
    except TypeError:
        # An unhashable value (e.g. a dict naming a connector/app) can never
        # be a member of this frozenset -- it is untrusted, not an error in
        # this check itself.
        is_trusted_app_attribution = False
    if not is_trusted_app_attribution:
        raise UntrustedApprovalSourceError(
            f"approval.performed_via_app={performed_via_app!r} "
            f"is not in the fixed, trusted set {sorted(filter(None, _TRUSTED_APP_ATTRIBUTIONS)) or [None]!r} "
            "-- an action performed via an app/connector on the authenticated "
            "user's behalf is not currently trusted as equivalent to a direct "
            "human action, regardless of what authenticated_actor_type reports"
        )
    event_id = approval.get("event_id")
    if not isinstance(event_id, str) or not event_id.strip():
        raise UntrustedApprovalSourceError(
            f"approval.event_id must be a non-empty string identifying this "
            f"specific approval event, got {event_id!r}"
        )
    policy_id = approval.get("policy_id")
    if policy_id not in _KNOWN_POLICY_IDS:
        raise UntrustedApprovalSourceError(
            f"approval.policy_id={policy_id!r} is not a recognized policy -- "
            f"known policies are {sorted(_KNOWN_POLICY_IDS)!r}; an unrecognized "
            "policy name is rejected rather than silently accepted"
        )
    decision = approval.get("decision")
    if decision != _REQUIRED_APPROVAL_DECISION:
        raise UntrustedApprovalSourceError(
            f"approval.decision must be the literal {_REQUIRED_APPROVAL_DECISION!r}, "
            f"got {decision!r} -- approval is never implied merely by an "
            "evidence record's existence"
        )
    bound_submission_id = approval.get("bound_submission_id")
    try:
        canonical_bound_submission_id = canonicalize_submission_id(bound_submission_id)
    except InvalidSubmissionIdError:
        canonical_bound_submission_id = bound_submission_id
    if canonical_bound_submission_id != submission_id:
        raise UntrustedApprovalSourceError(
            f"approval.bound_submission_id={bound_submission_id!r} "
            f"does not match this request's submission_id={submission_id!r} -- "
            "an approval valid for one submission is never reused for another, "
            "even with a matching content fingerprint (canonicalized before "
            "comparison, so '#'-prefixed and bare-digit spellings of the same "
            "github_issue reference bind identically)"
        )
    if approval.get("bound_repo") != repo:
        raise UntrustedApprovalSourceError(
            f"approval.bound_repo={approval.get('bound_repo')!r} does not match "
            f"this request's repo={repo!r}"
        )
    if approval.get("bound_create_request_id") != create_request_id:
        raise UntrustedApprovalSourceError(
            f"approval.bound_create_request_id={approval.get('bound_create_request_id')!r} "
            f"does not match this request's create_request_id={create_request_id!r}"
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


def _scan_registry_for_malformed_submission_evidence(records):
    """Whole-registry integrity scan, same NOT-scoped-to-the-current-request
    discipline as _scan_for_submission_bijection_violations() and
    _scan_for_orphaned_idempotency_fields(): every record that carries a
    non-None submission_id must have a WELL-FORMED one (passes
    parse_submission_id() unchanged) and a repo field exactly equal to
    REGISTRY_REPO. This is a DIFFERENT failure mode from the bijection scan
    above, which only ever catches two conflicting VALUES -- it has no way
    to notice a single record whose own submission_id is malformed (e.g.
    hand-edited to a shape parse_submission_id() would reject) or whose repo
    field is null, missing, or belongs to a different repo. A corrupt or
    hand-edited registry entry must never be silently treated as a valid
    binding by any downstream check that only ever compares values to each
    other without first checking either value is well-formed on its own."""
    for record in records:
        submission_id = record.get("submission_id")
        if submission_id is None:
            continue
        try:
            parse_submission_id(submission_id)
        except InvalidSubmissionIdError as exc:
            raise SubmissionBijectionConflictError(
                f"record {record.get('exhibition_id')!r} has a malformed "
                f"submission_id {submission_id!r}: {exc}"
            ) from exc
        repo = record.get("repo")
        if repo != REGISTRY_REPO:
            raise SubmissionNotRepoScopedError(
                f"record {record.get('exhibition_id')!r} has submission_id "
                f"{submission_id!r} but repo={repo!r}, which does not match "
                f"this registry's own scope ({REGISTRY_REPO!r})"
            )


def _registry_snapshot_hash(records):
    """Deterministic content fingerprint of an entire records snapshot, used
    only to detect that the registry has moved between when a human reviewed
    mechanism 2b's detection output and decided on a duplicate_resolution,
    and when that resolution is actually consulted inside transaction()'s
    lock -- never used as an identity key itself, same discipline as
    _fingerprint_fields() in scripts/exhibition_identity_lifecycle.py, whose
    exact json.dumps()/hashlib.sha256() pattern this mirrors."""
    canonical = json.dumps(records, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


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
    """Pure function: (candidate_row, registry_records) -> (label,
    candidate_ids). label is one of "exact_match_candidate",
    "fuzzy_match_candidate", or None. candidate_ids is a frozenset of the
    exhibition_id of every registry record that contributed to the match
    (empty frozenset when label is None) -- returning WHICH records matched,
    not merely that something did, is what lets a human duplicate_resolution
    be bound to the exact candidates reviewed (see
    build_add_mutate_with_evidence()'s StaleDuplicateResolutionError
    handling), per PR #157's review. Never reads or writes
    exhibition_identity_registry.json or manual_exhibitions.json directly --
    `records` is passed in by the caller, exactly like every other pure
    mutate-closure helper in this project (mirrors
    test_stable_key_orphaning_scratch.py's pattern per design doc section
    2b point 5). Never consumed automatically by anything -- this is
    informational only, surfaced to a human reviewer; see design doc
    section 2b points 2-4 and
    build_add_mutate_with_evidence()'s own docstring for how it is actually
    used (never itself a create gate)."""
    key = _legacy_key(fields)
    exact_ids = frozenset(
        record.get("exhibition_id") for record in records if _legacy_key(record) == key
    )
    if exact_ids:
        return "exact_match_candidate", exact_ids
    candidate_museum = fields.get("museum")
    candidate_title = _canonical_title(fields)
    fuzzy_ids = set()
    for record in records:
        if record.get("museum") != candidate_museum:
            continue
        record_title = _canonical_title(record)
        if _title_similarity(candidate_title, record_title) >= _FUZZY_TITLE_SIMILARITY_THRESHOLD:
            fuzzy_ids.add(record.get("exhibition_id"))
    if fuzzy_ids:
        return "fuzzy_match_candidate", frozenset(fuzzy_ids)
    return None, frozenset()


def _validate_duplicate_resolution_shape(duplicate_resolution):
    """Request-shape validation for duplicate_resolution, run before any
    registry read, same phase as every other check in
    build_add_mutate_with_evidence(). duplicate_resolution must be None, or
    a dict with:
      - resolution: "confirmed_new" or "actually_duplicate".
      - candidate_ids: a non-empty frozenset or tuple -- the exact candidate
        record ids the reviewer evaluated when making this decision.
      - registry_snapshot_hash: a non-empty string -- the registry state the
        reviewer was looking at when making this decision.
    Binding the decision to the exact candidates AND a snapshot hash (not
    merely "a resolution value") is what lets build_add_mutate_with_evidence()
    detect, inside the lock, that the registry or the live resemblance set
    has moved since the human decided, and fail closed rather than trust a
    decision made against state that no longer exists (PR #157's review)."""
    if duplicate_resolution is None:
        return
    if not isinstance(duplicate_resolution, dict):
        raise ValueError(
            f"duplicate_resolution must be None or a dict with "
            f"resolution/candidate_ids/registry_snapshot_hash, got "
            f"{type(duplicate_resolution).__name__}"
        )
    resolution = duplicate_resolution.get("resolution")
    if resolution not in ("confirmed_new", "actually_duplicate"):
        raise ValueError(
            f"duplicate_resolution['resolution'] must be 'confirmed_new' or "
            f"'actually_duplicate', got {resolution!r}"
        )
    candidate_ids = duplicate_resolution.get("candidate_ids")
    if not isinstance(candidate_ids, (frozenset, tuple)) or not candidate_ids:
        raise ValueError(
            "duplicate_resolution['candidate_ids'] must be a non-empty "
            "frozenset or tuple of the exact candidate record ids the "
            f"reviewer evaluated, got {candidate_ids!r}"
        )
    snapshot_hash = duplicate_resolution.get("registry_snapshot_hash")
    if not isinstance(snapshot_hash, str) or not snapshot_hash.strip():
        raise ValueError(
            "duplicate_resolution['registry_snapshot_hash'] must be a "
            f"non-empty string, got {snapshot_hash!r}"
        )


def build_add_mutate_with_evidence(
    fields,
    *,
    create_request_id,
    creation_event_id,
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

    fields, approval, and duplicate_resolution are deep-copied immediately,
    before any validation runs -- per PR #157's review ("freeze fields
    before validation and closure to prevent post-validation mutation"), so
    a caller cannot mutate any of them, in place, between when this function
    validates them and when the returned closure actually runs (e.g. under
    attempt_with_retry()'s re-fetch-and-rerun loop). Every reference to
    these values anywhere below -- including inside the returned closure --
    is to the frozen copy, never the caller's original object.

    creation_event_id must be a non-empty string: an immutable identifier of
    whatever event actually created this submission, distinct from
    approval.event_id -- see SelfApprovalActionError.

    Request-shape validation (submission_id well-formedness, approval trust,
    payload-fingerprint binding, act-based creator/approver separation,
    duplicate_resolution shape) runs BEFORE any registry read, at
    build_add_mutate_with_evidence() call time -- mirrors build_add_mutate()'s
    own create_request_id/authorize_create well-formedness checks.
    Registry-state validation (the two whole-registry integrity scans,
    detection, duplicate resolution staleness) runs inside the returned
    mutate() closure, under transaction()'s exclusive lock, so it sees a
    consistent snapshot and composes correctly with concurrent retries via
    attempt_with_retry() exactly the way mechanism 1's own closures do.

    submission_id is canonicalized (see canonicalize_submission_id()) before
    any further use -- every downstream bijection/storage reference is to
    the canonical form, not the caller's original string.

    duplicate_resolution must be None or the dict shape
    _validate_duplicate_resolution_shape() describes. It is only consulted
    when this is not a replay of an already-bound submission_id (a replay
    never re-asks the reviewer a question already answered for this exact
    submission). A resolution of "actually_duplicate" blocks minting
    UNCONDITIONALLY, regardless of what detect_resemblance() currently
    finds -- see ConfirmedDuplicateRequiresReattachError. A resolution of
    "confirmed_new" is only honored if its bound candidate_ids and
    registry_snapshot_hash exactly match what detect_resemblance() and
    _registry_snapshot_hash() find against the actual records snapshot
    being written -- see StaleDuplicateResolutionError.

    repo (defaults to REGISTRY_REPO, this registry's own fixed scope) must
    equal REGISTRY_REPO exactly or SubmissionNotRepoScopedError is raised.
    Stamped onto the minted record alongside submission_id. A durable
    approval-evidence snapshot (event_id, authenticated_actor,
    authenticated_actor_type, performed_via_app, approval_action_kind,
    decision, policy_id, payload_fingerprint) is also stamped onto the
    minted record, under "approval_evidence" -- persisting the evidence
    itself (or an immutable reference to it), not merely the fact that
    evidence existed at validation time, per PR #157's review.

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

    # Freeze first, before any validation -- PR #157's review.
    fields = copy.deepcopy(fields)
    approval = copy.deepcopy(approval)
    duplicate_resolution = copy.deepcopy(duplicate_resolution)

    # Request-shape checks: before any registry read, same discipline
    # build_add_mutate() already uses for its own well-formedness checks.
    submission_id = canonicalize_submission_id(submission_id)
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
    if not isinstance(creation_event_id, str) or not creation_event_id.strip():
        raise InvalidSubmissionIdError(
            f"creation_event_id must be a non-empty string identifying the "
            f"event that created this submission, got {creation_event_id!r}"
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
    approval_event_id = approval.get("event_id")
    if not isinstance(approval_event_id, str) or not approval_event_id.strip():
        raise UntrustedApprovalSourceError(
            f"approval.event_id must be a non-empty string, got {approval_event_id!r}"
        )
    if approval_event_id == creation_event_id:
        raise SelfApprovalActionError(
            f"approval.event_id={approval_event_id!r} is identical to "
            f"creation_event_id={creation_event_id!r} -- two different, "
            "arbitrary action-kind strings do not themselves prove two "
            "distinct real-world events occurred; the approval must carry "
            "its own distinct, immutable event identity"
        )
    _validate_duplicate_resolution_shape(duplicate_resolution)
    validate_trusted_approval(
        approval, reviewer_allowlist=reviewer_allowlist, fields=fields,
        submission_id=submission_id, repo=repo, create_request_id=create_request_id,
    )

    def mutate(records):
        if captured is not None:
            # attempt_with_retry() may call this closure more than once
            # against successive, more-current `records` snapshots after a
            # push rejection. A prior call may have optimistically populated
            # `captured["record"]` before this call's own attempt is thrown
            # away; clearing first ensures that if THIS call raises (e.g. a
            # genuine SubmissionBijectionConflictError on the refetched
            # state) before reaching the mint/replay branch below, the
            # caller never observes a stale "record" value that was never
            # actually persisted.
            captured.clear()
        _scan_for_orphaned_idempotency_fields(records)
        _scan_registry_for_malformed_submission_evidence(records)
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
            label, candidate_ids = detect_resemblance(fields, records)

            if duplicate_resolution is not None and duplicate_resolution["resolution"] == "actually_duplicate":
                # Unconditional: never gated behind `label is not None`. A
                # reviewer's explicit "this is a duplicate" decision must
                # never be silently overridden by live detection no longer
                # agreeing -- raising here never mints either way, so this
                # is maximally safe regardless of staleness. PR #157's
                # review: this is the fix for the exact bug where the prior
                # revision only checked this branch inside `if label is not
                # None`, letting a stale/missed detection silently let a
                # mint through despite an explicit human duplicate call.
                raise ConfirmedDuplicateRequiresReattachError(
                    "reviewer confirmed this is a duplicate -- route to "
                    "mechanism 3's pending_review reattachment path instead "
                    "of minting a new record"
                )

            if label is not None:
                if duplicate_resolution is None:
                    raise DuplicateResolutionRequiredError(
                        f"detection flagged this submission as {label!r}; an "
                        "explicit reviewer choice (confirmed_new/actually_duplicate) "
                        "is required before create may proceed"
                    )
                # duplicate_resolution["resolution"] == "confirmed_new" here
                # (actually_duplicate already raised, unconditionally, above).
                if duplicate_resolution["candidate_ids"] != candidate_ids:
                    raise StaleDuplicateResolutionError(
                        f"duplicate_resolution was bound to candidate_ids="
                        f"{duplicate_resolution['candidate_ids']!r}, but detection "
                        f"against the actual records snapshot being written now "
                        f"finds candidate_ids={candidate_ids!r} -- the resemblance "
                        "set has moved since the reviewer decided; a fresh review "
                        "against current state is required"
                    )
                if duplicate_resolution["registry_snapshot_hash"] != _registry_snapshot_hash(records):
                    raise StaleDuplicateResolutionError(
                        "duplicate_resolution's registry_snapshot_hash does not "
                        "match the actual records snapshot being written now -- "
                        "the registry has moved since the reviewer decided; a "
                        "fresh review against current state is required"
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
            captured["record"]["approval_evidence"] = {
                "event_id": approval["event_id"],
                "authenticated_actor": approval["authenticated_actor"],
                "authenticated_actor_type": approval["authenticated_actor_type"],
                "performed_via_app": approval["performed_via_app"],
                "approval_action_kind": approval["approval_action_kind"],
                "decision": approval["decision"],
                "policy_id": approval["policy_id"],
                "payload_fingerprint": approval["payload_fingerprint"],
            }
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
