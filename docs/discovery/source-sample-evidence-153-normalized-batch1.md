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
| 6 | yiriarts | Menilik Pernik：雙個展 | 2026.11.21 – 2026.12.27 | batch1 #10 | **flagged** (own source page says the venue is "YIRI Jakarta," not the Taipei location tracked under this id — owner call needed) |
| 7 | redgold | 一鯨落萬物生：蕭珮宜個展 | 2026.11.14 – 2026.12.27 | batch1 #11 | accepted-but-incomplete |
| 8 | moca | 2026關渡國際動畫節X台北當代藝術館─藝術串聯計劃 | 2026.11.14 – 2026.12.13 | batch2 #1 (NEW, not in starter list) | accepted-but-incomplete |
| 9 | pingtung | 版同造化：陳國展特展 | 2026.09.24 – 2026.12.20 | batch4 #3 (NEW, not in starter list) | accepted-but-incomplete |
| 10 | onestation | 風動有時－周伸芳個展 | 2026.11.29 – 2026.12.26 | batch4 #5 (NEW, not in starter list) | accepted-but-incomplete |
| 11 | ntuamuseum | 博物館即劇場 - 全場入戲 | 2026.10.28 – 2026.12.19 | batch4 #10 (NEW, not in starter list) | accepted-but-incomplete |
| 12 | ocac | Do you know how good it feels? | 2026.12.06 – 2026.12.13 | batch5 #8 | accepted-but-incomplete |
| 13 | artemin | 觀看的見證 / Witness of Seeing | 2026.11.28 – 2026.12.26 | batch5 #3 | accepted-but-incomplete |
| 14 | guirenculture | 美之映象--海映森林油畫協會會員聯展 | 2026.11.27 – 2026.12.20 | batch5 #10 | accepted-but-incomplete |

