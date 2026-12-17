"""Round 7 (owner-directed adversarial follow-up to round 6's
Forged/Stale/ConflictingDuplicateResolutionEvidenceError fix in
scripts/exhibition_identity_creation_evidence.py): round 6 closed the
specific exploit where a hand-fabricated candidate_ids/registry_snapshot_hash
pair passed shape-only validation. That fix authenticates evidence against
`records[:index]` -- the REGISTRY STATE _scan_registry_for_malformed_
duplicate_resolution_evidence() IS HANDED AT CALL TIME. It has no memory of
any PRIOR call, no external reference point, and no notion of "this exact
byte sequence is the one the registry truly held yesterday" versus "this is
just whatever list of dicts Python happens to be holding right now". Round 7
asks, concretely rather than hypothetically: what actually happens if that
in-memory list is not what it claims to be?

Five scenarios, each with a real, executed test against the real function
(no mocking of _scan_registry_for_malformed_duplicate_resolution_evidence or
_registry_snapshot_hash) -- a test proving an attack SUCCEEDS against
current code is as valid a result here as one proving it fails; this file
is adversarial reconnaissance, not a demand that everything pass.

FENCED FROM PRODUCTION, same as every other file in this pipeline: bare
in-memory record lists only, no git/transaction(), no real
exhibition_identity_registry.json, no production write, no flag activation.

See docs/discovery/signed-checkpoint-provenance-design-round7.md for what
these five findings imply about the two limitations documented on
_scan_registry_for_malformed_duplicate_resolution_evidence's own docstring
(append-order dependency; caller-supplied `source` trust), and for the
design-only (not implemented) proposal that would close them."""
import unittest

from scripts.exhibition_identity_creation_evidence import (
    ConflictingDuplicateResolutionEvidenceError,
    ForgedDuplicateResolutionEvidenceError,
    _registry_snapshot_hash,
    _scan_registry_for_malformed_duplicate_resolution_evidence as _scan,
)

FIELDS_A = {
    "museum": "honggah", "title_zh": "測試展覽", "title_en": "Test Show",
    "dates": "2026.01.01 – 2026.02.01",
}


def _record(exhibition_id, evidence=None):
    rec = dict(FIELDS_A, exhibition_id=exhibition_id)
    if evidence is not None:
        rec["duplicate_resolution_evidence"] = evidence
    return rec


class RegistryReorderAttackTests(unittest.TestCase):
    """Attack 1: records physically REORDERED (not appended/removed) after
    genuine evidence was persisted against the original order."""

    def test_reorder_turns_genuine_evidence_into_a_false_forged_rejection(self):
        """e0, e1 where e1's evidence genuinely authenticates records[:1]
        (the real state right before e1 was appended). Swapping the two
        records' physical order -- e1 now first, e0 second -- changes what
        records[:index] MEANS for e1's new index (0), even though neither
        record's own content or exhibition_id changed. The real, honestly-
        computed evidence is misclassified as forged: reorder does not get
        silently accepted, but it also does not fail with any message that
        points at "reorder" -- it looks identical to a genuine forgery."""
        e0 = _record("e0")
        e1 = _record(
            "e1",
            evidence={
                "resolution": "confirmed_new",
                "candidate_ids": ["e0"],
                "registry_snapshot_hash": _registry_snapshot_hash([e0]),
            },
        )
        self.assertIsNone(_scan([e0, e1]))  # genuine order: authenticates cleanly

        reordered = [e1, e0]  # physically swapped; same two dicts, same content
        with self.assertRaises(ForgedDuplicateResolutionEvidenceError):
            _scan(reordered)


