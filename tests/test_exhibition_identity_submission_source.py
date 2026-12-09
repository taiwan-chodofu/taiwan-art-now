"""Phase 2A (owner-approved scratch-only increment, 2026-12-09): tests for
the new `source` provenance reference, cross-request duplicate-source
prevention, and the likely-duplicate review gate added to
scripts/exhibition_identity_lifecycle.py's safe create path, plus the new
add_exhibition_for_submission() entry point.

Everything here runs against disposable bare-git scratch repositories under
tempfile.TemporaryDirectory(), or against bare in-memory record lists with
no git/transaction() at all for the pure-mutate-closure tests -- never the
real exhibition_identity_registry.json, never a real remote, never app.py's
routes. No production write, no route registration, no flag activation, no
change to sync_exhibition_identity_registry.py/WRITER_RETIRED, no backfill.

Scope: per docs/exhibition-identity-idempotency-design-proposal.md's
"Minimal next increment: durable source authorization" section -- `source`
is caller-supplied PROVENANCE METADATA, not authenticated proof. This does
NOT implement that document's larger section 2a (fingerprint-bound,
allowlisted, authenticated-reviewer approval records) -- that remains its
own separate, unimplemented, future increment."""
import tempfile
import unittest
from pathlib import Path

from scripts.exhibition_identity_lifecycle import (
    CreateNotAuthorizedError,
    DuplicateSourceError,
    IdempotencyConflictError,
    InvalidSourceError,
    LikelyDuplicateRequiresReviewError,
    _normalize_source,
    _scan_for_orphaned_idempotency_fields,
    add_exhibition,
    add_exhibition_for_submission,
    add_exhibition_legacy,
    build_add_mutate,
    build_add_mutate_legacy,
)
from scripts.exhibition_identity_editor import update_record
from scripts.exhibition_identity_snapshot import load_snapshot, save_snapshot
from tests.test_exhibition_identity_scratch_pilot import (
    REAL_REGISTRY_PATH,
    _REAL_REGISTRY_BYTES_AT_IMPORT,
)

_SOURCE_A = {"kind": "github_issue", "reference": "151"}
_SOURCE_B = {"kind": "github_issue", "reference": "152"}
_FIELDS_X = {"museum": "m1", "title_zh": "展覽X", "dates": "2026.01.01 - 2026.01.31"}


class _RealRegistryUntouchedMixin(unittest.TestCase):
    """Same safety net as the existing idempotency test file's own copy --
    repeated here, not imported, so this file has no import-order coupling
    to that module's test collection."""

    def tearDown(self):
        self.assertEqual(
            REAL_REGISTRY_PATH.read_bytes(),
            _REAL_REGISTRY_BYTES_AT_IMPORT,
            "production exhibition_identity_registry.json was modified by a scratch-only test",
        )


