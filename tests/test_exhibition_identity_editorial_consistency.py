"""Scratch/review-only tests for the editorial consistency scan (design doc section 6.1; owner GO 2026-12-13).

Invariant: a record carries `editorial_approval` IF AND ONLY IF its `create_request_id` is an `editorial:` id,
and every stamp is well-formed (batch_id, merge_commit, batch_sha256, merged_by, submission_id). Presence is
tested by key membership and types are validated -- an empty/None/malformed stamp must never pass through
bool coercion. Every git repository here is a disposable bare remote + clones; nothing real is written.
"""
import json
import subprocess
import unittest
from copy import deepcopy
from uuid import uuid4
from pathlib import Path

from scripts import exhibition_identity_editorial_pilot as pilot
from scripts.exhibition_identity_editorial_approval import (
    EditorialConsistencyError, build_batch_mint_mutate, scan_editorial_consistency, scan_registry_integrity)
from tests import test_exhibition_identity_editorial_approval_verification as proto

REPO_ROOT = Path(__file__).resolve().parent.parent
D64, C40 = "a" * 64, "b" * 40


def good(n=42, key="a", **over):
    bid = f"github_pr:{n}"
    rec = {"exhibition_id": f"id-{n}-{key}", "museum": "m", "title_zh": "t",
           "create_request_id": f"editorial:{bid}/{key}", "create_request_fingerprint": "f" * 64,
           "editorial_approval": {"batch_id": bid, "merge_commit": C40, "merged_by": "owner-login",
                                  "batch_sha256": D64, "submission_id": f"{bid}/{key}"}}
    rec.update(over)
    return rec


def with_stamp(rec, **fields):
    rec = deepcopy(rec)
    rec["editorial_approval"].update(fields)
    return rec


class ScanUnitTests(unittest.TestCase):
    def assert_violation(self, records, needle):
        with self.assertRaises(EditorialConsistencyError) as cm:
            scan_editorial_consistency(records)
        self.assertTrue(any(needle in v for v in cm.exception.violations), (needle, cm.exception.violations))

    def test_clean_cases_pass_and_input_is_not_mutated(self):
        legacy = {"exhibition_id": "old", "museum": "m", "title_zh": "t"}
        records = [legacy, good(42, "a"), good(42, "b"), good(43, "a")]
        records[3]["editorial_approval"]["merge_commit"] = "c" * 40
        before = deepcopy(records)
        self.assertIsNone(scan_editorial_consistency(records))
        self.assertEqual(records, before)
        self.assertIsNone(scan_editorial_consistency([]))

    def test_real_legacy_registry_passes_read_only(self):
        path = REPO_ROOT / "exhibition_identity_registry.json"
        before = path.read_bytes()
        records = json.loads(before.decode("utf-8"))["exhibitions"]
        self.assertGreater(len(records), 100)
        self.assertIsNone(scan_editorial_consistency(records))
        self.assertEqual(path.read_bytes(), before)

    def test_stamp_without_editorial_id_and_editorial_id_without_stamp(self):
        r = good()
        r["create_request_id"] = "manual:something"
        self.assert_violation([r], "is not an editorial: id")
        r = good()
        del r["editorial_approval"]
        self.assert_violation([r], "without editorial_approval")

    def test_empty_null_and_malformed_stamps_cannot_bypass_via_truthiness(self):
        for bad in (None, {}, [], "", 0, False, "x", 123, [1]):
            for cid in ("editorial:github_pr:42/a", "legacy-key"):
                with self.subTest(stamp=bad, create_request_id=cid):
                    r = good()
                    r["editorial_approval"], r["create_request_id"] = bad, cid
                    with self.assertRaises(EditorialConsistencyError):
                        scan_editorial_consistency([r])

    def test_stamp_field_and_type_validation(self):
        base = good()
        for f in ("batch_id", "merge_commit", "merged_by", "batch_sha256", "submission_id"):
            r = deepcopy(base)
            del r["editorial_approval"][f]
            self.assert_violation([r], f"editorial_approval.{f} missing")
            for wrong in (None, 5, "", "  ", ["x"]):
                self.assert_violation([with_stamp(base, **{f: wrong})], f"editorial_approval.{f} missing")

    def test_batch_id_digest_and_commit_formats(self):
        base = good()
        for b in ("github_pr:0", "pr:42", "github_pr:42\n", "github_pr:-1", "GITHUB_PR:42", "github_pr:42/x", "github_pr:12345678901"):
            self.assert_violation([with_stamp(base, batch_id=b)], "batch_id")
        for d in ("a" * 63, "A" * 64, "g" * 64, D64 + "\n", D64 + "0"):
            self.assert_violation([with_stamp(base, batch_sha256=d)], "batch_sha256")
        for c in ("b" * 39, "B" * 40, "z" * 40, C40 + "\n"):
            self.assert_violation([with_stamp(base, merge_commit=c)], "merge_commit")

    def test_request_id_must_match_stamp_batch_and_key(self):
        self.assert_violation([good(42, "a", create_request_id="editorial:github_pr:43/a")], "does not match")
        self.assert_violation([good(42, "a", create_request_id="editorial:github_pr:42/BAD KEY")], "does not match")
        self.assert_violation([with_stamp(good(42, "a"), submission_id="github_pr:42/zzz")], "submission_id")

    def test_cross_record_rules(self):
        a, b = good(42, "a"), with_stamp(good(42, "b"), batch_sha256="d" * 64)
        self.assert_violation([a, b], "disagree on batch_sha256")
        replay = [good(42, "a"), good(43, "a")]  # same merge_commit stamped on two batches
        self.assert_violation(replay, "replayed approval")

    def test_non_dict_record_and_non_list_registry(self):
        self.assert_violation([good(), "oops"], "not an object")
        for not_list in (None, {}, "x", 5):
            with self.assertRaises(EditorialConsistencyError):
                scan_editorial_consistency(not_list)

    def test_all_violations_are_reported_not_just_the_first(self):
        r1, r2 = good(42, "a"), good(44, "b")
        r1["create_request_id"] = "x"
        del r2["editorial_approval"]
        with self.assertRaises(EditorialConsistencyError) as cm:
            scan_editorial_consistency([r1, r2])
        self.assertGreaterEqual(len(cm.exception.violations), 2)