class RegistryTamperingAttackTests(unittest.TestCase):
    """Attack 2: a historical record's CONTENT altered in place, same
    position, same exhibition_id -- does tampering let an attacker
    retroactively manufacture evidence that looks authentic?"""

    def test_tampering_an_earlier_record_breaks_later_genuine_evidence(self):
        """e1's evidence was honestly computed against the real content of
        e0 at mint time. Changing e0's title_zh afterward -- same
        exhibition_id, same position, nothing about e1 itself touched --
        changes _registry_snapshot_hash(records[:1]), because the hash is
        over the full JSON content of prior records, not just their ids.
        Tampering with history BREAKS the chain rather than silently
        manufacturing a new "authentic" past: the result is the same
        false-forged misclassification as reorder, not a successful forge."""
        e0 = _record("e0")
        e1 = _record(
            "e1",
            evidence={
                "resolution": "confirmed_new",
                "candidate_ids": ["e0"],
                "registry_snapshot_hash": _registry_snapshot_hash([e0]),
            },
        )
        self.assertIsNone(_scan([e0, e1]))

        tampered_e0 = dict(e0, title_zh="竄改後的標題")  # same id, same position
        with self.assertRaises(ForgedDuplicateResolutionEvidenceError):
            _scan([tampered_e0, e1])

    def test_tampering_plus_recomputing_the_hash_is_a_successful_forge(self):
        """The real attack is not tampering ALONE -- shown above to break,
        not help -- but tampering PLUS recomputing the dependent hash to
        match. Anyone with enough write access to edit e0's content in
        place also has enough write access to recompute and persist a
        matching registry_snapshot_hash on e1. Once both are rewritten
        consistently, the scan has no way to tell this apart from genuine
        history -- it is not a shape/logic bug, it is the literal
        boundary of a scan that only ever checks internal self-consistency
        of whatever bytes it is handed."""
        e0 = _record("e0")
        tampered_e0 = dict(e0, title_zh="竄改後的標題")
        e1 = _record(
            "e1",
            evidence={
                "resolution": "confirmed_new",
                "candidate_ids": ["e0"],
                # Recomputed against the TAMPERED content, not the original.
                "registry_snapshot_hash": _registry_snapshot_hash([tampered_e0]),
            },
        )
        self.assertIsNone(_scan([tampered_e0, e1]))  # passes cleanly -- no exception


class RegistryTruncationAttackTests(unittest.TestCase):
    """Attack 3: records REMOVED from history. The interesting case is not
    "does truncation break genuine evidence" (it does, same mechanism as
    tampering, via the hash) but "does removing the ONE record that would
    have exposed a conflict let stolen evidence authenticate elsewhere"."""

    def test_truncating_the_conflicting_owner_record_lets_stolen_evidence_authenticate(self):
        """e1 holds a GENUINE payload (correctly authenticates its own
        real position, records[:1] == [e0]). e2 holds a byte-for-byte
        COPY of that exact payload, attached to the wrong record -- with
        all three present this is caught immediately as
        ConflictingDuplicateResolutionEvidenceError (round 6's conflict
        check runs before historical authentication, specifically because
        two records can never genuinely share one real past moment).

        Truncate e1 out of the registry entirely. e2's copied payload is
        now the ONLY copy left, so the conflict check has nothing to
        compare it against. Worse: e2 has SHIFTED to index 1 (right after
        e0) now that e1 is gone -- and the stolen payload's candidate_ids
        (["e0"]) and registry_snapshot_hash (hash of [e0]) now genuinely
        match e2's NEW real position. The scan passes with ZERO exceptions:
        truncating the one record that exposed the theft makes the stolen
        evidence retroactively, genuinely authentic for its new position."""
        e0 = _record("e0")
        stolen_payload = {
            "resolution": "confirmed_new",
            "candidate_ids": ["e0"],
            "registry_snapshot_hash": _registry_snapshot_hash([e0]),
        }
        e1_genuine_owner = _record("e1", evidence=dict(stolen_payload))
        e2_thief = _record("e2", evidence=dict(stolen_payload))

        with self.assertRaises(ConflictingDuplicateResolutionEvidenceError):
            _scan([e0, e1_genuine_owner, e2_thief])

        truncated = [e0, e2_thief]  # e1 removed; e2 now sits right after e0
        self.assertIsNone(_scan(truncated))  # the theft is now invisible


