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

## Corrections applied 2026-12-10, in response to relayed review

The original version of this document (commit `a6db695`) made four errors or omissions,
corrected in place below after re-reading the actual code rather than re-stating the
review's framing uncritically:

1. **Registry persistence/recovery was described as "not satisfied, no temp-file+rename,
   no fsync" based only on the retired `sync_exhibition_identity_registry.py` writer.**
   That was accurate for that specific module, but incomplete: a separate, already-built
   module (`scripts/exhibition_identity_snapshot.py` + `exhibition_identity_transaction.py`
   + `exhibition_identity_commit_with_retry.py`) already implements atomic
   temp-file+fsync+validate-before-replace writes, a pre-write backup snapshot, a
   single-host exclusive-writer lock, and a cross-host race-safe retry pattern -- see the
   corrected "Durable registry persistence and recovery" section below. This does **not**
   mean the gap is closed for production; it means the gap is a disconnection problem
   (nothing wires this already-built primitive to a real writer), not a does-not-exist
   problem.
2. **The #157 dependency was framed loosely enough to be misread as "resume #157."**
   Corrected below: #157/#159 remain under the standing STOP and are explicitly not being
   treated as something to resume by this document. What has genuinely changed is that
   merged PR #166 closed the *provenance* half of the evidence-gate problem (a
   caller-asserted, non-authenticated `source` field) -- it did not and does not attempt
   the *authenticated-approval* half, which remains #157's distinct, still-frozen territory.
3. **"Single writer... needs re-checking" treated a possible PR #87 collision as an open
   question without checking the actual files PR #87 touches.** PR #87
   ("private subscriber DB adapter and guarded import," merged 2026-12-01) touches a
   disjoint private-messenger/subscriber-storage domain (`private_subscriber_store.py`,
   `messenger_*`, browser-session files, subscriber SQL schema drafts) and never touches
   `exhibition_identity_registry.json` or any `scripts/exhibition_identity_*.py` module.
   The one overlap found is cosmetic: PR #87's `app.py` changes refactor the existing
   `_stable_key()` computation into a shared helper, which is unrelated to who writes the
   identity registry file.
4. **"Phase 3" blurred three separable pieces (minting a new ID, activating a public
   route for it, and changing client want/seen keying) into one blanket scope.** Corrected
   in section 2 below: these are treated as three independently-approvable pieces, and no
   narrow approval of one should be read as covering the others.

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
Split finding, corrected 2026-12-10. The **retired production writer**
(`sync_exhibition_identity_registry.py`, `run()`) does exactly what the original version
of this section said: it writes the registry with a single direct
`REGISTRY_FILE.write_text(...)` call — no temp-file-plus-rename, no fsync, no
backup-before-write. A crash mid-write there could leave `exhibition_identity_registry.json`
truncated or corrupted, with no recovery path other than git history or a separate backup.
That half of the original claim stands.

What the original version missed: a **separate, already-built module** —
`scripts/exhibition_identity_snapshot.py` (`save_snapshot`) composed with
`scripts/exhibition_identity_transaction.py` (`transaction`) and
`scripts/exhibition_identity_commit_with_retry.py` (`attempt_with_retry`) — already
implements exactly the properties gate 1/6 ask for, and is unit-tested against them
(interrupted-rename, disk-full, corrupted-backup, and real-git-remote-race cases all have
passing tests):

- **Atomicity**: `save_snapshot` writes to a `tempfile.mkstemp` sibling in the same
  directory, `flush()`+`os.fsync()`s it, re-parses and re-validates the temp file via
  `load_snapshot` (which also re-validates through `IdentityRegistry`), and only then
  `os.replace()`s it over the real path — a crash at any point before the final
  `os.replace` leaves the original file untouched.
- **Pre-mutation backup**: `transaction()` writes a `.backup` snapshot of the *previous*
  state via the same atomic `save_snapshot` path before writing the *updated* state,
  satisfying "retain independent backup" at the single-writer level.