class MintWiringTests(unittest.TestCase):
    """The scan runs on both sides of the mutation, and always BEFORE the publication file is written."""

    def setUp(self):
        import tempfile
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.manual = Path(self._t.name) / "manual_exhibitions.json"
        proto.write_like_archive_job(self.manual, {"generated": "g", "exhibitions": []})
        self.manual_before = self.manual.read_bytes()
        self.items = proto.items_for(2, "w")
        self.approval = {"batch_id": "github_pr:50", "merge_commit": C40, "merged_by": "owner-login", "batch_sha256": D64}

    def mutate(self, approval=None):
        return build_batch_mint_mutate(self.items, approval or self.approval, self.manual, {},
                                       project=lambda mp, recs: proto.project_manual_real(mp, recs, None))

    def test_pre_mutation_scan_refuses_an_already_inconsistent_registry_before_anything_is_written(self):
        orphan = good(7, "z")
        del orphan["editorial_approval"]
        with self.assertRaises(EditorialConsistencyError):
            self.mutate()([orphan])
        self.assertEqual(self.manual.read_bytes(), self.manual_before, "publication untouched")

    def test_pre_mutation_scan_gives_a_typed_error_where_a_raw_keyerror_used_to_surface(self):
        # an `editorial:` record in THIS batch with no stamp used to hit r["editorial_approval"][...] -> KeyError
        orphan = good(50, "a")
        del orphan["editorial_approval"]
        with self.assertRaises(EditorialConsistencyError):
            self.mutate()([orphan])

    def test_post_mutation_scan_refuses_a_result_that_violates_the_invariant_before_publishing(self):
        bad_approval = dict(self.approval, batch_sha256="XYZ-not-hex")
        with self.assertRaises(EditorialConsistencyError) as cm:
            self.mutate(bad_approval)([])
        self.assertTrue(any("batch_sha256" in v for v in cm.exception.violations))
        self.assertEqual(self.manual.read_bytes(), self.manual_before, "publication NOT written when the result is inconsistent")

    def test_consistent_registry_still_mints(self):
        recs = self.mutate()([])
        self.assertEqual(len(recs), 2)
        self.assertIsNone(scan_editorial_consistency(recs))


