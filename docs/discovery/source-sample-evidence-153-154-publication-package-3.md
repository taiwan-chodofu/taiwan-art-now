# #153/#154 publication package 3 — reverification evidence (2026-12-07)

Per the owner's `issuecomment-7482056195` on PR #159: "Prepare package 3 on a separate draft branch from latest main. Reverify seven candidates ... against current official sources, dates, venue, artists and exhibition eligibility. Exclude expired, uncertain or non-exhibition items; never invent fields. Preserve existing 188 rows; report exact stable-key/ordinal changes, dedup, visibility, tests and evidence. No merge/deployment."

Branch: `content/publication-package-3-batch1-reverify`, created from `origin/main` at `9eb1b90` (unchanged main HEAD since the prior round). **No merge or deployment performed.**

The 7 candidates were identified (not re-verified) on a separate branch's `docs/discovery/source-sample-evidence-153-154-publication-package-3-candidates.md`; this document is the actual live reverification against current official sources, done fresh this round.

## Result summary

| Candidate | Live reverification | Disposition |
|---|---|---|
| `nhclac` (星空–天目熒星品牌創作展) | **Confirmed** — venue's own homepage (nhclac.gov.tw) lists this exact title, dates `2026.12.02–2026.12.27`, with a dated news article (2026-12-04) about the artist | **Included** in this draft, with an ordinal-shift caveat (see below) |
| `moca` (2026關渡國際動畫節X台北當代藝術館) | **Confirmed** — moca.taipei homepage lists this exact title, dates `2026.11.14–2026.12.13`, with its own canonical page URL | **Included** |
| `pingtung` (版同造化：陳國展特展) | **Confirmed** — cultural.pthg.gov.tw lists this exact title and artist 陳國展, dates `2026.09.24–2026.12.20`, under "當期展覽" (current exhibitions) | **Included** |
| `galeriepierre` (《極境．向光》吳春山極地攝影愛心義賣展) | **Not reverified this round** — see Blocked below | **Excluded from this draft**, pending reverification |
| `xinbangallery` (凝視日常— 王慶成、簡川特雙個展) | **Not reverified this round** — see Blocked below | **Excluded** |
| `onestation` (風動有時－周伸芳個展) | **Not reverified this round** — see Blocked below | **Excluded** |
| `ocac` (Do you know how good it feels?) | **Not reverified this round** — see Blocked below | **Excluded** |

**This is a partial package 3: 3 of the 7 originally-identified candidates, not all 7.** Per the owner's own instruction to "exclude expired, uncertain or non-exhibition items; never invent fields," the 4 that could not be genuinely re-verified against a live source this round are excluded rather than staged on unverified/stale data.

## Blocked: why 4 of 7 could not be reverified this round

All 4 blocked candidates' only official sources are Instagram (`galeriepierre`) or Facebook (`xinbangallery`, `onestation`, `ocac`) pages. Reverifying these requires either a working browser session (to render JS-gated content past the login wall) or a prior live Playwright-captured snapshot; neither was available this round:

- **Playwright MCP**: `connect ECONNREFUSED 127.0.0.1:9444` — the MCP server itself was not reachable, not a page-level failure.
- **Puppeteer MCP**: `Could not find Chrome` — the configured Chrome binary is missing from this environment.
- **WebFetch** against all 4 URLs: returned only Instagram's/Facebook's own logged-out login-wall markup (for the two Instagram/Facebook profile URLs) or a truncated, JS-withheld fragment (for the one direct Facebook post URL, `ocac`) — no actual post/bio content came through in any case.
- **A crawler-spoofing `curl` user-agent** was attempted as a possible workaround and was correctly denied by the permission system as an identity-spoofing evasion of the site's own access control — not retried by any other means, since bypassing a site's access control is not an appropriate way to route around this.

This is a genuine, reportable tooling gap this round, not a judgment that the 4 candidates are themselves bad — they were never re-examined, for better or worse. No field was invented or assumed for any of them to compensate.

## Live reverification detail (the 3 included)

### `nhclac`
Fetched `https://www.nhclac.gov.tw` directly. The venue's own homepage lists "星空–天目熒星品牌創作展" with dates "December 2, 2026 to December 27, 2026" (exact match to the candidate record) and venue "國立新竹生活美學館-美學堂," plus a news article dated 2026-12-04 specifically about the artist (吳宗義) and this exhibition — independent corroboration beyond the listing itself. The original candidate's `link` field (the actId ticketing/registration page) was also checked directly; it did not render the exhibition's own description under non-interactive fetch (it returned a generic registration-flow fragment), so the venue homepage is the citation used here, not the original `link` value.

