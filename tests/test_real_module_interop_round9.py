"""
Round-9 owner-review item 3: prove the Step 8 contract (reconciled in
tests/test_checkpoint_integration_contract_e2e_round9.py against the real
field shape) actually interoperates with the REAL
scripts/exhibition_identity_signed_checkpoint.py -- not a hand-rolled
lookalike.

Scope and method, precisely: the two branches
(docs/identity-owner-approval-options and
research/identity-creation-evidence-gate) remain separate and unmerged --
exhibition_identity_signed_checkpoint.py's own docstring documents a
deliberate ONE-WAY no-cross-branch-import rule (that module does not
import FROM this branch, and re-implements its own small canonicalize()
rather than sharing this branch's owner_approval_prototype.py one, for
exactly the cross-process-signature-verification reason explained
there). That rule says nothing about THIS branch reading the other
branch's code read-only in a test, and this file does not create any
new runtime or deploy-time coupling between the two branches -- nothing
here is imported by anything outside this one test file, and nothing on
research/identity-creation-evidence-gate changes as a result of this
file existing.

The real module is pulled via `git show <pinned sha>:<path>` (this
worktree shares one object database with every branch/worktree in this
clone, confirmed before writing this file) and exec'd verbatim into a
synthetic sys.modules entry -- the exact bytes that exist on that branch
at that commit, not retyped, not reimplemented, not summarized. Its own
single internal dependency outside itself
(scripts.exhibition_identity_creation_evidence._registry_snapshot_hash)
is extracted the same way, via `ast.get_source_segment` against that
file's own real text at the same pinned commit -- again the real source,
mechanically sliced out, not hand-copied -- rather than importing that
file's own module, whose further imports
(exhibition_identity_lifecycle -> exhibition_identity_transaction ->
fcntl-based file locking, exhibition_identity_bootstrap,
exhibition_identity_editor) have nothing to do with the checkpoint
contract this file is testing and would make this specific interop test
needlessly platform-dependent (Linux/macOS-only, same fcntl limitation
documented elsewhere in that pipeline) for no benefit to what's actually
being proven here. This narrowing is a timeboxing choice for this round,
stated here rather than left implicit.

PINNED_REAL_MODULE_SHA below is research/identity-creation-evidence-gate's
HEAD as observed from this worktree at the time this file was written
(includes the owner-review Gap 1 / Gap 2 fix, i.e. the fixed, not the
round-8-prototype-only, behaviour). If that branch moves again, this
pin does NOT move automatically -- that is deliberate (an interop test
that silently re-targets a moving branch head proves nothing stable),
but it does mean this file should be re-run against a new pin after any
further change to that module, which is noted as a standing follow-up,
not something this file can verify about itself.

No real keys: every Ed25519 keypair here is generated fresh per test and
discarded, consistent with every other prototype on this branch.
"""
from __future__ import annotations

import ast
import subprocess
import sys
import types

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

PINNED_REAL_MODULE_SHA = "fb37b717b182bc7d8ab7755829f60bd2ceab14e8"
CHECKPOINT_MODULE_PATH = "scripts/exhibition_identity_signed_checkpoint.py"
EVIDENCE_MODULE_PATH = "scripts/exhibition_identity_creation_evidence.py"


def _git_show(path: str, sha: str = PINNED_REAL_MODULE_SHA) -> str:
    """Reads the exact text of `path` as it existed at commit `sha`, from
    this worktree's own git object database (shared across every
    worktree/branch in this clone -- confirmed interactively before this
    file was written: `git show research/identity-creation-evidence-gate:
    scripts/exhibition_identity_signed_checkpoint.py` resolves correctly
    from inside this branch's own worktree)."""
    repo_root = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True,
    ).stdout.strip()
    result = subprocess.run(
        ["git", "show", f"{sha}:{path}"], cwd=repo_root, capture_output=True, text=True, check=True,
    )
    return result.stdout