**Tri-state breakdown (this pass): 0 publication-ready / 13
accepted-but-incomplete / 1 flagged / 0 rejected / 0 inaccessible.** All 14
candidates now have editorial zh/en/ja titles and descriptions filled in
(grounded in verified source facts, explicitly labeled official vs.
editorial per record), closing the earlier "every record missing
title_ja/description_ja" gap from the prior pass. `yiriarts` (#6) was
reclassified from accepted-but-incomplete to **flagged** this pass: its own
source page names the venue as "YIRI Jakarta," not the Taipei location
tracked under this id in `museums_master.json` — a genuine venue/scope
question held for the owner's own call, not decided unilaterally. None of
the 14 is publication-ready yet, since `added_at` is intentionally still
null pending actual manual copy-in for every record (the validator's own
`content_ready` definition requires it non-null).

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
  "title_en": "Traces of Layered Memory — 林煊哲 Solo Exhibition",
  "title_ja": "重なる記憶の痕—林煊哲個展",
  "description": "林煊哲創作個展《疊憶之痕》，以「疊憶」手法探討「行跡」與「印象」，呈現經身體經驗塑形的風景與創作中疊加的想像層次，試圖跳脫傳統風景畫框架，將自然視為「行跡」與「個人訊號」的集合，探討情感脈絡、記憶延續，及人與環境關係的流動。",
  "description_en": "Lin Hsuan-che's solo exhibition Traces of Layered Memory uses a layered-memory approach to explore \"traces of movement\" and \"impressions,\" presenting landscapes shaped by bodily experience overlaid with imagined, utopian layers added during creation. The artist treats nature as a collection of traces and personal signals, moving beyond conventional landscape painting to explore emotional continuity, memory, and the shifting relationship between people and their environment.",
  "description_ja": "林煊哲個展《疊憶之痕（重なる記憶の痕）》は、「行跡」と「印象」を「疊憶」という手法で描き出す。身体的経験が形づくる風景に、創作過程で加えられた理想郷的な層が重なる。自然を単なる風景ではなく「行跡」と「個人的信号」の集積として捉え、従来の風景画の枠組みを超えようとする試みである。感情の連なり、記憶の継続性、人と環境の関係の変化を主題とする。",
  "dates": "2026.11.27 – 2026.12.13",
  "link": "https://xinying-culture.tainan.gov.tw/?inter=activity&id=6&did=945",
  "location": "新營文化中心第二畫廊",
  "added_at": null
}
```
- `link`: individual exhibition detail page (not a fallback).
- `title_en`/`title_ja`: **editorial translation**, not official — the venue's
  page has no English or Japanese title. Artist name 林煊哲 kept in Chinese
  characters within both (not romanized), since no official romanization
  was found anywhere on the source; inventing one would misrepresent it as
  sourced.
- `description`/`description_en`/`description_ja`: re-verified directly
  against the venue's own activity page this pass (live-fetched, not
  carried forward from a prior placeholder). `description` is a factual
  summary in the venue's own words/concepts, not a verbatim quote;
  `description_en`/`description_ja` are editorial translations of that
  summary, grounded in the same source, not official text. (Review note,
  not public copy: the public field originally carried a trailing
  reviewer-facing parenthetical — "this paragraph is a summary... please
  reviewer confirm" — stripped from the public field this pass per the
  owner's note that process/review commentary must stay out of the
  published-facing fields.)
- `location`/coordinates: confirmed against `museums_master.json`
  (lat 23.3085546, lng 120.3158922, addr 730臺南市新營區中正路23號) — matches.
- `added_at`: to be set at actual publication time, not now.
- Dedup: clean (0 existing rows for this venue in `manual_exhibitions.json`
  or `archive.json`; no `<id>_manual.json` file exists).
- Classification: **accepted-but-incomplete** (all fields now filled via
  editorial translation/summary, grounded in a re-verified official
  source; still not publication-ready pending reviewer sign-off).

### 2. galeriepierre — 《極境．向光》吳春山極地攝影愛心義賣展

```json
{
  "museum": "galeriepierre",
  "title_zh": "《極境．向光》吳春山極地攝影愛心義賣展",
  "title_en": "Toward the Light at the Pole's Edge — 吳春山 Charity Polar Photography Exhibition",
  "title_ja": "極地の光へ—吳春山チャリティー極地写真展",
  "description": "《極境．向光》為吳春山之極地攝影愛心義賣展。",
  "description_en": "Toward the Light at the Pole's Edge is 吳春山's exhibition of polar-region photography, presented by the venue itself as a charity sale (愛心義賣).",
  "description_ja": "《極境．向光》は、吳春山による極地写真の展覧会で、画廊自身が愛心義賣（チャリティー販売）として位置づけている。",
  "dates": "2026.12.05 – 2026.12.26",
  "link": "https://www.instagram.com/gp_group1990/",
  "location": "臻品藝術中心 Galerie Pierre",
  "added_at": null
}
```
- `link`: **fallback** — no dedicated post permalink was located; this is
  the venue's Instagram account homepage (its only official web presence),
  not an individual post. Labeled explicitly, not presented as an
  individual link. Re-attempted this pass; returned HTTP 429.
- `title_en`/`title_ja`: **editorial translation** of the Chinese title,
  not official — no official English or Japanese title exists (Chinese-only
  usage by the venue itself). Artist name 吳春山 kept in Chinese characters
  (not romanized), since no official romanization was found.
- `description`/`description_en`/`description_ja`: **rewritten this pass to
  remove unsupported specifics and reviewer-facing process commentary from
  the public fields.** The title itself says 極地攝影 ("polar-region
  photography") and 愛心義賣 ("charity sale") — both kept, since both are
  literally in the title. Everything beyond that (the prior pass's own
  added "(Antarctic/Arctic)" specific-pole claim, and the specific claim
  that proceeds are applied to a named public-welfare purpose) is **held,
  not asserted** — the title's 極地 does not itself specify Antarctic vs.
  Arctic, and no source beyond the title has been read to confirm how
  proceeds are used. The venue's Instagram page (its only official link)
  re-returned HTTP 429 on this pass, same as the prior pass — description
  genuinely cannot be expanded further without that access.
- `location`/coordinates: confirmed (lat 24.1524936, lng 120.6624007, addr
  台中市西區忠誠街35號) — matches; venue/country cross-check clean.
- `added_at`: to be set at actual publication time, not now.
- Dedup: clean.
- Classification: **accepted-but-incomplete** (fallback link unresolved;
  description genuinely thin due to Instagram access failure, not
  omitted by choice).

### 3. 99dac — 2026王忠龍創作個展

```json
{
  "museum": "99dac",
  "title_zh": "2026王忠龍創作個展",
  "title_en": "2026 王忠龍 Solo Exhibition",
  "title_ja": "2026王忠龍個展",
  "description": "《2026王忠龍創作個展》為藝術家王忠龍之個人創作展，於99°藝術中心展出，開幕日為11月7日15:00。",
  "description_en": "2026 王忠龍 Solo Exhibition is a solo exhibition by the artist 王忠龍 at 99° Art Center, opening November 7 at 15:00.",
  "description_ja": "《2026王忠龍創作個展》は、芸術家王忠龍による個展で、99°藝術中心にて開催、開幕は11月7日15:00。",
  "dates": "2026.11.07 – 2026.12.26",
  "link": "https://99dac.com/exhibition-detail.php?id=259",
  "location": "九十九度藝術中心",
  "added_at": null
}
```
- `link`: individual exhibition detail page (not a fallback).
- `title_en`/`title_ja`: **editorial translation**, not official — no
  official English or Japanese title exists. Artist name 王忠龍 kept in
  Chinese characters (not romanized), since no official romanization was
  found anywhere on the source.
- `title_ja`: **fixed this pass** — was `2026 王忠龍 個展` with English-style
  spaces around the name, a fragment that doesn't read as natural
  Japanese. Recompounded to `2026王忠龍個展` with no internal spaces,
  matching the house convention used throughout `manual_exhibitions.json`
  for every other `[年][名前]個展`-style title (e.g. `陳肇驊個展`,
  `倪灝個展`, `趙世琛個展` — none carry internal spaces).
- `description`/`description_en`/`description_ja`: genuinely sparse-source
  case — the venue's own page states only dates/opening time, no concept
  statement or medium description. Public fields rewritten this pass to
  state only those confirmed facts; the prior pass's own explanatory
  caveat ("the venue provides no further detail, so none is invented
  here") was reviewer-facing process commentary and has been removed from
  the public copy, not the underlying honesty — nothing beyond the
  venue's own stated facts is asserted.
- `location`/coordinates: confirmed (lat 25.116307, lng 121.5053863, addr
  台北市北投區承德路七段286號1樓) — matches.
- `added_at`: to be set at actual publication time, not now.
- Dedup: existing `99dac` row in `manual_exhibitions.json`
  (2026陶瓷雙人展－林振龍、黃玉英, 2026.11.14–2026.12.19) is a **different**,
  concurrently-running exhibition — not a duplicate.
- Classification: **accepted-but-incomplete** (fields filled via editorial
  translation/summary; source itself is thin on concept detail).

### 4. xinbangallery — 凝視日常— 王慶成、簡川特雙個展

```json
{
  "museum": "xinbangallery",
  "title_zh": "凝視日常— 王慶成、簡川特雙個展",
  "title_en": "Gazing at the Everyday Life — Dual solo exhibition",
  "title_ja": "日常を見つめる—二人展",
  "description": "新板藝廊位於國鼎大樓3樓，隸屬於新北市政府文化局，是隱身於高樓林立之板橋區的城市藝文空間。《凝視日常— 王慶成、簡川特雙個展》展出時間11/27~12/27｜09:00－17:00（12/7、12/25休館）。藝術家：王慶成、簡川特。",
  "description_en": "Xinban Gallery, on the 3rd floor of the Guoding Building, belongs to the New Taipei City Department of Cultural Affairs — an urban art space tucked among the high-rises of Banqiao District. Gazing at the Everyday Life — Dual Solo Exhibition, by 王慶成 and 簡川特, runs 11/27–12/27, 09:00–17:00 (closed 12/7 and 12/25).",
  "description_ja": "新板藝廊は國鼎大樓3階に位置し、新北市政府文化局に属する、板橋区の高層ビル群に紛れ込んだ都市型文化芸術空間である。《凝視日常—王慶成、簡川特雙個展（日常を見つめる—二人展）》の会期は11/27〜12/27、09:00〜17:00（12/7、12/25休館）。作家：王慶成、簡川特。",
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
- `title_ja`/`description_en`/`description_ja`: **editorial translation**
  of the already-confirmed `description`/official `title_en`, not official
  text in themselves. Artist names kept in Chinese characters throughout
  (not romanized), same reasoning as `title_en` above.
- `location`/coordinates: confirmed (lat 25.01472, lng 121.467015, addr
  新北市板橋區漢生東路166號3樓（國鼎大樓）) — matches.
- `added_at`: to be set at actual publication time, not now.
- Dedup: clean.
- Classification: **accepted-but-incomplete** (fallback link unresolved;
  romanized artist names still unconfirmed by design, kept in Chinese).

### 5. nhclac — 星空–天目熒星品牌創作展

```json
{
  "museum": "nhclac",
  "title_zh": "星空–天目熒星品牌創作展",
  "title_en": "Starry Sky — 天目熒星 Creative Exhibition",
  "title_ja": "星空—天目熒星 創作展",
  "description": "《星空–天目熒星品牌創作展》展出吳宗義老師以「天目熒星」釉燒創作之陶藝作品。此釉僅以氧化鐵為主要著色劑，經土、火與釉在燒製過程中交互作用，產生豐富層次與變化；於不同光線與角度下，釉面呈現多變色澐，吳宗義更將此技法延伸至碗形之外的大型瓶器創作。",
  "description_en": "Starry Sky — 天目熒星 Creative Exhibition presents ceramic work by 吳宗義 using the Tianmu-glimmering-star glaze, a technique relying solely on iron oxide as its coloring agent. The glaze's color comes from the interplay of clay, fire, and glaze during firing, producing layered, shifting effects that change under different light and viewing angles. 吳宗義 has also extended the technique beyond the traditional bowl form to large vases.",
  "description_ja": "《星空–天目熒星品牌創作展》は、吳宗義による「天目熒星」釉を用いた陶芸作品を展示する。この釉は酸化鉄のみを主な着色剤とし、土・火・釉薬の焼成中の相互作用により豊かな層と変化を生み出す。光と角度によって釉面の色合いは多様に変化し、吳宗義はこの技法を伝統的な碗の形を超え、大型の花瓶制作にも応用している。",
  "dates": "2026.12.02 – 2026.12.27",
  "link": "https://event.culture.tw/mocweb/reg/NHCLAC/Detail.init.ctr?actId=60125",
  "location": "國立新竹生活美學館",
  "added_at": null
}
```
- `link`: individual exhibition detail page (not a fallback).
- `title_en`/`title_ja`/`description_en`/`description_ja`: **editorial
  translation**, not official — the venue's page has no English or
  Japanese title/description. Artist/teacher name 吳宗義 kept in Chinese
  characters (not romanized), since no official romanization was found.
  The page's own dates field was blank; the `2026.12.02 – 2026.12.27`
  dates come from the originating batch's own confirmation, not
  re-derived from this page. (A trailing reviewer-facing parenthetical
  explaining this was stripped from the public `description` field this
  pass — the caveat now lives only here.)
- `location`/coordinates: confirmed (lat 24.8030224, lng 120.9671736, addr
  新竹市東區武昌街110號) — matches.
- `added_at`: to be set at actual publication time, not now.
- Dedup: existing `nhclac` row in `manual_exhibitions.json`
  (【（住）在山裡看山】林瑋詩個展, 2026.12.02–2026.12.27) is a **different**
  title — not a duplicate.
- Classification: **accepted-but-incomplete** (fields filled via editorial
  translation/summary, re-verified against the official page this pass).

### 6. yiriarts — Menilik Pernik：雙個展

```json
{
  "museum": "yiriarts",
  "title_zh": "Menilik Pernik：雙個展",
  "title_en": "Menilik Pernik",
  "title_ja": "メニリク・プルニック：二人展",
  "description": "《Menilik Pernik：雙個展》為時永駿與印尼藝術家Zuraisa之雙個展。印尼語「menilik」意指仔細觀看、觀察，「pernik」則指小物件、細節或裝飾。展覽探討日常習慣、物件與型態如何形塑記憶、身份與社會關係：時永駿從個人經驗與日記出發，將整理床鋪、與朋友用餐、旅行等日常行為轉化為視覺敘事；Zuraisa則以陶磁磚、裝飾與圖像探討歷史、身體、性別與社會地位，聚焦於印尼井里汶（Cirebon）地區，包括Ong Tien傳說及港邊女性之題材。",
  "description_en": "Menilik Pernik: Two Solo Exhibitions presents work by Shih Yung-chun (時永駿) and Indonesian artist Zuraisa. In Indonesian, \"menilik\" means to observe closely, and \"pernik\" refers to small objects, details, or ornaments. The show explores how everyday habits, objects, and patterns shape memory, identity, and social relationships: Shih Yung-chun draws on personal experience and diary entries about routines such as making the bed, eating with friends, and travel, turning them into visual narratives; Zuraisa works with ceramic tiles, ornament, and imagery to examine history, the body, gender, and social status, focusing on Cirebon, including the Ong Tien legend and women around the port.",
  "description_ja": "《Menilik Pernik：雙個展》は、時永駿とインドネシアの作家Zuraisaによる二人展である。インドネシア語の「menilik」は仔細に見ること、「pernik」は小さな物・細部・装飾を指す。日常の習慣や物、型が記憶・アイデンティティ・社会関係をどう形づくるかを探る。時永駿は個人の経験や日記（寝具を整える、友人と食事する、旅行するなど）を視覚的な物語に転化する。Zuraisaは陶製タイルや装飾、図像を用いて歴史・身体・ジェンダー・社会的地位を扱い、インドネシアのチルボン（Cirebon）地域、Ong Tien伝説や港町の女性たちを主題とする。",
  "dates": "2026.11.21 – 2026.12.27",
  "link": "https://yiriarts.com.tw/exhibitions/236-menilik-pernik/",
  "location": "YIRI ARTS",
  "added_at": null
}
```
- **Venue/scope flag, not decided unilaterally**: re-visiting the source
  page directly this pass found it names the venue as **"YIRI Jakarta"**
  next to the dates, with no street address given — not the Taipei branch
  tracked as `yiriarts` in `museums_master.json` (lat/lng above are the
  Taipei address, carried forward from the originating batch's venue
  check, which did not catch this). If the exhibition is genuinely held
  at YIRI's Jakarta branch, it is physically in Indonesia, not Taiwan, and
  may be out of scope for Taiwan Art Now entirely (Taiwan-venue scope) —
  **flagged for the owner's own decision**, not silently kept as Taipei or
  rejected outright.
- Title is already Latin-script (Indonesian) at the source — `title_en`
  reflects the venue's own usage, not a translation. `title_ja` is an
  editorial transliteration of the Indonesian title (no official Japanese
  title exists).
- `link`: individual exhibition detail page (not a fallback).
- `description`/`description_en`/`description_ja`: re-verified directly
  against the venue's own exhibition page this pass (live-fetched);
  `description` is a factual summary in the source's own terms, not a
  verbatim quote; `description_en`/`description_ja` are editorial
  translations of that summary. Artist name 時永駿 kept in Chinese
  characters (not romanized) since the source gives only the Chinese name;
  Zuraisa's name is used as the source's own Latin-script spelling, not a
  guess.
- `location`/coordinates: **unresolved pending the venue/scope flag
  above** — kept as `museums_master.json`'s Taipei `yiriarts` coordinates
  for now, consistent with the originating batch, but this may be wrong
  for this specific exhibition.
- `added_at`: to be set at actual publication time, not now.
- Dedup: existing 3 `yiriarts` rows in `manual_exhibitions.json` are all
  different titles — not a duplicate.
- Classification: **flagged** (corrected from accepted-but-incomplete this
  pass — genuine venue/scope question: possibly a Jakarta, not Taiwan,
  exhibition; not decided unilaterally).

### 7. redgold — 一鯨落萬物生：蕭珮宜個展

```json
{
  "museum": "redgold",
  "title_zh": "一鯨落萬物生：蕭珮宜個展",
  "title_en": "A Whale Falls, And All Things Thrive: Solo Exhibition of Hsiao Pei-i",
  "title_ja": "鯨、落ちて、すべてが生きる：蕭珮宜個展",
  "description": "蕭珮宜的繪畫創作以版畫為基底，透過金箔、銀箔、洋金箔等箔材與手繪上色，疊加於印製底圖之上。創作脈絡由浮世繪風格、環境廢墟場景，發展至近期以海洋為主題之系列。《一鯨落萬物生》以鯨落（鯨魚死亡後軀體滋養深海生態）為意象，呈現其「海洋不僅是終點，更是生命更新之所」的觀點。藝術家自述：「我希望繪畫能成為讓不同生命尺度並存的空間。」",
  "description_en": "Hsiao Pei-i's painting practice is built on a printmaking base — silkscreen and gold, silver, and metal foils, with hand-applied color layered over the printed image. Her work has moved from ukiyo-e-inspired pieces and scenes of environmental ruin to a recent series centered on the ocean. A Whale Falls, And All Things Thrive takes the image of a whale fall — a dead whale's body sustaining deep-sea life — to present the ocean not as an endpoint but as a place where life renews. In the artist's own words: \"I hope painting can become a space where different scales of life can coexist.\"",
  "description_ja": "蕭珮宜の絵画は版画を基底とし、金箔・銀箔・洋金箔を手描きの彩色とともに印刷された図像の上に重ねる技法による。浮世絵の影響を受けた作品や環境破壊の情景から出発し、近年は海洋をテーマとする連作へと展開している。《一鯨落萬物生》は、鯨の死骸が深海の生態を育む「鯨骨生物群集」のイメージを借り、海洋を終着点ではなく生命が更新される場として描く。作家自身の言葉：「絵画が、異なる生命の尺度が共存できる空間になればと願う。」",
  "dates": "2026.11.14 – 2026.12.27",
  "link": "https://www.redgoldfineart.com/exhibit_info/20660",
  "location": "赤粒藝術 Red Gold Fine Art",
  "added_at": null
}
```
- `title_en`: official, sourced from the venue's own page title (artist's
  own romanization "Hsiao Pei-i" appears there, used as-is).