class RegistryRestoreAttackTests(unittest.TestCase):
    """Attack 4: registry restored from an earlier backup after a mint
    happened and was later reverted. Does the validator detect the
    discontinuity, or is a restored-then-continued history indistinguishable
    from one that simply never branched?"""

    def test_restore_then_remint_is_byte_for_byte_indistinguishable_from_no_branch_ever_existing(self):
        """Branch A: mint e1_reverted after e0, then "restore from backup"
        by discarding it and minting a totally different e1_new against
        the restored [e0] state. Branch B: never mint e1_reverted at all,
        just mint e1_new directly against [e0]. The scan's verdict on the
        FINAL [e0, e1_new] registry is identical either way, because
        e1_reverted's brief, real existence left no trace anywhere in
        [e0, e1_new]'s own content for a content-only scan to notice --
        there is no discontinuity marker to detect because nothing records
        that a branch was ever taken."""
        e0 = _record("e0")

        # Branch A: a mint that gets reverted, then a fresh mint on the restore.
        e1_reverted = _record("e1-reverted")  # existed briefly, no evidence needed
        branch_a_backup = [e0]  # "restore point" captured before the revert
        e1_new_after_restore = _record(
            "e1-new",
            evidence={
                "resolution": "confirmed_new",
                "candidate_ids": ["e0"],
                "registry_snapshot_hash": _registry_snapshot_hash(branch_a_backup),
            },
        )
        final_after_restore = [e0, e1_new_after_restore]

        # Branch B: e1_reverted never happened; e1-new minted straight off [e0].
        final_without_any_branch = [e0, e1_new_after_restore]

        self.assertIsNone(_scan(final_after_restore))
        self.assertIsNone(_scan(final_without_any_branch))
        self.assertEqual(final_after_restore, final_without_any_branch)
        # e1_reverted is a complete no-op as far as the final, persisted
        # registry and this scan are concerned -- restore discontinuity is
        # invisible, not merely hard to detect.
        del e1_reverted


class FullyFabricatedHistoryAttackTests(unittest.TestCase):
    """Attack 5: someone with direct file-level write access to the
    registry crafts an entirely fabricated but internally self-consistent
    history from scratch -- not one bad evidence dict dropped into real
    history, but a whole fake history where every evidence dict correctly
    authenticates against every other fake record. Is file-level integrity
    of the registry itself inside this gate's threat model at all?"""

    def test_a_fully_fabricated_but_internally_consistent_history_passes_with_no_exception(self):
        """None of e_fake0/e_fake1/e_fake2 below were ever produced by
        build_add_mutate_with_evidence(), any approval, or any real
        GitHub event -- they are hand-typed dicts with hashes computed
        directly via the same public _registry_snapshot_hash() function an
        attacker with read access to this module could call themselves.
        The scan has no external ground truth (no real mint-time event
        log, no append-only audit trail outside this same JSON, no
        signature) to check any of it against -- it only ever verifies
        that the fabricated evidence is consistent WITH ITSELF. A perfectly
        self-consistent fabrication is, by construction, indistinguishable
        from genuine history to this function. This is not a bug in the
        round 6 fix; it is the literal boundary of what a content-only,
        single-file integrity scan can ever catch."""
        e_fake0 = _record("ghost-0")
        e_fake1 = _record(
            "ghost-1",
            evidence={
                "resolution": "confirmed_new",
                "candidate_ids": ["ghost-0"],
                "registry_snapshot_hash": _registry_snapshot_hash([e_fake0]),
            },
        )
        e_fake2 = _record(
            "ghost-2",
            evidence={
                "resolution": "confirmed_new",
                "candidate_ids": ["ghost-0", "ghost-1"],
                "registry_snapshot_hash": _registry_snapshot_hash([e_fake0, e_fake1]),
            },
        )
        fabricated_history = [e_fake0, e_fake1, e_fake2]
        self.assertIsNone(_scan(fabricated_history))  # no exception -- fully accepted


if __name__ == "__main__":
    unittest.main()