class BatchFieldAndIntegrityTests(unittest.TestCase):
    """Owner GO 2026-12-13, fixes 1 and 2."""
    def violations(self, fn, records):
        with self.assertRaises(EditorialConsistencyError) as cm:
            fn(records)
        return cm.exception.violations

    def uuid_good(self, n=42, key="a", **over):
        rec = good(n, key, **over)
        rec.setdefault("exhibition_id", str(uuid4()))
        if "exhibition_id" not in over:
            rec["exhibition_id"] = str(uuid4())
        return rec

    # fix 1: one merge = one merge_commit and one merged_by per batch
    def test_same_batch_with_two_merge_commits_is_inconsistent(self):
        v = self.violations(scan_editorial_consistency,
                            [good(42, "a"), with_stamp(good(42, "b"), merge_commit="c" * 40)])
        self.assertTrue(any("disagree on merge_commit" in x for x in v), v)

    def test_same_batch_with_two_mergers_is_inconsistent(self):
        v = self.violations(scan_editorial_consistency,
                            [good(42, "a"), with_stamp(good(42, "b"), merged_by="someone-else")])
        self.assertTrue(any("disagree on merged_by" in x for x in v), v)

    def test_different_batches_may_have_different_commits_and_mergers(self):
        self.assertIsNone(scan_editorial_consistency(
            [good(42, "a"), with_stamp(good(43, "a"), merge_commit="c" * 40, merged_by="other")]))

    # fix 2: registry-wide identity invariants, reusing the existing validators
    def test_duplicate_missing_and_invalid_exhibition_ids(self):
        a = self.uuid_good(42, "a")
        dup = self.uuid_good(42, "b", exhibition_id=a["exhibition_id"])
        v = self.violations(scan_registry_integrity, [a, dup])
        self.assertTrue(any("duplicate exhibition_id" in x for x in v), v)
        missing = self.uuid_good(42, "c"); del missing["exhibition_id"]
        v = self.violations(scan_registry_integrity, [a, missing])
        self.assertTrue(any("missing or invalid" in x for x in v), v)
        v = self.violations(scan_registry_integrity, [self.uuid_good(42, "d", exhibition_id="not-a-uuid")])
        self.assertTrue(any("missing or invalid" in x for x in v), v)

    def test_duplicate_editorial_create_request_id_is_inconsistent(self):
        a, b = self.uuid_good(42, "a"), self.uuid_good(42, "a")  # same editorial:github_pr:42/a, different ids
        v = self.violations(scan_registry_integrity, [a, b])
        self.assertTrue(any("idempotency" in x for x in v), v)

    def test_orphan_fingerprint_is_inconsistent(self):
        a = self.uuid_good(42, "a"); del a["create_request_id"]; del a["editorial_approval"]
        v = self.violations(scan_registry_integrity, [a])
        self.assertTrue(any("idempotency" in x for x in v), v)

    def test_integrity_includes_the_editorial_scan_and_is_pure(self):
        recs = [self.uuid_good(42, "a"), with_stamp(self.uuid_good(42, "b"), merged_by="x")]
        before = deepcopy(recs)
        v = self.violations(scan_registry_integrity, recs)
        self.assertTrue(any("merged_by" in x for x in v), v)
        self.assertEqual(recs, before)
        clean = [self.uuid_good(42, "a"), self.uuid_good(42, "b"), with_stamp(self.uuid_good(43, "a"), merge_commit="c" * 40)]
        self.assertIsNone(scan_registry_integrity(clean))

    def test_real_registry_passes_the_integrity_scan_read_only(self):
        path = REPO_ROOT / "exhibition_identity_registry.json"
        before = path.read_bytes()
        records = json.loads(before.decode("utf-8"))["exhibitions"]
        self.assertGreater(len(records), 100)
        self.assertIsNone(scan_registry_integrity(records))
        self.assertEqual(path.read_bytes(), before)


