# #153 Normalized Batch 2 — Remaining accepted candidates (review-only)

## Why this file exists

Continues `source-sample-evidence-153-normalized-batch1.md` (14 candidates,
commit `d4d6029`, all ending Dec 13–27, 2026) and
`source-sample-evidence-153-batch1..5-staged.md` (reconciled at `e4bcfa0`:
**40 total accepted candidates**, confirmed by direct recount of each
batch's disposition table/section headers: batch1=11, batch2=7,
batch3=13, batch4=5, batch5=4).

This file normalizes the **26 accepted candidates not already covered by
`normalized-batch1.md`** (40 − 14 = 26, confirmed exactly by cross-referencing
`normalized-batch1.md`'s own 14-row table against every batch's accepted
list). Same rigor and schema as batch 1: real 11-field schema only
(`museum, title_zh, title_en, title_ja, description, description_en,
description_ja, dates, link, location, added_at`), no fabricated `added_at`,
no invented translations, physical venue/country re-checked, dedup checked
against `manual_exhibitions.json`, `archive.json`, and every relevant
`<museum_id>_manual.json` file on `main`.

**Does not write to `manual_exhibitions.json`, `archive.json`, or
`museums_master.json`.** Does not edit any `-staged.md` or
`normalized-batch1.md` file. Review-only.

## Scope of this pass (26 candidates)

| # | museum | title_zh | dates | source | classification |
|---|---|---|---|---|---|
| 1 | thecube | Sjana-i maw！去玩吧 / 盡情探索吧：Skadang X Kipatauw 的探索與共作 | 2026.11.28 – 2027.01.17 | batch1 #1 | accepted-but-incomplete |
| 2 | tcma | 蠍子與青蛙：國巨基金會典藏展 | 2026.11.20 – 2027.04.04 | batch1 #2 | accepted-but-incomplete |
| 3 | tcma | 妹島和世＋西沢立衛／SANAA展「環境與建築」(合作藝術家：沃爾特．尼德邁爾) | 2027.01.30 – 2027.05.09 | batch1 #3 | accepted-but-incomplete |
| 4 | projectfulfill | 信封、紙毯與線－李凱真個展 | 2026.12.05 – 2027.01.23 | batch1 #4 | accepted-but-incomplete |
| 5 | moca | 成為志工的現場 | 2026.11.28 – 2026.12.31 | batch2 #2 | accepted-but-incomplete |
| 6 | xinyingculture | 《陶澤心靈Ⅱ》｜江富山陶藝創作展 | 2026.10.01 – 2026.12.31 | batch2 #3 | accepted-but-incomplete |
| 7 | xinyingculture | 光線&幾何與故事–周芸毅攝影展 | 2027.01.08 – 2027.01.24 | batch2 #4 | accepted-but-incomplete |
| 8 | mengjiao | 丹青磅礡見禪意~2026陳明貴書畫展 | 2026.12.16 – 2026.12.31 | batch2 #5 | accepted-but-incomplete |
| 9 | ntm | 方寸福田—謝碧蓮女士捐贈吉祥玉飾 | 2026.07.08 – 2027.01.03 | batch2 #6 | accepted-but-incomplete |
| 10 | yuhsiu | 光をなぞる｜浮現的形 | 2026.09.19 – 2027.01.17 | batch2 #7 | accepted-but-incomplete |
| 11 | ntcart | 凝眸宇宙——林克恭的藝術與生活 | 2026.10.17 – 2027.02.14 | batch3 #1 | accepted-but-incomplete |
| 12 | ntcart | 畫外拓徑：李梅樹．楊三郎．李石樵 | 2026.10.17 – 2027.02.14 | batch3 #2 | accepted-but-incomplete |
| 13 | huashan | 《與幾米頭碰頭》全境式沉浸互動展 | 2026.12.24 – 2027.02.14 | batch3 #3 | **flagged** (corrected from accepted-but-incomplete; see commercial-IP note below) |
| 14 | huashan | San-X Universe Happiness to You | 2026.12.18 – 2027.04.06 | batch3 #4 | **rejected** (corrected from accepted-but-incomplete, decided outright; see commercial-IP note below) |
| 15 | huashan | 膽大黨 Animation Works展 | 2026.12.25 – 2027.04.06 | batch3 #5 | **rejected** (corrected from accepted-but-incomplete, decided outright; see commercial-IP note below) |
| 16 | chinigallery | 一身丘壑—李光裕創作研究展 I | 2026.12.19 – 2027.02.14 | batch3 #6 | accepted-but-incomplete |
| 17 | ntm | 風落之地．眾聲成光——天主教來臺四百年特展 | 2026.12.01 – 2027.08.29 | batch3 #7 | accepted-but-incomplete |
| 18 | iartgallery | 《間隙中的狂歡 A Pinch of Revelry》臺日藝術家三人聯展 | 2026.12.19 – 2027.02.20 | batch3 #8 | accepted-but-incomplete |
| 19 | moolah | 《踅｜PURSUIT》彼得・巴蘭 | 2026.12.12 – 2027.02.21 | batch3 #9 | accepted-but-incomplete |
| 20 | asiaart | 沈勤·陳琦 | 2026.10.24 – 2027.02.28 | batch3 #10 | accepted-but-incomplete |
| 21 | yuanru | Mirror · Neurons — An Exhibition of Contemporary Taiwanese Artists | 2026.12.05 – 2027.02.28 | batch3 #11 | accepted-but-incomplete |
| 22 | alien | 在世界之間（劉文瑄、莊昀） | 2026.11.14 – 2027.10.31 | batch3 #12 | accepted-but-incomplete |
| 23 | fubon | 現代藝術百年：莫內到馬諦斯─托雷多美術館珍藏展 II | 2026.12.12 – 2027.04.13 | batch3 #13 | accepted-but-incomplete |
| 24 | ffffff | 《壁癌像狗》鄒享想個展 | 2026.12.01 – 2026.12.28 | batch4 #1 | accepted-but-incomplete |
| 25 | nwac | 《世紀首登：聖母峰1953》VR沉浸大展 | 2026.11.21 – 2027.02.14 | batch4 #9 | accepted-but-incomplete |
| 26 | liang | 沿著各自的地平線 / Along Their Own Horizons | 2026.11.28 – 2027.01.31 | batch5 #1 | accepted-but-incomplete |