class SourceValidationTests(_RealRegistryUntouchedMixin):
    """Missing/malformed source fails closed; a well-formed source is
    accepted; source is fully optional on the general-purpose
    build_add_mutate()/add_exhibition() path (backward compatibility with
    every pre-existing caller)."""

    def test_source_omitted_on_build_add_mutate_is_still_inert_backward_compatible(self):
        """source defaults to None and is never validated when absent --
        every pre-existing caller of build_add_mutate() must keep working
        completely unchanged."""
        mutate = build_add_mutate(dict(_FIELDS_X), create_request_id="req-1", authorize_create=True)
        records = mutate([])
        self.assertEqual(len(records), 1)
        self.assertNotIn("source", records[0])

    def test_malformed_source_not_a_dict_fails_closed(self):
        with self.assertRaises(InvalidSourceError):
            build_add_mutate(
                dict(_FIELDS_X), create_request_id="req-bad-source", authorize_create=True,
                source="github_issue:151",
            )

    def test_malformed_source_unknown_kind_fails_closed(self):
        with self.assertRaises(InvalidSourceError):
            build_add_mutate(
                dict(_FIELDS_X), create_request_id="req-bad-kind", authorize_create=True,
                source={"kind": "tweet", "reference": "151"},
            )

    def test_malformed_source_empty_reference_fails_closed(self):
        with self.assertRaises(InvalidSourceError):
            build_add_mutate(
                dict(_FIELDS_X), create_request_id="req-empty-ref", authorize_create=True,
                source={"kind": "github_issue", "reference": "   "},
            )

    def test_malformed_source_extra_key_fails_closed(self):
        with self.assertRaises(InvalidSourceError):
            build_add_mutate(
                dict(_FIELDS_X), create_request_id="req-extra-key", authorize_create=True,
                source={"kind": "github_issue", "reference": "151", "approved_by": "owner"},
            )

    def test_well_formed_source_mints_and_is_stored(self):
        mutate = build_add_mutate(
            dict(_FIELDS_X), create_request_id="req-good-source", authorize_create=True, source=_SOURCE_A,
        )
        records = mutate([])
        self.assertEqual(records[0]["source"], _SOURCE_A)

    def test_add_exhibition_for_submission_requires_source_missing_fails_closed(self):
        """The new dedicated entry point for actual new editorial
        submissions requires source UNCONDITIONALLY, unlike the general
        build_add_mutate()/add_exhibition() path."""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "registry.json"
            save_snapshot(path, [], initialize=True)
            with self.assertRaises(InvalidSourceError):
                add_exhibition_for_submission(
                    path, dict(_FIELDS_X), create_request_id="req-1", authorize_create=True, source=None,
                )
            self.assertEqual(len(load_snapshot(path)), 0, "no record minted on rejection")

    def test_add_exhibition_for_submission_malformed_source_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "registry.json"
            save_snapshot(path, [], initialize=True)
            with self.assertRaises(InvalidSourceError):
                add_exhibition_for_submission(
                    path, dict(_FIELDS_X), create_request_id="req-1", authorize_create=True,
                    source={"kind": "github_issue"},  # missing reference
                )
            self.assertEqual(len(load_snapshot(path)), 0)

    def test_add_exhibition_for_submission_missing_authorization_still_fails_closed(self):
        """A well-formed source does not, by itself, authorize a mint --
        authorize_create's existing default-deny posture is unaffected."""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "registry.json"
            save_snapshot(path, [], initialize=True)
            with self.assertRaises(CreateNotAuthorizedError):
                add_exhibition_for_submission(
                    path, dict(_FIELDS_X), create_request_id="req-1", source=_SOURCE_A,
                )
            self.assertEqual(len(load_snapshot(path)), 0)

    def test_add_exhibition_for_submission_with_valid_source_and_authorization_mints(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "registry.json"
            save_snapshot(path, [], initialize=True)
            record = add_exhibition_for_submission(
                path, dict(_FIELDS_X), create_request_id="req-1", authorize_create=True, source=_SOURCE_A,
            )
            self.assertEqual(record["source"], _SOURCE_A)
            self.assertEqual(len(load_snapshot(path)), 1)


class SourceNormalizationTests(_RealRegistryUntouchedMixin):
    """Item 1 (bounded review-fix round, 2026-12-09): whitespace is trimmed
    and a 'github_issue' reference's surface form ("151" vs "#151" vs
    " #151 ") is canonicalized, so two submissions citing the same issue in
    different spellings are correctly recognized as the SAME source."""

    def test_normalize_source_trims_whitespace_for_manual_review(self):
        self.assertEqual(
            _normalize_source({"kind": "manual_review", "reference": "  note-7  "}),
            {"kind": "manual_review", "reference": "note-7"},
        )

    def test_normalize_source_canonicalizes_hash_prefixed_github_issue(self):
        self.assertEqual(
            _normalize_source({"kind": "github_issue", "reference": "#151"}),
            {"kind": "github_issue", "reference": "151"},
        )

    def test_normalize_source_canonicalizes_whitespace_and_hash_together(self):
        self.assertEqual(
            _normalize_source({"kind": "github_issue", "reference": "  #151  "}),
            {"kind": "github_issue", "reference": "151"},
        )

    def test_normalize_source_rejects_non_numeric_github_issue_reference(self):
        """Deliberate tightening: a non-numeric reference for kind=
        'github_issue' used to be silently accepted (any non-empty string
        passed _is_well_formed_source()); it must now fail closed."""
        with self.assertRaises(InvalidSourceError):
            _normalize_source({"kind": "github_issue", "reference": "abc"})

    def test_bare_and_hash_prefixed_same_issue_are_recognized_as_the_same_source(self):
        """End-to-end regression: a submission citing "#151" and a second
        submission citing "151" for the same museum/title must be treated
        as the SAME source by the cross-request duplicate-source check,
        even though the two surface forms are textually different strings
        before normalization."""
        first_mutate = build_add_mutate(
            dict(_FIELDS_X), create_request_id="req-norm-1", authorize_create=True,
            source={"kind": "github_issue", "reference": "#151"},
        )
        records = first_mutate([])
        self.assertEqual(records[0]["source"], {"kind": "github_issue", "reference": "151"})

        second_mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽X（換了標題）", "dates": "2026.02.01 - 2026.02.28"},
            create_request_id="req-norm-2", authorize_create=True,
            source={"kind": "github_issue", "reference": "151"},
        )
        with self.assertRaises(DuplicateSourceError):
            second_mutate(records)
        self.assertEqual(len(records), 1, "no second record minted -- '#151' and '151' are the same source")

    def test_replay_recognizes_differently_spelled_same_source_as_consistent(self):
        """The idempotent-replay source-consistency check must also compare
        NORMALIZED forms -- a replay citing "151" against an original mint
        that stored "#151" (normalized to "151" internally) must be treated
        as consistent, not as a source mismatch."""
        first_mutate = build_add_mutate(
            dict(_FIELDS_X), create_request_id="req-norm-3", authorize_create=True,
            source={"kind": "github_issue", "reference": "#151"},
        )
        records = first_mutate([])

        captured = {}
        retry_mutate = build_add_mutate(
            dict(_FIELDS_X), captured, create_request_id="req-norm-3",
            source={"kind": "github_issue", "reference": "151"},
        )
        replayed = retry_mutate(records)
        self.assertEqual(replayed, records, "idempotent replay with an equivalent source spelling must not mutate")