class PilotRemoteStateTests(proto._Guard):
    """`_remote_mint_status` must tell "the registry is wrong" (inconsistent) from "could not read" (unknown)."""
    BINDING = {"batch_id": "github_pr:42", "items": 1, "batch_sha256": D64}

    def setUp(self):
        super().setUp()
        w = self.s.work
        proto.write_like_archive_job(w / "manual_exhibitions.json", {"generated": "g", "exhibitions": [proto.ROW_UNRELATED]})
        proto.write_like_archive_job(w / "archive.json", {"exhibitions": [proto.ROW_ARCHIVED]})
        proto.git(w, "add", "manual_exhibitions.json", "archive.json")
        proto.git(w, *proto.GIT_ID, "commit", "-m", "real-format seed")
        proto.git(w, "push")

    def push_registry_edit(self, edit):
        w = self.s.work
        doc = json.loads((w / "registry.json").read_text(encoding="utf-8"))
        edit(doc["exhibitions"])
        proto.atomic_write_json(w / "registry.json", doc)
        proto.git(w, "add", "registry.json")
        proto.git(w, *proto.GIT_ID, "commit", "-m", "edit registry")
        proto.git(w, "push")

    def test_clean_legacy_registry_is_absent_not_inconsistent(self):
        status, _ = pilot._remote_mint_status(self.s.clone("r1"), self.BINDING)
        self.assertEqual(status, "absent")

    def test_orphan_stamp_on_origin_main_is_inconsistent(self):
        def add(recs):
            r = deepcopy(recs[0])
            r["editorial_approval"] = {}          # empty stamp, legacy request id: must not be "absent"
            recs.append(dict(r, exhibition_id="orphan-1"))
        self.push_registry_edit(add)
        status, detail = pilot._remote_mint_status(self.s.clone("r2"), self.BINDING)
        self.assertEqual(status, "inconsistent")
        self.assertIn("editorial_approval", detail)

    def test_inconsistency_in_an_UNRELATED_batch_is_still_inconsistent(self):
        self.push_registry_edit(lambda recs: recs.append(good(99, "q", editorial_approval={"batch_id": "x"})))
        status, _ = pilot._remote_mint_status(self.s.clone("r3"), self.BINDING)
        self.assertEqual(status, "inconsistent")

    def test_unreadable_remote_is_unknown_never_inconsistent(self):
        clone = self.s.clone("r4")
        proto.git(clone, "remote", "set-url", "origin", str(clone / "does-not-exist.git"))
        status, detail = pilot._remote_mint_status(clone, self.BINDING)
        self.assertEqual(status, "unknown")
        self.assertIn("could not re-read", detail)

    def test_verify_remote_raises_the_distinct_inconsistent_error_not_push_outcome_unknown(self):
        self.push_registry_edit(lambda recs: recs.append(good(42, "a", editorial_approval=None)))
        with self.assertRaises(pilot.RemoteRegistryInconsistent) as cm:
            pilot._verify_remote(self.s.clone("r5"), self.BINDING, [{"exhibition_id": "id-42-a"}])
        self.assertNotIsInstance(cm.exception, pilot.PushOutcomeUnknown)
        self.assertIsInstance(cm.exception, EditorialConsistencyError)

    def test_duplicate_exhibition_id_or_create_request_id_on_origin_main_is_inconsistent_not_unknown(self):
        def dup_id(recs):
            recs.append(dict(recs[0]))
        self.push_registry_edit(dup_id)
        status, detail = pilot._remote_mint_status(self.s.clone("r6"), self.BINDING)
        self.assertEqual(status, "inconsistent", detail)
        self.assertIn("duplicate exhibition_id", detail)

    def test_missing_exhibition_id_on_origin_main_is_inconsistent(self):
        def drop(recs):
            r = dict(recs[0]); r.pop("exhibition_id"); recs.append(r)
        self.push_registry_edit(drop)
        status, _ = pilot._remote_mint_status(self.s.clone("r7"), self.BINDING)
        self.assertEqual(status, "inconsistent")

    def test_two_merge_commits_in_one_batch_on_origin_main_is_inconsistent(self):
        def add(recs):
            a, b = good(42, "a"), with_stamp(good(42, "b"), merge_commit="c" * 40)
            a["exhibition_id"], b["exhibition_id"] = str(uuid4()), str(uuid4())
            recs.extend([a, b])
        self.push_registry_edit(add)
        status, detail = pilot._remote_mint_status(self.s.clone("r8"), self.BINDING)
        self.assertEqual(status, "inconsistent")
        self.assertIn("merge_commit", detail)


if __name__ == "__main__":
    unittest.main()