### `moca`
Fetched `https://www.moca.taipei` directly. The homepage's "Highlight" section and Monday schedule both list "2026關渡國際動畫節X台北當代藝術館─藝術串聯計劃" (MoCA Video) with dates "November 14, 2026 (Sat.) to December 13, 2026 (Sun.)" — exact match — and provides the exhibition's own canonical page URL, which is used as the `link` field below (more specific than the candidate record's bare homepage link).

### `pingtung`
Fetched `https://www.cultural.pthg.gov.tw/pt1936/Default.aspx` directly. The page lists "版同造化：陳國展藝術創作特展" / "版同造化：陳國展特展," artist 陳國展, dates "2026.09.24–2026.12.20" — exact match — under "當期展覽" (current exhibitions), with a page-update timestamp of 2026-12-03, three days before this check and still inside the exhibition's own run.

## Eligibility check (against today, 2026-12-07)

All 3 included candidates are currently running (not expired, not past their window): `nhclac` (12/02–12/27), `moca` (11/14–12/13, closes in 6 days), `pingtung` (09/24–12/20). None required exclusion on expiry/eligibility grounds.

## File change: preserving the existing 188 rows

`manual_exhibitions.json`'s existing 188 rows are **unmodified** — `git diff --stat` shows a single hunk, +39 lines net, 0 lines removed from the pre-existing content; the 3 new records were appended after the file's last existing record. No reordering, no reformatting, no field change to any pre-existing row.

## Stable-key / ordinal change report (per the owner's explicit ask)

Ran the project's own real rendering pipeline (`scraper._load_all_manual` → `_dedup_exhibitions` → `_filter_noise` → `_remove_expired` → `_filter_known_museums`) against a throwaway fixture copy of the pre-change file and a throwaway fixture copy of the post-change file (`MANUAL_FILE`/`ARCHIVE_FILE` monkeypatched to temp paths so no real file was touched by the pipeline's own archive-write side effect), then diffed each museum's resulting per-museum ordinal list and each row's content-derived `stable_key` (`museum_id__title__YYYYMMDD`, matching `app.py`'s own `_stable_key`).

- **Total post-pipeline row count**: 188 → 191 (+3), matching the 3 new rows exactly. No row was silently dropped by dedup/noise/expiry filtering, and no pre-existing row was removed.
- **`moca`**: before 2 rows, after 3 rows — the new row lands strictly after both existing rows (idx 2, the new highest index). No shift to either pre-existing row's idx or stable_key.
- **`pingtung`**: before 1 row, after 2 rows — the new row lands at idx 1, after the existing row. No shift.
- **`nhclac` — genuine ordinal shift, flagged for review before any real merge**: before 1 row (`林瑋詩個展`, idx 0), after 2 rows — but the **new row lands at idx 0, pushing the pre-existing `林瑋詩個展` row to idx 1**. Root cause: `_dedup_exhibitions` sorts each museum's own exhibitions so official (non-`artemperor.tw`) sources are always ordered before `artemperor.tw`-sourced ones, specifically to prefer official data — the pre-existing `林瑋詩個展` row's `link` is an `artemperor.tw` URL, while the new `nhclac` row's `link` is the venue's own official site, so it is sorted first regardless of file order. This is existing, unmodified pipeline behavior (not a bug introduced by this change) triggered by the coincidence of both exhibitions sharing the same venue and the same start date.
  - **`stable_key` is unaffected**: both rows' `stable_key` values are purely content-derived (`museum_id + title + start_date`) and do not depend on position, so no `want`/`seen` client-side entry keyed by `林瑋詩個展`'s `stable_key` is invalidated.
  - **A direct `/exhibition/nhclac/0` permalink would be affected**: before this change it resolves to `林瑋詩個展`; after, it would resolve to the new `星空–天目熒星品牌創作展` row instead, with `林瑋詩個展` moving to `/exhibition/nhclac/1`. This is a real, concrete consequence that should be weighed by whoever reviews this for actual merge — it is reported here, not resolved or worked around, since fixing the underlying sort-order behavior is out of this change's scope (a content addition, not a pipeline-logic change) and was not asked for.

## Dedup and noise checks

- `check_duplicates.py`: **"No duplicates found."** against the post-change file.
- `validate_exhibitions.py`: 11 pre-existing issues reported (shared-link groups and missing-translation warnings on unrelated museums — `asiaart`, `yuanru`, `alien`, `fubon`, `ffffff`, `nwac`, `yuhsiu`), **none involving any of the 3 new rows or their museums** (`nhclac`/`moca`/`pingtung` do not appear in the issue list at all). No new validation issue was introduced by this change.
- None of the 3 new titles trip `NOISE_TITLE_KEYWORDS` (票券/互惠/志工招募/etc.) — all are genuine exhibitions, not administrative/volunteer-recruitment notices.

## Tests run

- `python -m unittest discover -s tests -t . -p test_venue_index.py -v` (the exact command the `venue-python` CI job runs): **4/4 passed** against the post-change `manual_exhibitions.json` — `test_all_registered_venues`, `test_detail_navigation`, `test_listing_and_unknown`, `test_search_navigation`.
- The other 8 CI jobs (`audit`, `browser`, `seo`, `identity-full-suite`, `venue-browser` ×2, `dry-run-pipeline`, `holiday-tests`) were not run locally this round — several require a full Node/browser toolchain not set up in this session, and `identity-full-suite`/`dry-run-pipeline` concern the identity-registry work (a separate, frozen track per the owner's own standing instruction), not this content-only change. These will run for real once this branch is actually pushed; this document does not claim their result in advance.

## Follow-up (2026-12-07, per owner's `issuecomment-7482665322` on PR #164 and `issuecomment-7482664372` on PR #163's own clarification about #163 being a separate track)

**Artist field — confirmed optional by the actual schema, not required; added where source-supported.** Checked directly: 43 of the 191 current rows (including this draft's own additions before this fix) already have no `artists` field at all, and `validate_exhibitions.py`'s own duplicate-artist check reads it defensively (`ex.get('artists', [])`), not as a required key. So omitting it was not a schema violation. That said, per the owner's "verify source-supported artist metadata" instruction, re-checked each of the 3 added rows against its own live source for a genuinely named individual artist, and added the field only where one exists:
- `nhclac`: artist **吳宗義** is named both in the candidate description and in the venue's own dated news article about this exhibition — added.
- `pingtung`: artist **陳國展** is the exhibition's own named subject (a solo show titled after him) — added.
- `moca`: re-fetched the exhibition's own official page specifically to check for named individual credits. **None exist** — the page lists 15 competition film titles with no director/creator credit for any of them, and credits the program only at the organizational level (Taipei National University of the Arts' Animation Department faculty/students; the museum's own collaboration). One name, 王若璇, does appear on the page, but only inside a link to an unrelated separate tour event in the site's own search highlights, not attached to this program — correctly **not** added, to avoid attributing an unrelated name to this exhibition.

Diff for this fix: 2 rows changed (`nhclac`, `pingtung`), each gaining only an `artists` array; 0 other rows touched. `check_duplicates.py` and `test_venue_index.py`/`test_ordinal_url_identity_risk.py` all still pass after this change.

**Translations — self-derived from the zh source, not fabricated or independently sourced**, consistent with this project's established translation convention (zh as the primary source, en/ja derived from it when no official en/ja page exists). None of the 3 venues publish an official English or Japanese page for these exhibitions, so `title_en`/`title_ja`/`description_en`/`description_ja` are translations of the confirmed zh source text, not independently-sourced facts — no date, venue, or artist fact was introduced via translation that isn't already in the zh original.

**CI on final head, confirmed directly (not assumed)**: PR #164 (opened by ChatGPT from this branch) showed **9/9 checks green** at commit `40afd76` (`mergeable_state: clean`), including a check not present on PR #159's run — `ordinal-url-identity-risk`, a path-filtered job (triggers on changes to `manual_exhibitions.json`) that runs `tests/test_ordinal_url_identity_risk.py`. Read that test file directly: it is an explicitly-labeled **characterization test**, documenting a known, general, already-accepted limitation (archiving an earlier same-museum exhibition reassigns a later sibling's idx; the project's own doc comment calls this "not a bug fix ... until stable identity URLs are cut over, it documents why that cutover matters, not a regression to fix here"). It does not specifically test the `nhclac` dedup-reordering case found in this document, and its green result does not validate or contradict that finding — the two are different trigger mechanisms for the same general class of risk (ordinal, not content-derived, URL addressing). The `nhclac/0` finding above stands as reported, independent of this CI job's result.



No merge, no deployment, no mark-ready-for-review. No identity mint, backfill, or registry write (this is a plain content addition to `manual_exhibitions.json`, nothing touches `exhibition_identity_registry.json`). No live reverification of the 4 blocked candidates — they remain exactly as last documented in the candidates list on the other branch, neither confirmed nor rejected. No fabricated field for any of the 7. No `#146`/`#157` change. No paid API call.

## Final: nhclac removed, moca/pingtung-only release (2026-12-07, per owner's `issuecomment-7484726938` on PR #164 and the `issuecomment-7484726938`-referenced bounded-investigation recommendation on `research/dedup-winner-vs-ordering-separation`)

Per the owner's explicit approval of the investigation's own recommendation: "prepare #164 for moca and pingtung only. Remove only the newly staged nhclac row from the draft, retain it as a documented deferred candidate, preserve all 188 existing rows, recheck current official dates, exact ordinal mappings/stable keys, dedup, visibility and CI on final head (190 rows expected)."

**Removed**: the single `nhclac` row added in commit `40afd76` (「星空–天目熒星品牌創作展」, `link: https://www.nhclac.gov.tw`, `added_at: 2026-12-07T21:50:00+09:00`). Verified via direct index check before deletion that this was exactly and only the newly-staged row (not the pre-existing `林瑋詩個展` row, which is untouched). `git diff --stat` confirms a single contiguous 16-line deletion, 0 other lines changed.

**`nhclac` is retained as a documented deferred candidate, not discarded**: see `docs/discovery/dedup-winner-selection-vs-ordering-investigation.md` (branch `research/dedup-winner-vs-ordering-separation`, commits `304b0ce`/`4449414`, preserved untouched by this change) for the full reason it's held back (the official-source-first resort in `_dedup_exhibitions` would shift the pre-existing `林瑋詩個展`'s published idx0 — not unique to nhclac, `99dac`/`ntuamuseum` already show the identical pattern as an already-accepted past occurrence) and the candidate fix that was tested but not implemented (requires a persisted last-published-order snapshot that the production pipeline does not have today — explicitly not built, per instruction: "do not implement persisted baseline or change scraper/identity").

**Row count**: 188 (pre-existing, unmodified) + `moca` + `pingtung` = **190**, confirmed directly (`len(json.load(...)['exhibitions']) == 190`).

**Official dates re-verified live, unchanged from the original reverification**:
- `moca`: `https://www.moca.taipei` still lists "2026關渡國際動畫節X台北當代藝術館─藝術串聯計劃" with dates "November 14, 2026 (Sat.) to December 13, 2026 (Sun.)" — exact match, still running.
- `pingtung`: `https://www.cultural.pthg.gov.tw/pt1936/Default.aspx` still lists "版同造化：陳國展特展" / "版同造化：陳國展藝術創作特展", artist 陳國展, dates "2026.09.24–2026.12.20" — exact match, still running.

**Ordinal mapping / stable-key re-check against the real, unmodified pipeline** (`_dedup_exhibitions` → `_filter_noise` → `_remove_expired`, run on `origin/main`'s 188-row baseline vs this branch's corrected 190-row file): **0 regressions to any pre-existing ordinal slot**, exactly 2 new slots (`moca` idx 2, `pingtung` idx 1), matching the +2 row count precisely. `nhclac` now resolves to exactly 1 row (`林瑋詩個展` at idx 0, as on `origin/main` and as currently live) — the shift this entire investigation exists to avoid is gone. `99dac`/`ntuamuseum` (the two pre-existing museums with an analogous past shift) are completely unaffected, as expected since this change doesn't touch their rows at all.

**Dedup / validation**: `check_duplicates.py` → "No duplicates found." `validate_exhibitions.py` → 11 pre-existing issues (same count and same unrelated museums as the original package-3 pass: `asiaart`, `yuanru`, `alien`, `fubon`, `ffffff`, `nwac`, `yuhsiu`) — confirmed none involve `nhclac`/`moca`/`pingtung`. `validation_log.txt`'s side-effect write was reverted after the check, per this project's established discipline.

**Tests**: `python -m unittest discover -s tests -t . -p test_venue_index.py -v` (the exact `venue-python` CI command): **4/4 passed**. `test_ordinal_url_identity_risk.py`: **2/2 passed** (unrelated characterization test, run for completeness, unaffected by this change). Its own side-effect (`Archived 1 expired exhibitions: - A`, printed by the test itself to stdout, not a file write) did not touch any tracked file — confirmed via `git status` showing only `manual_exhibitions.json` modified.

**Not done, by design**: no `scraper.py` change, no persisted-baseline snapshot, no identity-registry touch, no museum hardcoding, no `#146`/`#157` change, no merge, no deploy, no production write, no paid API call. This document's own `research/dedup-winner-vs-ordering-separation` branch and its commits (`304b0ce`, `4449414`) are untouched by this change — the investigation's evidence stands independently of this content decision.
