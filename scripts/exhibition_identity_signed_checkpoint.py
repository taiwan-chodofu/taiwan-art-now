"""
Scratch prototype implementing the design proposed in
docs/discovery/signed-checkpoint-provenance-design-round7.md: periodic
signed checkpoints of registry state, held and verified independently of
this repo's own write path. Closes the three round-7 attacks that
_scan_registry_for_malformed_duplicate_resolution_evidence() (round 6)
cannot close on its own because it only ever checks internal self-
consistency of whatever bytes it is handed, with no external, tamper-
evident reference point:

  - tamper + recompute the dependent hash (round 7 attack 2b)
  - truncate the one record that exposed a stolen/conflicting payload,
    letting it authenticate at its new position (round 7 attack 3)
  - a fully fabricated, internally self-consistent history (round 7
    attack 5)

...and additionally makes restore-after-revert (round 7 attack 4, which
that round's content-only scan found genuinely INVISIBLE, not merely
hard to detect) a detectable discontinuity, because a checkpoint signed
over the reverted branch's state no longer matches the final, restored-
and-diverged records at that same seq.

SCRATCH ONLY -- this is a prototype, not a production dependency:
  - every private key used anywhere in this module's own tests is
    generated fresh per test and discarded; nothing here persists or
    reads a real key.
  - nothing here is wired into build_add_mutate_with_evidence() or any
    other real minting path.
  - the "independently pinned trusted checkpoint" this module models
    (TrustedCheckpointPin) is, in the real design, the separate owner-
    only repository + Actions verifier already proposed for PR #159
    (docs/exhibition-identity-owner-approval-options.md /
    docs/owner-approval-separate-repo-setup-runbook.md) -- here it is
    just an in-memory/on-disk stand-in so the rollback-rejection and
    fail-closed behaviours are directly testable without a real second
    repo existing yet.

Reuses, rather than reinvents, patterns already established elsewhere in
this same pipeline:
  - canonicalize()/digest-of-canonical-bytes mirrors
    scripts/owner_approval_prototype.py's RFC-8785-style convention
    (sorted keys, no insignificant whitespace, floats forbidden rather
    than approximated) -- reused here for checkpoints instead of
    approval envelopes. This module is intentionally self-contained
    (does not import across the docs/identity-owner-approval-options
    branch, which is a separate, unmerged branch) and so re-implements
    that same small canonicalization helper rather than sharing it.
  - the durable atomic on-disk write primitive
    (append_checkpoint_durably) mirrors
    scripts/owner_approval_nonce_ledger.py's flock()+tmp-file+fsync()+
    os.replace() pattern, itself reused from
    scripts/exhibition_identity_transaction.py's single-host offline-
    writer lock. Linux/macOS only (imports fcntl) for that one function
    -- the same pre-existing, already-documented limitation as every
    other file in this pipeline that uses this lock primitive.

---------------------------------------------------------------------
BOOTSTRAP TRUST (documented per the owner's explicit instruction, not
just implied): checkpoint seq=0, the very first checkpoint ever signed
for a given registry, has no prior checkpoint to chain from --
`prev_checkpoint_hash` is the literal sentinel string GENESIS_PREV_HASH,
not a hash of anything. There is NO mechanism inside this module, or
inside the design this prototypes, that can verify checkpoint #0's
`registry_digest` against anything OTHER than trusting that whoever
first stood up the independent verifier (the human owner, per PR #159's
same separate-repo design) correctly captured the registry's real state
at that moment and used the real private key to sign it. This is an
unavoidable, out-of-band root of trust, not a gap this prototype
failed to close -- exactly analogous to a TLS root CA certificate, or
to PR #159's own "owner installs no connector on the separate repo"
step: *something* has to be trusted once, outside the system, before
the system can bootstrap its own chain of verifiable continuity. Every
checkpoint after #0 is independently verifiable against #0 via the
hash chain; #0 itself is not independently verifiable against anything
earlier, because there IS nothing earlier.

CALLER-SOURCE TRUST GAP (reaffirmed, NOT addressed by this module):
this prototype says nothing about whether the *inputs* that produced a
given registry state were themselves genuine -- it only ever attests
"this exact byte sequence genuinely existed in the registry at some
real point in time, because an independent key signed it." Whether a
`source` dict handed to retrieve_verified_event() in
scripts/exhibition_identity_creation_evidence.py actually came from a
real GitHub Events API call, versus being fabricated by the caller in
the first place, is a completely separate trust boundary that signing
the REGISTRY's own historical state does nothing to close. See
docs/discovery/signed-checkpoint-provenance-design-round7.md's own
"What this explicitly does NOT fix" section, which this module's
behaviour matches exactly.
---------------------------------------------------------------------
PROTOTYPE vs. ACTUAL TRUST ISOLATION (owner-directed, round-8-fix):
a green run of this module's test file proves the VERIFICATION LOGIC
is sound when given a genuinely independent TrustedCheckpointPin and a
genuinely independent signing key -- it does NOT, on its own, prove
real trust isolation exists in this repository today. That still
requires PR #159's separate owner-only repository
(docs/owner-approval-separate-repo-setup-runbook.md /
`tan-identity-verifier`) to actually exist, actually hold the real
signing key, and actually run this pinning logic somewhere this
repo's own writers cannot reach. In every test in this module, the
"independent" pin and the "independent" signer are the SAME test
process holding the SAME key -- that is intentional (it is what makes
the verification LOGIC directly, cheaply testable), but it means none
of these tests are evidence that real isolation is deployed. A green
suite answers "does the algorithm correctly reject these attacks when
the two sides are genuinely independent," never "are the two sides
genuinely independent in production right now" -- that second
question's answer (no, not yet) is tracked in PR #159, not here.
---------------------------------------------------------------------
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from scripts.exhibition_identity_creation_evidence import _registry_snapshot_hash

DOMAIN_TAG_DEFAULT = "tan-identity-checkpoint-v1"
GENESIS_PREV_HASH = "genesis"


class CheckpointError(Exception):
    """Base class for every error this module raises."""


class SignerDigestMismatchError(CheckpointError):
    """Raised by sign_checkpoint() when a caller-supplied
    claimed_registry_digest does not match the digest independently
    recomputed from the real records handed to the signer. The signer
    must never sign a digest it did not itself verify against real
    data -- this is the enforcement of that rule, not merely a
    description of it."""


class CheckpointDomainMismatchError(CheckpointError):
    """A checkpoint's own domain tag does not match the domain the
    verifier/pin expected -- refuses to let a signature produced for one
    signing context (e.g. a different registry, or PR #159's approval
    envelopes rather than checkpoints) be reused as if it were valid for
    this one."""


class CheckpointSignatureInvalidError(CheckpointError):
    """The Ed25519 signature over this checkpoint's own canonical bytes
    does not verify against the key it claims to be signed by."""


class CheckpointRollbackError(CheckpointError):
    """Raised when a checkpoint presented to TrustedCheckpointPin.pin()
    as the new 'latest trusted checkpoint' does not have a strictly
    greater seq than the checkpoint already pinned -- an older sequence
    being presented as current is rejected outright, never silently
    accepted just because it is itself a validly-signed checkpoint (an
    attacker who once had legitimate signing access, or who replays an
    old genuinely-signed checkpoint, does not get to move the trusted
    pin backward)."""


class CheckpointChainMismatchError(CheckpointError):
    """A checkpoint's prev_checkpoint_hash does not equal the real hash
    of the checkpoint that is supposed to immediately precede it in the
    chain -- the chain link itself has been broken or forged."""


class CheckpointDigestMismatchError(CheckpointError):
    """A checkpoint's signed registry_digest does not match
    _registry_snapshot_hash(records[:seq]) recomputed against the
    records actually being verified right now. Deliberately one error
    type covers truncation, tamper+rehash, and restore-after-revert
    alike: all three are, structurally, the same underlying fact --
    "the records this checkpoint's seq now points at are not the
    records this checkpoint was genuinely signed over" -- the specific
    cause is a forensic question for whoever reads the error, not
    something this module needs three different names for."""


class NoTrustedCheckpointAvailableError(CheckpointError):
    """Fail-closed: there is no checkpoint to verify a registry against
    at all -- an unavailable/stale independent checkpoint store, or (round
    7 attack 5) a fully fabricated history for which no genuine checkpoint
    was ever signed. 'Cannot verify' must never collapse into 'therefore
    authentic' -- this error exists specifically so that collapse cannot
    happen silently. Also raised when the independent trusted-latest
    reference itself (TrustedCheckpointPin) has nothing pinned at all --
    an uninitialised/unreachable trust anchor fails exactly the same way
    as an empty checkpoint list, for the same reason."""


class UnsignedTrailingRecordsError(CheckpointError):
    """Owner-review Gap 2, fixed: `records` has entries beyond the last
    presented checkpoint's covered seq, with no checkpoint -- and no
    explicit, independently-verified pending-append authorization --
    covering them. 'No checkpoint covers this yet' must never collapse
    into 'so it is probably fine': by default this is rejected outright.
    Also raised when a pending_append_authorization IS supplied but the
    trailing records exceed what it actually authorizes."""


class StaleCheckpointChainError(CheckpointError):
    """Owner-review Gap 1, fixed: the presented chain's final checkpoint
    is not the SAME checkpoint (by exact hash) as the one independently
    pinned as 'latest trusted' -- a genuinely-signed-but-superseded
    sub-chain is not 'the current state' just because every link inside
    IT is internally consistent. Raised by
    verify_registry_against_checkpoint_history()'s default
    mode="require_latest"; also raised by mode="historical_verified_state"
    if the presented chain's final seq is NEWER than what the pin
    actually knows about (a chain cannot be "historical" relative to a
    trust anchor it claims to be ahead of)."""


class CheckpointSequenceError(CheckpointError):
    """Either the presented chain does not start from the genesis
    sentinel (GENESIS_PREV_HASH), or seq does not strictly increase
    across the chain -- both are structural chain-SHAPE violations,
    checked only after every checkpoint's own signature/domain/policy/
    key binding has already been independently verified, and kept
    distinct from (and checked before) any hash-chain-linkage or
    registry-digest content check."""


class CheckpointPolicyMismatchError(CheckpointError):
    """A checkpoint's policy_version does not match what the verifier
    (TrustedCheckpointPin, or a verify_registry_against_checkpoint_history
    caller) was told to expect -- checked as an explicit verification
    step, not merely trusted because it is one of the fields bound into
    the signed bytes."""


class CheckpointKeyMismatchError(CheckpointError):
    """A checkpoint's key_id does not match what the verifier was told
    to expect -- checked as an explicit verification step, independent
    of (and in addition to) the underlying Ed25519 signature check
    itself actually verifying against the expected public key."""


class UnauthorizedCheckpointExtensionError(CheckpointError):
    """Raised by sign_checkpoint() when extending the chain (a
    trusted_pin is supplied and prev_checkpoint is given) without
    presenting the trusted_pin's OWN currently-pinned checkpoint as
    prev_checkpoint, or when attempting a fresh genesis (prev_checkpoint
    is None) while trusted_pin already has something pinned. The signer
    independently recomputing registry_digest is necessary but NOT
    sufficient to authenticate a new checkpoint -- the signer must also
    be shown, and itself verify, that it is extending the one history
    already independently trusted, not any caller-supplied 'previous'
    checkpoint that merely looks internally plausible."""


class PendingAppendAuthorizationError(CheckpointError):
    """A pending-append authorization failed to verify (bad signature,
    wrong domain, or an anchor_checkpoint_hash that does not match the
    actual last checkpoint being verified against) -- such an
    authorization can never be used to excuse trailing records appended
    after a DIFFERENT checkpoint than the one it was genuinely signed to
    extend."""


def _reject_floats(value: Any) -> None:
    """Same floats-forbidden convention as owner_approval_prototype.py's
    canonicalize(): every real field a checkpoint needs (seq, hex
    digests, version/domain strings) is representable without a float,
    and plain JSON float serialization is not guaranteed byte-identical
    across languages/library versions -- which would silently break
    cross-process signature verification in exactly the scenario this
    design exists for (a signer in one process/repo, a verifier in
    another)."""
    if isinstance(value, float):
        raise CheckpointError("float values are not canonicalizable in a signed checkpoint")
    if isinstance(value, dict):
        for v in value.values():
            _reject_floats(v)
    elif isinstance(value, list):
        for v in value:
            _reject_floats(v)


def _canonicalize(payload: dict) -> bytes:
    _reject_floats(payload)
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def checkpoint_hash(checkpoint: dict) -> str:
    """Hex sha256 of one checkpoint's own canonical bytes -- used as the
    prev_checkpoint_hash chain link embedded in the NEXT checkpoint, and
    as the basis for exact-equality comparisons against a
    TrustedCheckpointPin's pinned checkpoint."""
    return hashlib.sha256(_canonicalize(checkpoint)).hexdigest()


