# Bounded investigation: separating duplicate winner-selection from output ordering in `_dedup_exhibitions` (2026-12-07)

Per the owner's `issuecomment-7483914001` on PR #164: "Owner approved bounded technical investigation, NOT the nhclac/0 URL shift. ... evaluate separating official-source duplicate winner selection from output ordering in `_dedup_exhibitions`. Compare current main baseline against proposed logic both without and with package 3, across all available manual/archive/live-cache fixtures ... Require zero changes to existing ordinal URL→exhibition mappings and stable keys, unchanged dedup winners and no lost/extra rows except intended additions; include nhclac regression and official-source duplicate tests. ... If a small general fix cannot meet these conditions, stop and report; propose releasing moca/pingtung separately without nhclac, no merge."

Branch: `research/dedup-winner-vs-ordering-separation`, created from `origin/main` at `9eb1b90` (unchanged main HEAD since the prior round — confirmed via fresh `git fetch`). **This branch does not modify `scraper.py` or any JSON data file.** The investigation lives entirely in `scripts/investigate_dedup_ordering_separation.py`, a read-only script that imports the real, unmodified `scraper._dedup_exhibitions` and compares it against a proposed alternative implemented inside the script itself. **No merge, no production write, no identity activation, no `#146`/`#157` change, no paid API call.**

## Bottom line

**A concrete candidate fix exists and passes every behavioral test run against it — zero regressions on any available fixture, unchanged dedup winners, nhclac's shift avoided.** But implementing it for real requires the production pipeline to start persisting a "last-published-order" snapshot between runs, which `_dedup_exhibitions`/`_do_scrape_all` does not currently have (today it is a fully stateless, from-scratch recompute on every call). That is a new piece of infrastructure, not a small, self-contained code change — it needs its own bootstrap step, staleness/corruption handling, and sync discipline, and it conceptually overlaps with ground the project has deliberately deferred to the (currently paused, `WRITER_RETIRED`) stable-identity-registry effort rather than patched ad hoc inside `_dedup_exhibitions`.

**Per the owner's own pre-authorized fallback: this investigation recommends releasing `moca`/`pingtung` from package 3 now, holding `nhclac` back, pending a separate, explicitly-scoped decision on whether to build the persisted-baseline mechanism.** No merge is performed by this investigation itself either way.

## The mechanism, precisely

`scraper._dedup_exhibitions` (scraper.py:2383) does two things with one sort key:
```python
items_sorted = sorted(items, key=lambda x: 1 if "artemperor" in x.get("link", "") else 0)
```
1. **Winner selection**: when two rows are judged duplicates of the *same* real exhibition (exact title+date match, or overlapping dates + similar title — the existing logic just below this sort), the first-encountered one in `items_sorted` survives. Putting official sources first means an official-source row wins over an `artemperor.tw`-sourced duplicate of the same exhibition.
2. **Output ordering**: `result.extend(keep)` emits survivors in `items_sorted` order, which becomes each museum's `/exhibition/<museum>/<idx>` ordinal sequence — for *every* row, not just rows that were actually in a duplicate conflict.

These are conflated: rows that are **not** duplicates of each other (different real exhibitions, same museum) still get resorted by source, because the sort key does not know or care whether a resort is actually needed to resolve a conflict.

## This is not unique to nhclac — it already happened twice, silently, on current `origin/main`

Scanned all 30 museums with ≥2 rows in `manual_exhibitions.json` on current `main` (188 rows) for cases where `_dedup_exhibitions`'s resort produces an order different from plain file order:

| Museum | File-order-first row | Resorted-first (= currently published idx0) |
|---|---|---|
| `99dac` | row 65, `artemperor.tw`-linked, "2026陶瓷雙人展－林振龍、黃玉英" | row 159, official-linked, "2026王忠龍創作個展" |
| `ntuamuseum` | row 141, `artemperor.tw`-linked, "【2026第九屆「古漕新韻」...】" | row 161, official-linked, "博物館即劇場 - 全場入戲" |