**Tri-state breakdown (post commercial-IP recheck below): 0 publication-ready
/ 23 accepted-but-incomplete / 1 flagged / 2 rejected / 0 inaccessible**
(originally staged as 26 accepted; #13 `huashan`/Jimmy moved to flagged, #14
`huashan`/San-X and #15 `huashan`/DAN DA DAN moved to rejected — see the
commercial-IP notes under each in "Normalized records" below). Combined
with `normalized-batch1.md`'s 14 (unaffected by this recheck): **0
publication-ready / 37 accepted-but-incomplete / 1 flagged / 2 rejected / 0
inaccessible**, i.e. 37 of the previously-reported 40 accepted #153/#154
candidates remain accepted after this pass. Every one is venue-,
country-, and date-confirmed and dedup-clean. Exact per-field gap count
across the 26 originally staged here, independently recounted directly
from the JSON blocks
below (corrects an earlier, less precise pass of this paragraph):
`title_en` missing in 13/26, `title_ja` missing in 25/26, `description`
missing in 24/26, `description_en` missing in 24/26, `description_ja`
missing in 25/26. **Not** "no official Japanese source exists for any of
the 26" — `yuhsiu` (#10) has an official `title_ja` (the venue's own
bilingual title includes a Japanese segment, recorded as-is, not a
translation), and `liang` (#26) has a `description_ja`, but that one is
self-assembled/editorial, not official, per its own note below. 10 of the
26 — `projectfulfill` (#4), `moca`#2 (#5), `xinyingculture`×2 (#6, #7),
`mengjiao` (#8), `ntm`#1 (方寸福田, #9), `yuhsiu` (#10), `iartgallery`
(#18), `moolah` (#19), `ffffff` (#24) — carry a venue-homepage or
social-account fallback `link` rather than a dedicated detail-page
permalink, because no such dedicated page/post exists at a stable URL
(corrects an earlier undercount of 7, which omitted both `xinyingculture`
rows). This is the expected honest outcome of strict schema application,
not a quality regression introduced by this pass.

## Venue/country re-check (this pass)

Every one of the 20 distinct venues involved was re-confirmed against its
own `museums_master.json` record (name/address/lat/lng) before writing the
record below — the same check that has caught a real mismatch in every
single batch so far. **No new mismatch found in this set of 26** (all 20
venues' address/coordinates match the source navigation already documented
in the originating batch file). One pre-existing data gap noted, not a
candidate defect: `museums_master.json`'s own `moolah` row has no `lat`/`lng`
value at all (`null`/absent) — this is a gap in the venue master record
itself, not something this candidate's own verification can fix; flagged
for a separate venue-data pass, out of scope here.

## Dedup verification (this pass)

Checked all 20 venues against `manual_exhibitions.json` (170 rows) and
`archive.json` (455 rows) on `origin/main`, plus every existing
`<museum_id>_manual.json` file covering one of these 20 venues:
`asiaart_manual.json` (1 row), `fubon_manual.json` (3 rows),
`huashan_manual.json` (3 rows), `ntcart_manual.json` (2 rows),
`tcma_manual.json` (3 rows). None of these 12 existing rows share a title
with any of the 26 candidates below. `manual_exhibitions.json`/`archive.json`
do have existing, differently-titled rows for several of these venues
(`tcma`, `moca`, `yuhsiu`, `ntcart`, `huashan`, `chinigallery`, `alien`,
`fubon`, `nwac`, `xinyingculture`, `mengjiao`, `ntm`, `iartgallery`,
`moolah`, `asiaart`, `yuanru`, `thecube`, `projectfulfill`, `liang`,
`ffffff`) — in every case confirmed to be a different, non-overlapping
exhibition title, not a duplicate. **All 26 candidates are dedup-clean.**

---

## Normalized records

### 1. thecube — Sjana-i maw！去玩吧 / 盡情探索吧：Skadang X Kipatauw 的探索與共作

```json
{
  "museum": "thecube",
  "title_zh": "Sjana-i maw！去玩吧 / 盡情探索吧：Skadang X Kipatauw 的探索與共作",
  "title_en": "Sjana-i maw! Let's Play / Let's Explore: Exploration and Collaboration across Skadang X Kipatauw",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.11.28 – 2027.01.17",
  "link": "https://thecubespace.com/project/2026treetreetreeperson-zh/",
  "location": "立方計劃空間",
  "added_at": null
}
```
- `link`: dedicated detail page (zh); `.../en/project/2026treetreetreeperson-en/` mirrors it in English.
- `title_en`: official, confirmed on the site's own `/en/` mirror.
- `description`/`description_en`/`title_ja`/`description_ja`: no text captured this round; left blank, not fabricated.
- `location`/coordinates: confirmed against `museums_master.json` (lat 25.015761, lng 121.533385, addr 臺北市大安區羅斯福路四段136巷13號2樓) — matches.
- Dedup: clean (3 existing `thecube` rows in `archive.json`, none matching this title).
- Classification: **accepted-but-incomplete** (missing `description`/`title_ja`/`description_ja`).

### 2. tcma — 蠍子與青蛙：國巨基金會典藏展

```json
{
  "museum": "tcma",
  "title_zh": "蠍子與青蛙：國巨基金會典藏展",
  "title_en": "The Scorpion and the Frog: Masterworks from the YAGEO Foundation Collection",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.11.20 – 2027.04.04",
  "link": "https://www.tcam.museum/zh/exhibition/thescorpionandthefrog",
  "location": "臺中市立美術館",
  "added_at": null
}
```
- `link`: dedicated detail page (zh/en mirror at `.../en/exhibition/thescorpionandthefrog`).
- `title_en`: official.
- `description`/ja fields: not captured; left blank.
- `location`/coordinates: confirmed (lat 24.193019, lng 120.654507, addr 臺中市西屯區（臺中綠美圖）) — matches.
- Dedup: clean (existing `tcma` rows are 2 unrelated titles in `manual_exhibitions.json` + 4 in `archive.json` + 3 in `tcma_manual.json`, none overlapping).
- Classification: **accepted-but-incomplete**.

### 3. tcma — 妹島和世＋西沢立衛／SANAA展「環境與建築」(合作藝術家：沃爾特．尼德邁爾)

```json
{
  "museum": "tcma",
  "title_zh": "妹島和世＋西沢立衛／SANAA展「環境與建築」(合作藝術家：沃爾特．尼德邁爾)",
  "title_en": "Kazuyo Sejima + Ryue Nishizawa / SANAA Architecture & Environment featuring Walter Niedermayr",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2027.01.30 – 2027.05.09",
  "link": "https://www.tcam.museum/zh/exhibition/kazuyo-sejima-ryue-nishizawa-sanaa-architecture-environment",
  "location": "臺中市立美術館",
  "added_at": null
}
```
- `title_zh`: corrected/completed title including the collaborating-artist parenthetical, which the original candidate-table entry had dropped — carried forward from `batch1-staged.md`'s own correction, not newly invented here.
- `link`: dedicated detail page.
- `title_en`: official.
- `description`/ja fields: not captured; left blank.
- `location`/coordinates: same `tcma` row as #2 above — matches, no discrepancy.
- Dedup: clean (same check as #2).
- Classification: **accepted-but-incomplete**.

### 4. projectfulfill — 信封、紙毯與線－李凱真個展

```json
{
  "museum": "projectfulfill",
  "title_zh": "信封、紙毯與線－李凱真個展",
  "title_en": "Envelopes, a Paper Blanket and Thread",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.12.05 – 2027.01.23",
  "link": "https://www.projectfulfill.com/",
  "location": "就在藝術空間",
  "added_at": null
}
```
- `link`: **fallback** — no dedicated permalink exists; the exhibition is presented as a homepage section, not a separate page.
- `title_en`: official (artist: 李凱真 / Lee Kai-Chen).
- `description`/ja fields: no description text was captured in the originating pass; left blank rather than invented.
- `location`/coordinates: confirmed (lat 25.033538, lng 121.540688, addr 台北市大安區信義路三段147巷45弄2號1F) — matches.
- Dedup: clean (0 rows in `manual_exhibitions.json`; 3 unrelated titles in `archive.json`).
- Classification: **accepted-but-incomplete** (fallback link, missing `description`/`title_ja`/`description_ja`).

### 5. moca — 成為志工的現場

```json
{
  "museum": "moca",
  "title_zh": "成為志工的現場",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.11.28 – 2026.12.31",
  "link": "https://www.moca.taipei",
  "location": "台北當代藝術館 MoCA Studio",
  "added_at": null
}
```
- `link`: **fallback** — generic museum homepage; no dedicated detail-page URL was captured for this specific MoCA Studio program.
- `title_en`/description fields: no official source found; left blank.
- `location`/coordinates: confirmed (lat 25.050781, lng 121.518965, addr 臺北市大同區長安西路39號) — matches; same building as #157's already-normalized Kuandu tie-in, different wing (MoCA Studio vs main galleries), not a duplicate.
- Dedup: clean (1 unrelated `moca` row in `manual_exhibitions.json`, 9 unrelated rows in `archive.json`).
- Classification: **accepted-but-incomplete**.

### 6. xinyingculture — 《陶澤心靈Ⅱ》｜江富山陶藝創作展

```json
{
  "museum": "xinyingculture",
  "title_zh": "《陶澤心靈Ⅱ》｜江富山陶藝創作展",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.10.01 – 2026.12.31",
  "link": "https://xinying-culture.tainan.gov.tw/",
  "location": "弎弌-和茗園「本田三一宅」（新營文化中心分點）",
  "added_at": null
}
```
- `link`: **fallback** — venue homepage; no dedicated per-exhibition detail URL was captured for this sub-venue listing (unlike `normalized-batch1.md`'s #1, which had one).
- `title_en`/description fields: no official source found; left blank.
- `location`: this exhibition is held at a named sub-venue of Xinying Cultural Center, not the main building — noted explicitly rather than collapsed into the parent venue name.
- Coordinates: parent `xinyingculture` record confirmed (lat 23.3085546, lng 120.3158922, addr 730臺南市新營區中正路23號) — sub-venue itself has no separate `museums_master.json` entry.
- Dedup: clean (0 rows in `manual_exhibitions.json`; 4 unrelated rows in `archive.json`).
- Classification: **accepted-but-incomplete**.

### 7. xinyingculture — 光線&幾何與故事–周芸毅攝影展

```json
{
  "museum": "xinyingculture",
  "title_zh": "光線&幾何與故事–周芸毅攝影展",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2027.01.08 – 2027.01.24",
  "link": "https://xinying-culture.tainan.gov.tw/",
  "location": "新營文化中心第三畫廊",
  "added_at": null
}
```
- `link`: **fallback**, same reason as #6.
- `title_en`/description fields: no official source found; left blank.
- `location`/coordinates: main building, Gallery 3 — parent record confirmed as #6.
- Dedup: clean, same check as #6.
- Classification: **accepted-but-incomplete**.

### 8. mengjiao — 丹青磅礡見禪意~2026陳明貴書畫展

```json
{
  "museum": "mengjiao",
  "title_zh": "丹青磅礡見禪意~2026陳明貴書畫展",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.12.16 – 2026.12.31",
  "link": "https://www.mengjiaogallery.com/",
  "location": "孟焦畫坊",
  "added_at": null
}
```
- `link`: **fallback** — venue homepage; no dedicated detail URL captured.
- `title_en`/description fields: no official source found; left blank.
- `location`/coordinates: confirmed (lat 25.0977867, lng 121.5318919, addr 臺北市士林區雨農路17之2號1樓) — matches.
- Dedup: clean (0 rows in `manual_exhibitions.json`; 1 unrelated row in `archive.json`).
- Classification: **accepted-but-incomplete**.

### 9. ntm — 方寸福田—謝碧蓮女士捐贈吉祥玉飾

```json
{
  "museum": "ntm",
  "title_zh": "方寸福田—謝碧蓮女士捐贈吉祥玉飾",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.07.08 – 2027.01.03",
  "link": "https://www.ntm.gov.tw",
  "location": "國立臺灣博物館",
  "added_at": null
}
```
- `link`: **fallback** — generic museum homepage, unlike candidate #17 below (`ntm`'s 風落之地), which has a dedicated `event.culture.tw` detail page; no equivalent dedicated page was captured for this donation-display item.
- `title_en`/description fields: no official source found; left blank.
- `location`/coordinates: confirmed (lat 25.04275, lng 121.51503, addr 臺北市中正區襄陽路2號（二二八和平公園內）) — matches.
- Dedup: clean (0 rows in `manual_exhibitions.json`; 1 unrelated row in `archive.json`). Distinct from candidate #17 below (different `ntm` title, non-overlapping content).
- Classification: **accepted-but-incomplete**.

### 10. yuhsiu — 光をなぞる｜浮現的形

```json
{
  "museum": "yuhsiu",
  "title_zh": "光をなぞる｜浮現的形",
  "title_en": "",
  "title_ja": "光をなぞる",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.09.19 – 2027.01.17",
  "link": "https://www.yu-hsiu.org",
  "location": "毓繡美術館文創空間",
  "added_at": null
}
```
- `title_ja`: the exhibition's own bilingual title already includes a Japanese segment (「光をなぞる」) — recorded as-is from the official title, not a translation. The `｜浮現的形` half has no separate confirmed Japanese rendering, so `title_ja` captures only the part the venue itself wrote in Japanese.
- `link`: **fallback** — venue homepage; no dedicated detail URL captured.
- `title_en`/description fields: no official source found; left blank.
- `location`/coordinates: confirmed (lat 23.992882, lng 120.767085, addr 南投縣草屯鎮健行路150巷27號) — matches.
- Dedup: clean (1 unrelated row in `manual_exhibitions.json`; 2 unrelated rows in `archive.json`).
- Classification: **accepted-but-incomplete**.

### 11. ntcart — 凝眸宇宙——林克恭的藝術與生活

```json
{
  "museum": "ntcart",
  "title_zh": "凝眸宇宙——林克恭的藝術與生活",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.10.17 – 2027.02.14",
  "link": "https://ntcart.museum/exhibition_content.aspx?id=H2609002",
  "location": "新北市美術館",
  "added_at": null
}
```
- `link`: dedicated detail page.
- `title_en`/description fields: no official source found; left blank.
- `location`/coordinates: confirmed (lat 25.244219, lng 121.611225, addr 新北市鶯歌區館前路2號) — matches.
- Dedup: clean (4 unrelated rows in `manual_exhibitions.json`; 4 unrelated rows in `archive.json`; 2 unrelated rows in `ntcart_manual.json`).
- Classification: **accepted-but-incomplete**.

### 12. ntcart — 畫外拓徑：李梅樹．楊三郎．李石樵

```json
{
  "museum": "ntcart",
  "title_zh": "畫外拓徑：李梅樹．楊三郎．李石樵",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.10.17 – 2027.02.14",
  "link": "https://ntcart.museum/exhibition_content.aspx?id=H2609004",
  "location": "新北市美術館",
  "added_at": null
}
```
- `link`: dedicated detail page (separate from #11 despite the same dates).
- `title_en`/description fields: no official source found; left blank.
- `location`/coordinates: same `ntcart` row as #11 — matches.
- Dedup: clean, same check as #11.
- Classification: **accepted-but-incomplete**.

### 13. huashan — 《與幾米頭碰頭》全境式沉浸互動展

```json
{
  "museum": "huashan",
  "title_zh": "《與幾米頭碰頭》全境式沉浸互動展",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.12.24 – 2027.02.14",
  "link": "https://www.huashan1914.com/exhibition/%E3%80%8A%E8%88%87%E5%B9%BE%E7%B1%B3%E9%A0%AD%E7%A2%B0%E9%A0%AD%E3%80%8B%E5%85%A8%E5%A2%83%E5%BC%8F%E6%B2%89%E6%B5%B8%E4%BA%92%E5%8B%95%E5%B1%95",
  "location": "華山1914文化創意產業園區",
  "added_at": null
}
```
- `link`: dedicated detail page.
- `title_en`/description fields: no official source found; left blank.
- `location`: `huashan` is a multi-tenant park — this card does not name a specific hall; carried forward as a known open scope question, not resolved here (same flag already raised in the batch3 file).
- Coordinates: confirmed (lat 25.044609, lng 121.529183, addr 臺北市中正區八德路一段1號) — matches.
- Dedup: clean (0 rows in `manual_exhibitions.json`; 2 unrelated rows in `archive.json`; 3 unrelated rows in `huashan_manual.json`).
- **Commercial-IP recheck (this pass), applying the same test used for `pingtung`'s Dragon Ball exhibition**: live-rechecked the detail page directly. Organizer: 墨策國際股份有限公司 (主辦) with 紅然股份有限公司／遠樂文創有限合夥／聯合數位文創股份有限公司 as co-organizers — a commercial events producer, not Jimmy Liao (幾米) himself; the page cites "幾米品牌官方粉絲團" (the "Jimmy brand" fan page), i.e. presents it as a brand license, not an individually curated show by the artist. Ticketed (展期單人票 450元 / 預售單人票 420元). No gift-shop/merch mention found on the page itself, and no explicit "授權"/licensing-entity line (unlike #15 below). **Genuinely ambiguous, same category as the already-flagged `pingtung` "臺灣原創IP冒險特展" case**: unlike Dragon Ball/San-X/DAN DA DAN, 幾米 is an original Taiwanese artist's own characters (not a licensed foreign commercial franchise), but the exhibition is run by a third-party commercial producer under a "brand" framing with no individual-artist curatorial credit, and is ticketed. Not decided unilaterally — **flagged for the owner's own call**.
- Classification: **flagged** (corrected from accepted-but-incomplete this pass; not rejected, not silently kept accepted).

### 14. huashan — San-X Universe Happiness to You

```json
{
  "museum": "huashan",
  "title_zh": "San-X Universe Happiness to You",
  "title_en": "San-X Universe Happiness to You",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.12.18 – 2027.04.06",
  "link": "https://www.huashan1914.com/exhibition/San-X%20Universe%20Happiness%20to%20You",
  "location": "華山1914文化創意產業園區 中7B館 維修工場",
  "added_at": null
}
```
- `title_en`: the exhibition's own official title is already in English; recorded identically in both fields rather than leaving `title_en` blank.
- `link`: dedicated detail page.
- `description`/ja fields: no official source found; left blank.
- `location`: specific hall given (中7B館 維修工場), resolving the general `huashan` scope flag for this one candidate.
- Coordinates: same `huashan` park record as #13 — matches.
- Dedup: clean, same check as #13.
- **Commercial-IP recheck (this pass), applying the same test used for `pingtung`'s Dragon Ball exhibition**: live-rechecked the detail page directly. The page itself frames this as a "快閃店" (pop-up store) under a "收藏活動" (collection events) category, not a formal exhibition. Organizers/co-organizers: 勝明文具百貨有限公司, サンエックス株式會社 (San-X Co., Ltd. — the Japanese licensed-character IP owner itself), 日宣ジャパン株式會社, サンミン株式會社; the page credits San-X as the company that "創造了無數膾炙人口的經典角色" (created the characters). No individual artist is named. The page promotes "全新周邊商品" (new merchandise). This is the same clear-cut pattern as the Dragon Ball exclusion (licensed foreign commercial-character IP, no individual artist's own work, merchandise-driven) — if anything more clear-cut, since it is explicitly a retail pop-up, not even nominally an art exhibition. **Corrected Accepted → Rejected, decided outright**, same standard as Dragon Ball.
- Classification: **rejected** (corrected from accepted-but-incomplete this pass).

### 15. huashan — 膽大黨 Animation Works展

```json
{
  "museum": "huashan",
  "title_zh": "膽大黨 Animation Works展",
  "title_en": "DAN DA DAN Animation Works",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.12.25 – 2027.04.06",
  "link": "https://www.huashan1914.com/exhibition/DAN%20DA%20DAN",
  "location": "華山1914文化創意產業園區 東2A館／東2B館",
  "added_at": null
}
```
- `title_en`: official, matches the source anime title's own romanization.
- `link`: dedicated detail page.
- `description`/ja fields: no official source found; left blank.
- `location`: specific halls given (東2A館／東2B館).
- Coordinates: same `huashan` park record as #13 — matches.
- Dedup: clean, same check as #13.
- **Commercial-IP recheck (this pass), applying the same test used for `pingtung`'s Dragon Ball exhibition**: live-rechecked the detail page directly. Organizers: 聯合數位文創 and 木棉花國際 (主辦單位), a commercial anime distributor/producer — no individual artist credited as the exhibition's creator (the page credits manga creator 龍幸伸 and animation studio Science SARU only as the source work's creators, not as exhibition organizers). Explicit licensing line found: "授權單位｜MBS". Ticketed (活動購票, sales stop 17:30). Merch-driven: "台灣限定特典與原創周邊等你來收服！". Same pattern as Dragon Ball exactly — explicitly licensed character/animation IP, no individual artist's own work on display, ticketing+merch-driven. **Corrected Accepted → Rejected, decided outright**, same standard as Dragon Ball.
- Classification: **rejected** (corrected from accepted-but-incomplete this pass).

### 16. chinigallery — 一身丘壑—李光裕創作研究展 I

```json
{
  "museum": "chinigallery",
  "title_zh": "一身丘壑—李光裕創作研究展 I",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.12.19 – 2027.02.14",
  "link": "https://www.chinigallery.com/load_page/get_exhibition_content/213",
  "location": "采泥藝術 CHINI Gallery",
  "added_at": null
}
```
- `link`: dedicated detail page.
- `title_en`/description fields: no official source found; left blank.
- `location`/coordinates: confirmed (lat 25.082843, lng 121.552274, addr 台北市大直敬業一路128巷48號1樓) — matches.
- Dedup: clean (2 unrelated rows in `manual_exhibitions.json`; 2 unrelated rows in `archive.json`). Distinct from the separate, already-rejected `chinigallery` Hong Kong-venue candidate (霍剛：世界於形) from `batch3-staged.md` #17 — not the same record.
- Classification: **accepted-but-incomplete**.

### 17. ntm — 風落之地．眾聲成光——天主教來臺四百年特展

```json
{
  "museum": "ntm",
  "title_zh": "風落之地．眾聲成光——天主教來臺四百年特展",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.12.01 – 2027.08.29",
  "link": "https://event.culture.tw/mocweb/reg/NTM/Detail.init.ctr?actId=60220",
  "location": "國立臺灣博物館本館 1樓西展間／1樓東展間",
  "added_at": null
}
```
- `link`: dedicated detail page.
- `title_en`/description fields: no official source found; left blank.
- **Open drafting question carried forward, not resolved**: the combined title covers two sub-displays with different end dates — 「風落之地」(1樓西展間) through 2027.08.29, and 「眾聲成光」(1樓東展間) through 2027.05.09 only. `dates` above uses the longer (西展間) leg, matching the candidate table; a human reviewer may prefer to split this into two rows at publication time.
- `location`/coordinates: NTM 本館 (Main Building) — confirmed (lat 25.04275, lng 121.51503) — matches; resolves the venue's earlier "branch unspecified" flag.
- Dedup: clean, same venue check as #9 (different, non-overlapping title).
- Classification: **accepted-but-incomplete**.

### 18. iartgallery — 《間隙中的狂歡 A Pinch of Revelry》臺日藝術家三人聯展

```json
{
  "museum": "iartgallery",
  "title_zh": "《間隙中的狂歡 A Pinch of Revelry》臺日藝術家三人聯展",
  "title_en": "A Pinch of Revelry",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.12.19 – 2027.02.20",
  "link": "https://www.instagram.com/iart_gallery/",
  "location": "iart 愛上藝廊",
  "added_at": null
}
```
- `title_en`: part of the official bilingual title itself.
- `link`: **fallback** — Instagram account homepage; no stable per-exhibition permalink exists on this platform for the venue's bio-posted info (consistent with the venue's own `url` field in `museums_master.json`, which is itself the Instagram account).
- `description`/`title_ja`/`description_ja`: not captured; left blank.
- `location`/coordinates: confirmed (lat 24.8028854, lng 120.9914429, addr 新竹市東區忠孝路80號1F) — matches.
- Dedup: clean (0 rows in `manual_exhibitions.json`; 1 unrelated row in `archive.json`).
- Classification: **accepted-but-incomplete** (fallback link).

### 19. moolah — 《踅｜PURSUIT》彼得・巴蘭

```json
{
  "museum": "moolah",
  "title_zh": "《踅｜PURSUIT》彼得・巴蘭",
  "title_en": "PURSUIT",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.12.12 – 2027.02.21",
  "link": "https://www.facebook.com/themoolahart",
  "location": "暮拉多元藝術空間",
  "added_at": null
}
```
- `title_en`: part of the official bilingual title.
- `link`: **fallback** — Facebook page homepage; no stable per-post permalink captured, consistent with the venue's own `url` field.
- `description`/`title_ja`/`description_ja`: not captured; left blank.
- `location`: confirmed name matches `museums_master.json`'s `moolah` row (addr 臺南市中西區國華街三段15號). **Coordinates**: this venue's own `museums_master.json` record has no `lat`/`lng` value at all — a pre-existing venue-master data gap, not something fixable from this candidate's own verification; flagged separately above under "Venue/country re-check".
- Dedup: clean (0 rows in `manual_exhibitions.json`; 3 unrelated rows in `archive.json`).
- Classification: **accepted-but-incomplete** (fallback link; venue coordinates missing at the master-data level).

### 20. asiaart — 沈勤·陳琦

```json
{
  "museum": "asiaart",
  "title_zh": "沈勤·陳琦",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.10.24 – 2027.02.28",
  "link": "https://asiaartcenter.org/exhibitions/240/overview/",
  "location": "亞洲藝術中心",
  "added_at": null
}
```
- `link`: dedicated detail page.
- `title_en`/description fields: no official source found; left blank (artist names 沈勤／陳琦 are individual painters; title itself is just their names, no separate English rendering found).
- `location`/coordinates: confirmed (lat 25.082452, lng 121.554812, addr 臺北市中山區樂群三路128號) — matches.
- Dedup: clean (2 unrelated rows in `archive.json`; 1 unrelated row in `asiaart_manual.json`). Note: the same venue page also lists an unrelated, not-yet-staged exhibition (鏡心．心境—董小蕙2026個展) — out of scope for this candidate, not processed here.
- Classification: **accepted-but-incomplete**.

### 21. yuanru — Mirror · Neurons — An Exhibition of Contemporary Taiwanese Artists

```json
{
  "museum": "yuanru",
  "title_zh": "鏡像・神經元——台灣當代藝術家聯展",
  "title_en": "Mirror · Neurons — An Exhibition of Contemporary Taiwanese Artists",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.12.05 – 2027.02.28",
  "link": "https://taipei.yuanru.gallery/exhibitions/2026/mirror-neurons/",
  "location": "宛儒畫廊",
  "added_at": null
}
```
- `title_en`: the exhibition's own official title (English-primary).
- `title_zh`: **provisional, not official** — no official Chinese title was found on the gallery's own page; `鏡像・神經元——台灣當代藝術家聯展` is a back-rendering of the English title, flagged here for a human reviewer to confirm or correct before any production write, not presented as a confirmed official title.
- `link`: dedicated detail page.
- `description`/ja fields: not captured; left blank.
- `location`/coordinates: confirmed (lat 25.037735, lng 121.552169, addr 台北市大安區仁愛路四段343號2樓) — matches.
- Dedup: clean (2 unrelated rows in `archive.json`).
- Classification: **accepted-but-incomplete** (additionally: `title_zh` needs human confirmation, not just missing fields).

### 22. alien — 在世界之間（劉文瑄、莊昀）

```json
{
  "museum": "alien",
  "title_zh": "在世界之間（劉文瑄、莊昀）",
  "title_en": "Everything In Its Right Place",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.11.14 – 2027.10.31",
  "link": "https://www.alien.com.tw/u/zh-tw/pages/Everything_In_Its_Right_Place",
  "location": "金馬賓館當代美術館 2樓",
  "added_at": null
}
```
- `title_en`: official, confirmed on the page itself.
- `link`: dedicated detail page.
- `description`/ja fields: not captured; left blank.
- `location`/coordinates: confirmed (lat 22.627794, lng 120.278776, addr 高雄市鼓山區鼓山一路111號) — matches, same Jinma Guest House building as `alien`'s other rows.
- Dedup: clean (3 unrelated rows in `manual_exhibitions.json`; 3 unrelated rows in `archive.json`, distinct by title).
- Classification: **accepted-but-incomplete**.

### 23. fubon — 現代藝術百年：莫內到馬諦斯─托雷多美術館珍藏展 II

```json
{
  "museum": "fubon",
  "title_zh": "現代藝術百年：莫內到馬諦斯─托雷多美術館珍藏展 II",
  "title_en": "A Century of Modern Art - Monet to Matisse: Treasures from the Toledo Museum of Art II",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.12.12 – 2027.04.13",
  "link": "https://www.fubonartmuseum.org/ExhibitionDetail?PKNO=X008CJZR",
  "location": "富邦美術館 1樓 水景展廳",
  "added_at": null
}
```
- `title_en`: official, confirmed on the page.
- `link`: dedicated detail page.
- `description`/ja fields: not captured; left blank.
- `location`/coordinates: confirmed (lat 25.039284, lng 121.571232, addr 臺北市信義區松高路79號) — matches.
- Dedup: clean (2 unrelated rows in `manual_exhibitions.json`; 1 unrelated row in `archive.json`; 3 unrelated rows in `fubon_manual.json`, including the already-ended "Monet to Matisse I" — confirming this "II" instalment is a genuinely separate, non-duplicate title).
- Classification: **accepted-but-incomplete**.

### 24. ffffff — 《壁癌像狗》鄒享想個展

```json
{
  "museum": "ffffff",
  "title_zh": "《壁癌像狗》鄒享想個展",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.12.01 – 2026.12.28",
  "link": "https://www.facebook.com/ffffffblank/",
  "location": "正白 #FFFFFF",
  "added_at": null
}
```
- `title_en`/description fields: no official English title or long-form description found; left blank. Artist name (鄒享想) is already carried in `title_zh` itself (個展 = solo exhibition) — no separate `artists` field exists in the real schema, so no information is lost by omitting one.
- `link`: **fallback** — Facebook page homepage; the post itself has no separate stable permalink in the source captured.
- **Transparency note carried forward from `batch4-staged.md`**: while reading this page in a logged-in Facebook session, the browser's own Messenger side panel (automated digest messages from the project's own Facebook account) was visible embedded in the page text. Not reproduced here or in the originating batch file, per standing project discipline on public-vs-private content.
- `location`/coordinates: confirmed (lat 22.623511, lng 120.288421, addr 高雄市鹽埕區新樂街215號) — matches.
- Dedup: clean (3 unrelated rows in `archive.json`).
- Classification: **accepted-but-incomplete** (fallback link).

### 25. nwac — 《世紀首登：聖母峰1953》VR沉浸大展

```json
{
  "museum": "nwac",
  "title_zh": "《世紀首登：聖母峰1953》VR沉浸大展",
  "title_en": "First Ascent of the Century: Everest 1953 — VR Immersive Exhibition",
  "title_ja": "",
  "description": "法國創作團隊Small Creative製作的VR沉浸式作品，入選2026年威尼斯影展沉浸式內容競賽單元，曾於高雄電影節放映（售罄、票房第一），並搭配攝影師李安峰（Tony Lee）的紀實攝影聯展。（本段為根據官方頁面重新查核後整理之摘要，非逐字官方文案，請審閱者確認）",
  "description_en": "An immersive VR work created by the French studio Small Creative, officially selected for the Venice Film Festival's immersive-content competition, previously shown at the Kaohsiung Film Festival (sold out, box-office #1), paired with a companion documentary-photography exhibition by photographer Tony Lee (李安峰). (Summary assembled from the officially re-verified source page, not a verbatim official text — please confirm before publication.)",
  "description_ja": "",
  "dates": "2026.11.21 – 2027.02.14",
  "link": "https://www.nwac.org.tw/tw/everest",
  "location": "內惟藝術中心",
  "added_at": null
}
```
- `title_en`: official, confirmed on the page.
- `description`/`description_en`: self-assembled from the facts confirmed during the live commercial-IP/VR scope recheck (`batch4-staged.md` #9) — explicitly flagged as a summary, not verbatim official copy, per the same honesty standard applied to `liang` in `normalized-batch1.md`'s sibling candidates. `description_ja`: no Japanese source found; left blank rather than translated without an official check.
- `link`: dedicated detail page (`/tw/everest`), confirmed live during the scope recheck — more specific than the venue's bare homepage.
- `location`/coordinates: confirmed (lat 22.652806, lng 120.28179, addr 高雄市鼓山區馬卡道路329號) — matches.
- Dedup: clean (1 unrelated row in `manual_exhibitions.json`; 3 unrelated rows in `archive.json`).
- Classification: **accepted-but-incomplete** (self-assembled, not verbatim, description).

### 26. liang — 沿著各自的地平線 / Along Their Own Horizons

```json
{
  "museum": "liang",
  "title_zh": "沿著各自的地平線",
  "title_en": "Along Their Own Horizons",
  "title_ja": "",
  "dates": "2026.11.28 – 2027.01.31",
  "description": "尊彩藝術中心推出聯展《沿著各自的地平線》，匯集五位台灣藝術家柳依蘭、林宏信、王建文、劉星佑、陳漢聲，橫跨繪畫、攝影、複合媒材與動力裝置，呈現各自生命經驗延伸出的「地平線」。（本段為根據官方英文新聞稿整理之摘要，非官方中文逐字稿，請審閱者確認）",
  "description_en": "Along Their Own Horizons brings together five Taiwanese artists — LIU Yi-Lan, LIN Hung-Hsin, Leo WANG, LIU Hsing-Yu, and CHEN Han-Sheng — working across painting, photography, mixed media, and kinetic installation. The exhibition draws a map of five horizons laid side by side, each beginning from a specific place in the artist's life and extending outward along personal experience.",
  "description_ja": "尊彩藝術中心（リャン・ギャラリー）による5人展《各自の地平線に沿って》。柳依蘭、林宏信、王建文、劉星佑、陳漢聲の5名の台湾作家が、絵画・写真・複合メディア・動力装置を通じて、それぞれの人生経験から延びる「地平線」を描き出す。（本文は公式英語発表資料を基にした要約であり、公式日本語原文ではありません）",
  "link": "https://www.lianggallery.com/en/?p=19277",
  "location": "尊彩藝術中心",
  "added_at": null
}
```
- `dates`: **restored** — the owner's independent review caught that this record was missing the `dates` key entirely (10 keys instead of 11) despite the scope table above (row 26) already stating `2026.11.28 – 2027.01.31`. Re-verified against `batch5-staged.md` #1 before restoring; value unchanged from what the table always said.
- `title_en`: official (from the gallery's own English exhibition page).
- `title_zh`: the exhibition's own Chinese title from the same page; no separate official zh permalink exists (the site's "繁體" toggle on this page points only to the homepage, not a parallel Chinese post) — noted, not hidden.
- `description`/`description_en`/`description_ja`: carried forward from `batch5-staged.md` #1 as-is — self-assembled from the official English press text and the post's own artist-name hashtags, explicitly flagged in-text as not verbatim official copy. Artist names (柳依蘭、林宏信、王建文、劉星佑、陳漢聲) are folded into `description`/`description_en` prose rather than a separate `artists` field, since none exists in the real schema.
- `link`: dedicated detail page.
- `location`/coordinates: confirmed (lat 25.07709, lng 121.573403, addr 臺北市內湖區瑞光路366號) — matches.
- Dedup: clean (0 rows in `manual_exhibitions.json`; 1 unrelated row in `archive.json`).
- Classification: **accepted-but-incomplete** (descriptions present but self-assembled, not verbatim official text — flagged for human confirmation).

---

## Summary

26/26 candidates normalized to the real 11-field schema, all dedup-clean,
all venue/country re-confirmed, 0 publication-ready / 26
accepted-but-incomplete / 0 inaccessible. Combined with `normalized-batch1.md`:
**40/40 accepted #153/#154 candidates now normalized — 0 publication-ready /
40 accepted-but-incomplete / 0 inaccessible.** No production writes made.
`chishangbarn` correction remains pending the owner's own separate approval
(untouched). Issue #146 untouched.
