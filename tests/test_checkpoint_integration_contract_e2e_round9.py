"""
Synthetic end-to-end integration test for the Step 8 signed-checkpoint
contract in docs/owner-approval-separate-repo-setup-runbook.md -- the
exact field shape a real tan-identity-verifier would need to consume
once both sides are built.

Scope, precisely: this models the CONTRACT at the interface level (the
JSON shapes exchanged between a "main repo" and a "verifier repo"), using
the exact field names reconciled this round against the REAL
scripts/exhibition_identity_signed_checkpoint.py on branch
research/identity-creation-evidence-gate (commit 6478291): seq /
registry_digest / prev_checkpoint_hash / policy_version / domain inside
the signed checkpoint object, plus signature / key_id at the envelope's
top level.

This file does NOT import that real module. The two branches
(docs/identity-owner-approval-options and
research/identity-creation-evidence-gate) remain separate and unmerged,
and that module's own docstring already documents a deliberate no-
cross-branch-import convention for exactly this reason. The real
module's own 13 tests already cover ITS internal logic (sign_checkpoint,
TrustedCheckpointPin, verify_registry_against_checkpoint_history) on its
own branch -- this file exists to prove something different: that the
*published contract shape* (what gets fetched/verified over the wire,
not the internal Python call signatures) is sufficient for an
independently-implemented verifier to do its job correctly without
trusting anything the main repo asserts, which is the actual integration
risk once two separate repos/processes are involved.

No real keys: every Ed25519 keypair here is generated fresh per test and
discarded, consistent with every other prototype in this branch
(scripts/owner_approval_prototype.py, scripts/owner_approval_nonce_ledger.py).
Nothing here is wired into any real minting path.
"""
import json
import hashlib

import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

DOMAIN = "tan-identity-checkpoint-v1"
GENESIS_PREV_HASH = "genesis"


def _canon(payload: dict) -> bytes:
    """Mirrors the real module's _canonicalize(): sorted keys, fixed
    separators, UTF-8, ensure_ascii=False. Floats are not exercised by
    this contract's fields (int seq, hex-string digests, string tags),
    so the real module's float-rejection guard is not re-implemented
    here -- it is already covered by the real module's own tests."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _registry_digest(records: list) -> str:
    """A local stand-in for the real _registry_snapshot_hash(). Not
    required to be byte-identical to the real function -- what this
    test suite is proving is that the CONTRACT's shape correctly
    detects a mismatch between what the main repo claims and what a
    verifier independently recomputes, which holds regardless of which
    concrete hash function either side actually uses, as long as both
    sides of a given deployment agree on one."""
    return hashlib.sha256(_canon({"records": records})).hexdigest()


def _checkpoint_hash(checkpoint: dict) -> str:
    return hashlib.sha256(_canon(checkpoint)).hexdigest()


class SyntheticMainRepo:
    """Stands in for taiwan-art-now: holds a registry (list of dict
    records) and proposes checkpoint requests (Step 8 S2). Computes its
    own registry_digest advisorily -- a value a real verifier must NEVER
    trust as-is, per the contract's core principle."""

    def __init__(self, records: list):
        self.records = records

    def propose_checkpoint_request(self, seq: int, commit_sha: str) -> dict:
        return {
            "proposed_seq": seq,
            "proposed_registry_digest": _registry_digest(self.records[:seq]),
            "registry_path": "scripts/exhibition_identity_registry.json",
            "registry_commit_sha": commit_sha,
        }

    def fetch_registry_at(self, commit_sha: str, seq: int) -> list:
        """Synthetic stand-in for GET /repos/.../contents/{path}?ref={sha}.
        A real verifier fetches via the public, unauthenticated contents
        API; this just returns the records a real fetch would have
        returned for that (sha, seq)."""
        return self.records[:seq]


