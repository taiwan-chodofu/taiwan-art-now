from datetime import datetime, timedelta, timezone

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from scripts.owner_approval_prototype import (
    CanonicalizationError,
    VerificationError,
    VerifierState,
    canonicalize,
    sign_envelope,
    verify_and_consume,
)

PAYLOAD = {"museum": "test", "title_zh": "測試展覽", "dates": "2026.01.01 – 2026.01.31"}
FUTURE = datetime.now(timezone.utc) + timedelta(hours=1)
PAST = datetime.now(timezone.utc) - timedelta(hours=1)


def _owner_key():
    priv = Ed25519PrivateKey.generate()
    return priv, priv.public_key()


def _state_with_key(key_id, pub):
    return VerifierState(active_keys={key_id: pub})


def test_valid_signature_is_accepted():
    priv, pub = _owner_key()
    state = _state_with_key("k1", pub)
    env = sign_envelope(priv, PAYLOAD, nonce="n1", expiry=FUTURE, key_id="k1")
    assert verify_and_consume(state, env) == PAYLOAD


def test_forged_signature_with_wrong_key_is_rejected():
    _, real_pub = _owner_key()
    attacker_priv, _ = _owner_key()  # an agent cannot produce the owner's signature
    state = _state_with_key("k1", real_pub)
    forged = sign_envelope(attacker_priv, PAYLOAD, nonce="n1", expiry=FUTURE, key_id="k1")
    with pytest.raises(VerificationError, match="invalid_signature"):
        verify_and_consume(state, forged)


def test_altered_payload_after_signing_is_rejected():
    priv, pub = _owner_key()
    state = _state_with_key("k1", pub)
    env = sign_envelope(priv, PAYLOAD, nonce="n1", expiry=FUTURE, key_id="k1")
    env.payload = {**PAYLOAD, "dates": "2026.02.01 – 2026.02.28"}  # tampered after signing
    with pytest.raises(VerificationError, match="invalid_signature"):
        verify_and_consume(state, env)


def test_revoked_key_is_rejected_even_with_valid_signature():
    priv, pub = _owner_key()
    state = _state_with_key("k1", pub)
    state.revoked_key_ids.add("k1")
    env = sign_envelope(priv, PAYLOAD, nonce="n1", expiry=FUTURE, key_id="k1")
    with pytest.raises(VerificationError, match="key_revoked"):
        verify_and_consume(state, env)


def test_kill_switch_rejects_everything_even_valid() -> None:
    priv, pub = _owner_key()
    state = _state_with_key("k1", pub)
    state.kill_switch = True
    env = sign_envelope(priv, PAYLOAD, nonce="n1", expiry=FUTURE, key_id="k1")
    with pytest.raises(VerificationError, match="kill_switch_active"):
        verify_and_consume(state, env)


def test_expired_envelope_is_rejected():
    priv, pub = _owner_key()
    state = _state_with_key("k1", pub)
    env = sign_envelope(priv, PAYLOAD, nonce="n1", expiry=PAST, key_id="k1")
    with pytest.raises(VerificationError, match="expired"):
        verify_and_consume(state, env)


def test_exact_replay_returns_original_result_idempotently():
    priv, pub = _owner_key()
    state = _state_with_key("k1", pub)
    env = sign_envelope(priv, PAYLOAD, nonce="n1", expiry=FUTURE, key_id="k1")
    first = verify_and_consume(state, env)
    second = verify_and_consume(state, env)
    assert first == second == PAYLOAD


def test_same_nonce_with_different_payload_is_a_conflict_not_a_silent_overwrite():
    priv, pub = _owner_key()
    state = _state_with_key("k1", pub)
    env1 = sign_envelope(priv, PAYLOAD, nonce="n1", expiry=FUTURE, key_id="k1")
    verify_and_consume(state, env1)
    other_payload = {**PAYLOAD, "title_zh": "別の展覧會"}
    env2 = sign_envelope(priv, other_payload, nonce="n1", expiry=FUTURE, key_id="k1")
    with pytest.raises(VerificationError, match="nonce_reuse_conflict"):
        verify_and_consume(state, env2)


def test_unknown_key_id_is_rejected():
    priv, pub = _owner_key()
    state = _state_with_key("k1", pub)
    env = sign_envelope(priv, PAYLOAD, nonce="n1", expiry=FUTURE, key_id="k2-not-registered")
    with pytest.raises(VerificationError, match="unknown_key_id"):
        verify_and_consume(state, env)


def test_float_in_payload_is_rejected_not_silently_serialized():
    # RFC 8785 number-canonicalization is not implemented here; rather than
    # risk a byte sequence that only round-trips within this one process,
    # canonicalize() refuses floats outright (see CanonicalizationError's
    # docstring in owner_approval_prototype.py).
    with pytest.raises(CanonicalizationError):
        canonicalize({"fee": 12.50})


def test_float_nested_in_payload_is_also_rejected():
    with pytest.raises(CanonicalizationError):
        canonicalize({"outer": {"inner": [1, 2, 3.0]}})


def test_integers_and_strings_are_unaffected_by_float_rejection():
    # Confirms the guard is float-specific, not a blanket numeric ban --
    # every real field this design needs is representable without a float.
    canonicalize({"count": 3, "id": "abc", "ok": True, "n": None})
