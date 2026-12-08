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

## 7. Owner-directed investigation of all 15 fuzzy-survey groups with official evidence (read-only, no merges)

Per the owner's "TAN — #165 merged; duplicate review and independent verifier CI" directive: investigated
every one of the 15 groups from §6's fuzzy survey (12 same-exhibition-likely + 3 inconclusive) using the
records' own officially-sourced description text (each description was itself captured from the venue's
official page/post at collection time — re-reading it in full, rather than only the title/link/date fields
the fuzzy script scored, is itself an official-source check). Baseline recalculated against the **current**
dataset: PR #165 merged into `main` since §6 (190 → 193 manual rows), so raw total is now **660** (193
manual + 467 archive), not 657. No writes to `manual_exhibitions.json`/`archive.json`, no `bootstrap()`
call, no automatic merge or quarantine action anywhere in this section.

### Verdicts

**Confirmed SAME exhibition (full 2-member group collapses to 1) — 10 groups:**

| Museum | Members | Why |
|---|---|---|
| `axisgallery` | `archive[389]`/`[396]` | Same artist, identical dates (2026.10.16–11.22), same title differing only in bracket/spacing; one record is the detailed post, the other the generic profile-root listing. |
| `carp` | `archive[301]`/`[307]` | Same artist, identical dates (2026.09.12–10.25), same title; detailed post vs. generic profile-root listing. |
| `alleyart` | `archive[287]`/`[290]` | Same artist, identical dates (2026.09.14–10.23), same title differing only in punctuation; detailed post vs. generic profile-root listing. |
| `keepingart` | `archive[418]`/`[422]` | Same artist, identical dates (2026.08.22–11.28), same core title reordered; one description names the exact venue address, both describe the same stratification/layering concept. |
| `waleyart` | `archive[339]`/`[344]` | Same artist, identical dates (2026.10.04–11.01); **both** descriptions independently confirm the same two-venue staging (桃園龍潭 + 水谷藝術) of one show — cross-corroborating, not contradicting. |
| `gatherart` | `archive[315]`/`[322]` | Same artist, identical dates (2026.09.05–10.30); the detailed record describes one exhibition's own internal two-floor layout (not two separate exhibitions) — the generic record is a thinner write-up of that same single show. |
| `elevenart` | `archive[367]`/`[377]` | Same 2 artists, identical dates (2026.09.26–11.15); both describe the same touring show's stop at this specific venue (the "6th stop" detail in one record refers to the tour's own numbering at this one venue/date, not a different stop). |
| `artweekchiayi` | `archive[369]`/`[378]` | Identical program name, theme, and dates (2026.11.01–11.15); detailed post (lists all 7 participating sites) vs. generic profile-root paraphrase of the same citywide program. |
| `vinegallery` | `archive[441]`/`[442]` | Same artist, identical dates (2026.10.24–11.30), same title; two different promotional Instagram posts for the same single run (opening-period vs. mid-run posts), non-contradicting content. |
| `ajian` | `archive[410]`/`[412]` | Same artist, identical venue, identical dates (2026.10.23–11.23). Titles differ substantially ("偏移／錯節的=====" vs. "Driftroot"), but `archive[410]`'s own description explicitly names "偏移／錯節的=====｜Sujin Moon（2026年10月23日至11月23日）" as this artist's specific segment of the venue's annual program — confirming that title as this show's formal name, with "Driftroot" as an alternate/promotional title for the same segment. Lower title-match confidence than the others, but artist+venue+exact-date match plus non-contradicting subject matter clears the ≥2-signal bar. |

**Partially same / false triple-count — 1 group:**