class SyntheticVerifier:
    """Stands in for tan-identity-verifier's own Actions workflow: NEVER
    trusts proposed_registry_digest; always independently recomputes
    from fetched registry content before signing anything, and holds
    its own TrustedCheckpointPin-equivalent latest-anchor, never derived
    from caller input."""

    def __init__(self, private_key: Ed25519PrivateKey, key_id: str, policy_version: str = "v1", domain: str = DOMAIN):
        self._priv = private_key
        self.public_key = private_key.public_key()
        self.key_id = key_id
        self.policy_version = policy_version
        self.domain = domain
        self._latest: dict | None = None  # own independent pin

    def verify_and_sign(self, main_repo: SyntheticMainRepo, request: dict) -> dict:
        fetched = main_repo.fetch_registry_at(request["registry_commit_sha"], request["proposed_seq"])
        real_digest = _registry_digest(fetched)
        if real_digest != request["proposed_registry_digest"]:
            raise ValueError(
                f"main repo's proposed_registry_digest does not match the digest "
                f"independently recomputed from fetched content -- refusing to sign "
                f"unverified history (proposed={request['proposed_registry_digest']!r}, "
                f"recomputed={real_digest!r})"
            )
        prev_hash = _checkpoint_hash(self._latest["checkpoint"]) if self._latest is not None else GENESIS_PREV_HASH
        checkpoint = {
            "seq": request["proposed_seq"],
            "registry_digest": real_digest,
            "prev_checkpoint_hash": prev_hash,
            "policy_version": self.policy_version,
            "domain": self.domain,
        }
        signature = self._priv.sign(_canon(checkpoint))
        signed = {"checkpoint": checkpoint, "signature": signature.hex(), "key_id": self.key_id}
        self._advance_pin(signed)
        return signed

    def _advance_pin(self, signed: dict) -> None:
        new_seq = signed["checkpoint"]["seq"]
        if self._latest is not None and new_seq <= self._latest["checkpoint"]["seq"]:
            raise ValueError("rollback rejected -- new seq is not strictly greater than the pinned seq")
        self._latest = signed

    def latest(self) -> dict | None:
        return self._latest


def _verify_published(published: dict, public_key, expected_domain: str = DOMAIN) -> dict:
    """Stands in for the main repo's future mint-time gate (Step 8 S6):
    checks domain, then signature, over the canonical checkpoint bytes.
    Returns the inner checkpoint dict on success."""
    checkpoint = published["checkpoint"]
    if checkpoint.get("domain") != expected_domain:
        raise ValueError(f"domain mismatch: {checkpoint.get('domain')!r} != {expected_domain!r}")
    try:
        public_key.verify(bytes.fromhex(published["signature"]), _canon(checkpoint))
    except InvalidSignature:
        raise ValueError("signature does not verify against the expected public key") from None
    return checkpoint


def _gate_check_registry_against_log(records: list, checkpoints_log: list[dict], public_key, expected_domain: str = DOMAIN) -> None:
    """Fail-closed mint-time gate, full history (Step 8 S6.4): mirrors
    the real module's verify_registry_against_checkpoint_history().
    An EMPTY log is itself a rejection, never an automatic pass -- this
    is what makes round-7 attack 5 (fabricated history with zero
    genuine checkpoints ever signed) and a merely-unavailable/stale
    checkpoint store behave identically: both are 'cannot verify', and
    'cannot verify' must never silently become 'therefore authentic'."""
    if not checkpoints_log:
        raise ValueError("no trusted checkpoint available -- refusing to treat an unverifiable registry as authentic")
    prev_checkpoint = None
    for published in checkpoints_log:
        checkpoint = _verify_published(published, public_key, expected_domain)
        if prev_checkpoint is not None:
            if checkpoint["prev_checkpoint_hash"] != _checkpoint_hash(prev_checkpoint):
                raise ValueError(f"checkpoint seq={checkpoint['seq']}'s prev_checkpoint_hash does not chain correctly")
        seq = checkpoint["seq"]
        prefix = records[:seq]
        if len(prefix) != seq:
            raise ValueError(f"checkpoint seq={seq} requires {seq} records but only {len(prefix)} exist -- truncation")
        actual_digest = _registry_digest(prefix)
        if actual_digest != checkpoint["registry_digest"]:
            raise ValueError(f"checkpoint seq={seq}'s signed registry_digest does not match the records currently at that position")
        prev_checkpoint = checkpoint


@pytest.fixture
def verifier():
    key = Ed25519PrivateKey.generate()
    return SyntheticVerifier(key, key_id="verifier-key-1")


@pytest.fixture
def main_repo():
    records = [{"id": i, "museum": "m", "title_zh": f"title-{i}"} for i in range(5)]
    return SyntheticMainRepo(records)


