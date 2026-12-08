# P2.6: 655-record identity baseline recalculation, 沿線定位 investigation, pilot migration design

Scope: offline analysis only. No writes to `manual_exhibitions.json`/`archive.json`, no identity
assignment on real data, no merges. All commands run read-only against the current working tree.

## 1. Recalculated baseline: 657 raw rows, 655 distinct exhibitions

| File | Rows |
|---|---|
| `manual_exhibitions.json` | 190 |
| `archive.json` | 467 |
| **Raw combined** | **657** |

The raw combined count is **657, not 655**. The +2 vs. the previously-cited 655 is exactly
accounted for by PR #164's two additions (moca + pingtung) landing on `manual_exhibitions.json`
since the number was first calculated.

However, running `app.py`'s `_stable_key(museum_id, exhibition)` (museum + title + start_date,
deliberately excluding end_date) over all 657 combined rows finds **exactly 2 collision pairs** —
i.e. 657 raw rows represent only **655 distinct exhibitions**. This reconciles the "655" figure
exactly: it was very likely always the *deduplicated* exhibition count, not a raw row count, and
has been stable at 655 because every real addition since has been offset by exactly this
cross-file duplication.

### Collision 1 — `soulangh` / 沿線定位 (see §2 below)

| Source | dates | artists | added_at |
|---|---|---|---|
| `manual_exhibitions.json`[91] | 2026.07.10 – 2027.02.28 | 葉馨文 Yashin | 2026-11-17 |
| `archive.json`[514] | 2026.07.10 – 2026.10.31 | 葉馨文 | 2026-08-26 |

Same museum, same title, same link, same artist (name variant), same start date. The
`archive.json` row is a **stale earlier snapshot** of the same exhibition before its end date was
extended; `manual_exhibitions.json`'s row is the current live listing. This is a genuine
same-exhibition duplicate across the two files.

### Collision 2 — `99dac` / 維度游移Ⅱ-張可昱創作個展

| Source | dates | artists | added_at |
|---|---|---|---|
| `archive.json`[314] | 2026.08.08 – 2026.08.29 | 張可昱（Koyu Chang） | 2026-08-26 |
| `archive.json`[519] | 2026.08.08 – 2026.10.31 | 張可昱 | 2026-10-05 |

Both rows are inside `archive.json` — two snapshots of the same exhibition taken ~40 days apart,
again differing only in end date (extended). This is precisely the scenario `_stable_key`'s own
docstring cites as its reason for excluding `end_date` from the key (the `99dac` /
"維度游移Ⅱ-張可昱創作個展" precedent) — confirms the existing key design is working as intended
here, not a new bug.

**Net finding**: 657 raw rows → 655 distinct exhibitions once these two legitimate duplicate pairs
are collapsed by `_stable_key`. No other collisions exist in the combined corpus.

## 2. 沿線定位 investigation

Per P0.2's explicit flag (`docs/production-verification-160-161-164`, CURRENT.md): `liang/0`'s
title "沿著各自的地平線" superficially resembles "沿線定位" but was confirmed by that workstream to
be a **distinct, unrelated exhibition** — that finding is correct and is *not* what this
workstream is about. `liang/0` does not appear in either collision pair above and was not
conflated with `soulangh`/沿線定位 in this analysis.

The real 沿線定位 duplicate is Collision 1 above: `soulangh`'s own exhibition appearing once in
`manual_exhibitions.json` (current, wider date range) and once in `archive.json` (stale, narrower
date range). It is a true cross-file duplicate of the same real-world exhibition, not a
near-duplicate-title false positive.

## 3. Bootstrap dry-run against the full combined corpus

`scripts/exhibition_identity_bootstrap.bootstrap()` run against all 657 raw combined rows
(no dedup applied first):

```
combined rows: 657
bootstrap: assignable=657 rejected=0
```

**Important implication for migration ordering**: `bootstrap()` has no deduplication logic of its
own — it assigns a fresh `exhibition_id` to every row it's given, including both sides of the 2
known duplicate pairs. If `bootstrap()` (or any real migration using the same mechanism) is run
directly against the raw combined files, 沿線定位 and 維度游移Ⅱ would each receive **two different
`exhibition_id`s** for what is really one exhibition each. **Deduplication (via `_stable_key`,
collapsing to 655) must happen before identity assignment, not after.** This is the single most
important correctness finding from this recalculation.

## 4. Pilot migration design (dry-run only, scratch, no real writes)

Selected 3 arbitrary clean records (not involved in either duplicate pair) from
`manual_exhibitions.json` as a representative pilot sample:

| museum | title_zh | dates |
|---|---|---|
| lym | 再現漢本 — 國定Blihun漢本考古遺址主題展 | 2026/04/16 - 2026/12/29 |
| nmtl | 文學力─書寫LÁN臺灣 常設展 | 2024/01/01 - 2026/12/31 |
| ntnuart | 時光逆旅：文物修護的美學與實踐 | 2024/07/01 - 2026/12/31 |

