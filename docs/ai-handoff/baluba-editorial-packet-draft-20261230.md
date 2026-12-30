## 2026-12-30 update — not recommended for the first registration pilot
Historical review identified a concrete ordinal reuse in the repository's ordinary publication model. Do not advance this candidate as a low-risk first pilot. This is a candidate-screening recommendation, not an owner-approved URL redesign or permanent rejection of the exhibition.
- d305ce6e672d87012f3ed45deac1e41bc32aa56d added tmofa_kids/一樣不一樣 as the venue's sole manual row, index0.
- 6dde49052e79e4e48f3d6173b04ed5f41f3bf423 (parent of Dec1 archive commit) still has that sole row, dates2026.07.04–2026.11.30. Its app.py exhibition_detail filters by museum and selects the requested integer index; scraper documents manual-only source.
- 0d9dc498c9e633f882751521d87f04bbe35c99da removes it. This archive commit is an ancestor of current mainae206b3. Current manual has no tmofa_kids rows.
- The prior actual isolated pipeline/Flask probe places Baluba at index0 and changes /exhibition/tmofa_kids/0 from404 to a Baluba page. Thus code/data history supports reuse of the previous exhibition's ordinal slot. A preserved live-response/cache/deployment history was not retrieved; do not claim historical production traffic was observed.
Current active171-row mappings staying unchanged does not protect that historical slot. No production data/route changes are proposed to work around it. #247 address correction remains independently useful and stays Draft. Retain this factual editorial packet for future use, but choose a genuinely new submission with reviewed publication/URL-history implications for the initial pilot. No candidate is currently cleared.

# Baluba registration packet — editorial draft, not executable
Prepared2026-12-30 at mainae206b31529c2fe2971494c77c8f28b63d10d9df. No approved submission, minted ID, actual data file or merge request is created by this document.

## Proposed publication fields
| Field | Draft value | Basis |
|---|---|---|
| museum | tmofa_kids | Existing master ID for桃園市兒童美術館; preserve ID |
| title_zh | 巴魯巴的謎題 | Official Chinese title, copied without translation |
| dates | 2026.12.23 – 2027.05.23 | Official start/end dates, normalized typography only |
| link | https://culture.tycg.gov.tw/News_Content.aspx?n=11103&s=2074441 | Readable official cultural-bureau exhibition announcement |
| artists | 吳瑪悧、莊普、李明學、廖建忠、張徐展、澤拓、吳雪綿、蔡宛璇、澎葉生、松本秋則、松本倫子 | Official participant list; serialize as string array in a later reviewed payload |
| curator | 關琇惠 | Official institutional curator credit |
| description | 以六個謎題展區，引導兒童透過藝術作品探索觀察、想像與自由詮釋。 | Proposed editorial summary of official description, not an official quotation |
| title_en / title_ja | Omit for now | No independently verified official translated title used |
| description_en / description_ja | Omit for now | Translation not prepared in this bounded task |
| location | Omit for now | Use the corrected venue master; do not classify the home exhibition as offsite to hide the master error |
| added_at | UNSET; required before approval | Set explicitly in the final reviewed payload; never invent a historical publication timestamp or fill it during mint |

This table is deliberately NOT a batch JSON. added_at, immutable item/submission key, batch ID and owner approval are not set. Do not feed placeholders to the real driver. Missing translations may produce advisory publication warnings; document them rather than claiming zero issues.

## Source facts and limitations
Primary announcement:https://culture.tycg.gov.tw/News_Content.aspx?n=11103&s=2074441 (published2026-12-22, read2026-12-30).
Venue address corroboration:https://tmofa.tycg.gov.tw/ch.
Official shortlink:https://tmofa.com/art04RUBVb continues to museum detail163; the detail-page fetch failed. The readable cultural-bureau announcement is the proposed publication link, not an invented canonical museum URL.
Preliminary exact title/English/known URL screening:0 matches among171manual+535archive+155registry rows atae206b3. This is not full duplicate/new-submission clearance or immutable approval evidence.

## Coordinate dependency review (static source inspection)
- real_driver.check_museums checks payload museum IDs against master IDs; it does not require address or coordinates.
- build_mint_branch checks fresh layout/base, one-item limit, approval, museum ID, duplicate/override evidence, transaction result, exact two-file append and full payload binding.
- editorial_pilot.load_official_urls reads ID/url; make_override_gate reads manual/archive and duplicate evidence, not coordinates.
- publication_row requires museum/title_zh/dates/link/added_at and preserves supported optional publication fields. Coordinates are not a payload requirement.
- Conclusion limited to the inspected path: missing usable venue coordinates are not a registration precondition in these functions. Do not expand registration scope into coordinate repair merely to satisfy nearby navigation.
- This is source review, not an end-to-end candidate execution, independent Claude review or Gate C waiver. Lower-level lifecycle validation, ordinary renderer/dedup ordering, all existing associations and public coverage must still be checked for the actual candidate.

## Remaining bounded work
1. #247 address fix: Draft creation approved and CI7/7; independent review and separate merge/deploy approval pending.
2. Registration milestone amendment: remains proposed; coordinate finding is supporting evidence only. No Gate C/D change adopted.
3. Final candidate clearance: inspect exact/fuzzy matches via existing checks on the actual base and verify ordinary publication/ordinal preservation in an isolated copy. A scraped/live source could already expose it even though three persisted files do not.
4. Final payload and immutable submission approval: explicit added_at, exact reviewed fields and new-submission evidence. Source facts alone do not authorize ID creation.
5. Operational preconditions: approved temporary protection plan, no conflicting writer runs, independently recoverable current-base backup, scoped owner approval for real operations. Old4c62d05 backup is not current.
No production writes or settings changes. #157/#159 STOP; physical-device setup paused.

## Collaboration pause
Owner said Claude Code is stopped until roughly tomorrow evening. Do not poll its inbox or send reminders during that pause. This packet stays in the docs branch for later review; creating it is not a request sent to Claude.