- `link`: individual exhibition detail page (not a fallback).
- `title_ja`/`description`/`description_en`/`description_ja`: re-verified
  directly against the venue's own page this pass (live-fetched);
  `title_ja`/`description_ja` are editorial translations (no official
  Japanese exists); `description` is a factual summary of the page's own
  text (medium, artistic development, concept), not a verbatim
  reproduction, except the attributed artist quote (see next bullet).
  Fixed 浮世繪→浮世絵 (shinjitai) in `description_ja`, a common-noun
  orthography slip — not a proper title, so not kept in the original
  Chinese form.
- **Quote re-verified this pass**: the artist statement rendered in
  `description`/`description_en`/`description_ja` — 「我希望繪畫能成為讓不同
  生命尺度並存的空間。」— was re-fetched directly from the venue's own page
  and matches verbatim. Confirmed accurate, not paraphrased or invented.
- `location`/coordinates: confirmed (lat 25.039821, lng 121.544942, addr 台北市
  大安區大安路一段116巷15號1樓) — matches.
- `added_at`: to be set at actual publication time, not now.
- Dedup: clean (`archive.json` has an older, unrelated, already-expired
  `redgold` row — not a conflict).
- Classification: **accepted-but-incomplete** (all fields filled via
  verified source + editorial translation; still pending reviewer
  sign-off before publication).