def sign_checkpoint(
    private_key: Ed25519PrivateKey,
    *,
    key_id: str,
    seq: int,
    records: list,
    prev_checkpoint: dict | None,
    policy_version: str,
    domain: str = DOMAIN_TAG_DEFAULT,
    claimed_registry_digest: str | None = None,
    trusted_pin: "TrustedCheckpointPin | None" = None,
) -> dict:
    """Builds and signs exactly one checkpoint, binding together (per the
    owner's explicit structural requirement): a digest of the registry
    state (registry_digest), a monotonic sequence number (seq), a hash
    reference to the previous checkpoint (prev_checkpoint_hash, chained),
    a policy/version identifier (policy_version), and a domain-separation
    tag (domain) -- all five fields are inside the exact bytes that get
    signed, via _canonicalize(), so changing ANY one of them after the
    fact invalidates the signature; none of them is a side-channel
    comment that could be swapped out without detection.

    ALWAYS independently recomputes registry_digest from `records`
    itself via the real, already-deterministic _registry_snapshot_hash()
    -- never trusts a pre-computed digest handed to it. `claimed_
    registry_digest`, if given, simulates a caller trying to get the
    signer to sign over a digest it never itself verified against real
    data; if it does not match the digest this function independently
    computes, this raises SignerDigestMismatchError and returns/signs
    NOTHING -- the entire point of this parameter existing is to make
    that specific rejection directly, adversarially testable, not to be
    a convenience shortcut callers are expected to use.

    `trusted_pin` (owner-review item 7, round-8-fix): if given, this
    enforces that the signer only recomputing a digest is NOT, on its
    own, sufficient authorization to extend an arbitrary caller-supplied
    history. When trusted_pin already has something pinned, the
    `prev_checkpoint` passed in here MUST be exactly the checkpoint
    trusted_pin currently holds (compared by checkpoint_hash) -- a
    caller cannot get a genuine new signature over some OTHER, merely
    internally-plausible 'previous' checkpoint, and cannot sign a fresh
    genesis (prev_checkpoint=None) once the pin already has real
    history. When trusted_pin has nothing pinned yet, this call MUST be
    a genesis checkpoint (prev_checkpoint=None). Violating either rule
    raises UnauthorizedCheckpointExtensionError and signs nothing.
    trusted_pin=None preserves the old, unchecked behaviour (used by
    this module's own tests to construct chains/fixtures directly) --
    any call site outside tests that is actually extending a real,
    independently-trusted history should always pass it."""
    real_digest = _registry_snapshot_hash(records[:seq])
    if claimed_registry_digest is not None and claimed_registry_digest != real_digest:
        raise SignerDigestMismatchError(
            f"caller-claimed registry digest {claimed_registry_digest!r} does not "
            f"match the digest independently recomputed from the real records "
            f"({real_digest!r}) -- refusing to sign arbitrary unverified history"
        )

    if trusted_pin is not None:
        pinned = trusted_pin.pinned_checkpoint
        if pinned is None:
            if prev_checkpoint is not None:
                raise UnauthorizedCheckpointExtensionError(
                    "trusted_pin has nothing pinned yet, but a non-genesis "
                    "prev_checkpoint was supplied -- the first checkpoint signed "
                    "against a fresh pin must itself be a genesis checkpoint"
                )
        else:
            if prev_checkpoint is None or checkpoint_hash(prev_checkpoint) != checkpoint_hash(pinned["checkpoint"]):
                raise UnauthorizedCheckpointExtensionError(
                    "prev_checkpoint does not match trusted_pin's own currently "
                    "pinned checkpoint -- independently recomputing a digest is not "
                    "sufficient authorization to extend an arbitrary caller-"
                    "supplied history; it must extend the one checkpoint already "
                    "independently trusted"
                )

    checkpoint = {
        "seq": seq,
        "registry_digest": real_digest,
        "prev_checkpoint_hash": (
            checkpoint_hash(prev_checkpoint) if prev_checkpoint is not None else GENESIS_PREV_HASH
        ),
        "policy_version": policy_version,
        "domain": domain,
    }
    signature = private_key.sign(_canonicalize(checkpoint))
    return {"checkpoint": checkpoint, "signature": signature.hex(), "key_id": key_id}