class RealRegistryReadOnlyCompatibilityTests(_RealRegistryUntouchedMixin):
    """Item 5: the real, frozen 155-record registry (no record has a
    `source` field -- all predate this increment) must still pass existing
    integrity checks cleanly. Read-only: load_snapshot() never writes."""

    def test_real_registry_records_pass_orphan_scan_cleanly(self):
        records = load_snapshot(REAL_REGISTRY_PATH)
        self.assertEqual(len(records), 155)
        self.assertTrue(all("source" not in r for r in records), "no real record predates `source`")
        _scan_for_orphaned_idempotency_fields(records)  # must not raise


class RetryAndConflictTests(_RealRegistryUntouchedMixin):
    """Retry resolves to the same record; a changed create_request_id with
    the same source is a cross-request duplicate conflict; a changed
    payload or a changed source under the SAME create_request_id is a
    same-request conflict."""

    def test_retry_same_request_id_same_source_same_payload_mints_once(self):
        first_mutate = build_add_mutate(
            dict(_FIELDS_X), create_request_id="req-1", authorize_create=True, source=_SOURCE_A,
        )
        records = first_mutate([])
        original_id = records[0]["exhibition_id"]

        captured = {}
        retry_mutate = build_add_mutate(dict(_FIELDS_X), captured, create_request_id="req-1", source=_SOURCE_A)
        replayed = retry_mutate(records)

        self.assertEqual(replayed, records, "idempotent replay must not mutate the record list")
        self.assertEqual(captured["record"]["exhibition_id"], original_id)

    def test_same_source_different_request_id_fails_closed_as_cross_request_conflict(self):
        """The core Phase 2A guarantee: the SAME submission (source) must
        not mint twice even under a fresh create_request_id."""
        first_mutate = build_add_mutate(
            dict(_FIELDS_X), create_request_id="req-1", authorize_create=True, source=_SOURCE_A,
        )
        records = first_mutate([])
        self.assertEqual(len(records), 1)

        second_mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽Y（換了標題）", "dates": "2026.02.01 - 2026.02.28"},
            create_request_id="req-2", authorize_create=True, source=_SOURCE_A,
        )
        with self.assertRaises(DuplicateSourceError):
            second_mutate(records)
        self.assertEqual(len(records), 1, "no second record minted on rejection")

    def test_same_request_id_conflicting_payload_still_fails_closed_with_source_present(self):
        """Pre-existing mechanism-1 behavior (same create_request_id,
        different fields -> IdempotencyConflictError) must still hold when
        source is also present."""
        first_mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽A"}, create_request_id="req-1", authorize_create=True, source=_SOURCE_A,
        )
        records = first_mutate([])

        conflicting_mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽B（不同內容）"}, create_request_id="req-1", source=_SOURCE_A,
        )
        with self.assertRaises(IdempotencyConflictError):
            conflicting_mutate(records)
        self.assertEqual(len(records), 1)

    def test_same_request_id_same_payload_different_source_fails_closed(self):
        """New Phase 2A check: a true replay of create_request_id must
        also carry the same source. A caller that replays the identical
        create_request_id + fields but cites a DIFFERENT source is a
        conflict, not a silent resolve to the original record."""
        first_mutate = build_add_mutate(
            dict(_FIELDS_X), create_request_id="req-1", authorize_create=True, source=_SOURCE_A,
        )
        records = first_mutate([])

        differing_source_mutate = build_add_mutate(
            dict(_FIELDS_X), create_request_id="req-1", source=_SOURCE_B,
        )
        with self.assertRaises(IdempotencyConflictError):
            differing_source_mutate(records)
        self.assertEqual(len(records), 1)

    def test_replay_with_no_source_against_a_sourced_original_fails_closed(self):
        """Mirror case: the original mint carried a source, but the replay
        call omits source entirely (None) -- also a mismatch, must fail
        closed rather than silently treated as a match."""
        first_mutate = build_add_mutate(
            dict(_FIELDS_X), create_request_id="req-1", authorize_create=True, source=_SOURCE_A,
        )
        records = first_mutate([])

        no_source_mutate = build_add_mutate(dict(_FIELDS_X), create_request_id="req-1")
        with self.assertRaises(IdempotencyConflictError):
            no_source_mutate(records)
        self.assertEqual(len(records), 1)