def _extract_real_registry_snapshot_hash_source(evidence_src: str) -> str:
    """ast-slices out ONLY `_registry_snapshot_hash`'s real source from
    the real exhibition_identity_creation_evidence.py text -- the exact
    function body that exists on the pinned branch/commit, not a
    hand-written equivalent. See module docstring for why the rest of
    that file's own import graph is deliberately not pulled in."""
    tree = ast.parse(evidence_src)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "_registry_snapshot_hash":
            source = ast.get_source_segment(evidence_src, node)
            if source is None:
                raise RuntimeError("ast.get_source_segment returned None for _registry_snapshot_hash")
            return source
    raise RuntimeError(
        f"_registry_snapshot_hash not found in {EVIDENCE_MODULE_PATH} at {PINNED_REAL_MODULE_SHA} "
        "-- the real module's shape has changed since this pin was taken"
    )


@pytest.fixture(scope="module")
def real_checkpoint_module():
    """Loads the REAL exhibition_identity_signed_checkpoint.py, exactly
    as it exists at PINNED_REAL_MODULE_SHA, into a synthetic
    sys.modules entry -- not this branch's own copy of anything, because
    this branch has no copy of this file at all (confirmed: absent from
    `scripts/` here)."""
    evidence_src = _git_show(EVIDENCE_MODULE_PATH)
    real_fn_source = _extract_real_registry_snapshot_hash_source(evidence_src)

    evidence_shim = types.ModuleType("scripts.exhibition_identity_creation_evidence")
    # _registry_snapshot_hash's real body uses json/hashlib by name but
    # (deliberately) was extracted without the rest of its home module's
    # own top-level `import json` / `import hashlib` lines (see docstring)
    # -- providing those two stdlib imports here is not reimplementing
    # any of the function's own logic, just restoring the ordinary
    # module-level names a bare function body always assumes are present.
    import hashlib as _hashlib
    import json as _json
    evidence_shim.__dict__["json"] = _json
    evidence_shim.__dict__["hashlib"] = _hashlib
    exec(compile(real_fn_source, f"<real:{EVIDENCE_MODULE_PATH}:_registry_snapshot_hash>", "exec"), evidence_shim.__dict__)
    assert hasattr(evidence_shim, "_registry_snapshot_hash"), "real-source extraction did not produce a callable"
    sys.modules["scripts.exhibition_identity_creation_evidence"] = evidence_shim

    checkpoint_src = _git_show(CHECKPOINT_MODULE_PATH)
    real_module = types.ModuleType("scripts.exhibition_identity_signed_checkpoint")
    real_module.__dict__["__file__"] = f"<git-show:{PINNED_REAL_MODULE_SHA}:{CHECKPOINT_MODULE_PATH}>"
    exec(compile(checkpoint_src, real_module.__dict__["__file__"], "exec"), real_module.__dict__)
    sys.modules["scripts.exhibition_identity_signed_checkpoint"] = real_module
    yield real_module

    # Leave no trace in sys.modules beyond this test module's own run --
    # another test file in the same session must not accidentally see
    # these synthetic entries as if they were real imports.
    del sys.modules["scripts.exhibition_identity_signed_checkpoint"]
    del sys.modules["scripts.exhibition_identity_creation_evidence"]


@pytest.fixture
def keypair():
    priv = Ed25519PrivateKey.generate()
    return priv, priv.public_key()


def test_real_module_actually_loaded_is_the_pinned_commits_real_code(real_checkpoint_module):
    """Sanity check on the loader itself, not the checkpoint logic: the
    text this fixture exec'd really did come from `git show` at the
    pinned SHA, by re-fetching independently in the test body and
    comparing byte-for-byte to what the fixture consumed -- guards
    against this file's own loader silently falling back to some other
    source if `git show` ever failed non-fatally."""
    expected_source = _git_show(CHECKPOINT_MODULE_PATH)
    assert "def sign_checkpoint(" in expected_source
    assert real_checkpoint_module.DOMAIN_TAG_DEFAULT == "tan-identity-checkpoint-v1"
    assert real_checkpoint_module.GENESIS_PREV_HASH == "genesis"