**Verified directly against the live, deployed site** (`https://taiwan-art-now.onrender.com`, read-only `WebFetch`, no auth):
- `GET /exhibition/99dac/0` → "2026王忠龍創作個展" (the official-source, later-in-file row) — confirms published idx0 is the *resorted* order, not file order.
- `GET /exhibition/ntuamuseum/0` → "博物館即劇場 - 全場入戲" (same pattern) — confirms the same.
- `GET /exhibition/nhclac/0` (before package 3) → "【（住）在山裡看山】林瑋詩個展" — confirms today's single-row baseline.
- `GET /exhibition/nhclac/1` (before package 3) → HTTP 404 — confirms nhclac currently has exactly one published row.

**This directly validates the owner's own caveat, "do not assume input order equals current published order."** It is false for 2 of the 30 multi-row museums today, and in both cases the *already-published, already-accepted* idx0 is the resorted (official-first) order, not file order. Any fix that simply reverts to "preserve file order for non-duplicate rows" would itself regress `99dac` and `ntuamuseum`'s currently-published idx0 — failing the "zero changes to existing mappings" requirement in the opposite direction.

## Candidate fix tested: baseline-preserving separation

Implemented in `scripts/investigate_dedup_ordering_separation.py` as `proposed_dedup(baseline_exhibitions, full_exhibitions)`:
- **Winner selection**: unchanged — run the real `scraper._dedup_exhibitions` on the full (baseline + new) row set to determine which rows survive duplicate resolution; official source still wins a genuine duplicate exactly as today.
- **Output ordering**: for each museum, re-emit the rows that already existed in `baseline_exhibitions` in **their existing published order** (i.e. whatever `scraper._dedup_exhibitions` produces when run on the baseline alone — not re-bucketed against the new rows), then append any genuinely new, surviving rows at the **end** of that museum's list, in their own relative file order.

This requires an explicit `baseline_exhibitions` argument — "what was already published before this call's new rows" — which the investigation script supplies from `origin/main`'s pre-package-3 state. **Production `_dedup_exhibitions` has no equivalent input today; see "What a real fix would require" below.**

### Test results (`py -I -X utf8 scripts/investigate_dedup_ordering_separation.py`)

| # | Test | Fixture | Result |
|---|---|---|---|
| 1 | Proposed == current with zero new rows | `manual_exhibitions.json`, 188 rows (origin/main) | **PASS** — 0 regressions, confirms the refactor itself is behavior-preserving on the status quo |
| 2 | Current algorithm, baseline → +package 3 | 188 → 191 rows | Current algorithm regresses **1** already-published slot: `nhclac/0` flips from `林瑋詩個展` (artemperor) to the new `星空–天目熒星品牌創作展` (official) |
| 3 | Proposed algorithm, baseline → +package 3 | 188 → 191 rows | **PASS** — 0 regressions to already-published slots; `nhclac/0` stays `林瑋詩個展`, the new row lands at `nhclac/1` instead |
| 4 | Row-set identity, current vs proposed, with package 3 | 191 rows | **PASS** — identical 191-row survivor set, no lost/extra rows |
| 5 | `99dac`/`ntuamuseum` reproduced exactly (no new rows touching them) | 188 rows | **PASS** for both — proposed order is byte-identical to current published order |
| 6 | Proposed == current on `archive.json` alone (not idx-live in production; stress corpus) | 467 rows | **PASS** — 0 regressions, no crash |
| 7 | Proposed == current on synthetic manual+archive combined corpus (never actually combined in production) | 655 rows | **PASS** — 0 regressions, no crash |
| 8 | Synthetic official-source duplicate (constructed; no real duplicate pair exists in the current corpus — `check_duplicates.py` reports zero) | 2 synthetic rows, same museum/title/dates, one `artemperor.tw` link, one official link | **PASS** — both current and proposed correctly keep the official-sourced row as the sole survivor; winner-selection is unchanged |

