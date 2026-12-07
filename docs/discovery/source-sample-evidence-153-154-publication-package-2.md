# Publication Package 2 — next 23 candidates from normalized-batch2.md

Prepared 2026-12-07 per the owner's "並行して次の23件の掲載準備も進めてください" instruction
on PR #160. Scope: the 23 accepted-but-incomplete records from
`docs/discovery/source-sample-evidence-153-normalized-batch2.md` (all 26 records
minus #13/#14/#15 huashan, which were corrected to flagged/rejected in a prior
pass and are explicitly NOT part of this package).

Same discipline as package 1 (`source-sample-evidence-153-154-publication-package-1.md`,
now `release/153-154-batch1-draft` / PR #160): every record below was re-fetched
live today (2026-12-07) against its own official source, not just re-used from
the normalized-batch2.md pass. `added_at` stays `null` for every record until
actual publication, per the same rule used for package 1.

**This is a review-only package. No release branch has been built yet and no
write to `manual_exhibitions.json` has been made.**

**Update 2026-12-07 (same day): the owner resolved the three open items below.**
tcma #2 → include all 34 names (no change needed, already the default in this
doc). fubon #23 → include everyone; see that record's own note — a full
53-name checklist could not be found anywhere live despite an extended search,
so only the 11 individually-named artists found across the venue's own page
and secondary press coverage are listed; the remaining ~42 are not fabricated.
ntm #17 → split into two rows; done below (17a/17b).

## What changed vs. the normalized-batch2.md text (this pass)

- **xinyingculture #6** (《陶澤心靈Ⅱ》): `title_ja` house-style fix — removed an
  internal space, same class of fix as package 1's 99dac (`"陶、心を潤す II——江富山 陶芸展"`
  → `"陶、心を潤す II——江富山陶芸展"`).
