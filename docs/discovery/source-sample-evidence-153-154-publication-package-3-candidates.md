# #153/#154 publication package 3 — candidate identification only, review-only, no release (2026-12-07)

Per ChatGPT's `issuecomment-7480353605`: "separately prepare third-batch public-source exhibition candidates in review-only documentation; no release." This document identifies candidates only. It does not build a release branch, does not write to `manual_exhibitions.json`/`archive.json`, and does not re-verify any candidate's content live — that re-verification (the same bar packages 1 and 2 used: live source re-fetch, venue/country mismatch check, dedup) is explicitly left for whoever actually builds package 3, not performed here.

## Method

Packages 1 (`release/153-154-batch1-draft`, merged as PR #160) and 2 (`release/153-154-batch2-draft`, merged as PR #161) already shipped 30 of the 40 candidates that Batches 1–5 of the original #153/#154 stratified sampling effort accepted (per `docs/ai-handoff/CURRENT.md`'s own batch history). Rather than re-running the entire 209-venue stratified sampling effort from scratch, this pass asks a narrower, read-only question: **which of the already-accepted 40 candidates from `docs/discovery/source-sample-evidence-153-normalized-batch1.md` and `-normalized-batch2.md` are not yet present in the current `manual_exhibitions.json`** — i.e. already researched and accepted, but never actually included in a release package.

Extracted every fenced ` ```json ` record block from both normalized-batch files (40 total, matching the expected count exactly), and diffed each record's `(museum, title_zh)` against the current `manual_exhibitions.json` on this branch (post-merge with `origin/main`, 188 rows, already including both packages 1 and 2). 28 of 40 are already present (released). **12 are not present** — but 5 of those 12 are not genuine open candidates, on inspection against `docs/ai-handoff/CURRENT.md`'s own later dispositions (follow-ups 11–12), rather than taken at face value from the normalized-batch files alone:

| Candidate | Why excluded from the list below |
|---|---|
| `huashan` — San-X Universe Happiness to You | Corrected Accepted → **Rejected** (follow-up 11): a licensed-character retail pop-up, not an art exhibition |
| `huashan` — 膽大黨/DAN DA DAN Animation Works展 | Corrected Accepted → **Rejected** (follow-up 11): licensed commercial anime-merchandise exhibition |
| `huashan` — 《與幾米頭碰頭》全境式沉浸互動展 | Corrected Accepted → **Flagged** (follow-up 11): genuinely ambiguous commercial-brand/original-artist question, awaiting the owner's own call |
| `yiriarts` — Menilik Pernik：雙個展 | Reclassified Accepted → **Flagged** (follow-up 12): the exhibition's own source page names the venue as "YIRI Jakarta," not the Taipei address `yiriarts` represents in `museums_master.json` — may be outside Taiwan Art Now's Taiwan-only scope entirely |
| `ntm` — 風落之地．眾聲成光——天主教來臺四百年特展 (combined title) | **Stale, already superseded within the project's own files** — follow-up 18 split this into two separate rows (風落之地 / 眾聲成光), and both split rows are confirmed already present in the current `manual_exhibitions.json` (released via package 2). The normalized-batch2.md file itself was never updated to remove the old combined-title block after the split; this is a leftover document artifact, not an unreleased candidate. |

**7 candidates remain — genuinely accepted, never flagged or rejected, and not yet in any release package:**

All 7 turn out to live in the same source file, `normalized-batch1.md` — none in `normalized-batch2.md` (re-verified by index after an initial mis-citation caught during drafting):

| # | Museum | Title (zh) | Source doc | Known caveat |
|---|---|---|---|---|
| 1 | `galeriepierre` | 《極境．向光》吳春山極地攝影愛心義賣展 | normalized-batch1 #2 | Instagram source returned HTTP 429 on every re-fetch attempt during the original batch; content is thin, no individual-post permalink found; "polar region" location in the title is not further specified — a prior pass explicitly removed an invented "(Antarctic/Arctic)" claim that wasn't actually in the source |
| 2 | `xinbangallery` | 凝視日常— 王慶成、簡川特雙個展 | normalized-batch1 #4 | Facebook bio-only source, no dedicated per-item permalink |
| 3 | `nhclac` | 星空–天目熒星品牌創作展 | normalized-batch1 #5 | — |
| 4 | `moca` | 2026關渡國際動畫節X台北當代藝術館─藝術串聯計劃 | normalized-batch1 #8 | Fallback (venue-homepage, not per-item) link only |
| 5 | `pingtung` | 版同造化：陳國展特展 | normalized-batch1 #9 | — |
| 6 | `onestation` | 風動有時－周伸芳個展 | normalized-batch1 #10 | Facebook bio-only source, no dedicated per-item permalink |
| 7 | `ocac` | Do you know how good it feels? | normalized-batch1 #12 | `artists: []` — the competition-format organizer had not disclosed the winning artist's name as of the original check; CURRENT.md's own consolidated open-items list (item 14) already flags this as needing "a follow-up visit after the Dec 6 opening" — that visit has not happened in this pass |

**Note**: `moca`'s *other* candidate, "成為志工的現場" (normalized-batch2 #5, the one caught by the `scraper.py` `NOISE_TITLE_KEYWORDS` false positive and fixed in PR #162), is confirmed **already present** in the current `manual_exhibitions.json` (`dates: "2026.11.28 – 2026.12.31"`) — released via package 2, not an 8th candidate.

## Explicitly not performed by this document

No live re-fetch/re-verification of any of the 7 candidates above (their content is exactly as last recorded in the normalized-batch files, including the known caveats listed). No dedup check beyond the one `(museum, title_zh)` join described above (no check against `<museum_id>_manual.json` files, unlike packages 1/2's own fuller dedup pass). No release branch created. No write to `manual_exhibitions.json`/`archive.json`/`museums_master.json`. No `#146`/`#157` change. No paid API call. This is candidate identification only — building an actual package 3 would still require the same live re-verification bar packages 1 and 2 used before any of these 7 could be staged for release, in particular resolving `ocac`'s undisclosed-artist gap and re-checking `galeriepierre`'s access status.