def _verify_signature(signed_checkpoint: dict, public_key: Ed25519PublicKey, *, expected_domain: str) -> None:
    checkpoint = signed_checkpoint["checkpoint"]
    if checkpoint.get("domain") != expected_domain:
        raise CheckpointDomainMismatchError(
            f"checkpoint domain {checkpoint.get('domain')!r} does not match the "
            f"expected signing context {expected_domain!r} -- refusing to accept a "
            "signature produced for a different domain"
        )
    try:
        public_key.verify(bytes.fromhex(signed_checkpoint["signature"]), _canonicalize(checkpoint))
    except InvalidSignature:
        raise CheckpointSignatureInvalidError(
            f"signature on checkpoint seq={checkpoint.get('seq')} does not verify "
            f"against key_id={signed_checkpoint.get('key_id')!r}"
        ) from None


def _check_policy_and_key(
    signed_checkpoint: dict, *, expected_policy_version: str | None, expected_key_id: str | None,
) -> None:
    checkpoint = signed_checkpoint["checkpoint"]
    if expected_policy_version is not None and checkpoint.get("policy_version") != expected_policy_version:
        raise CheckpointPolicyMismatchError(
            f"checkpoint policy_version {checkpoint.get('policy_version')!r} does not "
            f"match the expected policy_version {expected_policy_version!r}"
        )
    if expected_key_id is not None and signed_checkpoint.get("key_id") != expected_key_id:
        raise CheckpointKeyMismatchError(
            f"checkpoint key_id {signed_checkpoint.get('key_id')!r} does not match "
            f"the expected key_id {expected_key_id!r}"
        )