def test_full_round_trip_accepted(main_repo, verifier):
    """Happy path: main repo proposes, verifier independently recomputes
    and signs its own checkpoint, mint-time gate accepts the published
    result."""
    request = main_repo.propose_checkpoint_request(seq=3, commit_sha="abc123")
    signed = verifier.verify_and_sign(main_repo, request)
    checkpoint = _verify_published(signed, verifier.public_key)
    assert checkpoint["seq"] == 3
    assert checkpoint["registry_digest"] == _registry_digest(main_repo.records[:3])
    assert checkpoint["prev_checkpoint_hash"] == GENESIS_PREV_HASH


def test_hash_chain_links_across_successive_checkpoints(main_repo, verifier):
    req1 = main_repo.propose_checkpoint_request(seq=2, commit_sha="sha1")
    signed1 = verifier.verify_and_sign(main_repo, req1)
    req2 = main_repo.propose_checkpoint_request(seq=4, commit_sha="sha2")
    signed2 = verifier.verify_and_sign(main_repo, req2)
    assert signed2["checkpoint"]["prev_checkpoint_hash"] == _checkpoint_hash(signed1["checkpoint"])


def test_verifier_never_signs_a_tampered_proposed_digest(main_repo, verifier):
    """The main repo lies about its own digest (e.g. a main-repo writer
    tampered with content then recomputed a matching-looking hash by
    hand, round-7 attack 2b) -- the verifier must catch this because it
    independently recomputes from FETCHED content, never trusting the
    proposed field."""
    request = main_repo.propose_checkpoint_request(seq=3, commit_sha="abc123")
    request["proposed_registry_digest"] = "0" * 64  # forged
    with pytest.raises(ValueError, match="refusing to sign unverified history"):
        verifier.verify_and_sign(main_repo, request)
    assert verifier.latest() is None  # nothing was signed


def test_mint_time_gate_rejects_fabricated_history_with_no_genuine_checkpoint(main_repo, verifier):
    """Round-7 attack 5 (fully fabricated, internally self-consistent
    history): a mint-time gate presented with a registry that has NO
    corresponding genuine checkpoint log at all must refuse to treat
    'nothing to check against' as 'therefore authentic'."""
    with pytest.raises(ValueError, match="no trusted checkpoint available"):
        _gate_check_registry_against_log(main_repo.records, checkpoints_log=[], public_key=verifier.public_key)


def test_mint_time_gate_detects_truncation_reuse(main_repo, verifier):
    """Round-7 attack 3: a record exposed by a conflicting checkpoint is
    truncated and a later, different record shifts into its vacated
    position. The gate must recompute the digest at the checkpointed seq
    against whatever records are THERE NOW, not trust that the position
    still means what it meant when signed -- run through the actual
    gate function, not just a digest comparison in the test body."""
    request = main_repo.propose_checkpoint_request(seq=3, commit_sha="abc123")
    signed = verifier.verify_and_sign(main_repo, request)

    tampered_records = list(main_repo.records)
    tampered_records[2] = {"id": 2, "museum": "m", "title_zh": "a completely different show"}

    with pytest.raises(ValueError, match="does not match the records currently at that position"):
        _gate_check_registry_against_log(tampered_records, checkpoints_log=[signed], public_key=verifier.public_key)


def test_mint_time_gate_detects_restore_after_revert(main_repo, verifier):
    """Round-7 attack 4: a registry reverted to an earlier state and then
    re-diverged differently. Prior rounds found this 'not even
    classifiable' at the content level alone -- the checkpoint chain
    makes it detectable because a checkpoint signed over the original
    branch's state at seq=4 no longer matches the diverged branch's
    records at that same seq, run through the actual gate function."""
    original_branch_request = main_repo.propose_checkpoint_request(seq=4, commit_sha="sha-original")
    signed_original = verifier.verify_and_sign(main_repo, original_branch_request)

    diverged_records = list(main_repo.records)
    diverged_records[3] = {"id": 3, "museum": "m", "title_zh": "diverged-after-restore"}

    with pytest.raises(ValueError, match="does not match the records currently at that position"):
        _gate_check_registry_against_log(diverged_records, checkpoints_log=[signed_original], public_key=verifier.public_key)


