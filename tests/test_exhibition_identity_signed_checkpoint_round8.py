"""Round 8 (owner-directed): implements and adversarially tests the
signed-checkpoint prototype proposed, but never built, in
docs/discovery/signed-checkpoint-provenance-design-round7.md. Round 7
found three real, demonstrated bypasses against
_scan_registry_for_malformed_duplicate_resolution_evidence() alone:
tamper+rehash, truncate-to-reuse, and fully fabricated history -- plus a
fourth (restore-after-revert) that wasn't even classifiable as an attack
by that content-only scan. This file proves, against the real
scripts/exhibition_identity_signed_checkpoint.py implementation (no
mocking), that an independent signed-checkpoint chain closes all four,
while separately confirming rollback, chain-tampering, and atomic-write
crash recovery behave as the design requires.

Every key below is generated fresh per test (Ed25519Private/PublicKey.
generate()) and discarded -- never a real or persisted key. FENCED FROM
PRODUCTION: nothing here touches the real exhibition_identity_registry.json,
git, or transaction()."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from scripts.exhibition_identity_creation_evidence import _registry_snapshot_hash
from scripts.exhibition_identity_signed_checkpoint import (
    CheckpointChainMismatchError,
    CheckpointDigestMismatchError,
    CheckpointDomainMismatchError,
    CheckpointRollbackError,
    CheckpointSignatureInvalidError,
    NoTrustedCheckpointAvailableError,
    SignerDigestMismatchError,
    TrustedCheckpointPin,
    append_checkpoint_durably,
    checkpoint_hash,
    load_checkpoints,
    sign_checkpoint,
    verify_registry_against_checkpoint_history,
)

FIELDS = {
    "museum": "honggah", "title_zh": "測試展覽", "title_en": "Test Show",
    "dates": "2026.01.01 – 2026.02.01",
}


def _record(exhibition_id):
    return dict(FIELDS, exhibition_id=exhibition_id)


class CheckpointStructuralBindingTests(unittest.TestCase):
    """The 5 required fields (registry_digest, seq, prev_checkpoint_hash,
    policy_version, domain) must all be bound INTO the signed bytes --
    not side-channel metadata a tamperer could alter without breaking
    the signature."""

    def test_every_required_field_is_present_and_bound_into_the_signature(self):
        key = Ed25519PrivateKey.generate()
        records = [_record("e0")]
        signed = sign_checkpoint(
            key, key_id="k1", seq=1, records=records, prev_checkpoint=None, policy_version="v1",
        )
        checkpoint = signed["checkpoint"]
        for field in ("seq", "registry_digest", "prev_checkpoint_hash", "policy_version", "domain"):
            self.assertIn(field, checkpoint)

        verify_registry_against_checkpoint_history(records, [signed], key.public_key())  # sanity: passes clean

        for field, bad_value in (
            ("seq", 999),
            ("registry_digest", "0" * 64),
            ("prev_checkpoint_hash", "tampered"),
            ("policy_version", "v2-tampered"),
            ("domain", "different-domain"),
        ):
            mutated = dict(signed, checkpoint=dict(checkpoint, **{field: bad_value}))
            with self.assertRaises((CheckpointSignatureInvalidError, CheckpointDomainMismatchError)):
                verify_registry_against_checkpoint_history(records, [mutated], key.public_key())


class SignerRefusesArbitraryUnverifiedHistoryTests(unittest.TestCase):
    """Critical constraint: the signer must independently recompute the
    registry digest itself, never trust a caller-supplied one."""

    def test_signer_rejects_a_mismatched_caller_supplied_digest_and_signs_nothing(self):
        key = Ed25519PrivateKey.generate()
        records = [_record("e0")]
        real_digest = _registry_snapshot_hash(records)
        fake_digest = "f" * 64
        self.assertNotEqual(real_digest, fake_digest)

        with self.assertRaises(SignerDigestMismatchError):
            sign_checkpoint(
                key, key_id="k1", seq=1, records=records, prev_checkpoint=None,
                policy_version="v1", claimed_registry_digest=fake_digest,
            )

    def test_signer_accepts_a_caller_supplied_digest_that_happens_to_match_reality(self):
        key = Ed25519PrivateKey.generate()
        records = [_record("e0")]
        real_digest = _registry_snapshot_hash(records)
        signed = sign_checkpoint(
            key, key_id="k1", seq=1, records=records, prev_checkpoint=None,
            policy_version="v1", claimed_registry_digest=real_digest,
        )
        self.assertEqual(signed["checkpoint"]["registry_digest"], real_digest)


class RollbackRejectionTests(unittest.TestCase):
    """Attack: present an OLDER, validly-signed checkpoint as the new
    'latest trusted' -- must be rejected even though it is genuinely
    signed."""

    def test_pin_rejects_an_older_checkpoint_presented_after_a_newer_one_is_already_pinned(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        cp2 = sign_checkpoint(key, key_id="k1", seq=2, records=[e0, e1], prev_checkpoint=cp1["checkpoint"], policy_version="v1")

        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)
        pin.pin(cp2)
        self.assertEqual(pin.pinned_seq, 2)

        with self.assertRaises(CheckpointRollbackError):
            pin.pin(cp1)  # genuinely signed, but older than what's already pinned
        self.assertEqual(pin.pinned_seq, 2)  # pin did not move

    def test_pin_rejects_a_checkpoint_with_a_broken_chain_link(self):
        key = Ed25519PrivateKey.generate()
        other_key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        # cp2 claims to chain from a DIFFERENT (unrelated) checkpoint, not
        # cp1 -- policy_version deliberately differs so its checkpoint
        # content (and therefore its checkpoint_hash()) is NOT merely a
        # coincidental duplicate of cp1's.
        unrelated_cp = sign_checkpoint(other_key, key_id="k2", seq=1, records=[e0], prev_checkpoint=None, policy_version="unrelated-v9")
        cp2_broken_chain = sign_checkpoint(
            key, key_id="k1", seq=2, records=[e0, e1], prev_checkpoint=unrelated_cp["checkpoint"], policy_version="v1",
        )

        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)
        with self.assertRaises(CheckpointChainMismatchError):
            pin.pin(cp2_broken_chain)


class TruncationReuseAttackClosedTests(unittest.TestCase):
    """Round 7 attack 3, closed: truncating the record that exposed a
    stolen/conflicting payload no longer makes it authenticate, because
    the independently-signed checkpoint still points at the ORIGINAL,
    longer prefix."""

    def test_truncating_the_exposing_record_is_now_detected(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        stolen_payload = {
            "resolution": "confirmed_new", "candidate_ids": ["e0"],
            "registry_snapshot_hash": _registry_snapshot_hash([e0]),
        }
        e1_genuine_owner = dict(e0, exhibition_id="e1", duplicate_resolution_evidence=dict(stolen_payload))
        e2_thief = dict(e0, exhibition_id="e2", duplicate_resolution_evidence=dict(stolen_payload))

        full_registry = [e0, e1_genuine_owner, e2_thief]
        cp_full = sign_checkpoint(key, key_id="k1", seq=3, records=full_registry, prev_checkpoint=None, policy_version="v1")
        verify_registry_against_checkpoint_history(full_registry, [cp_full], key.public_key())  # genuine: passes

        truncated = [e0, e2_thief]  # e1 removed; e2 now sits right after e0 -- round 7's invisible theft
        with self.assertRaises(CheckpointDigestMismatchError):
            verify_registry_against_checkpoint_history(truncated, [cp_full], key.public_key())


class TamperPlusRehashAttackClosedTests(unittest.TestCase):
    """Round 7 attack 2b, closed: tampering a historical record's content
    and recomputing its dependent in-file registry_snapshot_hash to
    match no longer helps, because the INDEPENDENTLY signed checkpoint
    for that seq still holds the hash of the ORIGINAL, untampered
    content -- recomputing the digest against the tampered records now
    mismatches the signature, which the attacker cannot forge."""

    def test_tampering_a_checkpointed_record_is_now_detected_even_after_rehashing(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")

        registry = [e0, e1]
        verify_registry_against_checkpoint_history(registry, [cp1], key.public_key())  # genuine: passes

        tampered_e0 = dict(e0, title_zh="竄改後的標題")
        # Attacker also rewrites e1's in-file registry_snapshot_hash to
        # match the tampered content -- this is exactly what let round
        # 7's attack 2b pass the content-only scan with zero exceptions.
        tampered_e1 = dict(
            e1,
            duplicate_resolution_evidence={
                "resolution": "confirmed_new", "candidate_ids": ["e0"],
                "registry_snapshot_hash": _registry_snapshot_hash([tampered_e0]),
            },
        )
        tampered_registry = [tampered_e0, tampered_e1]

        with self.assertRaises(CheckpointDigestMismatchError):
            verify_registry_against_checkpoint_history(tampered_registry, [cp1], key.public_key())


class FullyFabricatedHistoryAttackClosedTests(unittest.TestCase):
    """Round 7 attack 5, closed: a fully fabricated, internally self-
    consistent history has zero genuine checkpoints ever signed for it
    -- the absence of ANY matching checkpoint is itself the detection
    signal, distinct from (and strictly stronger than) round 7's
    'no exception raised.'"""

    def test_fabricated_history_with_no_checkpoints_at_all_fails_closed(self):
        e_fake0 = _record("ghost-0")
        e_fake1 = dict(
            _record("ghost-1"),
            duplicate_resolution_evidence={
                "resolution": "confirmed_new", "candidate_ids": ["ghost-0"],
                "registry_snapshot_hash": _registry_snapshot_hash([e_fake0]),
            },
        )
        fabricated_history = [e_fake0, e_fake1]

        with self.assertRaises(NoTrustedCheckpointAvailableError):
            verify_registry_against_checkpoint_history(fabricated_history, [], Ed25519PrivateKey.generate().public_key())

    def test_unavailable_checkpoint_store_and_fabricated_history_fail_identically(self):
        """Explicit confirmation that 'cannot verify' (empty list, e.g.
        because the independent store was unreachable) and 'fabricated
        history with no real checkpoint' both raise the SAME error --
        the verifier cannot and must not distinguish 'I have no evidence
        because none exists' from 'I have no evidence because the store
        is down' in a way that lets either one default to acceptance."""
        with self.assertRaises(NoTrustedCheckpointAvailableError):
            verify_registry_against_checkpoint_history([_record("e0")], [], Ed25519PrivateKey.generate().public_key())


