"""Tests for scripts/exhibition_identity_mechanism3_reattach.py -- design
doc section 2b point 3's second bullet (mechanism 3's reattachment path):
a reviewer's "actually a duplicate" decision reattaches an EXISTING
record's exhibition_id to the new submission's evidence, never mints a
second identity.

FENCED FROM PRODUCTION, same class as every other test file in this
pipeline: every scenario runs against bare in-memory record lists, never
the real exhibition_identity_registry.json or manual_exhibitions.json, and
never a real git repo/transaction(). No production write, no route
registration, no flag activation, no backfill.

DELIBERATELY SEPARATE FROM THE PRIVATE-KEY PRESERVATION DESIGN TRACK:
nothing here imports, references, or exercises any code path belonging to
that separately-tracked work."""
import tempfile
import unittest
import uuid

from scripts.exhibition_identity_creation_evidence import (
    REGISTRY_REPO,
    ApprovalEventReuseError,
    SelfApprovalActionError,
    SubmissionBijectionConflictError,
    SubmissionNotRepoScopedError,
    UntrustedApprovalSourceError,
    _registry_snapshot_hash,
    build_add_mutate_with_evidence,
    detect_resemblance,
)
from scripts.exhibition_identity_dry_run_pipeline import (
    run_dry_run_cross_path_event_reuse_race,
    run_dry_run_reattachment_submission_race,
)
from scripts.exhibition_identity_lifecycle import _fingerprint_fields
from scripts.exhibition_identity_mechanism3_reattach import (
    ReattachmentEvidenceReuseError,
    ReattachmentTargetNotCandidateError,
    ReattachmentTargetNotFoundError,
    ReplayEvidenceMismatchError,
    StaleReattachmentDecisionError,
    build_reattach_mutate,
)
from scripts.exhibition_identity_reattachment_scan import (
    MalformedReattachmentEvidenceError,
    ReattachmentEvidenceConflictError,
)

FIELDS_A = {
    "museum": "honggah", "title_zh": "測試展覽", "title_en": "Test Show",
    "dates": "2026.01.01 – 2026.02.01",
}
FIELDS_B = {
    "museum": "nhk", "title_zh": "另一個展覽", "title_en": "Another Show",
    "dates": "2026.03.01 – 2026.04.01",
}
ALLOWLIST = frozenset({"owner"})
EXISTING_RECORD = dict(FIELDS_A, exhibition_id="ex-1")
UNRELATED_RECORD = dict(FIELDS_B, exhibition_id="ex-2")


def _trusted_reattach_approval(
    fields, *, approved_by="owner", authenticated_actor=None, actor_type="User",
    action_kind="reattach_review_approval", fingerprint=None, event_id=None,
    performed_via_app=None, decision="approve", policy_id="owner_v1",
    submission_id="github_issue:42", repo=REGISTRY_REPO,
    target_exhibition_id="ex-1", candidate_ids=None, registry_snapshot_hash=None,
):
    """Builds a well-formed, trusted reattachment approval record, mirroring
    tests/test_exhibition_identity_creation_evidence.py's `_trusted_approval`
    fixture but bound to a target_exhibition_id instead of a
    create_request_id (bound_create_request_id is always explicitly None --
    reattachment has no create_request_id of its own).

    candidate_ids/registry_snapshot_hash populate the approval's
    verified_candidate_ids/verified_registry_snapshot_hash -- standing in,
    in these tests, for what
    ingest_verified_reattachment_approval_event()/
    retrieve_verified_reattachment_decision() would have independently
    retrieved from a verified source in a real caller. Default to the
    single-record (EXISTING_RECORD) baseline most tests run against, same
    as _build()'s own defaults."""
    if authenticated_actor is None:
        authenticated_actor = approved_by
    if fingerprint is None:
        fingerprint = _fingerprint_fields(fields)
    if event_id is None:
        event_id = f"approval-event-for-{submission_id}-onto-{target_exhibition_id}"
    if candidate_ids is None:
        candidate_ids = frozenset({target_exhibition_id})
    if registry_snapshot_hash is None:
        registry_snapshot_hash = _registry_snapshot_hash([EXISTING_RECORD])
    return {
        "approved_by": approved_by,
        "authenticated_actor": authenticated_actor,
        "authenticated_actor_type": actor_type,
        "approval_action_kind": action_kind,
        "payload_fingerprint": fingerprint,
        "event_id": event_id,
        "performed_via_app": performed_via_app,
        "decision": decision,
        "policy_id": policy_id,
        "bound_submission_id": submission_id,
        "bound_repo": repo,
        "bound_create_request_id": None,
        "bound_target_exhibition_id": target_exhibition_id,
        "verified_candidate_ids": candidate_ids,
        "verified_registry_snapshot_hash": registry_snapshot_hash,
    }


