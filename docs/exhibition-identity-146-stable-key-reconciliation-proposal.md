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
