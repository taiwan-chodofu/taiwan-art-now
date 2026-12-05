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
KnownGapsUnchangedByThisLayerTests below."""
import tempfile
import unittest
import uuid
from pathlib import Path

from scripts.exhibition_identity_creation_evidence import (
    ConfirmedDuplicateRequiresReattachError,
    DuplicateResolutionRequiredError,
    InvalidSubmissionIdError,
    REGISTRY_REPO,
    SelfApprovalActionError,
    SubmissionBijectionConflictError,
    SubmissionEvidenceFingerprintMismatchError,
    SubmissionNotRepoScopedError,
    SUBMISSION_KIND_ALLOWLIST,
    UntrustedApprovalSourceError,
    build_add_mutate_with_evidence,
    detect_resemblance,
    parse_submission_id,
    validate_trusted_approval,
)
from scripts.exhibition_identity_dry_run_pipeline import (
    run_dry_run_same_submission_concurrent_creation,
    run_dry_run_submission_bijection_race,
)
from scripts.exhibition_identity_editor import update_record
from scripts.exhibition_identity_lifecycle import _fingerprint_fields

FIELDS_A = {
    "museum": "honggah", "title_zh": "測試展覽", "title_en": "Test Show",
    "dates": "2026.01.01 – 2026.02.01",
}
FIELDS_B = {
    "museum": "nhk", "title_zh": "另一個展覽", "title_en": "Another Show",
    "dates": "2026.03.01 – 2026.04.01",
}
ALLOWLIST = frozenset({"owner"})


def _trusted_approval(fields, *, approved_by="owner", authenticated_actor=None,
                       actor_type="User", action_kind="pr_review_approval",
                       fingerprint=None):
    """Builds a well-formed, trusted approval record for `fields` unless a
    caller overrides a field to deliberately break one check at a time."""
    if authenticated_actor is None:
        authenticated_actor = approved_by
    if fingerprint is None:
        fingerprint = _fingerprint_fields(fields)
    return {
        "approved_by": approved_by,
        "authenticated_actor": authenticated_actor,
        "authenticated_actor_type": actor_type,
        "approval_action_kind": action_kind,
        "payload_fingerprint": fingerprint,
    }


class SubmissionIdParsingTests(unittest.TestCase):
    def test_well_formed_ids_accepted_for_every_allowlisted_kind(self):
        for kind in SUBMISSION_KIND_ALLOWLIST:
            self.assertEqual(parse_submission_id(f"{kind}:abc"), (kind, "abc"))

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


class TrustedApprovalValidationTests(unittest.TestCase):
    def test_well_formed_trusted_approval_passes(self):
        validate_trusted_approval(
            _trusted_approval(FIELDS_A), reviewer_allowlist=ALLOWLIST, fields=FIELDS_A,
        )  # must not raise

    def test_bot_actor_never_trusted_even_if_name_is_allowlisted(self):
        with self.assertRaises(UntrustedApprovalSourceError):
            validate_trusted_approval(
                _trusted_approval(FIELDS_A, actor_type="Bot"),
                reviewer_allowlist=ALLOWLIST, fields=FIELDS_A,
            )

    def test_self_reported_approver_must_match_authenticated_actor(self):
        """Guards against a free-text approved_by field no one actually
        verified -- the system's own authenticated-actor record for the
        approving action must corroborate it."""
        with self.assertRaises(UntrustedApprovalSourceError):
            validate_trusted_approval(
                _trusted_approval(FIELDS_A, approved_by="owner", authenticated_actor="impostor"),
                reviewer_allowlist=ALLOWLIST, fields=FIELDS_A,
            )

    def test_authenticated_actor_must_be_on_the_reviewer_allowlist(self):
        with self.assertRaises(UntrustedApprovalSourceError):
            validate_trusted_approval(
                _trusted_approval(FIELDS_A, approved_by="random_commenter"),
                reviewer_allowlist=ALLOWLIST, fields=FIELDS_A,
            )

    def test_missing_or_non_string_identity_fields_rejected(self):
        for field in ("approved_by", "authenticated_actor"):
            approval = _trusted_approval(FIELDS_A)
            approval[field] = None
            with self.assertRaises(UntrustedApprovalSourceError):
                validate_trusted_approval(approval, reviewer_allowlist=ALLOWLIST, fields=FIELDS_A)

    def test_fingerprint_bound_to_exact_payload(self):
        """An approval fingerprinted against FIELDS_A must not validate
        against FIELDS_B -- the binding is to the exact payload, not the
        submission in the abstract."""
        approval = _trusted_approval(FIELDS_A)
        with self.assertRaises(SubmissionEvidenceFingerprintMismatchError):
            validate_trusted_approval(approval, reviewer_allowlist=ALLOWLIST, fields=FIELDS_B)

    def test_even_one_changed_field_breaks_the_binding(self):
        changed = dict(FIELDS_A, title_en="Test Show (revised)")
        approval = _trusted_approval(FIELDS_A)  # fingerprinted against the ORIGINAL
        with self.assertRaises(SubmissionEvidenceFingerprintMismatchError):
            validate_trusted_approval(approval, reviewer_allowlist=ALLOWLIST, fields=changed)


class ResemblanceDetectionTests(unittest.TestCase):
    """Pure function tests against toy in-memory fixtures only -- never
    reads or writes exhibition_identity_registry.json or
    manual_exhibitions.json, per design doc section 2b point 5."""

    def test_no_match_against_empty_registry(self):
        self.assertIsNone(detect_resemblance(FIELDS_A, []))

    def test_no_match_against_unrelated_record(self):
        self.assertIsNone(detect_resemblance(FIELDS_A, [dict(FIELDS_B, exhibition_id="e1")]))

    def test_exact_legacy_key_match(self):
        label = detect_resemblance(FIELDS_A, [dict(FIELDS_A, exhibition_id="e1")])
        self.assertEqual(label, "exact_match_candidate")

    def test_fuzzy_match_same_museum_similar_title_different_legacy_key(self):
        near_duplicate = dict(FIELDS_A, title_zh="測試展覽！", exhibition_id="e1")
        label = detect_resemblance(FIELDS_A, [near_duplicate])
        self.assertEqual(label, "fuzzy_match_candidate")

    def test_similar_title_at_a_different_museum_is_not_flagged(self):
        """Fuzzy match requires the SAME museum -- a similarly-titled show
        at a different venue is not resemblance, it's coincidence."""
        other_venue = dict(FIELDS_A, museum="some_other_museum", exhibition_id="e1")
        self.assertIsNone(detect_resemblance(FIELDS_A, [other_venue]))

    def test_detection_runs_even_when_row_already_has_a_submission_id(self):
        """Design doc section 2b point 1: detection runs for EVERY row,
        including one that already carries a verified submission_id --
        detect_resemblance() itself has no submission_id concept at all,
        so this is really a statement that the gate (tested below in
        CreationEvidenceGateTests) must call it unconditionally, not skip
        it just because evidence happens to already be valid."""
        existing = dict(FIELDS_A, exhibition_id="e1", submission_id="github_issue:1")
        label = detect_resemblance(FIELDS_A, [existing])
        self.assertEqual(label, "exact_match_candidate")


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
            FIELDS_A, create_request_id="req-1", submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, captured=captured,
        )
        records = mutate([])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["submission_id"], "github_issue:1")
        self.assertEqual(records[0]["create_request_id"], "req-1")
        self.assertIs(captured["record"], records[0])

    def test_replay_of_same_submission_and_request_is_idempotent(self):
        captured1 = {}
        first = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, captured=captured1,
        )([])
        captured2 = {}
        second = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, captured=captured2,
        )(first)
        self.assertEqual(len(second), 1, "replay must not mint a second record")
        self.assertEqual(captured2["record"]["exhibition_id"], captured1["record"]["exhibition_id"])

    def test_bijection_conflict_same_submission_id_different_request(self):
        seeded = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )([])
        conflicting = build_add_mutate_with_evidence(
            FIELDS_B, create_request_id="req-2", submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_B), creation_action_kind="issue_opened",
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
            FIELDS_A, create_request_id="req-1", submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )([])
        conflicting = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", submission_id="github_issue:999",
            approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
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
                 create_request_fingerprint=_fingerprint_fields(FIELDS_A), submission_id="github_issue:1"),
            dict(FIELDS_B, exhibition_id="e2", create_request_id="req-Y",
                 create_request_fingerprint=_fingerprint_fields(FIELDS_B), submission_id="github_issue:1"),
        ]
        unrelated_request = build_add_mutate_with_evidence(
            {"museum": "clab", "title_zh": "third show", "title_en": "third", "dates": "x"},
            create_request_id="req-Z", submission_id="review_tool:zzz",
            approval=_trusted_approval({"museum": "clab", "title_zh": "third show", "title_en": "third", "dates": "x"}),
            creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(SubmissionBijectionConflictError):
            unrelated_request(corrupt_registry)

    def test_detection_flags_require_explicit_resolution(self):
        duplicate_fields = dict(FIELDS_A)
        seeded = [dict(FIELDS_A, exhibition_id="e1")]
        gate = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", submission_id="github_issue:1",
            approval=_trusted_approval(duplicate_fields), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )
        with self.assertRaises(DuplicateResolutionRequiredError):
            gate(seeded)
        self.assertEqual(len(seeded), 1, "zero identity action taken while unresolved")

    def test_confirmed_new_proceeds_despite_detection_flag(self):
        duplicate_fields = dict(FIELDS_A)
        seeded = [dict(FIELDS_A, exhibition_id="e1")]
        gate = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", submission_id="github_issue:1",
            approval=_trusted_approval(duplicate_fields), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, duplicate_resolution="confirmed_new",
        )
        result = gate(seeded)
        self.assertEqual(len(result), 2)

    def test_actually_duplicate_fails_closed_with_zero_identity_action(self):
        duplicate_fields = dict(FIELDS_A)
        seeded = [dict(FIELDS_A, exhibition_id="e1")]
        gate = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", submission_id="github_issue:1",
            approval=_trusted_approval(duplicate_fields), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, duplicate_resolution="actually_duplicate",
        )
        with self.assertRaises(ConfirmedDuplicateRequiresReattachError):
            gate(seeded)
        self.assertEqual(len(seeded), 1, "must not mint a second identity for existing content")

    def test_replay_never_re_triggers_detection(self):
        """A replay of an already-bound submission_id must stay idempotent
        even if detect_resemblance() would flag the row on a fresh look --
        a replay never re-asks the reviewer a question already answered
        for this exact submission."""
        duplicate_fields = dict(FIELDS_A)
        approval = _trusted_approval(duplicate_fields)
        first = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", submission_id="github_issue:1",
            approval=approval, creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, duplicate_resolution="confirmed_new",
        )([dict(FIELDS_A, exhibition_id="e1")])
        # Replay with NO duplicate_resolution this time -- must not raise,
        # even though detect_resemblance(duplicate_fields, first) would
        # still find an exact match against the pre-existing "e1" record.
        second = build_add_mutate_with_evidence(
            duplicate_fields, create_request_id="req-1", submission_id="github_issue:1",
            approval=approval, creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )(first)
        self.assertEqual(len(second), len(first))

    def test_self_approval_action_kind_rejected_before_any_registry_read(self):
        with self.assertRaises(SelfApprovalActionError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", submission_id="github_issue:1",
                approval=_trusted_approval(FIELDS_A, action_kind="issue_opened"),
                creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            )

    def test_untrusted_approval_rejected_before_any_registry_read(self):
        """Request-shape validation (submission_id, approval trust, act-
        based separation) happens at build_add_mutate_with_evidence() call
        time -- before the returned closure ever runs -- exactly mirroring
        build_add_mutate()'s own create_request_id/authorize_create checks."""
        with self.assertRaises(UntrustedApprovalSourceError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", submission_id="github_issue:1",
                approval=_trusted_approval(FIELDS_A, actor_type="Bot"),
                creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            )

    def test_invalid_submission_id_rejected_before_any_registry_read(self):
        with self.assertRaises(InvalidSubmissionIdError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", submission_id="not_a_real_kind:1",
                approval=_trusted_approval(FIELDS_A),
                creation_action_kind="issue_opened", reviewer_allowlist=ALLOWLIST,
            )

    def test_invalid_duplicate_resolution_value_rejected(self):
        with self.assertRaises(ValueError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", submission_id="github_issue:1",
                approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
                reviewer_allowlist=ALLOWLIST, duplicate_resolution="yes_please",
            )


