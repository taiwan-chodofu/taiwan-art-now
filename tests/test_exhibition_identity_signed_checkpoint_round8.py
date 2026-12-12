"""Round 8 (owner-directed), round-8-fix (owner code review): implements
and adversarially tests the signed-checkpoint prototype proposed in
docs/discovery/signed-checkpoint-provenance-design-round7.md, THEN fixes
two real gaps the owner's own independent review found in the first
round-8 implementation:

  Gap 1: verify_registry_against_checkpoint_history() accepted a
  caller-selected OLD, internally-consistent chain with no comparison
  against an independently-pinned LATEST trusted checkpoint at all --
  a genuinely-signed-but-stale sub-chain passed clean.

  Gap 2: it accepted UNSIGNED TRAILING RECORDS -- registry entries
  appended after the last checkpoint's covered seq, with nothing
  signing them, sailed through unchecked.

This file proves, against the real
scripts/exhibition_identity_signed_checkpoint.py implementation (no
mocking): both original gaps are closed, round 7's four attacks are
still closed, and the additional owner-directed hardening (genesis/
monotonicity, policy/key binding, defensive pin copies, durable pin
state across a simulated restart, and the signer itself refusing to
extend an un-pin-authorized history) all behave as required.

Every key below is generated fresh per test (Ed25519Private/PublicKey.
generate()) and discarded -- never a real or persisted key. FENCED FROM
PRODUCTION: nothing here touches the real exhibition_identity_registry.json,
git, or transaction()."""
import json
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from scripts.exhibition_identity_creation_evidence import _registry_snapshot_hash
from scripts.exhibition_identity_signed_checkpoint import (
    CheckpointChainMismatchError,
    CheckpointDigestMismatchError,
    CheckpointDomainMismatchError,
    CheckpointKeyMismatchError,
    CheckpointPolicyMismatchError,
    CheckpointRollbackError,
    CheckpointSequenceError,
    CheckpointSignatureInvalidError,
    NoTrustedCheckpointAvailableError,
    PendingAppendAuthorizationError,
    SignerDigestMismatchError,
    StaleCheckpointChainError,
    TrustedCheckpointPin,
    TrustedPinRecoveryFailedError,
    UnauthorizedCheckpointExtensionError,
    UnsignedTrailingRecordsError,
    UnverifiedHistoricalCheckpointError,
    append_checkpoint_durably,
    checkpoint_hash,
    load_checkpoints,
    sign_checkpoint,
    sign_checkpoint_operational,
    sign_pending_append_authorization,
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

        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(signed)
        verify_registry_against_checkpoint_history(records, [signed], key.public_key(), pin)  # sanity: passes clean

        for field, bad_value in (
            ("seq", 999),
            ("registry_digest", "0" * 64),
            ("prev_checkpoint_hash", "tampered"),
            ("policy_version", "v2-tampered"),
            ("domain", "different-domain"),
        ):
            mutated = dict(signed, checkpoint=dict(checkpoint, **{field: bad_value}))
            with self.assertRaises((CheckpointSignatureInvalidError, CheckpointDomainMismatchError)):
                verify_registry_against_checkpoint_history(records, [mutated], key.public_key(), pin)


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

    def test_pin_rejects_a_non_genesis_checkpoint_as_the_very_first_pin(self):
        """A pin cannot bootstrap itself from the MIDDLE of a history it
        never saw the start of."""
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        cp2_non_genesis = sign_checkpoint(
            key, key_id="k1", seq=2, records=[e0, e1], prev_checkpoint=cp1["checkpoint"], policy_version="v1",
        )
        pin = TrustedCheckpointPin(key.public_key())
        with self.assertRaises(CheckpointSequenceError):
            pin.pin(cp2_non_genesis)
        self.assertIsNone(pin.pinned_seq)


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
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp_full)
        verify_registry_against_checkpoint_history(full_registry, [cp_full], key.public_key(), pin)  # genuine: passes

        truncated = [e0, e2_thief]  # e1 removed; e2 now sits right after e0 -- round 7's invisible theft
        with self.assertRaises(CheckpointDigestMismatchError):
            verify_registry_against_checkpoint_history(truncated, [cp_full], key.public_key(), pin)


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
        # seq=2 covers BOTH e0 and e1 -- this test is about catching
        # tampering of already-checkpointed content, not about Gap 2's
        # unsigned-trailing-records case (that is covered separately by
        # Gap2UnsignedTrailingRecordsNoLongerAcceptedTests), so there
        # must be zero records left uncovered by cp1.
        cp1 = sign_checkpoint(key, key_id="k1", seq=2, records=[e0, e1], prev_checkpoint=None, policy_version="v1")

        registry = [e0, e1]
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)
        verify_registry_against_checkpoint_history(registry, [cp1], key.public_key(), pin)  # genuine: passes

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
            verify_registry_against_checkpoint_history(tampered_registry, [cp1], key.public_key(), pin)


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
        throwaway_pin = TrustedCheckpointPin(Ed25519PrivateKey.generate().public_key())

        with self.assertRaises(NoTrustedCheckpointAvailableError):
            verify_registry_against_checkpoint_history(
                fabricated_history, [], Ed25519PrivateKey.generate().public_key(), throwaway_pin,
            )

    def test_unavailable_checkpoint_store_and_fabricated_history_fail_identically(self):
        """Explicit confirmation that 'cannot verify' (empty list, e.g.
        because the independent store was unreachable) and 'fabricated
        history with no real checkpoint' both raise the SAME error --
        the verifier cannot and must not distinguish 'I have no evidence
        because none exists' from 'I have no evidence because the store
        is down' in a way that lets either one default to acceptance."""
        throwaway_pin = TrustedCheckpointPin(Ed25519PrivateKey.generate().public_key())
        with self.assertRaises(NoTrustedCheckpointAvailableError):
            verify_registry_against_checkpoint_history(
                [_record("e0")], [], Ed25519PrivateKey.generate().public_key(), throwaway_pin,
            )

    def test_unreachable_trust_anchor_fails_identically_even_with_a_real_internally_sound_chain(self):
        """A chain can be perfectly internally sound and still fail
        closed if the independent trust anchor itself has nothing
        pinned -- an uninitialised/unreachable verifier must never
        default to 'no pin, so just check internal soundness.'"""
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        unpinned = TrustedCheckpointPin(key.public_key())
        with self.assertRaises(NoTrustedCheckpointAvailableError):
            verify_registry_against_checkpoint_history([e0], [cp1], key.public_key(), unpinned)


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

        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        # But the checkpoint chain DOES tell them apart: cp1 still
        # matches (both branches share [e0]), cp2 does not, because it
        # was genuinely signed over e1_reverted, not e1_new. (The digest
        # mismatch on cp2_over_reverted_branch is detected during step 1
        # internal-soundness checking, before any pin-currency question
        # is even reached.)
        verify_registry_against_checkpoint_history([e0], [cp1], key.public_key(), pin)  # cp1 alone: fine
        with self.assertRaises(CheckpointDigestMismatchError):
            verify_registry_against_checkpoint_history(
                final_after_restore, [cp1, cp2_over_reverted_branch], key.public_key(), pin,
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
            pin = TrustedCheckpointPin(key.public_key())
            pin.pin(cp1)
            pin.pin(cp2)
            verify_registry_against_checkpoint_history([e0, e1], final, key.public_key(), pin)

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


class Gap1StaleChainNoLongerAcceptedAsLatestTests(unittest.TestCase):
    """Owner-found Gap 1, fixed: verify_registry_against_checkpoint_history()
    previously had NO parameter referencing the independently-pinned
    latest checkpoint at all -- it only ever checked the presented
    chain's own internal consistency. A caller could hand it a validly-
    signed but STALE sub-chain (missing however many real checkpoints
    came after it) and get a clean pass, as if that stale state were
    current."""

    def test_a_genuinely_signed_but_superseded_chain_is_rejected_by_default(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        cp2 = sign_checkpoint(key, key_id="k1", seq=2, records=[e0, e1], prev_checkpoint=cp1["checkpoint"], policy_version="v1")

        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)
        pin.pin(cp2)  # the independently-held trust anchor has moved on to seq=2

        # Caller (or an attacker, or just a stale cache) presents ONLY
        # the old, genuinely-signed cp1 chain, with records matching it
        # exactly -- internally perfect, but no longer current.
        with self.assertRaises(StaleCheckpointChainError):
            verify_registry_against_checkpoint_history([e0], [cp1], key.public_key(), pin)

    def test_the_exact_current_chain_still_passes(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        cp2 = sign_checkpoint(key, key_id="k1", seq=2, records=[e0, e1], prev_checkpoint=cp1["checkpoint"], policy_version="v1")

        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)
        pin.pin(cp2)

        verify_registry_against_checkpoint_history([e0, e1], [cp1, cp2], key.public_key(), pin)  # no exception

    def test_historical_mode_explicitly_allows_the_older_state_without_claiming_currency(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        cp2 = sign_checkpoint(key, key_id="k1", seq=2, records=[e0, e1], prev_checkpoint=cp1["checkpoint"], policy_version="v1")

        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)
        pin.pin(cp2)

        # Explicit opt-in, distinctly named mode -- never the silent default.
        verify_registry_against_checkpoint_history(
            [e0], [cp1], key.public_key(), pin, mode="historical_verified_state",
        )

    def test_historical_mode_still_rejects_a_chain_claiming_to_be_newer_than_the_pin(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        e2 = _record("e2")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        cp2 = sign_checkpoint(key, key_id="k1", seq=2, records=[e0, e1], prev_checkpoint=cp1["checkpoint"], policy_version="v1")
        cp3 = sign_checkpoint(key, key_id="k1", seq=3, records=[e0, e1, e2], prev_checkpoint=cp2["checkpoint"], policy_version="v1")

        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)  # pin only knows about seq=1

        with self.assertRaises(StaleCheckpointChainError):
            verify_registry_against_checkpoint_history(
                [e0, e1, e2], [cp1, cp2, cp3], key.public_key(), pin, mode="historical_verified_state",
            )


class Gap2UnsignedTrailingRecordsNoLongerAcceptedTests(unittest.TestCase):
    """Owner-found Gap 2, fixed: verify_registry_against_checkpoint_history()
    only ever checked records[:seq] for each checkpoint it was given --
    it never checked whether `records` had MORE entries beyond what the
    last checkpoint covers. Registry entries appended after the last
    real checkpoint, with nothing signing them yet, sailed through
    completely unchecked."""

    def test_records_appended_after_the_last_checkpoint_are_rejected_by_default(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1_unsigned = _record("e1-unsigned")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")

        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        with self.assertRaises(UnsignedTrailingRecordsError):
            verify_registry_against_checkpoint_history([e0, e1_unsigned], [cp1], key.public_key(), pin)

    def test_exact_coverage_with_no_trailing_records_still_passes(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)
        verify_registry_against_checkpoint_history([e0], [cp1], key.public_key(), pin)  # no exception

    def test_an_explicit_pending_append_authorization_permits_bounded_trailing_records(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1_pending = _record("e1-pending")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        grant = sign_pending_append_authorization(
            key, key_id="k1", anchor_checkpoint=cp1["checkpoint"], authorized_up_to_seq=2, policy_version="v1",
            records=[e0, e1_pending], expires_at=int(time.time()) + 3600,
        )

        verify_registry_against_checkpoint_history(
            [e0, e1_pending], [cp1], key.public_key(), pin, pending_append_authorization=grant,
        )  # no exception -- explicitly authorized

    def test_a_pending_append_authorization_cannot_be_exceeded(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1_pending = _record("e1-pending")
        e2_beyond_grant = _record("e2-beyond-grant")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        grant = sign_pending_append_authorization(
            key, key_id="k1", anchor_checkpoint=cp1["checkpoint"], authorized_up_to_seq=2, policy_version="v1",
            records=[e0, e1_pending, e2_beyond_grant], expires_at=int(time.time()) + 3600,
        )

        with self.assertRaises(UnsignedTrailingRecordsError):
            verify_registry_against_checkpoint_history(
                [e0, e1_pending, e2_beyond_grant], [cp1], key.public_key(), pin,
                pending_append_authorization=grant,
            )

    def test_a_pending_append_authorization_anchored_to_a_different_checkpoint_is_rejected(self):
        key = Ed25519PrivateKey.generate()
        other_key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1_pending = _record("e1-pending")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        unrelated_cp = sign_checkpoint(other_key, key_id="k2", seq=1, records=[e0], prev_checkpoint=None, policy_version="unrelated-v9")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        grant_anchored_elsewhere = sign_pending_append_authorization(
            key, key_id="k1", anchor_checkpoint=unrelated_cp["checkpoint"], authorized_up_to_seq=2, policy_version="v1",
            records=[e0, e1_pending], expires_at=int(time.time()) + 3600,
        )

        with self.assertRaises(PendingAppendAuthorizationError):
            verify_registry_against_checkpoint_history(
                [e0, e1_pending], [cp1], key.public_key(), pin,
                pending_append_authorization=grant_anchored_elsewhere,
            )


class ChainShapeEnforcedTests(unittest.TestCase):
    """Chain must start from genesis and seq must strictly increase --
    checked as an explicit, separately-testable structural fact, not
    merely an emergent side-effect of hash-chain correctness."""

    def test_a_chain_that_does_not_start_from_genesis_is_rejected(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        cp2 = sign_checkpoint(key, key_id="k1", seq=2, records=[e0, e1], prev_checkpoint=cp1["checkpoint"], policy_version="v1")

        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)
        pin.pin(cp2)

        # Presenting only cp2, with no genesis anchor at all.
        with self.assertRaises(CheckpointSequenceError):
            verify_registry_against_checkpoint_history([e0, e1], [cp2], key.public_key(), pin)

    def test_non_increasing_seq_across_the_chain_is_rejected(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        # A second checkpoint claiming the SAME seq, hash-chained from
        # cp1 -- a real signer using trusted_pin-authorized signing
        # could not easily be made to produce this (see
        # SignerRequiresPinAuthorizedExtensionTests), but a verifier
        # must still refuse a chain assembled this way from elsewhere.
        cp1_duplicate_seq = sign_checkpoint(
            key, key_id="k1", seq=1, records=[e0], prev_checkpoint=cp1["checkpoint"], policy_version="v1",
        )
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        with self.assertRaises(CheckpointSequenceError):
            verify_registry_against_checkpoint_history(
                [e0], [cp1, cp1_duplicate_seq], key.public_key(), pin,
            )


class PolicyAndKeyBindingTests(unittest.TestCase):
    """A checkpoint signed under the wrong policy_version or key_id must
    be explicitly rejected at verification time, not merely included
    (unchecked) inside the signed bytes."""

    def test_wrong_expected_policy_version_is_rejected_by_the_pin(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key(), expected_policy_version="v2-expected")
        with self.assertRaises(CheckpointPolicyMismatchError):
            pin.pin(cp1)

    def test_wrong_expected_key_id_is_rejected_by_the_pin(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key(), expected_key_id="k-expected-different")
        with self.assertRaises(CheckpointKeyMismatchError):
            pin.pin(cp1)

    def test_matching_policy_and_key_id_pin_successfully(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key(), expected_policy_version="v1", expected_key_id="k1")
        pin.pin(cp1)  # no exception
        self.assertEqual(pin.pinned_seq, 1)

    def test_verify_registry_against_checkpoint_history_enforces_expected_policy_version(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)
        with self.assertRaises(CheckpointPolicyMismatchError):
            verify_registry_against_checkpoint_history(
                [e0], [cp1], key.public_key(), pin, expected_policy_version="v9-does-not-match",
            )

    def test_verify_registry_against_checkpoint_history_enforces_expected_key_id(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)
        with self.assertRaises(CheckpointKeyMismatchError):
            verify_registry_against_checkpoint_history(
                [e0], [cp1], key.public_key(), pin, expected_key_id="k-does-not-match",
            )


class DefensivePinCopyTests(unittest.TestCase):
    """TrustedCheckpointPin must not alias caller-owned dicts -- mutating
    the ORIGINAL signed_checkpoint object after pin() must never affect
    what the pin internally holds, and mutating what pinned_checkpoint
    RETURNS must never affect the pin's internal state either."""

    def test_mutating_the_original_dict_after_pin_does_not_affect_the_pin(self):
        key = Ed25519PrivateKey.generate()
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[_record("e0")], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        original_seq = cp1["checkpoint"]["seq"]
        cp1["checkpoint"]["seq"] = 9999  # mutate the ORIGINAL object in place
        cp1["key_id"] = "mutated-after-the-fact"

        self.assertEqual(pin.pinned_seq, original_seq)
        self.assertNotEqual(pin.pinned_checkpoint["checkpoint"]["seq"], 9999)
        self.assertNotEqual(pin.pinned_checkpoint["key_id"], "mutated-after-the-fact")

    def test_mutating_the_returned_pinned_checkpoint_does_not_affect_the_pin(self):
        key = Ed25519PrivateKey.generate()
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[_record("e0")], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        returned = pin.pinned_checkpoint
        returned["checkpoint"]["seq"] = 12345
        self.assertEqual(pin.pinned_seq, 1)
        self.assertNotEqual(pin.pinned_checkpoint["checkpoint"]["seq"], 12345)


class DurableTrustedPinStateTests(unittest.TestCase):
    """The independently-held 'latest trusted checkpoint' pin must be
    able to survive a real process restart -- not merely remain valid
    within one in-memory test run. Simulated here by deliberately
    constructing a BRAND NEW TrustedCheckpointPin object (sharing no
    Python object identity with the one that did the original pinning)
    that reloads purely from the file save() wrote."""

    def test_pin_state_persists_and_rollback_protection_still_holds_after_simulated_restart(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        cp2 = sign_checkpoint(key, key_id="k1", seq=2, records=[e0, e1], prev_checkpoint=cp1["checkpoint"], policy_version="v1")

        with TemporaryDirectory() as tmpdir:
            pin_path = Path(tmpdir) / "trusted_pin.json"
            pin = TrustedCheckpointPin(key.public_key())
            pin.pin(cp1)
            pin.pin(cp2)
            pin.save(pin_path)
            del pin  # simulate the process that did the pinning going away entirely

            reloaded_pin = TrustedCheckpointPin.load(pin_path, key.public_key())
            self.assertEqual(reloaded_pin.pinned_seq, 2)

            # Rollback protection must carry over through the reload --
            # not just the raw seq VALUE, but the actual enforcement.
            with self.assertRaises(CheckpointRollbackError):
                reloaded_pin.pin(cp1)
            self.assertEqual(reloaded_pin.pinned_seq, 2)

            # And the reloaded pin genuinely backs a real verification call.
            verify_registry_against_checkpoint_history(
                [e0, e1], [cp1, cp2], key.public_key(), reloaded_pin,
            )

    def test_load_on_missing_file_returns_a_fresh_unpinned_pin(self):
        with TemporaryDirectory() as tmpdir:
            missing = Path(tmpdir) / "does-not-exist.json"
            pin = TrustedCheckpointPin.load(missing, Ed25519PrivateKey.generate().public_key())
            self.assertIsNone(pin.pinned_seq)

    def test_load_does_not_blindly_trust_disk_content_still_reverifies_signature(self):
        """Disk storage is a durability mechanism, never a second,
        weaker trust path -- a tampered on-disk pin file must still be
        rejected exactly as a tampered in-memory checkpoint would be."""
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")

        with TemporaryDirectory() as tmpdir:
            pin_path = Path(tmpdir) / "trusted_pin.json"
            tampered = dict(cp1, checkpoint=dict(cp1["checkpoint"], seq=999))
            pin_path.write_text(json.dumps(tampered), encoding="utf-8")

            with self.assertRaises(CheckpointSignatureInvalidError):
                TrustedCheckpointPin.load(pin_path, key.public_key())


class SignerRequiresPinAuthorizedExtensionTests(unittest.TestCase):
    """Owner-review item 7: the signer independently recomputing
    registry_digest is necessary but NOT sufficient authentication for
    extending the chain -- it must also be shown, and itself verify,
    that it is extending the SAME checkpoint already independently
    trusted via trusted_pin, not merely some caller-supplied 'previous'
    checkpoint that is internally plausible."""

    def test_signing_an_extension_with_a_prev_checkpoint_not_matching_the_pin_is_rejected(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        # A DIFFERENT, unrelated checkpoint -- internally well-formed,
        # genuinely signed by the SAME key even -- but it is not the one
        # the pin actually trusts as "previous."
        unrelated_prev = sign_checkpoint(
            key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="unrelated-v9",
        )
        self.assertNotEqual(checkpoint_hash(unrelated_prev["checkpoint"]), checkpoint_hash(cp1["checkpoint"]))

        with self.assertRaises(UnauthorizedCheckpointExtensionError):
            sign_checkpoint(
                key, key_id="k1", seq=2, records=[e0, e1],
                prev_checkpoint=unrelated_prev["checkpoint"], policy_version="v1",
                trusted_pin=pin,
            )

    def test_signing_an_extension_with_the_pins_actual_previous_checkpoint_succeeds(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        cp2 = sign_checkpoint(
            key, key_id="k1", seq=2, records=[e0, e1],
            prev_checkpoint=cp1["checkpoint"], policy_version="v1",
            trusted_pin=pin,
        )
        pin.pin(cp2)
        self.assertEqual(pin.pinned_seq, 2)

    def test_signing_a_fresh_genesis_while_the_pin_already_has_something_pinned_is_rejected(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        with self.assertRaises(UnauthorizedCheckpointExtensionError):
            sign_checkpoint(
                key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None,
                policy_version="v1", trusted_pin=pin,
            )

    def test_signing_a_genesis_against_a_fresh_empty_pin_succeeds(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        pin = TrustedCheckpointPin(key.public_key())
        cp1 = sign_checkpoint(
            key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None,
            policy_version="v1", trusted_pin=pin,
        )
        pin.pin(cp1)
        self.assertEqual(pin.pinned_seq, 1)


if __name__ == "__main__":
    unittest.main()