- **`showartgallery` 3-way** (`manual[107]`, `archive[288]`, `archive[291]`): the fuzzy survey's own museum+artist-overlap grouping swept in a record that doesn't belong. `archive[288]`/`archive[291]` are the SAME exhibition — identical dates (2026.09.26–10.23), identical title "記憶與夢土" (punctuation variant), one description about the works' conceptual framing, the other about Hsiao Pei-Chen's biography; **confirmed same, 1 genuine pair**. `manual[107]` is a **different, later, distinct exhibition** by the same artist duo at the same gallery: dates 2026.11.14–12.14 (non-overlapping, ~7 weeks later), a different title ("周成樑、蕭北辰雙人展"), and a different theme (flowers/plants/everyday landscape vs. memory/distance/time) — **confirmed distinct**. This is exactly the failure mode the ≥2-signal policy is designed to catch (museum+artist alone, without date or title corroboration, is insufficient) — the fuzzy survey's grouping step itself under-applied that bar when clustering by museum, even though its own stated policy wouldn't have verified this as a pair. Net effect: 1 real duplicate pair, not a 3-way merge.

**Confirmed DISTINCT (0 reduction) — 4 groups, matching the owner's explicit expectations:**

- **`ntm` 風落之地/眾聲成光** (`manual[177]`/`[178]`): owner expected these to be separately-visitable chapters, confirmed. Different halls (1F west vs. 1F east), different end dates (2027.08.29 vs. 2027.05.09), different thematic focus (macro-history vs. individual-story), and **each description explicitly cross-references the other as a separate, co-constituting half of one special exhibition** ("與同館1樓東展間展出之【眾聲成光】...共構整場特展"). Preserved as two separate, individually-visitable entries — no merge.
- **`ncpi` 黯像：看見不見 — 無視之覺/凝視之界** (`archive[241]`/`[311]`): owner said keep NCPI chapters separate pending proof; found proof of distinctness instead of proof of sameness. Different date ranges (05.22–10.11 vs. 06.11–10.26), **zero artist-roster overlap** (13 named Taiwanese photographers vs. 14 artists from 5 different countries), and distinct NCPI-system page IDs (`s=254387` vs. `s=254627`) — two genuinely separate sub-exhibitions of one themed series.
- **`ncpi` 時尚流聲：穿在身上的語言/身上的風景** (`manual[76]`/`[77]`): same handling. Different date ranges (10.27–2027.03.10 vs. 11.11–2027.03.14), and `manual[77]`'s own description explicitly self-identifies as "作為「時尚流聲」展覽的第二展區" (the second zone of the 時尚流聲 exhibition) — confirming by its own official text that it is a distinct, second chapter, not a duplicate of the first.
- **`ttam` 2026泛太平洋國際駐村交流展** (`manual[110]`/`archive[200]`): different subtitles ("Moana" vs. "Archipelagic Encounters"), non-overlapping date ranges 4+ months apart (2026.10.16–2027.02.28 vs. 2026/06/27–2026/09/27), and `manual[110]`'s own description explicitly self-identifies as "展覽第二階段" (the exhibition's second stage, relocated to a different venue because the main museum building is under renovation) — confirming by its own official text that these are different stages/editions of an annual program, not the same single run.

### Recalculated provisional distinct count

