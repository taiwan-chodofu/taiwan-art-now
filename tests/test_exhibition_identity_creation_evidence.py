"""Scratch-only implementation + tests for
docs/exhibition-identity-idempotency-design-proposal.md's mechanism 2a
(durable creation evidence as the sole create gate) and mechanism 2b
(stripped-ID / resemblance detection, informational only) -- see
scripts/exhibition_identity_creation_evidence.py.

FENCED FROM PRODUCTION, same class as every other test file in this
pipeline: every scenario here runs against disposable bare-git scratch
repositories created under tempfile.TemporaryDirectory() and destroyed
afterward, or against bare in-memory record lists with no git/
transaction() involved at all for the pure-closure tests -- never the real
exhibition_identity_registry.json, never manual_exhibitions.json, never a
real remote. No production write, no route registration, no flag
activation, no old-cron change, no backfill.

This closes mechanism 2a/2b from proposal-only to scratch-implemented,
composing mechanism 1's existing, already-reviewed create path
(build_add_mutate()) rather than reimplementing idempotency -- see
scripts/exhibition_identity_creation_evidence.py's own module docstring.
Mechanism 3 (fail-closed handling for a record that lost its
exhibition_id) remains proposal-only, unimplemented -- see
KnownGapsUnchangedByThisLayerTests below.

REVIEW ROUND 2 (PR #157 HOLD): the TrustedApprovalEvidenceNegativeTests,
FreezeBeforeValidationTests, DuplicateResolutionStalenessTests,
MalformedRegistryEvidenceTests, and IssueReferenceCanonicalizationTests
classes below are new, added to exercise exactly the gaps that review
round named -- see scripts/exhibition_identity_creation_evidence.py's own
module docstring for the full list of what changed and why."""
import tempfile
import unittest
import uuid
from pathlib import Path

from scripts.exhibition_identity_creation_evidence import (
    ApprovalEventReuseError,
    ConfirmedDuplicateRequiresReattachError,
    ConflictingDuplicateResolutionEvidenceError,
    CreateReplayEvidenceMismatchError,
    CrossPathRegistryConflictError,
    DuplicateResolutionRequiredError,
    ForgedDuplicateResolutionEvidenceError,
    MalformedCreationEvidenceError,
    MalformedDuplicateResolutionEvidenceError,
    InvalidSubmissionIdError,
    REGISTRY_REPO,
    SelfApprovalActionError,
    StaleDuplicateResolutionError,
    StaleDuplicateResolutionEvidenceError,
    SubmissionBijectionConflictError,
    SubmissionEvidenceFingerprintMismatchError,
    SubmissionNotRepoScopedError,
    SUBMISSION_KIND_ALLOWLIST,
    UnverifiedEventRetrievalError,
    UntrustedApprovalSourceError,
    _registry_snapshot_hash,
    build_add_mutate_with_evidence,
    canonicalize_submission_id,
    detect_resemblance,
    ingest_verified_approval_event,
    ingest_verified_confirmed_new_approval_event,
    parse_submission_id,
    retrieve_verified_confirmed_new_decision,
    retrieve_verified_event,
    validate_trusted_approval,
)
from scripts.exhibition_identity_dry_run_pipeline import (
    run_dry_run_same_submission_concurrent_creation,
    run_dry_run_submission_bijection_race,
)
from scripts.exhibition_identity_editor import update_record
from scripts.exhibition_identity_lifecycle import _fingerprint_fields
from scripts.exhibition_identity_mechanism3_reattach import build_reattach_mutate

FIELDS_A = {
    "museum": "honggah", "title_zh": "測試展覽", "title_en": "Test Show",
    "dates": "2026.01.01 – 2026.02.01",
}
FIELDS_B = {
    "museum": "nhk", "title_zh": "另一個展覽", "title_en": "Another Show",
    "dates": "2026.03.01 – 2026.04.01",
}
ALLOWLIST = frozenset({"owner"})


def _trusted_approval(
    fields, *, approved_by="owner", authenticated_actor=None, actor_type="User",
    action_kind="pr_review_approval", fingerprint=None, event_id=None,
    performed_via_app=None, decision="approve", policy_id="owner_v1",
    submission_id="github_issue:1", repo=REGISTRY_REPO, create_request_id="req-1",
    duplicate_resolution=None,
):
    """Builds a well-formed, trusted approval record for `fields` unless a
    caller overrides a field to deliberately break one check at a time.
    submission_id/repo/create_request_id here are the BOUND values this
    approval claims to be valid for (bound_submission_id/bound_repo/
    bound_create_request_id) -- a caller whose actual
    build_add_mutate_with_evidence() call uses different values for any of
    these three must override the matching keyword here too, or the new
    binding check (PR #157's review) will reject it before reaching
    whatever behavior the test actually means to exercise.

    duplicate_resolution, when supplied, must be the exact same dict a
    caller is ALSO passing as build_add_mutate_with_evidence()'s own
    duplicate_resolution= argument -- round 5 review ("bind confirmed_new
    decision/candidates/snapshot to approval content") requires
    verified_duplicate_resolution/verified_candidate_ids/
    verified_registry_snapshot_hash to be present on the approval and to
    exactly match, mirroring
    scripts.exhibition_identity_mechanism3_reattach._trusted_reattach_approval()'s
    identical pattern for verified_candidate_ids/verified_registry_snapshot_hash.
    Any test whose create actually reaches the mint path with a
    confirmed_new duplicate_resolution must supply this; tests that expect
    to fail closed BEFORE that check runs (shape validation, staleness)
    deliberately omit it."""
    if authenticated_actor is None:
        authenticated_actor = approved_by
    if fingerprint is None:
        fingerprint = _fingerprint_fields(fields)
    if event_id is None:
        event_id = f"approval-event-for-{create_request_id}"
    approval = {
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
        "bound_create_request_id": create_request_id,
    }
    if duplicate_resolution is not None:
        approval["verified_duplicate_resolution"] = duplicate_resolution["resolution"]
        approval["verified_candidate_ids"] = duplicate_resolution["candidate_ids"]
        approval["verified_registry_snapshot_hash"] = duplicate_resolution["registry_snapshot_hash"]
    return approval


_EXAMPLE_REFERENCE_FOR_KIND = {"github_issue": "123", "review_tool": "abc"}


class SubmissionIdParsingTests(unittest.TestCase):
    def test_well_formed_ids_accepted_for_every_allowlisted_kind(self):
        for kind in SUBMISSION_KIND_ALLOWLIST:
            ref = _EXAMPLE_REFERENCE_FOR_KIND[kind]
            self.assertEqual(parse_submission_id(f"{kind}:{ref}"), (kind, ref))

    def test_reference_may_contain_colons(self):
        self.assertEqual(
            parse_submission_id("review_tool:7f:3a:2c"), ("review_tool", "7f:3a:2c"),
        )

    def test_rejects_non_string(self):
        for bad in (None, 42, ["github_issue:1"]):
            with self.assertRaises(InvalidSubmissionIdError):
                parse_submission_id(bad)

    def test_rejects_empty_or_whitespace_only(self):
        for bad in ("", "   "):
            with self.assertRaises(InvalidSubmissionIdError):
                parse_submission_id(bad)

    def test_rejects_missing_colon(self):
        with self.assertRaises(InvalidSubmissionIdError):
            parse_submission_id("github_issue151")

    def test_rejects_kind_not_in_closed_allowlist(self):
        with self.assertRaises(InvalidSubmissionIdError):
            parse_submission_id("some_future_tool:1")

    def test_rejects_empty_reference(self):
        with self.assertRaises(InvalidSubmissionIdError):
            parse_submission_id("github_issue:   ")


class IssueReferenceCanonicalizationTests(unittest.TestCase):
    """PR #157's review: "canonicalize issue references" -- two
    different-looking submission_ids for the exact same real github_issue
    must be recognized as identical, not merely as two well-formed-looking
    but distinct strings that could straddle the submission_id<->
    create_request_id bijection undetected."""

    def test_hash_prefixed_and_bare_digit_references_canonicalize_identically(self):
        self.assertEqual(parse_submission_id("github_issue:#151"), ("github_issue", "151"))
        self.assertEqual(parse_submission_id("github_issue:151"), ("github_issue", "151"))
        self.assertEqual(
            canonicalize_submission_id("github_issue:#151"),
            canonicalize_submission_id("github_issue:151"),
        )

    def test_non_numeric_github_issue_reference_rejected(self):
        for bad_reference in ("https://github.com/x/y/issues/151", "abc", "#"):
            with self.assertRaises(InvalidSubmissionIdError):
                parse_submission_id(f"github_issue:{bad_reference}")

    def test_review_tool_reference_is_not_canonicalized_or_restricted_to_digits(self):
        """Canonicalization is specific to kind="github_issue" -- other
        kinds' references stay opaque, unrestricted free text."""
        self.assertEqual(parse_submission_id("review_tool:not-numeric-at-all"),
                          ("review_tool", "not-numeric-at-all"))

    def test_hash_prefixed_submission_collapses_with_bare_digit_binding(self):
        """The actual bijection-relevant consequence: a second request using
        the "#"-prefixed spelling for the SAME issue as an already-bound
        bare-digit submission_id must resolve as a REPLAY of the same
        binding, not a fresh, independent submission_id."""
        first = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:151",
            approval=_trusted_approval(FIELDS_A, submission_id="github_issue:151"),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )([])
        second = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:#151",
            approval=_trusted_approval(FIELDS_A, submission_id="github_issue:#151"),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )(first)
        self.assertEqual(len(second), 1, "the two spellings must bind to the SAME record")
        self.assertEqual(second[0]["submission_id"], "github_issue:151", "stored in canonical form")

    def test_leading_zeros_canonicalize_to_the_same_bare_digits(self):
        """Round 3 review: canonicalization stripped a leading '#' but not
        leading zeros -- "007" and "7" previously canonicalized to two
        different-looking reference strings for the exact same real issue."""
        self.assertEqual(parse_submission_id("github_issue:007"), ("github_issue", "7"))
        self.assertEqual(parse_submission_id("github_issue:#007"), ("github_issue", "7"))
        self.assertEqual(
            canonicalize_submission_id("github_issue:007"),
            canonicalize_submission_id("github_issue:7"),
        )

    def test_leading_zero_submission_collapses_with_bare_digit_binding(self):
        """The actual bijection-relevant consequence, mirroring
        test_hash_prefixed_submission_collapses_with_bare_digit_binding:
        a second request spelled with leading zeros must resolve as a
        REPLAY of the same binding as an already-bound bare-digit
        submission_id for the same real issue, not a fresh, independent one."""
        first = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:7",
            approval=_trusted_approval(FIELDS_A, submission_id="github_issue:7"),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )([])
        second = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:007",
            approval=_trusted_approval(FIELDS_A, submission_id="github_issue:007"),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )(first)
        self.assertEqual(len(second), 1, "the two spellings must bind to the SAME record")
        self.assertEqual(second[0]["submission_id"], "github_issue:7", "stored in canonical form")

    def test_issue_number_zero_rejected(self):
        """GitHub issue numbers are always positive (1-based) -- a reference
        that canonicalizes to 0 is never a valid real issue."""
        for bad in ("0", "00", "#0", "#00"):
            with self.assertRaises(InvalidSubmissionIdError):
                parse_submission_id(f"github_issue:{bad}")


