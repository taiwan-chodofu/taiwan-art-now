"""Tests for the dependency-free leaf module
scripts/exhibition_identity_reattachment_scan.py, directly -- not just
through scripts/exhibition_identity_mechanism3_reattach.py's own tests,
which only exercise it indirectly via build_reattach_mutate(). Covers every
distinct malformed-shape and registry-internal-conflict case the scan must
reject (round 4 review: "reject malformed/conflicting persisted evidence
globally"), not just the one example of each already exercised in
tests/test_exhibition_identity_mechanism3_reattach.py.

FENCED FROM PRODUCTION: every scenario here runs against bare in-memory
record lists, never the real registry."""
import unittest

from scripts.exhibition_identity_reattachment_scan import (
    MalformedReattachmentEvidenceError,
    ReattachmentEvidenceConflictError,
    scan_reattachment_events,
)

REPO = "taiwan-chodofu/taiwan-art-now"


def _entry(submission_id="github_issue:1", repo=REPO, creation_event_id="create-evt",
           approval_event_id="approval-evt"):
    return {
        "submission_id": submission_id,
        "repo": repo,
        "creation_evidence": {"creation_event_id": creation_event_id, "creation_action_kind": "k"},
        "approval_evidence": {"event_id": approval_event_id},
    }


class WellFormedScanTests(unittest.TestCase):
    def test_no_reattachment_evidence_anywhere_returns_empty_maps(self):
        records = [{"exhibition_id": "ex-1"}, {"exhibition_id": "ex-2"}]
        result = scan_reattachment_events(records, expected_repo=REPO)
        self.assertEqual(result["submission_to_target"], {})
        self.assertEqual(result["event_bindings"], {})
        self.assertEqual(result["event_to_submission"], {})

    def test_single_well_formed_entry_populates_all_three_maps(self):
        records = [{"exhibition_id": "ex-1", "reattachment_evidence": [_entry()]}]
        result = scan_reattachment_events(records, expected_repo=REPO)
        self.assertEqual(result["submission_to_target"], {"github_issue:1": "ex-1"})
        self.assertEqual(result["event_to_submission"], {
            "create-evt": "github_issue:1",
            "approval-evt": "github_issue:1",
        })
        self.assertEqual(result["event_bindings"], {
            "create-evt": {"role": "creation", "submission_id": "github_issue:1", "target": "ex-1"},
            "approval-evt": {"role": "approval", "submission_id": "github_issue:1", "target": "ex-1"},
        })

    def test_two_distinct_entries_on_same_target_both_present(self):
        records = [{
            "exhibition_id": "ex-1",
            "reattachment_evidence": [
                _entry(submission_id="github_issue:1", creation_event_id="evt-a", approval_event_id="appr-a"),
                _entry(submission_id="github_issue:2", creation_event_id="evt-b", approval_event_id="appr-b"),
            ],
        }]
        result = scan_reattachment_events(records, expected_repo=REPO)
        self.assertEqual(
            result["submission_to_target"],
            {"github_issue:1": "ex-1", "github_issue:2": "ex-1"},
        )


