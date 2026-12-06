# #153 Normalized Batch 1 — Dec 13–27, 2026 window (review-only)

## Why this file exists

An independent reviewer parsed all 42 records staged across `batch1-staged.md`
through `batch5-staged.md` against the **current production schema**
(`manual_exhibitions.json` on `main`, confirmed live: exactly 11 fields —
`museum, title_zh, title_en, title_ja, description, description_en,
description_ja, dates, link, location, added_at`). Findings, independently
re-verified before acting on them:

- None of the 42 staged records has all 11 nonempty fields.
- 41/42 missing `title_ja`, 41/42 missing `description_ja`, 31/42 missing
  `added_at`, 11/42 missing `location`.
- Batches 4–5 introduce `artists` and `status` keys that **do not exist** in
  the real schema (confirmed by direct inspection of `main`'s
  `manual_exhibitions.json`) — these must be dropped, with artist names
  folded into `description` prose instead, matching how batches 1–3 already
  did it.
- `added_at` values in batches 4–5 (`"2026-12-06T00:00:00+09:00"`, i.e.
  today's date) are fabricated placeholders, not real publication timestamps.

This file is the **first normalized, schema-conformant, review-only pass**
responding to that review: every "✅ Accepted" candidate across all 5 batch
files whose confirmed end date falls within **Dec 13–27, 2026 inclusive**,
re-expressed in the real 11-field schema, with explicit labeling of every
gap instead of silent omission or fabrication.

**This file does not replace or edit `batch1-staged.md` through
`batch5-staged.md`** — those remain as-is. It also does **not** write to
`manual_exhibitions.json`, `archive.json`, or `museums_master.json`. Review-only,
same as every prior #153 pass.

## Arithmetic correction

The review's own count is the correct one: **75 titles / 74 rows minus 4
known prior exclusions = 71**, which is exactly what batches 1–5 covered.
Earlier shorthand in this branch's history ("74 minus 3") was off by one
exclusion and should be treated as superseded by this 71 figure.

## Scope of this pass

14 candidates total — the 7 the orchestrator had already identified from
batch1, the 3 named from batch5, **plus 4 additional in-window candidates
found by scanning all 5 files directly** that were not in the orchestrator's
starter list: `moca`'s Kuandu Animation Festival tie-in (batch2), and
`pingtung`'s 版同造化 / `onestation` / `ntuamuseum` (batch4).

| # | museum | title_zh | dates | source batch | classification |
|---|---|---|---|---|---|
| 1 | xinyingculture | 疊憶之痕—林煊哲創作個展 | 2026.11.27 – 2026.12.13 | batch1 #5 | accepted-but-incomplete |
| 2 | galeriepierre | 《極境．向光》吳春山極地攝影愛心義賣展 | 2026.12.05 – 2026.12.26 | batch1 #6 | accepted-but-incomplete |
| 3 | 99dac | 2026王忠龍創作個展 | 2026.11.07 – 2026.12.26 | batch1 #7 | accepted-but-incomplete |
| 4 | xinbangallery | 凝視日常— 王慶成、簡川特雙個展 | 2026.11.27 – 2026.12.27 | batch1 #8 | accepted-but-incomplete |
| 5 | nhclac | 星空–天目熒星品牌創作展 | 2026.12.02 – 2026.12.27 | batch1 #9 | accepted-but-incomplete |
| 6 | yiriarts | Menilik Pernik：雙個展 | 2026.11.21 – 2026.12.27 | batch1 #10 | accepted-but-incomplete |
| 7 | redgold | 一鯨落萬物生：蕭珮宜個展 | 2026.11.14 – 2026.12.27 | batch1 #11 | accepted-but-incomplete |
| 8 | moca | 2026關渡國際動畫節X台北當代藝術館─藝術串聯計劃 | 2026.11.14 – 2026.12.13 | batch2 #1 (NEW, not in starter list) | accepted-but-incomplete |
| 9 | pingtung | 版同造化：陳國展特展 | 2026.09.24 – 2026.12.20 | batch4 #3 (NEW, not in starter list) | accepted-but-incomplete |
| 10 | onestation | 風動有時－周伸芳個展 | 2026.11.29 – 2026.12.26 | batch4 #5 (NEW, not in starter list) | accepted-but-incomplete |
| 11 | ntuamuseum | 博物館即劇場 - 全場入戲 | 2026.10.28 – 2026.12.19 | batch4 #10 (NEW, not in starter list) | accepted-but-incomplete |
| 12 | ocac | Do you know how good it feels? | 2026.12.06 – 2026.12.13 | batch5 #8 | accepted-but-incomplete |
| 13 | artemin | 觀看的見證 / Witness of Seeing | 2026.11.28 – 2026.12.26 | batch5 #3 | accepted-but-incomplete |
| 14 | guirenculture | 美之映象--海映森林油畫協會會員聯展 | 2026.11.27 – 2026.12.20 | batch5 #10 | accepted-but-incomplete |

**Tri-state breakdown: 0 publication-ready / 14 accepted-but-incomplete / 0
inaccessible.** Every candidate is genuinely in-scope, in-window, venue- and
date-confirmed, and dedup-clean — but every single one is missing at least
`title_ja`/`description_ja` (no official Japanese source was found for any
of the 14, and no editorial translation was attempted in this pass to avoid
presenting unsourced text as sourced), so none qualifies as fully
gap-free. This is the expected, honest outcome of applying the schema
strictly rather than a quality problem introduced by this pass.

---

## Dedup verification (new surface checked)

Each batch file self-reported dedup against `manual_exhibitions.json` only.
This pass additionally checked **`archive.json`** (confirmed to exist on
`main` with the same 11-field schema) and **every `<museum_id>_manual.json`
file on `main`** for the 14 venues involved. Only one of the 14 venues has a
dedicated manual file: `pingtung_manual.json` (6 rows, none overlapping with
版同造化：陳國展特展). The other 13 venues have no `<id>_manual.json` file at
all. Result: **all 14 candidates are dedup-clean** against
`manual_exhibitions.json`, `archive.json`, and `pingtung_manual.json`. Two
venues (`moca`, `pingtung`, `ntuamuseum`, `guirenculture`) have existing,
different-titled rows in `manual_exhibitions.json` with overlapping or
adjacent date ranges — confirmed in each case below to be a genuinely
different, concurrently-running exhibition, not a duplicate.

---

## Normalized records

### 1. xinyingculture — 疊憶之痕—林煊哲創作個展

```json
{
  "museum": "xinyingculture",
  "title_zh": "疊憶之痕—林煊哲創作個展",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.11.27 – 2026.12.13",
  "link": "https://xinying-culture.tainan.gov.tw/?inter=activity&id=6&did=945",
  "location": "新營文化中心第二畫廊",
  "added_at": null
}
```
- `link`: individual exhibition detail page (not a fallback).
- `title_en`/`description`/`description_en`: no official source found; left
  blank, not fabricated.
- `title_ja`/`description_ja`: no official ja source; translation not yet
  done.
- `location`/coordinates: confirmed against `museums_master.json`
  (lat 23.3085546, lng 120.3158922, addr 730臺南市新營區中正路23號) — matches.
- `added_at`: to be set at actual publication time, not now.
- Dedup: clean (0 existing rows for this venue in `manual_exhibitions.json`
  or `archive.json`; no `<id>_manual.json` file exists).
- Classification: **accepted-but-incomplete** (missing `description`,
  `title_en`, `title_ja`/`description_ja`).

### 2. galeriepierre — 《極境．向光》吳春山極地攝影愛心義賣展

```json
{
  "museum": "galeriepierre",
  "title_zh": "《極境．向光》吳春山極地攝影愛心義賣展",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.12.05 – 2026.12.26",
  "link": "https://www.instagram.com/gp_group1990/",
  "location": "臻品藝術中心 Galerie Pierre",
  "added_at": null
}
```
- `link`: **fallback** — no dedicated post permalink was located; this is
  the venue's Instagram account homepage (its only official web presence),
  not an individual post. Labeled explicitly, not presented as an
  individual link.
- `title_en`: no official English title exists (Chinese-only usage by the
  venue itself).
- `title_ja`/`description_ja`: no official ja source; translation not yet
  done.
- `location`/coordinates: confirmed (lat 24.1524936, lng 120.6624007, addr
  台中市西區忠誠街35號) — matches; venue/country cross-check clean.
- `added_at`: to be set at actual publication time, not now.
- Dedup: clean.
- Classification: **accepted-but-incomplete** (fallback link, missing
  `description`, `title_ja`/`description_ja`).

### 3. 99dac — 2026王忠龍創作個展

```json
{
  "museum": "99dac",
  "title_zh": "2026王忠龍創作個展",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.11.07 – 2026.12.26",
  "link": "https://99dac.com/exhibition-detail.php?id=259",
  "location": "九十九度藝術中心",
  "added_at": null
}
```
- `link`: individual exhibition detail page (not a fallback).
- `title_en`: no official English title found.
- `title_ja`/`description_ja`: no official ja source; translation not yet
  done.
- `location`/coordinates: confirmed (lat 25.116307, lng 121.5053863, addr
  台北市北投區承德路七段286號1樓) — matches.
- `added_at`: to be set at actual publication time, not now.
- Dedup: existing `99dac` row in `manual_exhibitions.json`
  (2026陶瓷雙人展－林振龍、黃玉英, 2026.11.14–2026.12.19) is a **different**,
  concurrently-running exhibition — not a duplicate.
- Classification: **accepted-but-incomplete**.

### 4. xinbangallery — 凝視日常— 王慶成、簡川特雙個展

```json
{
  "museum": "xinbangallery",
  "title_zh": "凝視日常— 王慶成、簡川特雙個展",
  "title_en": "Gazing at the Everyday Life — Dual solo exhibition",
  "title_ja": "",
  "description": "新板藝廊位於國鼎大樓3樓，隸屬於新北市政府文化局，是隱身於高樓林立之板橋區的城市藝文空間。《凝視日常— 王慶成、簡川特雙個展》展出時間11/27~12/27｜09:00－17:00（12/7、12/25休館）。藝術家：王慶成、簡川特。",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.11.27 – 2026.12.27",
  "link": "https://www.facebook.com/newtaipei.gallery/",
  "location": "新板藝廊",
  "added_at": null
}
```
- `title_en`: official English title found on the venue's own post
  ("Gazing at the Everyday Life — Dual solo exhibition"), but the artist-name
  **romanizations** (Wang Ching-cheng / Jian Chuan-te) are unconfirmed
  best-effort, not sourced from an official English-script document —
  flagged, not asserted as official, and kept out of the `title_en`/
  `description_en` fields to avoid presenting a guess as sourced.
  Artist names folded into `description` in Chinese only, per schema (no
  `artists` field exists).
- `link`: **fallback** — Facebook page timeline, no stable individual post
  permalink was captured in the originating pass.
- `title_ja`/`description_ja`: no official ja source; translation not yet
  done.
- `location`/coordinates: confirmed (lat 25.01472, lng 121.467015, addr
  新北市板橋區漢生東路166號3樓（國鼎大樓）) — matches.
- `added_at`: to be set at actual publication time, not now.
- Dedup: clean.
- Classification: **accepted-but-incomplete** (fallback link; romanized
  artist names unconfirmed; missing `description_en`/ja fields).

### 5. nhclac — 星空–天目熒星品牌創作展

```json
{
  "museum": "nhclac",
  "title_zh": "星空–天目熒星品牌創作展",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.12.02 – 2026.12.27",
  "link": "https://event.culture.tw/mocweb/reg/NHCLAC/Detail.init.ctr?actId=60125",
  "location": "國立新竹生活美學館",
  "added_at": null
}
```
- `link`: individual exhibition detail page (not a fallback).
- `title_en`: no official English title found.
- `title_ja`/`description_ja`: no official ja source; translation not yet
  done.
- `location`/coordinates: confirmed (lat 24.8030224, lng 120.9671736, addr
  新竹市東區武昌街110號) — matches.
- `added_at`: to be set at actual publication time, not now.
- Dedup: existing `nhclac` row in `manual_exhibitions.json`
  (【（住）在山裡看山】林瑋詩個展, 2026.12.02–2026.12.27) is a **different**
  title — not a duplicate.
- Classification: **accepted-but-incomplete**.

### 6. yiriarts — Menilik Pernik：雙個展

```json
{
  "museum": "yiriarts",
  "title_zh": "Menilik Pernik：雙個展",
  "title_en": "Menilik Pernik",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.11.21 – 2026.12.27",
  "link": "https://yiriarts.com.tw/exhibitions/236-menilik-pernik/",
  "location": "YIRI ARTS",
  "added_at": null
}
```
- Title is already Latin-script (Indonesian) at the source — `title_en`
  reflects the venue's own usage, not a translation.
- `link`: individual exhibition detail page (not a fallback).
- `title_ja`/`description_ja`: no official ja source; translation not yet
  done.
- `location`/coordinates: confirmed (lat 25.041748, lng 121.54827, addr 台北市
  大安區忠孝東路四段56巷6弄5號) — matches.
- `added_at`: to be set at actual publication time, not now.
- Dedup: existing 3 `yiriarts` rows in `manual_exhibitions.json` are all
  different titles — not a duplicate.
- Classification: **accepted-but-incomplete** (missing `description`
  entirely, ja fields).

### 7. redgold — 一鯨落萬物生：蕭珮宜個展

```json
{
  "museum": "redgold",
  "title_zh": "一鯨落萬物生：蕭珮宜個展",
  "title_en": "A Whale Falls, And All Things Thrive: Solo Exhibition of Hsiao Pei-i",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.11.14 – 2026.12.27",
  "link": "https://www.redgoldfineart.com/exhibit_info/20660",
  "location": "赤粒藝術 Red Gold Fine Art",
  "added_at": null
}
```
- `title_en`: official, sourced from the venue's own page title.
- `link`: individual exhibition detail page (not a fallback).
- `title_ja`/`description_ja`: no official ja source; translation not yet
  done.
- `location`/coordinates: confirmed (lat 25.039821, lng 121.544942, addr 台北市
  大安區大安路一段116巷15號1樓) — matches.
- `added_at`: to be set at actual publication time, not now.
- Dedup: clean (`archive.json` has an older, unrelated, already-expired
  `redgold` row — not a conflict).
- Classification: **accepted-but-incomplete** (missing `description`
  entirely, ja fields).

### 8. moca — 2026關渡國際動畫節X台北當代藝術館─藝術串聯計劃

```json
{
  "museum": "moca",
  "title_zh": "2026關渡國際動畫節X台北當代藝術館─藝術串聯計劃",
  "title_en": "",
  "title_ja": "",
  "description": "MoCA Video：關渡國際動畫節與台北當代藝術館跨館串聯動畫放映計劃。",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.11.14 – 2026.12.13",
  "link": "https://www.moca.taipei",
  "location": "台北當代藝術館",
  "added_at": null
}
```
- **Not in the orchestrator's starter list** — found by scanning batch2
  directly.
- Format note (carried from batch2): this is a video-wall animation
  screening tied to the Kuandu International Animation Festival
  cross-promotion, not a standard gallery-hang exhibition — tentatively
  in-scope as the museum's own listed program, flagged for reviewer
  confirmation of format fit.
- `link`: **fallback** — generic venue homepage, no dedicated exhibition-page
  URL was captured.
- `title_en`: not found.
- `title_ja`/`description_ja`: no official ja source; translation not yet
  done.
- `location`/coordinates: confirmed (lat 25.050781, lng 121.518965, addr 臺北市
  大同區長安西路39號) — matches.
- `added_at`: to be set at actual publication time, not now.
- Dedup: existing `moca` row in `manual_exhibitions.json` (美術館之後,
  2026.09.19–2026.12.31) is a different, concurrently-running exhibition —
  not a duplicate.
- Classification: **accepted-but-incomplete** (fallback link; format-fit
  flagged for reviewer).

### 9. pingtung — 版同造化：陳國展特展

```json
{
  "museum": "pingtung",
  "title_zh": "版同造化：陳國展特展",
  "title_en": "",
  "title_ja": "",
  "description": "藝術家陳國展特展。",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.09.24 – 2026.12.20",
  "link": "https://www.cultural.pthg.gov.tw/pt1936/Default.aspx",
  "location": "屏東縣立美術館",
  "added_at": null
}
```
- **Not in the orchestrator's starter list** — found by scanning batch4
  directly.
- `link`: **fallback** — generic venue homepage (`pt1936/Default.aspx`), no
  dedicated exhibition-page URL was captured.
- Artist name (陳國展) folded into `description` in Chinese; no `artists`
  field exists in the real schema (batch4's own staged shape incorrectly
  carried one — dropped here).
- `title_en`: not found.
- `title_ja`/`description_ja`: no official ja source; translation not yet
  done.
- `location`/coordinates: confirmed (lat 22.674869, lng 120.489973, addr
  屏東縣屏東市菸廠路1號) — matches.
- `added_at`: batch4 had fabricated this as `"2026-12-06T00:00:00+09:00"`
  (today's date) — corrected here to null, to be set at actual publication
  time.
- Dedup: 2 existing `pingtung` rows in `manual_exhibitions.json`/
  `pingtung_manual.json` are different titles with non-overlapping or
  distinct scope — not duplicates.
- Classification: **accepted-but-incomplete** (fallback link, missing
  `description`/`title_en`/ja fields).

### 10. onestation — 風動有時－周伸芳個展

```json
{
  "museum": "onestation",
  "title_zh": "風動有時－周伸芳個展",
  "title_en": "",
  "title_ja": "",
  "description": "藝術家周伸芳個展。",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.11.29 – 2026.12.26",
  "link": "https://www.facebook.com/onewetland",
  "location": "藝站 One Station",
  "added_at": null
}
```
- **Not in the orchestrator's starter list** — found by scanning batch4
  directly.
- `link`: **fallback** — Facebook page, no dedicated post permalink was
  captured.
- Artist name (周伸芳) folded into `description`; `artists`/`status` fields
  dropped (not part of real schema).
- `title_ja`/`description_ja`: no official ja source; translation not yet
  done.
- `location`/coordinates: confirmed (lat 24.763127, lng 120.913874, addr 新竹市
  香山車站前側) — matches.
- `added_at`: corrected from batch4's fabricated today's-date value to null.
- Dedup: existing `onestation` row is in `archive.json` only (older,
  already-expired exhibition) — not a conflict.
- Note (carried from batch4): the same Messenger-leakage pattern observed on
  this page's full-page text extraction was not reproduced here, noted only
  for transparency.
- Classification: **accepted-but-incomplete**.

### 11. ntuamuseum — 博物館即劇場 - 全場入戲

```json
{
  "museum": "ntuamuseum",
  "title_zh": "博物館即劇場 - 全場入戲",
  "title_en": "",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.10.28 – 2026.12.19",
  "link": "https://museum.ntua.edu.tw",
  "location": "國立臺灣藝術大學有章藝術博物館",
  "added_at": null
}
```
- **Not in the orchestrator's starter list** — found by scanning batch4
  directly.
- `link`: **fallback** — generic venue homepage, no dedicated exhibition-page
  URL was captured.
- `title_en`: not found. No artists were identified in the originating pass
  either (batch4's own record left `artists: []`).
- `title_ja`/`description_ja`: no official ja source; translation not yet
  done.
- `location`/coordinates: confirmed (lat 25.0060786, lng 121.4488318, addr
  新北市板橋區大觀路一段59號) — matches.
- `added_at`: corrected from batch4's fabricated today's-date value to null.
- Dedup: existing `ntuamuseum` row in `manual_exhibitions.json`
  (【2026第九屆「古漕新韻」海峽兩岸青年文化藝術匯】, 2026.11.30–2026.12.13) is a
  different, concurrently-running exhibition — not a duplicate.
- Classification: **accepted-but-incomplete** (fallback link, missing
  `description`/`title_en`/ja fields).

### 12. ocac — Do you know how good it feels?

```json
{
  "museum": "ocac",
  "title_zh": "Do you know how good it feels?",
  "title_en": "Do you know how good it feels?",
  "title_ja": "",
  "description": "《ART'S FINEST 超級藝術總動員》節目最終獎項為舉辦個人展覽的機會，優勝者將首度公開展出全新作品，本次個展由《ART'S FINEST》與打開-當代藝術工作站共同策劃呈現。優勝藝術家姓名主辦單位尚未公布。",
  "description_en": "The grand prize of ART'S FINEST is a solo exhibition. The soon-to-be-announced winner is premiering their work at an exhibition titled \"Do you know how good it feels?\", organized by ART'S FINEST in collaboration with OCAC. The winning artist's name has not yet been disclosed by the organizer.",
  "description_ja": "",
  "dates": "2026.12.06 – 2026.12.13",
  "link": "https://www.facebook.com/opencontemporary/posts/pfbid0JYdTGxHpy5mn6yYYwQY5yMXhAf58EPvq2mnxQWvccqMH3VqLa7GEMgMjPN3K93oxl",
  "location": "打開-當代藝術工作站",
  "added_at": null
}
```
- `link`: **individual Facebook post permalink** (not a fallback) — OCAC's
  own `ocac.com.tw` returned a Cloudflare 522 timeout twice; Facebook stood
  in as the venue's own first-party source.
- Artist name genuinely **undisclosed by the organizer** (timed-reveal
  competition format) — this is not a research gap, flagged for the
  reviewer to fill in once announced, not left blank by omission.
- `title_ja`/`description_ja`: no official ja source; translation not yet
  done.
- `location`/coordinates: confirmed (lat 25.0589067, lng 121.5129167, addr
  台北市大同區甘州街25號) — matches.
- `added_at`: corrected from batch5's fabricated today's-date value to null.
- Dedup: clean (`archive.json` has an older, unrelated, already-expired
  `ocac` row — not a conflict).
- Privacy note (carried from batch5): private Messenger content visible in
  a page capture during this venue's research was not copied anywhere;
  noted only for transparency.
- Classification: **accepted-but-incomplete** — the strongest candidate in
  this batch (individual link, real bilingual description), but still
  short of publication-ready: missing `title_ja`/`description_ja`, and
  `artists` cannot be populated until the organizer announces the winner.

### 13. artemin — 觀看的見證 / Witness of Seeing

```json
{
  "museum": "artemin",
  "title_zh": "觀看的見證",
  "title_en": "Witness of Seeing",
  "title_ja": "",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.11.28 – 2026.12.26",
  "link": "https://www.artemingallery.com/portfolio-item/the-undercurrent-object-witness-of-seeing/",
  "location": "Artemin Gallery",
  "added_at": null
}
```
- `link`: individual exhibition detail page (not a fallback).
- `title_en`: official, from the detail page's own title.
- Description was **not fully re-extracted** in the originating batch5
  pass — self-acknowledged there as a placeholder gap, carried forward
  honestly here as empty rather than inventing text.
- `title_ja`/`description_ja`: no official ja source; translation not yet
  done.
- `location`/coordinates: confirmed (lat 25.0925825, lng 121.5226164, addr
  台北市士林區基河路251巷32號1樓) — matches.
- `added_at`: corrected from batch5's fabricated today's-date value to null.
- Dedup: clean (`archive.json` has 2 older, unrelated, already-expired
  `artemin` rows — not a conflict).
- Classification: **accepted-but-incomplete** (missing `description`
  entirely — a known, previously-flagged gap, not new).

### 14. guirenculture — 美之映象--海映森林油畫協會會員聯展

```json
{
  "museum": "guirenculture",
  "title_zh": "美之映象--海映森林油畫協會會員聯展",
  "title_en": "",
  "title_ja": "",
  "description": "海映森林油畫協會的成員背景各異，卻都著迷於油彩的溫度與厚度。藉著油彩的堆疊，在調色盤上反覆試探，在光影間捕捉瞬間，把生活的片段、情感的起伏，一筆一劃遊走於畫布。畫畫於我們，不只是表達也是沉澱—讓人安靜、專注、愉悅，也讓視野不知不覺變得更寬。",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.11.27 – 2026.12.20",
  "link": "https://gueirencultural.tainan.gov.tw/calendar/31Q7TrKYVLZt",
  "location": "歸仁文化中心",
  "added_at": null
}
```
- `link`: individual exhibition detail page (not a fallback).
- `title_en`: no official English title found.
- `title_ja`/`description_ja`: no official ja source; translation not yet
  done (the existing `description` is real, sourced Chinese text — not a
  placeholder).
- `location`/coordinates: confirmed (lat 22.9640771, lng 120.2980553, addr
  711臺南市歸仁區信義南路78號) — matches.
- `added_at`: corrected from batch5's fabricated today's-date value to null.
- Dedup: existing `guirenculture` row in `manual_exhibitions.json`
  (影像背後的真相－高雄市影之路攝影藝術學會會員聯展, same date range) confirmed
  as a **different**, concurrently-running exhibition in a different
  gallery room — not a duplicate.
- Classification: **accepted-but-incomplete** (missing `title_en`/ja
  fields only — closest to publication-ready besides `ocac`).

---

## Additional findings beyond this pass's scope (flagged, not resolved)

1. **Near-miss, correctly excluded**: `ffffff`'s 《壁癌像狗》鄒享想個展 (batch4
   #1) ends **2026.12.28** — one day outside the Dec 13–27 window. Confirmed
   excluded correctly; mentioned here only because it is close enough to be
   worth double-checking if the window is ever adjusted.
2. **Two additional commercial-IP scope questions at `pingtung`**, beyond
   the single `nwac` VR-exhibition scope question the orchestrator had
   already flagged (which this pass leaves unresolved, as instructed):
   `pingtung`'s 七龍珠 英雄崛起-屏東 (a licensed Dragon Ball exhibition,
   2026-12-30 – 2027-04-11) and 臺灣原創IP冒險特展：秘境嘉年華 (literally
   titled "Taiwan Original IP Adventure Exhibition", 2026-12-30 –
   2027-09-12). Both are outside this batch's Dec 13–27 window, so neither
   is included or resolved here — flagged for whoever scopes the next pass
   on commercial-IP/licensed-character exhibitions generally.
3. **Unresolved heading/summary discrepancy in `batch3-staged.md`**: the
   file's own section headings place `tmofa_kids`'s 巴魯巴的謎題 under
   "REJECTED — confirmed venue mismatch" and `ntm`'s Tnunan item under
   "FLAGGED — master-data or venue-creation question", but an earlier
   task-notification summarizing this same batch's completion stated the
   opposite pairing (`tmofa_kids` flagged as a master-data address bug,
   Tnunan rejected). This is a genuine inconsistency between the file's own
   headings and a prior summary of it. None of the 4 items involved
   (`ntm`'s 時代的訊號, `ntm`'s Tnunan, `chinigallery`'s 霍剛, `tmofa_kids`'s
   巴魯巴的謎題) are in this batch's Dec 13–27 window, so it does not affect
   this pass's output — flagged for a future pass to reconcile which
   bucket each item actually belongs in.

## Standing constraints respected

No writes to `manual_exhibitions.json`, `archive.json`, or
`museums_master.json`. No scraper restarts or access-control bypasses. No
paid API calls. Issue #146 untouched. `chishangbarn` untouched (still
awaiting the owner's own explicit approval). `scripts/exhibition_identity_*`,
`tests/test_exhibition_identity_*`, and the `research/identity-creation-
evidence-gate` (#157) branch untouched. No private/Messenger content was
copied into this file — only the existing transparency notes already made
in the originating batches were carried forward.
