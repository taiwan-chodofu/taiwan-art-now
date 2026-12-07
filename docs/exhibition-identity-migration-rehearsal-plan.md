# Migration rehearsal plan — read-only, design only (2026-12-07)

Companion to exhibition-identity-owner-approval-options.md and exhibition-identity-cutover-gates.md. **This document executes no migration.** It only plans and rehearses one, using read-only evidence against existing data. No registry write, no backfill, no ID mint, no production routing change, no `#146` change, no paid call.

## Current state (verified directly against `origin/main`, not assumed from any local worktree)

This worktree's own checkout predates #161/#162's merges and would under-report if cited directly — figures below were re-checked via `git fetch origin main` + `git show origin/main:<file>` immediately before writing this document, the same discipline used after the #157 evidence-doc overclaim correction.

- `manual_exhibitions.json` on `origin/main`: **188 exhibitions**.
- `archive.json` on `origin/main`: **467 archived exhibitions**.
- `exhibition_identity_registry.json` on `origin/main`: **155 records** (`schema_version: 1`, SHA-256 `af5194783d4bc0758a84ff39435b3e919559839b83c226c56b114c05479a832c`), unchanged since the PR #147 merge (`54ec8b7`) that put `WRITER_RETIRED` into effect — confirmed fresh here, not restated from the older cutover-gates.md note, which predates #160/#161/#162's additions to `manual_exhibitions.json`.
- Consequence of the above: a gap currently exists between 188+467=655 live/archived exhibition rows and 155 registry records. The exact size of the unidentified-row gap is **not re-derived here** — `docs/exhibition-identity-cutover-gates.md` already flags "the 177 currently-unidentified manual rows" as of its own last update, which itself predates the row growth above and so cannot be cited as the current gap size either. Any real migration planning must re-run that join against current `origin/main` data before relying on a specific count; this document does not do that re-join, since doing so without a mint/backfill mechanism would be analysis only and is better done at the point a real cohort is selected (Gate D).
- Client-side saved state is the "want"/"seen" lists (confirmed in `app.py`'s own comment and in `docs/exhibition-identity-cutover-gates.md`'s sequence step 5 — not "watched/wishlist," which is a looser paraphrase), persisted via `localStorage` keyed by `app._stable_key(museum_id, exhibition)`. Any migration that changes how an exhibition is addressed must preserve what these keys currently resolve to, or provide an explicit, tested remap — not silently drop them.

## Scope

This plan is for a future **Gate D-style small pilot migration** (per `exhibition-identity-production-acceptance-plan.md`, proposed 1–3 new submissions, no existing-row backfill) — not a bulk migration of all 188/467 rows, and not an activation of any writer. It assumes the owner-approval mechanism from `exhibition-identity-owner-approval-options.md` is in place and its go/no-go criteria are satisfied first; this document does not substitute for that gate.

## Old-URL evidence method (reused from #160/#161, not a new mechanism)

Rather than testing real redirects against production, reuse the exact method already validated in `docs/exhibition-identity-160-161-acceptance-evidence.md`: run the real rendering pipeline (`_load_all_manual` → dedup-by-title replace → `_dedup_exhibitions` → `_filter_noise` → `_remove_expired` → `_filter_known_museums`) against throwaway fixture copies of `manual_exhibitions.json` at the pre- and post-migration commit states, and record each exhibition's `idx` and `app._stable_key` before and after. This establishes, the same way #160/#161 did, whether any pre-existing `/exhibition/<museum>/<idx>` ordinal shifts as a side effect of the migration's additions, and whether `stable_key` (and therefore any `want`/`seen` entry keyed by it) is preserved across the change. As with that prior evidence doc's own corrected scope note: this method proves what a *reconstructed fixture* shows, not what any real live request received at the real moment of deployment — no server logs exist to check that, and none are claimed here.

## Rollback plan (restates, does not replace, `exhibition-identity-cutover-gates.md`'s own Rollback section)

- Disable stable entry links and restore the previous sitemap **only after** confirming already-issued public IDs (from the pilot cohort) remain resolvable — never roll back in a way that makes a previously-issued ID 404.
- Never discard the registry or restore a stale user map over a newer write — if a pilot write must be reverted, revert forward (mark the record superseded/tombstoned) rather than deleting rows, consistent with the existing "preserve tombstones, timestamps and unresolved records" requirement in cutover-gates.md step 5.
- Because the registry has had zero writes since `54ec8b7` (verified above), the pilot's first real write is also the first opportunity to exercise this rollback path for real — it should be rehearsed against a synthetic registry fixture (not the real 155-record file) before the pilot's real first write, mirroring the go/no-go criterion in the owner-approval-options doc that calls for a rehearsed dry run before any real signed submission.

## Monitoring plan

- Track, per Gate E's existing criteria: zero unauthorized or duplicate mints, zero wrong museum/exhibition associations, zero lost `want`/`seen` records, and resolvability of every issued public ID.
- Add one pilot-specific check not already named in Gate E: confirm `want`/`seen` entries for the specific stable_keys touched by the pilot's 1–3 exhibitions are read back correctly on at least one real browser session (not just a fixture) before calling the pilot cohort done — this is the one piece of the matrix that a server-side fixture comparison cannot verify by itself, since `want`/`seen` state lives client-side in `localStorage`.
- Any invariant violation stops further writes immediately, per the existing Gate E "stop new writes on any invariant violation" rule — this plan does not relax that.

## Explicitly out of scope / not performed by this document

No registry write, no ID mint, no backfill onto the existing 188 manual or 467 archive rows, no real redirect, no production routing change, no analytics change, no `#146` change, no paid API call, no activation of any writer. The exact current unidentified-row gap is not computed here (see Current state above) and must be re-derived at the point a real pilot cohort is selected, against `origin/main` at that time, not against the figures recorded in this document.