class RestoreAfterRevertNowDetectedTests(unittest.TestCase):
    """Round 7 attack 4: the content-only scan found this genuinely
    INVISIBLE (the two final registries were byte-for-byte identical,
    nothing to even classify as an attack). A checkpoint chain makes it
    detectable, because a checkpoint signed over the REVERTED branch's
    state no longer matches the final, restored-and-diverged records at
    that same seq."""

    def test_restore_then_remint_is_detected_via_the_reverted_checkpoint(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1_reverted = _record("e1-reverted")
        e1_new = _record("e1-new")

        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        # Branch A: e1_reverted is minted and checkpointed...
        cp2_over_reverted_branch = sign_checkpoint(
            key, key_id="k1", seq=2, records=[e0, e1_reverted], prev_checkpoint=cp1["checkpoint"], policy_version="v1",
        )
        # ...then reverted, and e1_new is minted directly against [e0] instead.
        final_after_restore = [e0, e1_new]

        # Round 7's own finding: content-only, this is indistinguishable
        # from a history that never branched at all.
        final_without_any_branch = [e0, e1_new]
        self.assertEqual(final_after_restore, final_without_any_branch)

        # But the checkpoint chain DOES tell them apart: cp1 still
        # matches (both branches share [e0]), cp2 does not, because it
        # was genuinely signed over e1_reverted, not e1_new.
        verify_registry_against_checkpoint_history([e0], [cp1], key.public_key())  # cp1 alone: fine
        with self.assertRaises(CheckpointDigestMismatchError):
            verify_registry_against_checkpoint_history(
                final_after_restore, [cp1, cp2_over_reverted_branch], key.public_key(),
            )


class AtomicFailureAndRecoveryTests(unittest.TestCase):
    """A crash mid-write must never leave a half-written checkpoint that
    gets treated as valid, and recovery afterward must be well-defined
    (the next real write succeeds and produces a correct final state)."""

    def test_crash_mid_write_leaves_a_stray_tmp_file_that_is_never_read_as_valid_state(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")

        with TemporaryDirectory() as tmpdir:
            ledger_path = Path(tmpdir) / "checkpoints.json"
            append_checkpoint_durably(ledger_path, cp1)
            self.assertEqual(load_checkpoints(ledger_path), [cp1])

            # Simulate a crash BETWEEN the tmp-file write and os.replace():
            # hand-plant a corrupt/partial .tmp file directly, bypassing
            # append_checkpoint_durably() entirely, exactly as a real
            # crash would leave one behind.
            stray_tmp = ledger_path.with_name(ledger_path.name + ".tmp")
            stray_tmp.write_text('{"checkpoint": {"seq": 999, "registry_d', encoding="utf-8")  # deliberately truncated/invalid JSON

            # The reader must still see only the last GOOD state -- the
            # stray .tmp is never consulted.
            self.assertEqual(load_checkpoints(ledger_path), [cp1])

            # Recovery: the next real, successful write must still work
            # correctly and must not be corrupted by the stray .tmp file
            # sitting alongside it.
            e1 = _record("e1")
            cp2 = sign_checkpoint(key, key_id="k1", seq=2, records=[e0, e1], prev_checkpoint=cp1["checkpoint"], policy_version="v1")
            append_checkpoint_durably(ledger_path, cp2)

            final = load_checkpoints(ledger_path)
            self.assertEqual(final, [cp1, cp2])
            verify_registry_against_checkpoint_history([e0, e1], final, key.public_key())

    def test_load_checkpoints_on_a_missing_file_returns_empty_not_an_error(self):
        with TemporaryDirectory() as tmpdir:
            missing_path = Path(tmpdir) / "does-not-exist.json"
            self.assertEqual(load_checkpoints(missing_path), [])


class GenesisCheckpointTests(unittest.TestCase):
    """checkpoint #0's prev_checkpoint_hash is the literal sentinel, not
    a hash of anything -- the bootstrap-trust boundary documented on the
    module itself."""

    def test_genesis_checkpoint_uses_the_sentinel_prev_hash(self):
        key = Ed25519PrivateKey.generate()
        cp0 = sign_checkpoint(key, key_id="k1", seq=0, records=[], prev_checkpoint=None, policy_version="v1")
        self.assertEqual(cp0["checkpoint"]["prev_checkpoint_hash"], "genesis")
        # checkpoint_hash() of the genesis checkpoint is still a real,
        # well-defined value usable as the NEXT checkpoint's chain link.
        self.assertTrue(checkpoint_hash(cp0["checkpoint"]))


if __name__ == "__main__":
    unittest.main()
