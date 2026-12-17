"""
Tests for scripts/owner_approval_nonce_ledger.py -- the durable, flock()-
based replacement for owner_approval_prototype.VerifierState's in-memory
_consumed dict. Linux/macOS only (fcntl), same pre-existing, already-
documented limitation as every other fcntl-based module in this project
on Windows -- not something newly introduced by this test file.
"""
import sys

import pytest

if sys.platform == "win32":
    pytest.skip("fcntl-based ledger; same pre-existing Windows limitation as scripts/exhibition_identity_transaction.py", allow_module_level=True)

from scripts.owner_approval_nonce_ledger import NonceConflict, check_and_record


def test_first_use_of_a_nonce_records_and_returns_payload(tmp_path):
    ledger = tmp_path / "ledger.json"
    payload = {"museum": "test", "title_zh": "A"}
    result = check_and_record(ledger, "n1", "deadbeef", payload)
    assert result == payload
    assert ledger.exists()


def test_exact_replay_is_idempotent_and_returns_prior_payload(tmp_path):
    ledger = tmp_path / "ledger.json"
    payload = {"museum": "test", "title_zh": "A"}
    first = check_and_record(ledger, "n1", "deadbeef", payload)
    second = check_and_record(ledger, "n1", "deadbeef", payload)
    assert first == second == payload


def test_same_nonce_different_digest_is_a_conflict(tmp_path):
    ledger = tmp_path / "ledger.json"
    check_and_record(ledger, "n1", "deadbeef", {"museum": "test"})
    with pytest.raises(NonceConflict):
        check_and_record(ledger, "n1", "cafef00d", {"museum": "other"})


def test_ledger_survives_a_simulated_process_restart(tmp_path):
    """
    The entire point of this module over the in-memory dict it replaces:
    a fresh call with no shared Python state (simulating a new process)
    must still see a previously-recorded nonce, because the ledger lives
    on disk, not in a VerifierState object's memory.
    """
    ledger = tmp_path / "ledger.json"
    payload = {"museum": "test", "title_zh": "A"}
    check_and_record(ledger, "n1", "deadbeef", payload)

    # No Python object carried over from the call above -- only the path.
    result = check_and_record(ledger, "n1", "deadbeef", payload)
    assert result == payload

    with pytest.raises(NonceConflict):
        check_and_record(ledger, "n1", "different-digest", payload)


def test_independent_nonces_do_not_interfere(tmp_path):
    ledger = tmp_path / "ledger.json"
    r1 = check_and_record(ledger, "n1", "d1", {"id": 1})
    r2 = check_and_record(ledger, "n2", "d2", {"id": 2})
    assert r1 == {"id": 1}
    assert r2 == {"id": 2}


def test_concurrent_writers_racing_on_the_same_new_nonce_do_not_both_win(tmp_path):
    """
    The race the in-memory dict cannot protect against once there is more
    than one verifier process: two callers, same unseen nonce, same
    instant. The flock() held across the whole read-check-write means
    exactly one of them records first; the second must see it as either
    an idempotent replay (if payload matches) or a conflict (if not) --
    never a silent double-accept of two different payloads under one
    nonce.
    """
    import multiprocessing

    ledger = tmp_path / "ledger.json"

    def _attempt(digest_hex, q):
        try:
            result = check_and_record(ledger, "race", digest_hex, {"who": digest_hex})
            q.put(("ok", result))
        except NonceConflict:
            q.put(("conflict", None))

    q = multiprocessing.Queue()
    p1 = multiprocessing.Process(target=_attempt, args=("A", q))
    p2 = multiprocessing.Process(target=_attempt, args=("B", q))
    p1.start()
    p2.start()
    p1.join(timeout=10)
    p2.join(timeout=10)

    results = [q.get(timeout=5), q.get(timeout=5)]
    outcomes = [r[0] for r in results]
    # Exactly one process's payload ("who") must be the one durably
    # recorded; the other must see a conflict (different digest, same
    # nonce) -- never both "ok" with two different payloads.
    assert outcomes.count("conflict") == 1
    assert outcomes.count("ok") == 1
    winner_payload = next(r[1] for r in results if r[0] == "ok")
    # The winner recorded in the file must match what a fresh read sees.
    final = check_and_record(ledger, "race", "A" if winner_payload["who"] == "A" else "B", winner_payload)
    assert final == winner_payload