def test_mint_time_gate_accepts_genuine_unmodified_history(main_repo, verifier):
    """Positive control for the gate function itself: a genuinely signed,
    unmodified checkpoint log against the exact records it was signed
    over must pass with no exception -- proves the gate isn't simply
    rejecting everything."""
    req1 = main_repo.propose_checkpoint_request(seq=2, commit_sha="sha1")
    signed1 = verifier.verify_and_sign(main_repo, req1)
    req2 = main_repo.propose_checkpoint_request(seq=5, commit_sha="sha2")
    signed2 = verifier.verify_and_sign(main_repo, req2)
    _gate_check_registry_against_log(main_repo.records, checkpoints_log=[signed1, signed2], public_key=verifier.public_key)


def test_mint_time_gate_detects_broken_chain_link(main_repo, verifier):
    """A checkpoint log where an entry's prev_checkpoint_hash does not
    match the real hash of the entry that's supposed to precede it --
    the chain link itself forged or corrupted -- must be rejected even
    if both entries are individually, genuinely signed."""
    req1 = main_repo.propose_checkpoint_request(seq=2, commit_sha="sha1")
    signed1 = verifier.verify_and_sign(main_repo, req1)
    req2 = main_repo.propose_checkpoint_request(seq=4, commit_sha="sha2")
    signed2 = verifier.verify_and_sign(main_repo, req2)

    # Forge a broken chain link, then re-sign over the broken checkpoint
    # with the SAME (real) verifier key, so the signature itself is
    # genuinely valid -- only the chain linkage is wrong.
    broken_checkpoint = dict(signed2["checkpoint"])
    broken_checkpoint["prev_checkpoint_hash"] = "0" * 64
    broken_signature = verifier._priv.sign(_canon(broken_checkpoint))
    broken_signed2 = {"checkpoint": broken_checkpoint, "signature": broken_signature.hex(), "key_id": signed2["key_id"]}

    with pytest.raises(ValueError, match="does not chain correctly"):
        _gate_check_registry_against_log(main_repo.records, checkpoints_log=[signed1, broken_signed2], public_key=verifier.public_key)


def test_published_checkpoint_domain_mismatch_is_rejected(main_repo, verifier):
    """A checkpoint genuinely signed for a different domain/context must
    not verify under this one, even with a structurally valid
    signature."""
    request = main_repo.propose_checkpoint_request(seq=2, commit_sha="abc123")
    signed = verifier.verify_and_sign(main_repo, request)
    signed["checkpoint"] = dict(signed["checkpoint"])
    signed["checkpoint"]["domain"] = "some-other-signing-context-v1"
    with pytest.raises(ValueError, match="domain mismatch"):
        _verify_published(signed, verifier.public_key)


def test_published_checkpoint_signature_forged_by_wrong_key_is_rejected(main_repo, verifier):
    """Standing in for 'an agent trying to forge the verifier's own
    verdict without the verifier's private key' -- a different keypair's
    signature over the identical checkpoint bytes must not verify
    against the real verifier's public key."""
    request = main_repo.propose_checkpoint_request(seq=2, commit_sha="abc123")
    signed = verifier.verify_and_sign(main_repo, request)

    forger_key = Ed25519PrivateKey.generate()
    forged_signature = forger_key.sign(_canon(signed["checkpoint"]))
    signed["signature"] = forged_signature.hex()

    with pytest.raises(ValueError, match="signature does not verify"):
        _verify_published(signed, verifier.public_key)


def test_rollback_is_rejected_by_the_verifiers_own_pin(main_repo, verifier):
    """A validly-signed-but-OLD checkpoint must not move the verifier's
    own latest-anchor backward, even if it is genuinely signed -- an
    attacker who once had legitimate signing access, or who replays an
    old genuinely-signed checkpoint, does not get to roll the pin back."""
    req_a = main_repo.propose_checkpoint_request(seq=4, commit_sha="sha-a")
    verifier.verify_and_sign(main_repo, req_a)
    req_b = main_repo.propose_checkpoint_request(seq=2, commit_sha="sha-b")
    with pytest.raises(ValueError, match="rollback rejected"):
        verifier.verify_and_sign(main_repo, req_b)