**Coverage note on "live-cache" fixtures**: the only live data actually exercised is the four read-only `WebFetch` checks against `taiwan-art-now.onrender.com` listed above, used to establish ground truth for what idx0 currently resolves to for `99dac`, `ntuamuseum`, and `nhclac`. No broader live crawl of all 158+ museum pages was performed (out of scope/unnecessary for this bounded check — the full 188-row ordinal map is already derivable exactly from `manual_exhibitions.json` via the real, unmodified pipeline function, which is what Tests 1–7 use). **Archive.json coverage note**: `archive.json` is not fed into idx computation in production at all (`_do_scrape_all` only calls `_load_all_manual()`); it is used here only as a larger, independently-sourced stress corpus to check the proposed function doesn't crash or behave inconsistently on unfamiliar data, not as a claim about production behavior.

## What a real fix would require — why this is not "small"

The proposed function's `baseline_exhibitions` argument is exactly "what was already published before this change." In this investigation, that was trivially available because I could diff two known git refs (`origin/main` vs the `package3` branch). In the real, deployed pipeline, `_do_scrape_all()` is a stateless function: every cache refresh calls `_load_all_manual()` fresh from the current `manual_exhibitions.json` and resorts from scratch — there is no persisted record anywhere of "what order was last actually published" for `_dedup_exhibitions` to diff against.

Making the proposed fix real would require introducing exactly such a persisted artifact — e.g. a new, git-tracked snapshot file (analogous in spirit to `archive.json` or `dedup_log.txt`'s existing patterns) written by `_dedup_exhibitions` after each run and read back as `baseline_exhibitions` on the next run. That is a legitimate design direction, but it is a new piece of infrastructure, not a self-contained change to one function's sort key, and it carries its own real questions this investigation did not resolve and should not resolve unilaterally:

- **Bootstrap**: the first run after deploying this fix has no snapshot yet. Seeding it from "whatever is live right now" is itself a one-time, consequential action — effectively freezing today's published order as the new ground truth — which arguably deserves the same kind of explicit owner sign-off this whole project already requires before any identity-registry activation, not a silent side effect of a content PR.
- **Staleness/corruption**: if the snapshot is ever missing, stale, or out of sync with the real file (e.g. a fresh deploy without it, or a manual edit to `manual_exhibitions.json` outside the normal pipeline), the mechanism silently falls back to no-baseline behavior — i.e. today's resort-by-source — which means the exact shift being avoided now could simply resurface later, deferred rather than eliminated, unless this is also handled deliberately.
- **Scope creep risk**: this is conceptually the same kind of problem the stable-identity-registry effort already exists to solve, more rigorously (with explicit `schema_version`, a content hash, and `WRITER_RETIRED` gating) — building a second, lighter-weight, parallel position-pinning mechanism inside `_dedup_exhibitions` risks fragmenting that effort rather than complementing it, and `tests/test_ordinal_url_identity_risk.py`'s own docstring already takes the position that this general class of ordinal-addressing risk is deferred to that cutover, "not a bug to fix here."

None of this was built. **No snapshot file was added, no `scraper.py` change was made, no museum-ID or `added_at`-based special-casing was introduced** (both would have been the only ways to distinguish nhclac's about-to-happen shift from `99dac`/`ntuamuseum`'s already-accepted past shift without the baseline-snapshot mechanism, and both were explicitly ruled out by the owner's instruction against hardcoded museum exceptions and inferred historical aliases).

## Recommendation

Per the owner's own pre-authorized fallback: **release `moca` and `pingtung` from package 3 now** (both already independently verified against live official sources, both land at new, non-conflicting ordinal slots with zero regression under the *current, unmodified* algorithm — see the original package-3 evidence doc). **Hold `nhclac` back** until the owner/ChatGPT decides whether to invest in the persisted-baseline mechanism described above as its own, separately-scoped and separately-approved piece of work — not as a quick patch bundled into this content PR.

This investigation branch (`research/dedup-winner-vs-ordering-separation`) is evidence-only; it does not touch PR #164's own branch or data. PR #164 remains exactly as last reported, still Draft, head `878fc87`, 9/9 CI green.

## Explicitly not performed

No `scraper.py` change. No `manual_exhibitions.json`/`archive.json` change. No new persisted snapshot/cache file. No museum-ID hardcoding. No `added_at` backfill or inference. No merge of this or any branch. No production write, deploy, or identity-registry activation. No `#146`/`#157` change. No paid API call.
