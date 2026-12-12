"""
Scratch prototype for the owner-approval verification path described in
docs/exhibition-identity-owner-approval-options.md.

This is NOT wired into any real minting path. No real key material lives
here -- every key used by this module's own tests is generated on the fly
and discarded. Its only purpose is to make the design doc's core claims
testable rather than purely narrative:

  - an AI agent (or anyone else) who only has access to this verifier
    function, the public key, and the active/revoked-key lists, can NOT
    produce a signature that passes verification -- producing a valid
    signature requires the private key, which this module never holds or
    generates outside of its own throwaway tests
  - a kill-switch, once set, rejects every submission unconditionally,
    even one with an otherwise-valid signature
  - a revoked key is rejected even if the signature itself is
    cryptographically valid and not expired
  - an exact replay of an already-consumed (nonce, payload) pair returns
    the original result; a replay of the same nonce with a *different*
    payload is rejected as a conflict, not silently re-processed
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


class VerificationError(Exception):
    """Raised for any verification failure. Message names the exact reason."""


class CanonicalizationError(Exception):
    """Raised when a payload cannot be canonicalized unambiguously."""


def _reject_floats(value: Any) -> None:
    """
    RFC 8785 (JCS) defines a specific ECMAScript-derived number-to-string
    algorithm specifically because plain JSON float serialization is NOT
    guaranteed identical across languages/libraries (e.g. 1.0 vs 1,
    trailing zeros, exponent thresholds). This prototype does not
    implement that algorithm. Rather than silently emit a form that
    would only round-trip correctly within this one Python process --
    which defeats the entire point of an independent, separately-
    deployed verifier reading the same bytes -- it refuses any float
    outright. Every real field this design needs (ids, nonces, ISO
    timestamps, booleans, integers) is representable without one.
    """
    if isinstance(value, float):
        raise CanonicalizationError("float values are not canonicalizable: use an integer or string")
    if isinstance(value, dict):
        for v in value.values():
            _reject_floats(v)
    elif isinstance(value, list):
        for v in value:
            _reject_floats(v)


def canonicalize(payload: dict[str, Any]) -> bytes:
    """
    Minimal canonical-JSON encoding sufficient for this prototype: sorted
    keys (recursively, via sort_keys=True), no insignificant whitespace,
    UTF-8, and no floats (see _reject_floats) -- the one part of RFC 8785
    (JCS) this prototype cannot claim to satisfy without a real JCS
    number-formatting implementation. This still mirrors the design
    doc's choice of RFC 8785-style determinism, not a full JCS library,
    since this is a prototype, not the final implementation. A real
    cross-language verifier (signer in one process/repo, verifier in
    another) MUST adopt either a real JCS library or this same
    floats-forbidden convention on both sides, or signatures that verify
    in one implementation could fail -- or worse, verify against a
    different byte sequence -- in another.
    """
    _reject_floats(payload)
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def digest(payload: dict[str, Any]) -> bytes:
    return hashlib.sha256(canonicalize(payload)).digest()


@dataclass
class Envelope:
    payload: dict[str, Any]
    nonce: str
    expiry: datetime
    key_id: str
    signature: bytes


@dataclass
class VerifierState:
    """
    Stand-in for the external, non-agent-reachable state the design doc
    requires: active keys, revoked keys, a kill switch, and a consumed-
    nonce ledger for atomic single-use enforcement. In the real system
    this lives outside this repo entirely (see "Trust roots" in the
    design doc) -- here it is just an in-memory object for testing.
    """

    active_keys: dict[str, Ed25519PublicKey] = field(default_factory=dict)
    revoked_key_ids: set[str] = field(default_factory=set)
    kill_switch: bool = False
    _consumed: dict[str, tuple[bytes, dict[str, Any]]] = field(default_factory=dict)


def sign_envelope(
    private_key: Ed25519PrivateKey, payload: dict[str, Any], nonce: str, expiry: datetime, key_id: str
) -> Envelope:
    """Simulates the owner's isolated signing device. Never called by the verifier."""
    sig = private_key.sign(digest(payload))
    return Envelope(payload=payload, nonce=nonce, expiry=expiry, key_id=key_id, signature=sig)


def verify_and_consume(
    state: VerifierState, envelope: Envelope, *, ledger_path: str | None = None
) -> dict[str, Any]:
    """
    The one function an agent workspace is allowed to call. It never has
    access to any private key. Returns the accepted payload on success;
    raises VerificationError naming the exact failed check otherwise.
    Order matters: kill switch is checked first, before any cryptographic
    work, per the design doc's emergency-shutdown requirement.

    `ledger_path`: if given, nonce consumption is checked-and-recorded
    durably and atomically via owner_approval_nonce_ledger.check_and_record
    (same flock()-based pattern as scripts/exhibition_identity_transaction.py)
    instead of state._consumed, an in-memory dict that cannot survive a
    process restart and cannot protect against two concurrent verifier
    processes. Omitting it keeps the original in-memory behaviour, kept
    only so this prototype's existing tests continue to exercise the
    crypto/kill-switch/revocation logic in isolation without a real
    filesystem lock file; ledger_path is what a real deployment must use.
    """
    if state.kill_switch:
        raise VerificationError("kill_switch_active")

    if envelope.key_id in state.revoked_key_ids:
        raise VerificationError("key_revoked")

    pubkey = state.active_keys.get(envelope.key_id)
    if pubkey is None:
        raise VerificationError("unknown_key_id")

    if datetime.now(timezone.utc) > envelope.expiry:
        raise VerificationError("expired")

    expected_digest = digest(envelope.payload)
    try:
        pubkey.verify(envelope.signature, expected_digest)
    except InvalidSignature:
        raise VerificationError("invalid_signature") from None

    if ledger_path is not None:
        from scripts.owner_approval_nonce_ledger import NonceConflict, check_and_record

        try:
            return check_and_record(
                ledger_path, envelope.nonce, expected_digest.hex(), envelope.payload
            )
        except NonceConflict:
            raise VerificationError("nonce_reuse_conflict") from None

    existing = state._consumed.get(envelope.nonce)
    if existing is not None:
        existing_digest, existing_payload = existing
        if existing_digest == expected_digest:
            return existing_payload  # exact replay: idempotent, return prior result
        raise VerificationError("nonce_reuse_conflict")  # same nonce, different payload

    state._consumed[envelope.nonce] = (expected_digest, envelope.payload)
    return envelope.payload