class TrustedCheckpointPin:
    """Stand-in for the external, non-agent-reachable 'latest known-good
    checkpoint' reference a real verifier is supposed to independently
    hold -- explicitly NOT derived from whatever checkpoint a caller
    happens to hand it at verify time. In the real design (see
    docs/discovery/signed-checkpoint-provenance-design-round7.md and PR
    #159's separate-repo proposal) this pin lives inside the separate
    owner-only repository's own Actions environment; here it is just an
    in-memory object (with optional on-disk durability via save()/load())
    so TrustedCheckpointPin.pin()'s rollback-rejection and chain-linkage
    behaviour are directly testable without a real second repo existing
    yet."""

    def __init__(
        self,
        public_key: Ed25519PublicKey,
        *,
        domain: str = DOMAIN_TAG_DEFAULT,
        expected_policy_version: str | None = None,
        expected_key_id: str | None = None,
    ):
        self._public_key = public_key
        self._domain = domain
        self._expected_policy_version = expected_policy_version
        self._expected_key_id = expected_key_id
        self._pinned: dict | None = None

    @property
    def pinned_seq(self) -> int | None:
        return None if self._pinned is None else self._pinned["checkpoint"]["seq"]

    @property
    def pinned_checkpoint(self) -> dict | None:
        """Defensive copy on every read: the caller mutating what this
        returns must never corrupt what the pin internally holds."""
        return None if self._pinned is None else copy.deepcopy(self._pinned)

    def pin(self, signed_checkpoint: dict) -> None:
        """Advances the pin to `signed_checkpoint`. Verifies the
        signature and domain first (CheckpointSignatureInvalidError /
        CheckpointDomainMismatchError), then this pin's own expected
        policy_version/key_id if configured
        (CheckpointPolicyMismatchError / CheckpointKeyMismatchError),
        then -- the owner's explicit 'reject rollback' requirement --
        refuses anything whose seq is not strictly greater than whatever
        is already pinned (CheckpointRollbackError), and refuses
        anything whose prev_checkpoint_hash does not chain from the
        currently pinned checkpoint's own real hash
        (CheckpointChainMismatchError). A validly-signed-but-OLD
        checkpoint is still rejected here: being genuinely signed is
        necessary but not sufficient to become the new 'latest trusted'
        reference. The very first checkpoint ever pinned (nothing
        pinned yet) must itself be a genesis checkpoint
        (CheckpointSequenceError otherwise) -- a pin cannot bootstrap
        itself from the MIDDLE of some history it never saw the start
        of.

        Stores (and this.pinned_checkpoint later returns) a DEEP COPY
        of `signed_checkpoint`, never the caller's own object -- the
        caller mutating the dict they passed in after this call returns
        must never be able to corrupt what the pin holds."""
        _verify_signature(signed_checkpoint, self._public_key, expected_domain=self._domain)
        _check_policy_and_key(
            signed_checkpoint,
            expected_policy_version=self._expected_policy_version,
            expected_key_id=self._expected_key_id,
        )
        checkpoint = signed_checkpoint["checkpoint"]
        new_seq = checkpoint["seq"]
        if self._pinned is not None:
            pinned_seq = self._pinned["checkpoint"]["seq"]
            if new_seq <= pinned_seq:
                raise CheckpointRollbackError(
                    f"checkpoint seq={new_seq} is not strictly greater than the "
                    f"currently pinned seq={pinned_seq} -- refusing to move the "
                    "trusted pin backward or sideways"
                )
            expected_prev_hash = checkpoint_hash(self._pinned["checkpoint"])
            if checkpoint["prev_checkpoint_hash"] != expected_prev_hash:
                raise CheckpointChainMismatchError(
                    f"new checkpoint seq={new_seq}'s prev_checkpoint_hash does not "
                    "match the real hash of the currently pinned checkpoint -- the "
                    "chain is broken"
                )
        else:
            if checkpoint.get("prev_checkpoint_hash") != GENESIS_PREV_HASH:
                raise CheckpointSequenceError(
                    "the first checkpoint ever pinned must be a genesis checkpoint "
                    "(prev_checkpoint_hash == GENESIS_PREV_HASH) -- a pin cannot "
                    "bootstrap itself from a checkpoint that claims a predecessor "
                    "it never independently verified"
                )
        self._pinned = copy.deepcopy(signed_checkpoint)

    def _restore_from_durable_storage(self, signed_checkpoint: dict) -> None:
        """Used ONLY by `load()` to restore a pin's previously-reached
        state from this process's OWN durable storage (a file only
        ever written by `save()`) across a simulated/real restart --
        NOT a general-purpose alternative to `pin()` for receiving
        checkpoints from any other caller.

        Still fully re-verifies signature, domain, policy_version and
        key_id exactly as `pin()` does -- a tampered on-disk file is
        rejected exactly as a tampered in-memory checkpoint would be,
        because forging a valid signature still requires the private
        key regardless of where the bytes came from. The one check
        deliberately NOT replayed here is 'the first checkpoint ever
        pinned must be genesis': that rule exists to stop a FRESH pin
        bootstrapping itself from an arbitrary, never-independently-
        verified middle of someone else's history. Restoring this
        process's own prior, already-chain-verified latest checkpoint
        is a different situation -- the full genesis-to-here chain was
        already verified via real pin() calls before save() ever wrote
        it, and `save()` persists only the single latest checkpoint
        (not the full chain), so there is nothing earlier available
        here to replay anyway."""
        _verify_signature(signed_checkpoint, self._public_key, expected_domain=self._domain)
        _check_policy_and_key(
            signed_checkpoint,
            expected_policy_version=self._expected_policy_version,
            expected_key_id=self._expected_key_id,
        )
        self._pinned = copy.deepcopy(signed_checkpoint)

    def save(self, path) -> None:
        """Persists the currently pinned checkpoint (if any) to `path`
        as plain JSON -- a durability mechanism, never a second trust
        path: load() below still fully re-verifies signature/domain/
        policy/key exactly as pin() would for any freshly-received
        checkpoint."""
        path = Path(path)
        if self._pinned is None:
            if path.exists():
                path.unlink()
            return
        path.write_text(
            json.dumps(self._pinned, sort_keys=True, separators=(",", ":")), encoding="utf-8",
        )

    @classmethod
    def load(
        cls,
        path,
        public_key: Ed25519PublicKey,
        *,
        domain: str = DOMAIN_TAG_DEFAULT,
        expected_policy_version: str | None = None,
        expected_key_id: str | None = None,
    ) -> "TrustedCheckpointPin":
        """Reconstructs a TrustedCheckpointPin from durable on-disk
        state -- this is what lets the independently-held 'latest
        trusted checkpoint' survive a real process restart (e.g. the
        separate verifier repo's own Actions run ending and a later run
        picking up where it left off), not merely persist within one
        in-memory test. The loaded checkpoint is NOT blindly trusted
        just because it came from disk -- signature/domain/policy/key
        are still fully re-verified (see `_restore_from_durable_storage`)
        exactly as they would be for any freshly-received checkpoint;
        disk storage is a durability mechanism, never a second, weaker
        trust path. The one check intentionally not replayed here is
        the fresh-pin genesis requirement, since this restores a single
        already chain-verified latest checkpoint this same pin
        previously reached via real pin() calls, not a bootstrap from
        an arbitrary unverified point in someone else's history.
        Returns a fresh, unpinned pin if `path` does not exist or is
        empty."""
        path = Path(path)
        pin = cls(
            public_key, domain=domain,
            expected_policy_version=expected_policy_version, expected_key_id=expected_key_id,
        )
        if not path.exists():
            return pin
        raw = path.read_text(encoding="utf-8").strip()
        if not raw:
            return pin
        pin._restore_from_durable_storage(json.loads(raw))
        return pin