`bootstrap()` dry-run output (no writes):

```
exhibition_id: 0c3962ef-3a4a-46ef-ae49-539fb4b9ae75  (lym / 再現漢本...)
exhibition_id: 2b394e53-3a1d-4ca2-ba67-78b7dc3233aa  (nmtl / 文學力...)
exhibition_id: 93d3fa75-d904-4297-8a88-d108eb7c674c  (ntnuart / 時光逆旅...)
rejected: []
```

Each produced a valid UUIDv4 `exhibition_id` and a valid `public_path()` for every configured
language — confirms the existing `bootstrap()` tool is sufficient for the pilot; no new mechanism
needs to be invented.

### Proposed pilot procedure (not executed against real data)

1. Run the full combined corpus through a dedup pass keyed by `_stable_key()` first (655 output
   rows), carrying forward the row with the *later* `added_at` / wider date range as the winner
   for each collision pair (consistent with `app.py`'s existing stable-key rationale).
2. Run `bootstrap()` on the 655 deduplicated rows → expect `assignable=655, rejected=0`.
3. Spot-check: confirm `soulangh`/沿線定位 and `99dac`/維度游移Ⅱ each produced exactly **one**
   `exhibition_id`, and that `IdentityRegistry(records)` (from `scripts/exhibition_identity.py`)
   accepts the result set without raising `"Duplicate exhibition ID"`.
4. Confirm `sitemap_candidates()` (`scripts/exhibition_identity_migration.py`) produces no
   `rejected` entries for the 655 records.

### Rollback

The entire procedure above is read-only against `manual_exhibitions.json`/`archive.json` — it
only ever constructs an in-memory list and discards it. There is nothing to roll back unless a
future real migration writes `exhibition_id` fields back into the source files, at which point
rollback is simply restoring those two files from the pre-migration commit (`git revert` /
`git checkout <prior-sha> -- manual_exhibitions.json archive.json`).

### Acceptance criteria for a real migration (not yet attempted)

- [ ] Deduplicated row count == 655 (not 657) going into identity assignment.
- [ ] `bootstrap()` reports `rejected=0` over the full 655.
- [ ] `IdentityRegistry` construction over the 655 assigned records raises no error.
- [ ] `sitemap_candidates()` reports zero rejected paths.
- [ ] Both known duplicate pairs (沿線定位, 維度游移Ⅱ) verified to resolve to a single identity
      each, by name, not just by count.
- [ ] No change to `manual_exhibitions.json`/`archive.json` is made without explicit owner
      approval — this workstream stops at the design stage per sprint execution rules.

## 5. Open items / owner decisions needed

- Which row should "win" a duplicate pair when deduplicating before migration (latest `added_at`
  vs. widest date range vs. which file is authoritative) — this pilot design assumes "latest
  added_at wins," consistent with how `manual_exhibitions.json` already supersedes `archive.json`
  for `soulangh`, but this has not been confirmed as a general rule for all future pairs.
- Whether there are other cross-file duplicate pairs beyond these 2 that only differ in fields
  `_stable_key` doesn't cover (e.g. a title typo fixed between snapshots) — out of scope for this
  pass, which only checked exact `(museum, title, start_date)` matches.

## 6. Follow-up (owner directive: "stable_key equality alone is not proof"): full-field scrutiny, a 3rd pair, and a dedup/preservation policy

Re-examined every pair by comparing full record fields (description, artists, exact dates, link),
not just the derived `_stable_key`, and separately scanned the full 657-row combined corpus for
link-identified duplicate candidates (grouping by normalized `(museum, link-id-param)` rather than
by title). This surfaced a **3rd genuine cross-file duplicate pair that `_stable_key` misses
entirely** — reconciling the owner's "one-pair wording" note.

**Note on indices**: `archive.json` has been edited by other concurrent workstreams since this
doc's §1 was written; the pairs below are at their *current* indices, not the original §1 values
(soulangh is now `archive[324]`, not `[514]`; `99dac`/維度游移Ⅱ is now `archive[124]`/`archive[329]`,
not `[314]`/`[519]`). Same real pairs, shifted positions.

### Pair-by-pair verdicts (full-field scrutiny)

**Pair 1 — `soulangh`/沿線定位** (`manual_exhibitions.json[91]` vs `archive.json[324]`).
Same `link` (exact URL incl. `id=130`), same `title_zh` exactly, artist name variant (`葉馨文
Yashin` vs `葉馨文` — identical core name, one has a romanization suffix), same start date
(`2026.07.10`), end date extended (`2026.10.31` → `2027.02.28`). Full Chinese/English/Japanese
descriptions in both describe the identical concept (decommissioned railway, "Hat Traveler"
artist persona, cycling residency) in near-identical phrasing. **Verdict: SAME, confident.** This
is a live listing superseding a stale archived snapshot, not two different shows.

**Pair 2 — `99dac`/維度游移Ⅱ-張可昱創作個展** (`archive.json[124]` vs `archive.json[329]`).
Same `link` (`id=252`), same `title_zh` exactly, artist name variant (`張可昱（Koyu Chang）` vs
`張可昱`), same start date, end date extended (`08-29` → `10-31`). The two description texts are
*written completely differently* (different sentence structure/phrasing in all 3 languages) but
describe the exact same exhibition: both open by referencing "維度游移Ⅰ (2024)" as the artist's
prior show at the same venue, and both describe the identical animal-form motifs (bear, elephant,
bat mirrored-symmetry; monkey/cattle/dog behavioral-trait pieces). **Verdict: SAME, confident.**
Different press-copy drafts of one exhibition, not evidence of two shows — this is exactly the
scenario `_stable_key`'s own design note anticipates (end-date-extension re-snapshotting).

**Pair 3 (NEW, not in §1) — `99dac`/朴劭妍創作個展 — the "one-pair wording" issue**
(`archive.json[125]`, title `朴劭妍創作個展：夢遊石花園`, vs `archive.json[330]`, title
`朴劭妍創作個展`). Same `link` (`id=253`), same museum, same start date (`2026.08.08`), end date
extended (`08-29` → `10-31`), artist name variant (`朴劭妍（Park So Yeon）` vs `朴劭妍`) — but
**`title_zh` differs**: the later snapshot dropped the subtitle "：夢遊石花園" ("Dreamlike Lithic
Garden"). Because `_stable_key` requires exact `title_zh` equality, **this pair does NOT collide
under `_stable_key` and was invisible to §1's analysis.** Full-field check resolves the ambiguity:
both descriptions describe the identical "尋夢－大陸" (Searching for Dreams – Continent) series
begun in 2024, the identical "stone flower" (石之花) crystallization motif, and the later
description's body text literally names the dropped subtitle inline ("《夢遊石花園（Dreamlike Lithic
Garden）》是『尋夢－大陸』系列的作品..."). **Verdict: SAME, confident** — the title change is a
transcription/scrape variance (subtitle dropped from the title field, retained in the body text),
not a distinct exhibition.

**Revised baseline implication**: true distinct-exhibition count is **654, not 655** — 657 raw
rows minus 3 genuine duplicate pairs (not 2). The previously-cited "655" figure under-counts by
exactly the one pair `_stable_key` cannot see. A link-identified fallback signal (not title
equality) is required to catch pairs like #3.

**False-positive risk confirmed while scanning by link alone**: the vast majority of venues in
this corpus reuse one generic Facebook/Instagram/homepage URL (no `id=` query parameter) across
many genuinely distinct exhibitions — e.g. `kdmofa` has 4 unrelated shows all pointing at
`https://kdmofa.tnua.edu.tw`. Any dedup signal based on raw `link` string equality, without
requiring an `id=`-style per-exhibition parameter, would wrongly merge dozens of unrelated shows.
This is why the policy below requires **two independent corroborating signals**, never link
equality or title equality alone.

### Pre-issuance dedup/preservation policy (design, scratch-only)

Implemented as a pure-function prototype, not wired into `bootstrap()` or any production path:
`scripts/duplicate_resolution_policy_prototype.py` (+ tests in
`tests/test_duplicate_resolution_policy_prototype.py`, 12/12 passing, dry-run only, no I/O).

- **Detection**: a pair is a *candidate* if same museum AND (normalized `link` with an `id=`-style
  parameter matches, OR `title_zh`+start_date match exactly). A candidate is **verified** only
  with ≥2 independent corroborating signals (same link / same title / same start_date / overlapping
  normalized artist name) — same museum alone, or any single signal alone, is never sufficient.
- **ID preservation**: if either side of a verified pair already carries an issued
  `exhibition_id`, it is carried forward verbatim — never re-minted. If both sides somehow carry
  *different* already-issued IDs, that is treated as a conflict and quarantined for manual owner
  review, not auto-resolved.
- **Metadata precedence**: `manual_exhibitions.json` (current, live-maintained) wins over
  `archive.json` (historical snapshot) when merging a verified pair; within the same file, the
  later `added_at` wins.
- **Archive provenance retention**: the losing/superseded record's source file, title, dates,
  `added_at`, and link are preserved in a `provenance` object on the merge decision — never
  silently dropped.
- **Quarantine**: anything not meeting the 2-signal verification bar (including the `kdmofa`-style
  generic-link false positives, and any pair involving two different museums) is returned as
  `verdict: "ambiguous"` with a reason string, and is never auto-merged.

### Test results

All 3 real pairs above verified as `"same"` by the prototype with the expected winning
source/merged fields; the `kdmofa` generic-link false-positive case and a synthetic
different-museum case both correctly quarantine; a synthetic conflicting-already-issued-ID case
correctly quarantines. **12/12 tests passing.**