- **xinyingculture #7** (光線&幾何與故事): found a dedicated detail page
  (`?inter=activity&id=6&did=965`, same pattern as #1/#6's own dedicated pages)
  with a real verbatim concept statement and a featured-works list — upgraded
  `link` and `description`/`description_en`/`description_ja` accordingly.
- **ntm #9** (方寸福田): found a dedicated detail page (`actId=60174`) with
  substantially richer verbatim text (co-curator, donation context, auspicious
  motifs, jade science) than the homepage-only version in normalized-batch2.md —
  upgraded `link` and all three description fields.
- **yuhsiu #10**: found the artist's name (陳思妏 / May Chen), previously
  missing entirely, plus real concept text about light and molten glass on a
  dedicated page (`/exhibition/2/data/46`) — added `artists` and upgraded
  descriptions. The existing `title_en` "unconfirmed inference" flag is
  re-confirmed, not lifted — still no real English title exists on the page.
- **iartgallery #18** and **moolah #19**: found a genuine content-quality bug —
  both records' public `description` fields had leaked review-process
  commentary ("本次嘗試存取顯示為登入牆..." / "this attempt to access it
  returned...") directly into the public-facing text, the same defect class as
  an earlier leaked-commentary regression already caught and fixed elsewhere in
  this project. Rewritten below to state the access limitation as a plain
  factual sentence without first-person process narration, in all three
  languages.
- **nwac #25**: added a verbatim official tagline found on the page, as a
  supplement to (not replacement of) the existing self-assembled summary, which
  remains factually accurate.
- All other 16 records: live-reverified, no change from normalized-batch2.md's
  own text; `dedup_status` reconfirmed clean against the current
  `release/153-154-batch1-draft` state (164 rows, package 1's 6 already
  included) for every one.

## Records

### 1. thecube — Sjana-i maw！去玩吧 / 盡情探索吧：Skadang X Kipatauw 的探索與共作

```json
{
  "museum": "thecube",
  "title_zh": "Sjana-i maw！去玩吧 / 盡情探索吧：Skadang X Kipatauw 的探索與共作",
  "title_en": "Sjana-i maw! Let's Play / Let's Explore: Exploration and Collaboration across Skadang X Kipatauw",
  "title_ja": "Sjana-i maw！遊びに行こう／思い切り探検しよう：Skadang X Kipatauwの探求と共作",
  "dates": "2026.11.28 – 2027.01.17",
  "location": "立方計劃空間",
  "link": "https://thecubespace.com/project/2026treetreetreeperson-zh/",
  "description": "森人策劃之展覽，延續同團隊2026年初在凱達格蘭文化館的展覽，從歷史檔案回到生活現場，呈現研究者走進太魯閣砂卡礑（Skadang）與北投社（Kipatauw）後的發現。展覽不急於給出答案，也不描繪浪漫化的原鄉，而是呈現尚未說完的故事與仍在發生的關係。",
  "description_en": "Curated by the Senjin team, this exhibition continues a show the same team held in early 2026 at the Ketagalan Culture Center, moving from historical archives back into lived, present-day settings — presenting what researchers found after spending time with Truku Skadang and the Kipatauw community in Beitou. The show does not rush to offer answers or paint a romanticized image of an ancestral homeland; instead it brings forward stories still unfinished and relationships still in motion.",
  "description_ja": "森人（センジン）のチームによる企画で、同チームが2026年初頭に凱達格蘭文化館で行った展覧会の続編にあたる。歴史資料から生活の現場へと視点を戻し、研究者が太魯閣（タロコ）のスカダン（Skadang）と北投のキパタウ（Kipatauw）コミュニティで見出したものを提示する。展覧会は答えを急がず、理想化された故郷の姿を描くこともしない。",
  "artists": ["Natnaree Riewpaiboon (Qwarux)", "溫思妮", "郭向凌", "歐靜雲", "盧威佑"],
  "added_at": null
}
```
- artists: 5 participants per the venue's own page; 4 of 5 kept in Chinese characters (no official romanization found); Natnaree Riewpaiboon's Latin-script spelling is the page's own.

### 2. tcma — 蠍子與青蛙：國巨基金會典藏展

```json
{
  "museum": "tcma",
  "title_zh": "蠍子與青蛙：國巨基金會典藏展",
  "title_en": "The Scorpion and the Frog: Masterworks from the YAGEO Foundation Collection",
  "title_ja": "蠍と蛙：ヤゲオ財団コレクション展",
  "dates": "2026.11.20 – 2027.04.04",
  "location": "臺中市立美術館",
  "link": "https://www.tcam.museum/zh/exhibition/thescorpionandthefrog",
  "description": "本展精選國巨基金會典藏中66件作品，橫跨文藝復興至當代，其中55件首度在臺灣公開展出；策展人為常駐紐約、現任伊斯頓基金會策展人菲利普・拉瑞特－史密斯（Philip Larratt-Smith）。展名取自一則俄國寓言：蠍子請青蛙載牠渡河，卻因無法違背本性而在途中螫傷青蛙，兩者最終一同沉沒。",
  "description_en": "Drawing 66 works from the YAGEO Foundation collection spanning the Renaissance to the present (55 shown in Taiwan for the first time), this exhibition is curated by Philip Larratt-Smith, New York-based curator at the Easton Foundation. The title comes from a Russian fable: a scorpion asks a frog to carry it across a river, then stings the frog mid-crossing, unable to override its own nature — both sink together.",
  "description_ja": "本展はヤゲオ財団コレクションより、ルネサンスから現代までを横断する66点を厳選し、うち55点は台湾初公開となる。キュレーターはニューヨーク在住、イーストン財団のキュレーターを務めるフィリップ・ララット＝スミス（Philip Larratt-Smith）。展覧会名はロシアの寓話に由来する。",
  "artists": ["Bruges School (anonymous)", "Francis Bacon", "Georg Baselitz", "Louise Bourgeois", "Maurizio Cattelan", "Adriaen Coorte", "Thomas Demand", "Marlene Dumas", "Lucian Freud", "Artemisia Gentileschi", "David Hockney", "Anselm Kiefer", "Gustav Klimt", "Jeff Koons", "Master of the Magdalene Legend (anonymous)", "Piet Mondrian", "Barnett Newman", "Jacob Cornelisz van Oostsanen", "Francis Picabia", "Pablo Picasso", "Man Ray", "Gerhard Richter", "Auguste Rodin", "Mark Rothko", "Thomas Ruff", "Sanyu", "Egon Schiele", "Thomas Schütte", "Thomas Struth", "Hiroshi Sugimoto", "Tintoretto", "Cy Twombly", "Danh Vo", "Andy Warhol"],
  "added_at": null
}
```
- artists: **34 names, all individually credited on the venue's own page** — included in full per the ntuamuseum precedent (package 1: list what the official page itself names, not an arbitrary subset). **Owner confirmed 2026-12-07: include all 34.**

### 3. tcma — 妹島和世＋西沢立衛／SANAA展「環境與建築」(合作藝術家：沃爾特．尼德邁爾)

```json
{
  "museum": "tcma",
  "title_zh": "妹島和世＋西沢立衛／SANAA展「環境與建築」(合作藝術家：沃爾特．尼德邁爾)",
  "title_en": "Kazuyo Sejima + Ryue Nishizawa / SANAA Architecture & Environment featuring Walter Niedermayr",
  "title_ja": "妹島和世＋西沢立衛／SANAA展「環境と建築」（コラボレーション・アーティスト：ヴァルター・ニーダーマイヤー）",
  "dates": "2027.01.30 – 2027.05.09",
  "location": "臺中市立美術館",
  "link": "https://www.tcam.museum/zh/exhibition/kazuyo-sejima-ryue-nishizawa-sanaa-architecture-environment",
  "description": "本展以「環境與建築」為主題，展出SANAA、妹島和世建築設計事務所與西澤立衛建築設計事務所的設計實踐，以及三者之間相互影響的合作活動。義大利藝術家沃爾特．尼德邁爾（Walter Niedermayr）與SANAA合作逾25年，展出以「越界的空間：對話」為主題，將《Bildraum S》（SANAA建築）與《Alpine Landschaften》（阿爾卑斯山景）系列並置。",
  "description_en": "Organized around the theme \"Environment and Architecture,\" this exhibition presents the design practice of SANAA, Kazuyo Sejima & Associates, and Office of Ryue Nishizawa, along with the collaborative activity among the three. Italian artist Walter Niedermayr, who has collaborated with SANAA for over 25 years, contributes a section titled \"Space Across Boundaries: A Dialogue,\" juxtaposing his Bildraum S series (on SANAA's architecture) with his Alpine Landschaften series.",
  "description_ja": "本展は「環境と建築」をテーマに、SANAA、妹島和世建築設計事務所、西沢立衛建築設計事務所の設計実践と、三者の間で積み重ねられた共同的な活動を紹介する。SANAAと25年以上協働してきたイタリアの作家ヴァルター・ニーダーマイヤーは「境界を越える空間：対話」と題するセクションで、SANAAの建築を写した《Bildraum S》シリーズとアルプスの風景を捉えた《Alpine Landschaften》シリーズを並置する。",
  "artists": ["妹島和世 (Kazuyo Sejima)", "西澤立衛 (Ryue Nishizawa)", "沃爾特．尼德邁爾 (Walter Niedermayr)"],
  "added_at": null
}
```

### 4. projectfulfill — 信封、紙毯與線－李凱真個展

```json
{
  "museum": "projectfulfill",
  "title_zh": "信封、紙毯與線－李凱真個展",
  "title_en": "Envelopes, a Paper Blanket and Thread",
  "title_ja": "封筒、紙の毛布、そして糸——李凱真個展",
  "dates": "2026.12.05 – 2027.01.23",
  "location": "就在藝術空間",
  "link": "https://www.projectfulfill.com/",
  "description": "李凱真個展《信封、紙毯與線》，於就在藝術空間展出，開幕為12月5日14:00；1月16日15:00舉辦藝術家座談，與談人為國立彰化師範大學美術學系教授王品驊。",
  "description_en": "Envelopes, a Paper Blanket and Thread is a solo exhibition by Lee Kai-Chen (李凱真) at Project Fulfill Art Space, opening December 5 at 14:00, with an artist talk on January 16 at 15:00 featuring Wang Pin-Hua, Professor in the Department of Fine Art at National Changhua University of Education.",
  "description_ja": "李凱真による個展「封筒、紙の毛布、そして糸」。就在藝術空間（Project Fulfill Art Space）にて開催、開幕は12月5日14:00。1月16日15:00には国立彰化師範大学美術学系教授・王品驊を対談相手としたアーティストトークが行われる。",
  "artists": ["李凱真"],
  "added_at": null
}
```

### 5. moca — 成為志工的現場

```json
{
  "museum": "moca",
  "title_zh": "成為志工的現場",
  "title_en": "Becoming a Volunteer: The Site",
  "title_ja": "ボランティアになるという現場",
  "dates": "2026.11.28 – 2026.12.31",
  "location": "台北當代藝術館 MoCA Studio",
  "link": "https://www.moca.taipei",
  "description": "《成為志工的現場》於台北當代藝術館MoCA Studio（1樓R102–R103）展出，展期11/28–12/31，每日10:00–18:00。",
  "description_en": "Becoming a Volunteer: The Site runs at MoCA Studio (1F, R102–R103) within the Museum of Contemporary Art Taipei, November 28 – December 31, daily 10:00–18:00.",
  "description_ja": "《成為志工的現場（ボランティアになるという現場）》は台北當代藝術館（MoCA Taipei）のMoCA Studio（1階R102–R103）で開催、会期は11/28–12/31、毎日10:00–18:00。",
  "artists": [],
  "added_at": null
}
```
- artists: empty — no individual or group name given anywhere on the page.

### 6. xinyingculture — 《陶澤心靈Ⅱ》｜江富山陶藝創作展

```json
{
  "museum": "xinyingculture",
  "title_zh": "《陶澤心靈Ⅱ》｜江富山陶藝創作展",
  "title_en": "Pottery, Blessing the Mind II — 江富山 Ceramic Art Exhibition",
  "title_ja": "陶、心を潤す II——江富山陶芸展",
  "dates": "2026.10.01 – 2026.12.31",
  "location": "弎弌-和茗園「本田三一宅」（新營文化中心分點）",
  "link": "https://xinying-culture.tainan.gov.tw/",
  "description": "《陶澤心靈Ⅱ》為陶藝家江富山之創作展，於弎弌-和茗園「本田三一宅」（新營文化中心分點）展出，展期10/1–12/31。",
  "description_en": "Pottery, Blessing the Mind II is a ceramic art exhibition by 江富山, held at 弎弌-和茗園「本田三一宅」, a satellite venue of the Xinying Cultural Center, running October 1 – December 31.",
  "description_ja": "《陶澤心靈Ⅱ（陶、心を潤す II）》は陶芸家・江富山による創作展で、新營文化中心の分館である弎弌-和茗園「本田三一宅」にて開催、会期は10/1–12/31。",
  "artists": ["江富山"],
  "added_at": null
}
```
- `title_ja`: **fixed this pass** — "陶、心を潤す II——江富山 陶芸展" (spaced) → "陶、心を潤す II——江富山陶芸展" (compounded), same house-style fix class as package 1's 99dac.

### 7. xinyingculture — 光線&幾何與故事–周芸毅攝影展

```json
{
  "museum": "xinyingculture",
  "title_zh": "光線&幾何與故事–周芸毅攝影展",
  "title_en": "Light & Geometry & Story — 周芸毅 Photography Exhibition",
  "title_ja": "光と幾何と物語——周芸毅 写真展",
  "dates": "2027.01.08 – 2027.01.24",
  "location": "新營文化中心第三畫廊",
  "link": "https://xinying-culture.tainan.gov.tw/?inter=activity&id=6&did=965",
  "description": "《光線&幾何與故事》為攝影家周芸毅之攝影展，於新營文化中心第三畫廊展出，展期1/8–1/24。攝影不僅是影像紀錄，更是光影與情感的藝術對話。創作者以光影為語言，結合幾何線條、構圖與色彩，在田園風景中探索自然韻律，於人文景致間捕捉生命溫度，將日常景物轉化為富含詩意、意境與藝術感染力的視覺作品。展出作品包括〈家將座炮〉、〈妳的曲線妳的美〉、〈雪地奔馬〉、〈君不見佛〉。",
  "description_en": "Light & Geometry & Story is a photography exhibition by 周芸毅, held at Gallery 3 of the Xinying Cultural Center, running January 8–24. In the artist's own framing, photography is not only a record of images but an artistic dialogue of light, shadow, and feeling — using light and geometric line, composition, and color to trace nature's rhythm across pastoral landscapes and capture the warmth of life in humanistic scenes, turning everyday sights into visual works charged with poetry and artistic resonance. Works on view include 家將座炮, 妳的曲線妳的美, 雪地奔馬, and 君不見佛.",
  "description_ja": "《光線&幾何與故事（光と幾何と物語）》は写真家・周芸毅による写真展で、新營文化中心第三画廊にて開催、会期は1/8–1/24。写真は単なる映像の記録ではなく、光と影、そして感情をめぐる芸術的な対話である。作家は光と影を言語とし、幾何学的な線・構図・色彩を組み合わせ、田園風景の中に自然のリズムを探り、人文的な情景の中に生命の温度を捉え、日常の風景を詩情とアートの訴求力に富んだ視覚作品へと転化する。出品作には〈家將座炮〉〈妳的曲線妳的美〉〈雪地奔馬〉〈君不見佛〉が含まれる。",
  "artists": ["周芸毅"],
  "added_at": null
}
```
- `link`/`description`: **upgraded this pass** — found a dedicated detail page (`?inter=activity&id=6&did=965`) with a verbatim concept statement and a 4-work list, replacing the earlier fallback-homepage/thin-summary version.

### 8. mengjiao — 丹青磅礡見禪意~2026陳明貴書畫展

```json
{
  "museum": "mengjiao",
  "title_zh": "丹青磅礡見禪意~2026陳明貴書畫展",
  "title_en": "Vigorous Brush, Zen Spirit — 2026 陳明貴 Calligraphy and Painting Exhibition",
  "title_ja": "力強い筆致に禅の心を見る——2026 陳明貴 書画展",
  "dates": "2026.12.16 – 2026.12.31",
  "location": "孟焦畫坊",
  "link": "https://www.mengjiaogallery.com/",
  "description": "《丹青磅礡見禪意》為書畫家陳明貴之2026年展，於孟焦畫坊展出，展期12/16–12/31，12/19 15:00舉辦茶會。",
  "description_en": "Vigorous Brush, Zen Spirit is 陳明貴's 2026 calligraphy and painting exhibition at Mengjiao Gallery, running December 16–31, with a tea gathering on December 19 at 15:00.",
  "description_ja": "《丹青磅礡見禪意（力強い筆致に禅の心を見る）》は書画家・陳明貴による2026年の展覧会で、孟焦畫坊にて開催、会期は12/16–12/31、12/19 15:00には茶会が行われる。",
  "artists": ["陳明貴"],
  "added_at": null
}
```

### 9. ntm — 方寸福田—謝碧蓮女士捐贈吉祥玉飾

```json
{
  "museum": "ntm",
  "title_zh": "方寸福田—謝碧蓮女士捐贈吉祥玉飾",
  "title_en": "A Field of Blessings in a Small Space — Auspicious Jade Ornaments Donated by Ms. Hsieh Pi-Lien",
  "title_ja": "方寸の福田——謝碧蓮氏寄贈の吉祥玉飾",
  "dates": "2026.07.08 – 2027.01.03",
  "location": "國立臺灣博物館",
  "link": "https://event.culture.tw/mocweb/reg/NTM/Detail.init.ctr?actId=60174",
  "description": "玉，自古被譽為「石之美者」，不僅因其溫潤光澤受到珍視，更承載著人們對幸福、平安、富貴與長壽的深切期盼。近年來，謝碧蓮女士陸續捐贈三百餘件玉飾及文物予臺博館，讓這些珍貴藏品得以由個人珍藏轉化為公共文化資產，與社會大眾共享。本展由國立臺灣博物館與國立臺南藝術大學黃翠梅教授共同策劃，呈現成對蝴蝶、鯉魚躍龍門、麒麟、蝙蝠等吉祥紋飾，並介紹和闐玉、翡翠等玉石知識。「方寸福田」不只是玉飾之美的展示，更是一場關於人情、信念與文化記憶的交流。",
  "description_en": "Jade has long been praised as the \"finest of stones,\" prized not only for its warm luster but for carrying people's deep hopes for happiness, peace, wealth, and long life. In recent years Ms. Hsieh Pi-Lien has donated more than 300 jade ornaments and artifacts to the National Taiwan Museum, turning a personal collection into a shared public cultural asset. Co-curated with Prof. Huang Tsui-Mei of Tainan National University of the Arts, the exhibition presents auspicious motifs — paired butterflies, carp leaping through the dragon gate, qilin, and bats — alongside the science of nephrite and jadeite jade. \"A Field of Blessings in a Small Space\" is not only a display of jade's beauty, but an exchange about human feeling, belief, and cultural memory.",
  "description_ja": "玉は古来「石の中の美」と称えられ、その温潤な光沢だけでなく、幸福・平安・富貴・長寿への深い願いを込められてきた。近年、謝碧蓮氏は300点余りの玉飾・文物を國立臺灣博物館に寄贈し、個人の収蔵品を公共の文化資産へと転化した。本展は國立臺南藝術大学の黄翠梅教授と共同で企画され、対の蝶・鯉の滝登り（登龍門）・麒麟・蝙蝠などの吉祥文様や、和闐玉・翡翠といった玉の知識を紹介する。「方寸福田」は玉飾の美の展示であると同時に、人情・信念・文化的記憶をめぐる交流の場でもある。",
  "artists": [],
  "added_at": null
}
```
- `link`/`description`: **substantially upgraded this pass** — found a dedicated detail page (`actId=60174`) with rich verbatim text (co-curator, donation history, named motifs, jade science), replacing the earlier homepage-only thin version.
- artists: empty — this is a donation/thematic display; the donor (謝碧蓮) is not presented as "the artist."

### 10. yuhsiu — 光をなぞる｜浮現的形

```json
{
  "museum": "yuhsiu",
  "title_zh": "光をなぞる｜浮現的形",
  "title_en": "Tracing the Light | Emerging Form",
  "title_ja": "光をなぞる",
  "dates": "2026.09.19 – 2027.01.17",
  "location": "毓繡美術館文創空間",
  "link": "https://www.yu-hsiu.org/exhibition/2/data/46",
  "description": "《光をなぞる｜浮現的形》為藝術家陳思妏（May Chen）之展覽，於毓繡美術館文創空間展出，展期9/19–1/17。副標題「將流動的狀態，留存在光裡」——作品捕捉玻璃熔融時的流動狀態，於冷卻後固定成形，於透明玻璃中探索線條之牽引、堆疊與色彩之疊合。光線是作品的一部分，觀者的移動會改變所感知的質地與色彩。",
  "description_en": "Tracing the Light | Emerging Form is an exhibition by artist 陳思妏 (May Chen) at the Yu-Hsiu Museum of Art's creative-space venue, running September 19 – January 17. Its subtitle — \"preserving a flowing state within light\" — points to work that captures glass in its molten, flowing state, then fixes that state as it cools, exploring pulled lines, stacking, and overlapping color within transparent glass. Light is part of the work itself; as a viewer moves, the perceived texture and color shift.",
  "description_ja": "《光をなぞる｜浮現的形》は作家・陳思妏（May Chen）による展覧会で、毓繡美術館文創空間にて開催、会期は9/19–1/17。副題は「流動する状態を、光の中にとどめる」。作品はガラスが溶融している流動的な状態を捉え、冷却によって固定する。透明なガラスの中で、線の引き合い・積層・色の重なりを探る。光は作品の一部であり、観者の動きによって知覚される質感や色が変化する。",
  "artists": ["陳思妏 (May Chen)"],
  "added_at": null
}
```
- `title_en`: **still an unconfirmed inference, flag re-confirmed, not lifted** — re-checked live; no real English title exists as page text, "Tracing the Light" is still only an image filename. Needs human confirmation before publication, same as the prior pass.
- `artists`/`link`/`description`: **added/upgraded this pass** — artist name (陳思妏 / May Chen) and real concept text found on a dedicated page (`/exhibition/2/data/46`), previously missing entirely.

### 11. ntcart — 凝眸宇宙——林克恭的藝術與生活

```json
{
  "museum": "ntcart",
  "title_zh": "凝眸宇宙——林克恭的藝術與生活",
  "title_en": "Gazing at the Universe — The Art and Life of 林克恭",
  "title_ja": "宇宙を見つめる——林克恭の芸術と人生",
  "dates": "2026.10.17 – 2027.02.14",
  "location": "新北市美術館",
  "link": "https://ntcart.museum/exhibition_content.aspx?id=H2609002",
  "description": "《凝眸宇宙——林克恭的藝術與生活》於新北市美術館展出，展期10/17–2/14，回顧藝術家林克恭之藝術創作與生平。",
  "description_en": "Gazing at the Universe — The Art and Life of 林克恭 is held at the New Taipei City Art Museum, running October 17 – February 14, surveying the artist 林克恭's work and life.",
  "description_ja": "《凝眸宇宙——林克恭的藝術與生活（宇宙を見つめる——林克恭の芸術と人生）》は新北市美術館にて開催、会期は10/17–2/14。作家・林克恭の創作と生涯を回顧する内容である。",
  "artists": ["林克恭"],
  "added_at": null
}
```
- Page still renders only header/nav/footer client-side on re-fetch; genuinely thin, not a regression.

### 12. ntcart — 畫外拓徑：李梅樹．楊三郎．李石樵

```json
{
  "museum": "ntcart",
  "title_zh": "畫外拓徑：李梅樹．楊三郎．李石樵",
  "title_en": "Paths Beyond the Canvas: 李梅樹, 楊三郎, 李石樵",
  "title_ja": "画の外に拓く道：李梅樹・楊三郎・李石樵",
  "dates": "2026.10.17 – 2027.02.14",
  "location": "新北市美術館",
  "link": "https://ntcart.museum/exhibition_content.aspx?id=H2609004",
  "description": "《畫外拓徑：李梅樹．楊三郎．李石樵》於新北市美術館展出，展期10/17–2/14，呈現三位畫家李梅樹、楊三郎、李石樵之創作。",
  "description_en": "Paths Beyond the Canvas: 李梅樹, 楊三郎, 李石樵 is held at the New Taipei City Art Museum, running October 17 – February 14, presenting the work of three painters.",
  "description_ja": "《畫外拓徑：李梅樹．楊三郎．李石樵（画の外に拓く道）》は新北市美術館にて開催、会期は10/17–2/14。李梅樹・楊三郎・李石樵という3名の画家の創作を紹介する。",
  "artists": ["李梅樹", "楊三郎", "李石樵"],
  "added_at": null
}
```
- Same thin, client-side-gated page as #11; genuinely unchanged.

### 16. chinigallery — 一身丘壑—李光裕創作研究展 I

```json
{
  "museum": "chinigallery",
  "title_zh": "一身丘壑—李光裕創作研究展 I",
  "title_en": "A Body of Mountains and Valleys — A Research Exhibition on Lee Kuang-Yu's Practice I",
  "title_ja": "一身の丘壑——李光裕（Lee Kuang-Yu）創作研究展 I",
  "dates": "2026.12.19 – 2027.02.14",
  "location": "采泥藝術 CHINI Gallery",
  "link": "https://www.chinigallery.com/load_page/get_exhibition_content/213",
  "description": "《一身丘壑—李光裕創作研究展 I》於采泥藝術展出，展期12/19–2/14，策展人為段存真。雕塑家李光裕（1954–）之核心主題為「人」，而此處的「人」不只是身體形象，也是體現自然、空間與精神意象的場所；作品中的身體可以成為山，山也可以成為身體。媒材為雕塑（含銅雕），以「鏤空」等標誌性技法打開封閉的雕塑結構。",
  "description_en": "A Body of Mountains and Valleys — A Research Exhibition on Lee Kuang-Yu's Practice I is held at Chini Gallery, running December 19 – February 14, curated by 段存真. The venue's own page states that the core subject of sculptor Lee Kuang-Yu's (1954– ) work is \"the human figure\" — not only as a physical form, but as a site embodying nature, space, and spiritual imagery; in the works, the body can become a mountain, and a mountain can become a body. The medium is sculpture, including bronze, using the artist's signature \"hollowing-out\" technique.",
  "description_ja": "《一身丘壑—李光裕創作研究展 I》は采泥藝術（Chini Gallery）にて開催、会期は12/19–2/14、キュレーターは段存真。彫刻家・李光裕（1954年生）の創作の核心的主題は「人」であり、作品の中では、身体が山となり、山が身体となる。媒材は彫刻（ブロンズを含む）で、作家の特徴的な「刳り抜き」技法によって閉じた彫刻構造を開く。",
  "artists": ["李光裕 (Lee Kuang-Yu)"],
  "added_at": null
}
```

### 17a. ntm — 風落之地——天主教來臺四百年特展 (1樓西展間)

```json
{
  "museum": "ntm",
  "title_zh": "風落之地——天主教來臺四百年特展",
  "title_en": "Where the Wind Settles — Special Exhibition on 400 Years of Catholicism in Taiwan",
  "title_ja": "風の落ちる地——カトリック台湾伝来400年特別展",
  "dates": "2026.12.01 – 2027.08.29",
  "location": "國立臺灣博物館本館 1樓西展間",
  "link": "https://event.culture.tw/mocweb/reg/NTM/Detail.init.ctr?actId=60220",
  "description": "本特展由國立臺灣博物館主辦，文化部與天主教臺北總教區協辦，以「傳教」與「博物」為雙核心，重新詮釋天主教在臺灣四百年的發展。【風落之地】（1樓西展間）自宏觀歷史切入，與同館1樓東展間展出之【眾聲成光】（展至2027.05.09，較早結束）共構整場特展。",
  "description_en": "Organized by the National Taiwan Museum with the Ministry of Culture and the Archdiocese of Taipei, this special exhibition is built around two cores — mission and natural history/museum collecting — reinterpreting 400 years of Catholicism in Taiwan. Where the Wind Settles (1F West Gallery) takes a macro-historical approach, paired with Many Voices Become Light (1F East Gallery, same venue, through 2027.05.09 — an earlier closing date) as the exhibition's other half.",
  "description_ja": "本特別展は國立臺灣博物館が主催し、文化部と天主教臺北總教區が協力して開催する。「宣教」と「博物」を二つの核心に据え、カトリックの台湾400年の歩みを再解釈する。【風の落ちる地】（1階西展示室）はマクロな歴史の視点から構成され、同館1階東展示室で開催の【声が光となる】（2027.05.09まで、終了日はこちらより早い）とともに特別展全体を成す。",
  "artists": [],
  "added_at": null
}
```

### 17b. ntm — 眾聲成光——天主教來臺四百年特展 (1樓東展間)

```json
{
  "museum": "ntm",
  "title_zh": "眾聲成光——天主教來臺四百年特展",
  "title_en": "Many Voices Become Light — Special Exhibition on 400 Years of Catholicism in Taiwan",
  "title_ja": "声が光となる——カトリック台湾伝来400年特別展",
  "dates": "2026.12.01 – 2027.05.09",
  "location": "國立臺灣博物館本館 1樓東展間",
  "link": "https://event.culture.tw/mocweb/reg/NTM/Detail.init.ctr?actId=60220",
  "description": "本特展由國立臺灣博物館主辦，文化部與天主教臺北總教區協辦，以「傳教」與「博物」為雙核心，重新詮釋天主教在臺灣四百年的發展。【眾聲成光】（1樓東展間）自個人生命故事切入，介紹傳教士與在地教友於採集、研究、耕耘與創作等領域的貢獻，與同館1樓西展間展出之【風落之地】（展至2027.08.29，較晚結束）共構整場特展。",
  "description_en": "Organized by the National Taiwan Museum with the Ministry of Culture and the Archdiocese of Taipei, this special exhibition is built around two cores — mission and natural history/museum collecting — reinterpreting 400 years of Catholicism in Taiwan. Many Voices Become Light (1F East Gallery) takes a personal, biographical approach, introducing the contributions of missionaries and local believers in fields such as collecting, research, cultivation, and creative work, paired with Where the Wind Settles (1F West Gallery, same venue, through 2027.08.29 — a later closing date) as the exhibition's other half.",
  "description_ja": "本特別展は國立臺灣博物館が主催し、文化部と天主教臺北總教區が協力して開催する。「宣教」と「博物」を二つの核心に据え、カトリックの台湾400年の歩みを再解釈する。【声が光となる】（1階東展示室）は個人の生涯の物語から、宣教師や現地の信徒たちの採集・研究・開拓・創作等における貢献を紹介し、同館1階西展示室で開催の【風の落ちる地】（2027.08.29まで、終了日はこちらより遅い）とともに特別展全体を成す。",
  "artists": [],
  "added_at": null
}
```
- **Owner confirmed 2026-12-07: split into two rows** (done above, 17a/17b) rather than one row using the longer end date. Both rows share the same `museum`/`link`/opening date; each description cross-references the other half and its own distinct end date so neither reads as incomplete on its own.

### 18. iartgallery — 《間隙中的狂歡 A Pinch of Revelry》臺日藝術家三人聯展

```json
{
  "museum": "iartgallery",
  "title_zh": "《間隙中的狂歡 A Pinch of Revelry》臺日藝術家三人聯展",
  "title_en": "A Pinch of Revelry",
  "title_ja": "隙間の中の宴——台日作家三人展",
  "dates": "2026.12.19 – 2027.02.20",
  "location": "iart 愛上藝廊",
  "link": "https://www.instagram.com/iart_gallery/",
  "description": "《間隙中的狂歡 A Pinch of Revelry》為臺灣與日本三位藝術家之聯展，於iart愛上藝廊展出，展期12/19–2/20。該館官方頁面為Instagram帳號，目前僅能確認其為臺日三人聯展，詳細參展藝術家與作品概念尚無法取得。",
  "description_en": "A Pinch of Revelry is a joint exhibition by three artists from Taiwan and Japan, held at iart Gallery, running December 19 – February 20. The venue's official page is an Instagram account; only the title itself is currently confirmable as a three-artist Taiwan-Japan show, and the participating artists' names and the exhibition's concept remain unavailable.",
  "description_ja": "《間隙中的狂歡 A Pinch of Revelry（隙間の中の宴）》は台湾と日本の作家3名による合同展で、iart愛上藝廊にて開催、会期は12/19–2/20。同館の公式ページはInstagramアカウントであり、現時点では台日3名による合同展であることのみ確認でき、参加作家名や作品コンセプトは未取得である。",
  "artists": [],
  "added_at": null
}
```
- `description`/`description_en`/`description_ja`: **fixed this pass** — the prior text leaked review-process commentary ("本次嘗試存取顯示為登入牆..." / "this attempt to access it returned...") directly into the public field; rewritten as a plain factual statement in all three languages.

### 19. moolah — 《踅｜PURSUIT》彼得・巴蘭

```json
{
  "museum": "moolah",
  "title_zh": "《踅｜PURSUIT》彼得・巴蘭",
  "title_en": "PURSUIT",
  "title_ja": "彷徨う｜PURSUIT——彼得・巴蘭",
  "dates": "2026.12.12 – 2027.02.21",
  "location": "暮拉多元藝術空間",
  "link": "https://www.facebook.com/themoolahart",
  "description": "《踅｜PURSUIT》為藝術家彼得・巴蘭之個展，於暮拉多元藝術空間展出，展期12/12–2/21。該館官方頁面為Facebook粉絲頁，目前僅能確認展覽名稱與藝術家姓名，作品概念與內容尚無法取得。",
  "description_en": "踅｜PURSUIT is a solo exhibition by the artist 彼得・巴蘭 (kept in Chinese characters — no official romanization found), held at The Moolah, running December 12 – February 21. The venue's official page is a Facebook page; only the exhibition title and artist name are currently confirmable, and the concept and content remain unavailable.",
  "description_ja": "《踅｜PURSUIT（彷徨う）》は作家・彼得・巴蘭（公式のローマ字表記が確認できないため漢字表記のまま）による個展で、暮拉多元藝術空間（The Moolah）にて開催、会期は12/12–2/21。同館の公式ページはFacebookページであり、現時点では展覧会名と作家名のみ確認でき、作品のコンセプトや内容は未取得である。",
  "artists": ["彼得・巴蘭"],
  "added_at": null
}
```
- `description`/`description_en`/`description_ja`: **fixed this pass** — same leaked-process-commentary bug as #18, rewritten as a plain factual statement in all three languages.
- Coordinates gap (`museums_master.json`'s `moolah` row has no `lat`/`lng`) confirmed still present — a pre-existing venue-master data gap, not fixable from this candidate, not touched here.

### 20. asiaart — 沈勤·陳琦

```json
{
  "museum": "asiaart",
  "title_zh": "沈勤·陳琦",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.10.24 – 2027.02.28",
  "location": "亞洲藝術中心",
  "link": "https://asiaartcenter.org/exhibitions/240/overview/",
  "description": "本展為亞洲藝術中心第四次為沈勤、陳琦兩位藝術家舉辦雙個展（繼2015、2016、2021年之後）。策展人冀少峰之論述指出，二人創作皆「與水有關」：沈勤以水墨作畫，陳琦則從事水印版畫；沈勤畫面趨於內斂、留白、靜寂與孤獨感，陳琦則以細密、工整之技法處理畫面。",
  "description_en": "",
  "description_ja": "",
  "artists": ["沈勤", "陳琦"],
  "added_at": null
}
```

### 21. yuanru — Mirror · Neurons — An Exhibition of Contemporary Taiwanese Artists — ⚠ title_zh still provisional, page still 403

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
  "description_ja": "",
  "artists": [],
  "added_at": null
}
```
- `title_zh`: **still provisional, re-confirmed not official** — no Chinese title found on the gallery's own page; this is a back-rendering of the English title, needs human confirmation before publication.
- Re-fetched this pass: still **HTTP 403 Forbidden**, genuinely inaccessible, no new information.

### 22. alien — 在世界之間（劉文瑄、莊昀）

```json
{
  "museum": "alien",
  "title_zh": "在世界之間（劉文瑄、莊昀）",
  "title_en": "Everything In Its Right Place",
  "title_ja": "",
  "dates": "2026.11.14 – 2027.10.31",
  "location": "金馬賓館當代美術館 2樓",
  "link": "https://www.alien.com.tw/u/zh-tw/pages/Everything_In_Its_Right_Place",
  "description": "策展人邵雅曼、連詠心策劃，從「熟悉的日常，如何被重新看見？」出發，分為「相遇」「棲居」兩個章節。劉文瑄以身體、材質與空間為核心，透過剪裁、拼貼與疊層手法創作；莊昀則取材跨地域生活經驗，以地圖、距離與記憶為線索，作品形式由平面延伸至立體。展覽亦回應金馬賓館建築本身之空間特質。",
  "description_en": "",
  "description_ja": "",
  "artists": ["劉文瑄", "莊昀"],
  "added_at": null
}
```

### 23. fubon — 現代藝術百年：莫內到馬諦斯─托雷多美術館珍藏展 II

```json
{
  "museum": "fubon",
  "title_zh": "現代藝術百年：莫內到馬諦斯─托雷多美術館珍藏展 II",
  "title_en": "A Century of Modern Art - Monet to Matisse: Treasures from the Toledo Museum of Art II",
  "title_ja": "",
  "dates": "2026.12.12 – 2027.04.13",
  "location": "富邦美術館 1樓 水景展廳",
  "link": "https://www.fubonartmuseum.org/ExhibitionDetail?PKNO=X008CJZR",
  "description": "本展以「重新定義繪畫」為主題，梳理自印象派至二十世紀抽象繪畫之演變脈絡。展出美國托雷多美術館（Toledo Museum of Art）館藏共57件作品，共53位藝術家。",
  "description_en": "",
  "description_ja": "",
  "artists": ["Claude Monet", "Pierre-Auguste Renoir", "Berthe Morisot", "Édouard Manet", "Paul Cézanne", "Vincent van Gogh", "Paul Gauguin", "Pablo Picasso", "Amedeo Modigliani", "Henri Matisse", "Piet Mondrian"],
  "added_at": null
}
```
- artists: **owner confirmed 2026-12-07: include everyone.** A complete 53-name checklist was searched for beyond the venue's own page — checked the venue's own ticketing/detail pages (no checklist/PDF link found), the co-organizer 時藝多媒體's official event page (ticket info only, no checklist), and secondary press coverage (Harper's Bazaar TW, 2026-11-02, found one additional named artist — 高更/Gauguin — not on the venue's own page) — **no source publishes the full 53-name list**; the venue's own page explicitly describes the remainder only as "在美國崛起的抽象藝術先鋒" (unnamed). The 11 names above are every individually-named artist found across all sources checked. The remaining ~42 are not invented; if the owner has another source (a printed catalogue, press kit PDF, or the physical gallery's own wall checklist) that names them, send it and this list will be completed from it.

### 24. ffffff — 《壁癌像狗》鄒享想個展

```json
{
  "museum": "ffffff",
  "title_zh": "《壁癌像狗》鄒享想個展",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.12.01 – 2026.12.28",
  "location": "正白 #FFFFFF",
  "link": "https://www.facebook.com/ffffffblank/",
  "description": "",
  "description_en": "",
  "description_ja": "",
  "artists": [],
  "added_at": null
}
```
- artists: empty — artist name (鄒享想) is already carried in `title_zh` itself (個展 = solo exhibition); no separate name to add.
- Re-fetched this pass (logged out): still only the Facebook page header retrievable, same as the prior pass. No Messenger side-panel content observed this time; nothing further to flag.

### 25. nwac — 《世紀首登：聖母峰1953》VR沉浸大展

```json
{
  "museum": "nwac",
  "title_zh": "《世紀首登：聖母峰1953》VR沉浸大展",
  "title_en": "First Ascent of the Century: Everest 1953 — VR Immersive Exhibition",
  "title_ja": "",
  "dates": "2026.11.21 – 2027.02.14",
  "location": "內惟藝術中心",
  "link": "https://www.nwac.org.tw/tw/everest",
  "description": "法國創作團隊Small Creative製作的VR沉浸式作品，入選2026年威尼斯影展沉浸式內容競賽單元，曾於高雄電影節放映（售罄、票房第一），並搭配攝影師李安峰（Tony Lee）的紀實攝影聯展。跨越時空，親歷人類首次登頂世界之巔的傳奇時刻！",
  "description_en": "An immersive VR work created by the French studio Small Creative, officially selected for the Venice Film Festival's immersive-content competition, previously shown at the Kaohsiung Film Festival (sold out, box-office #1), paired with a companion documentary-photography exhibition by photographer Tony Lee (李安峰). Travel through time and experience the legendary moment when humanity first reached the top of the world!",
  "description_ja": "",
  "artists": ["李安峰 (Tony Lee)"],
  "added_at": null
}
```
- `description`/`description_en`: **enhanced this pass** — added the venue's own verbatim tagline ("跨越時空，親歷人類首次登頂世界之巔的傳奇時刻！" / its English counterpart) to the existing, already-accurate self-assembled summary; not a correction, an addition.
- artists: the VR piece itself is a studio work (法國創作團隊Small Creative, not an individual), but the paired companion photography exhibition is individually credited to 李安峰 (Tony Lee) — included on that basis.

### 26. liang — 沿著各自的地平線 / Along Their Own Horizons

```json
{
  "museum": "liang",
  "title_zh": "沿著各自的地平線",
  "title_en": "Along Their Own Horizons",
  "title_ja": "",
  "dates": "2026.11.28 – 2027.01.31",
  "location": "尊彩藝術中心",
  "link": "https://www.lianggallery.com/en/?p=19277",
  "description": "尊彩藝術中心推出聯展《沿著各自的地平線》，匯集五位台灣藝術家柳依蘭、林宏信、王建文、劉星佑、陳漢聲，橫跨繪畫、攝影、複合媒材與動力裝置，呈現各自生命經驗延伸出的「地平線」。",
  "description_en": "Along Their Own Horizons brings together five Taiwanese artists — LIU Yi-Lan, LIN Hung-Hsin, Leo WANG, LIU Hsing-Yu, and CHEN Han-Sheng — working across painting, photography, mixed media, and kinetic installation. The exhibition draws a map of five horizons laid side by side, each beginning from a specific place in the artist's life and extending outward along personal experience.",
  "description_ja": "尊彩藝術中心（リャン・ギャラリー）による5人展《各自の地平線に沿って》。柳依蘭、林宏信、王建文、劉星佑、陳漢聲の5名の台湾作家が、絵画・写真・複合メディア・動力装置を通じて、それぞれの人生経験から延びる「地平線」を描き出す。",
  "artists": ["柳依蘭", "林宏信", "王建文", "劉星佑", "陳漢聲"],
  "added_at": null
}
```
- artists: confirmed on the official page this pass, including English name forms (LIU Yi-Lan / LIN Hung-Hsin / Leo WANG / LIU Hsing-Yu / CHEN Han-Sheng) matching 1:1 to the Chinese names already in the description text — previously folded into prose only, now a proper `artists` list.

## Dedup status (all 24 rows — 22 single-record candidates + ntm's 17a/17b split)

All reconfirmed clean against `release/153-154-batch1-draft`'s current `manual_exhibitions.json` (164 rows, package 1's 6 already included) and `archive.json`, as of 2026-12-07. No conflicts found with any existing row. 17a/17b checked against each other too — distinct `title_zh`, so no dedup collision between the two halves.

## Owner decisions (resolved 2026-12-07, same day as this package's first draft)

Same posture as package 1's 99dac/ntuamuseum idx-shift — these were flagged, not decided unilaterally, and the owner has now resolved all three:

1. **tcma #2 (蠍子與青蛙)** — ✅ **include all 34 names.** No change (already the default above).
2. **fubon #23 (現代藝術百年 II)** — ✅ **include everyone.** Re-searched beyond the venue's own page (co-organizer page, secondary press) and found one more name (高更/Gauguin) for 11 total individually-named artists; no source anywhere publishes the full 53-name checklist, so the other ~42 are not fabricated — see that record's own note for exactly what was checked and an open invitation for the owner to supply a fuller source (catalogue/press-kit PDF/wall checklist) if one exists.
3. **ntm #17 (風落之地．眾聲成光)** — ✅ **split into two rows.** Done above as 17a (風落之地, 1F West, through 2027.08.29) and 17b (眾聲成光, 1F East, through 2027.05.09), each cross-referencing the other.

This package now has 24 rows total (22 single-record candidates + 2 from the ntm split) ready to carry into a release branch. No release branch has been built yet — awaiting the owner's go-ahead to cut `release/153-154-batch2-draft` (or similar) off fresh `main`, the same way package 1 became `release/153-154-batch1-draft`.