class TrustedApprovalValidationTests(unittest.TestCase):
    def test_well_formed_trusted_approval_passes(self):
        validate_trusted_approval(
            _trusted_approval(FIELDS_A), reviewer_allowlist=ALLOWLIST, fields=FIELDS_A,
            submission_id="github_issue:1", repo=REGISTRY_REPO, create_request_id="req-1",
        )  # must not raise

    def test_bot_actor_never_trusted_even_if_name_is_allowlisted(self):
        with self.assertRaises(UntrustedApprovalSourceError):
            validate_trusted_approval(
                _trusted_approval(FIELDS_A, actor_type="Bot"),
                reviewer_allowlist=ALLOWLIST, fields=FIELDS_A,
                submission_id="github_issue:1", repo=REGISTRY_REPO, create_request_id="req-1",
            )

    def test_self_reported_approver_must_match_authenticated_actor(self):
        """Guards against a free-text approved_by field no one actually
        verified -- the system's own authenticated-actor record for the
        approving action must corroborate it."""
        with self.assertRaises(UntrustedApprovalSourceError):
            validate_trusted_approval(
                _trusted_approval(FIELDS_A, approved_by="owner", authenticated_actor="impostor"),
                reviewer_allowlist=ALLOWLIST, fields=FIELDS_A,
                submission_id="github_issue:1", repo=REGISTRY_REPO, create_request_id="req-1",
            )

    def test_authenticated_actor_must_be_on_the_reviewer_allowlist(self):
        with self.assertRaises(UntrustedApprovalSourceError):
            validate_trusted_approval(
                _trusted_approval(FIELDS_A, approved_by="random_commenter"),
                reviewer_allowlist=ALLOWLIST, fields=FIELDS_A,
                submission_id="github_issue:1", repo=REGISTRY_REPO, create_request_id="req-1",
            )

    def test_missing_or_non_string_identity_fields_rejected(self):
        for field in ("approved_by", "authenticated_actor"):
            approval = _trusted_approval(FIELDS_A)
            approval[field] = None
            with self.assertRaises(UntrustedApprovalSourceError):
                validate_trusted_approval(
                    approval, reviewer_allowlist=ALLOWLIST, fields=FIELDS_A,
                    submission_id="github_issue:1", repo=REGISTRY_REPO, create_request_id="req-1",
                )

    def test_fingerprint_bound_to_exact_payload(self):
        """An approval fingerprinted against FIELDS_A must not validate
        against FIELDS_B -- the binding is to the exact payload, not the
        submission in the abstract."""
        approval = _trusted_approval(FIELDS_A)
        with self.assertRaises(SubmissionEvidenceFingerprintMismatchError):
            validate_trusted_approval(
                approval, reviewer_allowlist=ALLOWLIST, fields=FIELDS_B,
                submission_id="github_issue:1", repo=REGISTRY_REPO, create_request_id="req-1",
            )

    def test_even_one_changed_field_breaks_the_binding(self):
        changed = dict(FIELDS_A, title_en="Test Show (revised)")
        approval = _trusted_approval(FIELDS_A)  # fingerprinted against the ORIGINAL
        with self.assertRaises(SubmissionEvidenceFingerprintMismatchError):
            validate_trusted_approval(
                approval, reviewer_allowlist=ALLOWLIST, fields=changed,
                submission_id="github_issue:1", repo=REGISTRY_REPO, create_request_id="req-1",
            )

    def test_reviewer_allowlist_must_be_a_frozenset(self):
        """PR #157's review: "caller-supplied dict/allowlist/repo default
        are not authenticated provenance" -- a mutable set/list passed as
        reviewer_allowlist is rejected as not a trusted, frozen policy
        object, independent of whether its CONTENTS would otherwise pass."""
        for not_frozen in ({"owner"}, ["owner"], ("owner",)):
            with self.assertRaises(UntrustedApprovalSourceError):
                validate_trusted_approval(
                    _trusted_approval(FIELDS_A), reviewer_allowlist=not_frozen, fields=FIELDS_A,
                    submission_id="github_issue:1", repo=REGISTRY_REPO, create_request_id="req-1",
                )


class TrustedApprovalEvidenceNegativeTests(unittest.TestCase):
    """PR #157's review, the app-attribution / event-identity / explicit-
    decision / known-policy / exact-binding gaps -- each exercised
    individually against validate_trusted_approval() directly."""

    def _call(self, approval, **overrides):
        kwargs = dict(
            reviewer_allowlist=ALLOWLIST, fields=FIELDS_A,
            submission_id="github_issue:1", repo=REGISTRY_REPO, create_request_id="req-1",
        )
        kwargs.update(overrides)
        return validate_trusted_approval(approval, **kwargs)

    def test_performed_via_app_key_must_be_explicitly_present(self):
        approval = _trusted_approval(FIELDS_A)
        del approval["performed_via_app"]
        with self.assertRaises(UntrustedApprovalSourceError):
            self._call(approval)

    def test_performed_via_app_non_none_rejected(self):
        """GitHub reports authenticated_actor_type="User" even when a
        connector/app posted on that user's behalf -- actor type alone
        cannot distinguish a direct human action from an app-mediated one.
        An approval whose own performed_via_app fact names any app is
        rejected, regardless of actor_type="User"."""
        approval = _trusted_approval(FIELDS_A, performed_via_app={"slug": "some-review-connector"})
        with self.assertRaises(UntrustedApprovalSourceError):
            self._call(approval)

    def test_missing_event_id_rejected(self):
        approval = _trusted_approval(FIELDS_A)
        approval["event_id"] = ""
        with self.assertRaises(UntrustedApprovalSourceError):
            self._call(approval)

    def test_unrecognized_policy_id_rejected(self):
        approval = _trusted_approval(FIELDS_A, policy_id="some_future_policy")
        with self.assertRaises(UntrustedApprovalSourceError):
            self._call(approval)

    def test_decision_must_be_the_literal_approve(self):
        for bad_decision in (None, "", "APPROVE", "approved", "hold"):
            approval = _trusted_approval(FIELDS_A, decision=bad_decision)
            with self.assertRaises(UntrustedApprovalSourceError):
                self._call(approval)

    def test_approval_must_be_bound_to_this_exact_submission_id(self):
        approval = _trusted_approval(FIELDS_A, submission_id="github_issue:999")
        with self.assertRaises(UntrustedApprovalSourceError):
            self._call(approval, submission_id="github_issue:1")

    def test_approval_must_be_bound_to_this_exact_repo(self):
        approval = _trusted_approval(FIELDS_A)
        approval["bound_repo"] = "someone-else/other-repo"
        with self.assertRaises(UntrustedApprovalSourceError):
            self._call(approval)

    def test_approval_must_be_bound_to_this_exact_create_request_id(self):
        approval = _trusted_approval(FIELDS_A, create_request_id="req-999")
        with self.assertRaises(UntrustedApprovalSourceError):
            self._call(approval, create_request_id="req-1")


class ResemblanceDetectionTests(unittest.TestCase):
    """Pure function tests against toy in-memory fixtures only -- never
    reads or writes exhibition_identity_registry.json or
    manual_exhibitions.json, per design doc section 2b point 5."""

    def test_no_match_against_empty_registry(self):
        self.assertEqual(detect_resemblance(FIELDS_A, []), (None, frozenset()))

    def test_no_match_against_unrelated_record(self):
        self.assertEqual(
            detect_resemblance(FIELDS_A, [dict(FIELDS_B, exhibition_id="e1")]),
            (None, frozenset()),
        )

    def test_exact_legacy_key_match(self):
        label, candidate_ids = detect_resemblance(FIELDS_A, [dict(FIELDS_A, exhibition_id="e1")])
        self.assertEqual(label, "exact_match_candidate")
        self.assertEqual(candidate_ids, frozenset({"e1"}))

    def test_fuzzy_match_same_museum_similar_title_different_legacy_key(self):
        near_duplicate = dict(FIELDS_A, title_zh="測試展覽！", exhibition_id="e1")
        label, candidate_ids = detect_resemblance(FIELDS_A, [near_duplicate])
        self.assertEqual(label, "fuzzy_match_candidate")
        self.assertEqual(candidate_ids, frozenset({"e1"}))

    def test_similar_title_at_a_different_museum_is_not_flagged(self):
        """Fuzzy match requires the SAME museum -- a similarly-titled show
        at a different venue is not resemblance, it's coincidence."""
        other_venue = dict(FIELDS_A, museum="some_other_museum", exhibition_id="e1")
        self.assertEqual(detect_resemblance(FIELDS_A, [other_venue]), (None, frozenset()))

    def test_detection_runs_even_when_row_already_has_a_submission_id(self):
        """Design doc section 2b point 1: detection runs for EVERY row,
        including one that already carries a verified submission_id --
        detect_resemblance() itself has no submission_id concept at all,
        so this is really a statement that the gate (tested below in
        CreationEvidenceGateTests) must call it unconditionally, not skip
        it just because evidence happens to already be valid."""
        existing = dict(FIELDS_A, exhibition_id="e1", submission_id="github_issue:1")
        label, candidate_ids = detect_resemblance(FIELDS_A, [existing])
        self.assertEqual(label, "exact_match_candidate")
        self.assertEqual(candidate_ids, frozenset({"e1"}))


