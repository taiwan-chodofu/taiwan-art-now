# #153/#154 Batch 2 — Staged Review Records (NOT written to manual_exhibitions.json)

> Review-only staging document. Nothing here has been written to `manual_exhibitions.json` or
> `museums_master.json`. Each entry shows the exact shape the record would take if a human
> reviewer approves it, using the live schema from `manual_exhibitions.json` (keys:
> `museum`, `title_zh`, `title_en`, `title_ja`, `dates`, `location`, `link`, `description`,
> `description_en`, `description_ja`, `added_at`). All 18 candidates below were independently
> re-navigated to their own official source today (2026-12-06), continuing from Batch 1
> (`docs/discovery/source-sample-evidence-153-batch1-staged.md`, committed `fe7d6d9`). Dedup
> re-checked against the current `manual_exhibitions.json` (177 rows) and venue data against the
> current `museums_master.json` — not trusted from the earlier evidence-file/candidate-table
> entries alone.

## Batch composition

This batch takes **all remaining Group A candidates** from
`docs/discovery/source-sample-evidence-153-candidates.md` not already covered by Batch 1 or
already independently verified before any batch (`thecube`, `projectfulfill`). That is 18 of
Group A's 30 rows (3 were already excluded as same-day-expired; 2 were pre-verified; 7 were
Batch 1's independent-space cluster). **With this batch, Group A is now fully accounted for.**

Result: **7 accepted/staged**, **5 flagged** (open scope or data question, not staged as clean),
**6 rejected** (confirmed venue mismatch, date mismatch, or duplicate).

---

## ACCEPTED (7)

### 1. `moca` — 2026關渡國際動畫節X台北當代藝術館─藝術串聯計劃 (MoCA Video)

- **Dates confirmed live**: 2026.11.14 – 2026.12.13 (matches candidate table exactly).
- **Format note**: this is a video-wall animation screening tied to the Kuandu International
  Animation Festival cross-promotion, not a standard gallery-hang exhibition. Tentatively
  accepted as in-scope (it is the museum's own listed program, not a market/bazaar/single-event
  format the project otherwise excludes), but flagged for the reviewer to confirm format fit.
- **Venue**: 台北當代藝術館 (MOCA Taipei), 臺北市大同區長安西路39號 — matches existing `moca` row in
  `museums_master.json` exactly. No venue/country discrepancy.
- **Dedup**: no existing `moca` row in `manual_exhibitions.json` with this title — clean.

Staged shape:
```json
{
  "museum": "moca",
  "title_zh": "2026關渡國際動畫節X台北當代藝術館─藝術串聯計劃",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.11.14 – 2026.12.13",
  "location": "台北當代藝術館 MoCA Taipei",
  "link": "https://www.moca.taipei",
  "description": "MoCA Video：關渡國際動畫節與台北當代藝術館跨館串聯動畫放映計劃（節錄；完整展覽說明尚待自官網展覽頁補全）",
  "description_en": "",
  "description_ja": ""
}
```
Note: official English title and a dedicated detail-page URL (as opposed to the venue homepage)
were not captured this round — flagged for whoever drafts the final submission to pull the
specific `moca.taipei` exhibition-page URL before writing.

---

### 2. `moca` — 成為志工的現場 (MoCA Studio)

- **Dates confirmed live**: 2026.11.28 – 2026.12.31 (matches).
- **Venue**: same MOCA Taipei building, MoCA Studio wing — same address as above, no discrepancy.
- **Dedup**: clean, no existing `moca` row with this title.

Staged shape:
```json
{
  "museum": "moca",
  "title_zh": "成為志工的現場",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.11.28 – 2026.12.31",
  "location": "台北當代藝術館 MoCA Studio",
  "link": "https://www.moca.taipei",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```
Note: same caveat as #1 — a dedicated detail-page URL should be pulled before final submission.

---

### 3. `xinyingculture` — 《陶澤心靈Ⅱ》｜江富山陶藝創作展

- **Dates confirmed live**: 2026.10.01 – 2026.12.31 (matches).
- **Venue**: held at the sub-venue "弎弌-和茗園「本田三一宅」" under Xinying Cultural Center's
  activity listing — not the main 新營文化中心 building itself, but still within the same
  Xinying/Tainan cultural-affairs program. No country/city mismatch.
- **Known seed-URL issue (previously documented)**: `museums_master.json`'s `xinyingculture.url`
  is still the generic Tainan Bureau of Cultural Affairs homepage
  (`https://culture.tainan.gov.tw`), not the venue's own page
  (`https://xinying-culture.tainan.gov.tw/`) — this is the same wrong-depth seed finding already
  recorded in `source-sample-evidence-153.md`. Not re-fixed here (review-only), just reaffirmed.