def _build(
    fields=FIELDS_A, *, target_exhibition_id="ex-1", submission_id="github_issue:42",
    approval=None, creation_event_id="create-evt-1",
    creation_action_kind="issue_comment_duplicate_flag",
    reviewer_allowlist=ALLOWLIST, candidate_ids=None, registry_snapshot_hash=None,
    records=None, repo=REGISTRY_REPO, captured=None,
):
    """records is the exact records list this build's returned mutate()
    closure will actually be called against -- used only to compute a
    correct default registry_snapshot_hash (the hash a reviewer looking at
    that exact state would have computed); defaults to [EXISTING_RECORD],
    the single-record baseline most tests call mutate() with."""
    if candidate_ids is None:
        candidate_ids = frozenset({target_exhibition_id})
    if registry_snapshot_hash is None:
        registry_snapshot_hash = _registry_snapshot_hash(
            records if records is not None else [EXISTING_RECORD]
        )
    if approval is None:
        approval = _trusted_reattach_approval(
            fields, submission_id=submission_id, target_exhibition_id=target_exhibition_id,
            candidate_ids=candidate_ids, registry_snapshot_hash=registry_snapshot_hash,
        )
    return build_reattach_mutate(
        fields, target_exhibition_id=target_exhibition_id, submission_id=submission_id,
        approval=approval, creation_event_id=creation_event_id,
        creation_action_kind=creation_action_kind, reviewer_allowlist=reviewer_allowlist,
        candidate_ids=candidate_ids, registry_snapshot_hash=registry_snapshot_hash,
        repo=repo, captured=captured,
    )


class BasicReattachmentTests(unittest.TestCase):
    def test_reattaches_evidence_onto_existing_target_without_minting(self):
        captured = {}
        mutate = _build(records=[EXISTING_RECORD, UNRELATED_RECORD], captured=captured)
        new_records = mutate([EXISTING_RECORD, UNRELATED_RECORD])
        self.assertEqual(len(new_records), 2)
        target = next(r for r in new_records if r["exhibition_id"] == "ex-1")
        self.assertEqual(len(target["reattachment_evidence"]), 1)
        entry = target["reattachment_evidence"][0]
        self.assertEqual(entry["submission_id"], "github_issue:42")
        self.assertEqual(entry["creation_evidence"]["creation_event_id"], "create-evt-1")
        self.assertEqual(captured["record"]["exhibition_id"], "ex-1")
        # the unrelated record is untouched
        unrelated = next(r for r in new_records if r["exhibition_id"] == "ex-2")
        self.assertNotIn("reattachment_evidence", unrelated)

    def test_does_not_mutate_original_records_list(self):
        mutate = _build()
        original = [dict(EXISTING_RECORD)]
        mutate(original)
        self.assertNotIn("reattachment_evidence", original[0])

    def test_replay_of_same_submission_is_idempotent(self):
        mutate = _build()
        once = mutate([EXISTING_RECORD])
        twice = mutate(once)
        target = next(r for r in twice if r["exhibition_id"] == "ex-1")
        self.assertEqual(len(target["reattachment_evidence"]), 1)

    def test_second_distinct_reattachment_onto_same_target_appends(self):
        mutate_1 = _build(submission_id="github_issue:42", creation_event_id="create-evt-1")
        after_first = mutate_1([EXISTING_RECORD])
        mutate_2 = _build(
            submission_id="github_issue:99", creation_event_id="create-evt-2",
            records=after_first,
        )
        after_second = mutate_2(after_first)
        target = next(r for r in after_second if r["exhibition_id"] == "ex-1")
        self.assertEqual(len(target["reattachment_evidence"]), 2)
        submission_ids = {e["submission_id"] for e in target["reattachment_evidence"]}
        self.assertEqual(submission_ids, {"github_issue:42", "github_issue:99"})