class CreationEvidenceGateTests(unittest.TestCase):
    """Exercises build_add_mutate_with_evidence()'s returned mutate(records)
    closure directly against in-memory record lists -- no git, no
    transaction(), no filesystem. This is deliberately a different test
    style from the concurrent-race scenarios below (which must go through
    attempt_with_retry() against real scratch git repos to prove anything
    about concurrency): the closure itself is pure given a records
    snapshot, so these tests exercise its single-attempt decision logic
    directly, the same way PR #138's pure-mutate-closure tests do."""

    def test_fresh_submission_mints_and_stamps_submission_id(self):
        captured = {}
        mutate = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, captured=captured,
        )
        records = mutate([])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["submission_id"], "github_issue:1")
        self.assertEqual(records[0]["create_request_id"], "req-1")
        self.assertIs(captured["record"], records[0])

    def test_approval_evidence_persisted_on_the_minted_record(self):
        """PR #157's review: "persist approval evidence or immutable
        reference" -- the full approval evidence, not merely
        submission_id/repo, must be durably stamped on the minted record."""
        captured = {}
        approval = _trusted_approval(FIELDS_A, event_id="evt-xyz")
        mutate = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=approval,
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST, captured=captured,
        )
        records = mutate([])
        evidence = records[0]["approval_evidence"]
        self.assertEqual(evidence["event_id"], "evt-xyz")
        self.assertEqual(evidence["authenticated_actor"], "owner")
        self.assertEqual(evidence["decision"], "approve")
        self.assertEqual(evidence["policy_id"], "owner_v1")
        self.assertIsNone(evidence["performed_via_app"])

    def test_replay_of_same_submission_and_request_is_idempotent(self):
        captured1 = {}
        first = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, captured=captured1,
        )([])
        captured2 = {}
        second = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, captured=captured2,
        )(first)
        self.assertEqual(len(second), 1, "replay must not mint a second record")
        self.assertEqual(captured2["record"]["exhibition_id"], captured1["record"]["exhibition_id"])

    def test_bijection_conflict_same_submission_id_different_request(self):
        seeded = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )([])
        conflicting = build_add_mutate_with_evidence(
            FIELDS_B, create_request_id="req-2", creation_event_id="event-create-2",
            submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_B, create_request_id="req-2"),
            creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(SubmissionBijectionConflictError):
            conflicting(seeded)
        # Zero identity action: the registry is untouched by the rejected attempt.
        self.assertEqual(len(seeded), 1)

    def test_bijection_conflict_same_request_different_submission_id(self):
        """The mirrored case (design doc section 2a point 6's last bullet):
        a different submission_id presented for a create_request_id that
        already has a different, bound submission_id."""
        seeded = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )([])
        conflicting = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:999",
            approval=_trusted_approval(FIELDS_A, submission_id="github_issue:999"),
            creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(SubmissionBijectionConflictError):
            conflicting(seeded)
        self.assertEqual(len(seeded), 1)

    def test_whole_registry_bijection_scan_catches_an_unrelated_violation(self):
        """Mirrors _scan_for_orphaned_idempotency_fields()'s own discipline:
        a conflicting binding living under keys unrelated to the CURRENT
        request must still be caught, not only a conflict against this
        request's own submission_id/create_request_id."""
        corrupt_registry = [
            dict(FIELDS_A, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_A),
                 submission_id="github_issue:1", repo=REGISTRY_REPO),
            dict(FIELDS_B, exhibition_id="e2", create_request_id="req-Y",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 submission_id="github_issue:1", repo=REGISTRY_REPO),
        ]
        third_fields = {"museum": "clab", "title_zh": "third show", "title_en": "third", "dates": "x"}
        unrelated_request = build_add_mutate_with_evidence(
            third_fields,
            create_request_id="req-Z", creation_event_id="event-create-Z",
            submission_id="review_tool:zzz",
            approval=_trusted_approval(third_fields, submission_id="review_tool:zzz", create_request_id="req-Z"),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(SubmissionBijectionConflictError):
            unrelated_request(corrupt_registry)

    def test_detection_flags_require_explicit_resolution(self):
        duplicate_fields = dict(FIELDS_A)
        seeded = [dict(FIELDS_A, exhibition_id="e1")]
        gate = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(duplicate_fields), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(DuplicateResolutionRequiredError):
            gate(seeded)
        self.assertEqual(len(seeded), 1, "zero identity action taken while unresolved")

    def test_confirmed_new_proceeds_despite_detection_flag(self):
        duplicate_fields = dict(FIELDS_A)
        seeded = [dict(FIELDS_A, exhibition_id="e1")]
        resolution = {
            "resolution": "confirmed_new",
            "candidate_ids": frozenset({"e1"}),
            "registry_snapshot_hash": _registry_snapshot_hash(seeded),
        }
        gate = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(duplicate_fields, duplicate_resolution=resolution),
            creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, duplicate_resolution=resolution,
        )
        result = gate(seeded)
        self.assertEqual(len(result), 2)

    def test_actually_duplicate_fails_closed_with_zero_identity_action(self):
        duplicate_fields = dict(FIELDS_A)
        seeded = [dict(FIELDS_A, exhibition_id="e1")]
        resolution = {
            "resolution": "actually_duplicate",
            "candidate_ids": frozenset({"e1"}),
            "registry_snapshot_hash": _registry_snapshot_hash(seeded),
        }
        gate = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(duplicate_fields), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, duplicate_resolution=resolution,
        )
        with self.assertRaises(ConfirmedDuplicateRequiresReattachError):
            gate(seeded)
        self.assertEqual(len(seeded), 1, "must not mint a second identity for existing content")

    def test_actually_duplicate_blocks_mint_even_when_fresh_detection_finds_nothing(self):
        """The exact bug PR #157's review caught: the prior revision only
        ever consulted duplicate_resolution's actually_duplicate branch
        when detect_resemblance() currently found a match -- so a reviewer's
        explicit "this is a duplicate" call would be silently bypassed the
        moment live detection no longer agreed (resembling row deleted,
        heuristic missed it, or a stale/forged resolution). This must still
        raise and must still mint nothing, even against an EMPTY registry
        where fresh detection trivially finds no candidates at all."""
        fresh_fields = dict(FIELDS_A, title_zh="totally unrelated to anything in the registry")
        seeded = []
        resolution = {
            "resolution": "actually_duplicate",
            "candidate_ids": frozenset({"some-other-record-id"}),
            "registry_snapshot_hash": _registry_snapshot_hash(seeded),
        }
        gate = build_add_mutate_with_evidence(
            fresh_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(fresh_fields),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            duplicate_resolution=resolution,
        )
        with self.assertRaises(ConfirmedDuplicateRequiresReattachError):
            gate(seeded)
        self.assertEqual(len(seeded), 0)

    def test_replay_never_re_triggers_detection(self):
        """A replay of an already-bound submission_id must stay idempotent
        even if detect_resemblance() would flag the row on a fresh look --
        a replay never re-asks the reviewer a question already answered
        for this exact submission."""
        duplicate_fields = dict(FIELDS_A)
        first_seed = [dict(FIELDS_A, exhibition_id="e1")]
        resolution = {
            "resolution": "confirmed_new",
            "candidate_ids": frozenset({"e1"}),
            "registry_snapshot_hash": _registry_snapshot_hash(first_seed),
        }
        approval = _trusted_approval(duplicate_fields, duplicate_resolution=resolution)
        first = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=approval, creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, duplicate_resolution=resolution,
        )(first_seed)
        # Replay with NO duplicate_resolution this time -- must not raise,
        # even though detect_resemblance(duplicate_fields, first) would
        # still find an exact match against the pre-existing "e1" record.
        second = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=approval, creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )(first)
        self.assertEqual(len(second), len(first))

    def test_replay_with_mutated_approval_evidence_rejected(self):
        """Round 5 review: "Create replay still lacks exact persisted
        evidence comparison unlike reattach" -- a replay whose
        approval_evidence content differs from what was actually persisted
        the first time must raise, not be silently accepted as a no-op just
        because build_add_mutate()'s own mechanism-1 fingerprint check still
        matches."""
        first = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A, event_id="evt-first"),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )([])
        second = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A, event_id="evt-second"),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(CreateReplayEvidenceMismatchError):
            second(first)

    def test_replay_with_mutated_duplicate_resolution_evidence_rejected(self):
        """A replay that resupplies duplicate_resolution must match exactly
        what was persisted the first time -- resupplying a DIFFERENT
        decision is a mismatch, not merely "omitted", so it must still
        raise even though omitting it entirely stays a no-op (see
        test_replay_never_re_triggers_detection)."""
        duplicate_fields = dict(FIELDS_A)
        first_seed = [dict(FIELDS_A, exhibition_id="e1")]
        resolution_a = {
            "resolution": "confirmed_new",
            "candidate_ids": frozenset({"e1"}),
            "registry_snapshot_hash": _registry_snapshot_hash(first_seed),
        }
        approval = _trusted_approval(duplicate_fields, duplicate_resolution=resolution_a)
        first = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=approval,
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            duplicate_resolution=resolution_a,
        )(first_seed)
        resolution_b = dict(resolution_a, registry_snapshot_hash="deliberately-different-hash")
        second = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=approval,
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            duplicate_resolution=resolution_b,
        )
        with self.assertRaises(CreateReplayEvidenceMismatchError):
            second(first)

    def test_self_approval_action_kind_rejected_before_any_registry_read(self):
        with self.assertRaises(SelfApprovalActionError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
                submission_id="github_issue:1",
                approval=_trusted_approval(FIELDS_A, action_kind="issue_opened", event_id="approval-distinct-event"),
                creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            )

    def test_self_approval_rejected_when_event_ids_identical_despite_different_action_kind_strings(self):
        """PR #157's review, the actual fix: two different, arbitrary
        action-kind strings do not themselves prove two distinct approval
        EVENTS. Here action_kind strings legitimately differ (would have
        passed the old, kind-string-only check) but approval.event_id is
        identical to creation_event_id -- this must still be rejected,
        because event_id equality is the authoritative signal."""
        with self.assertRaises(SelfApprovalActionError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", creation_event_id="same-event-id",
                submission_id="github_issue:1",
                approval=_trusted_approval(FIELDS_A, action_kind="pr_review_approval", event_id="same-event-id"),
                creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            )

    def test_untrusted_approval_rejected_before_any_registry_read(self):
        """Request-shape validation (submission_id, approval trust, act-
        based separation) happens at build_add_mutate_with_evidence() call
        time -- before the returned closure ever runs -- exactly mirroring
        build_add_mutate()'s own create_request_id/authorize_create checks."""
        with self.assertRaises(UntrustedApprovalSourceError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
                submission_id="github_issue:1",
                approval=_trusted_approval(FIELDS_A, actor_type="Bot"),
                creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            )

    def test_invalid_submission_id_rejected_before_any_registry_read(self):
        with self.assertRaises(InvalidSubmissionIdError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
                submission_id="not_a_real_kind:1",
                approval=_trusted_approval(FIELDS_A),
                creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            )

    def test_invalid_duplicate_resolution_value_rejected(self):
        with self.assertRaises(ValueError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
                submission_id="github_issue:1",
                approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
                reviewer_allowlist=ALLOWLIST, duplicate_resolution="yes_please",
            )


