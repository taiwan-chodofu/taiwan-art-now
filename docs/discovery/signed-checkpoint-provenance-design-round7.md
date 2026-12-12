# Signed checkpoint / source-provenance design proposal (round 7)

**Status: design proposal only. Not implemented. No production wiring, no
real signing, no real storage, no keys.** This document exists to answer one
question concretely: given the five adversarial findings in
`tests/test_exhibition_identity_evidence_tamper_round7.py`, what design
would actually close them, and what wouldn't?

## Why round 6's fix cannot close these on its own

`_scan_registry_for_malformed_duplicate_resolution_evidence()` (round 6)
authenticates a record's `duplicate_resolution_evidence` against
`records[:index]` — the prior-state slice of whatever list it is handed
*at call time*. That is a real improvement over round 5's shape-only check,
but it has a hard ceiling: the function has no notion of time, no memory
across calls, and no external reference point. It can only ever ask "is
this list of dicts self-consistent right now?" — never "is this the same
list of dicts that genuinely existed at an earlier, real point in time?"
Round 7's five tests show exactly where that ceiling bites:

| # | Attack | Result against current code |
|---|--------|-------------------------------|
| 1 | Reorder | Genuine evidence misclassified `Forged` (safe but wrong reason) |
| 2 | Tamper content only | Same — misclassified `Forged` (safe) |
| 2b | Tamper + recompute hash | **Succeeds silently** (no exception) |
| 3 | Truncate the conflicting owner record | **Succeeds silently** — stolen evidence becomes genuine |
| 4 | Restore from backup, remint | **Invisible** — not even classified as an attack, indistinguishable from no branch ever existing |
| 5 | Fully fabricated self-consistent history | **Succeeds silently** (no exception) |

Three of five (2b, 3, 5) are successful forgeries today; one (4) isn't even
an "attack" from this function's point of view, since nothing in its model
could ever represent "a reverted branch used to exist." This is not a
bug to patch in `_scan_registry_for_malformed_duplicate_resolution_evidence()`
— every one of these requires information that literally does not exist
inside a single, self-contained JSON file. Closing them requires an
external, append-only, tamper-evident reference point outside the file the
attacker (by definition of these five attacks) already has write access to.

## Proposed design: periodic signed checkpoints in an independent store

1. **Checkpoint**: at every successful mint (i.e. every time
   `build_add_mutate_with_evidence()`'s `mutate()` closure actually appends
   a record), compute `_registry_snapshot_hash(records_after_append)` —
   the function already exists and is already deterministic — and treat
   that hash plus a strictly-increasing sequence number (`len(records)` is
   sufficient, since this registry is append-only by construction) as one
   **checkpoint**: `{"seq": N, "hash": "<sha256>"}`.

2. **Sign it, elsewhere**: the checkpoint is handed to an independent
   verifier — conceptually the SAME separate, owner-only repository and
   Actions-based verifier already proposed for PR #159
   (`docs/exhibition-identity-owner-approval-options.md`'s separate-repo
   design) — which signs `{"seq": N, "hash": "<sha256>"}` with a private
   key that never leaves that separate repo's environment, and appends the
   signed checkpoint to its own append-only log. This repo's own write path
   (and anyone with write access to *this* repo, including a future
   malicious writer) never has access to that signing key — same
   credential-isolation argument PR #159 already made for approval
   signatures, reused here for checkpoints instead of approvals.

3. **Verify on scan**: `_scan_registry_for_malformed_duplicate_resolution_evidence()`
   (or a new wrapper around it) fetches the most recent signed checkpoint(s)
   from the independent store (read-only, same poll design as PR #159) and
   confirms that `_registry_snapshot_hash(records[:seq])` for the
   checkpoint's own `seq` still equals the checkpoint's signed `hash` —
   for every checkpoint it has, not just the latest. A mismatch at any
   checkpointed position is now definitively classifiable, not just
   "forged":
   - **Reorder/tamper** (attacks 1, 2, 2b): any checkpoint whose `seq` sits
     at or after the reordered/tampered position will no longer match its
     signed hash, because the signed hash was computed by the independent
     verifier BEFORE the attack and cannot itself be altered by a main-repo
     writer. This closes 2b specifically — the one case where tampering
     plus a self-consistent hash recompute currently succeeds, because the
     recomputed hash now has to match an externally-held signature it
     cannot forge, not just internal self-consistency.
   - **Truncation / stolen evidence** (attack 3): removing `e1` shifts
     `e2` to a new `seq`; if a checkpoint was signed at the ORIGINAL
     `seq=2` (when `e1` existed), the signed checkpoint for `seq=2` no
     longer has a matching `records[:2]` at all post-truncation (the list
     is now one shorter) — a missing-checkpoint-position is itself
     evidence of truncation, closing attack 3.
   - **Restore** (attack 4): the sequence of signed checkpoints itself
     becomes the thing that makes a reverted branch detectable — if
     checkpoints were signed for the reverted `e1_reverted` state and the
     registry is later restored to a backup that never produces a matching
     `records[:seq]` for those checkpoints, the discontinuity is now
     checkable (whether that's treated as an error or an expected,
     owner-approved rollback is a POLICY decision, not a detection
     limitation — critically, round 7's finding was that today there is
     NO data to even make that policy decision on).
   - **Fully fabricated history** (attack 5): a fabricated history has no
     real checkpoints from the independent store to match against at all
     (there's nothing to check because no genuine checkpoint was ever
     signed for a registry containing `ghost-0`/`ghost-1`/`ghost-2`) — the
     absence of ANY matching checkpoint, even at `seq=0`, is itself the
     detection signal, distinct from (and strictly stronger than) today's
     "no exception raised."

4. **Fail-closed discipline carries over unchanged**: same as PR #159's
   kill-switch and policy-fetch design — if the independent checkpoint
   store is unavailable or its last fetch is stale, the scan must treat
   that as "cannot verify" and refuse to confirm anything as authentic,
   never silently fall back to today's self-consistency-only check as if
   it were sufficient.

## What this explicitly does NOT fix

- **Attacks 1 and 2 (plain reorder/tamper, no hash recompute)** are already
  safely rejected today (misclassified as `Forged`, but still rejected).
  The checkpoint design makes the REASON correct (reorder/tamper vs.
  forged) but does not change the outcome for these two — they were never
  actually exploitable, only confusingly labeled.
- **The broader caller-supplied `source` trust boundary**, documented
  since round 5/6 and unchanged by this proposal: nothing here verifies
  that a `source` dict handed to `retrieve_verified_event()` actually came
  from a real GitHub Events API call rather than being fabricated by the
  caller in the first place. Checkpointing the REGISTRY's own historical
  state says nothing about whether the INPUTS that produced that state
  were themselves genuine. These are two separate trust boundaries; this
  proposal addresses only the first.
- Nothing here is implemented. No key exists, no separate repo exists, no
  checkpoint has ever actually been signed. This is the design the owner
  would need to approve and have built — matching PR #159's own
  "design-only, no real infrastructure yet" status exactly.
