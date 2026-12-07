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
with `normalized-batch1.md`'s 14 (13 accepted-but-incomplete / 1 flagged,
unaffected by this recheck): **0 publication-ready / 36
accepted-but-incomplete / 2 flagged / 2 rejected / 0 inaccessible**
(13+23=36 accepted, 1+1=2 flagged — corrected 2026-12-07 from a prior
version of this sentence that misstated 37 accepted / 1 flagged; the
total-of-40 bottom line and every individual record's own disposition
were always correct, only this one combined-tally sentence undercounted
flagged by one and so overcounted accepted by one), i.e. 36 of the
previously-reported 40 accepted #153/#154 candidates remain accepted
after this pass. Every one is venue-,
country-, and date-confirmed and dedup-clean. Exact per-field gap count
across the 23 accepted records here, after the editorial-translation pass
(independently recounted directly from the JSON blocks below, and matching
`scripts/validate_source_inventory_batches.py`'s own report):
`title_en` missing in 2/23, `title_ja` missing in 7/23, `description`
missing in 2/23, `description_en` missing in 5/23, `description_ja`
missing in 6/23. The remaining gaps are genuine source-access limits
(Facebook/Instagram pages returning only a page title, `yuanru`'s page
returning HTTP 403, `ntcart`'s pages rendering no client-side concept
text), not omissions — each is documented per-record below. **Not** "no
official Japanese source exists for any of these" — `yuhsiu` (#10) has an
official `title_ja` (the venue's own bilingual title includes a Japanese
segment, recorded as-is, not a translation), and `liang` (#26) has a
`description_ja`, but that one is self-assembled/editorial, not official,
per its own note below. 10 of the 23 accepted — `projectfulfill` (#4),
`moca`#2 (#5), `xinyingculture`×2 (#6, #7), `mengjiao` (#8), `ntm`#1
(方寸福田, #9), `yuhsiu` (#10), `iartgallery` (#18), `moolah` (#19),
`ffffff` (#24) — carry a venue-homepage or social-account fallback `link`
rather than a dedicated detail-page permalink, because no such dedicated
page/post exists at a stable URL. This is the expected honest outcome of
strict schema application, not a quality regression introduced by this
pass.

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
  "title_ja": "Sjana-i maw！遊びに行こう／思い切り探検しよう：Skadang X Kipatauwの探求と共作",
  "description": "森人策劃之展覽，延續同團隊2026年初在凱達格蘭文化館的展覽，從歷史檔案回到生活現場，呈現研究者走進太魯閣砂卡礑（Skadang）與北投社（Kipatauw）後的發現。展覽不急於給出答案，也不描繪浪漫化的原鄉，而是呈現尚未說完的故事與仍在發生的關係。參與者包括Natnaree Riewpaiboon（Qwarux）、溫思妮、郭向凌、歐靜雲、盧威佑，媒材涵蓋插畫、織品、裝置、繪畫與現地創作；盧威佑之作品於衛星展場北投番仔厝保德宮的鐵捲門上現地創作。",
  "description_en": "Curated by the Senjin team, this exhibition continues a show the same team held in early 2026 at the Ketagalan Culture Center, moving from historical archives back into lived, present-day settings — presenting what researchers found after spending time with Truku Skadang and the Kipatauw community in Beitou. The show does not rush to offer answers or paint a romanticized image of an ancestral homeland; instead it brings forward stories still unfinished and relationships still in motion. Participating artists are Natnaree Riewpaiboon (Qwarux), 溫思妮, 郭向凌, 歐靜雲, and 盧威佑 (kept in Chinese characters — no official romanization was found for these four), working across illustration, textile, installation, painting, and site-specific work; 盧威佑's piece is shown at a satellite site, on the roll-down shutter of Baode Temple in Beitou's Fanzihcuo.",
  "description_ja": "森人（センジン）のチームによる企画で、同チームが2026年初頭に凱達格蘭文化館で行った展覧会の続編にあたる。歴史資料から生活の現場へと視点を戻し、研究者が太魯閣（タロコ）のスカダン（Skadang）と北投のキパタウ（Kipatauw）コミュニティで見出したものを提示する。展覧会は答えを急がず、理想化された故郷の姿を描くこともしない。語り終えられていない物語と、今も進行中の関係性をそのまま示す。参加作家はNatnaree Riewpaiboon（Qwarux）、溫思妮、郭向凌、歐靜雲、盧威佑の5名で、イラスト・織物・インスタレーション・絵画・現地制作を展開する。盧威佑の作品は衛星展示として、北投・番仔厝の保德宮のシャッターに直接制作されている。",
  "dates": "2026.11.28 – 2027.01.17",
  "link": "https://thecubespace.com/project/2026treetreetreeperson-zh/",
  "location": "立方計劃空間",
  "added_at": null
}
```
- `link`: dedicated detail page (zh); `.../en/project/2026treetreetreeperson-en/` mirrors it in English.
- `title_en`: official, confirmed on the site's own `/en/` mirror.
- `title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — live-fetched directly from the venue's own zh detail page (concept text, 5 participating artists and their individual works/media, satellite-site detail). No official Japanese exists; `title_ja`/`description_ja` are editorial translations. 4 of the 5 artist names (溫思妮/郭向凌/歐靜雲/盧威佑) have no official romanization found anywhere on the source — kept in Chinese characters in the English/Japanese fields rather than inventing one; the fifth (Natnaree Riewpaiboon / Qwarux) is the page's own Latin-script spelling, used as-is.
- `location`/coordinates: confirmed against `museums_master.json` (lat 25.015761, lng 121.533385, addr 臺北市大安區羅斯福路四段136巷13號2樓) — matches.
- Dedup: clean (3 existing `thecube` rows in `archive.json`, none matching this title).
- Classification: **accepted-but-incomplete** — all fields now filled; not publication-ready only because `added_at` is still null by design.

### 2. tcma — 蠍子與青蛙：國巨基金會典藏展

```json
{
  "museum": "tcma",
  "title_zh": "蠍子與青蛙：國巨基金會典藏展",
  "title_en": "The Scorpion and the Frog: Masterworks from the YAGEO Foundation Collection",
  "title_ja": "蠍と蛙：ヤゲオ財団コレクション展",
  "description": "本展精選國巨基金會典藏中66件作品，橫跨文藝復興至當代，其中55件首度在臺灣公開展出；策展人為常駐紐約、現任伊斯頓基金會策展人菲利普・拉瑞特－史密斯（Philip Larratt-Smith）。展名取自一則俄國寓言：蠍子請青蛙載牠渡河，卻因無法違背本性而在途中螫傷青蛙，兩者最終一同沉沒；青蛙象徵理性與道德，蠍子則代表欲望、命運與人性。策展不依年代、類型或媒材分類，而是讓跨越五個世紀的作品交錯並置，回應神聖與世俗、意識與無意識、寫實與抽象等面向。例如培根〈教宗習畫之六〉與丁托列托的宗教肖像同展間並置，霍克尼〈克里斯多福・伊舍伍德與唐・巴查迪〉亦首度在臺展出。",
  "description_en": "Drawing 66 works from the YAGEO Foundation collection spanning the Renaissance to the present (55 shown in Taiwan for the first time), this exhibition is curated by Philip Larratt-Smith, New York-based curator at the Easton Foundation. The title comes from a Russian fable: a scorpion asks a frog to carry it across a river, then stings the frog mid-crossing, unable to override its own nature — both sink together. The frog stands for reason and morality, the scorpion for desire, fate, and human nature. Rather than organizing by period, genre, or medium, the curator juxtaposes works across five centuries, engaging questions of the sacred and the profane, consciousness and the unconscious, realism and abstraction — for instance pairing Francis Bacon's Study for Pope VI with a Tintoretto religious portrait in the same room, and showing David Hockney's Christopher Isherwood and Don Bachardy in Taiwan for the first time.",
  "description_ja": "本展はヤゲオ財団コレクションより、ルネサンスから現代までを横断する66点を厳選し、うち55点は台湾初公開となる。キュレーターはニューヨーク在住、イーストン財団のキュレーターを務めるフィリップ・ララット＝スミス（Philip Larratt-Smith）。展覧会名はロシアの寓話に由来する：サソリがカエルに河を渡らせてほしいと頼むが、本性に逆らえず途中でカエルを刺してしまい、二匹とも沈んでいく。カエルは理性と道徳を、サソリは欲望・運命・人間性を象徴する。年代・ジャンル・素材による分類をせず、5世紀にわたる作品群を交錯させて並置し、聖と俗、意識と無意識、写実と抽象といった主題に応える。例えばフランシス・ベーコン《教皇の習作VI》とティントレットの宗教肖像を同室で並べ、デイヴィッド・ホックニー《クリストファー・イシャーウッドとドン・バチャーディ》も台湾初公開となる。",
  "dates": "2026.11.20 – 2027.04.04",
  "link": "https://www.tcam.museum/zh/exhibition/thescorpionandthefrog",
  "location": "臺中市立美術館",
  "added_at": null
}
```
- `link`: dedicated detail page (zh/en mirror at `.../en/exhibition/thescorpionandthefrog`).
- `title_en`: official.
- `title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — live-fetched directly from the venue's own page (curator, fable/metaphor, curatorial approach, two named juxtaposition examples). No official Japanese exists; `title_ja`/`description_ja` are editorial translations. Artist names used (Bacon, Tintoretto, Hockney) are the page's own English-script spellings for internationally known artists, not inventions; the full 33-name participant list on the page is not reproduced in full here to avoid padding — the two juxtapositions named are the page's own highlighted examples, not an arbitrary selection.
- `location`/coordinates: confirmed (lat 24.193019, lng 120.654507, addr 臺中市西屯區（臺中綠美圖）) — matches.
- Dedup: clean (existing `tcma` rows are 2 unrelated titles in `manual_exhibitions.json` + 4 in `archive.json` + 3 in `tcma_manual.json`, none overlapping).
- Classification: **accepted-but-incomplete** — all fields now filled; not publication-ready only because `added_at` is still null by design.

### 3. tcma — 妹島和世＋西沢立衛／SANAA展「環境與建築」(合作藝術家：沃爾特．尼德邁爾)

```json
{
  "museum": "tcma",
  "title_zh": "妹島和世＋西沢立衛／SANAA展「環境與建築」(合作藝術家：沃爾特．尼德邁爾)",
  "title_en": "Kazuyo Sejima + Ryue Nishizawa / SANAA Architecture & Environment featuring Walter Niedermayr",
  "title_ja": "妹島和世＋西沢立衛／SANAA展「環境と建築」（コラボレーション・アーティスト：ヴァルター・ニーダーマイヤー）",
  "description": "本展以「環境與建築」為主題，展出SANAA、妹島和世建築設計事務所與西澤立衛建築設計事務所的設計實踐，以及三者之間相互影響的合作活動。頁面指出，SANAA長期思考的核心議題是：「建築不是作為劃分內外、創造界線的物體存在，而是試圖成為連結人的行為與周遭環境的場所。」展覽透過不同時期、地域與尺度的建築作品，探討建築如何與環境建立關係，並回顧事務所成立至今設計方法與實現方式的轉變。義大利藝術家沃爾特．尼德邁爾（Walter Niedermayr）與SANAA合作逾25年，展出以「越界的空間：對話」為主題，將《Bildraum S》（SANAA建築）與《Alpine Landschaften》（阿爾卑斯山景）系列並置，呈現從城市與人為環境到自然景觀的過渡。",
  "description_en": "Organized around the theme \"Environment and Architecture,\" this exhibition presents the design practice of SANAA, Kazuyo Sejima & Associates, and Office of Ryue Nishizawa, along with the collaborative activity among the three. The venue's own text states a core question SANAA has long considered: architecture should not exist as an object that divides inside from outside and draws boundaries, but should try to become a place that connects human activity with its surrounding environment. Through architectural works spanning different periods, regions, and scales, the show traces how architecture builds a relationship with its environment, and looks back at how the firms' design methods and ways of realizing a building have changed since their founding. Italian artist Walter Niedermayr, who has collaborated with SANAA for over 25 years, contributes a section titled \"Space Across Boundaries: A Dialogue,\" juxtaposing his Bildraum S series (on SANAA's architecture) with his Alpine Landschaften series, tracing a transition from the urban, built environment to natural landscape.",
  "description_ja": "本展は「環境と建築」をテーマに、SANAA、妹島和世建築設計事務所、西沢立衛建築設計事務所の設計実践と、三者の間で積み重ねられた共同的な活動を紹介する。会場の文章によれば、SANAAが長く考え続けてきた核心的な問いは、「建築とは、内と外を分け、境界をつくる物体として存在するのではなく、人の行為と周囲の環境を結びつける場所であろうとすること」である。異なる時代・地域・スケールの建築作品を通じて、建築がいかに環境との関係を築くかを探り、事務所創設以来の設計方法と実現のあり方の変化を振り返る。SANAAと25年以上協働してきたイタリアの作家ヴァルター・ニーダーマイヤーは「境界を越える空間：対話」と題するセクションで、SANAAの建築を写した《Bildraum S》シリーズとアルプスの風景を捉えた《Alpine Landschaften》シリーズを並置し、都市・人工環境から自然の風景への移行を描き出す。",
  "dates": "2027.01.30 – 2027.05.09",
  "link": "https://www.tcam.museum/zh/exhibition/kazuyo-sejima-ryue-nishizawa-sanaa-architecture-environment",
  "location": "臺中市立美術館",
  "added_at": null
}
```
- `title_zh`: corrected/completed title including the collaborating-artist parenthetical, which the original candidate-table entry had dropped — carried forward from `batch1-staged.md`'s own correction, not newly invented here.
- `link`: dedicated detail page.
- `title_en`: official.
- `title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — live-fetched directly from the venue's own page (SANAA's own stated architectural question, the collaboration with Walter Niedermayr and his two named photo series). `title_ja`/`description_ja` are editorial translations (no official Japanese exists); Niedermayr's name uses his own standard Western-script spelling, not a guess.
- `location`/coordinates: same `tcma` row as #2 above — matches, no discrepancy.
- Dedup: clean (same check as #2).
- Classification: **accepted-but-incomplete** — all fields now filled; not publication-ready only because `added_at` is still null by design.

### 4. projectfulfill — 信封、紙毯與線－李凱真個展

```json
{
  "museum": "projectfulfill",
  "title_zh": "信封、紙毯與線－李凱真個展",
  "title_en": "Envelopes, a Paper Blanket and Thread",
  "title_ja": "封筒、紙の毛布、そして糸——李凱真個展",
  "description": "李凱真個展《信封、紙毯與線》，於就在藝術空間展出，開幕為12月5日14:00；1月16日15:00舉辦藝術家座談，與談人為國立彰化師範大學美術學系教授王品驊。",
  "description_en": "Envelopes, a Paper Blanket and Thread is a solo exhibition by Lee Kai-Chen (李凱真) at Project Fulfill Art Space, opening December 5 at 14:00, with an artist talk on January 16 at 15:00 featuring Wang Pin-Hua, Professor in the Department of Fine Art at National Changhua University of Education.",
  "description_ja": "李凱真による個展「封筒、紙の毛布、そして糸」。就在藝術空間（Project Fulfill Art Space）にて開催、開幕は12月5日14:00。1月16日15:00には国立彰化師範大学美術学系教授・王品驊を対談相手としたアーティストトークが行われる。",
  "dates": "2026.12.05 – 2027.01.23",
  "link": "https://www.projectfulfill.com/",
  "location": "就在藝術空間",
  "added_at": null
}
```
- `link`: **fallback** — no dedicated permalink exists; the exhibition is presented as a homepage section, not a separate page.
- `title_en`: official (artist: 李凱真 / Lee Kai-Chen).
- `title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — re-fetched the venue's homepage, which confirms dates, opening time, and the artist-talk panelist (Wang Pin-Hua) but no concept statement. Written as short, honest factual summaries; nothing about the works' concept is invented. `title_ja`/`description_ja` are editorial translations (no official Japanese exists).
- `location`/coordinates: confirmed (lat 25.033538, lng 121.540688, addr 台北市大安區信義路三段147巷45弄2號1F) — matches.
- Dedup: clean (0 rows in `manual_exhibitions.json`; 3 unrelated titles in `archive.json`).
- Classification: **accepted-but-incomplete** (fallback link; all fields now filled with confirmed facts only).

### 5. moca — 成為志工的現場

```json
{
  "museum": "moca",
  "title_zh": "成為志工的現場",
  "title_en": "Becoming a Volunteer: The Site",
  "title_ja": "ボランティアになるという現場",
  "description": "《成為志工的現場》於台北當代藝術館MoCA Studio（1樓R102–R103）展出，展期11/28–12/31，每日10:00–18:00。",
  "description_en": "Becoming a Volunteer: The Site runs at MoCA Studio (1F, R102–R103) within the Museum of Contemporary Art Taipei, November 28 – December 31, daily 10:00–18:00.",
  "description_ja": "《成為志工的現場（ボランティアになるという現場）》は台北當代藝術館（MoCA Taipei）のMoCA Studio（1階R102–R103）で開催、会期は11/28–12/31、毎日10:00–18:00。",
  "dates": "2026.11.28 – 2026.12.31",
  "link": "https://www.moca.taipei",
  "location": "台北當代藝術館 MoCA Studio",
  "added_at": null
}
```
- `link`: **fallback** — generic museum homepage; no dedicated detail-page URL was captured for this specific MoCA Studio program.
- `title_en`/`title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — re-fetched the venue's homepage, which confirms venue/room, dates, and daily hours but no concept statement. `title_en`/`title_ja` are editorial translations (no official English/Japanese title exists); description is a short, honest factual summary with nothing about the program's content invented.
- `location`/coordinates: confirmed (lat 25.050781, lng 121.518965, addr 臺北市大同區長安西路39號) — matches; same building as `normalized-batch1.md`'s already-normalized Kuandu tie-in, different wing (MoCA Studio vs main galleries), not a duplicate.
- Dedup: clean (1 unrelated `moca` row in `manual_exhibitions.json`, 9 unrelated rows in `archive.json`).
- Classification: **accepted-but-incomplete** (all fields now filled with confirmed facts only).

### 6. xinyingculture — 《陶澤心靈Ⅱ》｜江富山陶藝創作展

```json
{
  "museum": "xinyingculture",
  "title_zh": "《陶澤心靈Ⅱ》｜江富山陶藝創作展",
  "title_en": "Pottery, Blessing the Mind II — 江富山 Ceramic Art Exhibition",
  "title_ja": "陶、心を潤す II——江富山 陶芸展",
  "description": "《陶澤心靈Ⅱ》為陶藝家江富山之創作展，於弎弌-和茗園「本田三一宅」（新營文化中心分點）展出，展期10/1–12/31。",
  "description_en": "Pottery, Blessing the Mind II is a ceramic art exhibition by 江富山, held at 弎弌-和茗園「本田三一宅」, a satellite venue of the Xinying Cultural Center, running October 1 – December 31.",
  "description_ja": "《陶澤心靈Ⅱ（陶、心を潤す II）》は陶芸家・江富山による創作展で、新營文化中心の分館である弎弌-和茗園「本田三一宅」にて開催、会期は10/1–12/31。",
  "dates": "2026.10.01 – 2026.12.31",
  "link": "https://xinying-culture.tainan.gov.tw/",
  "location": "弎弌-和茗園「本田三一宅」（新營文化中心分點）",
  "added_at": null
}
```
- `link`: **fallback** — venue homepage; no dedicated per-exhibition detail URL was captured for this sub-venue listing (unlike `normalized-batch1.md`'s #1, which had one).
- `title_en`/`title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — re-fetched the venue's homepage, which confirms the artist (江富山) and medium (ceramics, from the title's own "陶藝") but no concept statement. `title_en`/`title_ja` are editorial translations (no official English/Japanese exists); artist name kept in Chinese characters (no romanization found).
- `location`: this exhibition is held at a named sub-venue of Xinying Cultural Center, not the main building — noted explicitly rather than collapsed into the parent venue name.
- Coordinates: parent `xinyingculture` record confirmed (lat 23.3085546, lng 120.3158922, addr 730臺南市新營區中正路23號) — sub-venue itself has no separate `museums_master.json` entry.
- Dedup: clean (0 rows in `manual_exhibitions.json`; 4 unrelated rows in `archive.json`).
- Classification: **accepted-but-incomplete** (all fields now filled with confirmed facts only).

### 7. xinyingculture — 光線&幾何與故事–周芸毅攝影展

```json
{
  "museum": "xinyingculture",
  "title_zh": "光線&幾何與故事–周芸毅攝影展",
  "title_en": "Light & Geometry & Story — 周芸毅 Photography Exhibition",
  "title_ja": "光と幾何と物語——周芸毅 写真展",
  "description": "《光線&幾何與故事》為攝影家周芸毅之攝影展，於新營文化中心第三畫廊展出，展期1/8–1/24。",
  "description_en": "Light & Geometry & Story is a photography exhibition by 周芸毅, held at Gallery 3 of the Xinying Cultural Center, running January 8–24.",
  "description_ja": "《光線&幾何與故事（光と幾何と物語）》は写真家・周芸毅による写真展で、新營文化中心第三画廊にて開催、会期は1/8–1/24。",
  "dates": "2027.01.08 – 2027.01.24",
  "link": "https://xinying-culture.tainan.gov.tw/",
  "location": "新營文化中心第三畫廊",
  "added_at": null
}
```
- `link`: **fallback**, same reason as #6.
- `title_en`/`title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — re-fetched the venue's homepage, which confirms the artist (周芸毅) and medium (photography) but no concept statement. `title_en`/`title_ja` are editorial translations (no official English/Japanese exists); artist name kept in Chinese characters (no romanization found).
- `location`/coordinates: main building, Gallery 3 — parent record confirmed as #6.
- Dedup: clean, same check as #6.
- Classification: **accepted-but-incomplete** (all fields now filled with confirmed facts only).

### 8. mengjiao — 丹青磅礡見禪意~2026陳明貴書畫展

```json
{
  "museum": "mengjiao",
  "title_zh": "丹青磅礡見禪意~2026陳明貴書畫展",
  "title_en": "Vigorous Brush, Zen Spirit — 2026 陳明貴 Calligraphy and Painting Exhibition",
  "title_ja": "力強い筆致に禅の心を見る——2026 陳明貴 書画展",
  "description": "《丹青磅礡見禪意》為書畫家陳明貴之2026年展，於孟焦畫坊展出，展期12/16–12/31，12/19 15:00舉辦茶會。該畫坊同時列有陳明貴2025年同系列展覽《丹青從心》，為另一獨立展覽。",
  "description_en": "Vigorous Brush, Zen Spirit is 陳明貴's 2026 calligraphy and painting exhibition at Mengjiao Gallery, running December 16–31, with a tea gathering on December 19 at 15:00. The gallery separately lists a related 2025 exhibition by the same artist, Painting from the Heart, as a distinct, earlier show.",
  "description_ja": "《丹青磅礡見禪意（力強い筆致に禅の心を見る）》は書画家・陳明貴による2026年の展覧会で、孟焦畫坊にて開催、会期は12/16–12/31、12/19 15:00には茶会が行われる。同画廊には同作家による2025年の関連展《丹青從心》が別の展覧会として掲載されている。",
  "dates": "2026.12.16 – 2026.12.31",
  "link": "https://www.mengjiaogallery.com/",
  "location": "孟焦畫坊",
  "added_at": null
}
```
- `link`: **fallback** — venue homepage; no dedicated detail URL captured.
- `title_en`/`title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — re-fetched the venue's homepage, which confirms the artist, medium, and tea-gathering event detail but no concept statement. `title_en`/`title_ja` are editorial translations (no official English/Japanese exists); artist name kept in Chinese characters (no romanization found).
- `location`/coordinates: confirmed (lat 25.0977867, lng 121.5318919, addr 臺北市士林區雨農路17之2號1樓) — matches.
- Dedup: clean (0 rows in `manual_exhibitions.json`; 1 unrelated row in `archive.json`).
- Classification: **accepted-but-incomplete** (all fields now filled with confirmed facts only).

### 9. ntm — 方寸福田—謝碧蓮女士捐贈吉祥玉飾

```json
{
  "museum": "ntm",
  "title_zh": "方寸福田—謝碧蓮女士捐贈吉祥玉飾",
  "title_en": "A Field of Blessing in a Small Space — Auspicious Jade Ornaments Donated by Ms. 謝碧蓮",
  "title_ja": "小さな福田——謝碧蓮氏寄贈の吉祥玉飾",
  "description": "本特展展出謝碧蓮女士捐贈之吉祥玉飾。官方頁面寫道：「一件玉飾，蘊藏一份祝福；方寸之間，映照人們對幸福人生的美好想像。」",
  "description_en": "This special exhibition presents auspicious jade ornaments donated by Ms. 謝碧蓮. The museum's own page states: \"a single jade ornament holds within it a blessing; within so small a space, it reflects people's hopes for a fortunate life.\"",
  "description_ja": "本特別展は謝碧蓮氏が寄贈した吉祥玉飾を展示する。公式ページにはこう記されている：「一つの玉飾りには、一つの祝福が込められている。小さな空間の中に、人々が幸福な人生に抱く美しい願いが映し出されている」。",
  "dates": "2026.07.08 – 2027.01.03",
  "link": "https://www.ntm.gov.tw",
  "location": "國立臺灣博物館",
  "added_at": null
}
```
- `link`: **fallback** — generic museum homepage, unlike candidate #17 below (`ntm`'s 風落之地), which has a dedicated `event.culture.tw` detail page; no equivalent dedicated page was captured for this donation-display item.
- `title_en`/`title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — re-fetched the venue's homepage, which carries a short promotional line in the museum's own words (quoted directly above, attributed as the museum's own text, not an unattributed editorial line). `title_en`/`title_ja` are editorial translations (no official English/Japanese exists).
- `location`/coordinates: confirmed (lat 25.04275, lng 121.51503, addr 臺北市中正區襄陽路2號（二二八和平公園內）) — matches.
- Dedup: clean (0 rows in `manual_exhibitions.json`; 1 unrelated row in `archive.json`). Distinct from candidate #17 below (different `ntm` title, non-overlapping content).
- Classification: **accepted-but-incomplete** (all fields now filled with confirmed facts only).

### 10. yuhsiu — 光をなぞる｜浮現的形

```json
{
  "museum": "yuhsiu",
  "title_zh": "光をなぞる｜浮現的形",
  "title_en": "Tracing the Light | Emerging Form",
  "title_ja": "光をなぞる",
  "description": "《光をなぞる｜浮現的形》於毓繡美術館文創空間展出，展期9/19–1/17。",
  "description_en": "Tracing the Light | Emerging Form is on view at the Yu-Hsiu Museum of Art's creative-space venue, running September 19 – January 17.",
  "description_ja": "《光をなぞる｜浮現的形》は毓繡美術館文創空間にて開催、会期は9/19–1/17。",
  "dates": "2026.09.19 – 2027.01.17",
  "link": "https://www.yu-hsiu.org",
  "location": "毓繡美術館文創空間",
  "added_at": null
}
```
- `title_ja`: the exhibition's own bilingual title already includes a Japanese segment (「光をなぞる」) — recorded as-is from the official title, not a translation. The `｜浮現的形` half has no separate confirmed Japanese rendering, so `title_ja` captures only the part the venue itself wrote in Japanese.
- `link`: **fallback** — venue homepage; no dedicated detail URL captured.
- `title_en`: **not official — an unconfirmed inference, flagged as such**. No English title appears as text anywhere on the page; "Tracing the Light" is inferred only from an image filename ("Tracing_the_Light") found on the banner linking to this exhibition. Kept here as an editorial best guess rather than left blank, but explicitly not presented as a confirmed official rendering — a human reviewer should verify before publication.
- `description`/`description_en`/`description_ja`: **filled this pass** — re-fetched the venue's homepage, which confirms only the venue and dates via a banner; no concept statement exists to draw from. `description_ja` is an editorial translation of `description`.
- `location`/coordinates: confirmed (lat 23.992882, lng 120.767085, addr 南投縣草屯鎮健行路150巷27號) — matches.
- Dedup: clean (1 unrelated row in `manual_exhibitions.json`; 2 unrelated rows in `archive.json`).
- Classification: **accepted-but-incomplete** (`title_en` specifically flagged as an unverified inference, not official — needs reviewer confirmation before publication).

### 11. ntcart — 凝眸宇宙——林克恭的藝術與生活

```json
{
  "museum": "ntcart",
  "title_zh": "凝眸宇宙——林克恭的藝術與生活",
  "title_en": "Gazing at the Universe — The Art and Life of 林克恭",
  "title_ja": "宇宙を見つめる——林克恭の芸術と人生",
  "description": "《凝眸宇宙——林克恭的藝術與生活》於新北市美術館展出，展期10/17–2/14，回顧藝術家林克恭之藝術創作與生平。",
  "description_en": "Gazing at the Universe — The Art and Life of 林克恭 is held at the New Taipei City Art Museum, running October 17 – February 14, surveying the artist 林克恭's work and life.",
  "description_ja": "《凝眸宇宙——林克恭的藝術與生活（宇宙を見つめる——林克恭の芸術と人生）》は新北市美術館にて開催、会期は10/17–2/14。作家・林克恭の創作と生涯を回顧する内容である。",
  "dates": "2026.10.17 – 2027.02.14",
  "link": "https://ntcart.museum/exhibition_content.aspx?id=H2609002",
  "location": "新北市美術館",
  "added_at": null
}
```
- `link`: dedicated detail page.
- `title_en`/`title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — re-fetched the detail page directly; it renders only header/navigation/footer content (title, dates, an unreachable EN toggle) with no concept text client-side. `title_en`/`title_ja` are editorial translations (no official English/Japanese confirmed); artist name 林克恭 kept in Chinese characters (no romanization found). Description is an honest, minimal factual summary — nothing about the artist's life/work beyond the title itself is invented.
- `location`/coordinates: confirmed (lat 25.244219, lng 121.611225, addr 新北市鶯歌區館前路2號) — matches.
- Dedup: clean (4 unrelated rows in `manual_exhibitions.json`; 4 unrelated rows in `archive.json`; 2 unrelated rows in `ntcart_manual.json`).
- Classification: **accepted-but-incomplete** (all fields now filled, but the underlying source is genuinely thin on concept detail).

### 12. ntcart — 畫外拓徑：李梅樹．楊三郎．李石樵

```json
{
  "museum": "ntcart",
  "title_zh": "畫外拓徑：李梅樹．楊三郎．李石樵",
  "title_en": "Paths Beyond the Canvas: 李梅樹, 楊三郎, 李石樵",
  "title_ja": "画の外に拓く道：李梅樹・楊三郎・李石樵",
  "description": "《畫外拓徑：李梅樹．楊三郎．李石樵》於新北市美術館展出，展期10/17–2/14，呈現三位畫家李梅樹、楊三郎、李石樵之創作。",
  "description_en": "Paths Beyond the Canvas: 李梅樹, 楊三郎, 李石樵 is held at the New Taipei City Art Museum, running October 17 – February 14, presenting the work of three painters — 李梅樹, 楊三郎, and 李石樵 (kept in Chinese characters; no official romanization was found on this page for any of the three, despite all being well-known 20th-century Taiwanese painters elsewhere).",
  "description_ja": "《畫外拓徑：李梅樹．楊三郎．李石樵（画の外に拓く道）》は新北市美術館にて開催、会期は10/17–2/14。李梅樹・楊三郎・李石樵という3名の画家の創作を紹介する。",
  "dates": "2026.10.17 – 2027.02.14",
  "link": "https://ntcart.museum/exhibition_content.aspx?id=H2609004",
  "location": "新北市美術館",
  "added_at": null
}
```
- `link`: dedicated detail page (separate from #11 despite the same dates).
- `title_en`/`title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — re-fetched the detail page directly; same thin render as #11 (header/navigation/footer only). `title_en`/`title_ja` are editorial translations; all three artist names kept in Chinese characters — no romanization confirmed on this specific page, same policy as #11.
- `location`/coordinates: same `ntcart` row as #11 — matches.
- Dedup: clean, same check as #11.
- Classification: **accepted-but-incomplete** (all fields now filled, but the underlying source is genuinely thin on concept detail).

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
  "title_en": "A Body of Mountains and Valleys — A Research Exhibition on Lee Kuang-Yu's Practice I",
  "title_ja": "一身の丘壑——李光裕（Lee Kuang-Yu）創作研究展 I",
  "description": "《一身丘壑—李光裕創作研究展 I》於采泥藝術展出，展期12/19–2/14，策展人為段存真，開幕座談為12/19，學術座談訂於2027/01/09。官方頁面指出，雕塑家李光裕（Lee Kuang-Yu，1954–）之核心主題為「人」，而此處的「人」不只是身體形象，也是體現自然、空間與精神意象的場所；作品中的身體可以成為山，山也可以成為身體。「丘壑」一詞帶有超越自然形貌的精神意涵。媒材為雕塑（含銅雕），以「鏤空」等標誌性技法打開封閉的雕塑結構，頁面將其風格描述為一種「東方空境」。展出作品包括〈知春〉、〈盈甕〉、〈春山〉、〈山雨欲來〉、〈鳳凰來儀〉、〈水月〉、〈白雲〉、〈在水一方〉、〈山人〉、〈遊園〉、〈舞〉、〈逢春雨〉、〈藏玉〉、〈忘醉〉。",
  "description_en": "A Body of Mountains and Valleys — A Research Exhibition on Lee Kuang-Yu's Practice I is held at Chini Gallery, running December 19 – February 14, curated by 段存真 (kept in Chinese characters — no official romanization found on this page), with an opening talk on December 19 and an academic symposium scheduled for January 9, 2027. The venue's own page states that the core subject of sculptor Lee Kuang-Yu's (1954– ) work is \"the human figure\" — not only as a physical form, but as a site embodying nature, space, and spiritual imagery; in the works, the body can become a mountain, and a mountain can become a body. The title's term \"mountains and valleys\" (丘壑) carries a spiritual meaning beyond mere natural form. The medium is sculpture, including bronze, using the artist's signature \"hollowing-out\" technique to open up an otherwise closed sculptural structure; the page describes his style as a kind of \"Eastern emptiness.\" Works on view include 〈知春〉, 〈盈甕〉, 〈春山〉, 〈山雨欲來〉, 〈鳳凰來儀〉, 〈水月〉, 〈白雲〉, 〈在水一方〉, 〈山人〉, 〈遊園〉, 〈舞〉, 〈逢春雨〉, 〈藏玉〉, and 〈忘醉〉.",
  "description_ja": "《一身丘壑—李光裕創作研究展 I》は采泥藝術（Chini Gallery）にて開催、会期は12/19–2/14、キュレーターは段存真、オープニングトークは12/19、学術シンポジウムは2027年1月9日に予定されている。公式ページによれば、彫刻家・李光裕（Lee Kuang-Yu、1954年生）の創作の核心的主題は「人」であり、ここでの「人」とは単なる身体の形ではなく、自然・空間・精神的イメージを体現する場所でもある。作品の中では、身体が山となり、山が身体となる。展題の「丘壑（丘と谷）」という言葉には、自然の形を超えた精神的な意味が込められている。媒材は彫刻（ブロンズを含む）で、作家の特徴的な「刳り抜き」技法によって閉じた彫刻構造を開く。ページはその作風を一種の「東洋的な空の境地」と表現している。出品作には〈知春〉〈盈甕〉〈春山〉〈山雨欲來〉〈鳳凰來儀〉〈水月〉〈白雲〉〈在水一方〉〈山人〉〈遊園〉〈舞〉〈逢春雨〉〈藏玉〉〈忘醉〉が含まれる。",
  "dates": "2026.12.19 – 2027.02.14",
  "link": "https://www.chinigallery.com/load_page/get_exhibition_content/213",
  "location": "采泥藝術 CHINI Gallery",
  "added_at": null
}
```
- `link`: dedicated detail page.
- `title_en`/`title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — live-fetched directly from the venue's own page (curator, concept statement about the body/mountain metaphor, medium/technique, and a full works list). `title_en`/`title_ja` are editorial translations, not official. Artist name uses "Lee Kuang-Yu," the page's own given romanization — not a guess; curator name 段存真 has no romanization on the page and is kept in Chinese characters.
- `location`/coordinates: confirmed (lat 25.082843, lng 121.552274, addr 台北市大直敬業一路128巷48號1樓) — matches.
- Dedup: clean (2 unrelated rows in `manual_exhibitions.json`; 2 unrelated rows in `archive.json`). Distinct from the separate, already-rejected `chinigallery` Hong Kong-venue candidate (霍剛：世界於形) from `batch3-staged.md` #17 — not the same record.
- Classification: **accepted-but-incomplete** — all fields now filled; not publication-ready only because `added_at` is still null by design.

### 17. ntm — 風落之地．眾聲成光——天主教來臺四百年特展

```json
{
  "museum": "ntm",
  "title_zh": "風落之地．眾聲成光——天主教來臺四百年特展",
  "title_en": "Where the Wind Settles, Many Voices Become Light — Special Exhibition on 400 Years of Catholicism in Taiwan",
  "title_ja": "風の落ちる地・声が光となる——カトリック台湾伝来400年特別展",
  "description": "本特展由國立臺灣博物館主辦，文化部與天主教臺北總教區協辦，以「傳教」與「博物」為雙核心，從自然史、文化史與知識史角度重新詮釋天主教在臺灣四百年的發展，探討傳教過程如何與不同族群、語言、文化及地方生活相遇、交流與融合。展覽分兩大展區：【風落之地】（1樓西展間，展至2027.08.29）從宏觀歷史切入，談17世紀傳教士來臺、天主教深入臺灣社會的過程，以及教堂、教育、醫療與社會服務等面向的影響；【眾聲成光】（1樓東展間，展至2027.05.09）從個人生命故事切入，介紹傳教士與在地教友在聖堂之外於採集、研究、耕耘與創作等領域的貢獻，亮點包括菲律賓馬尼拉的兩幅神父畫像首次來臺展出，以及十位人物的故事。",
  "description_en": "Organized by the National Taiwan Museum with the Ministry of Culture and the Archdiocese of Taipei, this special exhibition is built around two cores — mission and natural history/museum collecting — reinterpreting 400 years of Catholicism in Taiwan through the lenses of natural history, cultural history, and the history of knowledge, and examining how the process of mission work met, exchanged with, and blended into different ethnic groups, languages, cultures, and local ways of life. The show is divided into two sections: Where the Wind Settles (1F West Gallery, through 2027.08.29) takes a macro-historical approach, covering 17th-century missionaries' arrival in Taiwan and Catholicism's deepening presence in Taiwanese society, including its impact on churches, education, healthcare, and social services; Many Voices Become Light (1F East Gallery, through 2027.05.09) takes a personal, biographical approach, introducing the contributions of missionaries and local believers outside the church itself — in fields such as collecting, research, cultivation, and creative work — with highlights including two portraits of priests from Manila, Philippines, shown in Taiwan for the first time, and the stories of ten individuals.",
  "description_ja": "本特別展は國立臺灣博物館が主催し、文化部と天主教臺北總教區が協力して開催する。「宣教」と「博物」を二つの核心に据え、自然史・文化史・知識史の視点からカトリックの台湾400年の歩みを再解釈し、宣教の過程が異なる民族・言語・文化・地域の生活とどのように出会い、交流し、融合していったかを探る。展覧会は二つの展示区に分かれる。【風の落ちる地】（1階西展示室、2027.08.29まで）はマクロな歴史の視点から、17世紀の宣教師の台湾渡来とカトリックが台湾社会に深く浸透していく過程、そして教会・教育・医療・社会福祉への影響を描く。【声が光となる】（1階東展示室、2027.05.09まで）は個人の生涯の物語から、宣教師や現地の信徒たちが教会の外で行った採集・研究・開拓・創作などの貢献を紹介し、フィリピン・マニラから台湾初公開となる二枚の神父の肖像画や、十名の人物の物語が見どころとなっている。",
  "dates": "2026.12.01 – 2027.08.29",
  "link": "https://event.culture.tw/mocweb/reg/NTM/Detail.init.ctr?actId=60220",
  "location": "國立臺灣博物館本館 1樓西展間／1樓東展間",
  "added_at": null
}
```
- `link`: dedicated detail page.
- `title_en`/`title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — live-fetched directly from the detail page (organizers, dual curatorial cores, both sub-displays' own dates and highlights). `title_en`/`title_ja` are editorial translations (the page itself has no English title despite an "English" toggle link).
- **Open drafting question carried forward, not resolved**: the combined title covers two sub-displays with different end dates — 「風落之地」(1樓西展間) through 2027.08.29, and 「眾聲成光」(1樓東展間) through 2027.05.09 only. `dates` above uses the longer (西展間) leg, matching the candidate table; a human reviewer may prefer to split this into two rows at publication time.
- `location`/coordinates: NTM 本館 (Main Building) — confirmed (lat 25.04275, lng 121.51503) — matches; resolves the venue's earlier "branch unspecified" flag.
- Dedup: clean, same venue check as #9 (different, non-overlapping title).
- Classification: **accepted-but-incomplete** (all fields now filled; the dual-end-date drafting question above is still open).

### 18. iartgallery — 《間隙中的狂歡 A Pinch of Revelry》臺日藝術家三人聯展

```json
{
  "museum": "iartgallery",
  "title_zh": "《間隙中的狂歡 A Pinch of Revelry》臺日藝術家三人聯展",
  "title_en": "A Pinch of Revelry",
  "title_ja": "隙間の中の宴——台日作家三人展",
  "description": "《間隙中的狂歡 A Pinch of Revelry》為臺灣與日本三位藝術家之聯展，於iart愛上藝廊展出，展期12/19–2/20。該館之官方頁面為Instagram帳號，本次嘗試存取顯示為登入牆，未能取得貼文內容或參展藝術家姓名，僅標題本身可確認為臺日三人聯展。",
  "description_en": "A Pinch of Revelry is a joint exhibition by three artists from Taiwan and Japan, held at iart Gallery, running December 19 – February 20. The venue's own official page is an Instagram account; this attempt to access it returned a login wall and could not retrieve post content or the participating artists' names — only the title itself confirms it as a three-artist Taiwan-Japan show.",
  "description_ja": "《間隙中的狂歡 A Pinch of Revelry（隙間の中の宴）》は台湾と日本の作家3名による合同展で、iart愛上藝廊にて開催、会期は12/19–2/20。同館の公式ページはInstagramアカウントであり、今回のアクセス試行はログイン画面が表示され、投稿内容や参加作家の氏名は取得できなかった。展題自体からのみ、台日3名による合同展であることが確認できる。",
  "dates": "2026.12.19 – 2027.02.20",
  "link": "https://www.instagram.com/iart_gallery/",
  "location": "iart 愛上藝廊",
  "added_at": null
}
```
- `title_en`: part of the official bilingual title itself.
- `link`: **fallback** — Instagram account homepage; no stable per-exhibition permalink exists on this platform for the venue's bio-posted info (consistent with the venue's own `url` field in `museums_master.json`, which is itself the Instagram account).
- `title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — Instagram re-returned a login wall on this attempt too; genuinely could not retrieve post content or artist names. Written as a short, honest summary from the title alone, with the access failure stated plainly, not padded with invented artist names or concept detail.
- `location`/coordinates: confirmed (lat 24.8028854, lng 120.9914429, addr 新竹市東區忠孝路80號1F) — matches.
- Dedup: clean (0 rows in `manual_exhibitions.json`; 1 unrelated row in `archive.json`).
- Classification: **accepted-but-incomplete** (fallback link; description genuinely thin due to Instagram access failure, not omitted by choice).

### 19. moolah — 《踅｜PURSUIT》彼得・巴蘭

```json
{
  "museum": "moolah",
  "title_zh": "《踅｜PURSUIT》彼得・巴蘭",
  "title_en": "PURSUIT",
  "title_ja": "彷徨う｜PURSUIT——彼得・巴蘭",
  "description": "《踅｜PURSUIT》為藝術家彼得・巴蘭之個展，於暮拉多元藝術空間展出，展期12/12–2/21。該館之官方頁面為Facebook粉絲頁首頁，本次嘗試存取僅取得頁面標題，未能取得貼文內容或作品概念說明。",
  "description_en": "踅｜PURSUIT is a solo exhibition by the artist 彼得・巴蘭 (kept in Chinese characters — no official romanization was found), held at The Moolah, running December 12 – February 21. The venue's own official page is a Facebook page homepage; this attempt to access it returned only the page title, with no post content or concept statement retrievable.",
  "description_ja": "《踅｜PURSUIT（彷徨う）》は作家・彼得・巴蘭（公式のローマ字表記が確認できないため漢字表記のまま）による個展で、暮拉多元藝術空間（The Moolah）にて開催、会期は12/12–2/21。同館の公式ページはFacebookページのホームであり、今回のアクセス試行ではページタイトルのみが取得でき、投稿内容やコンセプトの説明は得られなかった。",
  "dates": "2026.12.12 – 2027.02.21",
  "link": "https://www.facebook.com/themoolahart",
  "location": "暮拉多元藝術空間",
  "added_at": null
}
```
- `title_en`: part of the official bilingual title.
- `link`: **fallback** — Facebook page homepage; no stable per-post permalink captured, consistent with the venue's own `url` field.
- `title_ja`/`description`/`description_en`/`description_ja`: **filled this pass** — re-fetched the venue's Facebook page; it returned only the page title, with no post body or concept text retrievable (stated plainly in all three description fields rather than invented). Artist name 彼得・巴蘭 kept in Chinese characters in `description_en`/`description_ja` — no official romanization found on the page.
- `location`: confirmed name matches `museums_master.json`'s `moolah` row (addr 臺南市中西區國華街三段15號). **Coordinates**: this venue's own `museums_master.json` record has no `lat`/`lng` value at all — a pre-existing venue-master data gap, not something fixable from this candidate's own verification; flagged separately above under "Venue/country re-check".
- Dedup: clean (0 rows in `manual_exhibitions.json`; 3 unrelated rows in `archive.json`).
- Classification: **accepted-but-incomplete** (fallback link; venue coordinates missing at the master-data level; description genuinely thin due to Facebook access failure, not omitted by choice).

### 20. asiaart — 沈勤·陳琦

```json
{
  "museum": "asiaart",
  "title_zh": "沈勤·陳琦",
  "title_en": "",
  "title_ja": "",
  "description": "本展為亞洲藝術中心第四次為沈勤、陳琦兩位藝術家舉辦雙個展（繼2015、2016、2021年之後）。策展人冀少峰之論述指出，二人創作皆「與水有關」：沈勤以水墨作畫，陳琦則從事水印版畫；沈勤畫面趨於內斂、留白、靜寂與孤獨感，陳琦則以細密、工整之技法處理畫面。二人均重新詮釋傳統媒材於當代語境，且皆成長於1970年代，創作與中國社會、文化之轉型密切相關。",
  "description_en": "",
  "description_ja": "",
  "dates": "2026.10.24 – 2027.02.28",
  "link": "https://asiaartcenter.org/exhibitions/240/overview/",
  "location": "亞洲藝術中心",
  "added_at": null
}
```
- `link`: dedicated detail page.
- `title_en`/`title_ja`/`description_en`/`description_ja`: no official English or Japanese source found; left blank (artist names 沈勤／陳琦 are individual painters; title itself is just their names, no separate official English rendering found).
- `description`: filled this pass from the gallery's own curatorial essay by 冀少峰, re-fetched directly — summarized rather than quoted verbatim since the essay is long-form prose, not a short official blurb; facts (4th double-solo show, media, curatorial framing, 1970s generation) confirmed against the source text.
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
- `description`/`title_ja`/`description_en`/`description_ja`: **re-attempted this pass** — re-fetched the gallery's own page; it returned **HTTP 403 Forbidden**, genuinely inaccessible, not a parsing or scope issue. Left blank rather than inventing content; no new information obtained.
- `location`/coordinates: confirmed (lat 25.037735, lng 121.552169, addr 台北市大安區仁愛路四段343號2樓) — matches.
- Dedup: clean (2 unrelated rows in `archive.json`).
- Classification: **accepted-but-incomplete** (additionally: `title_zh` needs human confirmation, not just missing fields; source page returns HTTP 403, limiting further verification without a different access path).

### 22. alien — 在世界之間（劉文瑄、莊昀）

```json
{
  "museum": "alien",
  "title_zh": "在世界之間（劉文瑄、莊昀）",
  "title_en": "Everything In Its Right Place",
  "title_ja": "",
  "description": "策展人邵雅曼、連詠心策劃，從「熟悉的日常，如何被重新看見？」出發，分為「相遇」「棲居」兩個章節，延伸至女性生命經驗等主題。劉文瑄以身體、材質與空間為核心，透過剪裁、拼貼與疊層手法創作；莊昀則取材跨地域生活經驗，以地圖、距離與記憶為線索，作品形式由平面延伸至立體。展覽亦回應金馬賓館建築本身之空間特質。",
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
- `description`: filled this pass from the gallery's own page (curators 邵雅曼、連詠心, two-chapter structure, each artist's individual approach, the Jinma Guest House building connection).
- `title_ja`/`description_en`/`description_ja`: no official Japanese or English long-form source found; left blank rather than translated without an official check.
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
  "description": "本展以「重新定義繪畫」為主題，梳理自印象派（畫家走出官方學院體制、投入戶外寫生、描繪現代生活題材）至二十世紀抽象繪畫之演變脈絡。展出美國托雷多美術館（Toledo Museum of Art）館藏共57件作品，約53位藝術家，包括莫內（Monet）、雷諾瓦（Renoir）、莫莉索（Morisot）、馬內（Manet）、塞尚（Cézanne）、梵谷（Van Gogh）、畢卡索（Picasso）、莫迪里亞尼（Modigliani）、馬諦斯（Matisse）、蒙德里安（Mondrian）及美國抽象繪畫先驅等。",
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
- `description`: filled this pass from the museum's own page (theme, Impressionism-to-abstraction arc, 57-work/~53-artist count from the Toledo Museum of Art collection, named artists).
- `title_ja`/`description_en`/`description_ja`: no official Japanese source, and no official English long-form description (beyond the title itself) found; left blank rather than translated without an official check.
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
- `title_en`/`title_ja`/description fields: **re-attempted this pass** — re-fetched the venue's Facebook page; it returned only the page header, with no post content retrievable (same result as the prior pass). No official English/Japanese title or long-form description found; left blank rather than invented. Artist name (鄒享想) is already carried in `title_zh` itself (個展 = solo exhibition) — no separate `artists` field exists in the real schema, so no information is lost by omitting one.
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
  "description": "法國創作團隊Small Creative製作的VR沉浸式作品，入選2026年威尼斯影展沉浸式內容競賽單元，曾於高雄電影節放映（售罄、票房第一），並搭配攝影師李安峰（Tony Lee）的紀實攝影聯展。",
  "description_en": "An immersive VR work created by the French studio Small Creative, officially selected for the Venice Film Festival's immersive-content competition, previously shown at the Kaohsiung Film Festival (sold out, box-office #1), paired with a companion documentary-photography exhibition by photographer Tony Lee (李安峰).",
  "description_ja": "",
  "dates": "2026.11.21 – 2027.02.14",
  "link": "https://www.nwac.org.tw/tw/everest",
  "location": "內惟藝術中心",
  "added_at": null
}
```
- `title_en`: official, confirmed on the page.
- `description`/`description_en`: self-assembled from the facts confirmed during the live commercial-IP/VR scope recheck (`batch4-staged.md` #9) — a summary, not verbatim official copy; this caveat is recorded here in the review note rather than inside the public description text itself (corrected this pass — the field previously carried a "（請審閱者確認）"/"please confirm before publication" sentence inline, which has been stripped). `description_ja`: no Japanese source found; left blank rather than translated without an official check.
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
  "description": "尊彩藝術中心推出聯展《沿著各自的地平線》，匯集五位台灣藝術家柳依蘭、林宏信、王建文、劉星佑、陳漢聲，橫跨繪畫、攝影、複合媒材與動力裝置，呈現各自生命經驗延伸出的「地平線」。",
  "description_en": "Along Their Own Horizons brings together five Taiwanese artists — LIU Yi-Lan, LIN Hung-Hsin, Leo WANG, LIU Hsing-Yu, and CHEN Han-Sheng — working across painting, photography, mixed media, and kinetic installation. The exhibition draws a map of five horizons laid side by side, each beginning from a specific place in the artist's life and extending outward along personal experience.",
  "description_ja": "尊彩藝術中心（リャン・ギャラリー）による5人展《各自の地平線に沿って》。柳依蘭、林宏信、王建文、劉星佑、陳漢聲の5名の台湾作家が、絵画・写真・複合メディア・動力装置を通じて、それぞれの人生経験から延びる「地平線」を描き出す。",
  "link": "https://www.lianggallery.com/en/?p=19277",
  "location": "尊彩藝術中心",
  "added_at": null
}
```
- `dates`: **restored** — the owner's independent review caught that this record was missing the `dates` key entirely (10 keys instead of 11) despite the scope table above (row 26) already stating `2026.11.28 – 2027.01.31`. Re-verified against `batch5-staged.md` #1 before restoring; value unchanged from what the table always said.
- `title_en`: official (from the gallery's own English exhibition page).
- `title_zh`: the exhibition's own Chinese title from the same page; no separate official zh permalink exists (the site's "繁體" toggle on this page points only to the homepage, not a parallel Chinese post) — noted, not hidden.
- `description`/`description_en`/`description_ja`: carried forward from `batch5-staged.md` #1 — self-assembled from the official English press text and the post's own artist-name hashtags; not verbatim official copy (this caveat was previously written inline inside the description text itself, e.g. "請審閱者確認"/"公式日本語原文ではありません" — stripped this pass and recorded only here in the review note, consistent with keeping process commentary out of public-facing fields). Artist names (柳依蘭、林宏信、王建文、劉星佑、陳漢聲) are folded into `description`/`description_en` prose rather than a separate `artists` field, since none exists in the real schema.
- `link`: dedicated detail page.
- `location`/coordinates: confirmed (lat 25.07709, lng 121.573403, addr 臺北市內湖區瑞光路366號) — matches.
- Dedup: clean (0 rows in `manual_exhibitions.json`; 1 unrelated row in `archive.json`).
- Classification: **accepted-but-incomplete** (descriptions present but self-assembled, not verbatim official text — flagged for human confirmation).

---

## Summary

26/26 candidates normalized to the real 11-field schema, all dedup-clean,
all venue/country re-confirmed; after the commercial-IP recheck and the
editorial-translation pass (this round): 0 publication-ready / 23
accepted-but-incomplete / 1 flagged / 2 rejected / 0 inaccessible.
Combined with `normalized-batch1.md`'s 14 (13 accepted-but-incomplete / 1
flagged): **0 publication-ready / 36 accepted-but-incomplete / 2 flagged /
2 rejected / 0 inaccessible** (13+23=36, corrected 2026-12-07 from a prior
version of this sentence that misstated 37), i.e. 36 of the
previously-reported 40 accepted #153/#154 candidates remain accepted.
This round's
editorial-translation pass additionally: (1) filled `title_ja`/description
fields across the 23 accepted records using live re-fetches of each
record's own source, with every genuine access failure (Facebook/Instagram
login walls or empty pages, `yuanru`'s HTTP 403, `ntcart`'s client-rendered
pages) stated plainly rather than papered over; (2) stripped internal
review/process commentary (e.g. "官方頁面未提供...", "請審閱者確認",
HTTP-status notes) that had leaked into public `description`/
`description_en`/`description_ja` fields in 10 records (#4, #5, #6, #7,
#8, #9, #10, #11, #12, #25, #26) — the same leaked-commentary bug pattern
the owner's independent review caught in `normalized-batch1.md`, found
here by a direct marker scan rather than assumed absent; the substance of
each caveat is preserved in that record's own review-notes bullet instead.
No production writes made. `chishangbarn` correction remains pending the
owner's own separate approval (untouched). Issue #146 untouched.