- **Dedup**: clean.

Staged shape:
```json
{
  "museum": "xinyingculture",
  "title_zh": "《陶澤心靈Ⅱ》｜江富山陶藝創作展",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.10.01 – 2026.12.31",
  "location": "弎弌-和茗園「本田三一宅」（新營文化中心活動）",
  "link": "https://xinying-culture.tainan.gov.tw/",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 4. `xinyingculture` — 光線&幾何與故事–周芸毅攝影展

- **Dates confirmed live**: 2027.01.08 – 2027.01.24 (matches).
- **Venue**: 新營文化中心第三畫廊 (Xinying Cultural Center, Gallery 3) — main building, matches
  existing `xinyingculture` address.
- **Dedup**: clean.

Staged shape:
```json
{
  "museum": "xinyingculture",
  "title_zh": "光線&幾何與故事–周芸毅攝影展",
  "title_en": "",
  "title_ja": "",
  "dates": "2027.01.08 – 2027.01.24",
  "location": "新營文化中心第三畫廊",
  "link": "https://xinying-culture.tainan.gov.tw/",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 5. `mengjiao` — 丹青磅礡見禪意~2026陳明貴書畫展

- **Dates confirmed live**: 2026.12.16 – 2026.12.31 (matches).
- **Venue**: 孟焦畫坊, 臺北市士林區雨農路17之2號1樓 — matches existing `mengjiao` row exactly.
- **Dedup**: clean.

Staged shape:
```json
{
  "museum": "mengjiao",
  "title_zh": "丹青磅礡見禪意~2026陳明貴書畫展",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.12.16 – 2026.12.31",
  "location": "孟焦畫坊",
  "link": "https://www.mengjiaogallery.com/",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 6. `ntm` — 方寸福田—謝碧蓮女士捐贈吉祥玉飾

- **Dates confirmed live**: 2026.07.08 – 2027.01.03 (matches).
- **Branch resolved**: 本館 (Main Building) — confirmed via the exhibition's own page; matches
  `museums_master.json`'s existing `ntm` address (臺北市中正區襄陽路2號，二二八和平公園內) with no
  discrepancy. (Candidate-table note said "branch unspecified" — this round resolves it.)
- **Dedup**: clean.

Staged shape:
```json
{
  "museum": "ntm",
  "title_zh": "方寸福田—謝碧蓮女士捐贈吉祥玉飾",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.07.08 – 2027.01.03",
  "location": "國立臺灣博物館 本館",
  "link": "https://www.ntm.gov.tw",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 7. `yuhsiu` — 光をなぞる｜浮現的形

- **Dates confirmed live**: 2026.09.19 – 2027.01.17 (matches).
- **Venue**: 毓繡美術館文創空間 — matches existing `yuhsiu` row (南投縣草屯鎮健行路150巷27號), no
  discrepancy.
- **Title note**: the Japanese-script portion of the title ("光をなぞる") did not index in
  on-page text search directly; confirmed instead via the Chinese-script substring "浮現的形" and
  a full-page `innerText` read, which showed both halves of the bilingual title together.
- **Dedup**: clean.

Staged shape:
```json
{
  "museum": "yuhsiu",
  "title_zh": "光をなぞる｜浮現的形",
  "title_en": "",
  "title_ja": "光をなぞる",
  "dates": "2026.09.19 – 2027.01.17",
  "location": "毓繡美術館文創空間",
  "link": "https://www.yu-hsiu.org",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

## FLAGGED — open scope or data question, not staged as clean (5)

### 8. `xinyingculture` — 彰化縣第27屆磺溪美展巡迴展

- This is a **touring exhibition** (巡迴展) — the candidate table's single Xinying stop is one leg
  of a multi-venue tour, not a fixed single-venue show.
- Start date roughly confirmable from the detail page ("開幕時間115年12月12日" — ROC year 115 =
  2026, so 2026.12.12, one day later than the table's claimed 2026.12.11), but the end date
  2027.01.03 could not be independently re-confirmed from the same detail page view.
- **Not staged.** A touring show raises a genuine question of which single `location`/`link` a
  flat `manual_exhibitions.json` row should point to — left for a human scope decision, per the
  same reasoning already applied to other touring/multi-venue candidates in this project.

### 9. `songshan` — 松菸夜光花園 光影展 THE LUMINOUS GARDEN

- **Date correction**: live site shows **2026.01.31 – 2026.12.31**, not the candidate table's
  claimed 2026.01.20–2027.01.01. (Both ranges span roughly a year and overlap heavily, but neither
  endpoint matches exactly.)
- **Open scope question**: this is an outdoor light/garden installation, not a traditional indoor
  exhibition. Songshan Cultural & Creative Park already has an existing `manual_exhibitions.json`
  row for a *different* show at the same venue, which confirms the park legitimately hosts
  concurrent installations at different locations within its grounds — this softens (but does not
  resolve) the scope flag.
- **Not staged** — date mismatch plus unresolved scope question; left for a human decision.

### 10. `tpac` — 破孤獨 — 鯨魚部落

- **Dates confirmed live**: 2026.09.26 – 2027.01.20 (exact match).
- **Scope flag confirmed, not resolved**: the venue's own site tags this listing "綜合" (mixed/
  general), not "展覽" (exhibition) — Taipei Performing Arts Center is primarily a performing-arts
  venue, and this item's own categorization on their site affirms the pre-existing scope flag
  from the candidate table rather than clearing it.
- **Not staged** — dates are solid, but the format/scope question is for a human to decide, not
  silently resolved by this review.

### 11. `blueriderart` — Bluerider ART X 連雲懷生《心間》Heartspace

- **Dates confirmed live**: 2026.10.28 – 2026.12.31 (exact match).
- **Venue mismatch from Bluerider's own branches**: held at "連雲懷生展示中心" —
  台北市大安區復興南路一段126巷10弄, **reservation-only (預約制)** — a genuinely distinct address
  from Bluerider ART's own gallery space (臺北市大安區敦化南路二段77號1樓, the address on the
  existing `blueriderart` row in `museums_master.json`).
- **No corresponding venue entry exists** in `museums_master.json` for "連雲懷生展示中心" — confirmed
  via direct lookup, no match.
- **Not staged.** This needs a new venue record created (name, address, hours, coordinates,
  reservation-only note) before it could ever be correctly attributed — not something to improvise
  here. Flagged for a human venue-creation decision; `museums_master.json` not touched.

### 12. `honggah` — Where Yesterdays Linger, Where Tomorrows Beckon: We Are Bound to Meet

- **Title (zh) confirmed**: 昨日未竟，明日將來，而我們必然相遇.
- **Dates as stated on page**: 展期 | 2026.12.05－2027.01.31（開幕 | 2026.12.05 14:30）— matches the
  candidate table.
- **However, the same detail page carries an unresolved postponement notice at the top**:
  *"原訂於本週六（12/5）舉行之「昨日未竟，明日將來，而我們必然相遇」開幕活動及展覽，將暫緩辦理，新的開幕日期及展覽時間將於確認後另行公告。"*
  — i.e. the opening event and exhibition originally scheduled for 12/5 have been **postponed
  indefinitely**, with a new opening date/period "to be announced once confirmed." The dates lower
  on the same page (展期/開幕 2026.12.05) are stale leftover text that contradicts the banner above
  it. The candidate table's note ("page notes 'Exhibition Extension'") is a mistranslation of this
  same Chinese-language postponement notice on the English mirror page, not a genuine extension.
- **Venue**: 鳳甲美術館, 台北市北投區大業路166號11樓 — matches existing `honggah` row exactly, no
  discrepancy there.
- **Not staged.** The exhibition's own dates are explicitly unconfirmed/pending re-announcement as
  of today (2026-12-06) — adding a `dates` value here would contradict the venue's own stated
  uncertainty. Flagged for a human to re-check closer to any new announced date rather than stage
  with a date likely to be wrong.

---

## REJECTED — confirmed venue mismatch, date mismatch, or duplicate (6)

### 13. `kingcarchengde` — Chen Yen-ting Solo Exhibition: A Glimmer of Light

### 14. `kingcarchengde` — Alick Hu Solo Exhibition: Where I Quietly Remain

- Both titles share one detail page (same candidate-table note: "same page").
- **Venue mismatch**: the venue's own live listing places **both** exhibitions at King Car's
  **Nanjing Space** (南京館), not the **Chengde Space** (承德館) that venue_id `kingcarchengde`
  represents in `museums_master.json` (臺北市大同區承德路三段131號).
- Confirmed via direct lookup: **no `kingcarnanjing` or equivalent Nanjing-space venue entry
  exists** in `museums_master.json` at all.
- This is the same category of error as the earlier `clab`/Busan finding (physical venue governs,
  not the promoting organization) — milder in severity since it is within the same organization
  and city, but still a genuine venue mismatch: staging either title under `kingcarchengde` would
  misattribute it to the wrong physical address.
- **Rejected as-is.** Would need a new `kingcarnanjing` venue record before either title could be
  correctly staged — not something to improvise here.

### 15. `songshan` — 毛孩藝術生活節 FURever Art Festival

- **Severe date mismatch**: live site shows the actual event running **2026.12.18 – 2026.12.20**
  (a 3-day event), directly contradicting the candidate table's claimed four-month span
  (2026.08.20–2026.12.21).
- **Format confirmed via the venue's own description as a market/bazaar + art hybrid event** (pet-
  themed festival with vendor/market elements), consistent with this project's standing
  content-scope exclusion for market/bazaar formats (see `[[taiwan-art-content-scope]]`).
- **Rejected** — wrong dates and out-of-scope format, independent of each other either one would
  be enough to reject.

### 16. `blueriderart` — 《以吻封緘》Sealed with a Kiss（台北·敦化）

- **No such title found anywhere on the venue's official site.**
- The actual exhibition live at the claimed venue/date slot (Bluerider ART's 敦化 branch, roughly
  Oct–Dec 2026) is **《迪爾克．薩爾茲：無筆之繪》－層疊透靜深 / Dirk Salz: Painting Without Brush**
  — which is **already an existing row in `manual_exhibitions.json`** for the `blueriderart` venue.
- **Rejected as a duplicate/mistaken-title entry** from the original data-extraction pass, not a
  genuinely new, differently-titled show. Adding it under its claimed title would create a false
  second row for a show already tracked under its correct title.

### 17. `hcam` — 2026花蓮國際石雕藝術季主題特展《化生 Co-Becoming》

- **Venue mismatch**: the official activity page confirms this is held at
  "花蓮縣石雕博物館" (Hualien County **Stone Sculpture** Museum), while venue_id `hcam` in
  `museums_master.json` represents "**Hualien Art Museum**" (花蓮美術館, 花蓮縣花蓮市文復路4號) —
  a completely different institution and address.
- Confirmed via direct lookup: **no Stone Sculpture Museum venue entry exists at all** in
  `museums_master.json`.
- **Rejected as-is**, mirroring the `kingcarchengde` finding above — a second genuine
  venue-mismatch catch in this batch. Would need a new venue record before this title could be
  correctly staged.

### 18. `getart` — 2026得藝藝術家聯展

- **No exhibition matching this title or these dates (2026.11.25–2026.12.13) exists on the
  venue's current listing.** The venue's own "最新消息" (News) feed shows the closest comparable
  item as **"2026 ART 得藝藝術家聯合預展" (posted 2026/11/03), running 11.3–11.15** — a different
  title ("聯合預展", joint *preview*, not "聯展") and dates roughly two weeks earlier than claimed,
  already ended as of today (2026-12-06).
- The site's own "當期展覽" (Current Exhibitions) section is empty as of this check — there is no
  exhibition currently running at all, consistent with the Nov 3–15 preview having already ended
  and nothing filling the claimed Nov 25–Dec 13 slot.
- **Rejected** — the claimed exhibition does not appear to exist as described; closest real item
  has a different title and different (already-expired) dates.

---

## Totals and running tally across Batch 1 + Batch 2

- Batch 1: 11 candidates, all accepted/staged, 0 rejected.
- Batch 2: 18 candidates — 7 accepted/staged, 5 flagged (open question, not staged), 6 rejected.
- Combined: 29 of the master table's 71 open candidates processed (18 staged/accepted, 5 flagged,
  6 rejected).
- **Group A (30 rows) is now fully accounted for**: 3 excluded (same-day-expired, pre-existing),
  2 pre-verified before any batch (`thecube`, `projectfulfill`), 7 in Batch 1, 18 in Batch 2.
- **42 candidates remain unaddressed**, all outside Group A, for a future Batch 3+:
  - Group B (borderline near-ending, 2027-02-05–2027-02-28): **11** candidates, none yet
    independently re-verified.
  - Group C (firm/confirmed, not near-ending): **6** remaining (8 rows minus the 2 TCMA titles
    already verified in Batch 1).
  - Group D (dates incomplete/unconfirmed): **25** remaining (26 titles minus TFAM's already-
    excluded `Typing…溝通的開始`).

## Not done, by design

- No write to `manual_exhibitions.json` or `museums_master.json` — this file is review-only.
- No new venue records created for the `kingcarnanjing`, Hualien Stone Sculpture Museum, or
  連雲懷生展示中心 gaps surfaced this round — flagged for a human decision, not improvised.
- The `chishangbarn` date-extension correction was not touched — still awaiting the owner's own
  separate explicit approval, left exactly as-is.
- Nothing under `scripts/exhibition_identity_*`, `tests/test_exhibition_identity_*`, or the
  `research/identity-creation-evidence-gate` (#157) branch was touched.
- Issue #146 untouched.