class DuplicateResolutionShapeAndStalenessTests(unittest.TestCase):
    """PR #157's review: "bind duplicate resolution to exact candidate IDs
    and registry snapshot; invalidate stale approvals on concurrent
    candidate changes"."""

    def _resolution(self, **overrides):
        base = {
            "resolution": "confirmed_new",
            "candidate_ids": frozenset({"e1"}),
            "registry_snapshot_hash": "x" * 64,
        }
        base.update(overrides)
        return base

    def test_missing_candidate_ids_rejected(self):
        with self.assertRaises(ValueError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
                submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
                creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
                duplicate_resolution=self._resolution(candidate_ids=None),
            )

    def test_empty_candidate_ids_rejected(self):
        with self.assertRaises(ValueError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
                submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
                creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
                duplicate_resolution=self._resolution(candidate_ids=frozenset()),
            )

    def test_missing_registry_snapshot_hash_rejected(self):
        with self.assertRaises(ValueError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
                submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
                creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
                duplicate_resolution=self._resolution(registry_snapshot_hash=""),
            )

    def test_stale_candidate_ids_mismatch_fails_closed(self):
        """The reviewer's confirmed_new decision names a candidate_ids set
        that does not match what fresh detection actually finds against the
        records snapshot being written -- e.g. a second resembling row
        appeared concurrently that the reviewer never saw."""
        duplicate_fields = dict(FIELDS_A)
        seeded = [dict(FIELDS_A, exhibition_id="e1"), dict(FIELDS_A, exhibition_id="e2")]
        resolution = {
            "resolution": "confirmed_new",
            "candidate_ids": frozenset({"e1"}),  # stale: misses "e2"
            "registry_snapshot_hash": _registry_snapshot_hash(seeded),
        }
        gate = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(duplicate_fields),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            duplicate_resolution=resolution,
        )
        with self.assertRaises(StaleDuplicateResolutionError):
            gate(seeded)
        self.assertEqual(len(seeded), 2, "zero identity action taken for a stale decision")

    def test_stale_registry_snapshot_hash_mismatch_fails_closed(self):
        """Same candidate_ids as fresh detection would find, but the
        registry_snapshot_hash itself no longer matches -- some OTHER part
        of the registry moved since the reviewer decided, even though the
        specific candidates under review did not."""
        duplicate_fields = dict(FIELDS_A)
        seeded = [dict(FIELDS_A, exhibition_id="e1")]
        resolution = {
            "resolution": "confirmed_new",
            "candidate_ids": frozenset({"e1"}),
            "registry_snapshot_hash": "0" * 64,  # deliberately wrong
        }
        gate = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(duplicate_fields),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            duplicate_resolution=resolution,
        )
        with self.assertRaises(StaleDuplicateResolutionError):
            gate(seeded)
        self.assertEqual(len(seeded), 1)


class ConfirmedNewVerifiedBindingTests(unittest.TestCase):
    """Round 5 review: "bind confirmed_new decision/candidates/snapshot to
    approval content" -- a confirmed_new duplicate_resolution's
    candidate_ids/registry_snapshot_hash must come from independently
    verified approval content (approval.verified_candidate_ids/
    verified_registry_snapshot_hash/verified_duplicate_resolution), not
    merely be asserted consistently between duplicate_resolution and a bare
    approval dict with no independent retrieval behind it. Mirrors
    scripts.exhibition_identity_mechanism3_reattach's identical
    verified_candidate_ids/verified_registry_snapshot_hash requirement for
    reattachment approvals (round 4 review)."""

    def test_missing_verified_fields_on_approval_rejected(self):
        duplicate_fields = dict(FIELDS_A)
        seeded = [dict(FIELDS_A, exhibition_id="e1")]
        resolution = {
            "resolution": "confirmed_new",
            "candidate_ids": frozenset({"e1"}),
            "registry_snapshot_hash": _registry_snapshot_hash(seeded),
        }
        gate = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            # Deliberately NOT threading duplicate_resolution through
            # _trusted_approval() -- the approval carries no verified_*
            # fields at all, exactly a bare caller assertion.
            approval=_trusted_approval(duplicate_fields),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            duplicate_resolution=resolution,
        )
        with self.assertRaises(UntrustedApprovalSourceError):
            gate(seeded)
        self.assertEqual(len(seeded), 1, "zero identity action taken for an unverified decision")

    def test_verified_candidate_ids_mismatch_rejected(self):
        duplicate_fields = dict(FIELDS_A)
        seeded = [dict(FIELDS_A, exhibition_id="e1")]
        resolution = {
            "resolution": "confirmed_new",
            "candidate_ids": frozenset({"e1"}),
            "registry_snapshot_hash": _registry_snapshot_hash(seeded),
        }
        approval = _trusted_approval(duplicate_fields, duplicate_resolution=resolution)
        # Tamper with the approval's verified_candidate_ids AFTER building
        # it from the real resolution -- simulates an approval verified for
        # a DIFFERENT candidate set than the one this request's
        # duplicate_resolution actually claims.
        approval["verified_candidate_ids"] = frozenset({"some-other-id"})
        gate = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=approval,
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            duplicate_resolution=resolution,
        )
        with self.assertRaises(UntrustedApprovalSourceError):
            gate(seeded)
        self.assertEqual(len(seeded), 1)

    def test_verified_registry_snapshot_hash_mismatch_rejected(self):
        duplicate_fields = dict(FIELDS_A)
        seeded = [dict(FIELDS_A, exhibition_id="e1")]
        resolution = {
            "resolution": "confirmed_new",
            "candidate_ids": frozenset({"e1"}),
            "registry_snapshot_hash": _registry_snapshot_hash(seeded),
        }
        approval = _trusted_approval(duplicate_fields, duplicate_resolution=resolution)
        approval["verified_registry_snapshot_hash"] = "deliberately-wrong-hash"
        gate = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=approval,
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            duplicate_resolution=resolution,
        )
        with self.assertRaises(UntrustedApprovalSourceError):
            gate(seeded)
        self.assertEqual(len(seeded), 1)

    def test_retrieve_verified_confirmed_new_decision_returns_the_expected_facts(self):
        source = {
            "evt-1": {
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "performed_via_app": None,
                "approved_duplicate_resolution": "confirmed_new",
                "approved_candidate_ids": frozenset({"e1"}),
                "approved_registry_snapshot_hash": "x" * 64,
            },
        }
        self.assertEqual(
            retrieve_verified_confirmed_new_decision("evt-1", source=source),
            {
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "performed_via_app": None,
                "approved_duplicate_resolution": "confirmed_new",
                "approved_candidate_ids": frozenset({"e1"}),
                "approved_registry_snapshot_hash": "x" * 64,
            },
        )

    def test_retrieve_verified_confirmed_new_decision_rejects_non_confirmed_new(self):
        source = {
            "evt-1": {
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "performed_via_app": None,
                "approved_duplicate_resolution": "actually_duplicate",
                "approved_candidate_ids": frozenset({"e1"}),
                "approved_registry_snapshot_hash": "x" * 64,
            },
        }
        with self.assertRaises(UnverifiedEventRetrievalError):
            retrieve_verified_confirmed_new_decision("evt-1", source=source)

    def test_retrieve_verified_confirmed_new_decision_rejects_empty_candidate_ids(self):
        source = {
            "evt-1": {
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "performed_via_app": None,
                "approved_duplicate_resolution": "confirmed_new",
                "approved_candidate_ids": frozenset(),
                "approved_registry_snapshot_hash": "x" * 64,
            },
        }
        with self.assertRaises(UnverifiedEventRetrievalError):
            retrieve_verified_confirmed_new_decision("evt-1", source=source)

    def test_ingest_verified_confirmed_new_approval_event_produces_a_valid_approval_dict(self):
        duplicate_fields = dict(FIELDS_A)
        seeded = [dict(FIELDS_A, exhibition_id="e1")]
        resolution = {
            "resolution": "confirmed_new",
            "candidate_ids": frozenset({"e1"}),
            "registry_snapshot_hash": _registry_snapshot_hash(seeded),
        }
        source = {
            "evt-1": {
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "performed_via_app": None,
                "approved_duplicate_resolution": "confirmed_new",
                "approved_candidate_ids": resolution["candidate_ids"],
                "approved_registry_snapshot_hash": resolution["registry_snapshot_hash"],
            },
        }
        approval = ingest_verified_confirmed_new_approval_event(
            "evt-1", source=source, approved_by="owner",
            approval_action_kind="pr_review_approval", decision="approve",
            policy_id="owner_v1", bound_submission_id="github_issue:1",
            bound_repo=REGISTRY_REPO, bound_create_request_id="req-1", fields=duplicate_fields,
        )
        # Accepted end-to-end by the exact same gate real callers use --
        # proves this is a genuinely compatible `approval` dict, not merely
        # shaped similarly by inspection.
        records = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=approval,
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            duplicate_resolution=resolution,
        )(seeded)
        self.assertEqual(len(records), 2)


class FreezeBeforeValidationTests(unittest.TestCase):
    """PR #157's review: "freeze fields before validation and closure to
    prevent post-validation mutation"."""

    def test_mutating_the_original_fields_dict_after_the_call_has_no_effect(self):
        original_fields = dict(FIELDS_A)
        captured = {}
        mutate = build_add_mutate_with_evidence(
            original_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(original_fields),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST, captured=captured,
        )
        # Mutate the caller's own dict AFTER the call, BEFORE the closure runs.
        original_fields["title_en"] = "mutated after validation, before closure"
        records = mutate([])
        self.assertEqual(records[0]["title_en"], FIELDS_A["title_en"],
                          "the closure must use the frozen copy taken at call time, "
                          "not the caller's mutable original")

    def test_mutating_the_original_approval_dict_after_the_call_has_no_effect(self):
        approval = _trusted_approval(FIELDS_A)
        mutate = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=approval,
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        approval["event_id"] = "tampered-after-validation"
        records = mutate([])
        self.assertNotEqual(records[0]["approval_evidence"]["event_id"], "tampered-after-validation")


class MalformedRegistryEvidenceTests(unittest.TestCase):
    """PR #157's review: "validate orphan/null/malformed submission/repo
    fields globally" -- a single corrupt/hand-edited record's own
    submission_id or repo field, independent of any duplicated-VALUE
    bijection conflict, must be caught by a whole-registry scan."""

    def test_malformed_submission_id_on_an_existing_record_is_rejected(self):
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 submission_id="not_a_real_kind:1", repo=REGISTRY_REPO),
        ]
        gate = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(SubmissionBijectionConflictError):
            gate(corrupt_registry)

    def test_missing_repo_on_an_existing_record_with_a_submission_id_is_rejected(self):
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 submission_id="github_issue:2"),  # no repo key at all
        ]
        gate = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(SubmissionNotRepoScopedError):
            gate(corrupt_registry)

    def test_mismatched_repo_on_an_existing_record_with_a_submission_id_is_rejected(self):
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 submission_id="github_issue:2", repo="someone-else/other-repo"),
        ]
        gate = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(SubmissionNotRepoScopedError):
            gate(corrupt_registry)


