"""Scratch-only implementation of docs/exhibition-identity-idempotency-design-
proposal.md's mechanism 3 (pending_review reattachment path) -- specifically
section 2b point 3's second bullet: when a reviewer explicitly decides a
flagged submission is "actually a duplicate" of an EXISTING record, that
submission's evidence must be used to reattach the existing record's own,
already-assigned exhibition_id, never to mint a second identity for content
that already has one. See ConfirmedDuplicateRequiresReattachError in
scripts/exhibition_identity_creation_evidence.py, whose own docstring states
"this module does not implement that reattachment path ... raising here is
this module's entire contribution" -- THIS module is that separate,
explicitly-deferred contribution.

FENCED FROM PRODUCTION, same class as every other scratch module in this
pipeline: every path here is proven only against disposable in-memory record
lists and scratch bare-git repos in this project's own tests (see
tests/test_exhibition_identity_mechanism3_reattach.py). None of it writes
the real exhibition_identity_registry.json, is reachable from any registered
route, or runs under any production cron/workflow. Promoting any of it to a
real production writer requires its own separate, explicit owner review and
approval -- nothing here pre-authorizes that. No backfill: this module never
retroactively assigns evidence or an exhibition_id to any existing row
outside the single, specific, human-reviewed reattachment this closure's
caller requests.

DELIBERATELY SEPARATE FROM THE PRIVATE-KEY PRESERVATION DESIGN TRACK (its
own, separately-tracked issue, explicitly out of scope for this increment
per standing owner instruction) AND FROM MECHANISM 2A/2B'S OWN CREATE PATH:
this module never imports from, is imported by, or shares any mutable
state with that private-key preservation work. It DOES import a handful of
pure, already-reviewed helpers from
scripts/exhibition_identity_creation_evidence.py (REGISTRY_REPO,
canonicalize_submission_id, detect_resemblance, _registry_snapshot_hash,
validate_trusted_approval, retrieve_verified_event,
_scan_for_approval_event_id_reuse, UnverifiedEventRetrievalError) to avoid
re-implementing the same identity-provenance trust and cross-path reuse
checks with a second, divergent copy -- but this module introduces its own
distinct binding shape (bound to a target_exhibition_id, not a
create_request_id, since a reattachment is not a create) and its own
distinct persisted-evidence shape (reattachment_evidence, a growing list,
never overwriting the target record's own ORIGINAL creation evidence,
which remains protected exactly as
scripts/exhibition_identity_editor.py:update_record() already protects
submission_id/approval_evidence/creation_evidence from ordinary edits).
Malformed-entry/registry-wide-conflict scanning for this module's own
reattachment_evidence shape lives in the dependency-free leaf module
scripts/exhibition_identity_reattachment_scan.py, imported by both this
module and exhibition_identity_creation_evidence.py (so a create can never
silently reuse an event id a prior reattachment already consumed, and vice
versa) without creating an import cycle between the two higher-level
modules.

Why a list, not a second scalar submission_id/approval_evidence pair: the
same real exhibition can legitimately be the target of more than one
stripped-ID resubmission over its lifetime (e.g. a recurring upstream bug
that repeatedly strips the same row's exhibition_id before it reaches this
registry) -- each such event is its own distinct, separately-authorized
mutation and must be preserved as its own immutable entry, not collapsed
onto or overwriting whichever reattachment happened to run most recently.

ROUND 4 REVIEW (ChatGPT, relayed 2026-12-06), addressed in this revision:
- "Reattachment scan silently skips malformed entries and overwrites
  duplicate map keys; reject malformed/conflicting persisted evidence
  globally." -- the scan is now scripts.exhibition_identity_reattachment_scan.
  scan_reattachment_events(), which raises MalformedReattachmentEvidenceError
  on a shape problem (never silently skips) and ReattachmentEvidenceConflictError
  on an internal registry conflict (never silently overwrites a map key).
- "Same approval event can be reused for different submissions on same
  target." -- new approval_event_to_submission/creation_event_to_submission
  tracking (not just ..._to_target) closes this; see
  ReattachmentEvidenceReuseError's checks in build_reattach_mutate() below.
- "Same-submission replay currently ignores changed payload/event/decision.
  Require exact immutable evidence match for replay." -- a replay now
  requires the new call's full assembled entry to be byte-for-byte
  identical to what is already persisted, or ReplayEvidenceMismatchError.
- "Global uniqueness across create AND reattach paths (including creation
  events)." -- build_reattach_mutate() now also checks this request's
  creation_event_id/approval.event_id against
  exhibition_identity_creation_evidence._scan_for_approval_event_id_reuse()'s
  own maps (the create path), and that module's build_add_mutate_with_evidence()
  was symmetrically updated to check against this module's reattach-path
  maps via the shared leaf scan.
- "Bind approved candidate set/snapshot/target/decision to verified event
  content, not caller arguments. Trusted ingestion must use fixed verified
  source/policy; caller-provided source and direct dict bypass remain
  untrusted; no null-app inference." -- new
  retrieve_verified_reattachment_decision()/
  ingest_verified_reattachment_approval_event() extend mechanism 2a's
  existing retrieve_verified_event() trusted-ingestion boundary with four
  additional, independently-retrieved content facts
  (approved_target_exhibition_id, approved_candidate_ids,
  approved_registry_snapshot_hash, approved_decision), and
  _validate_reattachment_approval() now requires an approval's
  verified_candidate_ids/verified_registry_snapshot_hash to be PRESENT and
  cross-checked against this call's own candidate_ids/registry_snapshot_hash
  arguments, not merely self-consistent with the approval's other
  caller-supplied fields. Same honest, documented limitation as mechanism
  2a's own boundary: this is a scratch/research module operating on plain
  Python dicts, not a cryptographic guarantee -- the architectural point is
  that a real integration MUST go through the ingestion function for these
  facts, exactly as retrieve_verified_event()'s own docstring already states
  for the three identity facts.
- "Add real bare-git retry/concurrency tests for reattach and cross-path
  races." -- see run_dry_run_reattachment_submission_race() and
  run_dry_run_cross_path_event_reuse_race() in
  scripts/exhibition_identity_dry_run_pipeline.py, exercised by
  ConcurrentReattachmentTests in
  tests/test_exhibition_identity_mechanism3_reattach.py.

ROUND 5 REVIEW, addressed in this revision: "role-specific maps still
permit creation event reused as approval event or vice versa ... reject
existing cross-map conflicts and cross-path submission reuse" --
scripts.exhibition_identity_reattachment_scan.scan_reattachment_events()
now unifies creation/approval event roles into a single `event_bindings`
namespace (see that module's own docstring for the full fix), and this
module's own cross-path checks in build_reattach_mutate() were updated to
match: event-id reuse against the create path is now checked via
_scan_for_approval_event_id_reuse()'s own unified `event_to_request` map,
and a NEW check rejects a submission_id already consumed by a CREATE (via
exhibition_identity_creation_evidence._scan_for_submission_bijection_violations()'s
own `submission_to_request` map) from also being reattachable -- closing
the "cross-path submission reuse" gap the round-4 revision's own
create-vs-reattach event checks did not cover (that revision only ever
checked event ids crossing paths, never the submission_id itself). The
reverse direction (a create must not reuse a submission_id a prior
reattachment already consumed) is enforced symmetrically inside
exhibition_identity_creation_evidence.build_add_mutate_with_evidence() via
scan_reattachment_events()'s own `submission_to_target` map.

TRUST BOUNDARY IS STILL SYNTHETIC, NOT PRODUCTION (round 5 review: "do not
endlessly simulate trust ... document caller dict/source as synthetic
only") -- see exhibition_identity_creation_evidence.py's own module
docstring for the full statement, which applies identically to this
module's retrieve_verified_reattachment_decision(): `source` here is, in
this scratch/research module, a plain caller-constructed Python dict with
no real independent system of record behind it. Wiring this up to an
actual production trust boundary is explicitly out of scope for this
round, not pre-authorized by anything here, and requires its own separate,
future, explicitly owner-approved acceptance gate."""
import copy