def sign_pending_append_authorization(
    private_key: Ed25519PrivateKey,
    *,
    key_id: str,
    anchor_checkpoint: dict,
    authorized_up_to_seq: int,
    policy_version: str,
    domain: str = DOMAIN_TAG_DEFAULT,
) -> dict:
    """A SEPARATE, explicitly-named signed grant (not a checkpoint) the
    independent key-holder can issue to say: 'records up to
    seq=authorized_up_to_seq, appended after anchor_checkpoint, are
    pre-authorized pending the next real checkpoint that will cover them
    properly.' This exists so 'authorized pending append' is an
    explicit, separately-checked, independently-signed fact -- never
    something verify_registry_against_checkpoint_history() infers on
    its own just because trailing records happen to be present."""
    if authorized_up_to_seq <= anchor_checkpoint["seq"]:
        raise CheckpointError(
            "authorized_up_to_seq must be strictly greater than the anchor "
            "checkpoint's own seq -- a pending-append authorization that "
            "authorizes nothing new beyond what is already checkpointed is "
            "meaningless"
        )
    authorization = {
        "anchor_checkpoint_hash": checkpoint_hash(anchor_checkpoint),
        "authorized_up_to_seq": authorized_up_to_seq,
        "policy_version": policy_version,
        "domain": domain,
    }
    signature = private_key.sign(_canonicalize(authorization))
    return {"authorization": authorization, "signature": signature.hex(), "key_id": key_id}