class RepoScopingTests(unittest.TestCase):
    """Repo-scoping is validated as its own explicit fact, independent of
    submission_id's own "<kind>:<reference>" shape -- a reference that
    parses fine on its own must still be rejected if it is not evidence
    for THIS registry's repo."""

    def test_default_repo_matches_this_registry_and_is_stamped_on_the_record(self):
        records = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )([])
        self.assertEqual(records[0]["repo"], REGISTRY_REPO)

    def test_evidence_from_a_different_repo_is_rejected(self):
        with self.assertRaises(SubmissionNotRepoScopedError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
                submission_id="github_issue:1",
                approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
                reviewer_allowlist=ALLOWLIST, repo="someone-else/other-repo",
            )

    def test_rejected_before_any_registry_read_same_as_other_request_shape_checks(self):
        """A mismatched repo must be caught before the returned mutate()
        closure is even built -- build_add_mutate_with_evidence() itself
        must raise, not merely the closure it would have returned."""
        with self.assertRaises(SubmissionNotRepoScopedError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
                submission_id="github_issue:1",
                approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
                reviewer_allowlist=ALLOWLIST, repo="",
            )


_FAKE_EXHIBITION_ID = str(uuid.uuid4())


class SubmissionIdImmutabilityTests(unittest.TestCase):
    """Uses a real UUIDv4 for exhibition_id throughout -- update_record()
    checks valid_id(identity) BEFORE reaching the immutability checks
    under test, so a placeholder string like "e1" would make these tests
    pass for the wrong reason (an "invalid identity" ValueError, not an
    immutability-violation ValueError) regardless of whether submission_id
    protection is implemented at all."""

    def test_update_record_rejects_edits_touching_submission_id(self):
        original = dict(FIELDS_A, exhibition_id=_FAKE_EXHIBITION_ID, create_request_id="req-1",
                         create_request_fingerprint="x" * 64, submission_id="github_issue:1")
        with self.assertRaises(ValueError):
            update_record(original, {"submission_id": "github_issue:2"})

    def test_update_record_rejects_removal_attempt_shaped_as_a_set(self):
        """Mirrors the existing create_request_id/create_request_fingerprint
        protection: there is no special-case that allows setting the SAME
        value back, because update_record() has no way to distinguish that
        from a targeted overwrite -- the field must simply never appear in
        a `changes` payload at all."""
        original = dict(FIELDS_A, exhibition_id=_FAKE_EXHIBITION_ID, create_request_id="req-1",
                         create_request_fingerprint="x" * 64, submission_id="github_issue:1")
        with self.assertRaises(ValueError):
            update_record(original, {"submission_id": "github_issue:1"})

    def test_ordinary_fields_still_editable(self):
        original = dict(FIELDS_A, exhibition_id=_FAKE_EXHIBITION_ID, create_request_id="req-1",
                         create_request_fingerprint="x" * 64, submission_id="github_issue:1")
        updated = update_record(original, {"title_en": "Renamed Show"})
        self.assertEqual(updated["title_en"], "Renamed Show")
        self.assertEqual(updated["submission_id"], "github_issue:1")


class ConcurrentEvidenceGateTests(unittest.TestCase):
    """Git-backed scenarios proving the evidence gate composes correctly
    with real concurrent retries through attempt_with_retry(), not merely
    with a single in-memory snapshot. Same discipline as every other
    concurrent scenario in this pipeline: disposable bare-git scratch
    repos under tempfile.TemporaryDirectory(), verified against a FRESH
    clone made after both racing calls complete, not either racer's own
    working tree."""

    def test_same_submission_concurrent_creation_collapses_to_one_record(self):
        with tempfile.TemporaryDirectory() as scratch_dir:
            result = run_dry_run_same_submission_concurrent_creation(
                FIELDS_A, create_request_id="req-concurrent-1",
                creation_event_id="event-create-concurrent-1",
                submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A, create_request_id="req-concurrent-1"),
                creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
                scratch_dir=scratch_dir,
            )
        self.assertEqual(result["final_count"], 1)
        self.assertEqual(result["exhibition_id_first"], result["exhibition_id_second"])
        self.assertEqual(result["final_submission_ids"], ["github_issue:1"])
        self.assertFalse(result["production_write"])

    def test_submission_bijection_conflict_survives_real_concurrency(self):
        """The stricter, genuinely-concurrent counterpart to
        CreationEvidenceGateTests' sequential bijection-conflict tests
        above: two DIFFERENT create requests race, through real push-
        rejection-and-retry, to claim the SAME submission_id. The first to
        land must win; the second must fail closed with
        SubmissionBijectionConflictError once it re-fetches and sees the
        already-landed binding -- not silently mint a second record, and
        not silently overwrite the binding."""
        with tempfile.TemporaryDirectory() as scratch_dir:
            result = run_dry_run_submission_bijection_race(
                FIELDS_A, FIELDS_B,
                create_request_id_first="req-concurrent-first",
                create_request_id_second="req-concurrent-second",
                creation_event_id_first="event-create-concurrent-first",
                creation_event_id_second="event-create-concurrent-second",
                submission_id="github_issue:1",
                approval_first=_trusted_approval(FIELDS_A, create_request_id="req-concurrent-first"),
                approval_second=_trusted_approval(FIELDS_B, create_request_id="req-concurrent-second"),
                creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
                scratch_dir=scratch_dir,
            )
        self.assertTrue(result["second_raised_bijection_conflict"])
        self.assertEqual(result["final_count"], 1, "zero identity action taken for the rejected conflict")
        self.assertEqual(result["final_ids"], [result["exhibition_id_first"]])
        self.assertIsNone(result["second_captured_record"], "the rejected caller must never observe a minted record")
        self.assertFalse(result["production_write"])


class KnownGapsUnchangedByThisLayerTests(unittest.TestCase):
    """Characterization tests documenting what this increment deliberately
    does NOT solve -- mirrors the pattern already established by
    tests/test_exhibition_identity_create_idempotency.py's own
    KnownGapsUnchangedByThisLayerTests and
    AdditionalGapAndSafetyTests_KNOWN_GAP tests."""

    def test_legacy_mechanism_1_only_record_cannot_acquire_evidence_after_the_fact(self):
        """A record already minted by mechanism 1's build_add_mutate()
        directly (no submission_id at all, e.g. created before this
        increment existed, or by a caller that bypasses this module
        entirely) cannot later have evidence retroactively attached by
        reusing its create_request_id through the evidence gate -- this
        module refuses outright rather than silently backfilling evidence
        onto a pre-existing record. See
        build_add_mutate_with_evidence()'s own "KNOWN GAP" docstring
        section for why: deciding whether that should ever be allowed is
        its own separate, future, owner-reviewed decision.

        duplicate_resolution="confirmed_new" (bound to the pre-existing
        record's own exhibition_id and the seeded registry's snapshot hash)
        is supplied here only to get PAST mechanism 2b's detection
        (identical content against the legacy row would otherwise raise
        DuplicateResolutionRequiredError first, which is a true and correct
        result in its own right, just not the one this test characterizes)
        -- it is what exposes the KNOWN GAP underneath: even once detection
        is satisfied, the inner mechanism-1 delegate resolves this
        create_request_id via its own fingerprint-matching replay (no mint,
        since content is identical), and this module has no submission_id
        bound to that record to validate against, so it refuses outright
        rather than treating the absence as "nothing to check"."""
        from scripts.exhibition_identity_lifecycle import build_add_mutate
        legacy_only = build_add_mutate(
            FIELDS_A, create_request_id="legacy-req-1", authorize_create=True,
        )([])
        self.assertNotIn("submission_id", legacy_only[0])
        legacy_id = legacy_only[0]["exhibition_id"]

        resolution = {
            "resolution": "confirmed_new",
            "candidate_ids": frozenset({legacy_id}),
            "registry_snapshot_hash": _registry_snapshot_hash(legacy_only),
        }
        gate = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="legacy-req-1", creation_event_id="event-create-legacy-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(
                FIELDS_A, create_request_id="legacy-req-1", duplicate_resolution=resolution,
            ),
            creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, duplicate_resolution=resolution,
        )
        with self.assertRaises(SubmissionBijectionConflictError):
            gate(legacy_only)
        self.assertEqual(len(legacy_only), 1, "must not silently attach evidence to the pre-existing record")

    def test_mechanism_3_stripped_id_remains_entirely_unimplemented(self):
        """This module has no concept of "a row whose exhibition_id was
        stripped" at all -- a row presented with no prior exhibition_id,
        content matching an existing record, and otherwise-valid 2a
        evidence is handled purely as mechanism 2b's resemblance
        detection (requiring an explicit confirmed_new/actually_duplicate
        choice), not as mechanism 3's separate pending_review resolver
        (scripts/exhibition_identity_migration.py:resolve_legacy()).
        Confirms this increment does not implement or substitute for
        mechanism 3, same as the design doc's own "remain PROPOSAL ONLY"
        status line states."""
        import scripts.exhibition_identity_creation_evidence as module
        self.assertFalse(hasattr(module, "resolve_legacy"))
        self.assertFalse(hasattr(module, "pending_review"))


class StaleConfirmedNewWhenResemblanceDisappearsTests(unittest.TestCase):
    """Round 3 review: the staleness checks were previously nested entirely
    inside `if label is not None:`, so a confirmed_new decision bound to a
    past candidate_ids/registry_snapshot_hash was never re-validated at all
    the moment live detection stopped finding ANY resemblance -- "check
    stale confirmed_new even when current resemblance disappears"."""

    def test_stale_confirmed_new_rejected_when_the_resembling_row_is_deleted(self):
        """The reviewer looked at a registry containing a resembling row
        ("e1") and recorded confirmed_new bound to candidate_ids={"e1"} and
        that exact snapshot. By the time the mutation actually runs, "e1"
        is gone -- live detect_resemblance() now finds NOTHING (label is
        None). The decision's own binding no longer matches current state
        either way (candidate_ids: {"e1"} vs frozenset(); snapshot_hash:
        stale), and must still fail closed, not be silently treated as "no
        resemblance now, so the old decision doesn't matter"."""
        duplicate_fields = dict(FIELDS_A)
        snapshot_with_resembling_row = [dict(FIELDS_A, exhibition_id="e1")]
        resolution = {
            "resolution": "confirmed_new",
            "candidate_ids": frozenset({"e1"}),
            "registry_snapshot_hash": _registry_snapshot_hash(snapshot_with_resembling_row),
        }
        # "e1" has since been removed from the registry (e.g. concurrently
        # deleted) -- the actual snapshot the mutation runs against.
        snapshot_without_resembling_row = []
        gate = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(duplicate_fields),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            duplicate_resolution=resolution,
        )
        with self.assertRaises(StaleDuplicateResolutionError):
            gate(snapshot_without_resembling_row)
        self.assertEqual(len(snapshot_without_resembling_row), 0,
                          "zero identity action taken for a stale decision")

    def test_confirmed_new_with_no_resemblance_and_no_resolution_still_proceeds(self):
        """Sanity check that the fix above did not become overly strict:
        when there never was any resemblance (label is None from the
        start) and the caller correctly passes duplicate_resolution=None
        (not defensively supplying a stale/irrelevant resolution object),
        create must still proceed normally."""
        fresh_fields = dict(FIELDS_B)
        records = build_add_mutate_with_evidence(
            fresh_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(fresh_fields),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            duplicate_resolution=None,
        )([])
        self.assertEqual(len(records), 1)