class ReattachmentTargetValidationTests(unittest.TestCase):
    def test_target_not_in_candidate_ids_rejected_at_build_time(self):
        with self.assertRaises(ReattachmentTargetNotCandidateError):
            _build(target_exhibition_id="ex-1", candidate_ids=frozenset({"ex-2"}))

    def test_target_missing_from_actual_records_rejected_inside_mutate(self):
        mutate = _build(target_exhibition_id="ex-1", candidate_ids=frozenset({"ex-1"}))
        with self.assertRaises(ReattachmentTargetNotFoundError):
            mutate([UNRELATED_RECORD])

    def test_repo_must_match_registry_scope(self):
        with self.assertRaises(SubmissionNotRepoScopedError):
            _build(repo="someone/else")


class StaleReattachmentDecisionTests(unittest.TestCase):
    def test_stale_registry_snapshot_hash_rejected(self):
        mutate = _build(registry_snapshot_hash="stale-hash-value")
        with self.assertRaises(StaleReattachmentDecisionError):
            mutate([EXISTING_RECORD])

    def test_stale_candidate_ids_rejected_when_resemblance_has_moved(self):
        # Claimed candidate_ids includes a second id detect_resemblance()
        # will not actually find against the live records snapshot.
        stale_candidate_ids = frozenset({"ex-1", "ex-999"})
        label, live_ids = detect_resemblance(FIELDS_A, [EXISTING_RECORD])
        self.assertEqual(live_ids, frozenset({"ex-1"}))
        mutate = _build(
            candidate_ids=stale_candidate_ids,
            registry_snapshot_hash=_registry_snapshot_hash([EXISTING_RECORD]),
        )
        with self.assertRaises(StaleReattachmentDecisionError):
            mutate([EXISTING_RECORD])

    def test_fresh_decision_against_unchanged_registry_succeeds(self):
        mutate = _build()
        new_records = mutate([EXISTING_RECORD])
        target = next(r for r in new_records if r["exhibition_id"] == "ex-1")
        self.assertEqual(len(target["reattachment_evidence"]), 1)

    def test_replay_skips_staleness_recheck(self):
        # First call binds the submission; second call (same records,
        # same submission) must succeed as a pure replay even though we
        # deliberately pass a stale registry_snapshot_hash the second time
        # -- a true replay is a no-op and never needs a fresh review.
        mutate_1 = _build()
        once = mutate_1([EXISTING_RECORD])
        # Replay must be BYTE-FOR-BYTE identical (ReplayEvidenceMismatchError
        # otherwise) -- so the second call must still carry the exact same
        # candidate_ids/registry_snapshot_hash/approval the first call used,
        # even though the staleness recheck itself is skipped for a replay.
        mutate_2 = _build()
        twice = mutate_2(once)
        target = next(r for r in twice if r["exhibition_id"] == "ex-1")
        self.assertEqual(len(target["reattachment_evidence"]), 1)