class RepoScopingTests(unittest.TestCase):
    """Repo-scoping is validated as its own explicit fact, independent of
    submission_id's own "<kind>:<reference>" shape -- a reference that
    parses fine on its own must still be rejected if it is not evidence
    for THIS registry's repo."""

    def test_default_repo_matches_this_registry_and_is_stamped_on_the_record(self):
        records = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="req-1", submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST,
        )([])
        self.assertEqual(records[0]["repo"], REGISTRY_REPO)

    def test_evidence_from_a_different_repo_is_rejected(self):
        with self.assertRaises(SubmissionNotRepoScopedError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", submission_id="github_issue:1",
                approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
                reviewer_allowlist=ALLOWLIST, repo="someone-else/other-repo",
            )

    def test_rejected_before_any_registry_read_same_as_other_request_shape_checks(self):
        """A mismatched repo must be caught before the returned mutate()
        closure is even built -- build_add_mutate_with_evidence() itself
        must raise, not merely the closure it would have returned."""
        with self.assertRaises(SubmissionNotRepoScopedError):
            build_add_mutate_with_evidence(
                FIELDS_A, create_request_id="req-1", submission_id="github_issue:1",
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
                submission_id="github_issue:1", approval=_trusted_approval(FIELDS_A),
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
                submission_id="github_issue:1",
                approval=_trusted_approval(FIELDS_A),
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

        duplicate_resolution="confirmed_new" is supplied here only to get
        PAST mechanism 2b's detection (identical content against the
        legacy row would otherwise raise DuplicateResolutionRequiredError
        first, which is a true and correct result in its own right, just
        not the one this test characterizes) -- it is what exposes the
        KNOWN GAP underneath: even once detection is satisfied, the inner
        mechanism-1 delegate resolves this create_request_id via its own
        fingerprint-matching replay (no mint, since content is identical),
        and this module has no submission_id bound to that record to
        validate against, so it refuses outright rather than treating the
        absence as "nothing to check"."""
        from scripts.exhibition_identity_lifecycle import build_add_mutate
        legacy_only = build_add_mutate(
            FIELDS_A, create_request_id="legacy-req-1", authorize_create=True,
        )([])
        self.assertNotIn("submission_id", legacy_only[0])

        gate = build_add_mutate_with_evidence(
            FIELDS_A, create_request_id="legacy-req-1", submission_id="github_issue:1",
            approval=_trusted_approval(FIELDS_A), creation_action_kind="issue_opened",
            reviewer_allowlist=ALLOWLIST, duplicate_resolution="confirmed_new",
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


if __name__ == "__main__":
    unittest.main()