class ApprovalEventReuseTests(unittest.TestCase):
    """Round 3 review: "prevent event reuse across requests" -- neither
    creation_event_id nor approval.event_id may be bound, anywhere in the
    registry, to more than one create_request_id. SelfApprovalActionError
    alone only ever compares the TWO events within a single request to
    each other; it has no way to notice the same event being replayed
    against an entirely different, unrelated request."""

    def test_creation_event_id_reuse_across_different_requests_rejected(self):
        seeded = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="shared-creation-event",
            submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )([])
        reusing = build_add_mutate_with_evidence(
            FIELDS_B, create_request_id="req-2", creation_event_id="shared-creation-event",
            submission_id="github_issue:2",
            approval=_trusted_approval(FIELDS_B, submission_id="github_issue:2", create_request_id="req-2"),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(ApprovalEventReuseError):
            reusing(seeded)
        self.assertEqual(len(seeded), 1, "zero identity action taken for a reused event")

    def test_approval_event_id_reuse_across_different_requests_rejected(self):
        seeded = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A, event_id="shared-approval-event"),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )([])
        reusing = build_add_mutate_with_evidence(
            FIELDS_B, create_request_id="req-2", creation_event_id="event-create-2",
            submission_id="github_issue:2",
            approval=_trusted_approval(
                FIELDS_B, submission_id="github_issue:2", create_request_id="req-2",
                event_id="shared-approval-event",
            ),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(ApprovalEventReuseError):
            reusing(seeded)
        self.assertEqual(len(seeded), 1, "zero identity action taken for a reused event")

    def test_replay_of_the_same_request_does_not_trip_the_reuse_check(self):
        """A genuine replay (same submission_id + create_request_id) binds
        its own already-registered events to itself -- this must not be
        mistaken for "reuse against a different request"."""
        first = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A, event_id="evt-1"),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )([])
        second = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A, event_id="evt-1"),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )(first)
        self.assertEqual(len(second), 1)

    def test_creation_event_id_already_consumed_by_a_reattachment_cannot_be_reused_by_a_create(self):
        """Round 4 review: "global uniqueness across create AND reattach
        paths (including creation events)" -- a PRIOR reattachment
        (scripts.exhibition_identity_mechanism3_reattach.build_reattach_mutate)
        consumes creation_event_id/approval.event_id too; a later create
        must never be able to silently reuse either one just because they
        were never bound to a create_request_id before."""
        existing = dict(FIELDS_A, exhibition_id="ex-1")
        reattach = build_reattach_mutate(
            FIELDS_A, target_exhibition_id="ex-1", submission_id="github_issue:50",
            approval={
                "approved_by": "owner", "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "approval_action_kind": "reattach_review_approval",
                "payload_fingerprint": _fingerprint_fields(FIELDS_A),
                "event_id": "reattach-approval-evt",
                "performed_via_app": None, "decision": "approve", "policy_id": "owner_v1",
                "bound_submission_id": "github_issue:50", "bound_repo": REGISTRY_REPO,
                "bound_create_request_id": None, "bound_target_exhibition_id": "ex-1",
                "verified_candidate_ids": frozenset({"ex-1"}),
                "verified_registry_snapshot_hash": _registry_snapshot_hash([existing]),
            },
            creation_event_id="shared-creation-event-x", creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, candidate_ids=frozenset({"ex-1"}),
            registry_snapshot_hash=_registry_snapshot_hash([existing]),
        )
        after_reattach = reattach([existing])

        reusing = build_add_mutate_with_evidence(
            FIELDS_B, create_request_id="req-after-reattach", creation_event_id="shared-creation-event-x",
            submission_id="github_issue:99",
            approval=_trusted_approval(
                FIELDS_B, submission_id="github_issue:99", create_request_id="req-after-reattach",
            ),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(ApprovalEventReuseError):
            reusing(after_reattach)

    def test_approval_event_id_already_consumed_by_a_reattachment_cannot_be_reused_by_a_create(self):
        existing = dict(FIELDS_A, exhibition_id="ex-1")
        reattach = build_reattach_mutate(
            FIELDS_A, target_exhibition_id="ex-1", submission_id="github_issue:51",
            approval={
                "approved_by": "owner", "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "approval_action_kind": "reattach_review_approval",
                "payload_fingerprint": _fingerprint_fields(FIELDS_A),
                "event_id": "shared-approval-event-y",
                "performed_via_app": None, "decision": "approve", "policy_id": "owner_v1",
                "bound_submission_id": "github_issue:51", "bound_repo": REGISTRY_REPO,
                "bound_create_request_id": None, "bound_target_exhibition_id": "ex-1",
                "verified_candidate_ids": frozenset({"ex-1"}),
                "verified_registry_snapshot_hash": _registry_snapshot_hash([existing]),
            },
            creation_event_id="create-evt-unique-y", creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, candidate_ids=frozenset({"ex-1"}),
            registry_snapshot_hash=_registry_snapshot_hash([existing]),
        )
        after_reattach = reattach([existing])

        reusing = build_add_mutate_with_evidence(
            FIELDS_B, create_request_id="req-after-reattach-2", creation_event_id="create-evt-unique-z",
            submission_id="github_issue:100",
            approval=_trusted_approval(
                FIELDS_B, submission_id="github_issue:100", create_request_id="req-after-reattach-2",
                event_id="shared-approval-event-y",
            ),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(ApprovalEventReuseError):
            reusing(after_reattach)

    def test_event_id_used_as_creation_event_cannot_be_reused_as_approval_event_by_another_create(self):
        """Round 5 review: "role-specific maps still permit creation event
        reused as approval event or vice versa" -- an event_id already
        bound as ONE request's creation_event_id must never also be usable
        as a DIFFERENT request's approval.event_id, even though the two
        role-specific maps of the pre-round-5 code never compared against
        each other."""
        seeded = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="cross-role-shared-id",
            submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )([])
        reusing = build_add_mutate_with_evidence(
            FIELDS_B, create_request_id="req-2", creation_event_id="event-create-2",
            submission_id="github_issue:2",
            approval=_trusted_approval(
                FIELDS_B, submission_id="github_issue:2", create_request_id="req-2",
                event_id="cross-role-shared-id",
            ),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(ApprovalEventReuseError):
            reusing(seeded)
        self.assertEqual(len(seeded), 1, "zero identity action taken for a cross-role reused event")


class CrossPathSubmissionReuseTests(unittest.TestCase):
    """Round 5 review: "...and cross-path submission reuse" -- a
    submission_id already consumed by one path (create or reattach) must
    never also be usable to drive the OTHER path, in either direction."""

    def test_submission_id_already_consumed_by_a_reattachment_cannot_be_used_by_a_create(self):
        existing = dict(FIELDS_A, exhibition_id="ex-1")
        reattach = build_reattach_mutate(
            FIELDS_A, target_exhibition_id="ex-1", submission_id="github_issue:60",
            approval={
                "approved_by": "owner", "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "approval_action_kind": "reattach_review_approval",
                "payload_fingerprint": _fingerprint_fields(FIELDS_A),
                "event_id": "reattach-approval-evt-60",
                "performed_via_app": None, "decision": "approve", "policy_id": "owner_v1",
                "bound_submission_id": "github_issue:60", "bound_repo": REGISTRY_REPO,
                "bound_create_request_id": None, "bound_target_exhibition_id": "ex-1",
                "verified_candidate_ids": frozenset({"ex-1"}),
                "verified_registry_snapshot_hash": _registry_snapshot_hash([existing]),
            },
            creation_event_id="create-evt-60", creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, candidate_ids=frozenset({"ex-1"}),
            registry_snapshot_hash=_registry_snapshot_hash([existing]),
        )
        after_reattach = reattach([existing])

        reusing = build_add_mutate_with_evidence(
            FIELDS_B, create_request_id="req-after-reattach-60", creation_event_id="create-evt-after-60",
            submission_id="github_issue:60",
            approval=_trusted_approval(
                FIELDS_B, submission_id="github_issue:60", create_request_id="req-after-reattach-60",
            ),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(SubmissionBijectionConflictError):
            reusing(after_reattach)


class CrossPathRegistryConflictTests(unittest.TestCase):
    """Round 5 final-check review: "reject already-persisted cross-path
    event/submission conflicts globally" -- a conflict that already exists
    purely between two pre-existing records (one create-path, one
    reattach-path) must be rejected even when the CURRENT call's own ids
    never touch either of them. Every scenario here hand-constructs the
    conflicting pair directly into the `records` list (no legitimate
    writer call can itself produce this state -- see
    MalformedRegistryEvidenceTests above for the identical,
    established pattern for a different kind of pre-existing corruption)."""

    def test_event_id_shared_between_a_preexisting_create_and_a_preexisting_reattach_is_rejected(self):
        create_side_record = dict(
            FIELDS_A, exhibition_id="e-create-1", create_request_id="req-create-1",
            create_request_fingerprint=_fingerprint_fields(FIELDS_A),
            submission_id="github_issue:100", repo=REGISTRY_REPO,
            creation_evidence={"creation_event_id": "create-evt-100", "creation_action_kind": "issue_opened"},
            approval_evidence={"event_id": "shared-evt-collision"},
        )
        reattach_side_record = dict(
            FIELDS_B, exhibition_id="e-reattach-1",
            reattachment_evidence=[{
                "submission_id": "github_issue:200", "repo": REGISTRY_REPO,
                "creation_evidence": {"creation_event_id": "shared-evt-collision"},
                "approval_evidence": {"event_id": "reattach-approval-evt-200"},
            }],
        )
        unrelated_gate = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-unrelated", creation_event_id="create-evt-unrelated",
            submission_id="github_issue:999",
            approval=_trusted_approval(
                FIELDS_A, submission_id="github_issue:999", create_request_id="req-unrelated",
            ),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(CrossPathRegistryConflictError):
            unrelated_gate([create_side_record, reattach_side_record])

    def test_same_conflict_is_also_rejected_from_the_reattach_entry_point(self):
        create_side_record = dict(
            FIELDS_A, exhibition_id="e-create-2", create_request_id="req-create-2",
            create_request_fingerprint=_fingerprint_fields(FIELDS_A),
            submission_id="github_issue:101", repo=REGISTRY_REPO,
            creation_evidence={"creation_event_id": "create-evt-101", "creation_action_kind": "issue_opened"},
            approval_evidence={"event_id": "shared-evt-collision-2"},
        )
        reattach_side_record = dict(
            FIELDS_B, exhibition_id="e-reattach-2",
            reattachment_evidence=[{
                "submission_id": "github_issue:201", "repo": REGISTRY_REPO,
                "creation_evidence": {"creation_event_id": "shared-evt-collision-2"},
                "approval_evidence": {"event_id": "reattach-approval-evt-201"},
            }],
        )
        unrelated_reattach = build_reattach_mutate(
            FIELDS_A, target_exhibition_id="e-reattach-2", submission_id="github_issue:999",
            approval={
                "approved_by": "owner", "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "approval_action_kind": "reattach_review_approval",
                "payload_fingerprint": _fingerprint_fields(FIELDS_A),
                "event_id": "reattach-approval-evt-unrelated",
                "performed_via_app": None, "decision": "approve", "policy_id": "owner_v1",
                "bound_submission_id": "github_issue:999", "bound_repo": REGISTRY_REPO,
                "bound_create_request_id": None, "bound_target_exhibition_id": "e-reattach-2",
                "verified_candidate_ids": frozenset({"e-reattach-2"}),
                "verified_registry_snapshot_hash": _registry_snapshot_hash(
                    [create_side_record, reattach_side_record]
                ),
            },
            creation_event_id="create-evt-unrelated", creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, candidate_ids=frozenset({"e-reattach-2"}),
            registry_snapshot_hash=_registry_snapshot_hash([create_side_record, reattach_side_record]),
        )
        with self.assertRaises(CrossPathRegistryConflictError):
            unrelated_reattach([create_side_record, reattach_side_record])

    def test_submission_id_shared_between_a_preexisting_create_and_a_preexisting_reattach_is_rejected(self):
        create_side_record = dict(
            FIELDS_A, exhibition_id="e-create-3", create_request_id="req-create-3",
            create_request_fingerprint=_fingerprint_fields(FIELDS_A),
            submission_id="github_issue:300", repo=REGISTRY_REPO,
            creation_evidence={"creation_event_id": "create-evt-300", "creation_action_kind": "issue_opened"},
            approval_evidence={"event_id": "approval-evt-300"},
        )
        reattach_side_record = dict(
            FIELDS_B, exhibition_id="e-reattach-3",
            reattachment_evidence=[{
                # same submission_id as the create record above -- event ids
                # are deliberately all distinct, isolating the submission-only
                # branch of the global check from the event-id branch.
                "submission_id": "github_issue:300", "repo": REGISTRY_REPO,
                "creation_evidence": {"creation_event_id": "create-evt-301"},
                "approval_evidence": {"event_id": "reattach-approval-evt-301"},
            }],
        )
        unrelated_gate = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-unrelated-3", creation_event_id="create-evt-unrelated-3",
            submission_id="github_issue:998",
            approval=_trusted_approval(
                FIELDS_A, submission_id="github_issue:998", create_request_id="req-unrelated-3",
            ),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(CrossPathRegistryConflictError):
            unrelated_gate([create_side_record, reattach_side_record])


class MalformedCreationEvidenceShapeTests(unittest.TestCase):
    """Round 5 final-check review: "validate remaining persisted evidence
    fields" -- _scan_for_approval_event_id_reuse() previously let a
    malformed-but-present creation_event_id/approval.event_id on an
    EXISTING record silently pass through as if it were well-formed,
    unlike scan_reattachment_events()'s equivalent reattach-side check."""

    def test_non_string_approval_event_id_on_an_existing_record_is_rejected(self):
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 creation_evidence={"creation_event_id": "evt-ok"},
                 approval_evidence={"event_id": 12345}),
        ]
        gate = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(MalformedCreationEvidenceError):
            gate(corrupt_registry)

    def test_empty_string_creation_event_id_on_an_existing_record_is_rejected(self):
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 creation_evidence={"creation_event_id": ""},
                 approval_evidence={"event_id": "evt-ok"}),
        ]
        gate = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(MalformedCreationEvidenceError):
            gate(corrupt_registry)

    def test_non_dict_approval_evidence_on_an_existing_record_is_rejected(self):
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 creation_evidence={"creation_event_id": "evt-ok"},
                 approval_evidence="not-a-dict"),
        ]
        gate = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(MalformedCreationEvidenceError):
            gate(corrupt_registry)


