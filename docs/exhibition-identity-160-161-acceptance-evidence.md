# Read-only/synthetic acceptance evidence — #160's two ordinal shifts, #161's no-regression case (2026-12-07)

Companion to exhibition-identity-production-acceptance-plan.md Gate C ("no historical ordinal redirects without evidence"). This records what actually happened to production's `/exhibition/<museum>/<idx>` URLs when #160 and #161 merged, using only existing functions (`scraper._dedup_exhibitions`/`_filter_noise`/`_remove_expired`/`_filter_known_museums`, `app._stable_key`) against throwaway fixture copies of real commit states. No scratch feature added, no write performed, no identity system touched.

## Method

For each commit pair, ran the real rendering pipeline (`_load_all_manual` → dedup-by-title replace → `_dedup_exhibitions` → `_filter_noise` → `_remove_expired` → `_filter_known_museums`) against a fixture copy of `manual_exhibitions.json` at the two commits, then recorded each exhibition's per-museum render position (`idx`, which is what `/exhibition/<museum>/<idx>` addresses) and its `app._stable_key(museum, exhibition)` value.

## #160 (`de1afa2`, parent vs. commit) — two real ordinal shifts, confirmed and explained

| museum | title | idx before | idx after | stable_key before | stable_key after |
|---|---|---|---|---|---|
| `99dac` | 2026陶瓷雙人展－林振龍、黃玉英 | 0 | **1** | `99dac__2026陶瓷雙人展－林振龍、黃玉英__20261114` | `99dac__2026陶瓷雙人展－林振龍、黃玉英__20261114` |
| `ntuamuseum` | 【2026第九屆「古漕新韻」海峽兩岸青年文化藝術匯】 | 0 | **1** | `ntuamuseum__【2026第九屆「古漕新韻」海峽兩岸青年文化藝術匯】__20261130` | `ntuamuseum__【2026第九屆「古漕新韻」海峽兩岸青年文化藝術匯】__20261130` |

**Root cause, confirmed by reading `scraper._dedup_exhibitions` (not inferred)**: its per-museum grouping runs `sorted(items, key=lambda x: 1 if "artemperor" in x.get("link","") else 0)` — a stable sort that places non-artemperor.tw (officially-sourced) entries before artemperor.tw-sourced ones, regardless of original JSON order or exhibition dates. Both `99dac` and `ntuamuseum` previously had exactly one artemperor.tw-sourced exhibition rendering at idx 0. #160 added one new, officially-sourced exhibition for each of those same two museums. The sort places each new entry first, pushing the pre-existing entry from idx 0 to idx 1.

**What this means and doesn't mean**: a bookmark or shared link to the old `/exhibition/99dac/0` or `/exhibition/ntuamuseum/0` now serves the newly-added exhibition instead of the one that used to be there — exactly the class of risk `tests/test_ordinal_url_identity_risk.py` already covers generically (archiving causes the same reassignment). `app._stable_key`'s value for each affected exhibition is unchanged across the shift, confirming — as the existing design doc already asserts and this now gives concrete evidence for — that stable_key is already ordinal-independent by construction, i.e. anything keyed by stable_key (not by raw idx) is unaffected by this class of shift.

**Correction (2026-12-07, ChatGPT review of `issuecomment-7477806573`)**: an earlier version of this paragraph additionally asserted "No wrong content was served to any live request at the time of the shift; no user data was lost." That claim is **not supported by this evidence** and has been removed — the method above runs `_dedup_exhibitions`/`_stable_key` against *reconstructed fixture copies* of `manual_exhibitions.json` at two commits; it establishes only that stable_key is unchanged across the shift in that reconstruction, not anything about what any real visitor's browser actually requested or received at the real moment #160 deployed (no server access logs, request traces, or other live-traffic evidence were examined, and none exist to examine retroactively). Whether any live request actually hit the old `/exhibition/99dac/0`/`/exhibition/ntuamuseum/0` URL during the shift window, and what it would have been served, is unknown and is not claimed either way here. This is accepted as a known, pre-existing class of risk per the owner's/ChatGPT's prior review (recorded in `docs/ai-handoff/CURRENT.md`, follow-up on #160's own build); not re-opened or re-litigated here.

## #161 (`90b8491`→main at `9eb1b90`, 164→188 rows) — confirmed zero shifts

Re-ran the same method across all 188 rows (not just these two museums): 0 idx changes on any pre-existing row, 0 stable_key changes on any pre-existing row, 24 new stable_keys introduced with 0 collisions against pre-existing keys. (Original numbers from `docs/ai-handoff/CURRENT.md` follow-up 22; re-confirmed here as part of this evidence pass, not re-derived from scratch.) None of package 2's 24 new rows' museums happened to already have an artemperor.tw-sourced entry competing for the same sort-priority slot, so the #160-style shift did not recur for this batch.

## Scope note

This is evidence/documentation only, produced with pre-existing functions against throwaway fixtures — no new scratch feature, no production write, no identity-system activation, no `#146` change, no merge/ready/mint/backfill action. Per the production acceptance plan, this satisfies Gate C's "no historical ordinal redirects without evidence" requirement for these two specific, already-occurred shifts; it does not itself authorize any redirect, migration, or further production step.
