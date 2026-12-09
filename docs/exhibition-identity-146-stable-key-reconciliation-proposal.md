# Issue #146 remediation: reconciling orphaned stable_key want/seen marks

Status: **PROPOSAL ONLY.** No code, no migration, no production change. Written
in response to the Phase 2B acceptance review's request for "a concise
read-only #146 remediation proposal." Issue #146 itself is explicit that no
remediation direction has been chosen yet -- this document proposes one for
review, it does not implement it.

## The problem (restated from #146, not changed)

`_stable_key(museum, record)` (`app.py`) derives a user's private
favorite/visited localStorage key from `museum + title + dates`. A
content-correction edit to `title_zh`/`dates` -- explicitly allowed by
`exhibition_identity_editor.update_record()` -- silently changes that key,
orphaning the user's existing mark, while the public UUID route
(`public_path()`, built only from `exhibition_id` + frozen `slugs`) stays
stable for the same edit.

## Why this proposal, not a new design from scratch

This reuses two principles already decided and documented elsewhere in this
project, rather than inventing new ones:

1. `docs/exhibition-identity-cutover-gates.md` (#5, #Rollback): *"Keep
   want/seen independent; preserve tombstones, timestamps and unresolved
   records"* and *"Do not restore stale user maps over newer writes."* This
   proposal is that same rule applied one level down, to the stable_key ->
   exhibition_id reconciliation itself, not just to a future full data
   migration.
2. `docs/exhibition-identity-idempotency-design-proposal.md`'s shape for
   handling record metadata: write reconciliation metadata atomically with
   the record it describes (same `save_snapshot()` call, no separate
   out-of-sync file), fail closed on anything ambiguous, no implicit
   fallback, explicit scope boundary stating what this layer does and does
   not solve.

## Proposed mechanism (not implemented)

1. **At edit time only** (inside `update_record()`, the one place
   `title_zh`/`dates` are legitimately changed): if the record already has a
   real `exhibition_id`, compute the stable_key value *before* the edit and
   record it in a new, append-only `prior_stable_keys` list on the record
   (atomically, same write as the edit itself) -- never overwritten,
   never deduplicated by assumption, so a record edited twice keeps both
   prior keys.
2. **Client-side reconciliation (not server-side migration)**: when the
   client loads a record and its current `_stable_key()` doesn't match any
   locally-stored want/seen entry but one of the record's `prior_stable_keys`
   does, the client may copy (not move) that local entry under the new key.
   The old key's entry becomes a tombstone (explicit "superseded", not
   deleted), mirroring this project's existing standing rule that "not yet
   recorded" and "explicitly removed" must stay distinguishable data, never
   inferred from absence.
3. **Never overwrite a newer write.** If the new key already has its own
   local entry (the user already marked it independently after the edit),
   that entry's own timestamp wins; the reconciled copy from step 2 is
   discarded, exactly matching the existing cutover-gates rollback rule
   applied to this smaller case.
4. **Deletions stay independent of reconciliation.** An explicit user
   "un-favorite" after an edit is a new, newer-timestamped write under
   whichever key is current at that moment -- reconciliation never resurrects
   a mark the user deliberately removed, because step 3's newer-write rule
   already covers that case without any deletion-specific logic.