- Current raw total (post-#165): 193 manual + 467 archive = **660**.
- Carried-forward confirmed duplicates from §6: 3 pairs (6 records → 3 identities) = **−3**.
- This section's newly-confirmed duplicates: 10 full 2-member groups + 1 pair within the `showartgallery`
  3-way = **11 pairs** (22 records → 11 identities) = **−11**. (The other 1 record in the `showartgallery`
  group, and all 8 records across the 4 confirmed-distinct groups, are NOT duplicates and contribute no
  reduction — they stay exactly as they are.)
- **Group size vs. reduction, stated separately per the owner's instruction**: this section resolved
  **15 groups** (31 records total investigated). Of those, **11 groups are confirmed genuine duplicate
  pairs** (22 records involved), each a simple 2-for-1 collapse, producing a **reduction of 11** records
  (not 15 — group count and reduction count are only equal when every group is an unambiguous, fully-same
  2-member pair, which is not the case here because of the `showartgallery` split and the 4 fully-distinct
  groups).
- **Revised distinct-exhibition count: 660 − 3 − 11 = 646** (no longer provisional for these 15 groups —
  every one has an official-evidence-backed verdict; still provisional only in the sense that the fuzzy
  survey in §6 was not exhaustive over the full corpus, so further undiscovered wording-variant pairs may
  still exist beyond the 15 investigated here).

No automatic merges, no quarantine actions, no writes to `manual_exhibitions.json`/`archive.json`, no
`bootstrap()` call against real data, no real identity mint.

## 8. Owner-designated FINAL exhaustive survey: cross-venue, multilingual, and wider date-variant angles (read-only, timeboxed)

Per the owner's "TAN — Signed checkpoint prototype and owner-only verifier setup preparation" directive:
one final, explicitly timeboxed, read-only survey across all 660 rows (193 manual + 467 archive — unchanged
since §7, no new `origin/main` commits to merge this round) for three angles the prior museum-scoped
fuzzy survey (§6/§7) could not see by construction: (1) same/near-identical title+date pairs under
**different** `museum` ids (cross-venue — a touring show or venue mislabeling), (2) `title_zh` matches but
`title_en` diverges non-trivially or vice versa (multilingual divergence — invisible to the zh-only prior
pass), (3) same-museum title matches with start-date drift **beyond** the existing 3-day tolerance, up to
60 days (date variant — a postponed/corrected start date between a manual and archive copy; end-date-only
drift is already absorbed by `_stable_key`'s own design, so was not a new angle here).

Script: `scripts/duplicate_final_survey_cross_venue_lang_date.py` — one bounded O(n²) title-similarity
pre-filter pass across all 660 rows (not a full semantic pairwise check), then classifies survivors into
the 3 angles above. All 18 record-pairs already examined in §6/§7 are excluded from re-reporting.

**A real bug was found and fixed before trusting the output**: the first run produced 20 "candidates," 19
of them a cascading false-positive from one title (`nhclac`'s `【（住）在山裡看山】林瑋詩個展`) matching
~15 unrelated venues. Root cause: the subtitle-stripping regex (reused from §6's script) cuts a title at
its first punctuation-class character to isolate a "core" title for prefix matching — but for a
bracket-prefixed title (this dataset's dominant convention), the `（` immediately inside the opening `【`
was mistaken for a subtitle separator, truncating the core to literally just `【`, which then trivially
prefix-matched every other bracket-titled exhibition in the corpus. Fixed by preserving any leading
`【...】` bracket verbatim as the title's anchor and only hunting for a subtitle separator in the text
*after* the closing bracket. Re-running after the fix collapsed the result from 20 garbage candidates to 4
real ones — this bug (and its fix) is left in the script's own docstring/comments as a permanent record,
since the same regex pattern is shared with §6's `duplicate_fuzzy_candidate_survey.py`, which may be
vulnerable to the same failure mode if ever re-run against bracket-titled rows it hasn't already excluded.

### 4 real candidates, each investigated with the records' own official source fields (link/description/artists)

| Angle | Pair | Verdict | Evidence |
|---|---|---|---|
| cross-venue | `manual[69]` museum=`ssairport` / `manual[126]` museum=`songshanairportgallery`, both「療癒停靠站 / Healing Stopover」 | **Same-exhibition-likely, high confidence** | Identical title (zh+en), identical dates (2026.11.01–2027.01.31), identical 5-artist roster (trivial spacing variant only), two independently-worded but clearly same-press-release descriptions. Both `museum` ids resolve to real, distinct `museums_master.json` entries, but both describe a gallery space inside the same physical Taipei Songshan Airport (`ssairport` = "International Terminal, Departure Hall 2F"; `songshanairportgallery` = "Taipei Songshan Airport Culture Gallery") — **open question for the owner**: this may be a genuine exhibition-record duplicate layered on top of a venue-master duplicate (two master records for what could be the same or adjacent spaces at one airport), which is outside this survey's exhibition-only scope to resolve. Not merged. |
| date-variant | `archive[100]` museum=`absence`「萬物生長｜行為單元1+1（八月場）」(Aug session) / `archive[210]`「萬物生長｜行為單元 1+1 九月場」(Sep session) | **Confirmed DISTINCT** | Different artists entirely (孫士閔/葉子啓 vs 劉凱榛/陳怡儒), different exact dates 42 days apart, and the titles themselves self-identify as different monthly instances ("八月場"/August session vs "九月場"/September session) of `absence`'s own recurring open-call performance program — same pattern as the `ttam`/`ncpi` self-identifying-chapter precedent from §7. No reduction. |
| cross-venue | `archive[110]` museum=`sssart`「未曾抵達的風景」/ `archive[144]` museum=`asiaart`「未曾抵達的風景」(同字面中文標題) | **Confirmed DISTINCT** | Same Chinese title is a coincidental shared phrase, not a real match: completely different English titles ("The Unreached Landscape" solo show by 廖進祥 vs "Unseen Topographies" duo show by 簡喬倩/Charlotte Keates), different artists, different links (a Facebook page vs. a dedicated Asia Art Center exhibition page), non-identical dates. No reduction. |
| cross-venue | `archive[111]` museum=`grassland`「她，這裡，然後」開放排練 (2026.07.21) / `archive[112]` museum=`openwide`, same title (2026.08.04) | **Inconclusive — not resolved this round** | Identical title/English title/2-artist roster AND identical `opentix.life` ticketing link, but two different real, distinct venues (confirmed in `museums_master.json`: 雜草町/Grassland vs 掀牆/Open Wide) and dates 14 days apart. Plausibly two genuine tour stops of one touring open-rehearsal sharing one ticketing-platform event listing, or a data-entry duplicate — cannot be distinguished without checking the live opentix page, which was out of this round's timebox. Left exactly as-is pending owner/official-source follow-up. |

**Multilingual-divergence angle: ran, zero candidates found.** No same-museum, close-date, title_zh-matching
pair had a sufficiently divergent `title_en` to qualify — this angle surfaced nothing new in this corpus.

### Coverage and timebox statement

Covered with confidence: the full 660-row corpus for strong title_zh similarity (ratio ≥0.6 or
bracket-aware prefix/subset match) combined with each of the 3 angles' own date/museum conditions — this
is exhaustive over title-similar pairs, not over all 660×659/2 ≈ 217,470 possible pairs regardless of
title. **Not covered, given the timebox**: pairs where titles are weakly or not at all similar in
`title_zh` but could still be the same show under a completely different working title in `title_en` (the
multilingual angle only triggered for already title_zh-similar pairs, by design, to stay within one bounded
pass); and no live re-verification of the 4 candidates' official sources beyond what the records' own
stored link/description fields already contain (e.g. the `grassland`/`openwide` opentix page was not
opened live).

### Recalculated distinct count

- Raw total: unchanged at **660** (no `manual_exhibitions.json`/`archive.json` change since §7).
- New confirmed reduction this round: **1** (`ssairport`/`songshanairportgallery` pair) — the other 3
  candidates are confirmed distinct or left inconclusive, contributing **0** reduction either way until
  resolved.
- **Revised distinct count: 660 − 3 (§6) − 11 (§7) − 1 (this section, provisional pending the owner's view
  on the venue-duplication question) = 645**, with the `grassland`/`openwide` pair still open and able to
  move this to 644 if later confirmed same-exhibition.
- This is explicitly the **final round** of this read-only survey line per the owner's directive — no
  further automated fuzzy/cross-venue/multilingual/date-variant passes are planned without a new owner
  directive. Any further reduction beyond 645/644 would require either live official-source re-verification
  of the one remaining inconclusive pair, or a genuinely different detection angle not covered above.

Files: `scripts/duplicate_final_survey_cross_venue_lang_date.py` (new, read-only, no `bootstrap()` call, no
write to `manual_exhibitions.json`/`archive.json`/any identity registry).

No automatic merges, no quarantine actions, no real data writes, no identity mint.

## 9. Owner-scoped follow-up: `ssairport`/`songshanairportgallery` venue identity and `grassland`/`openwide` tour-stop ambiguity (read-only, investigation of exactly these 2 items, no corpus resurvey)

Per the owner's "TAN — Independent round 8 review" directive: investigate only these 2 items left open by §8, with real official evidence. No resurvey of the broader corpus was performed.

### 9.1 `ssairport` / `songshanairportgallery` — venue-identity verdict: **data error, same physical venue**

Checked both IDs' full `museums_master.json` records:

| Field | `ssairport` | `songshanairportgallery` |
|---|---|---|
| `lat`/`lng` | 25.0675657 / 121.5526993 | 25.0675657 / 121.5526993 (identical to 7 decimal places) |
| address (zh) | 台北市松山區敦化北路340之9號 | 台北市松山區敦化北路340-9號（臺北松山機場出境大廳內） |
| name (en) | "Taipei Songshan Airport (International Terminal, Departure Hall 2F)" | "Taipei Songshan Airport Culture Gallery" |
| `url` | (empty) | https://www.tsa.gov.tw |
| `hours` | (empty, all languages) | filled in all 3 languages |

Coordinates matching to 7 decimal places is not something that happens by independent data entry from two different sources — this is the same single point, used twice. The addresses are the same street number written two different ways ("340之9號" vs "340-9號"), both explicitly describing the departure-hall/international-terminal gallery space. `songshanairportgallery` is the more complete, named record (official `tsa.gov.tw` URL, filled hours); `ssairport` reads as an earlier, sparser duplicate master record for the exact same space.

Checked `tsa.gov.tw` directly (WebFetch): the airport's own homepage does not separately name or distinguish a "文化藝廊"/Culture Gallery from a departure-hall-2F space — it doesn't describe any exhibition space in enough detail to either confirm or rule out a second, physically distinct gallery. This is not fully airport-official-source-confirmed, but the internal coordinate/address match is already conclusive on its own: this is one venue-master duplicate, not two distinct physical spaces.

**Downstream effect**: because the venue-master records are duplicated, the one real exhibition («療癒停靠站 / Healing Stopover», confirmed same show per §8) is *correctly* recorded twice as a result — once under each duplicate venue ID (`manual[69]` under `ssairport`, `manual[126]` under `songshanairportgallery`). Fixing the exhibition duplicate without first resolving which venue-master ID is canonical would be fixing a symptom, not the cause.

**Flagged for the owner, not performed here**: this needs a real fix at the venue-master level (retire one of `ssairport`/`songshanairportgallery` as the canonical id and re-point its exhibition(s) to the other), which is a `museums_master.json` edit outside this task's read-only exhibition-inventory scope and outside what this round was authorized to do. No merge, no edit, made to either file.

### 9.2 `grassland` / `openwide` — tour-stop verdict: **confirmed DISTINCT, two genuine fringe-festival tour stops**

Checked both IDs' `museums_master.json` records: `grassland` (雜草町/Grassland) is at No. 52, Sec. 3, Yanping N. Rd., Datong Dist., **Taipei**; `openwide` (掀牆/Open Wide) is at 2F, No. 55, Zhongxing N. St., Sanchong Dist., **New Taipei** — different streets, different districts, different cities, each with its own distinct Instagram/Facebook account. These are two real, independently-operated alternative art/performance spaces, not a venue-master duplicate.

Checked the shared `opentix.life/event/2069611694253621249` link live (WebFetch): the program has since been taken down from sale ("本節目已下架"), but the page still identifies it as part of the **2026 Taipei Fringe Festival (2026臺北藝穗節)**, produced by 劉凱榛 (who is also the first-listed artist on both records). Fringe-festival productions routinely run multiple dates across several independently-run host venues under one umbrella festival listing/ticketing event — exactly the pattern here: the same open-rehearsal/pre-show-talk event for one production, 14 days apart, at two different real fringe-festival host venues.

**Verdict: confirmed distinct, not a duplicate.** No merge needed; both records are correctly kept separate. This closes the item `grassland`/`openwide` was carried as "inconclusive" in §8 — it should now be read as resolved-distinct, not merely unresolved.

### 9.3 Updated distinct-count effect

§8's count (645) already counted `grassland`/`openwide` as non-reducing (inconclusive, contributing 0). Since §9.2 confirms it as distinct, this round contributes **no additional reduction**: the figure stays **645**. §9.1's `ssairport`/`songshanairportgallery` finding does not change this count either — it was already counted as 1 reduction in §8, and §9.1 only adds the root-cause explanation (a venue-master duplicate) without changing the exhibition-level count itself.

No automatic merges, no quarantine actions, no writes to `manual_exhibitions.json`/`archive.json`/`museums_master.json`, no `bootstrap()` call, no real identity mint. Both items were investigation-and-report only, per the owner's explicit scope.