class MalformedShapeTests(unittest.TestCase):
    def test_non_list_reattachment_evidence_field_rejected(self):
        records = [{"exhibition_id": "ex-1", "reattachment_evidence": "not-a-list"}]
        with self.assertRaises(MalformedReattachmentEvidenceError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_non_dict_entry_rejected(self):
        records = [{"exhibition_id": "ex-1", "reattachment_evidence": ["not-a-dict"]}]
        with self.assertRaises(MalformedReattachmentEvidenceError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_missing_submission_id_rejected(self):
        entry = _entry()
        del entry["submission_id"]
        records = [{"exhibition_id": "ex-1", "reattachment_evidence": [entry]}]
        with self.assertRaises(MalformedReattachmentEvidenceError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_submission_id_without_colon_rejected(self):
        records = [{"exhibition_id": "ex-1", "reattachment_evidence": [_entry(submission_id="no-colon-here")]}]
        with self.assertRaises(MalformedReattachmentEvidenceError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_colon_only_submission_id_rejected(self):
        # Round 5 review: "accepts colon-only ... submission IDs" -- empty
        # kind AND empty reference must not pass the old bare `":" not in
        # submission_id` check.
        records = [{"exhibition_id": "ex-1", "reattachment_evidence": [_entry(submission_id=":")]}]
        with self.assertRaises(MalformedReattachmentEvidenceError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_noncanonical_submission_id_rejected(self):
        # Round 5 review: "accepts ... noncanonical submission IDs" -- a
        # github_issue reference spelled with a leading "#" (or leading
        # zeros) is valid per parse_submission_id() but is NOT the
        # canonical persisted form; persisted evidence must already be
        # canonical.
        records = [{"exhibition_id": "ex-1", "reattachment_evidence": [_entry(submission_id="github_issue:#1")]}]
        with self.assertRaises(MalformedReattachmentEvidenceError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_explicit_null_reattachment_evidence_rejected(self):
        # Round 5 review: "Scan currently treats explicit null
        # reattachment_evidence as absent" -- an explicitly-present key with
        # value None must raise, not be silently treated as if the key were
        # never set at all.
        records = [{"exhibition_id": "ex-1", "reattachment_evidence": None}]
        with self.assertRaises(MalformedReattachmentEvidenceError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_repo_mismatch_rejected(self):
        records = [{"exhibition_id": "ex-1", "reattachment_evidence": [_entry(repo="someone/else")]}]
        with self.assertRaises(MalformedReattachmentEvidenceError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_missing_creation_evidence_block_rejected(self):
        entry = _entry()
        del entry["creation_evidence"]
        records = [{"exhibition_id": "ex-1", "reattachment_evidence": [entry]}]
        with self.assertRaises(MalformedReattachmentEvidenceError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_creation_evidence_missing_event_id_rejected(self):
        entry = _entry()
        entry["creation_evidence"] = {"creation_action_kind": "k"}
        records = [{"exhibition_id": "ex-1", "reattachment_evidence": [entry]}]
        with self.assertRaises(MalformedReattachmentEvidenceError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_missing_approval_evidence_block_rejected(self):
        entry = _entry()
        del entry["approval_evidence"]
        records = [{"exhibition_id": "ex-1", "reattachment_evidence": [entry]}]
        with self.assertRaises(MalformedReattachmentEvidenceError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_approval_evidence_missing_event_id_rejected(self):
        entry = _entry()
        entry["approval_evidence"] = {}
        records = [{"exhibition_id": "ex-1", "reattachment_evidence": [entry]}]
        with self.assertRaises(MalformedReattachmentEvidenceError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_malformed_entry_is_never_silently_skipped(self):
        # A well-formed entry followed by a malformed one must still raise
        # -- the prior, buggy revision of this scan used `continue` on a
        # malformed entry instead of failing closed.
        records = [{
            "exhibition_id": "ex-1",
            "reattachment_evidence": [_entry(), {"not": "well-formed"}],
        }]
        with self.assertRaises(MalformedReattachmentEvidenceError):
            scan_reattachment_events(records, expected_repo=REPO)


class RegistryInternalConflictTests(unittest.TestCase):
    def test_same_submission_id_bound_to_two_different_targets_rejected(self):
        records = [
            {"exhibition_id": "ex-1", "reattachment_evidence": [_entry(submission_id="github_issue:1")]},
            {"exhibition_id": "ex-2", "reattachment_evidence": [_entry(submission_id="github_issue:1", creation_event_id="evt-2", approval_event_id="appr-2")]},
        ]
        with self.assertRaises(ReattachmentEvidenceConflictError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_same_creation_event_id_bound_to_two_different_submissions_rejected(self):
        records = [
            {"exhibition_id": "ex-1", "reattachment_evidence": [_entry(submission_id="github_issue:1", creation_event_id="shared-evt", approval_event_id="appr-1")]},
            {"exhibition_id": "ex-1", "reattachment_evidence": [_entry(submission_id="github_issue:2", creation_event_id="shared-evt", approval_event_id="appr-2")]},
        ]
        with self.assertRaises(ReattachmentEvidenceConflictError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_same_approval_event_id_bound_to_two_different_submissions_rejected(self):
        records = [
            {"exhibition_id": "ex-1", "reattachment_evidence": [_entry(submission_id="github_issue:1", creation_event_id="evt-1", approval_event_id="shared-appr")]},
            {"exhibition_id": "ex-1", "reattachment_evidence": [_entry(submission_id="github_issue:2", creation_event_id="evt-2", approval_event_id="shared-appr")]},
        ]
        with self.assertRaises(ReattachmentEvidenceConflictError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_same_submission_id_repeated_with_matching_target_still_rejected(self):
        # Round 5 review: "duplicate same-submission entries" -- the prior
        # revision only raised when a repeat's target DIFFERED; a repeat
        # with a MATCHING target must now raise too, since a legitimate
        # writer never persists two entries for one submission_id.
        records = [{
            "exhibition_id": "ex-1",
            "reattachment_evidence": [
                _entry(submission_id="github_issue:1", creation_event_id="evt-1", approval_event_id="appr-1"),
                _entry(submission_id="github_issue:1", creation_event_id="evt-1", approval_event_id="appr-1"),
            ],
        }]
        with self.assertRaises(ReattachmentEvidenceConflictError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_event_id_reused_across_roles_rejected(self):
        # Round 5 review: "role-specific maps still permit creation event
        # reused as approval event or vice versa" -- the same event_id
        # string must collide even when first seen as a creation_event_id
        # and reused as a DIFFERENT entry's approval_evidence.event_id.
        records = [
            {"exhibition_id": "ex-1", "reattachment_evidence": [
                _entry(submission_id="github_issue:1", creation_event_id="shared-id", approval_event_id="appr-1"),
            ]},
            {"exhibition_id": "ex-2", "reattachment_evidence": [
                _entry(submission_id="github_issue:2", creation_event_id="evt-2", approval_event_id="shared-id"),
            ]},
        ]
        with self.assertRaises(ReattachmentEvidenceConflictError):
            scan_reattachment_events(records, expected_repo=REPO)

    def test_conflict_is_never_silently_resolved_by_last_write_wins(self):
        # The prior, buggy revision of this scan built its maps with plain
        # dict assignment, so a repeated key silently kept whichever entry
        # it saw last instead of raising. Three records sharing the same
        # submission_id across three different targets must still raise,
        # not silently settle on the third target.
        records = [
            {"exhibition_id": "ex-1", "reattachment_evidence": [_entry(submission_id="github_issue:1", creation_event_id="evt-1", approval_event_id="appr-1")]},
            {"exhibition_id": "ex-2", "reattachment_evidence": [_entry(submission_id="github_issue:1", creation_event_id="evt-2", approval_event_id="appr-2")]},
            {"exhibition_id": "ex-3", "reattachment_evidence": [_entry(submission_id="github_issue:1", creation_event_id="evt-3", approval_event_id="appr-3")]},
        ]
        with self.assertRaises(ReattachmentEvidenceConflictError):
            scan_reattachment_events(records, expected_repo=REPO)


if __name__ == "__main__":
    unittest.main()