from scripts.exhibition_identity_creation_evidence import (
    REGISTRY_REPO,
    SelfApprovalActionError,
    SubmissionBijectionConflictError,
    SubmissionNotRepoScopedError,
    UntrustedApprovalSourceError,
    UnverifiedEventRetrievalError,
    _fingerprint_fields,
    _registry_snapshot_hash,
    _reject_existing_cross_path_conflicts,
    _scan_for_approval_event_id_reuse,
    _scan_for_submission_bijection_violations,
    canonicalize_submission_id,
    detect_resemblance,
    retrieve_verified_event,
    validate_trusted_approval,
)
from scripts.exhibition_identity_reattachment_scan import (
    MalformedReattachmentEvidenceError,
    ReattachmentEvidenceConflictError,
    scan_reattachment_events,
)

# Re-exported for convenience/backward compatibility with any caller that
# previously imported these two error classes from this module expecting
# this module itself to be where malformed/conflicting-scan errors live.
__all__ = [
    "MalformedReattachmentEvidenceError",
    "ReattachmentEvidenceConflictError",
    "ReattachmentEvidenceReuseError",
    "ReattachmentTargetNotCandidateError",
    "ReattachmentTargetNotFoundError",
    "ReplayEvidenceMismatchError",
    "StaleReattachmentDecisionError",
    "build_reattach_mutate",
    "ingest_verified_reattachment_approval_event",
    "retrieve_verified_reattachment_decision",
]