### 8. moca — 2026關渡國際動畫節X台北當代藝術館─藝術串聯計劃

```json
{
  "museum": "moca",
  "title_zh": "2026關渡國際動畫節X台北當代藝術館─藝術串聯計劃",
  "title_en": "2026 Kuandu International Animation Festival × MoCA Taipei — Art Connection Project",
  "title_ja": "2026關渡国際アニメーション映画祭×台北當代藝術館 アート連携プロジェクト",
  "description": "MoCA Video：關渡國際動畫節與台北當代藝術館跨館串聯動畫放映計劃。",
  "description_en": "MoCA Video is a cross-venue animation screening program connecting the Kuandu International Animation Festival and the Museum of Contemporary Art Taipei (MoCA Taipei).",
  "description_ja": "MoCA Videoは、關渡国際アニメーション映画祭と台北當代藝術館（MoCA Taipei）を結ぶ、館を越えたアニメーション上映連携プログラムである。",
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
- `title_en`/`title_ja`/`description_en`/`description_ja`: **editorial
  translation** of the already-confirmed `title_zh`/`description`, not
  official text in themselves — no official English/Japanese title or
  description was found. 關渡 (Guandu, a place name with no official
  Japanese kanji rendering) is kept in its original characters in the
  Japanese fields rather than converted to shinjitai (関渡) — fixed this
  pass, same policy as unromanized artist/organization names.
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
  "title_en": "Prints in Harmony with Creation — 陳國展 Special Exhibition",
  "title_ja": "版と造化—陳國展 特別展",
  "description": "《版同造化：陳國展藝術創作特展》為版畫藝術家陳國展之特展。展期內舉辦「週週抽真跡版畫」活動，贈送藝術家原作版畫。",
  "description_en": "Prints in Harmony with Creation — 陳國展 Special Exhibition is devoted to the printmaking artist 陳國展. During the run, the venue holds a weekly giveaway of the artist's original prints.",
  "description_ja": "《版同造化：陳國展藝術創作特展》は、版画作家陳國展による特別展である。会期中、毎週原作の版画を抽選で贈る企画が行われている。",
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
- `title_en`/`title_ja`/`description_en`/`description_ja`: **editorial
  translation/summary**, not official — the venue's own page gives only
  the full title, dates, and a weekly-giveaway promotion detail, no
  concept statement. Public fields rewritten this pass to state only
  those confirmed facts; the prior pass's "the official page provides no
  further detail" explanatory line was reviewer-facing process
  commentary and has been removed from the public copy — nothing beyond
  the venue's own stated facts is asserted either way.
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
  "title_en": "Wind, Moving in Time — CHOU Shen-Fang Solo Exhibition",
  "title_ja": "風、時に動く—周伸芳個展",
  "description": "《風動有時－周伸芳個展》為藝術家周伸芳之個展，於藝站One Station展出。",
  "description_en": "Wind, Moving in Time is a solo exhibition by CHOU Shen-Fang (周伸芳) at One Station.",
  "description_ja": "《風動有時－周伸芳個展（風、時に動く）》は、芸術家周伸芳による個展で、藝站One Stationにて開催される。",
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
- `title_en`: **official** — confirmed this pass via the venue's own
  Facebook event page, which gives the bilingual title "風動有時－周伸芳個展
  / Wind, Moving in Time CHOU Shen-Fang Solo Exhibition" (artist
  romanization "CHOU Shen-Fang" is the venue's own, not a guess).
  `title_ja`/`description_en`/`description_ja`: editorial translation of
  the confirmed title/description, not official in themselves — no
  concept statement was published beyond the bilingual title itself.
  (The public `description`/`description_en`/`description_ja` fields
  previously stated this absence explicitly as reviewer-facing prose —
  "the official page provides no further concept statement" — stripped
  from the public copy this pass; also fixed 藝術家→芸術家 in
  `description_ja`, a common-noun orthography slip, while leaving the
  venue's own bilingual proper name 藝站One Station untouched.)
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
  "title_en": "The Museum as Theater: Fully Immersed",
  "title_ja": "博物館は劇場である：全場入戲",
  "description": "《博物館即劇場－全場入戲》由國立臺灣藝術大學有章藝術博物館與該校表演藝術學院共同策劃，將博物館轉化為舞台，使典藏研究、創作與表演實踐成為觀眾可觀看、可感知的經驗。展場動線依排練室、後台、觀眾席、前台、舞台等劇場空間配置。子題《江戶物語：浮世繪的娛樂與想像》聚焦江戶時代娛樂、流行與名人文化之浮世繪圖像。作品涵蓋雕塑、裝置、錄像、繪畫、攝影與服裝等媒材。參展藝術家：石孟鑫、何宇森、李健儀、邵慈、周川智、周晏旭、胡宮雪娜、耿傑生、蕭祐杰、傅雅雯、黃麟詠、曾薇如、賴怡璋、盧昉。",
  "description_en": "The Museum as Theater: Fully Immersed is co-organized by the Youzhang Art Museum and the School of Performing Arts at National Taiwan University of Arts, turning the museum itself into a stage where collection research, art-making, and performance practice become experiences visitors watch and feel. The exhibition layout moves through a theater's own spaces — rehearsal room, backstage, auditorium, front stage, and stage. A sub-theme, Tales of Edo: Entertainment and Imagination in Ukiyo-e, covers Ukiyo-e images of Edo-period entertainment, fashion, and celebrity culture. Works span sculpture, installation, video, painting, photography, and costume.",
  "description_ja": "《博物館即劇場－全場入戲（博物館は劇場である）》は、國立臺灣藝術大學有章藝術博物館と同校表演藝術學院の共同企画で、博物館そのものを舞台に変え、収蔵研究・創作・舞台実践を観客が見て感じる経験へと転化する。会場構成は、稽古場・舞台裏・客席・舞台前・舞台という劇場の空間配置をなぞる。副テーマ《江戶物語：浮世繪的娛樂與想像》は、江戸時代の娯楽・流行・著名人文化を描く浮世絵を扱う。出品作は彫刻・インスタレーション・映像・絵画・写真・衣裳など多岐にわたる。",
  "dates": "2026.10.28 – 2026.12.19",
  "link": "https://museum.ntua.edu.tw/c01.asp?kk=5118",
  "location": "國立臺灣藝術大學有章藝術博物館主館2、3樓",
  "added_at": null
}
```
- **Not in the orchestrator's starter list** — found by scanning batch4
  directly.