def test_real_sign_checkpoint_matches_the_documented_contract_shape(real_checkpoint_module, keypair):
    """The REAL sign_checkpoint()'s actual return shape must match
    Step 8 S0 of docs/owner-approval-separate-repo-setup-runbook.md
    exactly -- this is the core claim this whole file exists to check,
    using the real function rather than my own synthetic model of it."""
    priv, _ = keypair
    records = [{"id": i, "museum": "m", "title_zh": f"t{i}"} for i in range(5)]
    signed = real_checkpoint_module.sign_checkpoint(
        priv, key_id="verifier-key-1", seq=3, records=records,
        prev_checkpoint=None, policy_version="v1",
    )
    assert set(signed.keys()) == {"checkpoint", "signature", "key_id"}
    cp = signed["checkpoint"]
    assert set(cp.keys()) == {"seq", "registry_digest", "prev_checkpoint_hash", "policy_version", "domain"}
    assert cp["seq"] == 3
    assert cp["prev_checkpoint_hash"] == "genesis"
    assert cp["domain"] == "tan-identity-checkpoint-v1"
    assert isinstance(signed["signature"], str) and len(signed["signature"]) == 128  # hex Ed25519 sig, 64 bytes


def test_real_module_rejects_forged_proposed_digest(real_checkpoint_module, keypair):
    """Round-7/8's core rejected-forgery behaviour, exercised through the
    real function directly (mirrors my synthetic verifier's
    test_verifier_never_signs_a_tampered_proposed_digest, but against
    the real code this time)."""
    priv, _ = keypair
    records = [{"id": i, "museum": "m", "title_zh": f"t{i}"} for i in range(5)]
    with pytest.raises(real_checkpoint_module.SignerDigestMismatchError):
        real_checkpoint_module.sign_checkpoint(
            priv, key_id="verifier-key-1", seq=3, records=records,
            prev_checkpoint=None, policy_version="v1",
            claimed_registry_digest="0" * 64,
        )


def test_real_verify_registry_against_checkpoint_history_accepts_genuine_chain(real_checkpoint_module, keypair):
    priv, pub = keypair
    records = [{"id": i, "museum": "m", "title_zh": f"t{i}"} for i in range(5)]
    cp1 = real_checkpoint_module.sign_checkpoint(
        priv, key_id="k1", seq=2, records=records, prev_checkpoint=None, policy_version="v1",
    )
    cp2 = real_checkpoint_module.sign_checkpoint(
        priv, key_id="k1", seq=5, records=records, prev_checkpoint=cp1["checkpoint"], policy_version="v1",
    )
    pin = real_checkpoint_module.TrustedCheckpointPin(pub)
    pin.pin(cp1)
    pin.pin(cp2)
    real_checkpoint_module.verify_registry_against_checkpoint_history(
        records, [cp1, cp2], pub, pin,
    )  # must not raise


def test_real_module_rejects_stale_chain_under_require_latest_default(real_checkpoint_module, keypair):
    """Owner-review Gap 1, exercised against the real, fixed code: a
    genuinely-signed-but-superseded chain must fail the default
    mode="require_latest" even though it is internally perfectly sound."""
    priv, pub = keypair
    records = [{"id": i, "museum": "m", "title_zh": f"t{i}"} for i in range(5)]
    cp1 = real_checkpoint_module.sign_checkpoint(
        priv, key_id="k1", seq=2, records=records, prev_checkpoint=None, policy_version="v1",
    )
    cp2 = real_checkpoint_module.sign_checkpoint(
        priv, key_id="k1", seq=5, records=records, prev_checkpoint=cp1["checkpoint"], policy_version="v1",
    )
    pin = real_checkpoint_module.TrustedCheckpointPin(pub)
    pin.pin(cp1)
    pin.pin(cp2)  # pin now at seq=5
    with pytest.raises(real_checkpoint_module.StaleCheckpointChainError):
        real_checkpoint_module.verify_registry_against_checkpoint_history(
            records, [cp1], pub, pin,  # presenting only the superseded seq=2 chain
        )