class ReattachmentTargetNotCandidateError(ValueError):
    """Raised when target_exhibition_id is not a member of candidate_ids --
    the exact set of existing records the human reviewer actually looked at
    when deciding "actually a duplicate". Reattachment must target one of
    those specific, reviewed candidates, never an arbitrary exhibition_id
    the caller happens to supply -- mirrors design doc section 3's "require
    a human ... to ... reattach the original exhibition_id", not current-
    ordinal inference or an unreviewed caller assertion."""


class ReattachmentTargetNotFoundError(ValueError):
    """Raised when target_exhibition_id does not exist in the actual
    records snapshot being written, inside the mutate() closure's
    transaction()-locked view -- the reviewed candidate no longer exists
    in the registry (e.g. concurrently archived/removed) by the time this
    mutation actually runs."""


class StaleReattachmentDecisionError(ValueError):
    """Raised when the reviewer's "actually a duplicate" decision -- its
    bound candidate_ids and registry_snapshot_hash -- no longer matches
    what detect_resemblance() finds, or what _registry_snapshot_hash()
    computes, against the actual records snapshot this mutation is about
    to write, inside transaction()'s exclusive lock. Same discipline as
    StaleDuplicateResolutionError in exhibition_identity_creation_evidence.py:
    the registry moved between when a human looked and decided and when
    this mutation actually runs, so the decision no longer provably covers
    the state it is about to authorize -- this fails closed exactly like a
    missing/ambiguous decision would, rather than trusting a decision made
    against stale state. Arguably MORE important here than for
    confirmed_new: a stale reattachment mutates an EXISTING record, where a
    stale confirmed_new merely fails to create a new one. Not raised for a
    genuine, exact-match replay -- see ReplayEvidenceMismatchError, which
    takes over fail-closed duty for the replay case."""


class ReattachmentEvidenceReuseError(ValueError):
    """Raised when this reattachment's own submission_id, creation_event_id,
    or approval.event_id is already bound -- anywhere in the registry,
    whether as a mechanism 1/2a CREATE's own create_request_id/
    creation_event_id/approval.event_id, or as a PRIOR reattachment's own
    evidence on any record's reattachment_evidence list -- to a different
    target, a different submission, or a different create_request_id than
    this exact request. The same real-world submission or event can never
    authorize two different mutations, the same principle
    _scan_for_approval_event_id_reuse()/ApprovalEventReuseError already
    enforce for creates, extended here to also cover prior reattachments
    AND cross-path reuse against the create path itself (round 4 review:
    "global uniqueness across create AND reattach paths")."""


class ReplayEvidenceMismatchError(ValueError):
    """Raised when a submission_id that is already bound to this exact
    target_exhibition_id is presented again, but the evidence this call
    would persist does not EXACTLY match what was persisted the first time
    (any difference in creation_event_id, creation_action_kind, the
    approval_evidence block's own content, or the reattached
    candidate_ids/registry_snapshot_hash). A true replay is a no-op
    precisely because it is the same real-world event re-observed -- if
    anything about the evidence actually differs, this is not a replay; it
    is either a second, distinct reattachment event wrongly reusing an
    already-consumed submission_id, or a caller/transport bug silently
    mutating evidence between calls. Either way this must fail closed
    rather than silently keep whichever version happened to land first
    (round 4 review: "same-submission replay currently ignores changed
    payload/event/decision; require exact immutable evidence match")."""