class LikelyDuplicateReviewGateTests(_RealRegistryUntouchedMixin):
    """Exact/fuzzy content-resemblance detection is informational-only and
    never authorizes or denies a create by itself -- it only forces an
    explicit, recorded human choice."""

    def test_exact_duplicate_content_without_confirmation_fails_closed(self):
        """The duplicate-review gate applies to submission-style
        (source-bearing) calls (bounded review-fix round, item 2)."""
        existing = dict(_FIELDS_X)
        existing["exhibition_id"] = "11111111-1111-4111-8111-111111111111"
        mutate = build_add_mutate(
            dict(_FIELDS_X), create_request_id="req-dup-1", authorize_create=True, source=_SOURCE_A,
        )
        with self.assertRaises(LikelyDuplicateRequiresReviewError):
            mutate([existing])

    def test_exact_duplicate_content_with_explicit_confirmation_proceeds_and_mints(self):
        existing = dict(_FIELDS_X)
        existing["exhibition_id"] = "11111111-1111-4111-8111-111111111111"
        mutate = build_add_mutate(
            dict(_FIELDS_X), create_request_id="req-dup-2", authorize_create=True,
            source=_SOURCE_A, duplicate_review_confirmed=True,
        )
        records = mutate([existing])
        self.assertEqual(len(records), 2, "explicit confirmation allows the second, genuinely-distinct record")

    def test_fuzzy_title_match_same_museum_same_dates_without_confirmation_fails_closed(self):
        existing = {
            "exhibition_id": "22222222-2222-4222-8222-222222222222",
            "museum": "m1", "title_zh": "再現漢本-國定blihun考古遺址主題展",
            "dates": "2026.04.16 - 2026.12.29",
        }
        candidate = {
            "museum": "m1", "title_zh": "再現漢本-國定blihun考古遺址主題展覽",  # near-identical title
            "dates": "2026.04.16 - 2026.12.29",
        }
        mutate = build_add_mutate(
            candidate, create_request_id="req-fuzzy-1", authorize_create=True, source=_SOURCE_A,
        )
        with self.assertRaises(LikelyDuplicateRequiresReviewError):
            mutate([existing])

    def test_unrelated_content_is_not_flagged(self):
        existing = {
            "exhibition_id": "33333333-3333-4333-8333-333333333333",
            "museum": "m1", "title_zh": "完全不同的展覽標題",
        }
        mutate = build_add_mutate(
            dict(_FIELDS_X), create_request_id="req-no-dup", authorize_create=True, source=_SOURCE_A,
        )
        records = mutate([existing])
        self.assertEqual(len(records), 2, "genuinely unrelated content must mint without requiring confirmation")

    def test_source_less_call_is_never_subject_to_duplicate_review_gate(self):
        """Item 2 regression: a source-less add_exhibition()/build_add_mutate()
        call -- how every pre-existing caller/test behaves -- must never be
        affected by the duplicate-review gate, even when its content exactly
        matches an existing record. Confinement to the submission path is
        implemented as "only checked when source is not None", since no
        pre-Phase-2A caller ever supplied source at all. This is the
        regression this round's fix was specifically written to satisfy."""
        existing = dict(_FIELDS_X)
        existing["exhibition_id"] = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        mutate = build_add_mutate(dict(_FIELDS_X), create_request_id="req-no-source-dup", authorize_create=True)
        records = mutate([existing])
        self.assertEqual(len(records), 2, "source-less callers are never subject to the duplicate-review gate")

    def test_source_less_call_is_never_subject_to_duplicate_source_check(self):
        """Mirror of the above for the cross-request duplicate-SOURCE check
        specifically: two source-less calls with identical content must
        both mint without ever touching the DuplicateSourceError path
        (which only exists for source-bearing calls)."""
        existing = dict(_FIELDS_X)
        existing["exhibition_id"] = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
        mutate = build_add_mutate(
            dict(_FIELDS_X), create_request_id="req-no-source-dup-2",
            authorize_create=True, duplicate_review_confirmed=True,
        )
        records = mutate([existing])
        self.assertEqual(len(records), 2)
        self.assertNotIn("source", records[-1])


