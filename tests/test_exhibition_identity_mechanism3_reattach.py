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
import unittest

from scripts.exhibition_identity_creation_evidence import (
    REGISTRY_REPO,
    SelfApprovalActionError,
    SubmissionNotRepoScopedError,
    UntrustedApprovalSourceError,
    _registry_snapshot_hash,
    detect_resemblance,
)
from scripts.exhibition_identity_lifecycle import _fingerprint_fields
from scripts.exhibition_identity_mechanism3_reattach import (
    ReattachmentEvidenceReuseError,
    ReattachmentTargetNotCandidateError,
    ReattachmentTargetNotFoundError,
    StaleReattachmentDecisionError,
    build_reattach_mutate,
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
    target_exhibition_id="ex-1",
):
    """Builds a well-formed, trusted reattachment approval record, mirroring
    tests/test_exhibition_identity_creation_evidence.py's `_trusted_approval`
    fixture but bound to a target_exhibition_id instead of a
    create_request_id (bound_create_request_id is always explicitly None --
    reattachment has no create_request_id of its own)."""
    if authenticated_actor is None:
        authenticated_actor = approved_by
    if fingerprint is None:
        fingerprint = _fingerprint_fields(fields)
    if event_id is None:
        event_id = f"approval-event-for-reattach-onto-{target_exhibition_id}"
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
    if approval is None:
        approval = _trusted_reattach_approval(
            fields, submission_id=submission_id, target_exhibition_id=target_exhibition_id,
        )
    if candidate_ids is None:
        candidate_ids = frozenset({target_exhibition_id})
    if registry_snapshot_hash is None:
        registry_snapshot_hash = _registry_snapshot_hash(
            records if records is not None else [EXISTING_RECORD]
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
        mutate_1 = _build(submission_id="github_issue:42")
        after_first = mutate_1([EXISTING_RECORD])
        mutate_2 = _build(submission_id="github_issue:99", records=after_first)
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
        mutate_2 = _build(registry_snapshot_hash="deliberately-stale")
        twice = mutate_2(once)
        target = next(r for r in twice if r["exhibition_id"] == "ex-1")
        self.assertEqual(len(target["reattachment_evidence"]), 1)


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
            event_id=shared_event_id,
        )
        mutate_1 = _build(
            submission_id="github_issue:1", approval=approval_1,
            records=[EXISTING_RECORD, existing_2],
        )
        after_first = mutate_1([EXISTING_RECORD, existing_2])
        approval_2 = _trusted_reattach_approval(
            FIELDS_B, submission_id="github_issue:2", target_exhibition_id="ex-2",
            event_id=shared_event_id,
        )
        mutate_2 = _build(
            FIELDS_B, submission_id="github_issue:2", target_exhibition_id="ex-2",
            approval=approval_2, candidate_ids=frozenset({"ex-2"}),
            registry_snapshot_hash=_registry_snapshot_hash(after_first),
        )
        with self.assertRaises(ReattachmentEvidenceReuseError):
            mutate_2(after_first)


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


class PrivateKeyPreservationSeparationTests(unittest.TestCase):
    def test_module_source_has_no_private_key_track_issue_number(self):
        import scripts.exhibition_identity_mechanism3_reattach as mod
        import inspect
        source = inspect.getsource(mod)
        self.assertNotIn("146", source)


if __name__ == "__main__":
    unittest.main()