def retrieve_verified_reattachment_decision(event_id, *, source):
    """Reattachment analogue of
    exhibition_identity_creation_evidence.retrieve_verified_event(),
    extended with the four additional content facts round 4's review named
    ("bind approved candidate set/snapshot/target/decision to verified
    event content, not caller arguments"): approved_target_exhibition_id,
    approved_candidate_ids, approved_registry_snapshot_hash,
    approved_decision. Reuses retrieve_verified_event() itself for the
    three identity-provenance facts (never re-implements that check), then
    reads the same `source[event_id]` record for these four additional,
    independently-verified WORKFLOW-CONTENT facts -- what a reattachment
    reviewer's own action actually recorded as having been approved, not
    merely what today's caller claims it approved. Fails closed exactly
    like retrieve_verified_event(): any missing/wrong-shaped required key
    raises UnverifiedEventRetrievalError, never defaults.

    Still a scratch/research boundary, same honest limitation
    retrieve_verified_event()'s own docstring already states: `source` is
    a plain dict a determined caller could hand-fabricate at the Python
    level -- this does not claim cryptographic non-repudiation. What it
    DOES guarantee architecturally is that build_reattach_mutate() never
    accepts target_exhibition_id/candidate_ids/registry_snapshot_hash/
    decision as bare, self-asserted claims sitting directly on the
    approval dict -- they must be cross-checked against this function's
    returned content, and ingest_verified_reattachment_approval_event()
    below is the only function that can correctly populate it."""
    verified_identity = retrieve_verified_event(event_id, source=source)
    record = source[event_id]
    target = record.get("approved_target_exhibition_id")
    if not isinstance(target, str) or not target.strip():
        raise UnverifiedEventRetrievalError(
            f"the verified record for event_id={event_id!r} has no usable "
            f"approved_target_exhibition_id -- got {target!r}"
        )
    candidate_ids = record.get("approved_candidate_ids")
    if not isinstance(candidate_ids, frozenset) or not candidate_ids:
        raise UnverifiedEventRetrievalError(
            f"the verified record for event_id={event_id!r} has no usable "
            f"approved_candidate_ids (must be a non-empty frozenset) -- got "
            f"{candidate_ids!r}"
        )
    snapshot_hash = record.get("approved_registry_snapshot_hash")
    if not isinstance(snapshot_hash, str) or not snapshot_hash.strip():
        raise UnverifiedEventRetrievalError(
            f"the verified record for event_id={event_id!r} has no usable "
            f"approved_registry_snapshot_hash -- got {snapshot_hash!r}"
        )
    decision = record.get("approved_decision")
    if not isinstance(decision, str) or not decision.strip():
        raise UnverifiedEventRetrievalError(
            f"the verified record for event_id={event_id!r} has no usable "
            f"approved_decision -- got {decision!r}"
        )
    return {
        "authenticated_actor": verified_identity["authenticated_actor"],
        "authenticated_actor_type": verified_identity["authenticated_actor_type"],
        "performed_via_app": verified_identity["performed_via_app"],
        "approved_target_exhibition_id": target,
        "approved_candidate_ids": candidate_ids,
        "approved_registry_snapshot_hash": snapshot_hash,
        "approved_decision": decision,
    }


