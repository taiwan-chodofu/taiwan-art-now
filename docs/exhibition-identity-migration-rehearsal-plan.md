# Migration rehearsal plan — read-only, design only (2026-12-07)

Companion to exhibition-identity-owner-approval-options.md and exhibition-identity-cutover-gates.md. **This document executes no migration.** It only plans and rehearses one, using read-only evidence against existing data. No registry write, no backfill, no ID mint, no production routing change, no `#146` change, no paid call.

## Current state (verified directly against `origin/main`, not assumed from any local worktree)

This worktree's own checkout predates #161/#162's merges and would under-report if cited directly — figures below were re-checked via `git fetch origin main` + `git show origin/main:<file>` immediately before writing this document, the same discipline used after the #157 evidence-doc overclaim correction.

- `manual_exhibitions.json` on `origin/main`: **188 exhibitions**.
- `archive.json` on `origin/main`: **467 archived exhibitions**.
- `exhibition_identity_registry.json` on `origin/main`: **155 records** (`schema_version: 1`, SHA-256 `af5194783d4bc0758a84ff39435b3e919559839b83c226c56b114c05479a832c`), unchanged since the PR #147 merge (`54ec8b7`) that put `WRITER_RETIRED` into effect — confirmed fresh here, not restated from the older cutover-gates.md note, which predates #160/#161/#162's additions to `manual_exhibitions.json`.
- Client-side saved state is the "want"/"seen" lists (confirmed in `app.py`'s own comment and in `docs/exhibition-identity-cutover-gates.md`'s sequence step 5 — not "watched/wishlist," which is a looser paraphrase), persisted via `localStorage` keyed by `app._stable_key(museum_id, exhibition)`. Any migration that changes how an exhibition is addressed must preserve what these keys currently resolve to, or provide an explicit, tested remap — not silently drop them.

## Identity coverage/gap, derived read-only against current `origin/main` (per ChatGPT's `issuecomment-7480353605`: "derive read-only identity coverage/gap across manual/archive/live sources now, distinguish overlap and ambiguous matches, no mint/backfill")

This supersedes the earlier draft of this document, which deferred this computation. Joined all three sources directly (no mint, no backfill, no write) on the exact key `(museum, title_zh, dates)`, matching the registry's own real schema (`museum, title_zh, title_en, title_ja, dates, location, link, description, description_en, description_ja, added_at, slugs, exhibition_id` — confirmed by reading the live file, not assumed):

- **Registry**: 155 records, zero internal exact-key duplicates (no two registry rows share the same `(museum, title_zh, dates)`).
- **Live rows**: 655 total (188 manual + 467 archive).
- **Covered** (a live row's exact key matches a registry row): **155 of 655** — specifically **133 of 188 manual rows** and **22 of 467 archive rows**. All 155 registry records found exactly one matching live row each — zero orphaned registry records (no registry entry with no corresponding live row).
- **Clean gap** (the `(museum, title_zh)` combination does not appear in the registry under any dates): **499 of 655** — 54 manual + 445 archive. These are rows with no identity-registry presence at all, consistent with `WRITER_RETIRED` having been in effect since before most of this growth (`#153`/`#154` packages 1–2 alone added 30 of the 188 manual rows, none of which were ever eligible to mint through the retired writer).
- **Ambiguous match** (same `(museum, title_zh)` exists in the registry, but under a *different* `dates` string — overlap, not a clean gap): **1 of 655** — `archive.json` row 324, `soulangh`'s "沿線定位", archived with `dates: "2026.07.10 – 2026.10.31"`, while the registry's own entry for the same museum+title carries `dates: "2026.07.10 – 2027.02.28"`. Read as the same real-world exhibition whose end date was extended *after* its registry ID was minted, with the archive snapshot reflecting an earlier end-date state — a live, concrete instance of the exact fragility `docs/exhibition-identity-cutover-gates.md` already warned about ("an ordinary edit to an already-minted row's title or dates changes its own content-derived key, breaking the idempotency mapping"). Not resolved here; flagged as a real example for whoever designs the eventual legacy-row reconciliation mechanism, not something this document mints, backfills, or otherwise acts on.
- **Superseded prior estimate corrected**: `docs/exhibition-identity-cutover-gates.md`'s "177 currently-unidentified manual rows" (as of its own last update) is superseded by the figures above, not by one new single number — that older note predates `#153`/`#154` packages 1–2 landing (+30 manual rows) and did not separately account for the archive side at all. The correct current picture is the two-source breakdown above (54 manual + 445 archive clean gap, plus 1 archive-side ambiguous overlap), not a single "unidentified count."

This is read-only join analysis against already-public data; no registry write, mint, or backfill was performed to produce it.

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

No registry write, no ID mint, no backfill onto the existing 188 manual or 467 archive rows, no real redirect, no production routing change, no analytics change, no `#146` change, no paid API call, no activation of any writer. The coverage/gap figures above are a read-only snapshot as of this document's own writing; a real pilot cohort selection (Gate D) must re-run the same join against `origin/main` at that later time rather than trusting these numbers to still be current, since both `manual_exhibitions.json` and `archive.json` continue to grow.
