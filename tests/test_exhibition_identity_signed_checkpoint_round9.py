"""Round 9 (owner-directed integration-acceptance pass, PR #157): adversarial
regression tests for the 4 real gaps the owner's independent code review
found in the round-8/round-8-fix signed-checkpoint prototype:

  Finding 1: sign_pending_append_authorization()/_verify_pending_append_
  authorization() bound only a COUNT (authorized_up_to_seq), not the exact
  proposed content -- no policy/key checks, no expiry, no nonce. A
  substitution attack (same count, different records) would have passed.

  Finding 2: TrustedCheckpointPin.save()/load() used a plain write_text
  (not atomic) and load() silently accepted a missing/empty/older-valid-
  signed state instead of failing closed.

  Finding 3: sign_checkpoint()'s optional trusted_pin parameter was never
  enforced as mandatory for real/operational signing, and matching
  prev_checkpoint to the pin BY HASH alone proved only that the chain's
  shape lined up, not that the actual content transition being signed was
  independently authorized.

  Finding 4: mode="historical_verified_state" proved only that the
  presented chain's final seq did not exceed the pin's seq -- a plain
  number comparison, not proof of real ancestry.

This file proves all four fixes against the real
scripts/exhibition_identity_signed_checkpoint.py implementation (no
mocking). FENCED FROM PRODUCTION: nothing here touches the real
exhibition_identity_registry.json, git, or transaction()."""
import json
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from scripts.exhibition_identity_signed_checkpoint import (
    CheckpointError,
    CheckpointRollbackError,
    PendingAppendAuthorizationError,
    TrustedCheckpointPin,
    TrustedPinRecoveryFailedError,
    UnauthorizedCheckpointExtensionError,
    UnverifiedHistoricalCheckpointError,
    checkpoint_hash,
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


class Finding1PendingAppendContentBindingTests(unittest.TestCase):
    """A pending-append grant must bind the EXACT proposed content, not
    just a count -- and must carry mandatory policy/key checks, an
    expiry, and an (opt-in, caller-ledger-backed) anti-replay nonce."""

    def test_substituting_different_pending_records_with_the_same_count_is_rejected(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1_real = _record("e1-real")
        e1_substituted = _record("e1-SUBSTITUTED")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        grant = sign_pending_append_authorization(
            key, key_id="k1", anchor_checkpoint=cp1["checkpoint"], authorized_up_to_seq=2,
            policy_version="v1", records=[e0, e1_real], expires_at=int(time.time()) + 3600,
        )

        # Genuine pending content verifies clean.
        verify_registry_against_checkpoint_history(
            [e0, e1_real], [cp1], key.public_key(), pin, pending_append_authorization=grant,
        )

        # A substitution attack: same authorized_up_to_seq (same COUNT),
        # different actual content at the pending position -- round 8's
        # count-only binding would have let this through.
        with self.assertRaises(PendingAppendAuthorizationError):
            verify_registry_against_checkpoint_history(
                [e0, e1_substituted], [cp1], key.public_key(), pin, pending_append_authorization=grant,
            )

    def test_an_expired_pending_append_authorization_is_rejected(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        grant = sign_pending_append_authorization(
            key, key_id="k1", anchor_checkpoint=cp1["checkpoint"], authorized_up_to_seq=2,
            policy_version="v1", records=[e0, e1], expires_at=int(time.time()) - 10,
        )

        with self.assertRaises(PendingAppendAuthorizationError):
            verify_registry_against_checkpoint_history(
                [e0, e1], [cp1], key.public_key(), pin, pending_append_authorization=grant,
            )

    def test_a_pending_append_authorization_nonce_cannot_be_replayed(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        grant = sign_pending_append_authorization(
            key, key_id="k1", anchor_checkpoint=cp1["checkpoint"], authorized_up_to_seq=2,
            policy_version="v1", records=[e0, e1], expires_at=int(time.time()) + 3600,
        )
        consumed = set()

        verify_registry_against_checkpoint_history(
            [e0, e1], [cp1], key.public_key(), pin,
            pending_append_authorization=grant, consumed_nonces=consumed,
        )  # first use: fine

        with self.assertRaises(PendingAppendAuthorizationError):
            verify_registry_against_checkpoint_history(
                [e0, e1], [cp1], key.public_key(), pin,
                pending_append_authorization=grant, consumed_nonces=consumed,
            )  # replay of the exact same grant must be rejected

    def test_a_pending_append_authorization_with_the_wrong_expected_policy_version_is_rejected(self):
        """Isolates the GRANT's own policy_version check (new in round
        9) from the pre-existing CHECKPOINT policy_version check (step
        1, round 8): the checkpoint's policy_version matches what is
        expected so step 1 passes clean, but the grant itself was
        signed under a different policy_version than expected."""
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        grant = sign_pending_append_authorization(
            key, key_id="k1", anchor_checkpoint=cp1["checkpoint"], authorized_up_to_seq=2,
            policy_version="v2-grant-mismatch", records=[e0, e1], expires_at=int(time.time()) + 3600,
        )

        with self.assertRaises(PendingAppendAuthorizationError):
            verify_registry_against_checkpoint_history(
                [e0, e1], [cp1], key.public_key(), pin,
                pending_append_authorization=grant, expected_policy_version="v1",
            )

    def test_a_pending_append_authorization_is_never_itself_treated_as_a_checkpoint(self):
        """A grant alone, with NO checkpoint at all covering it, must
        still be rejected -- it is provisional, never authoritative."""
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)
        grant = sign_pending_append_authorization(
            key, key_id="k1", anchor_checkpoint=cp1["checkpoint"], authorized_up_to_seq=2,
            policy_version="v1", records=[e0, _record("e1")], expires_at=int(time.time()) + 3600,
        )
        # Verifying with NO signed_checkpoints at all (empty chain) must
        # still fail at chain-structure verification, regardless of the
        # grant -- the grant can never substitute for a real checkpoint.
        with self.assertRaises(Exception):
            verify_registry_against_checkpoint_history(
                [e0, _record("e1")], [], key.public_key(), pin, pending_append_authorization=grant,
            )


class Finding2AtomicFailClosedPinPersistenceTests(unittest.TestCase):
    """save() must be atomic; load() must fail closed via an
    independently-verifiable monotonic anchor once genuinely
    initialized -- never silently accept a storage rollback."""

    def test_load_detects_rollback_via_storage_replacement_using_the_monotonic_anchor(self):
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
            pin.save(pin_path)  # anchor now records highest_seq_ever_persisted=2

            # Simulate an attacker (or a buggy restore process) replacing
            # the durable main file with a genuinely-signed but OLDER
            # state, without updating the anchor (which they do not
            # control / do not know about).
            older_pin = TrustedCheckpointPin(key.public_key())
            older_pin.pin(cp1)
            older_pin.save(Path(tmpdir) / "older.json")
            rolled_back_content = (Path(tmpdir) / "older.json").read_text(encoding="utf-8")
            pin_path.write_text(rolled_back_content, encoding="utf-8")

            with self.assertRaises(TrustedPinRecoveryFailedError):
                TrustedCheckpointPin.load(pin_path, key.public_key())

    def test_load_fails_closed_when_main_file_is_missing_but_anchor_proves_prior_initialization(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")

        with TemporaryDirectory() as tmpdir:
            pin_path = Path(tmpdir) / "trusted_pin.json"
            pin = TrustedCheckpointPin(key.public_key())
            pin.pin(cp1)
            pin.save(pin_path)

            pin_path.unlink()  # main file vanishes; anchor survives

            with self.assertRaises(TrustedPinRecoveryFailedError):
                TrustedCheckpointPin.load(pin_path, key.public_key())

    def test_load_fails_closed_when_main_file_is_empty_but_anchor_proves_prior_initialization(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")

        with TemporaryDirectory() as tmpdir:
            pin_path = Path(tmpdir) / "trusted_pin.json"
            pin = TrustedCheckpointPin(key.public_key())
            pin.pin(cp1)
            pin.save(pin_path)

            pin_path.write_text("", encoding="utf-8")  # truncated/empty

            with self.assertRaises(TrustedPinRecoveryFailedError):
                TrustedCheckpointPin.load(pin_path, key.public_key())

    def test_a_genuinely_fresh_never_initialized_pin_still_loads_as_unpinned(self):
        """The anchor-based fail-closed check must never misfire on the
        legitimate first-ever load of a pin that has simply never been
        saved before."""
        with TemporaryDirectory() as tmpdir:
            never_saved = Path(tmpdir) / "never-saved.json"
            pin = TrustedCheckpointPin.load(never_saved, Ed25519PrivateKey.generate().public_key())
            self.assertIsNone(pin.pinned_seq)

    def test_save_writes_atomically_no_partial_file_left_behind_on_the_happy_path(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        with TemporaryDirectory() as tmpdir:
            pin_path = Path(tmpdir) / "trusted_pin.json"
            pin = TrustedCheckpointPin(key.public_key())
            pin.pin(cp1)
            pin.save(pin_path)
            # No stray .tmp artifact should remain after a successful save.
            self.assertFalse((pin_path.with_name(pin_path.name + ".tmp")).exists())
            self.assertTrue(pin_path.exists())
            self.assertTrue((pin_path.with_name(pin_path.name + ".anchor")).exists())


class Finding3MandatoryPinForOperationalSigningTests(unittest.TestCase):
    """The optional trusted_pin path on sign_checkpoint() must never be
    reachable via the operational entry point, and predecessor-hash
    equality alone must not be accepted as proof the actual content
    transition being signed was independently authorized."""

    def test_sign_checkpoint_operational_refuses_to_sign_without_a_real_trusted_pin(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        with self.assertRaises(CheckpointError):
            sign_checkpoint_operational(
                key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None,
                policy_version="v1", trusted_pin=None,
            )

    def test_sign_checkpoint_operational_succeeds_with_a_genuine_trusted_pin(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        cp2 = sign_checkpoint_operational(
            key, key_id="k1", seq=2, records=[e0, e1], prev_checkpoint=cp1["checkpoint"],
            policy_version="v1", trusted_pin=pin,
        )
        self.assertEqual(cp2["checkpoint"]["seq"], 2)

    def test_matching_prev_checkpoint_hash_alone_is_not_enough_if_the_historical_prefix_was_altered(self):
        """Attack: prev_checkpoint passed to sign_checkpoint() matches
        the pin BY HASH (so the old, round-8 check passes), but the
        `records` prefix actually being extended no longer matches what
        that pinned checkpoint genuinely attests to -- i.e. the
        historical prefix was altered since it was signed. Predecessor-
        hash equality alone must not be sufficient."""
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e0_altered = _record("e0-ALTERED-AFTER-THE-FACT")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)

        with self.assertRaises(UnauthorizedCheckpointExtensionError):
            sign_checkpoint(
                key, key_id="k1", seq=2, records=[e0_altered, e1],
                prev_checkpoint=cp1["checkpoint"], policy_version="v1", trusted_pin=pin,
            )


class Finding4HistoricalModeRealAncestryTests(unittest.TestCase):
    """mode="historical_verified_state" must prove the presented
    checkpoint was genuinely witnessed by the trust anchor, not merely
    that its seq number happens not to exceed the pin's."""

    def test_historical_mode_accepts_a_checkpoint_that_was_genuinely_pinned_earlier(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e1 = _record("e1")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        cp2 = sign_checkpoint(key, key_id="k1", seq=2, records=[e0, e1], prev_checkpoint=cp1["checkpoint"], policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)
        pin.pin(cp2)

        verify_registry_against_checkpoint_history(
            [e0], [cp1], key.public_key(), pin, mode="historical_verified_state",
        )  # cp1 really was pinned -- must pass

    def test_historical_mode_rejects_a_forked_checkpoint_with_a_valid_lower_seq_that_was_never_actually_pinned(self):
        key = Ed25519PrivateKey.generate()
        e0 = _record("e0")
        e0_alt = _record("e0-alt")
        cp1 = sign_checkpoint(key, key_id="k1", seq=1, records=[e0], prev_checkpoint=None, policy_version="v1")
        cp1_forked = sign_checkpoint(key, key_id="k1", seq=1, records=[e0_alt], prev_checkpoint=None, policy_version="v1")
        self.assertNotEqual(checkpoint_hash(cp1["checkpoint"]), checkpoint_hash(cp1_forked["checkpoint"]))

        cp2 = sign_checkpoint(key, key_id="k1", seq=2, records=[e0, _record("e1")], prev_checkpoint=cp1["checkpoint"], policy_version="v1")
        pin = TrustedCheckpointPin(key.public_key())
        pin.pin(cp1)
        pin.pin(cp2)

        # cp1_forked has seq=1, which does not exceed the pin's seq=2 --
        # round 8's seq-only comparison would have accepted this. It was
        # never actually witnessed/pinned by this trust anchor though.
        with self.assertRaises(UnverifiedHistoricalCheckpointError):
            verify_registry_against_checkpoint_history(
                [e0_alt], [cp1_forked], key.public_key(), pin, mode="historical_verified_state",
            )


if __name__ == "__main__":
    unittest.main()