def ingest_verified_reattachment_approval_event(
    event_id, *, source, approved_by, approval_action_kind, policy_id,
    bound_submission_id, bound_repo, fields,
):
    """Reattachment analogue of
    exhibition_identity_creation_evidence.ingest_verified_approval_event().
    There is deliberately no target_exhibition_id=/candidate_ids=/
    registry_snapshot_hash=/decision= keyword on this function at all,
    mirroring that function's own deliberate omission of the identity-fact
    keywords -- the ONLY way those four values can enter the returned
    approval dict is via retrieve_verified_reattachment_decision() above,
    never a direct caller assertion. build_reattach_mutate() then
    cross-checks its OWN target_exhibition_id/candidate_ids/
    registry_snapshot_hash parameters against this dict's
    verified_candidate_ids/verified_registry_snapshot_hash/
    bound_target_exhibition_id fields, and its OWN approval["decision"] IS
    this verified content, not merely a value consistent with it."""
    verified = retrieve_verified_reattachment_decision(event_id, source=source)
    if not isinstance(approved_by, str) or not approved_by.strip():
        raise UnverifiedEventRetrievalError(
            f"approved_by must be a non-empty string, got {approved_by!r}"
        )
    return {
        "approved_by": approved_by,
        "authenticated_actor": verified["authenticated_actor"],
        "authenticated_actor_type": verified["authenticated_actor_type"],
        "performed_via_app": verified["performed_via_app"],
        "approval_action_kind": approval_action_kind,
        "event_id": event_id,
        "decision": verified["approved_decision"],
        "policy_id": policy_id,
        "payload_fingerprint": _fingerprint_fields(fields),
        "bound_submission_id": bound_submission_id,
        "bound_repo": bound_repo,
        "bound_create_request_id": None,
        "bound_target_exhibition_id": verified["approved_target_exhibition_id"],
        "verified_candidate_ids": verified["approved_candidate_ids"],
        "verified_registry_snapshot_hash": verified["approved_registry_snapshot_hash"],
    }


def _validate_reattachment_approval(approval, *, reviewer_allowlist, fields,
                                     submission_id, repo, target_exhibition_id,
                                     candidate_ids, registry_snapshot_hash):
    """Thin wrapper around validate_trusted_approval() (reused, not
    reimplemented, for the identity-provenance checks it already performs
    correctly): reattachment is not a create, so there is no
    create_request_id to bind to -- the approval must instead carry an
    explicit bound_target_exhibition_id equal to THIS exact
    target_exhibition_id, checked here (before delegating the rest of the
    shared checks to validate_trusted_approval, passing a sentinel
    create_request_id value that can never collide with a real one, purely
    so that function's own bound_create_request_id check -- which this
    flow does not use -- cannot silently pass by coincidence).

    Also requires (round 4 review) approval.verified_candidate_ids and
    approval.verified_registry_snapshot_hash to be PRESENT and to exactly
    match this call's own candidate_ids/registry_snapshot_hash arguments --
    these can only correctly originate from
    ingest_verified_reattachment_approval_event(), never a bare caller
    assertion sitting directly on the approval dict with no independent
    retrieval behind it."""
    if approval.get("bound_target_exhibition_id") != target_exhibition_id:
        raise UntrustedApprovalSourceError(
            f"approval.bound_target_exhibition_id="
            f"{approval.get('bound_target_exhibition_id')!r} does not match "
            f"this request's target_exhibition_id={target_exhibition_id!r} -- "
            "a reattachment approval valid for one target is never reused "
            "for another"
        )
    if approval.get("verified_candidate_ids") != candidate_ids:
        raise UntrustedApprovalSourceError(
            f"approval.verified_candidate_ids="
            f"{approval.get('verified_candidate_ids')!r} does not match "
            f"this request's candidate_ids={candidate_ids!r} -- the approved "
            "candidate set must come from independently verified event "
            "content (see ingest_verified_reattachment_approval_event()), "
            "not merely be asserted consistently by the caller"
        )
    if approval.get("verified_registry_snapshot_hash") != registry_snapshot_hash:
        raise UntrustedApprovalSourceError(
            f"approval.verified_registry_snapshot_hash="
            f"{approval.get('verified_registry_snapshot_hash')!r} does not "
            f"match this request's registry_snapshot_hash="
            f"{registry_snapshot_hash!r} -- the approved registry state must "
            "come from independently verified event content, not merely be "
            "asserted consistently by the caller"
        )
    # Reattachment has no create_request_id of its own; validate_trusted_approval()
    # requires one only to compare against approval["bound_create_request_id"].
    # Passing None here (a value no real create_request_id can ever equal,
    # since build_add_mutate_with_evidence()'s own request-shape checks
    # require it to be a non-empty string) and requiring approval's own
    # bound_create_request_id to ALSO be explicitly None keeps that
    # unrelated-to-reattachment field from silently defaulting to "unchecked".
    if approval.get("bound_create_request_id") is not None:
        raise UntrustedApprovalSourceError(
            f"approval.bound_create_request_id="
            f"{approval.get('bound_create_request_id')!r} must be explicitly "
            "None for a reattachment approval -- reattachment has no "
            "create_request_id of its own, and an approval carrying one "
            "looks like it was built for (or could be replayed as) a create, "
            "not a reattachment"
        )
    validate_trusted_approval(
        approval, reviewer_allowlist=reviewer_allowlist, fields=fields,
        submission_id=submission_id, repo=repo, create_request_id=None,
    )


