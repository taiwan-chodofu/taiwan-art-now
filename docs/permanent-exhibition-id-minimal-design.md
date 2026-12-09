# Permanent exhibition ID: minimal design (proposal only, no implementation)

Status: **design proposal only. No code, no migration, no production change.**
Written in response to the owner directive "TAN — STOP #157/#159 cryptographic
work; simplify permanent IDs" (2026-12-09): stop all signed-checkpoint-chain
(#157) and separate-verifier-repo (#159) work, and instead propose only the
plain, non-cryptographic scope needed for stable permanent exhibition IDs:
immutable IDs, exact legacy URL mapping, saved/visited preservation, duplicate
aliases, and ordinary validation/backups/regression tests.

## Summary for the owner

This project already has a real, reviewed, non-cryptographic design for
permanent exhibition IDs, written for issue #102 and extended through PR #147
(merged 2026-12-05, commit `54ec8b7`). It lives in three existing documents in
this repo:

- `docs/exhibition-identity-contract.md` — what the ID is and how it behaves.
- `docs/exhibition-public-url-contract.md` — the public URL shape and rollout rules.
- `docs/exhibition-identity-cutover-gates.md` — the step-by-step rollout sequence and current blockers.

Nothing in those three documents, or in any of the identity work merged to
`main` so far, uses cryptographic signing, checkpoint chains, or a separate
verifier repository. That material was introduced only in this session's
separate #157/#159 tracks, which are now stopped per your directive and are
not part of this proposal.

This document does not replace those three files. It confirms they already
cover the scope you asked for, states exactly what is and isn't built yet, and
lists the small number of items worth adding in plain language before any
implementation resumes. **No action is requested beyond your review.**

## 1. Immutable IDs

Already specified in `exhibition-identity-contract.md`:
- Each exhibition gets one opaque UUIDv4, assigned once, at creation.
- It is never regenerated from title, date, venue, or display position.
- An edit to an exhibition's details keeps the same ID; a genuinely new
  exhibition gets a new ID.
- A missing or duplicate ID blocks the identity-enabled release rather than
  being silently "fixed" by minting a replacement.

Already partly built: `exhibition_identity_registry.json` holds 155 IDs,
bootstrapped once (commit `e04d9b1`) and verified unchanged since. The old
writer that could mint new IDs on a schedule was retired on `main` (PR #147,
`WRITER_RETIRED` gate, cron trigger and push step removed). **There is
currently no mechanism allowed to write a new ID to this file.** Building one
is explicitly separate, future, owner-reviewed work — this document does not
propose building it now.

## 2. Exact legacy URL mapping

Already specified in `exhibition-public-url-contract.md` and
`exhibition-identity-cutover-gates.md`:
- New stable URLs look like `/exhibition/id/<full UUID>/<slug>?lang=zh|ja|en`.
  The slug is a label for readability only, never the identity.
- Old URLs (`/exhibition/<museum_id>/<idx>`) stay exactly as they are until a
  historical mapping for that specific exhibition has been verified — no
  redirect is created by inference or guesswork from current ordering.
- An unknown ID returns 404. A valid ID with a changed slug redirects to the
  canonical URL, but only after a real registry lookup — never a guess.

Current blocker, stated plainly: nobody has yet collected the evidence needed
to say "this specific old URL used to point at this specific ID." Without that
evidence, no legacy URL can be safely redirected yet. This is tracked, not
solved, in `exhibition-identity-cutover-gates.md`'s blockers list.

## 3. Saved / visited preservation

Already specified in `exhibition-identity-contract.md` and
`exhibition-identity-cutover-gates.md` step 5:
- A user's "want" (saved) and "seen" (visited) records are kept independent of
  each other and independent of the identity registry.
- Migrating those records to use the new permanent ID instead of today's
  position-based key is its own separate, explicitly-approved step, done only
  after the identity rollout itself is stable — it does not happen as a side
  effect of adding IDs.
- Tombstones (deleted/archived records) and unresolved records are preserved,
  not silently dropped, during any such migration.

Nothing here has been implemented. This section exists today only as the
design in the documents above.

## 4. Duplicate aliases

Already specified in `exhibition-identity-contract.md`:
- A "legacy key" (museum + title + dates, the key the current sync script
  already uses) is treated as an *alias* that may point at an ID — never as
  the identity itself.
- If two different-looking records might be the same exhibition, the system
  flags this for a human to review. It never auto-merges two IDs just because
  their titles or URLs look similar.
- If the evidence for an alias is ambiguous, it stays unresolved rather than
  being guessed.

Related existing finding worth restating plainly: a read-only audit of the
live 155-record registry found **zero** cases of two different IDs sharing an
identical (museum, title, dates) key. It did find 5 cases of the same museum
and overlapping dates with *different* titles — checked and confirmed to be
genuinely different concurrent exhibitions, not duplicates. So the "duplicate
alias" problem this section guards against is a real but not-yet-observed risk
in the actual data, which is why the contract treats it as "flag for a human,
never auto-merge" rather than something requiring an elaborate detection
engine.

## 5. Ordinary validation, backups, and regression tests

Already specified across the three existing documents:
- Before any rollout step: verify the exhibition dataset and the ID registry
  agree, with a durable backup confirmed restorable.
- Test plan already named in `exhibition-identity-contract.md`: edits,
  reordering, repeated titles, archive transition, restart, a missing or
  corrupted registry, duplicate IDs, unknown IDs, rollback, and two editorial
  edits happening at the same time.
- Rollback plan already named in `exhibition-identity-cutover-gates.md`: if
  something goes wrong, disable the new stable links and restore the previous
  sitemap — but only after confirming already-issued public IDs still resolve;
  never discard the registry or overwrite newer data with an older backup.

This is ordinary data-integrity engineering — a UUID, a durable JSON registry,
a backup, and a documented test/rollback list. It requires no cryptographic
signing, no hash-chained checkpoints, and no separate verifier repository to
achieve any of the five items above.

## Explicitly out of scope for this document

- No code. No migration. No change to `exhibition_identity_registry.json`, any
  writer script, or any route.
- No revisiting, resuming, deleting, or reverting the paused #157
  (`research/identity-creation-evidence-gate`, head `8888b2a`) or #159
  (`docs/identity-owner-approval-options`, head `254b7cd`) work. Those stay
  exactly where the STOP directive left them.
- No Ed25519 signing, signed checkpoint chains, nonce ledgers, or a separate
  `tan-identity-verifier` repository — none of that is needed for the five
  items above, and none of it is proposed here.
- No backfilling IDs onto the 177 currently-unidentified rows in
  `manual_exhibitions.json` — unchanged, separate, future decision.

## What happens next

Nothing, until you review this. If you agree the five sections above already
describe the scope you want, the next concrete step (still requiring its own
separate approval before any code is written) would be: collect the missing
legacy-URL evidence for section 2, since that is the one blocker with no
existing design answer yet. Everything else above already has a written
design; it has simply not been implemented or deployed.

## Evidence-collection findings for section 2 (research only, 2026-12-09)

Checked where any historical "old URL pointed at this exhibition" evidence
might already exist, before concluding it needs to be collected from scratch.
No code or data was changed; this is a read-only look at what's already in
the repo plus one external check.

- **`manual_exhibitions.json` has 370 commits touching it.** This confirms,
  concretely, the concern already written in `exhibition-identity-cutover-gates.md`:
  the file (and therefore the ordinal position any `/exhibition/<museum_id>/<idx>`
  URL depends on) has changed a very large number of times. Today's position
  cannot be assumed to match any URL that was actually shared or indexed in
  the past.
- **The 155-record identity registry stores no positional/URL history.** Each
  record holds `museum`, `title_zh/en/ja`, `dates`, `link`, descriptions,
  `slugs`, `exhibition_id`, and `added_at` — nothing that records which
  `idx` value(s) that exhibition's URL ever had, or when. So there is
  currently **no internal data source** that can answer "what URL pointed at
  this ID in the past" — it was never captured, not merely unexamined.
- **No sitemap history is kept.** `app.py`'s `/sitemap.xml` route builds the
  sitemap live from current data on every request; no sitemap file is
  committed to git, so there's no version-controlled trail of past URLs either.
- **External check (Wayback Machine) attempted, inconclusive.** Queried
  `web.archive.org`'s CDX API for archived captures of this site's exhibition
  pages, to see if a third-party archive could substitute for the missing
  internal history. The service returned "Internet Archive: Temporarily
  Offline" at the time of this check — not a real answer either way. This is
  worth retrying later; it is not ruled out, just unconfirmed today.
- **A separate factor likely limits how much this path can recover anyway:**
  this project's own earlier SEO investigation found organic search traffic
  near zero and most pages never indexed by Google. If Google itself rarely
  crawled individual exhibition pages, there may be little third-party
  evidence (search engine caches, archives) to recover even once an archive
  service is reachable.

**Conclusion, consistent with the existing design (not a new rule):**
`exhibition-identity-contract.md` already says ambiguous aliases stay
unresolved rather than being inferred. The practical result of the above is
that for most or all existing old URLs, there may simply be no recoverable
evidence — and per the existing design, that is not an error to fix, it is
the designed fail-closed outcome: an old URL with no verified evidence of
which ID it belonged to is left exactly as it is, unredirected, rather than
guessed. The one remaining open action is retrying the Wayback Machine check
once that service is reachable again, purely to see whether it adds anything;
nothing else is pending for this section.