- **Single-host exclusivity**: `transaction()` takes an `fcntl.flock()` exclusive lock
  around the read-mutate-write, by explicit design scoped to one filesystem/checkout (its
  own docstring: "every real writer is a separate GitHub Actions job on its own ephemeral
  runner VM... flock() can only ever see other writers on the SAME filesystem").
- **Cross-host race safety**: `attempt_with_retry()` handles the case flock() cannot — two
  separate CI jobs' checkouts both trying to land a commit — not by attempting a
  git-level merge of the registry JSON (which could silently produce a wrong result for
  structured data), but by discarding the losing attempt, `git fetch` + `git reset --hard
  @{u}`, and re-running the mutation from scratch against the now-current remote state.

So this is **not** "not satisfied, not yet built." It is: **the primitive that would
satisfy gate 1/6 already exists and is tested, but it is disconnected from any real
writer.** `exhibition_identity_commit_with_retry.py`'s own docstring is explicit about
this: "Still research-only: nothing calls `attempt_with_retry()` in production." The
retired `sync_exhibition_identity_registry.py` does not call any of this module. Promoting
this stack from research-only to the thing an actual (future, Tier-2-approved) writer
calls is unbuilt wiring, not an unsolved persistence problem. **Gap re-characterized: a
disconnection/wiring gap, not a does-not-exist gap** — see the corrected blockers and
"Owner approval vs. Tier-1-autonomous" sections below.

### Single writer
Trivially satisfied today in the sense that there are currently **zero** active writers
(`WRITER_RETIRED = True`). The real question gate 5 raises is "do not mount two writers"
relative to PR #87's independent sync work. **PR #87 is in fact already merged to `main`**
(title "private subscriber DB adapter and guarded import (#83)",
`merged_at: 2026-12-01T10:20:39Z`, merge commit `fe31e249aa0262e985efd9ad63ddc9f1921fd2bf`)
— this is **more progressed than `cutover-gates.md`'s own text currently reflects** (that
document still describes PR #87 as open, with an "observed head," and lists its "staging,
backup and physical device gates" as open per handoff; this assessment did not update
that document, since doing so is outside this request's read-only scope).

**Corrected 2026-12-10: the possible collision is not just assumed resolved by "no writer
is live" — it has been checked directly against PR #87's actual changed files, per the
relayed request's instruction to verify actual overlap rather than assume collision.**
PR #87's full file-change list (confirmed via the GitHub API, ~90 files) sits entirely in
a disjoint domain — `private_subscriber_store.py`, `messenger_*` modules, browser-session
files, subscriber SQL schema drafts, `.github/workflows/private-subscriber-tests.yml`,
and ~50 `static/js/draft_*.js` files — and contains **zero** files matching
`exhibition_identity_registry.json` or any `scripts/exhibition_identity_*.py` module.
There is exactly one point of contact, and it is cosmetic: PR #87's `app.py` diff
refactors the pre-existing inline `_stable_key()` string construction (used at three call
sites) into one shared helper function of the same name and behavior — it does not add a
new writer, and it does not read or write the identity registry.

So "single writer" is satisfied on two independent grounds today: (1) no writer is live
anywhere (identity registry or PR #87's sync path — `DECISIONS.md`'s own entries confirm
pieces of the sync path have "zero production trigger" and are "inert in production
regardless of UI progress"), and (2) even if PR #87's sync path were activated, its data
domain does not touch the identity registry's files at all, so there is no file-level
collision surface to begin with. The caveat that still holds: this is a snapshot of
*current* files. If either side's scope changes later (e.g. a future PR #87 follow-up
starts writing exhibition data, or a real identity writer starts touching subscriber
storage), this specific file-overlap check would need to be re-run against the new state
— it is not a one-time proof that holds for all future changes to either side.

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

**No — they are mechanically independent, with one small but real exception. Corrected
2026-12-10: this is now stated as three separately-approvable pieces, not one blanket
scope, per the relayed request's instruction that no narrow approval of one piece should
be read as covering the others.**

Issue #146 is about *reconciling* existing local want/seen state when an *existing*
record's mutable key changes out from under it. A brand-new exhibition has no pre-existing
want/seen state at the moment it is created, so there is nothing to reconcile for it on
day one — the full `prior_stable_keys` / Option A / Option B machinery in
`docs/exhibition-identity-146-stable-key-reconciliation-proposal.md` is specifically
aimed at the 155 legacy records (and any future record that already accumulated want/seen
history under its old key before an edit), not at exhibitions created under a
real-ID-from-creation scheme.

The one place they touch: if a future real writer mints UUIDs for new exhibitions but the
client is **not** also changed to key new exhibitions' want/seen off that UUID (continuing
to key off `_stable_key()` as today), then the very first title/date edit to one of those
*new* exhibitions would immediately recreate the #146 problem for it — just on a
one-exhibition-at-a-time basis instead of a 155-record backfill.

