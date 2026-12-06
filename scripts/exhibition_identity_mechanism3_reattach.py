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
validate_trusted_approval) to avoid re-implementing the same
identity-provenance trust checks with a second, divergent copy -- but this
module introduces its own distinct binding shape (bound to a
target_exhibition_id, not a create_request_id, since a reattachment is not
a create) and its own distinct persisted-evidence shape
(reattachment_evidence, a growing list, never overwriting the target
record's own ORIGINAL creation evidence, which remains protected exactly as
scripts/exhibition_identity_editor.py:update_record() already protects
submission_id/approval_evidence/creation_evidence from ordinary edits).

Why a list, not a second scalar submission_id/approval_evidence pair: the
same real exhibition can legitimately be the target of more than one
stripped-ID resubmission over its lifetime (e.g. a recurring upstream bug
that repeatedly strips the same row's exhibition_id before it reaches this
registry) -- each such event is its own distinct, separately-authorized
mutation and must be preserved as its own immutable entry, not collapsed
onto or overwriting whichever reattachment happened to run most recently."""
import copy

from scripts.exhibition_identity_creation_evidence import (
    REGISTRY_REPO,
    SelfApprovalActionError,
    SubmissionNotRepoScopedError,
    UntrustedApprovalSourceError,
    _registry_snapshot_hash,
    canonicalize_submission_id,
    detect_resemblance,
    validate_trusted_approval,
)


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
    stale confirmed_new merely fails to create a new one."""


class ReattachmentEvidenceReuseError(ValueError):
    """Raised when this reattachment's own submission_id, or its
    approval.event_id, is already bound -- anywhere in the registry,
    whether as a mechanism 1/2a CREATE's own submission_id/approval.event_id
    or as a PRIOR reattachment's own evidence on any record's
    reattachment_evidence list -- to a target other than the one this
    request is reattaching to. The same real-world submission or approval
    event can never authorize two different mutations, the same principle
    _scan_for_approval_event_id_reuse()/ApprovalEventReuseError already
    enforce for creates, extended here to also cover prior reattachments."""


def _validate_reattachment_approval(approval, *, reviewer_allowlist, fields,
                                     submission_id, repo, target_exhibition_id):
    """Thin wrapper around validate_trusted_approval() (reused, not
    reimplemented, for the identity-provenance checks it already performs
    correctly): reattachment is not a create, so there is no
    create_request_id to bind to -- the approval must instead carry an
    explicit bound_target_exhibition_id equal to THIS exact
    target_exhibition_id, checked here (before delegating the rest of the
    shared checks to validate_trusted_approval, passing a sentinel
    create_request_id value that can never collide with a real one, purely
    so that function's own bound_create_request_id check -- which this
    flow does not use -- cannot silently pass by coincidence)."""
    if approval.get("bound_target_exhibition_id") != target_exhibition_id:
        raise UntrustedApprovalSourceError(
            f"approval.bound_target_exhibition_id="
            f"{approval.get('bound_target_exhibition_id')!r} does not match "
            f"this request's target_exhibition_id={target_exhibition_id!r} -- "
            "a reattachment approval valid for one target is never reused "
            "for another"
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


def _scan_for_reattachment_evidence_reuse(records):
    """Whole-registry scan, same NOT-scoped-to-the-current-request
    discipline as every other integrity scan in this pipeline: builds
    {submission_id: target_exhibition_id} and {approval_event_id:
    target_exhibition_id} maps from every record's reattachment_evidence
    list entries (if any), for the caller to check THIS request's own
    submission_id/approval.event_id against before mutating. Deliberately
    does not also incorporate mechanism 2a/2b's own creation
    submission_id/approval_evidence.event_id maps here -- the caller
    (build_reattach_mutate()) checks against those too, via its own import
    of exhibition_identity_creation_evidence's scan helpers, keeping each
    module responsible for scanning only the evidence shape it itself
    introduced."""
    submission_to_target = {}
    approval_event_to_target = {}
    for record in records:
        exhibition_id = record.get("exhibition_id")
        entries = record.get("reattachment_evidence")
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            entry_submission_id = entry.get("submission_id")
            if entry_submission_id is not None:
                submission_to_target[entry_submission_id] = exhibition_id
            approval_evidence = entry.get("approval_evidence")
            if isinstance(approval_evidence, dict):
                event_id = approval_evidence.get("event_id")
                if event_id is not None:
                    approval_event_to_target[event_id] = exhibition_id
    return submission_to_target, approval_event_to_target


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
    snapshot; is this submission's own evidence being reused) runs inside
    the returned mutate() closure, under transaction()'s exclusive lock.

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
    reattachment decision.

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
        target_exhibition_id=target_exhibition_id,
    )

    def mutate(records):
        if captured is not None:
            captured.clear()

        submission_to_target, approval_event_to_target = \
            _scan_for_reattachment_evidence_reuse(records)

        bound_target_for_this_submission = submission_to_target.get(submission_id)
        if bound_target_for_this_submission is not None and bound_target_for_this_submission != target_exhibition_id:
            raise ReattachmentEvidenceReuseError(
                f"submission_id={submission_id!r} is already bound, in the "
                f"registry, to a reattachment onto "
                f"target_exhibition_id={bound_target_for_this_submission!r} -- "
                f"cannot also reattach it onto {target_exhibition_id!r}"
            )
        bound_target_for_this_approval_event = approval_event_to_target.get(approval_event_id)
        if bound_target_for_this_approval_event is not None and bound_target_for_this_approval_event != target_exhibition_id:
            raise ReattachmentEvidenceReuseError(
                f"approval.event_id={approval_event_id!r} is already bound, "
                f"in the registry, to a reattachment onto "
                f"target_exhibition_id={bound_target_for_this_approval_event!r} "
                f"-- cannot also use it to reattach onto "
                f"{target_exhibition_id!r}"
            )

        is_replay = (
            bound_target_for_this_submission == target_exhibition_id
            and bound_target_for_this_submission is not None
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
            # Idempotent: the same submission_id presented again for the
            # same target must not append a second, duplicate entry --
            # mirrors mechanism 1/2a's own create-replay contract.
            existing_entries = target_record.get("reattachment_evidence", [])
            already_present = any(
                e.get("submission_id") == submission_id for e in existing_entries
                if isinstance(e, dict)
            )
            if already_present:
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