def _verify_pending_append_authorization(
    signed_authorization: dict, anchor_checkpoint: dict, public_key: Ed25519PublicKey, *, domain: str,
) -> None:
    authorization = signed_authorization["authorization"]
    if authorization.get("domain") != domain:
        raise CheckpointDomainMismatchError(
            f"pending-append authorization domain {authorization.get('domain')!r} "
            f"does not match the expected {domain!r}"
        )
    try:
        public_key.verify(bytes.fromhex(signed_authorization["signature"]), _canonicalize(authorization))
    except InvalidSignature:
        raise PendingAppendAuthorizationError(
            "pending-append authorization signature does not verify"
        ) from None
    if authorization.get("anchor_checkpoint_hash") != checkpoint_hash(anchor_checkpoint):
        raise PendingAppendAuthorizationError(
            "pending-append authorization's anchor_checkpoint_hash does not match "
            "the actual last checkpoint being verified against -- it cannot be used "
            "to authorize trailing records appended after a DIFFERENT checkpoint "
            "than the one it was genuinely signed to extend"
        )


def _verify_chain_structure_and_each_signature(
    records: list,
    signed_checkpoints: list[dict],
    public_key: Ed25519PublicKey,
    *,
    domain: str,
    expected_policy_version: str | None,
    expected_key_id: str | None,
) -> dict:
    """Internal helper: verifies chain-SHAPE (genesis start, strict seq
    monotonicity, correct hash-chain linkage), each checkpoint's
    signature/domain/policy/key binding, and each checkpoint's
    registry_digest against the EXACT records passed in. Deliberately
    does NOT check currency against any trusted pin -- that is kept
    separate (verify_registry_against_checkpoint_history's job), so "is
    this chain internally sound" and "is this chain actually the
    current trusted one" stay two distinct, independently testable
    questions.

    Verifies every checkpoint's signature/domain/policy/key FIRST, in
    one full pass, before making ANY judgement about the (as-yet-
    unauthenticated) field contents of any of them -- an attacker who
    tampers a field must hit a signature failure, never a differently-
    labelled structural failure that happens to fire first just because
    it was checked earlier in a single combined loop.

    Returns the last signed_checkpoint in the chain, for the caller's
    own currency/trailing-records checks."""
    if not signed_checkpoints:
        raise NoTrustedCheckpointAvailableError(
            "no signed checkpoint is available to verify this registry against -- "
            "refusing to treat an unverifiable registry as authentic"
        )

    for signed_checkpoint in signed_checkpoints:
        _verify_signature(signed_checkpoint, public_key, expected_domain=domain)
        _check_policy_and_key(
            signed_checkpoint,
            expected_policy_version=expected_policy_version,
            expected_key_id=expected_key_id,
        )

    first_checkpoint = signed_checkpoints[0]["checkpoint"]
    if first_checkpoint.get("prev_checkpoint_hash") != GENESIS_PREV_HASH:
        raise CheckpointSequenceError(
            "the presented chain does not start from a genesis checkpoint "
            "(prev_checkpoint_hash == GENESIS_PREV_HASH) -- a chain that does not "
            "anchor to genesis can never be trusted as a FULL history, only ever "
            "as an unverifiable fragment"
        )

    prev_checkpoint: dict | None = None
    prev_seq: int | None = None
    for signed_checkpoint in signed_checkpoints:
        checkpoint = signed_checkpoint["checkpoint"]
        seq = checkpoint["seq"]

        if prev_seq is not None and seq <= prev_seq:
            raise CheckpointSequenceError(
                f"checkpoint seq={seq} does not strictly increase over the "
                f"immediately preceding checkpoint's seq={prev_seq}"
            )
        if prev_checkpoint is not None:
            expected_prev_hash = checkpoint_hash(prev_checkpoint)
            if checkpoint["prev_checkpoint_hash"] != expected_prev_hash:
                raise CheckpointChainMismatchError(
                    f"checkpoint seq={seq}'s prev_checkpoint_hash does not chain "
                    "from the immediately preceding checkpoint"
                )

        prefix = records[:seq]
        if len(prefix) != seq:
            raise CheckpointDigestMismatchError(
                f"checkpoint seq={seq} requires {seq} prior records to check "
                f"against, but the registry being verified only has {len(prefix)} "
                "at that position -- the records this checkpoint was genuinely "
                "signed over no longer exist there (truncation)"
            )
        actual_digest = _registry_snapshot_hash(prefix)
        if actual_digest != checkpoint["registry_digest"]:
            raise CheckpointDigestMismatchError(
                f"checkpoint seq={seq}'s signed registry_digest "
                f"({checkpoint['registry_digest']!r}) does not match the digest "
                f"independently recomputed from the records currently at that "
                f"position ({actual_digest!r}) -- the registry has diverged from "
                "what this checkpoint genuinely attests to"
            )
        prev_checkpoint = checkpoint
        prev_seq = seq

    return signed_checkpoints[-1]


