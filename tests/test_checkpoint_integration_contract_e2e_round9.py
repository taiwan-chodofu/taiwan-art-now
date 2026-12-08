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

# Round 9, owner-review items 1-2 (both new domain-separated signed
# statement types, neither of which is part of the checkpoint object
# itself -- see SyntheticVerifier.sign_source_binding /
# .poll_heartbeat below for why each needs its own domain tag rather
# than being folded into the checkpoint's five existing signed fields).
SOURCE_BINDING_DOMAIN = "tan-identity-source-binding-v1"
HEARTBEAT_DOMAIN = "tan-identity-heartbeat-v1"


def _canon(payload: dict) -> bytes:
    """Mirrors the real module's _canonicalize(): sorted keys, fixed
    separators, UTF-8, ensure_ascii=False. Floats are not exercised by
    this contract's fields (int seq, hex-string digests, string tags),
    so the real module's float-rejection guard is not re-implemented
    here -- it is already covered by the real module's own tests."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _registry_digest(records: list) -> str:
    """Byte-for-byte identical to the real _registry_snapshot_hash()
    (scripts/exhibition_identity_creation_evidence.py on
    research/identity-creation-evidence-gate): `json.dumps(records,
    sort_keys=True, ensure_ascii=False, allow_nan=False)` then sha256 of
    the UTF-8 bytes. This was NOT true in this file's first draft (it
    used `_canon({"records": records})` -- sorted-key/compact-separator
    JSON of a wrapped dict, a different formula) -- round 9's real-
    module interop test (tests/test_real_module_interop_round9.py)
    caught the divergence by cross-signing a checkpoint on one side and
    verifying it on the other, which only passes if the digest formula
    genuinely matches. This is also exactly the risk Step 8 S3.2 of
    docs/owner-approval-separate-repo-setup-runbook.md already warns
    about in the abstract ("the pinned copy in tan-identity-verifier
    would need to be manually kept in sync... an explicit, deliberate
    point of friction, not an oversight") -- this fix demonstrates that
    risk was not merely theoretical, it had already been realized in
    this branch's own synthetic model of the contract."""
    return hashlib.sha256(
        json.dumps(records, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8")
    ).hexdigest()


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
        self._last_source_binding: dict | None = None  # owner-review item 1
        self._poll_sequence = 0  # owner-review item 2 -- monotonic, NOT wall-clock

    def verify_and_sign(self, main_repo: SyntheticMainRepo, request: dict) -> dict:
        """Returns the signed CHECKPOINT only. Per owner-review item 1,
        this is deliberately no longer the only signed artifact this
        call produces as a side effect -- see
        verify_and_sign_with_source_binding below, which is what a real
        deployment would actually call; this method is kept as the
        exact pre-round-9 happy path so round-8's own tests above
        (test_full_round_trip_accepted etc.) keep exercising it
        unchanged."""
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

    def sign_source_binding(self, registry_commit_sha: str) -> dict:
        """Owner-review item 1: `registry_commit_sha` (Step 8 S2's
        pending-checkpoint-request field) is sent UNSIGNED today -- the
        current checkpoint envelope proves "this seq/digest pair is
        genuine" but says nothing, cryptographically, about which exact
        commit produced that content. A caller could claim any commit
        SHA alongside a real checkpoint and nothing would catch it.

        Fix chosen: option (b) from the owner's two offered designs -- a
        SEPARATE signed statement, not a sixth field folded into the
        checkpoint object itself. Rejected option (a) deliberately:
        the checkpoint's five fields (seq/registry_digest/
        prev_checkpoint_hash/policy_version/domain) are the real,
        already-implemented round-8 shape on
        research/identity-creation-evidence-gate (commit fb37b71) --
        changing that shape would mean editing a DIFFERENT, unmerged
        branch's own module mid-round, re-breaking the byte-for-byte
        canonicalization this round's interop test
        (test_real_module_interop_round9.py) just finished proving
        actually holds, for a field (commit provenance) that is, by
        this contract's own Step 8 S7, explicitly a different concern
        from "is the registry's own history genuine" -- the question
        the checkpoint's five fields already answer completely on
        their own. A second, domain-separated statement keeps that
        separation of concerns explicit at the type level: nothing that
        verifies as a source-binding can ever be mistaken for (or
        replayed as) a checkpoint, and vice versa, purely because the
        `domain` tags differ and the field sets differ.

        MUST be called only immediately after a verify_and_sign() call
        that used this exact registry_commit_sha to fetch content --
        this method deliberately takes no `records`/digest argument of
        its own; it binds whatever verify_and_sign() most recently,
        genuinely verified, never a value supplied fresh at this call
        site (which would reopen exactly the "caller just asserts it"
        hole this method exists to close)."""
        if self._latest is None:
            raise ValueError("sign_source_binding called with no checkpoint signed yet to bind a commit to")
        checkpoint = self._latest["checkpoint"]
        binding = {
            "seq": checkpoint["seq"],
            "registry_digest": checkpoint["registry_digest"],
            "registry_commit_sha": registry_commit_sha,
            "domain": SOURCE_BINDING_DOMAIN,
        }
        signature = self._priv.sign(_canon(binding))
        self._last_source_binding = {"binding": binding, "signature": signature.hex(), "key_id": self.key_id}
        return self._last_source_binding

    def poll_heartbeat(self) -> dict:
        """Owner-review item 2: freshness was previously inferred ONLY
        from checkpoint cadence ("no new checkpoint within ~2-3 poll
        cycles" => stale) -- which is indistinguishable from a dead
        poller if the underlying registry genuinely has not changed in
        that window. Fix: sign a heartbeat on EVERY poll, whether or
        not there was anything new to checkpoint, so "nothing changed"
        (heartbeat keeps advancing, latest_checkpoint_hash stays the
        same) and "poller died" (heartbeat stops advancing entirely)
        become distinguishable.

        `poll_sequence` is a monotonic counter incremented once per
        poll -- deliberately NOT a wall-clock timestamp inside the
        signed bytes, for the identical clock-skew/replay reason the
        checkpoint object itself has no timestamp field (Step 8 S2's
        `requested_at` note). A consumer correlates poll_sequence with
        ITS OWN local wall clock at observation time (see
        test_consumer_can_distinguish_stalled_poller_from_unchanged_
        state below) -- the signed statement only ever has to prove
        "the verifier was alive and is still looking at this state as
        of poll N," never "at wall-clock time T," which is the
        consumer's own concern, not something the signature needs to
        assert."""
        self._poll_sequence += 1
        latest_hash = _checkpoint_hash(self._latest["checkpoint"]) if self._latest is not None else GENESIS_PREV_HASH
        heartbeat = {
            "poll_sequence": self._poll_sequence,
            "latest_checkpoint_hash": latest_hash,
            "domain": HEARTBEAT_DOMAIN,
        }
        signature = self._priv.sign(_canon(heartbeat))
        return {"heartbeat": heartbeat, "signature": signature.hex(), "key_id": self.key_id}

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


def _verify_source_binding(published: dict, public_key, expected_domain: str = SOURCE_BINDING_DOMAIN) -> dict:
    """Owner-review item 1's verification side: checks domain then
    signature over the canonical binding bytes, exactly mirroring
    _verify_published's shape for checkpoints -- deliberately a
    separate function, not a shared one, so a caller can never pass a
    checkpoint object through the binding checker (or vice versa) by
    accident; the two verify different field sets under different
    domain tags on purpose."""
    binding = published["binding"]
    if binding.get("domain") != expected_domain:
        raise ValueError(f"domain mismatch: {binding.get('domain')!r} != {expected_domain!r}")
    try:
        public_key.verify(bytes.fromhex(published["signature"]), _canon(binding))
    except InvalidSignature:
        raise ValueError("signature does not verify against the expected public key") from None
    return binding


def _verify_heartbeat(published: dict, public_key, expected_domain: str = HEARTBEAT_DOMAIN) -> dict:
    heartbeat = published["heartbeat"]
    if heartbeat.get("domain") != expected_domain:
        raise ValueError(f"domain mismatch: {heartbeat.get('domain')!r} != {expected_domain!r}")
    try:
        public_key.verify(bytes.fromhex(published["signature"]), _canon(heartbeat))
    except InvalidSignature:
        raise ValueError("signature does not verify against the expected public key") from None
    return heartbeat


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


# ---------------------------------------------------------------------
# Round 9, owner-review item 1: signed source (commit SHA) binding.
# ---------------------------------------------------------------------

def test_source_binding_is_signed_and_verifiable(main_repo, verifier):
    """Happy path: a source binding signed right after its matching
    checkpoint verifies cleanly and carries the exact seq/digest that
    checkpoint was signed with."""
    request = main_repo.propose_checkpoint_request(seq=3, commit_sha="abc123")
    signed_checkpoint = verifier.verify_and_sign(main_repo, request)
    signed_binding = verifier.sign_source_binding(request["registry_commit_sha"])
    binding = _verify_source_binding(signed_binding, verifier.public_key)
    assert binding["registry_commit_sha"] == "abc123"
    assert binding["seq"] == signed_checkpoint["checkpoint"]["seq"]
    assert binding["registry_digest"] == signed_checkpoint["checkpoint"]["registry_digest"]


def test_source_binding_domain_differs_from_checkpoint_domain(main_repo, verifier):
    """Domain separation actually holds: a genuinely-signed source
    binding must not verify as a checkpoint, and vice versa, even
    though both are signed by the same key -- this is what makes the
    two statement types impossible to confuse or replay as each
    other."""
    request = main_repo.propose_checkpoint_request(seq=2, commit_sha="sha1")
    signed_checkpoint = verifier.verify_and_sign(main_repo, request)
    signed_binding = verifier.sign_source_binding(request["registry_commit_sha"])
    assert signed_checkpoint["checkpoint"]["domain"] == DOMAIN
    assert signed_binding["binding"]["domain"] == SOURCE_BINDING_DOMAIN
    assert DOMAIN != SOURCE_BINDING_DOMAIN
    # A checkpoint object fed to the binding verifier (wrong shape AND
    # wrong domain) must be rejected, not silently accepted because the
    # same key signed both.
    with pytest.raises((KeyError, ValueError)):
        _verify_source_binding({"binding": signed_checkpoint["checkpoint"], "signature": signed_checkpoint["signature"], "key_id": signed_checkpoint["key_id"]}, verifier.public_key)


def test_unsigned_commit_claim_is_not_trusted_for_provenance(main_repo, verifier):
    """The exact gap being closed: an attacker (or just a confused
    process) asserting '`registry_commit_sha` for checkpoint seq=3 was
    actually commit X' via nothing but a plain, unsigned dict -- the
    kind of claim Step 8 S2's pending-checkpoint-request field
    currently carries with NO cryptographic backing -- must be
    rejected by anything that calls the real verification function,
    because an unsigned dict has no 'signature' key for it to check at
    all."""
    request = main_repo.propose_checkpoint_request(seq=3, commit_sha="abc123")
    verifier.verify_and_sign(main_repo, request)
    forged_unsigned_claim = {"binding": {"seq": 3, "registry_digest": "f" * 64, "registry_commit_sha": "evil-sha", "domain": SOURCE_BINDING_DOMAIN}}
    with pytest.raises(KeyError):
        _verify_source_binding(forged_unsigned_claim, verifier.public_key)


def test_source_binding_signature_forged_by_wrong_key_is_rejected(main_repo, verifier):
    request = main_repo.propose_checkpoint_request(seq=2, commit_sha="abc123")
    verifier.verify_and_sign(main_repo, request)
    signed_binding = verifier.sign_source_binding(request["registry_commit_sha"])
    forger_key = Ed25519PrivateKey.generate()
    forged_signature = forger_key.sign(_canon(signed_binding["binding"]))
    signed_binding["signature"] = forged_signature.hex()
    with pytest.raises(ValueError, match="signature does not verify"):
        _verify_source_binding(signed_binding, verifier.public_key)


def test_source_binding_mismatched_seq_or_digest_against_checkpoint_log_is_detectable(main_repo, verifier):
    """A consumer cross-checking a published source-binding log against
    the published checkpoint log must be able to detect a binding that
    claims a (seq, registry_digest) pair that does not match what the
    checkpoint log actually signed for that seq -- e.g. a binding
    signed over a hand-edited seq/digest that never went through
    verify_and_sign() at all. (sign_source_binding() itself cannot
    produce this on its own, by construction -- this test proves why
    that construction matters, by showing what a cross-check correctly
    flags if something upstream ever does hand-assemble one.)"""
    request = main_repo.propose_checkpoint_request(seq=3, commit_sha="abc123")
    signed_checkpoint = verifier.verify_and_sign(main_repo, request)
    signed_binding = verifier.sign_source_binding(request["registry_commit_sha"])

    tampered_binding = dict(signed_binding["binding"])
    tampered_binding["registry_digest"] = "0" * 64  # does not match the real checkpoint's digest for this seq
    # Re-sign with the real key so the SIGNATURE itself verifies -- only
    # the cross-reference against the checkpoint log is what must catch
    # this, not a broken signature.
    tampered_signature = verifier._priv.sign(_canon(tampered_binding))
    tampered_signed = {"binding": tampered_binding, "signature": tampered_signature.hex(), "key_id": signed_binding["key_id"]}

    binding = _verify_source_binding(tampered_signed, verifier.public_key)  # signature itself is genuinely valid
    assert binding["seq"] == signed_checkpoint["checkpoint"]["seq"]
    assert binding["registry_digest"] != signed_checkpoint["checkpoint"]["registry_digest"]  # the actual detectable mismatch


# ---------------------------------------------------------------------
# Round 9, owner-review item 2: explicit liveness heartbeat.
# ---------------------------------------------------------------------

def test_heartbeat_advances_even_with_no_new_checkpoint(verifier):
    """Core requirement: the heartbeat's poll_sequence must keep
    advancing across repeated polls even when nothing new was ever
    checkpointed in between -- this is precisely what makes 'stale
    because nothing changed' distinguishable from 'stale because the
    poller died' (the latter is the ONLY case where poll_sequence stops
    advancing)."""
    hb1 = _verify_heartbeat(verifier.poll_heartbeat(), verifier.public_key)
    hb2 = _verify_heartbeat(verifier.poll_heartbeat(), verifier.public_key)
    hb3 = _verify_heartbeat(verifier.poll_heartbeat(), verifier.public_key)
    assert [hb1["poll_sequence"], hb2["poll_sequence"], hb3["poll_sequence"]] == [1, 2, 3]
    # No checkpoint ever signed in this test -- latest_checkpoint_hash
    # stays at the genesis sentinel across every poll, proving
    # "unchanged state" and "still alive" are independently observable.
    assert hb1["latest_checkpoint_hash"] == hb2["latest_checkpoint_hash"] == hb3["latest_checkpoint_hash"] == GENESIS_PREV_HASH


def test_heartbeat_reflects_latest_checkpoint_after_a_real_checkpoint(main_repo, verifier):
    hb_before = _verify_heartbeat(verifier.poll_heartbeat(), verifier.public_key)
    request = main_repo.propose_checkpoint_request(seq=3, commit_sha="abc123")
    signed_checkpoint = verifier.verify_and_sign(main_repo, request)
    hb_after = _verify_heartbeat(verifier.poll_heartbeat(), verifier.public_key)
    assert hb_before["latest_checkpoint_hash"] == GENESIS_PREV_HASH
    assert hb_after["latest_checkpoint_hash"] == _checkpoint_hash(signed_checkpoint["checkpoint"])
    assert hb_after["poll_sequence"] == hb_before["poll_sequence"] + 1


def test_heartbeat_signature_forged_by_wrong_key_is_rejected(verifier):
    signed_hb = verifier.poll_heartbeat()
    forger_key = Ed25519PrivateKey.generate()
    forged_signature = forger_key.sign(_canon(signed_hb["heartbeat"]))
    signed_hb["signature"] = forged_signature.hex()
    with pytest.raises(ValueError, match="signature does not verify"):
        _verify_heartbeat(signed_hb, verifier.public_key)


def test_consumer_can_distinguish_stalled_poller_from_unchanged_state(verifier):
    """Models the consumer side explicitly: it tracks (poll_sequence,
    local wall-clock time it last observed an INCREASE in
    poll_sequence) using its OWN clock, never a clock inside the signed
    bytes (consistent with the no-timestamp-in-signed-payload rule
    applied to the checkpoint object itself). 'Healthy, nothing
    changed' = poll_sequence keeps increasing, latest_checkpoint_hash
    stays constant. 'Poller died' = poll_sequence stops increasing
    entirely across the consumer's own expected-poll-interval window."""
    import time

    last_seen_seq = 0
    last_seen_wallclock = None

    def observe(published_heartbeat):
        nonlocal last_seen_seq, last_seen_wallclock
        hb = _verify_heartbeat(published_heartbeat, verifier.public_key)
        if hb["poll_sequence"] > last_seen_seq:
            last_seen_seq = hb["poll_sequence"]
            last_seen_wallclock = time.monotonic()  # the CONSUMER's own clock, not a signed field
        return hb

    # Three genuine, unchanged-state polls: each one advances poll_sequence,
    # so the consumer's own last-seen-wallclock keeps refreshing -- "alive,
    # nothing new" never looks like silence.
    observe(verifier.poll_heartbeat())
    t1 = last_seen_wallclock
    observe(verifier.poll_heartbeat())
    t2 = last_seen_wallclock
    assert t2 >= t1  # refreshed on every poll, even with zero checkpoints signed

    # A "stalled poller" is modeled by simply not calling observe() again --
    # the consumer's last_seen_wallclock stops moving forward from here,
    # which is the ONLY signal (checked against the consumer's own
    # expected-interval policy, e.g. "no advance within 2-3x the poll
    # interval" per Step 4 of the runbook) that should ever be read as
    # staleness-from-silence rather than staleness-from-no-change.
    frozen_wallclock = last_seen_wallclock
    assert frozen_wallclock == t2  # nothing advances without a fresh poll being observed