class FuzzyDuplicateDetectionLimitationTests(_RealRegistryUntouchedMixin):
    """Item 3: characterization test for the documented exact-dates-only
    limitation of _detect_likely_duplicate() (see its docstring) -- locks in
    today's actual, deliberately-limited behavior, not a fix. A
    near-identical title with a CHANGED dates string must NOT be flagged by
    either the exact or fuzzy branch; this is expected to be caught by
    ordinary human editorial review, not a smarter matcher."""

    def test_near_identical_title_with_changed_dates_is_not_flagged_known_limitation(self):
        existing = dict(_FIELDS_X)
        existing["exhibition_id"] = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
        candidate = dict(_FIELDS_X)
        candidate["dates"] = "2026.02.01 - 2026.02.28"  # same title, different dates
        mutate = build_add_mutate(
            candidate, create_request_id="req-known-gap-dates", authorize_create=True, source=_SOURCE_A,
        )
        records = mutate([existing])
        self.assertEqual(
            len(records), 2,
            "KNOWN LIMITATION: a dates change defeats both the exact and fuzzy "
            "duplicate-detection branches, even with an identical title -- "
            "ordinary editorial review, not a smarter matcher, is expected to "
            "catch this case (see _detect_likely_duplicate()'s docstring)",
        )


class ImmutabilityTests(_RealRegistryUntouchedMixin):
    """source gets the same immutability protection as create_request_id /
    create_request_fingerprint."""

    def test_source_cannot_be_added_via_update_record(self):
        original = {
            "exhibition_id": "44444444-4444-4444-8444-444444444444",
            "museum": "m1", "title_zh": "展覽四",
        }
        with self.assertRaises(ValueError):
            update_record(original, {"source": _SOURCE_A})

    def test_source_cannot_be_changed_via_update_record(self):
        original = {
            "exhibition_id": "55555555-5555-4555-8555-555555555555",
            "museum": "m1", "title_zh": "展覽五", "source": _SOURCE_A,
        }
        with self.assertRaises(ValueError):
            update_record(original, {"source": _SOURCE_B})
        # Even a no-op "change" to the exact same value must be rejected.
        with self.assertRaises(ValueError):
            update_record(original, {"source": _SOURCE_A})