def verify_registry_against_checkpoint_history(
    records: list,
    signed_checkpoints: list[dict],
    public_key: Ed25519PublicKey,
    trusted_pin: TrustedCheckpointPin,
    *,
    domain: str = DOMAIN_TAG_DEFAULT,
    mode: str = "require_latest",
    pending_append_authorization: dict | None = None,
    expected_policy_version: str | None = None,
    expected_key_id: str | None = None,
) -> None:
    """Fail-closed integrity check of `records` against a FULL ordered
    chain of independently-held signed checkpoints, cross-checked
    against an independently-pinned 'latest trusted' reference, with no
    unsigned trailing records permitted by default. Raises on the first
    problem found; returns None only if everything verifies.

    Step 1 -- internal chain soundness (unchanged from round 8): every
    checkpoint's signature/domain/policy/key binding verifies, the chain
    starts from genesis and strictly increases, each link's hash-chain
    is correct, and each checkpoint's signed registry_digest still
    equals _registry_snapshot_hash(records[:seq]) recomputed against the
    exact records passed in here. This step alone is what detects round
    7's truncation, tamper+rehash, and restore-after-revert attacks,
    and runs BEFORE any currency check below -- a chain that is not even
    internally sound is rejected on that basis regardless of pin state.

    Step 2 -- currency against the independent pin (owner-review Gap 1,
    fixed): trusted_pin must have something pinned at all
    (NoTrustedCheckpointAvailableError otherwise -- an unreachable/
    uninitialised trust anchor fails exactly like an empty checkpoint
    list). Then:
      - mode="require_latest" (the default, and the ONLY mode that
        should ever back a real currency decision): the presented
        chain's FINAL checkpoint must be byte-for-byte the SAME
        checkpoint (via checkpoint_hash equality) as trusted_pin's own
        pinned_checkpoint. A genuinely-signed-but-STALE sub-chain fails
        here even though step 1 found it internally perfect -- internal
        soundness was never the question; matching the independently-
        held latest reference is. (StaleCheckpointChainError)
      - mode="historical_verified_state": an explicitly, separately-
        named escape hatch for verifying some OLDER state really was
        genuinely attested, without claiming it is current. Still
        requires a pin to exist, and still requires the presented
        chain's final seq not to exceed trusted_pin.pinned_seq (a chain
        cannot be "historical" relative to a pin it claims to be AHEAD
        of). Deliberately does not require exact pin equality -- that
        is the entire point of this being a separate, explicitly-named
        mode rather than the silent default.

    Step 3 -- no unsigned trailing records (owner-review Gap 2, fixed):
    unless `pending_append_authorization` is given and independently
    verifies against the actual last checkpoint, `records` must contain
    EXACTLY as many entries as the final checkpoint's seq. Anything
    appended after the last checkpoint, with no checkpoint and no
    explicit authorization covering it, is rejected
    (UnsignedTrailingRecordsError) -- never silently treated as fine
    just because step 1 happened not to look at it."""
    last_checkpoint_signed = _verify_chain_structure_and_each_signature(
        records, signed_checkpoints, public_key,
        domain=domain, expected_policy_version=expected_policy_version, expected_key_id=expected_key_id,
    )
    last_checkpoint = last_checkpoint_signed["checkpoint"]
    last_seq = last_checkpoint["seq"]

    pinned = trusted_pin.pinned_checkpoint
    if pinned is None:
        raise NoTrustedCheckpointAvailableError(
            "trusted_pin has nothing pinned -- an unavailable/never-initialised "
            "independent trust anchor must fail closed exactly like an empty "
            "checkpoint list"
        )

    if mode == "require_latest":
        if checkpoint_hash(last_checkpoint) != checkpoint_hash(pinned["checkpoint"]):
            raise StaleCheckpointChainError(
                f"presented chain's final checkpoint (seq={last_seq}) is not the "
                f"same checkpoint independently pinned as latest trusted "
                f"(seq={pinned['checkpoint']['seq']}) -- a genuinely-signed-but-"
                "superseded chain is not the current state"
            )
    elif mode == "historical_verified_state":
        pinned_seq = pinned["checkpoint"]["seq"]
        if last_seq > pinned_seq:
            raise StaleCheckpointChainError(
                f"presented chain's final seq={last_seq} is NEWER than the "
                f"independently pinned latest seq={pinned_seq} -- cannot verify a "
                "state as 'historical' when it claims to be ahead of the only "
                "trusted reference point"
            )
    else:
        raise CheckpointError(f"unknown verification mode {mode!r}")

    if len(records) > last_seq:
        trailing = len(records) - last_seq
        if pending_append_authorization is None:
            raise UnsignedTrailingRecordsError(
                f"{trailing} record(s) exist beyond the last checkpoint's covered "
                f"seq={last_seq}, with no checkpoint and no explicit pending-append "
                "authorization covering them"
            )
        _verify_pending_append_authorization(
            pending_append_authorization, last_checkpoint, public_key, domain=domain,
        )
        authorized_up_to = pending_append_authorization["authorization"]["authorized_up_to_seq"]
        if len(records) > authorized_up_to:
            raise UnsignedTrailingRecordsError(
                f"{len(records)} records present, but the pending-append "
                f"authorization only covers up to seq={authorized_up_to}"
            )