- `link`: **upgraded from fallback this pass** — the originating batch
  only captured the generic venue homepage; re-visiting it directly found
  a dedicated detail page (`c01.asp?kk=5118`) linked from the homepage's
  own "當期展覽" listing, now used instead. No longer a fallback link.
- `title_en`: **official**, found on the detail page itself ("The Museum
  as Theater: Fully Immersed"). `title_ja`/`description_ja`: editorial
  translation, not official — no Japanese exists. `description`/
  `description_en` are factual summaries of the detail page's own
  content (organizers, concept, layout, sub-theme, media), not verbatim
  quotes; 14 artist names are listed as given on the page, in Chinese
  only (no official romanization published for the individual artists,
  only for the exhibition title itself). Fixed 江戶時代→江戸時代 (shinjitai)
  in `description_ja` where it is used as a plain descriptive era term,
  not part of a quoted title — the quoted sub-exhibition title 《江戶物語：
  浮世繪的娛樂與想像》 itself is kept verbatim in its original traditional
  characters, since it is the venue's own proper title, not translated.
- `location`: **enriched this pass** from the generic venue name to
  `國立臺灣藝術大學有章藝術博物館主館2、3樓` — re-fetched live on 2026-12-07,
  the page names the exhibition's own space as "主館2、3樓" (main building,
  2nd/3rd floors; opening reception on the 3rd floor). Coordinates
  confirmed (lat 25.0060786, lng 121.4488318, addr 新北市板橋區大觀路一段59號)
  — matches.