def build_reattach_mutate(
    fields,
    *,
    target_exhibition_id,
    submission_id,
    approval,
    creation_event_id,
    creation_action_kind,
    reviewer_allowlist,
    candidate_ids,
    registry_snapshot_hash,
    repo=REGISTRY_REPO,
    captured=None,
):
    """Returns a transaction()-compatible mutate(records)->records closure
    implementing mechanism 3's reattachment path: given a submission a
    human reviewer explicitly decided is "actually a duplicate" of the
    EXISTING record identified by target_exhibition_id (design doc section
    2b point 3's second bullet), appends this submission's own evidence to
    that existing record's reattachment_evidence list -- never mints a new
    record, never changes target_exhibition_id itself, never touches any
    other record.

    fields and approval are deep-copied immediately, before any
    validation runs, mirroring build_add_mutate_with_evidence()'s own
    "freeze before validation" discipline (PR #157's review) -- so a
    caller cannot mutate either, in place, between validation and the
    returned closure's later execution.

    Request-shape validation (submission_id well-formedness, approval
    trust via _validate_reattachment_approval(), candidate_ids/
    registry_snapshot_hash shape) runs BEFORE any registry read, at
    build_reattach_mutate() call time. Registry-state validation (does
    target_exhibition_id actually exist; is the reattachment decision
    still fresh against live detect_resemblance() and the actual records
    snapshot; is this submission's own evidence being reused, including
    cross-path against the create path; does a replay's evidence exactly
    match) runs inside the returned mutate() closure, under transaction()'s
    exclusive lock.

    candidate_ids must be a non-empty frozenset or tuple containing
    target_exhibition_id -- the exact candidate set the reviewer actually
    looked at (ReattachmentTargetNotCandidateError otherwise).

    registry_snapshot_hash must be a non-empty string -- the registry state
    the reviewer was looking at when deciding. Re-validated, inside the
    lock, against both live detect_resemblance(fields, records) finding
    the exact same candidate_ids AND _registry_snapshot_hash(records)
    matching exactly -- any mismatch raises StaleReattachmentDecisionError,
    the same "registry moved since the human decided" fail-closed
    discipline mechanism 2a/2b already apply to confirmed_new, applied here
    to the (arguably higher-stakes, since it mutates an existing record)
    reattachment decision. Skipped only for a genuine, exact-match replay
    (see ReplayEvidenceMismatchError) -- a verified no-op never needs a
    fresh review.

    Never writes a second record, never backfills any OTHER row, and never
    mints or alters target_exhibition_id itself -- it is looked up, never
    assigned."""
    if captured is None:
        captured = {}

    fields = copy.deepcopy(fields)
    approval = copy.deepcopy(approval)

    submission_id = canonicalize_submission_id(submission_id)
    if repo != REGISTRY_REPO:
        raise SubmissionNotRepoScopedError(
            f"repo={repo!r} does not match this registry's own scope "
            f"({REGISTRY_REPO!r})"
        )
    if not isinstance(creation_action_kind, str) or not creation_action_kind.strip():
        raise ValueError(
            f"creation_action_kind must be a non-empty string, got "
            f"{creation_action_kind!r}"
        )
    if not isinstance(creation_event_id, str) or not creation_event_id.strip():
        raise ValueError(
            f"creation_event_id must be a non-empty string, got "
            f"{creation_event_id!r}"
        )
    if not isinstance(candidate_ids, (frozenset, tuple)) or not candidate_ids:
        raise ValueError(
            "candidate_ids must be a non-empty frozenset or tuple of the "
            f"exact candidate record ids the reviewer evaluated, got "
            f"{candidate_ids!r}"
        )
    if target_exhibition_id not in candidate_ids:
        raise ReattachmentTargetNotCandidateError(
            f"target_exhibition_id={target_exhibition_id!r} is not a member "
            f"of candidate_ids={candidate_ids!r} -- reattachment must target "
            "one of the exact candidates the reviewer actually looked at, "
            "never an unreviewed exhibition_id"
        )
    if not isinstance(registry_snapshot_hash, str) or not registry_snapshot_hash.strip():
        raise ValueError(
            "registry_snapshot_hash must be a non-empty string, got "
            f"{registry_snapshot_hash!r}"
        )
    # Same creator/approver action-kind and event-id separation discipline
    # as build_add_mutate_with_evidence() applies to creates -- checked here,
    # before validate_trusted_approval(), in the same order that function
    # uses, so a reattachment approval is held to an identical standard.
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
            "created this reattachment submission, even when the same person "
            "performs both"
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
    _validate_reattachment_approval(
        approval, reviewer_allowlist=reviewer_allowlist, fields=fields,
        submission_id=submission_id, repo=repo,
        target_exhibition_id=target_exhibition_id, candidate_ids=candidate_ids,
        registry_snapshot_hash=registry_snapshot_hash,
    )

    def mutate(records):
        if captured is not None:
            captured.clear()

        reattach_maps = scan_reattachment_events(records, expected_repo=repo)
        submission_to_target = reattach_maps["submission_to_target"]
        event_to_submission = reattach_maps["event_to_submission"]

        bound_target_for_this_submission = submission_to_target.get(submission_id)
        if bound_target_for_this_submission is not None and bound_target_for_this_submission != target_exhibition_id:
            raise ReattachmentEvidenceReuseError(
                f"submission_id={submission_id!r} is already bound, in the "
                f"registry, to a reattachment onto "
                f"target_exhibition_id={bound_target_for_this_submission!r} -- "
                f"cannot also reattach it onto {target_exhibition_id!r}"
            )
        is_replay = (
            bound_target_for_this_submission == target_exhibition_id
            and bound_target_for_this_submission is not None
        )

        bound_submission_for_this_approval_event = event_to_submission.get(approval_event_id)
        if bound_submission_for_this_approval_event is not None and bound_submission_for_this_approval_event != submission_id:
            raise ReattachmentEvidenceReuseError(
                f"approval.event_id={approval_event_id!r} is already bound, "
                f"in the registry, to a reattachment for submission_id="
                f"{bound_submission_for_this_approval_event!r} -- cannot "
                f"also use it for submission_id={submission_id!r}"
            )
        bound_submission_for_this_creation_event = event_to_submission.get(creation_event_id)
        if bound_submission_for_this_creation_event is not None and bound_submission_for_this_creation_event != submission_id:
            raise ReattachmentEvidenceReuseError(
                f"creation_event_id={creation_event_id!r} is already bound, "
                f"in the registry, to a reattachment for submission_id="
                f"{bound_submission_for_this_creation_event!r} -- cannot "
                f"also use it for submission_id={submission_id!r}"
            )

        # Cross-path reuse check (round 4 review: "global uniqueness across
        # create AND reattach paths") -- a reattachment must never reuse a
        # creation_event_id/approval.event_id a CREATE already consumed. The
        # reverse direction is enforced symmetrically inside
        # build_add_mutate_with_evidence() via the same shared leaf scan.
        approval_event_scan = _scan_for_approval_event_id_reuse(records)
        event_to_request = approval_event_scan["event_to_request"]
        create_submission_to_request, _create_request_to_submission = (
            _scan_for_submission_bijection_violations(records)
        )

        # Global cross-path conflict check (round 5 final check: "reject
        # already-persisted cross-path event/submission conflicts
        # globally") -- runs unconditionally, independent of this call's
        # own ids. Mirrors the identical call inside
        # build_add_mutate_with_evidence()'s mutate(); see
        # _reject_existing_cross_path_conflicts()'s own docstring and
        # CrossPathRegistryConflictError's for why this is a distinct
        # check from the reactive ones immediately below.
        _reject_existing_cross_path_conflicts(
            create_event_to_request=event_to_request,
            create_submission_to_request=create_submission_to_request,
            reattach_event_to_submission=event_to_submission,
            reattach_submission_to_target=submission_to_target,
        )

        if creation_event_id in event_to_request:
            raise ReattachmentEvidenceReuseError(
                f"creation_event_id={creation_event_id!r} is already bound, "
                "in the registry, to a create (create_request_id="
                f"{event_to_request[creation_event_id]!r}) -- cannot "
                "also use it for a reattachment"
            )
        if approval_event_id in event_to_request:
            raise ReattachmentEvidenceReuseError(
                f"approval.event_id={approval_event_id!r} is already bound, "
                "in the registry, to a create (create_request_id="
                f"{event_to_request[approval_event_id]!r}) -- cannot "
                "also use it for a reattachment"
            )

        # Cross-path submission reuse check (round 5 review: "...and
        # cross-path submission reuse") -- a submission_id already consumed
        # by a CREATE must never also be reattachable; the reverse direction
        # is enforced symmetrically inside build_add_mutate_with_evidence()
        # via scan_reattachment_events()'s own "submission_to_target" map.
        # (create_submission_to_request was already computed above, for the
        # global cross-path conflict check -- reused here, not recomputed.)
        if submission_id in create_submission_to_request:
            raise SubmissionBijectionConflictError(
                f"submission_id={submission_id!r} is already bound, in the "
                "registry, to a create (create_request_id="
                f"{create_submission_to_request[submission_id]!r}) -- cannot "
                "also use it for a reattachment; the same real-world "
                "submission can never justify both a create and a reattach"
            )

        target_record = None
        for record in records:
            if record.get("exhibition_id") == target_exhibition_id:
                target_record = record
                break
        if target_record is None:
            raise ReattachmentTargetNotFoundError(
                f"target_exhibition_id={target_exhibition_id!r} does not "
                "exist in the actual records snapshot being written -- the "
                "reviewed candidate no longer exists (e.g. concurrently "
                "archived/removed) by the time this mutation actually runs"
            )

        if not is_replay:
            _label, live_candidate_ids = detect_resemblance(fields, records)
            if candidate_ids != live_candidate_ids:
                raise StaleReattachmentDecisionError(
                    f"this reattachment decision was bound to candidate_ids="
                    f"{candidate_ids!r}, but detection against the actual "
                    f"records snapshot being written now finds "
                    f"candidate_ids={live_candidate_ids!r} -- the resemblance "
                    "set has moved since the reviewer decided; a fresh "
                    "review against current state is required"
                )
            if registry_snapshot_hash != _registry_snapshot_hash(records):
                raise StaleReattachmentDecisionError(
                    "this reattachment decision's registry_snapshot_hash "
                    "does not match the actual records snapshot being "
                    "written now -- the registry has moved since the "
                    "reviewer decided; a fresh review against current state "
                    "is required"
                )

        new_entry = {
            "submission_id": submission_id,
            "repo": repo,
            "creation_evidence": {
                "creation_event_id": creation_event_id,
                "creation_action_kind": creation_action_kind,
            },
            "approval_evidence": {
                "event_id": approval["event_id"],
                "authenticated_actor": approval["authenticated_actor"],
                "authenticated_actor_type": approval["authenticated_actor_type"],
                "performed_via_app": approval["performed_via_app"],
                "approval_action_kind": approval["approval_action_kind"],
                "decision": approval["decision"],
                "policy_id": approval["policy_id"],
                "payload_fingerprint": approval["payload_fingerprint"],
            },
            "reattached_candidate_ids": sorted(candidate_ids),
            "reattached_registry_snapshot_hash": registry_snapshot_hash,
        }

        if is_replay:
            # A true replay must be byte-for-byte identical to what this
            # submission_id already persisted for this target -- round 4
            # review: "require exact immutable evidence match for replay".
            existing_entries = target_record.get("reattachment_evidence", [])
            existing_entry = next(
                (e for e in existing_entries
                 if isinstance(e, dict) and e.get("submission_id") == submission_id),
                None,
            )
            if existing_entry != new_entry:
                raise ReplayEvidenceMismatchError(
                    f"submission_id={submission_id!r} is already bound to "
                    f"target_exhibition_id={target_exhibition_id!r}, but "
                    "this call's evidence does not exactly match what was "
                    "persisted the first time -- a true replay must be "
                    f"byte-for-byte identical. Stored: {existing_entry!r}. "
                    f"This call: {new_entry!r}"
                )
            captured["record"] = target_record
            return records

        new_records = []
        for record in records:
            if record is target_record:
                record = copy.deepcopy(record)
                record.setdefault("reattachment_evidence", [])
                record["reattachment_evidence"].append(new_entry)
                captured["record"] = record
            new_records.append(record)
        return new_records

    return mutate