def load_checkpoints(path) -> list[dict]:
    """Reads only the real, atomically-renamed path at `path` -- NEVER a
    stray `.tmp` file a crashed writer might have left behind. This is
    precisely what makes a crash between append_checkpoint_durably()'s
    tmp-file write and its final os.replace() safe to recover from: the
    reader either sees the last fully-written, complete state, or (if
    nothing was ever successfully written yet) an empty list -- it can
    never observe a half-written intermediate file, because it never
    looks at that file's path at all."""
    path = Path(path)
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read().strip()
    return json.loads(raw) if raw else []


def append_checkpoint_durably(path, signed_checkpoint: dict) -> None:
    """Appends one signed checkpoint to the on-disk append-only log at
    `path`, reusing scripts/owner_approval_nonce_ledger.py's exact
    flock()-held-lock + tmp-file + os.fsync() + os.replace() atomic-write
    primitive (itself reused from
    scripts/exhibition_identity_transaction.py's single-host offline-
    writer pattern) rather than reinventing it. os.replace() is atomic at
    the filesystem level, so a process crash at any point before it
    completes leaves `path` exactly as it was before this call started;
    load_checkpoints() never reads the `.tmp` path, so a half-written
    tmp file left behind by a crash is simply invisible to every future
    reader, not merely unlikely to be read. Linux/macOS only (imports
    fcntl) -- same pre-existing, already-documented limitation as every
    other file in this pipeline using this lock primitive."""
    import fcntl

    path = Path(path)
    lock_path = path.with_name(path.name + ".lock")
    with open(lock_path, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            existing = load_checkpoints(path)
            existing.append(signed_checkpoint)
            tmp = path.with_name(path.name + ".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(json.dumps(existing, sort_keys=True, separators=(",", ":")))
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
            fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
