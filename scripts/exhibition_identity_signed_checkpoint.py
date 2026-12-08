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
    (docs/exhibition-identity-owner-approval-options.md) -- here it is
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
"""
from __future__ import annotations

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
    happen silently."""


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
    prev_checkpoint_hash chain link embedded in the NEXT checkpoint."""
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
    a convenience shortcut callers are expected to use."""
    real_digest = _registry_snapshot_hash(records[:seq])
    if claimed_registry_digest is not None and claimed_registry_digest != real_digest:
        raise SignerDigestMismatchError(
            f"caller-claimed registry digest {claimed_registry_digest!r} does not "
            f"match the digest independently recomputed from the real records "
            f"({real_digest!r}) -- refusing to sign arbitrary unverified history"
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


class TrustedCheckpointPin:
    """Stand-in for the external, non-agent-reachable 'latest known-good
    checkpoint' reference a real verifier is supposed to independently
    hold -- explicitly NOT derived from whatever checkpoint a caller
    happens to hand it at verify time. In the real design (see
    docs/discovery/signed-checkpoint-provenance-design-round7.md and PR
    #159's separate-repo proposal) this pin lives inside the separate
    owner-only repository's own Actions environment; here it is just an
    in-memory object so TrustedCheckpointPin.pin()'s rollback-rejection
    and chain-linkage behaviour are directly testable without a real
    second repo existing yet."""

    def __init__(self, public_key: Ed25519PublicKey, *, domain: str = DOMAIN_TAG_DEFAULT):
        self._public_key = public_key
        self._domain = domain
        self._pinned: dict | None = None

    @property
    def pinned_seq(self) -> int | None:
        return None if self._pinned is None else self._pinned["checkpoint"]["seq"]

    @property
    def pinned_checkpoint(self) -> dict | None:
        return self._pinned

    def pin(self, signed_checkpoint: dict) -> None:
        """Advances the pin to `signed_checkpoint`. Verifies the
        signature and domain first (CheckpointSignatureInvalidError /
        CheckpointDomainMismatchError), then -- the owner's explicit
        'reject rollback' requirement -- refuses anything whose seq is
        not strictly greater than whatever is already pinned
        (CheckpointRollbackError), and refuses anything whose
        prev_checkpoint_hash does not chain from the currently pinned
        checkpoint's own real hash (CheckpointChainMismatchError). A
        validly-signed-but-OLD checkpoint is still rejected here: being
        genuinely signed is necessary but not sufficient to become the
        new 'latest trusted' reference."""
        _verify_signature(signed_checkpoint, self._public_key, expected_domain=self._domain)
        new_seq = signed_checkpoint["checkpoint"]["seq"]
        if self._pinned is not None:
            pinned_seq = self._pinned["checkpoint"]["seq"]
            if new_seq <= pinned_seq:
                raise CheckpointRollbackError(
                    f"checkpoint seq={new_seq} is not strictly greater than the "
                    f"currently pinned seq={pinned_seq} -- refusing to move the "
                    "trusted pin backward or sideways"
                )
            expected_prev_hash = checkpoint_hash(self._pinned["checkpoint"])
            if signed_checkpoint["checkpoint"]["prev_checkpoint_hash"] != expected_prev_hash:
                raise CheckpointChainMismatchError(
                    f"new checkpoint seq={new_seq}'s prev_checkpoint_hash does not "
                    "match the real hash of the currently pinned checkpoint -- the "
                    "chain is broken"
                )
        self._pinned = signed_checkpoint


def verify_registry_against_checkpoint_history(
    records: list,
    signed_checkpoints: list[dict],
    public_key: Ed25519PublicKey,
    *,
    domain: str = DOMAIN_TAG_DEFAULT,
) -> None:
    """Fail-closed integrity check of `records` against a FULL ordered
    chain of independently-held signed checkpoints (not merely the
    single latest pin) -- this is what detects a mismatch at ANY
    historical seq, not just the most recent one, which is exactly what
    round 7's truncation, tamper+rehash, and restore-after-revert attacks
    each require (the stolen/tampered/diverged record is very often NOT
    at the latest position). Raises on the first problem found; returns
    None only if every checkpoint's signed registry_digest still equals
    _registry_snapshot_hash(records[:seq]) recomputed against the exact
    records passed in here, AND the chain itself links correctly.

    An EMPTY checkpoint list is itself a rejection
    (NoTrustedCheckpointAvailableError), never an automatic pass -- this
    is what makes an unavailable/stale checkpoint store and round 7's
    fully-fabricated-history attack (zero genuine checkpoints were ever
    signed for a made-up registry) behave identically: both are
    'cannot verify', and 'cannot verify' must never be silently treated
    as 'therefore authentic.'"""
    if not signed_checkpoints:
        raise NoTrustedCheckpointAvailableError(
            "no signed checkpoint is available to verify this registry against -- "
            "refusing to treat an unverifiable registry as authentic"
        )
    prev_checkpoint: dict | None = None
    for signed_checkpoint in signed_checkpoints:
        _verify_signature(signed_checkpoint, public_key, expected_domain=domain)
        checkpoint = signed_checkpoint["checkpoint"]
        if prev_checkpoint is not None:
            expected_prev_hash = checkpoint_hash(prev_checkpoint)
            if checkpoint["prev_checkpoint_hash"] != expected_prev_hash:
                raise CheckpointChainMismatchError(
                    f"checkpoint seq={checkpoint['seq']}'s prev_checkpoint_hash does "
                    "not chain from the immediately preceding checkpoint"
                )
        seq = checkpoint["seq"]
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