class ReplayEvidenceMismatchTests(unittest.TestCase):
    def test_replay_with_different_creation_event_id_rejected(self):
        mutate_1 = _build(creation_event_id="create-evt-1")
        once = mutate_1([EXISTING_RECORD])
        mutate_2 = _build(
            creation_event_id="create-evt-DIFFERENT",
            registry_snapshot_hash=_registry_snapshot_hash(once),
        )
        with self.assertRaises(ReplayEvidenceMismatchError):
            mutate_2(once)

    def test_replay_with_different_candidate_ids_rejected(self):
        existing_2 = dict(FIELDS_B, exhibition_id="ex-2")
        mutate_1 = _build(
            candidate_ids=frozenset({"ex-1"}), records=[EXISTING_RECORD, existing_2],
        )
        once = mutate_1([EXISTING_RECORD, existing_2])
        mutate_2 = _build(
            candidate_ids=frozenset({"ex-1", "ex-2"}),
            registry_snapshot_hash=_registry_snapshot_hash(once),
        )
        with self.assertRaises(ReplayEvidenceMismatchError):
            mutate_2(once)

    def test_replay_with_different_approval_event_content_rejected(self):
        mutate_1 = _build()
        once = mutate_1([EXISTING_RECORD])
        different_approval = _trusted_reattach_approval(
            FIELDS_A, event_id="a-genuinely-different-approval-event",
            candidate_ids=frozenset({"ex-1"}),
            registry_snapshot_hash=_registry_snapshot_hash(once),
        )
        mutate_2 = _build(
            approval=different_approval,
            registry_snapshot_hash=_registry_snapshot_hash(once),
        )
        with self.assertRaises(ReplayEvidenceMismatchError):
            mutate_2(once)


class ReattachmentEvidenceReuseTests(unittest.TestCase):
    def test_same_submission_id_cannot_reattach_onto_two_different_targets(self):
        existing_2 = dict(FIELDS_B, exhibition_id="ex-2")
        mutate_1 = _build(
            submission_id="github_issue:42", target_exhibition_id="ex-1",
            records=[EXISTING_RECORD, existing_2],
        )
        after_first = mutate_1([EXISTING_RECORD, existing_2])
        mutate_2 = _build(
            FIELDS_B, submission_id="github_issue:42", target_exhibition_id="ex-2",
            candidate_ids=frozenset({"ex-2"}),
            registry_snapshot_hash=_registry_snapshot_hash(after_first),
        )
        with self.assertRaises(ReattachmentEvidenceReuseError):
            mutate_2(after_first)

    def test_same_approval_event_id_cannot_reattach_onto_two_different_targets(self):
        existing_2 = dict(FIELDS_B, exhibition_id="ex-2")
        shared_event_id = "shared-approval-event"
        approval_1 = _trusted_reattach_approval(
            FIELDS_A, submission_id="github_issue:1", target_exhibition_id="ex-1",
            event_id=shared_event_id, candidate_ids=frozenset({"ex-1"}),
            registry_snapshot_hash=_registry_snapshot_hash([EXISTING_RECORD, existing_2]),
        )
        mutate_1 = _build(
            submission_id="github_issue:1", approval=approval_1,
            records=[EXISTING_RECORD, existing_2],
        )
        after_first = mutate_1([EXISTING_RECORD, existing_2])
        approval_2 = _trusted_reattach_approval(
            FIELDS_B, submission_id="github_issue:2", target_exhibition_id="ex-2",
            event_id=shared_event_id, candidate_ids=frozenset({"ex-2"}),
            registry_snapshot_hash=_registry_snapshot_hash(after_first),
        )
        mutate_2 = _build(
            FIELDS_B, submission_id="github_issue:2", target_exhibition_id="ex-2",
            approval=approval_2, candidate_ids=frozenset({"ex-2"}),
            registry_snapshot_hash=_registry_snapshot_hash(after_first),
        )
        with self.assertRaises(ReattachmentEvidenceReuseError):
            mutate_2(after_first)

    def test_same_approval_event_id_cannot_reattach_two_different_submissions_onto_same_target(self):
        # Round 4 review: "same approval event can be reused for different
        # submissions on same target" -- this must also be rejected, not
        # just the cross-TARGET case above.
        shared_event_id = "shared-approval-event-same-target"
        approval_1 = _trusted_reattach_approval(
            FIELDS_A, submission_id="github_issue:1", target_exhibition_id="ex-1",
            event_id=shared_event_id, candidate_ids=frozenset({"ex-1"}),
            registry_snapshot_hash=_registry_snapshot_hash([EXISTING_RECORD]),
        )
        mutate_1 = _build(
            submission_id="github_issue:1", approval=approval_1, records=[EXISTING_RECORD],
        )
        after_first = mutate_1([EXISTING_RECORD])
        approval_2 = _trusted_reattach_approval(
            FIELDS_A, submission_id="github_issue:2", target_exhibition_id="ex-1",
            event_id=shared_event_id, candidate_ids=frozenset({"ex-1"}),
            registry_snapshot_hash=_registry_snapshot_hash(after_first),
        )
        mutate_2 = _build(
            submission_id="github_issue:2", approval=approval_2,
            registry_snapshot_hash=_registry_snapshot_hash(after_first),
        )
        with self.assertRaises(ReattachmentEvidenceReuseError):
            mutate_2(after_first)