**The three pieces, named separately and not bundled by default:**

1. **Minting a real `exhibition_id` for a newly-created exhibition.** Server/registry-side
   only. Depends on the durable-persistence wiring and the creation-evidence gate (PR #157,
   frozen) — see blockers below.
2. **Activating a public URL/route keyed by that ID.** A separate, additional exposure
   decision on top of (1) — minting an ID internally does not by itself require or imply a
   public route exists for it; gate 3/4 (staging rehearsal, separate approved public URL
   release) govern this piece specifically, independent of whether (1) is approved.
3. **Changing client-side want/seen local storage to key new exhibitions by UUID instead
   of `_stable_key()`.** A client code change, independent of (1) and (2) at the code
   level, but load-bearing for *correctness*: shipping (1) without also shipping (3) just
   defers a smaller version of the #146 problem onto every new exhibition's first edit.
   This also needs its own **stale-client compatibility testing** — a client that has not
   been updated yet must still be able to read/display a UUID-keyed new exhibition without
   crashing or silently losing its want/seen state for it, which has not been built or
   tested.

None of these three being narrow in scope implies the others are approved; each needs its
own explicit review. The full #146 reconciliation apparatus (Option A/B) remains parked for
the legacy records only, exactly as it already is, pending separate owner approval of a
design that is explicitly not yet approved — piece (3) above (new-exhibition UUID keying)
is a much smaller, independent change from that full apparatus and should not be conflated
with it.

## 3. Smallest release scope, blockers, rollback, and approval requirements

### Smallest meaningfully-useful scope
Mint a real `exhibition_id` (UUIDv4) only for exhibitions newly added to
`manual_exhibitions.json` from the activation date forward, with no backfill onto the 155
existing records, paired with the narrow client change above (new exhibitions' want/seen
keyed by UUID). This is already the scope direction the project's own documents commit
to — nothing in this assessment proposes widening it.

### Concrete blockers (cited directly from existing documents)
1. **Durable, *authenticated* creation evidence is not implemented against the real
   registry — and this is narrower than "creation evidence" in general.** Corrected
   2026-12-10 to separate two distinct things that were previously blurred together:
   - **Provenance** (a caller-asserted, structural "this came from X" record) is now
     *closed* at the design-and-implementation level: merged **PR #166** added a
     `source` field (`{"kind": "github_issue" | "manual_review", "reference": "..."}`)
     with fail-closed structural validation (`InvalidSourceError`/`DuplicateSourceError`),
     stored immutably alongside `create_request_id`/`create_request_fingerprint`. This is
     real, merged code — not a proposal.
   - **Authenticated approval** (cryptographic or otherwise verifiable proof that the
     asserted source is genuine, not just self-reported) is explicitly *not* what PR #166
     built, and remains fully open. `docs/exhibition-identity-idempotency-design-proposal.md`
     itself names this as "full mechanism 2 (verifiable/signed provenance, not just a
     self-reported `source` field with no verification)... a materially larger increment...
     [that] would need its own separate design and approval." This is precisely **PR #157**'s
     territory ("Scratch creation evidence gate for exhibition identity"), and PR #157
     remains frozen under the standing #157/#159 STOP — nothing in this correction treats
     #157/#159 as resumable, and no non-cryptographic shortcut for authenticated approval
     is proposed here, because none is documented anywhere in this project; stating that
     plainly is more honest than inventing one.
   - A third, separate, still fully open gap also named in that same document and not to be
     conflated with either of the above: **stripped-ID re-minting detection** ("mechanism 3")
     — telling whether a "new" create request is actually a disguised resubmission of a
     record that lost its `exhibition_id`. The `source` field does not help with this; a
     `pending_review` design is proposed but unimplemented.
   
   **This remains the largest single blocker.** What changed from the original version of
   this document: it is now accurately described as "provenance done, authenticated
   approval and re-mint detection still open and owned by frozen PR #157," not a single
   undifferentiated "not implemented" item.
2. **Registry write atomicity is built but disconnected, not unbuilt.** Corrected
   2026-12-10 (see "durable registry persistence" above): temp-file-plus-rename, fsync,
   and pre-write backup all already exist in `exhibition_identity_snapshot.py` /
   `exhibition_identity_transaction.py`, tested, but never called by any production path.
   The remaining blocker is wiring a real (future, separately-approved) writer to call
   `attempt_with_retry()` instead of writing a one-shot `write_text()` — an integration
   and approval task, not a from-scratch build.