class MalformedDuplicateResolutionEvidenceShapeTests(unittest.TestCase):
    """Closes the gap tracked on MalformedDuplicateResolutionEvidenceError:
    duplicate_resolution_evidence shape was previously validated only for
    THIS call's own about-to-be-written value (request-shape only), never
    for an EXISTING, possibly hand-edited/corrupted record elsewhere in the
    registry -- unlike creation_evidence/approval_evidence (see
    MalformedCreationEvidenceShapeTests) and reattachment evidence (see
    scripts.exhibition_identity_reattachment_scan.scan_reattachment_events())."""

    def _gate(self):
        return build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )

    def test_non_dict_duplicate_resolution_evidence_on_an_existing_record_is_rejected(self):
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 duplicate_resolution_evidence="not-a-dict"),
        ]
        with self.assertRaises(MalformedDuplicateResolutionEvidenceError):
            self._gate()(corrupt_registry)

    def test_invalid_resolution_value_on_an_existing_record_is_rejected(self):
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 duplicate_resolution_evidence={
                     "resolution": "maybe",
                     "candidate_ids": ["e0"],
                     "registry_snapshot_hash": "deadbeef",
                 }),
        ]
        with self.assertRaises(MalformedDuplicateResolutionEvidenceError):
            self._gate()(corrupt_registry)

    def test_empty_candidate_ids_on_an_existing_record_is_rejected(self):
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 duplicate_resolution_evidence={
                     "resolution": "confirmed_new",
                     "candidate_ids": [],
                     "registry_snapshot_hash": "deadbeef",
                 }),
        ]
        with self.assertRaises(MalformedDuplicateResolutionEvidenceError):
            self._gate()(corrupt_registry)

    def test_non_list_candidate_ids_on_an_existing_record_is_rejected(self):
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 duplicate_resolution_evidence={
                     "resolution": "confirmed_new",
                     "candidate_ids": frozenset({"e0"}),
                     "registry_snapshot_hash": "deadbeef",
                 }),
        ]
        with self.assertRaises(MalformedDuplicateResolutionEvidenceError):
            self._gate()(corrupt_registry)

    def test_non_string_candidate_id_element_on_an_existing_record_is_rejected(self):
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 duplicate_resolution_evidence={
                     "resolution": "confirmed_new",
                     "candidate_ids": [12345],
                     "registry_snapshot_hash": "deadbeef",
                 }),
        ]
        with self.assertRaises(MalformedDuplicateResolutionEvidenceError):
            self._gate()(corrupt_registry)

    def test_empty_registry_snapshot_hash_on_an_existing_record_is_rejected(self):
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 duplicate_resolution_evidence={
                     "resolution": "confirmed_new",
                     "candidate_ids": ["e0"],
                     "registry_snapshot_hash": "   ",
                 }),
        ]
        with self.assertRaises(MalformedDuplicateResolutionEvidenceError):
            self._gate()(corrupt_registry)

    def test_non_string_registry_snapshot_hash_on_an_existing_record_is_rejected(self):
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 duplicate_resolution_evidence={
                     "resolution": "confirmed_new",
                     "candidate_ids": ["e0"],
                     "registry_snapshot_hash": None,
                 }),
        ]
        with self.assertRaises(MalformedDuplicateResolutionEvidenceError):
            self._gate()(corrupt_registry)

    def test_well_formed_existing_duplicate_resolution_evidence_is_accepted(self):
        """Negative control: a well-formed AND historically-authentic
        existing record's duplicate_resolution_evidence must never itself
        trigger this scan -- only an actually-malformed shape, or (round 6)
        evidence that does not authenticate against this registry's own
        real history, is rejected. candidate_ids/registry_snapshot_hash
        below are the REAL values build_add_mutate_with_evidence() itself
        would have computed and verified at the moment "e1" was minted
        (records[:1], i.e. the state consisting of just "e0") -- not a
        placeholder like the old "deadbeef", which round 6 correctly now
        rejects as forged (see DuplicateResolutionEvidenceHistoricalAuthenticationTests)."""
        e0 = dict(FIELDS_B, exhibition_id="e0", create_request_id="req-W",
                  create_request_fingerprint=_fingerprint_fields(FIELDS_B))
        prior_records = [e0]
        healthy_registry = [
            e0,
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 duplicate_resolution_evidence={
                     "resolution": "confirmed_new",
                     "candidate_ids": ["e0"],
                     "registry_snapshot_hash": _registry_snapshot_hash(prior_records),
                 }),
        ]
        records = self._gate()(healthy_registry)
        self.assertEqual(len(records), 3)


