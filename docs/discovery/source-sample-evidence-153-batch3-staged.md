# #153/#154 Batch 3 — Staged Review Records (NOT written to manual_exhibitions.json)

> Review-only staging document. Nothing here has been written to `manual_exhibitions.json` or
> `museums_master.json`. Each entry shows the exact shape the record would take if a human
> reviewer approves it, using the live schema from `manual_exhibitions.json` (keys: `museum`,
> `title_zh`, `title_en`, `title_ja`, `dates`, `location`, `link`, `description`, `description_en`,
> `description_ja`). All 17 candidates below were independently re-navigated to their own
> official source today (2026-12-06), continuing from Batch 2
> (`docs/discovery/source-sample-evidence-153-batch2-staged.md`, committed `957701e`). Dedup
> re-checked against the current `manual_exhibitions.json` and venue data against the current
> `museums_master.json` — not trusted from the earlier evidence-file/candidate-table entries alone.

## Batch composition

This batch takes **Group B in full (11 candidates)** plus **all of Group C's remaining 6
candidates** (Group C's other 2 rows, `tcma` ×2, were already verified in Batch 1) from
`docs/discovery/source-sample-evidence-153-candidates.md`. That is 17 candidates across 11 venues:
`ntcart` ×2, `huashan` ×3, `chinigallery` ×2, `ntm` ×3, `iartgallery` ×1, `moolah` ×1, `asiaart`
×1, `yuanru` ×1, `alien` ×1, `fubon` ×1, `tmofa_kids` ×1.

Result: **13 accepted/staged**, **3 flagged** (master-data or venue-creation question, not staged
as clean), **1 rejected** (confirmed venue mismatch).

> **Correction (2026-12-06, post-normalization review):** `tmofa_kids` (candidate #17) was
> originally filed under "REJECTED — confirmed venue mismatch" below, but its own write-up never
> claimed a venue mismatch for the candidate itself — it confirmed the candidate's venue
> attribution was correct and blamed a separate, pre-existing `museums_master.json` data bug. That
> is a master-data question, not a venue mismatch, so it has been moved into the FLAGGED section
> below (renumbered as item 16; `chinigallery`'s genuine venue-mismatch rejection is now item 17).
> No field content was changed, only section placement and numbering. The totals below have been
> corrected to match.

---

## ACCEPTED (13)

### 1. `ntcart` — 凝眸宇宙——林克恭的藝術與生活

- **Dates confirmed live**: 2026-10-17 – 2027-02-14 (matches candidate table exactly).
- **Venue**: 新北市美術館 (New Taipei City Art Museum) — matches existing `ntcart` row exactly.
- **Dedup**: no existing `ntcart` row with this title — clean.

Staged shape:
```json
{
  "museum": "ntcart",
  "title_zh": "凝眸宇宙——林克恭的藝術與生活",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.10.17 – 2027.02.14",
  "location": "新北市美術館",
  "link": "https://ntcart.museum/exhibition_content.aspx?id=H2609002",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 2. `ntcart` — 畫外拓徑：李梅樹．楊三郎．李石樵

- **Dates confirmed live**: 2026-10-17 – 2027-02-14 (matches, same page as #1 per the candidate
  table's note).
- **Venue/dedup**: same as #1 — clean.

Staged shape:
```json
{
  "museum": "ntcart",
  "title_zh": "畫外拓徑：李梅樹．楊三郎．李石樵",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.10.17 – 2027.02.14",
  "location": "新北市美術館",
  "link": "https://ntcart.museum/exhibition_content.aspx?id=H2609004",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 3. `huashan` — 《與幾米頭碰頭》全境式沉浸互動展

- **Dates confirmed live**: 2026.12.24 – 2027.02.14 (matches).
- **Scope flag carried forward, not resolved**: `huashan` is the same multi-tenant park flagged
  in the candidate table and in Batch 2/pass-seven notes. Specific hall not given on this card.
- **Dedup**: clean, no existing `huashan` row with this title.

Staged shape:
```json
{
  "museum": "huashan",
  "title_zh": "《與幾米頭碰頭》全境式沉浸互動展",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.12.24 – 2027.02.14",
  "location": "華山1914文化創意產業園區",
  "link": "https://www.huashan1914.com/exhibition/%E3%80%8A%E8%88%87%E5%B9%BE%E7%B1%B3%E9%A0%AD%E7%A2%B0%E9%A0%AD%E3%80%8B%E5%85%A8%E5%A2%83%E5%BC%8F%E6%B2%89%E6%B5%B8%E4%BA%92%E5%8B%95%E5%B1%95",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 4. `huashan` — San-X Universe Happiness to You

- **Dates confirmed live**: 2026.12.18 – 2027.04.06 (matches).
- **Sub-venue**: 中7B館 維修工場 — same `huashan` park, scope flag as above carried forward.
- **Dedup**: clean.

Staged shape:
```json
{
  "museum": "huashan",
  "title_zh": "San-X Universe Happiness to You",
  "title_en": "San-X Universe Happiness to You",
  "title_ja": "",
  "dates": "2026.12.18 – 2027.04.06",
  "location": "華山1914文化創意產業園區 中7B館 維修工場",
  "link": "https://www.huashan1914.com/exhibition/San-X%20Universe%20Happiness%20to%20You",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 5. `huashan` — 膽大黨 Animation Works展

- **Dates confirmed live**: 2026.12.25 – 2027.04.06 (matches).
- **Sub-venue**: 東2A館／東2B館 — same `huashan` park, scope flag as above carried forward.
- **Dedup**: clean.

Staged shape:
```json
{
  "museum": "huashan",
  "title_zh": "膽大黨 Animation Works展",
  "title_en": "DAN DA DAN Animation Works",
  "title_ja": "",
  "dates": "2026.12.25 – 2027.04.06",
  "location": "華山1914文化創意產業園區 東2A館／東2B館",
  "link": "https://www.huashan1914.com/exhibition/DAN%20DA%20DAN",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 6. `chinigallery` — 一身丘壑—李光裕創作研究展 I

- **Dates confirmed live**: 19 Dec 2026 – 14 Feb 2027 (matches).
- **Venue**: 采泥藝術 CHINI Gallery (Taipei) — matches existing `chinigallery` row, no discrepancy.
- **Dedup**: clean, no existing `chinigallery` row with this title.

Staged shape:
```json
{
  "museum": "chinigallery",
  "title_zh": "一身丘壑—李光裕創作研究展 I",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.12.19 – 2027.02.14",
  "location": "采泥藝術 CHINI Gallery",
  "link": "https://www.chinigallery.com/load_page/get_exhibition_content/213",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 7. `ntm` — 風落之地．眾聲成光——天主教來臺四百年特展

- **Dates confirmed live**: 2026/12/01 – 2027/08/29 overall (matches candidate table). Detail
  page shows this is actually **two parallel sub-displays with different end dates**: 「風落之地」
  at 臺博館本館1樓西展間 runs through 2027/08/29, and 「眾聲成光」 at 臺博館本館1樓東展間 runs only
  through 2027/05/09 — the combined title's claimed end date matches the longer (西展間) leg.
  Worth a human note but not a rejection: both legs are at NTM's **本館 (Main Building)**, which
  resolves the candidate table's "branch unspecified" flag cleanly in this case.
- **Venue**: matches existing `ntm` row (國立臺灣博物館, 本館) exactly — no discrepancy.
- **Dedup**: clean, no existing `ntm` row with this title.

Staged shape:
```json
{
  "museum": "ntm",
  "title_zh": "風落之地．眾聲成光——天主教來臺四百年特展",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.12.01 – 2027.08.29",
  "location": "國立臺灣博物館本館 1樓西展間／1樓東展間",
  "link": "https://event.culture.tw/mocweb/reg/NTM/Detail.init.ctr?actId=60220",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```
Note for the reviewer: the two sub-displays' different end dates (2027/08/29 vs 2027/05/09) may be
worth splitting into two rows rather than one combined row — flagged as a drafting choice, not
resolved here.

---

### 8. `iartgallery` — 《間隙中的狂歡 A Pinch of Revelry》臺日藝術家三人聯展

- **Dates confirmed live**: 2026/12/19 – 2027/02/20 (matches candidate table's "upcoming" note
  exactly).
- **Venue**: matches existing `iartgallery` row (iart 愛上藝廊) — Instagram-only source, no
  dedicated website, consistent with the venue's own `url` field in `museums_master.json`.
- **No stable per-item link exists** — only the account's bio text and a Stories highlight;
  flagged honestly rather than inventing a permalink.
- **Dedup**: clean.

Staged shape:
```json
{
  "museum": "iartgallery",
  "title_zh": "《間隙中的狂歡 A Pinch of Revelry》臺日藝術家三人聯展",
  "title_en": "A Pinch of Revelry",
  "title_ja": "",
  "dates": "2026.12.19 – 2027.02.20",
  "location": "iart 愛上藝廊",
  "link": "https://www.instagram.com/iart_gallery/",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```
Note: `link` here is the account homepage, not a per-exhibition permalink — no such permalink
exists on Instagram for this account's bio-posted exhibition info.

---

### 9. `moolah` — 《踅｜PURSUIT》彼得・巴蘭 Peter Baran

- **Dates confirmed live**: 2026.12.12 – 2027.02.21 (matches candidate table's "upcoming" note
  exactly), explicitly tagged "Current Exhibition" on the account bio.
- **Venue**: matches existing `moolah` row (暮拉多元藝術空間) — Facebook-only source, consistent
  with the venue's own `url` field.
- **No stable per-item link exists** — same caveat as #8, Facebook bio text only.
- **Dedup**: clean.

Staged shape:
```json
{
  "museum": "moolah",
  "title_zh": "《踅｜PURSUIT》彼得・巴蘭",
  "title_en": "PURSUIT",
  "title_ja": "",
  "dates": "2026.12.12 – 2027.02.21",
  "location": "暮拉多元藝術空間",
  "link": "https://www.facebook.com/themoolahart",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 10. `asiaart` — 沈勤·陳琦

- **Dates confirmed live**: 2026年10月24日 – 2027年2月28日 (matches).
- **Venue**: 亞洲藝術中心 (Asia Art Center, Taipei) — matches existing `asiaart` row.
- **Dedup**: clean, no existing `asiaart` row with this title.
- **Incidental, not staged**: the same site also lists an unrelated exhibition,
  「鏡心．心境—老院子靜謐時光——董小蕙2026個展」(2026.12.05–2027.03.14), not in the candidate table
  for this batch and already noted once before (pass seven) — mentioned for completeness only,
  not processed here.

Staged shape:
```json
{
  "museum": "asiaart",
  "title_zh": "沈勤·陳琦",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.10.24 – 2027.02.28",
  "location": "亞洲藝術中心",
  "link": "https://asiaartcenter.org/exhibitions/240/overview/",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 11. `yuanru` — Mirror · Neurons — An Exhibition of Contemporary Taiwanese Artists

- **Dates confirmed live**: December 5, 2026 – February 28, 2027 (matches).
- **Venue**: Yuan Ru Gallery, Taipei (宛儒畫廊) — matches existing `yuanru` row.
- **Dedup**: clean.

Staged shape:
```json
{
  "museum": "yuanru",
  "title_zh": "鏡像・神經元——台灣當代藝術家聯展",
  "title_en": "Mirror · Neurons — An Exhibition of Contemporary Taiwanese Artists",
  "title_ja": "",
  "dates": "2026.12.05 – 2027.02.28",
  "location": "宛儒畫廊",
  "link": "https://taipei.yuanru.gallery/exhibitions/2026/mirror-neurons/",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```
Note: `title_zh` above is a provisional back-rendering from the gallery's own English title — no
official Chinese title was found on the page itself; flagged for a human to confirm or correct
before final submission rather than treated as confirmed.

---

### 12. `alien` — 在世界之間（劉文瑄、莊昀）

- **Dates confirmed live**: 2026.11.14 – 2027.10.31 (matches candidate table exactly).
- **Official English title confirmed on page**: "Everything In Its Right Place".
- **Venue**: 金馬賓館當代美術館二樓 (ALIEN Art Centre, 2F) — matches existing `alien` row
  (same Jinma Guest House building, Kaohsiung) exactly, no discrepancy.
- **Dedup**: clean — distinct from `alien`'s 3 existing rows by title.

Staged shape:
```json
{
  "museum": "alien",
  "title_zh": "在世界之間（劉文瑄、莊昀）",
  "title_en": "Everything In Its Right Place",
  "title_ja": "",
  "dates": "2026.11.14 – 2027.10.31",
  "location": "金馬賓館當代美術館 2樓",
  "link": "https://www.alien.com.tw/u/zh-tw/pages/Everything_In_Its_Right_Place",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 13. `fubon` — 現代藝術百年：莫內到馬諦斯─托雷多美術館珍藏展 II

- **Dates confirmed live**: 2026.12.12 – 2027.4.13 (matches candidate table exactly).
- **Official English title confirmed on page**: "A Century of Modern Art - Monet to Matisse:
  Treasures from the Toledo Museum of Art II".
- **Venue**: 富邦美術館-1樓 水景展廳 (Fubon Art Museum, 1F Waterscape Gallery) — matches existing
  `fubon` row exactly, no discrepancy.
- **Dedup**: clean, distinct from `fubon`'s 2 existing rows.

Staged shape:
```json
{
  "museum": "fubon",
  "title_zh": "現代藝術百年：莫內到馬諦斯─托雷多美術館珍藏展 II",
  "title_en": "A Century of Modern Art - Monet to Matisse: Treasures from the Toledo Museum of Art II",
  "title_ja": "",
  "dates": "2026.12.12 – 2027.04.13",
  "location": "富邦美術館 1樓 水景展廳",
  "link": "https://www.fubonartmuseum.org/ExhibitionDetail?PKNO=X008CJZR",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

## FLAGGED — master-data or venue-creation question, not staged as clean (3)

### 14. `ntm` — 時代的訊號：傳播技術與民主的攪動

- **Dates confirmed live**: 2026/05/19 – 2027/02/21 (matches candidate table exactly).
- **Venue mismatch — same category as the `clab`/Busan finding**: the detail page's own 場所
  field reads **臺博館鐵道部園區** (NTM Railway Department Park), not NTM's 本館 (Main Building)
  that venue_id `ntm` represents in `museums_master.json`. This is a different physical address
  within the same institution (NTM has four branches: 本館/古生物館/南門館/鐵道部園區, per pass
  nine's note).
- Confirmed via direct lookup: **no separate venue entry for 鐵道部園區 exists** in
  `museums_master.json` — only `ntm` (本館) and the unrelated `ntmofa` (a different institution,
  National Taiwan Museum of Fine Arts in Taichung) exist.
- **Not staged.** Would need a new venue record (e.g. `ntm_railway`) created before this title
  could be correctly attributed — not something to improvise here. Flagged for a human
  venue-creation decision, `museums_master.json` not touched.

### 15. `ntm` — Tnunan 循物而返，相繫共生：30+臺博藏品串起的南澳泰雅人群像

- **Dates confirmed live**: through 2027-02-26 ("即日起至116年2月26日", ROC year 116 = 2027),
  matching the candidate table's end date exactly. This title does **not** appear on any of NTM's
  four branch listing pages at all — it was only found via NTM's own news release.
- **Venue mismatch, more severe than #14**: NTM's own press release states the exhibition shows
  "於宜蘭縣南澳鄉泰雅文化館展出" (at Yilan County Nan'ao Township **Tayal Culture Hall**) — a
  **different institution entirely**, not any NTM branch building. NTM co-curated the show in
  partnership with the Tayal community, but the physical venue belongs to a separate local
  cultural facility in Yilan.
- Confirmed via direct lookup: **no venue entry for 泰雅文化館 exists** in `museums_master.json`.
- **Not staged.** Same category as the `clab`/Busan and `hcam`/Stone-Sculpture-Museum findings —
  the promoting/co-curating institution is not the physical venue. Would need a new venue record
  (region: yilan) created first. Flagged for a human decision, `museums_master.json` not touched.

### 16. `tmofa_kids` — 巴魯巴的謎題

- **Dates confirmed live**: 2026/12/23 – 2027/05/23 (matches candidate table exactly). The
  exhibition's own listing page explicitly tags it **桃園市兒童美術館** (Taoyuan Children's Museum
  of Art) — confirming the candidate table's venue attribution for the title itself is correct.
- **However, a genuine master-data integrity bug was found in `museums_master.json` itself**, not
  in this candidate: the existing `tmofa_kids` row's `name` field says "Children's Museum" /
  桃園市兒童美術館, but its `address` field (桃園市大園區大仁路100號) actually belongs to a
  **different TMOFA-system branch, 橫山書法藝術館 (Hengshan Calligraphy Art Museum)** — confirmed
  directly from the main TMOFA site's own footer, which lists two separate address blocks: 「桃園市
  立美術館(機關) ／ 桃園市兒童美術館｜地址：320014 桃園市中壢區高鐵南路二段90號」(main museum +
  children's museum, Zhongli District) versus 「橫山書法藝術館｜館所地址：337002 桃園市大園區大仁路
  100號」(Dayuan District, a separate branch). The `tmofa_kids` entry currently has the Children's
  Museum's *name* paired with the Calligraphy Museum's *address* — a cross-wired record.
- **Not staged as-is.** Staging this exhibition under the current `tmofa_kids` row would display
  the wrong address/coordinates to users. This needs a human-approved correction to
  `museums_master.json`'s `tmofa_kids` address/coordinates (to 320014 桃園市中壢區高鐵南路二段90號)
  before the exhibition itself can be safely imported — explicitly not performed here, per the
  standing no-write constraint on `museums_master.json`. The candidate table's own "shared
  tmofa.tycg.gov.tw portal" note turns out to understate the issue: it's not just a shared domain,
  it's a shared address field pointing to the wrong sibling branch.

---

## REJECTED — confirmed venue mismatch (1)

### 17. `chinigallery` — 《霍剛：世界於形》1954至2024年作品

- **Dates confirmed live**: 21 Nov 2026 – 21 Feb 2027 (matches candidate table).
- **Venue mismatch — out of Taiwan entirely**: the detail page states 地點｜**亞洲協會香港中心**
  (Asia Society Hong Kong Center), 地址｜**香港金鐘正義道9號**. CHINI Gallery (Taipei) is the
  promoting/organizing gallery for this retrospective, but the exhibition itself is physically
  held in Hong Kong, not at CHINI Gallery's own Taipei space.
- **Rejected** — not a Taiwan venue at all, independent of any `museums_master.json` gap; this is
  a straightforward out-of-project-scope exclusion, the same class as the `clab`/Busan finding but
  with the destination outside Taiwan rather than merely a different Taiwan city.

---

## Totals and running tally across Batch 1 + Batch 2 + Batch 3

- Batch 1: 11 candidates, all accepted/staged, 0 rejected.
- Batch 2: 18 candidates — 7 accepted/staged, 5 flagged, 6 rejected.
- Batch 3: 17 candidates — 13 accepted/staged, 3 flagged, 1 rejected.
- Combined: 46 of the master table's candidates processed (31 staged/accepted, 8 flagged,
  7 rejected).
- **Group A (30 rows) and Group B (11 rows) are now fully accounted for.** Group C is fully
  accounted for (2 `tcma` titles verified in Batch 1 + 6 in this batch = 8).
- **25 candidates remain** for a future Batch 4+, all in **Group D** (dates incomplete/
  unconfirmed) — 26 titles minus TFAM's already-excluded `Typing…溝通的開始` = 25.

## Not done, by design

- No write to `manual_exhibitions.json` or `museums_master.json` — this file is review-only.
- No correction applied to `tmofa_kids`'s address/coordinates in `museums_master.json`, despite
  the data-integrity bug confirmed above — flagged for a human decision, not improvised.
- No new venue records created for the NTM 鐵道部園區 branch or the Yilan 泰雅文化館 gaps surfaced
  this round — flagged for a human venue-creation decision, not improvised.
- The `chishangbarn` date-extension correction was not touched — still awaiting the owner's own
  separate explicit approval, left exactly as-is.
- Nothing under `scripts/exhibition_identity_*`, `tests/test_exhibition_identity_*`, or the
  `research/identity-creation-evidence-gate` (#157) branch was touched.
- No scraper restarts, no bypassing access controls, no paid API calls.
- Issue #146 untouched.

## An incidental privacy note, not a #153 finding

While reading `moolah`'s Facebook page, the logged-in browser session's own Messenger chat panel
content incidentally appeared in the page capture, consistent with the same leakage pattern noted
in several prior CURRENT.md entries (passes seven and nine). As before, this content was not
copied into this file or acted on in any way — noted here only as a transparency measure.