class CrossPathReuseTests(unittest.TestCase):
    """Round 4 review: "global uniqueness across create AND reattach paths
    (including creation events)" -- an event id already consumed by a
    reattachment must never be reusable by a create, and vice versa."""

    def test_reattach_cannot_reuse_a_creates_creation_event_id(self):
        create_mutate = build_add_mutate_with_evidence(
            FIELDS_B,
            create_request_id="create-req-1",
            submission_id="github_issue:200",
            approval={
                "approved_by": "owner",
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "approval_action_kind": "issue_comment_confirmed_new",
                "payload_fingerprint": _fingerprint_fields(FIELDS_B),
                "event_id": "create-approval-evt-1",
                "performed_via_app": None,
                "decision": "approve",
                "policy_id": "owner_v1",
                "bound_submission_id": "github_issue:200",
                "bound_repo": REGISTRY_REPO,
                "bound_create_request_id": "create-req-1",
            },
            creation_event_id="shared-creation-event",
            creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )
        after_create = create_mutate([EXISTING_RECORD])

        reattach_mutate = _build(
            creation_event_id="shared-creation-event",
            registry_snapshot_hash=_registry_snapshot_hash(after_create),
        )
        with self.assertRaises(ReattachmentEvidenceReuseError):
            reattach_mutate(after_create)

    def test_reattach_cannot_reuse_a_creates_approval_event_id(self):
        create_mutate = build_add_mutate_with_evidence(
            FIELDS_B,
            create_request_id="create-req-2",
            submission_id="github_issue:201",
            approval={
                "approved_by": "owner",
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "approval_action_kind": "issue_comment_confirmed_new",
                "payload_fingerprint": _fingerprint_fields(FIELDS_B),
                "event_id": "shared-approval-event",
                "performed_via_app": None,
                "decision": "approve",
                "policy_id": "owner_v1",
                "bound_submission_id": "github_issue:201",
                "bound_repo": REGISTRY_REPO,
                "bound_create_request_id": "create-req-2",
            },
            creation_event_id="create-evt-unique",
            creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )
        after_create = create_mutate([EXISTING_RECORD])

        approval = _trusted_reattach_approval(
            FIELDS_A, event_id="shared-approval-event",
            candidate_ids=frozenset({"ex-1"}),
            registry_snapshot_hash=_registry_snapshot_hash(after_create),
        )
        reattach_mutate = _build(
            approval=approval,
            registry_snapshot_hash=_registry_snapshot_hash(after_create),
        )
        with self.assertRaises(ReattachmentEvidenceReuseError):
            reattach_mutate(after_create)

    def test_create_cannot_reuse_a_reattachments_creation_event_id(self):
        reattach_mutate = _build(creation_event_id="shared-creation-event-2")
        after_reattach = reattach_mutate([EXISTING_RECORD])

        create_mutate = build_add_mutate_with_evidence(
            FIELDS_B,
            create_request_id="create-req-3",
            submission_id="github_issue:300",
            approval={
                "approved_by": "owner",
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "approval_action_kind": "issue_comment_confirmed_new",
                "payload_fingerprint": _fingerprint_fields(FIELDS_B),
                "event_id": "create-approval-evt-2",
                "performed_via_app": None,
                "decision": "approve",
                "policy_id": "owner_v1",
                "bound_submission_id": "github_issue:300",
                "bound_repo": REGISTRY_REPO,
                "bound_create_request_id": "create-req-3",
            },
            creation_event_id="shared-creation-event-2",
            creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(ApprovalEventReuseError):
            create_mutate(after_reattach)

    def test_create_cannot_reuse_a_reattachments_approval_event_id(self):
        approval = _trusted_reattach_approval(FIELDS_A, event_id="shared-approval-event-2")
        reattach_mutate = _build(approval=approval)
        after_reattach = reattach_mutate([EXISTING_RECORD])

        create_mutate = build_add_mutate_with_evidence(
            FIELDS_B,
            create_request_id="create-req-4",
            submission_id="github_issue:301",
            approval={
                "approved_by": "owner",
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "approval_action_kind": "issue_comment_confirmed_new",
                "payload_fingerprint": _fingerprint_fields(FIELDS_B),
                "event_id": "shared-approval-event-2",
                "performed_via_app": None,
                "decision": "approve",
                "policy_id": "owner_v1",
                "bound_submission_id": "github_issue:301",
                "bound_repo": REGISTRY_REPO,
                "bound_create_request_id": "create-req-4",
            },
            creation_event_id="create-evt-unique-2",
            creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(ApprovalEventReuseError):
            create_mutate(after_reattach)

    def test_reattach_cannot_reuse_a_creates_submission_id(self):
        # Round 5 review: "...and cross-path submission reuse" -- a
        # submission_id already consumed by a CREATE must never also be
        # reattachable, even though it was never bound via
        # reattachment_evidence before.
        create_mutate = build_add_mutate_with_evidence(
            FIELDS_B,
            create_request_id="create-req-5",
            submission_id="github_issue:302",
            approval={
                "approved_by": "owner",
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "approval_action_kind": "issue_comment_confirmed_new",
                "payload_fingerprint": _fingerprint_fields(FIELDS_B),
                "event_id": "create-approval-evt-5",
                "performed_via_app": None,
                "decision": "approve",
                "policy_id": "owner_v1",
                "bound_submission_id": "github_issue:302",
                "bound_repo": REGISTRY_REPO,
                "bound_create_request_id": "create-req-5",
            },
            creation_event_id="create-evt-5",
            creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )
        after_create = create_mutate([EXISTING_RECORD])

        reattach_mutate = _build(
            submission_id="github_issue:302",
            registry_snapshot_hash=_registry_snapshot_hash(after_create),
            records=after_create,
        )
        with self.assertRaises(SubmissionBijectionConflictError):
            reattach_mutate(after_create)


class MalformedAndConflictingEvidenceTests(unittest.TestCase):
    """Round 4 review: "reattachment scan silently skips malformed entries
    and overwrites duplicate map keys; reject malformed/conflicting
    persisted evidence globally"."""

    def test_malformed_existing_reattachment_evidence_rejected(self):
        corrupt_record = dict(
            FIELDS_B, exhibition_id="ex-2",
            reattachment_evidence=[{"not": "a well-formed entry"}],
        )
        mutate = _build(records=[EXISTING_RECORD, corrupt_record])
        with self.assertRaises(MalformedReattachmentEvidenceError):
            mutate([EXISTING_RECORD, corrupt_record])

    def test_conflicting_existing_reattachment_evidence_rejected(self):
        conflicting_entry_1 = {
            "submission_id": "github_issue:1", "repo": REGISTRY_REPO,
            "creation_evidence": {"creation_event_id": "evt-x", "creation_action_kind": "k"},
            "approval_evidence": {"event_id": "appr-x"},
            "reattached_candidate_ids": ["ex-2"],
            "reattached_registry_snapshot_hash": "h",
        }
        conflicting_entry_2 = dict(conflicting_entry_1)
        existing_2 = dict(
            FIELDS_B, exhibition_id="ex-2", reattachment_evidence=[conflicting_entry_1],
        )
        existing_3 = dict(
            FIELDS_B, exhibition_id="ex-3", reattachment_evidence=[conflicting_entry_2],
        )
        # submission_id "github_issue:1" is bound to BOTH ex-2 and ex-3 in
        # the persisted registry already -- a pure scan-time conflict.
        mutate = _build(records=[EXISTING_RECORD, existing_2, existing_3])
        with self.assertRaises(ReattachmentEvidenceConflictError):
            mutate([EXISTING_RECORD, existing_2, existing_3])


class SelfApprovalSeparationTests(unittest.TestCase):
    def test_approval_action_kind_identical_to_creation_action_kind_rejected(self):
        with self.assertRaises(SelfApprovalActionError):
            _build(
                creation_action_kind="reattach_review_approval",
                approval=_trusted_reattach_approval(
                    FIELDS_A, action_kind="reattach_review_approval",
                ),
            )

    def test_approval_event_id_identical_to_creation_event_id_rejected(self):
        with self.assertRaises(SelfApprovalActionError):
            _build(
                creation_event_id="shared-id",
                approval=_trusted_reattach_approval(FIELDS_A, event_id="shared-id"),
            )


class UntrustedReattachmentApprovalTests(unittest.TestCase):
    def test_approval_bound_to_different_target_rejected(self):
        with self.assertRaises(UntrustedApprovalSourceError):
            _build(
                target_exhibition_id="ex-1",
                candidate_ids=frozenset({"ex-1"}),
                approval=_trusted_reattach_approval(FIELDS_A, target_exhibition_id="ex-2"),
            )

    def test_approval_carrying_a_create_request_id_rejected(self):
        approval = _trusted_reattach_approval(FIELDS_A)
        approval["bound_create_request_id"] = "req-1"
        with self.assertRaises(UntrustedApprovalSourceError):
            _build(approval=approval)

    def test_unauthenticated_reviewer_rejected(self):
        with self.assertRaises(UntrustedApprovalSourceError):
            _build(
                approval=_trusted_reattach_approval(FIELDS_A, approved_by="not-on-allowlist"),
            )

    def test_approval_missing_verified_candidate_ids_rejected(self):
        # Round 4 review: "bind approved candidate set ... to verified
        # event content, not caller arguments" -- an approval that merely
        # asserts a candidate set matching this call's own candidate_ids,
        # with verified_candidate_ids left unset/mismatched, must be
        # rejected, not accepted as self-consistent.
        approval = _trusted_reattach_approval(FIELDS_A, candidate_ids=frozenset({"ex-1"}))
        approval["verified_candidate_ids"] = frozenset({"ex-999"})
        with self.assertRaises(UntrustedApprovalSourceError):
            _build(approval=approval, candidate_ids=frozenset({"ex-1"}))

    def test_approval_missing_verified_registry_snapshot_hash_rejected(self):
        approval = _trusted_reattach_approval(FIELDS_A)
        approval["verified_registry_snapshot_hash"] = "some-other-hash"
        with self.assertRaises(UntrustedApprovalSourceError):
            _build(approval=approval)


class ConcurrentReattachmentTests(unittest.TestCase):
    """Round 4 review: "add real bare-git retry/concurrency tests for
    reattach and cross-path races" -- exercises
    scripts.exhibition_identity_dry_run_pipeline.
    run_dry_run_reattachment_submission_race() and
    run_dry_run_cross_path_event_reuse_race(), both against disposable
    bare-git scratch repositories (never a real remote), proving the
    fail-closed behavior holds under genuine fetch/retry concurrency, not
    just in-memory/single-process calls."""

    def test_same_submission_id_reattached_onto_two_targets_concurrently_is_rejected(self):
        target_first = str(uuid.uuid4())
        target_second = str(uuid.uuid4())
        candidate_ids = frozenset({target_first, target_second})
        seed_records = [
            dict(FIELDS_A, exhibition_id=target_first),
            dict(FIELDS_A, exhibition_id=target_second),
        ]
        registry_snapshot_hash = _registry_snapshot_hash(seed_records)
        approval_first = _trusted_reattach_approval(
            FIELDS_A, submission_id="github_issue:500", target_exhibition_id=target_first,
            event_id="race-approval-evt-first", candidate_ids=candidate_ids,
            registry_snapshot_hash=registry_snapshot_hash,
        )
        approval_second = _trusted_reattach_approval(
            FIELDS_A, submission_id="github_issue:500", target_exhibition_id=target_second,
            event_id="race-approval-evt-second", candidate_ids=candidate_ids,
            registry_snapshot_hash=registry_snapshot_hash,
        )
        with tempfile.TemporaryDirectory() as scratch_dir:
            result = run_dry_run_reattachment_submission_race(
                FIELDS_A, submission_id="github_issue:500",
                target_exhibition_id_first=target_first, target_exhibition_id_second=target_second,
                approval_first=approval_first, approval_second=approval_second,
                creation_event_id_first="race-creation-evt-first",
                creation_event_id_second="race-creation-evt-second",
                creation_action_kind="issue_comment_duplicate_flag",
                reviewer_allowlist=ALLOWLIST, candidate_ids=candidate_ids,
                registry_snapshot_hash=registry_snapshot_hash, scratch_dir=scratch_dir,
            )
        self.assertGreaterEqual(result["attempts_first"], 1)
        self.assertTrue(result["second_raised_reuse_conflict"])
        self.assertEqual(result["final_target_first_evidence_count"], 1)
        self.assertEqual(result["final_target_second_evidence_count"], 0)
        self.assertFalse(result["production_write"])

    def test_create_and_reattach_racing_on_the_same_creation_event_id_is_rejected(self):
        target = str(uuid.uuid4())
        candidate_ids = frozenset({target})
        registry_snapshot_hash = _registry_snapshot_hash([dict(FIELDS_A, exhibition_id=target)])
        approval_create = {
            "approved_by": "owner", "authenticated_actor": "owner",
            "authenticated_actor_type": "User",
            "approval_action_kind": "issue_comment_confirmed_new",
            "payload_fingerprint": _fingerprint_fields(FIELDS_B),
            "event_id": "race-create-approval-evt", "performed_via_app": None,
            "decision": "approve", "policy_id": "owner_v1",
            "bound_submission_id": "github_issue:600", "bound_repo": REGISTRY_REPO,
            "bound_create_request_id": "create-req-race",
        }
        approval_reattach = _trusted_reattach_approval(
            FIELDS_A, submission_id="github_issue:601", target_exhibition_id=target,
            event_id="race-reattach-approval-evt", candidate_ids=candidate_ids,
            registry_snapshot_hash=registry_snapshot_hash,
        )
        with tempfile.TemporaryDirectory() as scratch_dir:
            result = run_dry_run_cross_path_event_reuse_race(
                FIELDS_B, FIELDS_A, target_exhibition_id=target,
                create_request_id="create-req-race",
                submission_id_create="github_issue:600", submission_id_reattach="github_issue:601",
                approval_create=approval_create, approval_reattach=approval_reattach,
                shared_creation_event_id="shared-race-creation-event",
                creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
                candidate_ids=candidate_ids, registry_snapshot_hash=registry_snapshot_hash,
                scratch_dir=scratch_dir,
            )
        self.assertGreaterEqual(result["attempts_create"], 1)
        self.assertTrue(result["reattacher_raised_reuse_conflict"])
        self.assertEqual(result["final_count"], 2)
        self.assertEqual(result["final_target_evidence_count"], 0)
        self.assertFalse(result["production_write"])


class PrivateKeyPreservationSeparationTests(unittest.TestCase):
    def test_module_source_has_no_private_key_track_issue_number(self):
        import scripts.exhibition_identity_mechanism3_reattach as mod
        import inspect
        source = inspect.getsource(mod)
        self.assertNotIn("146", source)


if __name__ == "__main__":
    unittest.main()
