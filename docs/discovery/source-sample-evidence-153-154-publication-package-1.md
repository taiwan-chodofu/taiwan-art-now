# #153/#154 Publication Package 1 — review-only, no production writes

## Scope

Six candidates named explicitly for a first publication batch, by their
original `normalized-batch1.md` ordinal (preserved, not renumbered):

| ordinal | museum | title_zh |
|---|---|---|
| #1 | xinyingculture | 疊憶之痕—林煊哲創作個展 |
| #3 | 99dac | 2026王忠龍創作個展 |
| #7 | redgold | 一鯨落萬物生：蕭珮宜個展 |
| #11 | ntuamuseum | 博物館即劇場 - 全場入戲 |
| #13 | artemin | 觀看的見證 |
| #14 | guirenculture | 美之映象--海映森林油畫協會會員聯展 |

**This file does not write to `manual_exhibitions.json`, `archive.json`,
or `museums_master.json`. No production write and no merge of publication
changes has been made. `added_at` is kept `null` on every candidate below
until actual publication. Pending the owner's explicit approval.**

## Independent verification performed this pass

1. **"CI 5/5 green and mergeable" claim (as of `228ceda`): still not
   independently verifiable.** GitHub's unauthenticated API rate limit
   was exhausted earlier this session; the scheduled recheck has not yet
   reported back. Not reported as confirmed.
2. **"main manual 158 + archive 467" claim: confirmed exact.** Pulled
   `origin/main`'s own `manual_exhibitions.json` (158 rows under
   `exhibitions`) and `archive.json` (467 rows under `exhibitions`)
   directly — both match exactly.
3. **"No exact museum/title_zh match for the urgent 14" claim: confirmed
   for all 14**, not only the 6 named here — ran an exact-match script
   against both files; zero collisions.
4. **"Correct 37 to 36 accepted" claim: confirmed, and traced to its exact
   cause.** `normalized-batch1.md` (13 accepted) + `normalized-batch2.md`
   (23 accepted) = 36, not the 37 two sentences in `normalized-batch2.md`
   stated. It was a pure combined-tally arithmetic slip (also undercounted
   combined `flagged` as 1 instead of 2) — not a request to reclassify any
   individual candidate. Fixed in both sentences (commit `f27ad94`); no
   candidate's own disposition changed. `yuanru` (batch2 #21) remains
   `accepted-but-incomplete`, unchanged — considered and explicitly
   rejected as an alternative explanation, since applying it would itself
   have produced an inconsistent 35, not 36 (see `CURRENT.md` for the
   full reasoning trail).
5. **"Remaining seven gaps": confirmed, unchanged.** `title_ja` is missing
   in 7 of `normalized-batch2.md`'s 23 accepted-but-incomplete records
   (`asiaart`, `yuanru`, `alien`, `fubon`, `ffffff`, `nwac`, `liang`) —
   independently recounted and matching the validator's own report. These
   are genuine source-access limits (thin pages, one HTTP 403), already
   documented per-record in `normalized-batch2.md`. Tracked separately;
   does not block this package, since none of the 7 overlap with the 6
   candidates below.
6. **Recheck of each of the 6 candidates' own official page** (title,
   dates, venue/room, quotes) — done live this pass, not reused from
   memory. Two findings applied as edits (below); everything else matched
   the existing record exactly.

## Findings applied as edits (already committed, review-only — no
## production file touched)

- **`guirenculture`**: `location` upgraded `歸仁文化中心` →
  `歸仁文化中心第二畫廊`. Live re-fetch of the candidate's own page
  confirms room "第二畫廊"; the existing `manual_exhibitions.json` row for
  this venue/date range is at "第一畫廊" — confirms genuine non-duplicate,
  now verifiable from the record itself. Commit `0c97eb0`.
- **`ntuamuseum`**: `location` enriched `國立臺灣藝術大學有章藝術博物館` →
  `國立臺灣藝術大學有章藝術博物館主館2、3樓`. Live re-fetch confirms "主館2、3樓".
  Non-duplicate status was already clear from title + the existing row's
  three differently-named galleries; this is additive precision only.
  Commit `fe08cc6`.

## Findings surfaced but NOT applied (flagged for owner decision, not
## acted on without being asked)

- **`redgold`**: the venue's page also attributes a critic essay —
  "憂傷的華麗：蕭珮宜的繪畫圖像" by 王嘉驥 — containing a second quote from the
  artist ("生與死、消逝與生成之間的關係"). Not added to `description`/
  `description_en`/`description_ja`; the current description already
  carries the exhibition's core concept and one verbatim quote. Adding
  the essay attribution would expand scope beyond what was asked.