class DuplicateResolutionEvidenceHistoricalAuthenticationTests(unittest.TestCase):
    """Round 6 (owner-directed adversarial fix): the owner's independent
    review fed a fabricated candidate_ids entry and a nonsense
    registry_snapshot_hash into the shape-only scan and it passed with no
    exception. These tests prove the exact original exploit now fails,
    plus the three distinct failure classes
    (Forged/Stale/Conflicting)DuplicateResolutionEvidenceError the fix
    introduces, each checked independently of the others."""

    def _gate(self):
        return build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )

    def test_original_exploit_candidate_ids_and_hash_now_fails(self):
        """The EXACT case the owner's adversarial probe used against round
        5: a candidate_ids entry ('e0') that never existed anywhere in the
        registry, and a nonsense registry_snapshot_hash ('deadbeef') that
        is not the real digest of any state this registry ever actually
        held. Round 5 accepted this silently; round 6 must reject it."""
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 duplicate_resolution_evidence={
                     "resolution": "confirmed_new",
                     "candidate_ids": ["e0"],
                     "registry_snapshot_hash": "deadbeef",
                 }),
        ]
        with self.assertRaises(ForgedDuplicateResolutionEvidenceError):
            self._gate()(corrupt_registry)

    def test_forged_candidate_id_that_never_existed_anywhere_is_rejected(self):
        """candidate_ids names an exhibition_id that never appears anywhere
        in the registry, at any position -- membership check must fail
        even though registry_snapshot_hash alone happens to be a real
        digest of SOME real prior state (the empty registry)."""
        corrupt_registry = [
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 duplicate_resolution_evidence={
                     "resolution": "confirmed_new",
                     "candidate_ids": ["ghost-exhibition-never-existed"],
                     "registry_snapshot_hash": _registry_snapshot_hash([]),
                 }),
        ]
        with self.assertRaises(ForgedDuplicateResolutionEvidenceError):
            self._gate()(corrupt_registry)

    def test_forged_hash_with_real_candidate_id_is_rejected(self):
        """candidate_ids correctly names a real, genuinely-prior exhibition
        ('e0'), but registry_snapshot_hash is fabricated rather than the
        real digest of records[:index] -- digest check alone must still
        catch this even though membership passes."""
        e0 = dict(FIELDS_B, exhibition_id="e0", create_request_id="req-W",
                  create_request_fingerprint=_fingerprint_fields(FIELDS_B))
        corrupt_registry = [
            e0,
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 duplicate_resolution_evidence={
                     "resolution": "confirmed_new",
                     "candidate_ids": ["e0"],
                     "registry_snapshot_hash": "not-the-real-digest",
                 }),
        ]
        with self.assertRaises(ForgedDuplicateResolutionEvidenceError):
            self._gate()(corrupt_registry)

    def test_authentic_payload_attached_to_the_wrong_record_is_stale(self):
        """candidate_ids/registry_snapshot_hash are a GENUINE historical
        payload -- they authenticate records[:1] (the state right before
        e1) -- but they are persisted on e2, not e1. The payload is real
        evidence of a real past moment; it just does not authenticate the
        record it is attached to."""
        e0 = dict(FIELDS_B, exhibition_id="e0", create_request_id="req-W",
                  create_request_fingerprint=_fingerprint_fields(FIELDS_B))
        e1 = dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                  create_request_fingerprint=_fingerprint_fields(FIELDS_B))
        genuine_payload_for_e1_position = {
            "resolution": "confirmed_new",
            "candidate_ids": ["e0"],
            "registry_snapshot_hash": _registry_snapshot_hash([e0]),
        }
        corrupt_registry = [
            e0,
            e1,
            dict(FIELDS_B, exhibition_id="e2", create_request_id="req-Y",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 duplicate_resolution_evidence=genuine_payload_for_e1_position),
        ]
        with self.assertRaises(StaleDuplicateResolutionEvidenceError):
            self._gate()(corrupt_registry)

    def test_identical_payload_on_two_different_records_is_conflicting(self):
        """The exact same (candidate_ids, registry_snapshot_hash) payload
        persisted on two different records' exhibition_id -- a single real
        historical snapshot can only ever have authenticated one record's
        append, never two, regardless of whether either individually would
        otherwise authenticate against its own position."""
        e0 = dict(FIELDS_B, exhibition_id="e0", create_request_id="req-W",
                  create_request_fingerprint=_fingerprint_fields(FIELDS_B))
        shared_payload = {
            "resolution": "confirmed_new",
            "candidate_ids": ["e0"],
            "registry_snapshot_hash": _registry_snapshot_hash([e0]),
        }
        corrupt_registry = [
            e0,
            dict(FIELDS_B, exhibition_id="e1", create_request_id="req-X",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 duplicate_resolution_evidence=shared_payload),
            dict(FIELDS_B, exhibition_id="e2", create_request_id="req-Y",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B),
                 duplicate_resolution_evidence=dict(shared_payload)),
        ]
        with self.assertRaises(ConflictingDuplicateResolutionEvidenceError):
            self._gate()(corrupt_registry)

    def test_real_mint_time_evidence_authenticates_and_is_accepted(self):
        """End-to-end positive control: a confirmed_new resolution actually
        verified and persisted by build_add_mutate_with_evidence() itself
        (not hand-constructed) must authenticate cleanly against this
        scan -- round 6 must not reject genuine evidence this gate itself
        produced."""
        seeded = [dict(FIELDS_A, exhibition_id="e0", create_request_id="req-seed",
                       create_request_fingerprint=_fingerprint_fields(FIELDS_A))]
        duplicate_fields = dict(FIELDS_A)
        resolution = {
            "resolution": "confirmed_new",
            "candidate_ids": frozenset({"e0"}),
            "registry_snapshot_hash": _registry_snapshot_hash(seeded),
        }
        mutate = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:2",
            approval=_trusted_approval(
                duplicate_fields, duplicate_resolution=resolution,
                submission_id="github_issue:2", create_request_id="req-1",
            ),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            duplicate_resolution=resolution,
        )
        records = mutate(seeded)
        self.assertEqual(len(records), 2)
        # Re-running the scan (via a second, unrelated gate call) over the
        # resulting registry must not raise -- the real evidence authenticates.
        second_gate = build_add_mutate_with_evidence(
            dict(FIELDS_B), create_request_id="req-2", creation_event_id="event-create-2",
            submission_id="github_issue:3",
            approval=_trusted_approval(
                dict(FIELDS_B), submission_id="github_issue:3", create_request_id="req-2",
            ),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        final_records = second_gate(records)
        self.assertEqual(len(final_records), 3)


class CreationAndDuplicateResolutionEvidencePersistedTests(unittest.TestCase):
    """Round 3 review: "persist creation event ... and duplicate decision/
    candidate IDs/snapshot in immutable evidence" -- previously only
    approval_evidence was stamped onto the minted record."""

    def test_creation_evidence_persisted_on_the_minted_record(self):
        captured = {}
        mutate = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-xyz",
            submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST, captured=captured,
        )
        records = mutate([])
        evidence = records[0]["creation_evidence"]
        self.assertEqual(evidence["creation_event_id"], "event-create-xyz")
        self.assertEqual(evidence["creation_action_kind"], "issue_opened")

    def test_duplicate_resolution_evidence_persisted_when_consulted(self):
        duplicate_fields = dict(FIELDS_A)
        seeded = [dict(FIELDS_A, exhibition_id="e1")]
        resolution = {
            "resolution": "confirmed_new",
            "candidate_ids": frozenset({"e1"}),
            "registry_snapshot_hash": _registry_snapshot_hash(seeded),
        }
        captured = {}
        mutate = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1",
            approval=_trusted_approval(duplicate_fields, duplicate_resolution=resolution),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            duplicate_resolution=resolution, captured=captured,
        )
        records = mutate(seeded)
        minted = [r for r in records if r.get("exhibition_id") != "e1"][0]
        evidence = minted["duplicate_resolution_evidence"]
        self.assertEqual(evidence["resolution"], "confirmed_new")
        self.assertEqual(evidence["candidate_ids"], ["e1"])
        self.assertEqual(evidence["registry_snapshot_hash"], resolution["registry_snapshot_hash"])

    def test_duplicate_resolution_evidence_absent_when_never_consulted(self):
        """No resemblance, no resolution supplied -- the minted record must
        not carry a duplicate_resolution_evidence key at all (never a
        null/empty placeholder implying a decision was made when none was)."""
        captured = {}
        mutate = build_add_mutate_with_evidence(
            FIELDS_B, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=_trusted_approval(FIELDS_B),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST, captured=captured,
        )
        records = mutate([])
        self.assertNotIn("duplicate_resolution_evidence", records[0])


class TrustedIngestionBoundaryTests(unittest.TestCase):
    """Round 3 review: "design trusted ingestion boundary with fixed owner
    policy and verified immutable event retrieval; unknown/missing
    attribution fails closed, do not assume null app proves human"."""

    def test_retrieve_verified_event_returns_only_the_three_identity_facts(self):
        source = {
            "evt-1": {
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "performed_via_app": None,
            },
        }
        self.assertEqual(
            retrieve_verified_event("evt-1", source=source),
            {
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "performed_via_app": None,
            },
        )

    def test_unknown_event_id_fails_closed(self):
        with self.assertRaises(UnverifiedEventRetrievalError):
            retrieve_verified_event("evt-does-not-exist", source={})

    def test_source_must_itself_be_a_dict(self):
        with self.assertRaises(UnverifiedEventRetrievalError):
            retrieve_verified_event("evt-1", source=True)

    def test_missing_performed_via_app_key_never_defaults_to_none(self):
        """The specific gap the review named: a verified record that is
        simply silent about app/connector attribution must fail closed,
        never be treated as if it had reported performed_via_app=None."""
        source = {
            "evt-1": {
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                # performed_via_app deliberately absent.
            },
        }
        with self.assertRaises(UnverifiedEventRetrievalError):
            retrieve_verified_event("evt-1", source=source)

    def test_missing_authenticated_actor_fails_closed(self):
        source = {"evt-1": {"authenticated_actor_type": "User", "performed_via_app": None}}
        with self.assertRaises(UnverifiedEventRetrievalError):
            retrieve_verified_event("evt-1", source=source)

    def test_bot_actor_type_is_retrieved_as_is_not_itself_rejected_here(self):
        """retrieve_verified_event() only verifies the facts are PRESENT and
        well-shaped; it is validate_trusted_approval() (reached via
        build_add_mutate_with_evidence()) that rejects a Bot actor type --
        keeping these as two separate, single-purpose boundaries."""
        source = {
            "evt-1": {
                "authenticated_actor": "some-bot",
                "authenticated_actor_type": "Bot",
                "performed_via_app": None,
            },
        }
        self.assertEqual(
            retrieve_verified_event("evt-1", source=source)["authenticated_actor_type"], "Bot",
        )

    def test_ingest_verified_approval_event_produces_a_valid_approval_dict(self):
        source = {
            "evt-1": {
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "performed_via_app": None,
            },
        }
        approval = ingest_verified_approval_event(
            "evt-1", source=source, approved_by="owner",
            approval_action_kind="pr_review_approval", decision="approve",
            policy_id="owner_v1", bound_submission_id="github_issue:1",
            bound_repo=REGISTRY_REPO, bound_create_request_id="req-1", fields=FIELDS_A,
        )
        # Accepted end-to-end by the exact same gate real callers use --
        # proves this is a genuinely compatible `approval` dict, not merely
        # shaped similarly by inspection.
        records = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", creation_event_id="event-create-1",
            submission_id="github_issue:1", approval=approval,
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )([])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["approval_evidence"]["authenticated_actor"], "owner")

    def test_ingest_verified_approval_event_has_no_way_to_assert_identity_facts_directly(self):
        """There is deliberately no authenticated_actor=/
        authenticated_actor_type=/performed_via_app= keyword on
        ingest_verified_approval_event() at all -- passing one is a
        TypeError, not a silently-ignored or silently-overriding value."""
        source = {
            "evt-1": {
                "authenticated_actor": "owner",
                "authenticated_actor_type": "User",
                "performed_via_app": None,
            },
        }
        with self.assertRaises(TypeError):
            ingest_verified_approval_event(
                "evt-1", source=source, approved_by="owner",
                authenticated_actor="attacker-controlled-value",
                approval_action_kind="pr_review_approval", decision="approve",
                policy_id="owner_v1", bound_submission_id="github_issue:1",
                bound_repo=REGISTRY_REPO, bound_create_request_id="req-1", fields=FIELDS_A,
            )

    def test_ingest_verified_approval_event_propagates_retrieval_failure(self):
        with self.assertRaises(UnverifiedEventRetrievalError):
            ingest_verified_approval_event(
                "evt-does-not-exist", source={}, approved_by="owner",
                approval_action_kind="pr_review_approval", decision="approve",
                policy_id="owner_v1", bound_submission_id="github_issue:1",
                bound_repo=REGISTRY_REPO, bound_create_request_id="req-1", fields=FIELDS_A,
            )


if __name__ == "__main__":
    unittest.main()