3. **`cutover-gates.md` itself is stale regarding PR #87** and should be corrected
   (flagged here, not corrected here, since this is a read-only assessment of a document
   this request did not ask to be edited). Corrected 2026-12-10: this assessment has now
   independently verified PR #87's actual changed-file list and confirmed zero overlap
   with the identity registry (see "Single writer" above) — the staleness is about PR #87's
   merge/status wording, not about an unresolved collision risk.
4. **No staging/physical-device rehearsal has occurred** (gate 3/4) — required before any
   public URL or route-level change, separately from the write-mechanism concern.
5. **Archive continuity is unproven against real data** (section 1 above) — needs a
   reviewed rehearsal plan, not just more code.

### Rollback story
`WRITER_RETIRED` can be flipped back to `True` cleanly at the code level — it is a single
module-level boolean gate that `run()` checks first and that every invocation path
(cron, `workflow_dispatch`, direct script execution) passes through, per the module's own
retirement docstring. Flipping it back stops further minting immediately.

**Clarified 2026-12-10, per the relayed request: "rollback" here means not-activating or
halting a *separate future writer that does not exist in production yet* — it is not a
request to reverse what `save_snapshot()`/`transaction()` already do, and it must not be
read as one.** `save_snapshot`/`transaction` are offline, research-only primitives with no
production caller today (see "durable registry persistence" above); there is nothing
live for a rollback to reverse at that layer. The actual rollback surface is: if and when
a real writer is ever wired to call this stack and then needs to be rolled back, the
rollback is "stop that specific writer / flip `WRITER_RETIRED` back," not "undo
`save_snapshot`'s atomic-write behavior," which is a property of the write mechanism
itself, not a mutable production state to revert.

What rollback does **not** clean up by itself, and must not attempt to: any
`exhibition_id`s already minted before rollback remain in the registry permanently (the
contract explicitly forbids ever discarding or reusing an issued ID — "Never regenerate,"
"Do not discard the registry") — **already-issued IDs must be preserved across any
rollback**, same conclusion as the original version of this section, now stated more
precisely against the corrected writer model above. Any client that already started
keying new exhibitions by UUID would need those specific records to keep resolving even
after a rollback halts new minting. `cutover-gates.md`'s own Rollback section already
states this precisely: "Do not discard the registry or restore stale user maps over newer
writes. Data rollback requires separate reviewed procedure." So: **code rollback (stopping
a future writer) is clean and fast; data rollback is explicitly out of scope for any quick
revert and requires its own separate reviewed procedure**, same as today.

### Owner approval vs. Tier-1-autonomous
Everything in blockers 1–5 above requires the owner's own explicit review and approval —
none of it is Tier-1 work, because activating any real write mechanism is named
explicitly as Tier 2 in `CLAUDE_CODE_AUTONOMY_POLICY.md` ("Any real write, backfill, or
migration touching the actual `exhibition_identity_registry.json`"), and PR #157/#159 are
separately frozen by standing instruction regardless of tier.

**Corrected 2026-12-10:** the original version of this section described a Tier-1-autonomous
path as "write the registry-write atomicity fix (temp-file-plus-rename) as scratch-only
code against disposable test repositories." That framing is now out of date: that
atomicity primitive **already exists** (`exhibition_identity_snapshot.py` /
`exhibition_identity_transaction.py` / `exhibition_identity_commit_with_retry.py`,
research-only, disconnected from production). There is no remaining Tier-1-autonomous
"build the primitive" task here — what remains is *wiring* that already-built, tested
primitive to a real writer, and that wiring is itself Tier 2 (it is exactly "a real write...
touching the actual `exhibition_identity_registry.json`" once activated). The only
Tier-1-autonomous items that remain, even now, without further check-in: further
scratch-only extension/hardening of the existing research-only stack against disposable
test repositories (never against the real registry file, never merged/deployed without
separate approval), and updating the stale PR #87 status language in `cutover-gates.md` if
asked to in a future request (not done here, since this request was scoped to document
correction of this file specifically, not `cutover-gates.md`).

## Confirmation

Nothing in this assessment touched `WRITER_RETIRED` (still `True`), the real
`exhibition_identity_registry.json` or `manual_exhibitions.json` content, any
`.github/workflows/*.yml` file, the `research/identity-creation-evidence-gate` (#157) or
`docs/identity-owner-approval-options` (#159) branches, any merge, any deploy, or
`docs/ai-handoff/outbox.md`.