- **`artemin`**: the page carries a second artist quote not currently in
  the record — "製作者能做的事很少。" Same treatment: noted, not added.
- **Schema gap found in production, not in the normalized-batch schema:**
  `manual_exhibitions.json` rows on `main` carry an `artists` field (126
  present / 28 empty-list / 4 absent, out of 158) that is **not** part of
  the 11-field schema used throughout `normalized-batch1.md`/
  `normalized-batch2.md`. None of the 6 candidates below currently have
  this field populated. A plausible value for each is derivable from the
  record's own `title_zh`/`description` text (shown in the proposed diff
  below, clearly marked as proposed, not confirmed) — this is new to this
  pass and needs the owner's confirmation before any real append, since
  it's outside the schema this whole review-only process has tracked.

## Three axes, reported separately per the instruction

| ordinal | museum | editorial completeness | source verification | release approval |
|---|---|---|---|---|
| #1 | xinyingculture | all 11 tracked fields filled | confirmed live, exact match | **pending** |
| #3 | 99dac | all 11 tracked fields filled | confirmed live, exact match | **pending** |
| #7 | redgold | all 11 tracked fields filled | confirmed live, exact match (+1 optional enrichment available, not applied) | **pending** |
| #11 | ntuamuseum | all 11 tracked fields filled | confirmed live, exact match; `location` enriched this pass | **pending** |
| #13 | artemin | all 11 tracked fields filled | confirmed live, exact match (+1 optional enrichment available, not applied) | **pending** |
| #14 | guirenculture | all 11 tracked fields filled | confirmed live, exact match; `location` corrected this pass | **pending** |

None of the 6 are marked `publication-ready` by
`scripts/validate_source_inventory_batches.py`'s own definition, purely
because `added_at` is kept `null` by design pending actual publication —
not a content gap.

## Exact candidate payloads (final, as of this pass)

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

```json
{
  "museum": "99dac",
  "title_zh": "2026王忠龍創作個展",
  "title_en": "2026 王忠龍 Solo Exhibition",
  "title_ja": "2026 王忠龍 個展",
  "description": "《2026王忠龍創作個展》為藝術家王忠龍之個人創作展，於99°藝術中心展出，開幕日為11月7日15:00。",
  "description_en": "2026 王忠龍 Solo Exhibition is a solo exhibition by the artist 王忠龍 at 99° Art Center, opening November 7 at 15:00.",
  "description_ja": "《2026王忠龍創作個展》は、芸術家王忠龍による個展で、99°藝術中心にて開催、開幕は11月7日15:00。",
  "dates": "2026.11.07 – 2026.12.26",
  "link": "https://99dac.com/exhibition-detail.php?id=259",
  "location": "九十九度藝術中心",
  "added_at": null
}
```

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

```json
{
  "museum": "guirenculture",
  "title_zh": "美之映象--海映森林油畫協會會員聯展",
  "title_en": "Image of Beauty — Haiying Forest Oil Painting Association (海映森林油畫協會) Member Exhibition",
  "title_ja": "美の映象──海映森林油画協会（海映森林油畫協會）会員展",
  "description": "海映森林油畫協會的成員背景各異，卻都著迷於油彩的溫度與厚度。藉著油彩的堆疊，在調色盤上反覆試探，在光影間捕捉瞬間，把生活的片段、情感的起伏，一筆一劃遊走於畫布。畫畫於我們，不只是表達也是沉澱—讓人安靜、專注、愉悅，也讓視野不知不覺變得更寬。",
  "description_en": "Members of the Haiying Forest Oil Painting Association (海映森林油畫協會) come from varied backgrounds, but share a fascination with the warmth and thickness of oil paint. Layering pigment and testing color on the palette, they capture fleeting moments of light and shadow, tracing fragments of daily life and shifts of feeling stroke by stroke across the canvas. For these painters, making a picture is not only a means of expression but also a way of settling the mind — quieting, focusing, and bringing pleasure, while gradually widening how they see the world.",
  "description_ja": "海映森林油画協会のメンバーは背景もさまざまだが、油彩の温度と厚みに魅せられている点は共通する。パレットの上で色を試し、絵具を重ねながら、光と影が生み出す瞬間を捉え、日常の断片や感情の起伏を一筆ごとに画布へ描き出す。彼らにとって絵を描くことは、表現であると同時に心を落ち着けるための行為でもあり、静かで集中した喜びをもたらしながら、知らぬ間に視野を広げていく。",
  "dates": "2026.11.27 – 2026.12.20",
  "link": "https://gueirencultural.tainan.gov.tw/calendar/31Q7TrKYVLZt",
  "location": "歸仁文化中心第二畫廊",
  "added_at": null
}
```