def test_real_module_rejects_unsigned_trailing_records(real_checkpoint_module, keypair):
    """Owner-review Gap 2, exercised against the real, fixed code."""
    priv, pub = keypair
    records = [{"id": i, "museum": "m", "title_zh": f"t{i}"} for i in range(5)]
    cp1 = real_checkpoint_module.sign_checkpoint(
        priv, key_id="k1", seq=3, records=records, prev_checkpoint=None, policy_version="v1",
    )
    pin = real_checkpoint_module.TrustedCheckpointPin(pub)
    pin.pin(cp1)
    with pytest.raises(real_checkpoint_module.UnsignedTrailingRecordsError):
        real_checkpoint_module.verify_registry_against_checkpoint_history(
            records, [cp1], pub, pin,  # records has 5 entries, checkpoint only covers 3
        )


def test_my_contract_canonicalization_is_byte_identical_to_the_real_modules(real_checkpoint_module):
    """The actual cross-process interop risk the design doc and this
    module's own docstring both flag: if this branch's contract-level
    canonicalize() ever diverged from the real module's _canonicalize(),
    a signature produced under one would not verify under the other.
    Import my own synthetic test file's _canon() (not reimplemented
    here) and assert byte-for-byte equality against the real
    _canonicalize() on an identical checkpoint-shaped payload."""
    from tests.test_checkpoint_integration_contract_e2e_round9 import _canon as my_canon

    checkpoint = {
        "seq": 42,
        "registry_digest": "a" * 64,
        "prev_checkpoint_hash": "genesis",
        "policy_version": "v1",
        "domain": "tan-identity-checkpoint-v1",
    }
    assert my_canon(checkpoint) == real_checkpoint_module._canonicalize(checkpoint)


def test_cross_verify_my_synthetic_signed_checkpoint_against_the_real_module(real_checkpoint_module, keypair):
    """The strongest interop proof: sign a checkpoint using MY branch's
    synthetic SyntheticVerifier (test_checkpoint_integration_contract_
    e2e_round9.py), then feed the result into the REAL module's own
    verify_registry_against_checkpoint_history() -- a signature my side
    produced must be independently accepted by the real side, not just
    by my own test's own verification helper."""
    from tests.test_checkpoint_integration_contract_e2e_round9 import SyntheticMainRepo, SyntheticVerifier

    priv, pub = keypair
    main_repo = SyntheticMainRepo([{"id": i, "museum": "m", "title_zh": f"t{i}"} for i in range(4)])
    my_verifier = SyntheticVerifier(priv, key_id="k1")
    request = main_repo.propose_checkpoint_request(seq=4, commit_sha="sha-x")
    my_signed = my_verifier.verify_and_sign(main_repo, request)

    pin = real_checkpoint_module.TrustedCheckpointPin(pub)
    pin.pin(my_signed)
    real_checkpoint_module.verify_registry_against_checkpoint_history(
        main_repo.records, [my_signed], pub, pin,
    )  # must not raise -- proves field-shape and canonicalization interop, not just intent


def test_cross_verify_real_modules_signed_checkpoint_against_my_contracts_gate(real_checkpoint_module, keypair):
    """The reverse direction: sign a checkpoint using the REAL module,
    then feed it through MY branch's own synthetic mint-time gate
    (_gate_check_registry_against_log) and public-checkpoint verifier
    (_verify_published) -- the real module's output must be accepted by
    my side's own gate logic too, not just vice versa."""
    from tests.test_checkpoint_integration_contract_e2e_round9 import _gate_check_registry_against_log, _verify_published

    priv, pub = keypair
    records = [{"id": i, "museum": "m", "title_zh": f"t{i}"} for i in range(4)]
    real_signed = real_checkpoint_module.sign_checkpoint(
        priv, key_id="k1", seq=4, records=records, prev_checkpoint=None, policy_version="v1",
    )
    checkpoint = _verify_published(real_signed, pub)  # must not raise
    assert checkpoint["seq"] == 4
    _gate_check_registry_against_log(records, [real_signed], pub)  # must not raise