class LegacyCompatibilityTests(_RealRegistryUntouchedMixin):
    """add_exhibition_legacy() is completely untouched by this increment;
    a registry containing pre-existing records with no `source` field at
    all must not be flagged as invalid by anything added here."""

    def test_add_exhibition_legacy_unaffected_no_source_concept(self):
        captured = {}
        mutate = build_add_mutate_legacy(dict(_FIELDS_X), captured)
        records = mutate([])
        self.assertNotIn("source", records[0])

    def test_pre_existing_no_source_records_do_not_trigger_duplicate_source_check(self):
        """A registry full of old, source-less records must not be
        misinterpreted as "source=None already used" -- the duplicate-
        source scan only ever compares against a non-None source."""
        old_record_a = {"exhibition_id": "66666666-6666-4666-8666-666666666666", "museum": "m1", "title_zh": "展覽六"}
        old_record_b = {"exhibition_id": "77777777-7777-4777-8777-777777777777", "museum": "m1", "title_zh": "展覽七"}
        mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽八"}, create_request_id="req-new-with-source",
            authorize_create=True, source=_SOURCE_A,
        )
        records = mutate([old_record_a, old_record_b])
        self.assertEqual(len(records), 3)
        self.assertEqual(records[-1]["source"], _SOURCE_A)


@unittest.skipUnless(
    __import__("subprocess").run(["git", "--version"], capture_output=True).returncode == 0,
    "git binary is required",
)
class RollbackTests(_RealRegistryUntouchedMixin):
    """A later rejected attempt must leave zero identity action taken, and
    must not disturb any ID already minted earlier through this path --
    previously issued IDs remain resolvable."""

    def test_rejected_duplicate_source_attempt_does_not_disturb_the_original_record(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "registry.json"
            save_snapshot(path, [], initialize=True)
            original = add_exhibition_for_submission(
                path, dict(_FIELDS_X), create_request_id="req-1", authorize_create=True, source=_SOURCE_A,
            )
            with self.assertRaises(DuplicateSourceError):
                add_exhibition_for_submission(
                    path,
                    {"museum": "m1", "title_zh": "展覽Y（不同標題，同一來源）", "dates": "2026.03.01 - 2026.03.31"},
                    create_request_id="req-2", authorize_create=True, source=_SOURCE_A,
                )
            after = load_snapshot(path)
            self.assertEqual(len(after), 1, "the rejected attempt minted nothing")
            self.assertEqual(
                after[0]["exhibition_id"], original["exhibition_id"],
                "the originally-issued ID remains exactly as it was, still resolvable",
            )


if __name__ == "__main__":
    unittest.main()