## Proposed append-only diff against fresh `main`

**Not applied. Shown for review only.** This conforms the 6 payloads above
to production's *actual* 12-key schema and key order (discovered this
pass — see "Schema gap" above), appending them at the end of
`manual_exhibitions.json`'s `exhibitions` array, in the same order as the
table above. `artists` values below are a **proposed, unconfirmed
best-effort extraction** from each record's own `title_zh`/`description`
— solo-show artist names are unambiguous; `ntuamuseum`'s 14 names are
listed verbatim in its own `description`; `guirenculture` is left `[]`
because the source text names the association, not individual members
(consistent with 28 existing production rows that also use `[]`). All of
this requires the owner's confirmation before any real write.

```diff
--- a/manual_exhibitions.json
+++ b/manual_exhibitions.json
@@ end of "exhibitions" array @@
+    {
+      "museum": "xinyingculture",
+      "title_zh": "疊憶之痕—林煊哲創作個展",
+      "title_en": "Traces of Layered Memory — 林煊哲 Solo Exhibition",
+      "title_ja": "重なる記憶の痕—林煊哲個展",
+      "dates": "2026.11.27 – 2026.12.13",
+      "location": "新營文化中心第二畫廊",
+      "link": "https://xinying-culture.tainan.gov.tw/?inter=activity&id=6&did=945",
+      "description": "林煊哲創作個展《疊憶之痕》，以「疊憶」手法探討「行跡」與「印象」，呈現經身體經驗塑形的風景與創作中疊加的想像層次，試圖跳脫傳統風景畫框架，將自然視為「行跡」與「個人訊號」的集合，探討情感脈絡、記憶延續，及人與環境關係的流動。",
+      "description_en": "Lin Hsuan-che's solo exhibition Traces of Layered Memory uses a layered-memory approach to explore \"traces of movement\" and \"impressions,\" presenting landscapes shaped by bodily experience overlaid with imagined, utopian layers added during creation. The artist treats nature as a collection of traces and personal signals, moving beyond conventional landscape painting to explore emotional continuity, memory, and the shifting relationship between people and their environment.",
+      "description_ja": "林煊哲個展《疊憶之痕（重なる記憶の痕）》は、「行跡」と「印象」を「疊憶」という手法で描き出す。身体的経験が形づくる風景に、創作過程で加えられた理想郷的な層が重なる。自然を単なる風景ではなく「行跡」と「個人的信号」の集積として捉え、従来の風景画の枠組みを超えようとする試みである。感情の連なり、記憶の継続性、人と環境の関係の変化を主題とする。",
+      "artists": ["林煊哲"],
+      "added_at": null
+    },
+    {
+      "museum": "99dac",
+      "title_zh": "2026王忠龍創作個展",
+      "title_en": "2026 王忠龍 Solo Exhibition",
+      "title_ja": "2026 王忠龍 個展",
+      "dates": "2026.11.07 – 2026.12.26",
+      "location": "九十九度藝術中心",
+      "link": "https://99dac.com/exhibition-detail.php?id=259",
+      "description": "《2026王忠龍創作個展》為藝術家王忠龍之個人創作展，於99°藝術中心展出，開幕日為11月7日15:00。",
+      "description_en": "2026 王忠龍 Solo Exhibition is a solo exhibition by the artist 王忠龍 at 99° Art Center, opening November 7 at 15:00.",
+      "description_ja": "《2026王忠龍創作個展》は、芸術家王忠龍による個展で、99°藝術中心にて開催、開幕は11月7日15:00。",
+      "artists": ["王忠龍"],
+      "added_at": null
+    },
+    {
+      "museum": "redgold",
+      "title_zh": "一鯨落萬物生：蕭珮宜個展",
+      "title_en": "A Whale Falls, And All Things Thrive: Solo Exhibition of Hsiao Pei-i",
+      "title_ja": "鯨、落ちて、すべてが生きる：蕭珮宜個展",
+      "dates": "2026.11.14 – 2026.12.27",
+      "location": "赤粒藝術 Red Gold Fine Art",
+      "link": "https://www.redgoldfineart.com/exhibit_info/20660",
+      "description": "蕭珮宜的繪畫創作以版畫為基底，透過金箔、銀箔、洋金箔等箔材與手繪上色，疊加於印製底圖之上。創作脈絡由浮世繪風格、環境廢墟場景，發展至近期以海洋為主題之系列。《一鯨落萬物生》以鯨落（鯨魚死亡後軀體滋養深海生態）為意象，呈現其「海洋不僅是終點，更是生命更新之所」的觀點。藝術家自述：「我希望繪畫能成為讓不同生命尺度並存的空間。」",
+      "description_en": "Hsiao Pei-i's painting practice is built on a printmaking base — silkscreen and gold, silver, and metal foils, with hand-applied color layered over the printed image. Her work has moved from ukiyo-e-inspired pieces and scenes of environmental ruin to a recent series centered on the ocean. A Whale Falls, And All Things Thrive takes the image of a whale fall — a dead whale's body sustaining deep-sea life — to present the ocean not as an endpoint but as a place where life renews. In the artist's own words: \"I hope painting can become a space where different scales of life can coexist.\"",
+      "description_ja": "蕭珮宜の絵画は版画を基底とし、金箔・銀箔・洋金箔を手描きの彩色とともに印刷された図像の上に重ねる技法による。浮世絵の影響を受けた作品や環境破壊の情景から出発し、近年は海洋をテーマとする連作へと展開している。《一鯨落萬物生》は、鯨の死骸が深海の生態を育む「鯨骨生物群集」のイメージを借り、海洋を終着点ではなく生命が更新される場として描く。作家自身の言葉：「絵画が、異なる生命の尺度が共存できる空間になればと願う。」",
+      "artists": ["蕭珮宜"],
+      "added_at": null
+    },
+    {
+      "museum": "ntuamuseum",
+      "title_zh": "博物館即劇場 - 全場入戲",
+      "title_en": "The Museum as Theater: Fully Immersed",
+      "title_ja": "博物館は劇場である：全場入戲",
+      "dates": "2026.10.28 – 2026.12.19",
+      "location": "國立臺灣藝術大學有章藝術博物館主館2、3樓",
+      "link": "https://museum.ntua.edu.tw/c01.asp?kk=5118",
+      "description": "《博物館即劇場－全場入戲》由國立臺灣藝術大學有章藝術博物館與該校表演藝術學院共同策劃，將博物館轉化為舞台，使典藏研究、創作與表演實踐成為觀眾可觀看、可感知的經驗。展場動線依排練室、後台、觀眾席、前台、舞台等劇場空間配置。子題《江戶物語：浮世繪的娛樂與想像》聚焦江戶時代娛樂、流行與名人文化之浮世繪圖像。作品涵蓋雕塑、裝置、錄像、繪畫、攝影與服裝等媒材。參展藝術家：石孟鑫、何宇森、李健儀、邵慈、周川智、周晏旭、胡宮雪娜、耿傑生、蕭祐杰、傅雅雯、黃麟詠、曾薇如、賴怡璋、盧昉。",
+      "description_en": "The Museum as Theater: Fully Immersed is co-organized by the Youzhang Art Museum and the School of Performing Arts at National Taiwan University of Arts, turning the museum itself into a stage where collection research, art-making, and performance practice become experiences visitors watch and feel. The exhibition layout moves through a theater's own spaces — rehearsal room, backstage, auditorium, front stage, and stage. A sub-theme, Tales of Edo: Entertainment and Imagination in Ukiyo-e, covers Ukiyo-e images of Edo-period entertainment, fashion, and celebrity culture. Works span sculpture, installation, video, painting, photography, and costume.",
+      "description_ja": "《博物館即劇場－全場入戲（博物館は劇場である）》は、國立臺灣藝術大學有章藝術博物館と同校表演藝術學院の共同企画で、博物館そのものを舞台に変え、収蔵研究・創作・舞台実践を観客が見て感じる経験へと転化する。会場構成は、稽古場・舞台裏・客席・舞台前・舞台という劇場の空間配置をなぞる。副テーマ《江戶物語：浮世繪的娛樂與想像》は、江戸時代の娯楽・流行・著名人文化を描く浮世絵を扱う。出品作は彫刻・インスタレーション・映像・絵画・写真・衣裳など多岐にわたる。",
+      "artists": ["石孟鑫", "何宇森", "李健儀", "邵慈", "周川智", "周晏旭", "胡宮雪娜", "耿傑生", "蕭祐杰", "傅雅雯", "黃麟詠", "曾薇如", "賴怡璋", "盧昉"],
+      "added_at": null
+    },
+    {
+      "museum": "artemin",
+      "title_zh": "觀看的見證",
+      "title_en": "Witness of Seeing",
+      "title_ja": "見ることの証言—伏流物件",
+      "dates": "2026.11.28 – 2026.12.26",
+      "location": "Artemin Gallery",
+      "link": "https://www.artemingallery.com/portfolio-item/the-undercurrent-object-witness-of-seeing/",
+      "description": "臻品藝廊年度藝術家具展，由「伏流物件」（1987年生於台中，現居台南）帶來燈具、家具與生活物件之創作，模糊功能與美學之界線。官方頁面寫道：「這些作品以製作代替書寫，把日常的觀看轉化為可以觸摸、可以使用的形體。」「伏流」意指潛藏於地表之下流動的水，呼應創作者長期靜觀日常之創作方法；展名亦指「觀看」不僅是製作者之觀看，亦包含觀者此刻之在場。",
+      "description_en": "Artemin Gallery's annual art-furniture exhibition presents lighting and furniture by The Undercurrent Object (伏流物件, born 1987 in Taichung, now based in Tainan), work that blurs the line between function and aesthetics. The venue's own page states: \"these works use making in place of writing, turning everyday acts of looking into objects that can be touched, used, and lived with.\" The name 伏流 (\"undercurrent\") refers to water flowing unseen beneath the surface, echoing a practice built on long, quiet observation of daily life; the exhibition's title also points to the viewer's own presence in the moment of looking, not only the maker's.",
+      "description_ja": "臻品藝廊（Artemin Gallery）の年次アート家具展。「伏流物件（The Undercurrent Object）」（1987年台中生まれ、現在台南在住）による照明・家具作品を展示し、機能と美の境界をあいまいにする。公式サイトにはこう記されている：「これらの作品は、書くことの代わりに作ることによって、日常の『見る』という行為を、触れて使える形へと転化する」。「伏流」とは地表下を見えずに流れる水を指し、日常を静かに観察し続ける制作態度と響き合う。展覧会のタイトルはまた、作り手の視線だけでなく、観る者自身がその場に在ることも意味している。",
+      "artists": ["伏流物件"],
+      "added_at": null
+    },
+    {
+      "museum": "guirenculture",
+      "title_zh": "美之映象--海映森林油畫協會會員聯展",
+      "title_en": "Image of Beauty — Haiying Forest Oil Painting Association (海映森林油畫協會) Member Exhibition",
+      "title_ja": "美の映象──海映森林油画協会（海映森林油畫協會）会員展",
+      "dates": "2026.11.27 – 2026.12.20",
+      "location": "歸仁文化中心第二畫廊",
+      "link": "https://gueirencultural.tainan.gov.tw/calendar/31Q7TrKYVLZt",
+      "description": "海映森林油畫協會的成員背景各異，卻都著迷於油彩的溫度與厚度。藉著油彩的堆疊，在調色盤上反覆試探，在光影間捕捉瞬間，把生活的片段、情感的起伏，一筆一劃遊走於畫布。畫畫於我們，不只是表達也是沉澱—讓人安靜、專注、愉悅，也讓視野不知不覺變得更寬。",
+      "description_en": "Members of the Haiying Forest Oil Painting Association (海映森林油畫協會) come from varied backgrounds, but share a fascination with the warmth and thickness of oil paint. Layering pigment and testing color on the palette, they capture fleeting moments of light and shadow, tracing fragments of daily life and shifts of feeling stroke by stroke across the canvas. For these painters, making a picture is not only a means of expression but also a way of settling the mind — quieting, focusing, and bringing pleasure, while gradually widening how they see the world.",
+      "description_ja": "海映森林油画協会のメンバーは背景もさまざまだが、油彩の温度と厚みに魅せられている点は共通する。パレットの上で色を試し、絵具を重ねながら、光と影が生み出す瞬間を捉え、日常の断片や感情の起伏を一筆ごとに画布へ描き出す。彼らにとって絵を描くことは、表現であると同時に心を落ち着けるための行為でもあり、静かで集中した喜びをもたらしながら、知らぬ間に視野を広げていく。",
+      "artists": [],
+      "added_at": null
+    },
```

## Hard constraints respected this pass

No `#146` work. No identity-system activation. No paid API calls. No
`chishangbarn` changes. No production writes. No merge of PR #154 or of
this publication package into `main`. Existing ordinal order and field
keys preserved throughout.
