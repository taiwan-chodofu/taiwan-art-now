# Exhibition identity Phase 3 readiness assessment (read-only, 2026-12-10)

Status: **assessment only. No code changes, no registry writes, no `WRITER_RETIRED`
change, no workflow changes, no production activation.** Written in response to a
relayed request for a read-only Phase 3 readiness check after PR #169 (Phase 2B
preview tests + #146 proposal document) merged to `main` at `b22f4761`. Acceptance of
that merge was explicitly scoped to the preview tests and to preserving the proposal
document — the #146 *design* itself was not approved, and nothing here treats it as
approved.

This document evaluates readiness against the gates already defined in
`docs/exhibition-identity-cutover-gates.md` and `docs/exhibition-identity-contract.md`.
It does not invent new gates.

## 0. A naming clarification, stated explicitly

The relayed request calls this a "Phase 3" assessment, but `exhibition-identity-contract.md`
already defines phases, and they do not line up cleanly with the six dimensions named in
the request:

- Contract **Phase 2**: "stable links for verified records, no user storage writes."
- Contract **Phase 3**: "separately approved sync migration coordinated with #87,
  preserving independent want/seen/deletion states."

The contract's own Phase 3 is specifically the *existing-data reconciliation* problem —
the same territory as issue #146. But four of the six dimensions named in this request
(new exhibitions first, durable registry persistence/recovery, single writer, atomic
consistency) describe the prerequisites for *any* real write mechanism at all, which the
contract's Phase 1/2 framing treats as pre-conditions, not as "Phase 3" itself. This
assessment uses the request's six dimensions directly rather than trying to force them
into the contract's phase numbers, but the mismatch is worth flagging: "Phase 3" as used
in the relayed request is broader than "Phase 3" as defined in the contract.

## 1. Readiness against the six named dimensions

### New exhibitions first
Readable as a scope question: should any real write mechanism cover only exhibitions
created from this point forward, leaving the 155 bootstrap/legacy records untouched?