- `added_at`: corrected from batch4's fabricated today's-date value to null.
- Dedup: existing `ntuamuseum` row in `manual_exhibitions.json`
  (【2026第九屆「古漕新韻」海峽兩岸青年文化藝術匯】, 2026.11.30–2026.12.13,
  `location`: 大漢藝廊、大觀藝廊、真善美藝廊) was already distinguishable by
  title and names three different, specifically-named galleries — not the
  "主館" (main building) this candidate uses — confirming non-duplicate
  independent of this pass's location enrichment, which is additive
  precision, not a correctness fix.
- Classification: **accepted-but-incomplete** (fallback link resolved;
  all fields now filled via a dedicated official source + editorial
  translation; still pending reviewer sign-off).

### 12. ocac — Do you know how good it feels?

```json
{
  "museum": "ocac",
  "title_zh": "Do you know how good it feels?",
  "title_en": "Do you know how good it feels?",
  "title_ja": "この気持ちの良さを知っていますか？",
  "description": "《ART'S FINEST 超級藝術總動員》節目最終獎項為舉辦個人展覽的機會，優勝者將首度公開展出全新作品，本次個展由《ART'S FINEST》與打開-當代藝術工作站共同策劃呈現。優勝藝術家姓名主辦單位尚未公布。",
  "description_en": "The grand prize of ART'S FINEST is a solo exhibition. The soon-to-be-announced winner is premiering their work at an exhibition titled \"Do you know how good it feels?\", organized by ART'S FINEST in collaboration with OCAC. The winning artist's name has not yet been disclosed by the organizer.",
  "description_ja": "《ART'S FINEST 超級藝術總動員》の最終賞は個展開催の機会である。優勝者は本展「Do you know how good it feels?」で新作を初公開する。本展は《ART'S FINEST》と打開－當代藝術工作站の共同企画による。優勝芸術家の氏名は主催者により未発表である。",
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
  **Re-checked this pass** (exhibition opened 2026-12-06, the day before
  this check): re-fetched both the same Facebook post and `ocac.com.tw`
  directly. The Facebook fetch returned only a truncated page title, no
  post body; `ocac.com.tw` again returned HTTP 522, same as the
  originating batch's own finding. Winner status **still not
  independently confirmable** this pass — "undisclosed" is not changed,
  and nothing is invented about a possible announcement. Fixed
  優勝藝術家→優勝芸術家 (shinjitai) in `description_ja`, a common-noun
  orthography slip.
- `title_ja`/`description_ja`: **editorial translation** of the already-
  confirmed `title_en`/`description_en`, not official — no Japanese
  source exists.
- `location`/coordinates: confirmed (lat 25.0589067, lng 121.5129167, addr
  台北市大同區甘州街25號) — matches.
- `added_at`: corrected from batch5's fabricated today's-date value to null.
- Dedup: clean (`archive.json` has an older, unrelated, already-expired
  `ocac` row — not a conflict).
- Privacy note (carried from batch5): private Messenger content visible in
  a page capture during this venue's research was not copied anywhere;
  noted only for transparency.
- Classification: **accepted-but-incomplete** — the strongest candidate in
  this batch (individual link, real bilingual description, now trilingual
  via editorial translation), but `artists` genuinely cannot be populated
  until the organizer announces the winner — not publication-ready for
  that reason alone.

### 13. artemin — 觀看的見證 / Witness of Seeing

```json
{
  "museum": "artemin",
  "title_zh": "觀看的見證",
  "title_en": "Witness of Seeing",
  "title_ja": "見ることの証言—伏流物件",
  "description": "臻品藝廊年度藝術家具展，由「伏流物件」（1987年生於台中，現居台南）帶來燈具、家具與生活物件之創作，模糊功能與美學之界線。官方頁面寫道：「這些作品以製作代替書寫，把日常的觀看轉化為可以觸摸、可以使用的形體。」「伏流」意指潛藏於地表之下流動的水，呼應創作者長期靜觀日常之創作方法；展名亦指「觀看」不僅是製作者之觀看，亦包含觀者此刻之在場。",
  "description_en": "Artemin Gallery's annual art-furniture exhibition presents lighting and furniture by The Undercurrent Object (伏流物件, born 1987 in Taichung, now based in Tainan), work that blurs the line between function and aesthetics. The venue's own page states: \"these works use making in place of writing, turning everyday acts of looking into objects that can be touched, used, and lived with.\" The name 伏流 (\"undercurrent\") refers to water flowing unseen beneath the surface, echoing a practice built on long, quiet observation of daily life; the exhibition's title also points to the viewer's own presence in the moment of looking, not only the maker's.",
  "description_ja": "臻品藝廊（Artemin Gallery）の年次アート家具展。「伏流物件（The Undercurrent Object）」（1987年台中生まれ、現在台南在住）による照明・家具作品を展示し、機能と美の境界をあいまいにする。公式サイトにはこう記されている：「これらの作品は、書くことの代わりに作ることによって、日常の『見る』という行為を、触れて使える形へと転化する」。「伏流」とは地表下を見えずに流れる水を指し、日常を静かに観察し続ける制作態度と響き合う。展覧会のタイトルはまた、作り手の視線だけでなく、観る者自身がその場に在ることも意味している。",
  "dates": "2026.11.28 – 2026.12.26",
  "link": "https://www.artemingallery.com/portfolio-item/the-undercurrent-object-witness-of-seeing/",
  "location": "Artemin Gallery",
  "added_at": null
}
```
- `link`: individual exhibition detail page (not a fallback).
- `title_en`: official, from the detail page's own title.
- `description`/`description_en`/`description_ja`: **this note is updated
  to match the current state** — an earlier version of this note said
  description was "not fully re-extracted... carried forward as empty,"
  which described a state from before an in-session edit; that is stale
  and now corrected. All three fields are filled, live-fetched directly
  from the venue's own detail page this pass. The artist quote embedded
  in each — "這些作品以製作代替書寫，把日常的觀看轉化為可以觸摸、可以使用的
  形體" (zh, verbatim from the page) and its en/ja renderings — was
  **re-verified this pass** against the source and matches; `description`
  attributes it explicitly to the official page rather than presenting it
  as the artist's own unattributed words. `title_ja`/`description_ja` are
  editorial translations (no official Japanese exists); fixed the
  non-standard 観視 phrasing and 展覽名→展覧会のタイトル in `description_ja`.
- `location`/coordinates: confirmed (lat 25.0925825, lng 121.5226164, addr
  台北市士林區基河路251巷32號1樓) — matches.
- `added_at`: corrected from batch5's fabricated today's-date value to null.
- Dedup: clean (`archive.json` has 2 older, unrelated, already-expired
  `artemin` rows — not a conflict).
- Classification: **accepted-but-incomplete** — all fields now filled and
  the quote re-verified; not publication-ready only because `added_at`
  is still null by design, pending reviewer sign-off and manual copy-in.

### 14. guirenculture — 美之映象--海映森林油畫協會會員聯展

```json
{
  "museum": "guirenculture",
  "title_zh": "美之映象--海映森林油畫協會會員聯展",
  "title_en": "Image of Beauty — Haiying Forest Oil Painting Association (海映森林油畫協會) Member Exhibition",
  "title_ja": "美の映象──海映森林油画協会（海映森林油畫協會）会員展",
  "description": "海映森林油畫協會的成員背景各異，卻都著迷於油彩的溫度與厚度。藉著油彩的堆疊，在調色盤上反覆試探，在光影間捕捉瞬間，把生活的片段、情感的起伏，一筆一劃遊走於畫布。對他們而言，作畫不僅是表達，也是一種沉澱——讓人安靜、專注、愉悅，也讓視野不知不覺變得更寬。",
  "description_en": "Members of the Haiying Forest Oil Painting Association (海映森林油畫協會) come from varied backgrounds, but share a fascination with the warmth and thickness of oil paint. Layering pigment and testing color on the palette, they capture fleeting moments of light and shadow, tracing fragments of daily life and shifts of feeling stroke by stroke across the canvas. For these painters, making a picture is not only a means of expression but also a way of settling the mind — quieting, focusing, and bringing pleasure, while gradually widening how they see the world.",
  "description_ja": "海映森林油画協会のメンバーは背景もさまざまだが、油彩の温度と厚みに魅せられている点は共通する。パレットの上で色を試し、絵具を重ねながら、光と影が生み出す瞬間を捉え、日常の断片や感情の起伏を一筆ごとに画布へ描き出す。彼らにとって絵を描くことは、表現であると同時に心を落ち着けるための行為でもあり、静かで集中した喜びをもたらしながら、知らぬ間に視野を広げていく。",
  "dates": "2026.11.27 – 2026.12.20",
  "link": "https://gueirencultural.tainan.gov.tw/calendar/31Q7TrKYVLZt",
  "location": "歸仁文化中心第二畫廊",
  "added_at": null
}
```
- `link`: individual exhibition detail page (not a fallback).
- `title_en`/`title_ja`/`description_en`/`description_ja`: **editorial
  translation** — no official English or Japanese source exists for this
  venue page; the association name 海映森林油畫協會 has no official
  romanization, so it is kept in the original Chinese characters alongside
  an editorial English/Japanese gloss rather than an invented romanization.
- `description` (zh): **fixed this pass** — the prior version kept the
  source page's own first-person voice ("畫畫於我們，不只是表達也是沉澱...",
  "for us, painting is...") verbatim. `description_en`/`description_ja`
  had already been written as third-person editorial summaries ("For
  these painters..." / "彼らにとって...") in an earlier pass, so the zh
  field was the one language still in source voice, not matching its own
  en/ja siblings. Reworded to third person ("對他們而言，作畫不僅是表達，也是
  一種沉澱...") — same facts, no invented content, now consistent across
  all three languages. Still real, sourced content, not a placeholder.
- `location`: **upgraded this pass from the generic `歸仁文化中心` to
  `歸仁文化中心第二畫廊`** — re-fetched the candidate's own detail page live
  on 2026-12-07 and it names the room explicitly ("第二畫廊"). Coordinates
  confirmed (lat 22.9640771, lng 120.2980553, addr 711臺南市歸仁區信義南路78號)
  — matches, room-level detail is additive, not a correction of the venue.
- `added_at`: corrected from batch5's fabricated today's-date value to null.
- Dedup: existing `guirenculture` row in `manual_exhibitions.json`
  (影像背後的真相－高雄市影之路攝影藝術學會會員聯展, same date range) is at
  `歸仁文化中心第一畫廊` — confirmed, via the live re-fetch above, as a
  **different** room from this candidate's `第二畫廊`, i.e. a genuinely
  distinct, concurrently-running exhibition, not a duplicate.
- Classification: **accepted-but-incomplete** — all fields now populated
  (editorial en/ja added this pass), but `added_at` is still null by
  design until manual copy-in, so not publication-ready by the validator's
  own `content_ready` definition.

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