5. **Eventual migration to `exhibition_id`-keyed storage** (the first
   direction #146 itself lists) is compatible with this proposal but
   separate from it: `prior_stable_keys` would simply become one more input
   to that migration's reconciliation pass, not a replacement for it.

## Explicit non-goals of this proposal

- Does not decide *whether* to remediate at all -- #146 itself notes "treat
  as acceptable, low-cost" is a legitimate product alternative; that decision
  stays with the owner.
- Does not implement `prior_stable_keys`, the client reconciliation logic, or
  any test for either.
- Does not touch `WRITER_RETIRED`, the real `exhibition_identity_registry.json`,
  any production route, or #157/#159.
- Does not attempt the full `exhibition_id`-keyed migration #146 already
  lists as a separate, larger direction -- only the narrower orphan-bridging
  step that would make such a future migration strictly easier, not harder.

## Addendum (read-only comparison, no implementation): Option A (direct UUID-key migration) vs Option B (interim `prior_stable_keys` copying, above)

Added in response to a follow-up review request asking to re-examine whether
the interim mechanism above is actually needed, versus simply keying
favs/visited off the immutable `exhibition_id`/UUID from the start. Verified
against current code before concluding (not assumed): `_stable_key()` is
genuinely the live key for `favs`/`visited` today (`app.py` lines ~355-370,
~547, ~1070, ~1775); there is no existing UUID-keyed storage to fall back on.

**Option A — direct UUID-key migration.** Rekey all existing local
favs/visited entries from `_stable_key` to `exhibition_id` in one pass; no
interim period, no dual-key lookup, no `prior_stable_keys`.

### Against the four named concerns

1. **Ambiguous aliases.** Both options share the same underlying collision
   risk: `_stable_key()`'s own docstring already documents that it falls back
   to title-only (dropping the start-date disambiguator) when no start date
   is parseable, "この場合の衝突リスクは残る" (collision risk remains) --
   pre-existing, independent of which remediation option is chosen. But the
   two options differ in how they resolve *which* `exhibition_id` an
   arbitrary stable_key value belongs to: Option B's `prior_stable_keys` are
   written atomically with one specific, known edit to one specific record,
   so a match is anchored to a confirmed single-record transition, not a
   text-similarity guess. Option A's one-time bulk migration has to solve a
   strictly harder version of the same problem for every local key at once,
   including keys with no corresponding `prior_stable_keys` entry at all
   (older edit history, or the same collision case above) -- more exposure
   to exactly the ambiguity this concern names, not less.

2. **Independent want/seen.** Not a differentiator. Both options can
   process `favs` and `visited` as separate maps without conflating them;
   this is an implementation detail of whichever reconciliation code is
   written, not something either key scheme forces either way.

3. **Explicit deletion vs. supersession.** Checked the actual existing
   sync/conflict design (`static/js/draft_additive_merge.js`,
   `draft_coordinated_local_removal.js`, `draft_legacy_snapshot.js`, written
   for PR #87) before relying on this proposal's own earlier assumption.
   Correction: that assumption ("that entry's own timestamp wins") does not
   match what's actually built. The existing design does not auto-resolve
   differing values by timestamp at all -- there is no timestamp field on
   the versioned `{deleted: bool}` entry shape, and `favs` entries carry no
   date field (`visited` has an optional ISO date, used for display, not
   conflict resolution). Instead, any value difference between local and
   server state is routed to an explicit `review` list
   (`reason: "metadata_diff_preserved"` / `"explicit_deletion_conflict"`) --
   "differing metadata/timestamps must not be silently overwritten." This
   proposal's step 3 should be revised to match that existing pattern: when
   a reconciled copy under a new key would land on top of an independent
   local entry already there, treat it as a conflict for the same review
   queue, not a timestamp comparison that doesn't actually exist in the data.
   This correction applies equally regardless of which option is chosen, but
   it specifically invalidates part of Option B's write-up above as
   originally stated.

4. **Stale devices and concurrent writes.** This is the strongest argument
   against treating Option A as simpler. A device that syncs rarely still
   holds `_stable_key`-keyed entries after any cutover; when it eventually
   reconnects, something still has to translate its old-format entries to
   the new UUID scheme -- Option A does not remove the reconciliation
   mechanism, it only relocates it from "every content edit, going forward"
   (Option B) to "every stale device's eventual reconnection, covering
   however many edits accumulated while offline" (Option A) -- a harder,
   less incremental version of the identical problem. This is also already
   recognized institutionally: `docs/exhibition-identity-cutover-gates.md`
   gate #6 requires "stale tab and multi-device tests" and separate owner
   approval for *any* user-data migration, and gate #5 states read-only
   association review "cannot authorize merging, rekeying or restoring."
   Option A is a rekeying of all existing user data and would need that
   full gate-6 process before it could ship at all; Option B only acts on a
   record at the moment it is actually edited, a far smaller and
   incrementally-approvable surface.

### Conclusion: keep the interim mechanism, but fix step 3

The interim mechanism is not unnecessary complexity -- Option A does not
eliminate the reconciliation problem, it defers and concentrates it into a
riskier, harder-to-test, all-at-once event that this project's own
already-decided gates (cutover-gates.md #5/#6) say requires separate
approval and cannot be authorized by read-only review alone. Recommendation:
keep Option B (interim `prior_stable_keys` copying) as the right-sized
answer to #146, but correct step 3 above to route same-key conflicts into
the existing `review` mechanism (`draft_additive_merge.js`'s pattern)
instead of an assumed timestamp comparison that doesn't exist in the current
data shapes. This does not foreclose an eventual Option-A-style full
migration later -- the proposal already states `prior_stable_keys` would
simply become one more input to that migration's reconciliation pass, not a
replacement for it. Still proposal-only: no code, no migration, no
production change, no decision on whether/when to implement either option.