This is already the project's own established direction, not a new proposal — both
`exhibition-identity-contract.md` ("No production migration or release authorized by
this document") and the cutover-gates.md blocker list ("This design explicitly excludes
any backfill of `exhibition_id` onto the 177 currently-unidentified manual rows — it
governs only new submissions arriving through this gate going forward") already commit
to a new-only, no-backfill scope for any future real-write mechanism. **Satisfied as a
design direction; not yet implemented.**

### Durable registry persistence and recovery
Not satisfied. The retired writer (`sync_exhibition_identity_registry.py`, `run()`)
wrote the registry with a single direct `REGISTRY_FILE.write_text(...)` call — no
temp-file-plus-rename, no fsync, no backup-before-write. A crash mid-write could leave
`exhibition_identity_registry.json` truncated or corrupted, with no recovery path other
than restoring from git history or a separate backup. Gate 1 in cutover-gates.md ("retain
independent backup, verify restore") and gate 6 ("encrypted independent backup, restore
drill") both require this to be verified before any user-data migration; the registry
read path already fails closed on a parse error (`except Exception: raise`, confirmed in
`run()`), but that is "refuse to proceed," not "recover." **A concrete, unaddressed gap**
— not a design decision made against it, just not yet built or exercised.

### Single writer
Trivially satisfied today in the sense that there are currently **zero** active writers
(`WRITER_RETIRED = True`). The real question gate 5 raises is "do not mount two writers"
relative to PR #87's independent sync work. **PR #87 is in fact already merged to `main`**
(`merged_at: 2026-12-01T10:20:39Z`) — this is **more progressed than `cutover-gates.md`'s
own text currently reflects** (that document still describes PR #87 as open, with an
"observed head," and lists its "staging, backup and physical device gates" as open per
handoff; this assessment did not update that document, since doing so is outside this
request's read-only scope). However, "merged" is not the same as "live": `DECISIONS.md`'s
own entries for that work confirm multiple pieces of the sync path (`isolated_sync`
flags, the Meta-verification-to-claim wiring) have "zero production trigger" and are
"inert in production regardless of UI progress." So the practical current state is: no
writer is live anywhere (identity registry or PR #87's sync path), which trivially
satisfies "single writer" — but that satisfaction would need to be **re-checked against
PR #87's state at the time Phase 3 actually activates**, not against this snapshot, since
re-activating one writer while the other is independently activated later could still
produce the two-writer collision gate 5 warns against.

### Atomic consistency with exhibition data
Partially addressed, partially not. The retired writer only *reads*
`manual_exhibitions.json`; it never writes it, so there is no cross-file write atomicity
requirement in the current design — a new exhibition's identity record and its
`manual_exhibitions.json` entry are not required to land together. What is unaddressed is
the registry file's own internal atomicity (see "durable registry persistence" above) and
a narrower race the contract explicitly lists in its own required-test list: "concurrent
editorial updates" — if `manual_exhibitions.json` changes between the writer's read and
its write, a row could be skipped or double-processed on the next run. The writer's
legacy-key dedup (`existing_keys`) would likely just skip on the next run rather than
duplicate, but this has not been tested, and the idempotency doc's section 2a work (see
"blockers" below) directly targets exactly this kind of ambiguity.

### Archive continuity
Not provable with real data today. The real `exhibition_identity_registry.json` has
**zero** archived records (`test_real_registry_has_155_records_zero_archived`, PR #169's
own Phase 2B test, confirms this directly). Archived-record route behavior is therefore
only demonstrated via a synthetic fixture (as PR #169's test file itself notes in a
comment), never against a real archived identity record. **This cannot be closed by
reading more code — it requires either a real exhibition to actually be archived under
the new scheme, or a deliberately-constructed non-production rehearsal, which is itself a
decision requiring separate review per gate 3/4 ("review... on staging," "separate
approved public URL release").**

### Compatibility with existing want/seen and old clients
No real risk identified for *new* exhibitions specifically, with one important caveat.
Client-side local want/seen storage is confirmed (via this session's prior #146 analysis)
to key off `_stable_key()` — a mutable key derived from title/dates — not off any UUID,
today. For a **brand-new** exhibition with no pre-existing want/seen entries at creation
time, there is nothing to migrate; if the client is updated to key that exhibition's
want/seen off its real UUID from the moment it first appears, issue #146's reconciliation
problem (an *existing* entry orphaned by a *later* edit) simply does not arise for it,
because the key never changes out from under an existing entry. The caveat: this requires
the client to actually be changed to prefer UUID-keying for newly-identified exhibitions
specifically, which is a real (if small) client-side change that has not been built,
scoped, or reviewed — see section 2 below.

## 2. Is new-ID minting for new exhibitions gated on #146?

**No — they are mechanically independent, with one small but real exception.**

Issue #146 is about *reconciling* existing local want/seen state when an *existing*
record's mutable key changes out from under it. A brand-new exhibition has no pre-existing
want/seen state at the moment it is created, so there is nothing to reconcile for it on
day one — the full `prior_stable_keys` / Option A / Option B machinery in
`docs/exhibition-identity-146-stable-key-reconciliation-proposal.md` is specifically
aimed at the 155 legacy records (and any future record that already accumulated want/seen
history under its old key before an edit), not at exhibitions created under a
real-ID-from-creation scheme.

The one place they touch: if Phase 3 mints real UUIDs for new exhibitions but the client
is **not** also changed to key new exhibitions' want/seen off that UUID (continuing to key
off `_stable_key()` as today), then the very first title/date edit to one of those *new*
exhibitions would immediately recreate the #146 problem for it — just on a one-exhibition-
at-a-time basis instead of a 155-record backfill. So new-ID minting and #146 don't block
each other, but shipping new-ID minting *without* also switching new-exhibition want/seen
keying to UUID would just be deferring a smaller version of the same problem. The clean
scope is: Phase 3 (new-only ID minting) should bundle in **"new exhibitions key their
local want/seen by UUID, not stable_key, from creation"** — a narrow client change — while
leaving the full #146 reconciliation apparatus (Option A/B) parked for the legacy
records, exactly as it already is, pending separate owner approval of a design that is
explicitly not yet approved.

## 3. Smallest release scope, blockers, rollback, and approval requirements

### Smallest meaningfully-useful scope
Mint a real `exhibition_id` (UUIDv4) only for exhibitions newly added to
`manual_exhibitions.json` from the activation date forward, with no backfill onto the 155
existing records, paired with the narrow client change above (new exhibitions' want/seen
keyed by UUID). This is already the scope direction the project's own documents commit
to — nothing in this assessment proposes widening it.

### Concrete blockers (cited directly from existing documents)
1. **Durable creation evidence, section 2a, is not implemented against the real registry.**
   `docs/exhibition-identity-idempotency-design-proposal.md` states explicitly: "Sections
   2a/2b below... are PROPOSAL ONLY — still no code, no scratch tests, no real minting."
   `cutover-gates.md`'s own Blockers section is unambiguous: this "must be implemented and
   verified — not merely proposed — before any future real-write mechanism is authorized."
   This is precisely what **PR #157** ("Scratch creation evidence gate for exhibition
   identity") is building — and PR #157 is currently frozen under the standing #157/#159
   STOP, which this assessment does not touch or reinterpret. **This is the largest single
   blocker**, and it is already identified and already has an owner (PR #157), just not
   yet resolved.
2. **Registry write atomicity is unbuilt.** No temp-file-plus-rename, no fsync, no
   pre-write backup in the retired writer's write path (see "durable registry persistence"
   above). Required by gate 1 ("retain independent backup, verify restore") before any
   real write.
3. **`cutover-gates.md` itself is stale regarding PR #87** and should be corrected
   (flagged here, not corrected here, since this is a read-only assessment of a document
   this request did not ask to be edited).
4. **No staging/physical-device rehearsal has occurred** (gate 3/4) — required before any
   public URL or route-level change, separately from the write-mechanism concern.
5. **Archive continuity is unproven against real data** (section 1 above) — needs a
   reviewed rehearsal plan, not just more code.

### Rollback story
`WRITER_RETIRED` can be flipped back to `True` cleanly at the code level — it is a single
module-level boolean gate that `run()` checks first and that every invocation path
(cron, `workflow_dispatch`, direct script execution) passes through, per the module's own
retirement docstring. Flipping it back stops further minting immediately. What it does
**not** clean up by itself: any `exhibition_id`s already minted before rollback remain in
the registry permanently (the contract explicitly forbids ever discarding or reusing an
issued ID — "Never regenerate," "Do not discard the registry"), and any client that
already started keying new exhibitions by UUID would need those specific records to keep
resolving even after a rollback halts new minting. `cutover-gates.md`'s own Rollback
section already states this precisely: "Do not discard the registry or restore stale user
maps over newer writes. Data rollback requires separate reviewed procedure." So: **code
rollback is clean and fast; data rollback is explicitly out of scope for any quick
revert and requires its own separate reviewed procedure**, same as today.

### Owner approval vs. Tier-1-autonomous
Everything in blockers 1–5 above requires the owner's own explicit review and approval —
none of it is Tier-1 work, because activating any real write mechanism is named
explicitly as Tier 2 in `CLAUDE_CODE_AUTONOMY_POLICY.md` ("Any real write, backfill, or
migration touching the actual `exhibition_identity_registry.json`"), and PR #157/#159 are
separately frozen by standing instruction regardless of tier. What Claude Code could do
autonomously under Tier 1, even now, without further check-in: write the registry-write
atomicity fix (temp-file-plus-rename) as **scratch-only code against disposable test
repositories** (same posture as every other identity-pipeline increment this project has
built so far) — never against the real registry file, never merged/deployed without
separate approval — and update the stale PR #87 status language in `cutover-gates.md` if
asked to in a future request (not done here, since this request was scoped to assessment,
not document correction).

## Confirmation

Nothing in this assessment touched `WRITER_RETIRED` (still `True`), the real
`exhibition_identity_registry.json` or `manual_exhibitions.json` content, any
`.github/workflows/*.yml` file, the `research/identity-creation-evidence-gate` (#157) or
`docs/identity-owner-approval-options` (#159) branches, any merge, any deploy, or
`docs/ai-handoff/outbox.md`.
