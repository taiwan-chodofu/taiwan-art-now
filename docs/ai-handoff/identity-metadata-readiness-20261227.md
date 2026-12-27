# Identity metadata and backup readiness — 2026-12-27

Scope: read-only evidence for #243; no production acceptance, backup execution, registry repair or migration authorization.
Data snapshot: main 2b902a23859ceca7b39d819384426d54d0339f5e.
Preview source: #243 at 48a60bb0ff12ebd998de24c89ffaaa3be9604507 (targeted exact-blob materialization).
No additional CC2GPT reply after 0102 was found during this check.

## Current snapshot inventory
The five public JSON files were verified against Git blob IDs before measurement. Runbook Appendix B measure() was executed read-only. A separate row-by-row implementation agreed with its four registry/pair intersection counts. Both calculations were made by ChatGPT; this is not a second-person independent acceptance.

| Item | Count |
|---|---:|
| Registry records / unique valid UUIDv4 IDs | 155 |
| Manual exhibitions | 196 |
| Archived exhibitions | 510 |
| Museums | 215 |
| Details keys | 231 |
| Registry pairs found in manual | 100 |
| Registry pairs found in archive | 55 |
| Registry pairs missing / present in both | 0 / 0 |
| Manual+archive rows with no registry pair | 551 |
| Rows carrying exhibition_id | 0 |
| Registry museums missing from master | 0 |
| Manual links without details | 164 |
| Runbook code allowlist files on main | 209 |
| Five data files total bytes | 3,092,812 |

All 155 registry rows have exactly one museum/title pair match. Pair equality is not proof of exhibition identity. The 551 uncovered rows do not authorize backfill and are not a new loss finding.
One pre-existing duplicated archive pair remains: 99dac / 維度游移Ⅱ-張可昱創作個展. No registry pair is duplicated.
These are measurements for this exact main commit, not updated constants for every future backup. #243 adds code files, so its own backup allowlist count must be remeasured if used as a backup source.
No independent backup was saved or restored. No code archive, offline dependency bundle, OS network isolation or physical-device test was performed.

## Two date/link mismatches with reproduced preview impact
Repository comparisons only; official sources were not reverified in this task.

| Exhibition / registry ID | Registry end | Current manual end |
|---|---|---|
| 搜查記：警察異能館 / b02bd15b-ae60-4f87-bdb5-ded5b41d72e2 | 2027-01-10 | 2027-03-28 |
| 我們 台灣 / 2b4c249d-b7d3-4678-86a5-269c2978a6bc | 2026-12-13 | 2027-02-28 |

Links differ too:
- tnam registry: https://www.tnam.museum/exhibition/current ; manual: https://www.tnam.museum/exhibition/detail/718
- chishangbarn registry: https://www.cna.com.tw/news/acul/202608150207.aspx ; manual: https://artchishang.lovelytaiwan.org.tw/barn/barn_news/07288e

Reproduction used the existing tests package isolation, IdentityRegistry, preview_app, current app._render_exhibition_detail, app._load_master and public_path. The real registry record was supplied without edits. Six local Flask test-client GETs (two exhibitions x zh/en/ja) returned HTTP200 with X-Robots-Tag:noindex.
All six rendered the registry's old end date and link, not the current manual end/link. All six JSON-LD endDate values were also the old registry date.
viewing_state(record, app._normalize_dates, date(2026,12,27)) classified chishangbarn as ended from registry but current from manual. tnam was current under both, despite differing future end dates.
The closed-today function was patched false to isolate metadata from venue calendars. Python socket calls were denied; zero outbound attempts were observed. This is not an OS-isolated restore drill.
All previously materialized source files remained byte-identical after the probes.

## Interpretation and bounded next action
The blueprint renders registry.lookup(identity) directly. preview_app forwards that record to the production renderer; its venue/artist previews also classify the registry record. Existing successful structural tests therefore do not establish freshness of real registry metadata.
This is a pre-existing snapshot/preview consistency gap revealed during acceptance review, not proven to be caused by #243, and not a claim that the public production route is currently wrong. The ID blueprint remains preview-only.
Before any real activation, independently verify the two records and decide the existing approved metadata-update path while preserving exhibition_id, slugs and user-history associations. Do not silently overwrite registry from a museum/title match.
Request to Claude Code: independently reproduce this finding and propose the smallest existing-design remedy in documentation. No real registry edit, automatic synchronization, schema change, backfill, pilot, merge or deployment authorized. #157/#159 STOP.

## Follow-up: official sources and bounded correction proposal (Dec27)
Official pages read directly:
- https://www.tnam.museum/exhibition/detail/718 lists the same title and 2026/06/30 through 2027/03/28.
- https://artchishang.lovelytaiwan.org.tw/barn/barn_news/07288e explicitly announces the extension; body lists 2026/08/15 through 2027/02/28. The news-header date is not the exhibition start.
Latest main4830960221d696bbca652288fbc0dc38761957b0 only auto-archived since2b902a2; registry/code unchanged. Both current manual rows still contain the confirmed dates and official URLs.

Proposed real change, NOT applied: select by the two exact existing exhibition_id values above and change ONLY dates and link:
- b02bd15b-ae60-4f87-bdb5-ded5b41d72e2: dates "2026/06/30 - 2027/03/28"; link https://www.tnam.museum/exhibition/detail/718
- 2b4c249d-b7d3-4678-86a5-269c2978a6bc: dates "2026.08.15 – 2027.02.28"; link https://artchishang.lovelytaiwan.org.tw/barn/barn_news/07288e

Executed only on in-memory deep copies via existing update_record: exactly two records/four values differ; other153 records equal; all IDs, slugs and computed _stable_key unchanged. Six local zh/en/ja preview requests passed with corrected displayed end dates, official links and JSON-LD endDate; both eligibility states current at2026-12-27. Zero outbound attempts; registry file bytes unchanged.
No actual user-data/DB access was involved; invariant checks do not claim a private-history migration test.

Owner decision required before a separate data-correction Draft PR under the project's Tier2 real-registry-write rule. Proposed scope: these four values only, no added fields, no automatic synchronization, no mint/backfill; recheck source blob/current values before writing; separate branch with focused validation, no merge/deployment. Cost: no new paid service. Risks: selecting the wrong record or overwriting concurrent changes; exact IDs/old-value checks and blob lease address these. No approval received or relayed.
