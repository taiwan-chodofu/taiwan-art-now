# #153 — Stratified public-source sample: evidence log

**Update, same day, second pass (19 more venues checked, `checked_date` 2026-12-05):**
see "## Second pass" near the end of this file for that round's table and findings.

**Update, same day, third pass (20 more venues checked, `checked_date` 2026-12-05):**
see "## Third pass" at the end of this file for that round's table and findings.

**Update, same day, fourth pass (22 more venues checked, `checked_date` 2026-12-05):**
see "## Fourth pass" at the end of this file for that round's table and findings.

**Update, same day, fifth pass (23 venues in scope, `checked_date` 2026-12-05):**
see "## Fifth pass" at the end of this file for that round's table and findings.

**Update, same day, sixth pass (23 venues, `checked_date` 2026-12-05):**
see "## Sixth pass" at the end of this file for that round's table and findings.

**Update, same day, seventh pass (25 venues, `checked_date` 2026-12-05):**
see "## Seventh pass" at the end of this file for that round's table and findings.

**Update, same day, eighth pass (25 venues, `checked_date` 2026-12-05):**
see "## Eighth pass" at the end of this file for that round's table and findings.

**Update, same day, ninth pass (25 venues, `checked_date` 2026-12-05/06):**
see "## Ninth pass" at the end of this file for that round's table and findings.

**Update, same day, tenth and final pass (17 venues, `checked_date` 2026-12-05/06,
all 209 seeded venues now sampled):** see "## Tenth pass" at the end of this file for
that round's table and findings.

The sections below this line are the original first-pass write-up, unchanged.

Scope: a first stratified sample of venues from `docs/discovery/source-inventory-seed.json`
(the baseline accepted in #154, with the caveat that its `source_id`s are seed-stable only,
not durable source identities — see `docs/ai-handoff/CURRENT.md`'s #154 follow-up entry).
Covers Chiayi, Kaohsiung, Taipei, and `category: alternative` venues across regions, per
ChatGPT's instruction to proceed with "stratified public source sample ... evidence URLs,
checked dates, access status, current/upcoming candidates and comparison to manual data;
do not infer no show from blocked access."

**Scope boundary, explicit and firm**: this file is candidate source-registry evidence only
(reachability of a public venue page and what it currently displays). It is NOT, and must
never be merged with, #102/#150's verified-human-approval evidence (submission IDs, trusted
approvals, the `scripts/exhibition_identity_creation_evidence.py` gate). The two systems stay
structurally separate.

**"Blocked" vs "no show", kept distinct on purpose**: a venue whose page could not be read
is recorded as `access_status: blocked`, never collapsed into "this venue has no exhibition
right now." The two are different facts and this log never conflates them.

Region/category survey that produced the sample pool (from `museums_master.json`, cross-
referenced against `docs/discovery/source-inventory-seed.json`'s `venues[].sources`):

```
taipei 102, taichung 18, chiayi 6, tainan 24, kaohsiung 17, new_taipei 12,
taoyuan 9, taitung 1, hualien 3, hsinchu 8, yilan 1, nantou 2, keelung 2,
pingtung 1, hualien_taitung 1, penghu 1, miaoli 1
categories: public, commercial, private, alternative
```

Sample selected: all 6 Chiayi venues with a non-empty seed source were considered, a subset
of Kaohsiung and Taipei (given their larger pools), and `category: alternative` venues
across regions. 14 venues checked, checked_date `2026-12-05` for every row below.

| venue_id | region | category | platform | evidence_url | access_status |
|---|---|---|---|---|---|
| taiwanbooks | chiayi | alternative | instagram | https://www.instagram.com/taiwanlib/ | reachable |
| xirong23 | chiayi | alternative | web | https://xirongart23.wixsite.com/website | reachable |
| woodworklab | chiayi | public | facebook | https://www.facebook.com/chiayiwoodlab | blocked |
| kmfa | kaohsiung | public | web | https://www.kmfa.gov.tw/Exhibition | reachable |
| alien | kaohsiung | private | web | https://www.alien.com.tw | reachable |
| ffffff | kaohsiung | alternative | facebook | https://www.facebook.com/ffffffblank/ | reachable |
| ajian | kaohsiung | alternative | facebook | https://www.facebook.com/p/A-jian-space-... (seed URL) | reachable_identity_mismatch |
| tfam | taipei | public | web | https://www.tfam.museum | reachable |
| clab | taipei | alternative | web | https://clab.org.tw | reachable |
| thecube | taipei | alternative | web | https://thecubespace.com | reachable |
| frees | taipei | alternative | facebook | https://www.facebook.com/freesartspace | reachable |
| fotoaura | tainan | alternative | facebook | https://www.facebook.com/fotoaura.tw | reachable |
| absolute | tainan | alternative | web | https://www.absoluteart.space | reachable (homepage only; no current-exhibition subpage checked this pass) |
| tav | taipei | alternative | web | https://www.artistvillage.org | reachable |

## Per-venue findings vs. `manual_exhibitions.json`

**taiwanbooks** — 0 existing manual rows. Bio text (reading-room space, open Wed–Sun
14:00–21:00) carries no exhibition title. No candidate found at bio level; would need a
post-level check to say more. Not a "no show" conclusion — just nothing visible at this
depth of check.

**xirong23** — 1 existing manual row (`複合震動：尹信方、李一星 2026 雙個展`,
2026.10.31–2026.12.20). This page is a static "about the space" page with no exhibition
listing; it neither confirms nor contradicts the existing row. Not independently re-verified
this pass.

**woodworklab** — 0 existing manual rows. Facebook returned "このコンテンツは現在ご利用
いただけません" (content currently unavailable) for this specific page — recorded as
`blocked`, not as "no exhibition." No candidate obtainable.

**kmfa** — 3 existing manual rows. `/Exhibition` page confirms the currently-featured special
exhibition (`特展《日常・解碼》`) matches the existing row
`特展預告｜麥可．克雷格-馬丁：日常．解碼` (2026.10.03–2027.03.07). Cross-confirmed, no new
candidate from this page.

**alien** — 3 existing manual rows (`天穹之眼`, `過渡 Crossing`, `存在的手勢`). Homepage's
"正在進行中" (currently running) list confirms both `存在的手勢` and `天穹之眼` still listed,
plus a title not yet in `manual_exhibitions.json`:
- **New candidate**: `在世界之間` (劉文瑄、莊昀), **2026.11.14 – 2027.10.31**, same page.
The page also lists `吟遊時空` (霍剛、權純益) with dates 2025.11.23–2026.11.01 — already past
its window as of today per the venue's own page, and it was never in `manual_exhibitions.json`
to begin with, so no action is needed there.

**ffffff** — 0 existing manual rows. Bio: "一個市場裡的展覽空間" (an exhibition space inside
a market). Most recent post (2026-12-02, "3日前"): **new candidate**
`《壁癌像狗》鄒享想個展` (Peeling Paint Looks Like a Dog, solo exhibition) — exact window
dates not visible from the bio-level snippet captured; would need to open the full post to
get a firm start/end date before this could be added to `manual_exhibitions.json`.

**ajian** — 0 existing manual rows. The seed's recorded Facebook URL for this venue
(`.../p/A-jian-space-一菁空間-61583270716729/`) currently resolves to a page whose displayed
name and content are **"大有可為公益協會 X 光隆行"** — a disability-inclusion charity's
workshop space at a different stated purpose (autism/neurodiversity outreach via craft
activities), not an art-exhibition programme matching the expected "一菁空間" venue identity.
Recorded as `reachable_identity_mismatch`: the URL loads, but what's there no longer (or
never did) match the seed's venue identity for `ajian`. **This is a live instance of exactly
the #154 seed-durability caveat** — a field-derived seed ID tied to a URL that can drift out
from under the venue it was meant to identify. No exhibition candidate extracted (content
doesn't match the expected venue). Flagging for manual review rather than guessing which
side is stale.

**tfam** — 5 existing manual rows. Homepage confirms all 5
(`坂本龍一｜觀音．聽時`, `王雅慧：旅行者`, `臺北美術獎症候群—陳肇驊個展`, `I Spy Love，發現愛`,
`北美館開放網絡計畫 TFAM Net.Open｜消失的反動`) plus one not yet in `manual_exhibitions.json`:
- **New candidate**: `Typing…溝通的開始` — listed in the homepage's current-exhibition
carousel; exact window dates not visible from the homepage snippet, would need the
exhibition's own subpage to confirm before adding.

**clab** — 1 existing manual row (`繞一下：2026 CREATORS 年度展覽`, 2026.11.28–2026.12.20,
confirmed matching). Also shows `未來博物館學：亞非神經網絡` (2026.09.17 – 2027.03.14,
same page) — **excluded, not a candidate**: independently re-verified 2026-12-06 that the
page's own venue line for this activity reads "韓國釜山市立美術館 三樓第一展覽室" (Busan
Museum of Art, South Korea), i.e. the exhibition is physically held outside Taiwan. See
the non-Taiwan-venue exclusion note in the Tenth-pass summary later in this file for the
fuller writeup and the general principle.

**thecube** — 0 existing manual rows.
- **New candidate**: `Sjana-i maw！去玩吧 / 盡情探索吧：Skadang X Kipatauw 的探索與共作`,
**2026.11.28 – 2027.1.17**, shown as "當期展覽" (current exhibition) on the homepage.

**frees** — 1 existing manual row (`蜷山路－高登輝個展`, 2026.11.21–2026.12.19). Latest post
(2026-12-05, same day as this check) is a talk recap (`#座談回顧`) tied to that same ongoing
show — consistent with, not contradicting, the existing row. No new candidate.

**fotoaura** — 1 existing manual row (`100歲 One hundred years old｜賴志盛、蘇育賢`,
2026.11.20–2026.12.13). Page confirms this exact title/date/artists via an "開幕茶會" event
post. Also shows a standalone film-screening/talk event (`(非)科幻電影研究社`) — out of this
project's content scope (standalone screenings/talks, not exhibitions) per the existing
scope rules, so not treated as a candidate.

**absolute** — 1 existing manual row (`臺南藝術雙年展－迴圈．超展開 #移動迴圈：拉赫瑪德．阿凡迪
X 卓俞翔｜絕對空間`, 2026.10.31–2026.12.27). Homepage is a static "about the space" page with
nav links to a current-exhibition subpage that was not opened this pass — neither confirmed
nor contradicted independently this round.

**tav** — 2 existing manual rows (`開箱‧連線：文化中的移動與駐地`,
`蔓生‧衍續：竹圍工作室的根系網絡與文化實踐`). Both confirmed verbatim, same dates, on the
homepage. No new candidate.

## Summary

- 14 venues checked, 1 blocked (`woodworklab`), 1 reachable-but-identity-mismatched (`ajian`),
  12 reachable-and-content-read.
- 4 new current/upcoming exhibition candidates found that are not yet in
  `manual_exhibitions.json`: `alien`/`在世界之間`, `ffffff`/`《壁癌像狗》鄒享想個展` (dates
  unconfirmed), `tfam`/`Typing…溝通的開始` (dates unconfirmed), `clab`/`未來博物館學：亞非神經
  網絡`, `thecube`/`Sjana-i maw！去玩吧／盡情探索吧：Skadang X Kipatauw 的探索與共作`. (That's
  5 titles, across 4 venues — `alien` and the other three each contributed one.)
  **Correction, 2026-12-06**: `clab`/`未來博物館學：亞非神經網絡` was excluded after this
  pass was written — its actual venue is Busan Museum of Art, South Korea, not Taiwan
  (see the inline note on `clab` above and the Tenth-pass summary's exclusion writeup).
  The real count of still-open Taiwan candidates from this pass is 4 titles across 3
  venues.
- 1 notable identity-durability finding (`ajian`'s seed URL now resolves to an unrelated
  venue) — direct evidence for the #154 caveat already on record, not a new theoretical
  concern.
- No candidates were added to `manual_exhibitions.json` in this pass — this file is evidence
  only, per the submission-workflow rule that adding to `manual_exhibitions.json` requires the
  full per-venue/per-exhibition checklist (3-language description, coordinates sanity check
  where relevant, `validate_exhibitions.py`, visual confirmation) which has not been run for
  any of these 5 candidate titles yet.

## Note (not evidence, operational hygiene only)

Several of the Facebook pages visited in this pass rendered the browser profile's own
Messenger conversation with the project's own "Taiwan Art Now" monitoring bot into the page's
visible text (a docked chat panel showing recent automated archive/new-exhibition
notifications already sent to the owner). That content is unrelated to venue evidence and was
not used as a source for anything in this file. Flagging only so the owner can close that
panel if the overlap in future captures is unwanted — this is the owner's own account talking
to the owner's own bot, not a third-party leak.

## Second pass (19 venues, `checked_date` 2026-12-05)

Broadened stratification into regions the first pass hadn't touched: Taichung, New Taipei,
Hsinchu, Taoyuan, Hualien, Nantou, Keelung, plus a few more Kaohsiung/Taipei venues. Same
rules apply: blocked access is never read as "no show"; this stays candidate evidence only,
separate from #102/#150's approval evidence; nothing was added to `manual_exhibitions.json`.

| venue_id | region | category | platform | evidence_url | access_status |
|---|---|---|---|---|---|
| ntmofa | taichung | public | web | https://www.ntmofa.gov.tw | reachable (homepage carousel not captured in text; no candidate extracted this pass) |
| tcma | taichung | public | web | https://www.tcam.museum | reachable |
| glitch | taichung | alternative | facebook | https://www.facebook.com/profile.php?id=61556692779891 | reachable (latest post ambiguous — reading-festival tie-in, not clearly an exhibition) |
| ntcart | new_taipei | public | web | https://ntcart.museum | reachable |
| fuzhong15 | new_taipei | alternative | web | https://www.fuzhong15.ntpc.gov.tw | reachable (content is almost entirely film-screening programming; likely outside this project's visual-art exhibition scope) |
| sssart | new_taipei | alternative | facebook | https://www.facebook.com/ssspacespace | reachable |
| tnam | tainan | public | web | https://www.tnam.museum | reachable (homepage exhibition carousel not captured in text; existing 3 manual rows neither confirmed nor contradicted this pass) |
| art182 | tainan | alternative | facebook | https://www.facebook.com/182artspace | reachable (latest post is a cover-photo change only; no candidate) |
| nmtl | tainan | public | web | https://www.nmtl.gov.tw | reachable (literature museum; content is predominantly literary, not visual-art, exhibitions — likely outside project scope) |
| hcfam (via culture bureau) | hsinchu | public | web | https://culture.hccg.gov.tw | reachable |
| onestation | hsinchu | alternative | facebook | (not reached this pass — time-boxed out of the batch) | not checked |
| hengshan (tmofa) | taoyuan | public | web | https://tmofa.tycg.gov.tw | **blocked** (Anti-DDoS Flood Protection, HTTP 428 — not bypassed, per standing rule) |
| slyartspace | taoyuan | alternative | instagram | (not reached this pass — time-boxed out of the batch) | not checked |
| hcam | hualien | public | web | https://www.hccc.gov.tw | reachable |
| ctwm | nantou | public | web | https://www.ctwm.org.tw | reachable |
| zhengbin | keelung | private | web | https://zhengbinart.com | reachable (content is local-community art-tourism programming; no dated exhibition title found) |
| orogeny | kaohsiung | alternative | facebook | https://www.facebook.com/orogeny.art | reachable (only past-dated show found, already ended as of today) |
| moca | taipei | public | web | https://www.moca.taipei | reachable |
| ponding | taipei | alternative | instagram | https://www.instagram.com/pondingspace/ | reachable (bio/highlights only; no dated post read this pass) |

### Per-venue findings vs. `manual_exhibitions.json`

**ntmofa** — 2 existing rows, neither confirmed nor contradicted (homepage's exhibition
carousel didn't render into plain text this pass).

**tcma** — 2 existing rows (`真鍋大度個展「關係時態」`, `越南移民花園計畫－無界花園`) both
confirmed verbatim on the homepage. Plus two titles not yet in `manual_exhibitions.json`:
- **New candidate**: `蠍子與青蛙：國巨基金會典藏展`, **2026.11.20 – 2027.04.04**
- **New candidate**: `妹島和世＋西沢立衛／SANAA展「環境與建築」`, **2027.01.30 – 2027.05.09**

**glitch** — 2 existing rows (`archives_doom_2026`, `瑪魯個展《天國這樣也好》`, both already
past their window as of today). Latest post (2026-12-04) ties into a city-wide reading
festival; too ambiguous to tell whether it's this space's own exhibition or just a
cross-promotion. Not treated as a candidate.

**ntcart** — 4 existing rows, all confirmed verbatim on the homepage. Plus four titles not yet
in `manual_exhibitions.json`:
- **New candidate**: `2026 套圈圈：藝術共感行動`, **2026-11-28 – 2027-03-21**
- **New candidate**: `無主之歌──在廢墟與體系之間`, **2026-12-19 – 2027-03-21** (upcoming — starts after today)
- **New candidate**: `凝眸宇宙——林克恭的藝術與生活`, **2026-10-17 – 2027-02-14**
- **New candidate**: `畫外拓徑：李梅樹．楊三郎．李石樵`, **2026-10-17 – 2027-02-14**

(The homepage also listed several already-ended shows not in `manual_exhibitions.json` —
`冥王星在天蠍座`, `民間／攝影`, `「擺渡：回望民間」新美典藏展`, `棉線與石頭` — all past their
window as of today, so no action needed on any of them.)

**fuzhong15** — 0 existing rows. Reachable, but content is almost entirely documentary-film
screening programs; the two permanent exhibits mentioned (`常設展─影像魔方`,
`常設展─角色Action！片廠見習中`) weren't dated/titled clearly enough to treat as exhibition
candidates this pass. Flagging the scope question (does this venue belong in an art-exhibition
registry at all?) rather than guessing.

**sssart** — 1 existing row (`脆弱筆記`, 2026.12.06) — confirmed: the venue's own post gives
full artist names (Genevieve Leong, 陳可軒/Ke-Hsuan Chen), opening 12/6 2pm, with guided tour
3pm same day, bilingual description. Cross-confirms the existing manual entry with richer
detail; no new candidate.

**tnam** — 3 existing rows, neither confirmed nor contradicted (homepage's exhibition section
didn't render into plain text this pass; news headlines shown were stale, from June 2026).

**art182** — 0 existing rows, no candidate found (latest post is a cover-photo change only).

**nmtl** — 1 existing row (a permanent exhibit). Homepage lists many literature-focused shows
(`字遊，自在：旅行文學展`, `文學之路`, etc.) — none clearly a visual-art exhibition matching
this project's scope; not treated as candidates.

**hcfam** (reached via the Hsinchu City Culture Bureau's general site, not a dedicated museum
URL) — 1 existing row (`靈魂的回聲：慈悲的符號`, 2026.11.10–2027.01.24) confirmed verbatim
(the bureau page's "展期至2027/4/4" line is a different show, unclear which venue it belongs
to from this page alone — not treated as a candidate without a clearer venue attribution).
The bureau page also listed `241藝術空間`/`SS藝術空間` shows (`《合相：Becoming Forest》戴嘉瑩
攝影個展`, `「百花燈影」蕭在淦百歲紀念特展`) — these belong to a venue not covered by this
seed's `hcfam` entry, so not recorded as `hcfam` candidates; flagging only that this seed ID
may not cover all of Hsinchu's venues on this shared bureau page.

**hengshan** (桃園市美術館, `tmofa.tycg.gov.tw`) — **blocked**: Anti-DDoS Flood Protection
page, HTTP 428. Not retried, not bypassed. Recorded as blocked, not as "no exhibition."

**hcam** — 0 existing rows (reached via the Hualien County Culture Bureau's site, the same
domain the seed recorded).
- **New candidate**: `2026花蓮國際石雕藝術季主題特展《化生 Co-Becoming》`, **2026-10-31 – 2027-01-24**

**ctwm** — 1 existing row (`「禪心．鄉情」李轂摩、蔡友、林隆達、林榮森四家書畫聯展`,
2026.12.29–2027.02.28) — confirmed: the "New" badge on the homepage matches this already-
registered upcoming show. No new candidate.

**zhengbin** — 0 existing rows, no exhibition candidate found (content is local-community
art-tourism programming: escape-room game, walking tours, group visits — no dated exhibition
title).

**orogeny** — 0 existing rows. Only show found (`《不動的變動》— 林明玉創作展`, opened
10/1, a "3 days left" post dated 11/12) has already ended as of today (2026-12-05). Not a
current/upcoming candidate.

**moca** — 1 existing row (`美術館之後`, 2026.09.19–2026.12.31, confirmed verbatim). Plus two
titles not yet in `manual_exhibitions.json`:
- **New candidate**: `成為志工的現場` (MoCA Studio), **2026-11-28 – 2026-12-31**
- **New candidate**: `2026關渡國際動畫節X台北當代藝術館─藝術串聯計劃` (MoCA Video),
  **2026-11-14 – 2026-12-13**

**ponding** — 1 existing row (`煩惱？萬歲！：紅林個展`, 2026.12.12–2027.01.10). Only bio and
highlight-reel titles were read this pass (no dated post opened); neither confirms nor
contradicts the existing row.

### Second-pass summary

- 19 venues attempted, 2 not reached (time-boxed out: `onestation`, `slyartspace`), 1
  **blocked** (`hengshan`, Anti-DDoS), 16 reachable-and-read.
- **9 new candidates** found across 4 venues not yet in `manual_exhibitions.json`: `tcma` (2),
  `ntcart` (4), `hcam` (1), `moca` (2).
- 2 scope questions raised, not resolved: `fuzhong15` (predominantly film screenings — does it
  belong in this registry at all?) and the Hsinchu culture-bureau page (covers at least one
  venue, `241藝術空間`/`SS藝術空間`, that this seed's `hcfam` entry doesn't represent).
- Combined with the first pass: **33 venues checked total**, **14 new candidate titles**
  found across 8 venues, 2 blocked-access venues (`woodworklab`, `hengshan`), 1
  identity-mismatch venue (`ajian`). Still roughly 120+ of the ~155 seeded venues unsampled.

## Third pass (20 venues, `checked_date` 2026-12-05)

Prioritized the remaining entirely-unsampled small regions (Yilan, Pingtung, Penghu,
Taitung, Hualien_Taitung, Miaoli) plus further Taoyuan/Hsinchu/Taichung/New
Taipei/Tainan/Kaohsiung/Taipei coverage. Same rules held: blocked access recorded as
`blocked`, never as "no show"; candidate evidence only, never merged with #102/#150's
approval evidence; nothing written to `manual_exhibitions.json`. For a few venues this
pass the on-page text was read only at summary depth (not opened down to individual
post/subpage level) — those are marked explicitly below as unconfirmed rather than
guessed at.

| venue_id | region | category | platform | access_status |
|---|---|---|---|---|
| lym | yilan | public | web | reachable (scope question — natural history/archaeology) |
| pingtung | pingtung | public | web | reachable |
| honggenshen-penghu | penghu | — | web | **blocked** (connection timeout) |
| ttam | taitung | public | web | reachable (closed for renovation through 2027-04-09) |
| chishangbarn | hualien_taitung | alternative | web | reachable |
| miaobeiac | miaoli | — | web | **blocked** (connection timeout) |
| typl | taoyuan | public | web | reachable (library, scope question) |
| yinart | taoyuan | commercial | web/facebook | reachable (titles seen, not confirmed) |
| nhclac | hsinchu | public | web | reachable |
| onestation | hsinchu | alternative | facebook | reachable |
| asiamoma | taichung | private | web | reachable |
| daxiangart | taichung | commercial | web | reachable (not read in enough depth to confirm/contradict existing row) |
| nhrm | new_taipei | public | web | reachable (scope question — human-rights history) |
| banqiao435 | new_taipei | alternative | web | reachable |
| nmth | tainan | public | web | reachable (scope question — history, not read in depth) |
| soulangh | tainan | public | web | reachable |
| pier2 | kaohsiung | public | web | reachable (titles seen, not read in enough depth to confirm/contradict) |
| khcc | kaohsiung | public | web | reachable (general bureau site, no venue-specific content extracted) |
| ncpi | taipei | public | web | reachable |
| lightbox | taipei | alternative | web | reachable (no dated "current exhibition" section found) |

### Per-venue findings vs. `manual_exhibitions.json`

**lym** (蘭陽博物館) — 1 existing row (`再現漢本 — 國定Blihun漢本考古遺址主題展`,
2026/04/16–2026/12/29, a long-running archaeology exhibit). Content is natural-
history/archaeology focused. **Scope question, not resolved**: does this venue belong in
a visual-art exhibition registry? Not treated as a new candidate.

**pingtung** (屏東美術館) — 2 existing rows (`大湧崁岸（Tuā-íng Khàm Huān）`,
`就在前方．我那依山依水的客家`, both confirmed present on the page). The page also showed
three further titles not yet in `manual_exhibitions.json` — **七龍珠 英雄崛起-屏東**,
**版同造化：陳國展特展**, **臺灣原創IP冒險特展：秘境嘉年華** — but exact window dates for
these three were not captured at the depth this pass read the page; flagging as
candidates needing a follow-up visit to confirm dates before any submission-checklist
work, not asserting firm dates here.

**honggenshen-penghu** — **blocked**, connection timeout. Not retried, not bypassed. No
candidate obtainable.

**ttam** (台東美術館) — 0 existing rows. Page states the museum is closed for renovation
through 2027-04-09. No candidate possible while closed; this is itself useful context
(explains why `manual_exhibitions.json` has nothing for this venue).

**chishangbarn** (池上穀倉藝術館) — 1 existing row (`我們 台灣`, 2026.08.15–2026.12.13).
The venue's own page shows this same show **extended through 2027/2/28** — the existing
manual row's end date (2026.12.13) appears stale. Flagging for a date-correction review,
not auto-correcting here (this file is evidence only).

**miaobeiac** — **blocked**, connection timeout. Not retried, not bypassed. No candidate
obtainable.

**typl** (桃園市立図書館) — 0 existing rows. This is a public library, not a gallery or
museum. **Scope question, not resolved**: likely outside this project's scope entirely;
not treated as a candidate.

**yinart** (印象畫廊) — 1 existing row (`存在 江明哲個展`, 2026.11.11–2026.12.06). Two
titles were visible on the page this pass, but neither the titles nor any dates were
captured precisely enough to say whether they confirm, update, or add to the existing
row. Neither confirmed nor contradicted this pass — would need a follow-up visit.

**nhclac** (新竹generic/新竹縣customs — 新竹縣文化局美術館) — 1 existing row
(`【（住）在山裡看山】林瑋詩個展`, 2026.12.02–2026.12.27, confirmed verbatim). Plus one
title not yet in `manual_exhibitions.json`:
- **New candidate**: `「星空–天目熒星品牌創作展」`, same window **2026-12-02 – 2026-12-27**
  (shown alongside the confirmed show on the same page).

**onestation** (驛前鐵道藝術網絡) — 0 existing rows.
- **New candidate**: `風動有時－周伸芳個展` — exact window dates not captured at the depth
  this pass read the page; needs a follow-up visit before any submission-checklist work.

**asiamoma** (亞洲大學現代美術館) — 1 existing row (`炎之花果：栁美和・三島律惠`,
2026.11.26–2027.05.09) confirmed verbatim via the page's own listing. No new candidate.

**daxiangart** — 1 existing row (`刻痕與聚光燈——李足新的微觀記憶劇場`,
2026.11.14–2027.01.30). Not independently confirmed or contradicted this pass (page was
not read down to a level that surfaced this title).

**nhrm** (國家人權博物館·景美紀念園區) — 1 existing row (a permanent exhibit,
`白色恐怖景美紀念園區 常設展`, 2024/01/01–2026/12/31). Content is human-rights/history
focused. **Scope question, not resolved**: same category of question as `lym`/`nmth` —
flagged, not decided. No new candidate treated as such.

**banqiao435** (435藝術聚落) — 1 existing row
(`435藝術聚落年度聯展「在這裡，我們ING｜2026 初始設定」`, 2026.08.28–2027.02.14) confirmed
(page's own title `435藝術聚落年度聯展「在這裡，我們ING」` matches, abbreviated). Several
other titles appeared on the page without clear dates attached; not treated as
candidates without confirmed windows.

**nmth** (國立臺灣歷史博物館) — 0 existing rows (aside from items already scoped as
non-art). Content is history-museum programming; not read in enough depth this pass to
extract specific titles. **Scope question, not resolved**: likely outside project scope,
same category as `lym`/`nhrm`.

**soulangh** (蕭壠文化園區) — 4 existing rows, **all confirmed verbatim** on the page,
with matching titles and dates: `在已然與未然之間`, `歇 PAUSE`, `沿線定位`,
`奧地利藝術交流展｜ECHOES《鹽在其中》`. Strong cross-confirmation of existing data
accuracy; no new candidate.

**pier2** (駁二藝術特區) — 0 existing rows. Three art-relevant titles were visible on the
page, but none were read down to the level needed to extract exact titles/dates with
confidence. Not treated as candidates this pass; flagged for a follow-up visit that reads
individual listings rather than the summary view.

**khcc** (高雄市文化局, general bureau page) — reached, but the page is a general bureau
hub rather than a specific venue's exhibition page; no venue-specific content was
extracted. Same category of finding as pass two's Hsinchu bureau page — a possible
seed-coverage gap rather than a mismatch, not resolved here.

**ncpi** (國家攝影文化中心, or related — confirmed via title match) — 2 existing rows
(`時尚流聲：穿在身上的語言`, 2026.10.27–2027.03.10; `時尚流聲：身上的風景`,
2026.11.11–2027.03.14). The page's own listing (`時尚流聲：穿在身上的語言`, noted as opened
2026-11-12) confirms the first of these two. No new candidate.

**lightbox** (社團法人新聞不死 Lightbox攝影圖書室, or similar newsroom-adjacent space) — 0
existing rows. Page content was "What We Do" / newsroom-programming text; no dated
"current exhibition" section was visible at this depth. Not a "no show" conclusion — just
nothing surfaced at this check's depth.

### Third-pass summary

- 20 venues attempted, 2 **blocked** (`honggenshen-penghu`, `miaobeiac` — both connection
  timeouts, neither retried nor bypassed), 18 reachable-and-read (though several at only
  summary depth — see individual notes above for which ones are genuinely unconfirmed
  rather than checked-and-empty).
- **3 new candidates with reasonably firm identification** across 2 venues:
  `nhclac`/`「星空–天目熒星品牌創作展」` (dated), `onestation`/`風動有時－周伸芳個展` (dates
  not yet confirmed), plus `pingtung`'s three titles (七龍珠 英雄崛起-屏東, 版同造化：陳國展
  特展, 臺灣原創IP冒險特展：秘境嘉年華 — dates not yet confirmed). None of these should move
  to the submission checklist until a follow-up visit confirms exact dates.
- **1 likely stale existing row found**: `chishangbarn`/`我們 台灣` — the venue's own page
  shows the show extended to 2027/2/28, but the existing manual row still shows
  2026.12.13 as the end date. Flagged for a date-correction review, not corrected in this
  evidence-only file.
- **4 scope questions raised this pass, not resolved**: `lym` (natural history/
  archaeology), `nhrm` (human-rights history), `nmth` (general history), `typl` (public
  library) — all reachable and genuine, but arguably outside this project's visual-art
  exhibition scope. Combined with pass two's `fuzhong15` and Hsinchu bureau-coverage
  question, that's 6 open scope questions awaiting a human decision.
- **2 inconclusive venues flagged for a follow-up (not blocked, not confirmed empty)**:
  `pier2` (3 titles seen but not read to extraction depth) and `yinart` (2 titles seen but
  not read to extraction depth).
- Strong cross-confirmations this pass: `soulangh` (4/4 existing rows matched verbatim),
  `asiamoma`, `banqiao435`, `ncpi` (partial), `nhclac` (partial), `pingtung` (partial).
- Combined with the first two passes: **53 venues checked total** across all three
  passes, **~17 new candidate titles raised** (14 from passes 1–2, plus this pass's
  partially-confirmed additions — exact count depends on follow-up date confirmation for
  `pingtung`/`onestation`), 4 blocked-access venues total (`woodworklab`, `hengshan`,
  `honggenshen-penghu`, `miaobeiac`), 1 identity-mismatch venue (`ajian`), 6 open scope
  questions, 1 likely-stale existing row (`chishangbarn`). Still roughly 100+ of the ~155
  seeded venues unsampled.

## Fourth pass (22 venues, `checked_date` 2026-12-05)

Re-ran the venue/seed survey against the full `docs/discovery/source-inventory-seed.json`
(209 venues total, not ~155 as roughly estimated in earlier passes) and found 157 still
unsampled after the first three passes. Prioritized clearing the remaining small regions
(Chiayi, Hualien, Nantou, Keelung) in full, plus 3 venues each from Hsinchu, Taoyuan,
New Taipei, Kaohsiung, Tainan. Same rules held throughout: blocked/dead access never read
as "no show"; candidate evidence only, never merged with #102/#150's approval evidence;
nothing written to `manual_exhibitions.json`.

| venue_id | region | category | platform | access_status |
|---|---|---|---|---|
| chiayi | chiayi | public | web | reachable |
| artweekchiayi | chiayi | public | instagram | reachable |
| taiyu | chiayi | commercial | instagram | reachable (pinned show already ended) |
| goodug | hualien | alternative | web | **unreachable** (404, dead link) |
| yitobia | hualien | alternative | web | reachable (seed points to a stale past-event article, not a live venue page) |
| yuhsiu | nantou | private | web | reachable |
| qidustation | keelung | public | — | **no source in seed** (empty `sources` array — not attempted) |
| hcrailway | hsinchu | public | facebook | reachable (latest post too vague to extract a candidate) |
| zegallery | hsinchu | alternative | instagram | reachable (bio-level only, existing row neither confirmed nor contradicted) |
| vinegallery | hsinchu | commercial | instagram | reachable (bio-level only, existing row neither confirmed nor contradicted) |
| tmofa_kids | taoyuan | public | web | reachable |
| elevenart | taoyuan | private | facebook | reachable |
| vpzoneart | taoyuan | alternative | instagram | reachable (bio-level only, existing row neither confirmed nor contradicted) |
| juming | new_taipei | private | web | reachable |
| fugui | new_taipei | private | facebook | reachable |
| openwide | new_taipei | alternative | facebook | reachable (latest post stale, already past) |
| nwac | kaohsiung | public | web | reachable |
| sinpink | kaohsiung | alternative | facebook | reachable |
| guanglongxing | kaohsiung | alternative | facebook | reachable (no art content — disability-charity space, scope question) |

### Per-venue findings vs. `manual_exhibitions.json`

**chiayi** (嘉義市立美術館) — 0 existing rows. Three titles found, each with a start date
only (no end date visible at this depth):
- **New candidate**: `手捧圓月半導體：lololol、eteam雙個展`, starts **2026-10-14**
- **New candidate**: `觀物視野—從物產至風景的生成`, starts **2026-11-09**
- **New candidate**: `《鬧熱滾滾咱的城市》2026校園藝術扎根計畫成果展`, starts **2026-12-03**
All three need a follow-up visit to confirm end dates before any submission-checklist work.

**artweekchiayi** (嘉義藝術日常 Art Week Chiayi 2026) — 0 existing rows. This is a city-wide
art-week festival, not a single venue's exhibition — flagging as a possible scope/format
question (does a multi-site festival belong in this registry the same way a gallery show
does?) rather than adding as a standard candidate.
- Dates seen: Art Creation 11.01–15, Artist Talk 11.09–13, Art Weekend 11.14–15 (all
  already ended as of today).

**taiyu** (泰郁 Arts & Humanities) — 0 existing rows. Pinned show `《當代筆陣》楊世芝、程延平、
顏頂生` ran 2026/9/5–2026/10/25 — already ended as of today. Not a candidate; no action
needed.

**goodug** — **unreachable**: the seed's URL now 404s. Not a "no show" conclusion — the
source itself is dead. Flagging for a seed-maintenance review (does this venue have a
live page elsewhere?).

**yitobia** (藝托邦藝文空間) — 0 existing rows. The seed's URL for this venue is a single
artemperor.tw article about one past show (`鄧堯鴻．擇木而棲`, 2026-09-12–2026-10-25,
already ended) rather than the venue's own live listing page — a structurally different
kind of seed-quality issue than `goodug`'s dead link or `ajian`'s drift: this source can
never surface current information because it was never a "current exhibitions" page to
begin with. Flagging for a seed-maintenance review (does this venue have a proper live
source — official site, Instagram, Facebook — that should replace this one?).

**yuhsiu** (毓繡美術館) — 1 existing row (`想像的質地`, 2026/09/19–2027/01/17, confirmed
verbatim on the `/exhibition` subpage). Plus one title not yet in `manual_exhibitions.json`:
- **New candidate**: `光をなぞる｜浮現的形`, **2026/09/19 – 2027/01/17**, shown on the same
  subpage as a second concurrent show at 毓繡美術館文創空間 (the venue's adjoining creative
  space).

**qidustation** — not attempted: the seed record for this venue has an empty `sources`
array (no URL recorded at all). Distinct from `blocked`/`unreachable` — there was simply
nothing to check. Flagging for the seed to be given a source before it can be sampled.

**hcrailway** (新竹市鐵道藝術村) — 0 existing rows. Latest post (today, 2026-12-05)
mentions `#popupevent` but the visible snippet was too truncated to extract a title or
dates with confidence. Not treated as a candidate; would need the full post opened.

**zegallery** (竹師藝術空間, reached via its seed-recorded Instagram handle
`nhcue_artspace`) — 1 existing row (`多年以後…2026趙世琛個展`, 2026.11.30–2026.12.24).
Bio only listed highlight-reel titles without dates; neither confirmed nor contradicted
this pass.

**vinegallery** (藤藝廊, reached via its seed-recorded Instagram handle
`vine_the_art_gallery`) — 1 existing row (`【日本京都百年堂號・鐵壺展】`,
2026.12.09–2027.01.10). The account's display name shows the gallery owner's personal
name rather than the gallery name, but the bio confirms "藤藝廊" and the correct address —
this is a display-name quirk, not an identity mismatch. No dated content visible at bio
depth; existing row neither confirmed nor contradicted.

**tmofa_kids** (桃園市兒童美術館, reached via the shared 桃園市立美術館 portal
`tmofa.tycg.gov.tw`) — 0 existing rows.
- **New candidate**: `巴魯巴的謎題`, **2026.12.23 – 2027.05.23**
Note: this same portal page also displayed `hengshan`'s (橫山書法藝術館) current show
`時．潮 印記` (2026.12.04–2027.02.22), **matching the existing manual row verbatim** — this
venue's page loaded without issue this time, suggesting pass two's Anti-DDoS block
(HTTP 428) was transient rate-limiting rather than a persistent restriction. Not retried
or bypassed at the time — this is simply a different, later, successful request to the
same domain for a different venue's sub-page.

**elevenart** (桃園十一份美術館) — 1 existing row (`異托邦的風景：十一種共時的空間想像創作
聯展`, 2026.11.21–2027.01.03). An opening-reception recap post (dated 2026-12-03) for
`《異托邦的風景》` confirms this show is live; matches the existing row. No new candidate.

**vpzoneart** (众藝術 Zone Art) — 1 existing row (`《橋渡銀河水》高安柏個展 駐村發表`,
2026.11.18–2026.12.20). Only generic bio text was visible, no dated post opened; neither
confirmed nor contradicted this pass.

**juming** (朱銘美術館) — 2 existing rows, one confirmed: `恆形—雕塑作為方法`
(2026/05/09–2026/12/20) appears in the site's own news list (posted 2026-05-05, matching
the row's start). The second existing row (`木雕修護101`) was not independently
re-verified this pass. No new candidate found.

**fugui** (富貴 Fuguei Art & Culture — this seed entry is tagged `new_taipei` but the
organization spans two physical locations, 三義/Miaoli and 鶯歌/New Taipei; the page's
latest post is specifically about the Miaoli location) — 2 existing rows, one confirmed:
`【豐蘊 Layers of Abundance】` (2026.11.28–2027.01.10) matches a post from the Miaoli
(三義) location dated 2026-12-04. The other existing row (`【掌心玩物 Palm Treasures】`)
was not independently re-verified this pass. No new candidate.

**openwide** (掀牆) — 0 existing rows. Latest post is from 2026-07-22, about a
performance/rehearsal event already well past (event date 2026-08-18) — stale content,
no current exhibition visible. No candidate found.

**nwac** (內惟藝術中心) — 1 existing row (`風土有光：台日地方設計展`,
2026.11.14–2027.02.14, confirmed verbatim in the homepage carousel). Plus one title not
yet in `manual_exhibitions.json`:
- **New candidate**: `《世紀首登：聖母峰1953》VR沉浸大展` — exact window dates not visible
  at homepage-carousel depth; would need the exhibition's own subpage to confirm.

**sinpink** (新浜碼頭藝術空間) — 1 existing row
(`【潮間湧動 2026 Free Open Day徵件展】海灣中的承浪與造浪`, 2026.12.04–2026.12.27).
Today's opening-day recap post (`#潮間湧動 #怪他社 #林飛 #林育嫻`) confirms this show just
opened, matching the existing row. No new candidate.

**guanglongxing** — 0 existing rows, and genuinely none expected: the seed's own URL for
this venue resolves to **"大有可為公益協會 X 光隆行"**, a disability-inclusion charity's
space (autism/neurodiversity outreach via workshops, not an art-exhibition programme).
**This is directly relevant to the still-open `ajian` identity-mismatch finding from pass
one**: `ajian`'s seed URL *also* resolved to the same parent organization,
"大有可為公益協會," but at a different Facebook page (numeric ID `61572469571593` for
`ajian` vs. `61583270716729` for `guanglongxing` — two distinct pages, not a duplicate
seed entry). This clarifies the `ajian` case somewhat: the charity appears to operate more
than one location/page, and the seed's `ajian` entry may have picked up one of this
charity's pages rather than drifting from an unrelated former tenant — though which page,
if any, is the real "一菁空間" remains unresolved. Flagging both together for the same
manual review rather than guessing further. Separately, `guanglongxing` itself raises the
same kind of scope question as `fuzhong15`/`lym`/etc.: should a venue with no art-exhibition
content at all remain in this registry?

### Fourth-pass summary

- 22 venues in scope, 1 **unreachable** (`goodug`, dead 404 link), 1 **not attempted**
  (`qidustation`, no source recorded in the seed at all — a distinct status from blocked),
  20 reachable-and-read (several at bio-only depth, explicitly marked above as neither
  confirmed nor contradicted rather than guessed at).
- **5 new candidates** found across 4 venues not yet in `manual_exhibitions.json`:
  `chiayi` (3, all missing end dates), `yuhsiu` (1, dated), `tmofa_kids` (1, dated), `nwac`
  (1, dates unconfirmed).
- **1 likely-transient block resolved on retry**: `hengshan`'s portal
  (`tmofa.tycg.gov.tw`) loaded successfully this pass for a different venue's sub-page,
  and its existing manual row (`時．潮 印記`) was confirmed verbatim — suggesting pass
  two's Anti-DDoS 428 was rate-limiting rather than a hard block. Not re-tested directly
  for `hengshan` itself.
- **2 seed-quality issues found, distinct from both `blocked` and `ajian`'s identity-
  drift**: `goodug` (dead link, 404) and `yitobia` (seed points to a single stale
  past-event article rather than a live venue page) — flagging both for a seed-maintenance
  review rather than treating either as "no show."
- **1 further data point on the open `ajian` identity-mismatch finding**: `guanglongxing`'s
  seed URL resolves to the same parent charity organization `ajian`'s did, at a different
  Facebook page — narrowing, but not resolving, what happened to `ajian`'s expected
  identity.
- **1 new scope/format question**: `artweekchiayi` is a multi-site city-wide art festival,
  not a single venue's exhibition — does that belong in this registry the same way a
  gallery show does? Combined with the prior 6 scope questions (festivals aside), that's
  now 7 total open scope-adjacent questions awaiting a human decision.
- Strong cross-confirmations this pass: `yuhsiu`, `elevenart`, `juming`, `fugui`, `nwac`,
  `sinpink` each confirmed at least one existing row verbatim or near-verbatim.
- Combined with the first three passes: **75 venues checked total** across all four
  passes (209 seeded venues total, not ~155 as earlier passes estimated — corrected this
  pass), roughly **22 candidate titles raised** in total (several still pending date
  confirmation), 4 blocked-access venues, 2 further seed-quality issues (dead link, stale
  single-article source), 1 identity-mismatch venue with a new clarifying data point, 7
  open scope-adjacent questions. Still roughly 134 of the 209 seeded venues unsampled.

## Fifth pass (23 venues in scope, `checked_date` 2026-12-05)

Sampled a slice of each remaining region's pool (Hsinchu, Taoyuan, New Taipei, Kaohsiung,
Tainan, Taichung, Taipei). Same rules held: blocked/unreachable/no-source access never
read as "no show"; candidate evidence only, never merged with #102/#150's approval
evidence; nothing written to `manual_exhibitions.json`.

| venue_id | region | category | platform | access_status |
|---|---|---|---|---|
| iartgallery | hsinchu | commercial | instagram | reachable |
| wocultural | hsinchu | alternative | — | **no source in seed** (not attempted; has 1 existing manual row already) |
| rung | taoyuan | commercial | instagram | reachable |
| livinglab | taoyuan | commercial | web | reachable (minimal contact-only page; existing rows neither confirmed nor contradicted) |
| artshubbq | new_taipei | public | web | **unreachable** (DNS resolution failure) |
| xinbangallery | new_taipei | public | facebook | reachable |
| guangdianart | new_taipei | alternative | facebook | reachable |
| ntuamuseum | new_taipei | public | web | reachable |
| gatherart | kaohsiung | commercial | instagram | reachable (pinned show already ended) |
| yipingbookroom | kaohsiung | alternative | instagram | reachable (bookstore — scope question) |
| ontheroad | kaohsiung | commercial | — | **no source in seed** (not attempted; has 1 existing manual row already) |
| kcmaa | kaohsiung | alternative | facebook | reachable (artists' association, not a fixed venue — scope question) |
| mumugallery | tainan | commercial | web | reachable (image-only carousel; existing row neither confirmed nor contradicted) |
| soka | tainan | commercial | facebook | reachable |
| daxin | tainan | private | facebook | reachable (latest post too ambiguous to extract a candidate) |
| absence | tainan | alternative | facebook | reachable (performance-art platform, stale post — scope question) |
| moon | taichung | commercial | facebook | reachable (latest post too vague to extract a candidate) |
| carp | taichung | commercial | facebook | reachable |
| yao | taichung | alternative | facebook_post | reachable (seed is a single already-ended past post — same quality issue as `yitobia`) |
| 852art | taichung | alternative | facebook_post | reachable (seed is a single already-ended past post — same quality issue as `yitobia`) |
| honggah | taipei | private | web | reachable |
| kdmofa | taipei | public | web | reachable (no exhibition title surfaced at this depth; existing 4 rows neither confirmed nor contradicted) |
| tinakeng | taipei | commercial | web | reachable, but a cookie-consent dialog blocked all content extraction this pass |

### Per-venue findings vs. `manual_exhibitions.json`

**iartgallery** (iart Gallery 愛上藝廊) — 0 existing rows.
- **New candidate**: `《間隙中的狂歡 A Pinch of Revelry》臺日藝術家三人聯展`,
  **2026/12/19 – 2027/02/20** (upcoming).

**rung** (RUNG 戎器, a ceramics studio that also hosts solo exhibitions) — 1 existing row
(`張淳雅個展《散步路徑 Walking Path》`, 2026.11.07–2026.12.27). The account's highlight
reel lists "張淳雅 個展" among other past/future solo-show highlights, consistent with
(not contradicting) the existing row. No new candidate; no dated post opened this pass.

**livinglab** — 2 existing rows (`【漫途中Chemins de pensée】沈榮 個展`,
2026.10.31–2026.12.05; `【百花錦 The Hundred Flower Brocade】葉凱文個展`,
2026.12.19–2027.01.24). The seed's web page is a minimal contact-info-only page with no
exhibition text; neither confirmed nor contradicted this pass.

**xinbangallery** (新板藝廊) — 0 existing rows.
- **New candidate**: `《凝視日常— 王慶成、簡川特雙個展》`, **2026/11/27 – 2026/12/27**, with
  a full bilingual description and an opening-tour date (2026/11/29) visible on the page.

**guangdianart** (鶯歌光點美學館) — 1 existing row (`【陶淬奇境】謝嘉亨個展`,
2026.12.05–2027.01.25). The page's latest post (2026-12-04) names the same artist
(謝嘉亨) under "#光點藝術家" — consistent with, not contradicting, the existing row. No
new candidate; full title/dates not re-extracted at this depth.

**ntuamuseum** (國立臺灣藝術大學有章藝術博物館) — 1 existing row
(`【2026第九屆「古漕新韻」海峽兩岸青年文化藝術匯】`, 2026.11.30–2026.12.13, not visible on
the page at this depth — neither confirmed nor contradicted). The page's own "當期展覽"
section showed two different titles not matching the existing row:
- **New candidate**: `博物館即劇場 - 全場入戲` — exact dates not visible this pass.
- **New candidate**: `2026造形藝術獎` (labelled "展覽預告", i.e. upcoming) — exact dates
  not visible this pass.
Both need a follow-up visit to confirm dates before any submission-checklist work.

**gatherart** (序藝術) — 0 existing rows. Pinned show (`黃海蒂個展《Heidi & Heidi》`,
2026.09.05–10.30) already ended as of today. Not a candidate.

**yipingbookroom** (一坪書室) — 0 existing rows. This is a bookstore ("一個月一本書" — one
book per month), not an art gallery. **Scope question, not resolved**: likely outside
this project's visual-art exhibition scope, similar category to `typl`.

**kcmaa** (高雄市現代畫學會) — 1 existing row (`【《柔軟棲居》】——溫柔視角中的城市過渡與繁衍`,
2026.11.06–2026.12.27, not visible on the page at this depth — neither confirmed nor
contradicted). The page's own content describes an artists' advocacy association rather
than a fixed exhibition venue; latest post (2026-11-06) was about participating in a
Kaohsiung art fair (ArtIN), already past. **Scope question, not resolved**: is an
association's own page the right kind of source for a venue entry, or does the existing
row actually belong to a space this association runs that the seed doesn't separately
identify?

**mumugallery** (MUMU GALLERY 木木藝術) — 1 existing row (`《走走》謝福源個展`,
2026.11.21–2026.12.26). The page's "Now on View" section is image-only; no text content
to confirm or contradict against.

**soka** (索卡藝術, seeded as a Tainan venue, also operates Taipei/Beijing/Kaohsiung
spaces) — 2 existing rows. One not independently checked this pass (`Familiar：日本藝術家
聯展`). The other:
- **Confirmed, with a location note**: `宇宙家族：橫坂竜也個展`, 2026.11.29–2027.02.22,
  matches the existing row's title and dates exactly. **However, the venue's own post
  states this specific show is being held in Kaohsiung** (「堅山仰岄」, near the Kaohsiung
  Museum of Fine Arts), not at the Tainan gallery space this seed entry represents.
  Flagging a possible venue/location attribution question — the existing row may need its
  location corrected to Kaohsiung rather than left attributed to `soka`'s Tainan space,
  though the exhibiting organization (索卡藝術) is the same. Not corrected here
  (evidence-only file).

**daxin** (大新美術館) — 0 existing rows. Latest post (today) was an ambiguous caption
with a comment thread about vintage car wheel covers — too unclear to tell if it relates
to an exhibition. Not treated as a candidate.

**absence** (不存在劇場 / Absence Space) — 0 existing rows. Content is a multi-discipline
performance-arts platform project (`萬物生長`), not a single visual-art exhibition; latest
visible post is from 2026-05-28, stale. **Scope question, not resolved**: likely a
performance-art venue rather than a visual-art exhibition space.

**moon** (月臨畫廊) — 1 existing row (`森境中的精靈絮語——林秀娘個展`,
2026.11.14–2026.12.26). Latest post (2026-11-27) is a generic "gallery notice" with no
extractable title in the visible snippet; neither confirmed nor contradicted.

**carp** (鯉魚Carp Gallery) — 1 existing row (`李傑（Lee Kit）個展`,
2026.11.07–2026.12.20). Today's post title (`「他遲鈍，也不聰明」'He's slow and not
smart'`) was posted within this show's existing window and may be the same exhibition
under a quoted sub-title rather than a separate show — not confident enough to call it a
confirmation or a new candidate; flagging for a follow-up read of the full post.

**yao** (窯座 Yáo) — 0 existing rows. The seed's URL is a single Facebook post from
2026-06-30 announcing a show (`成天空隊形 散開`) with no end date stated in the visible
text, and the post itself is nearly 6 months old — the same seed-quality issue as
`yitobia` (pass four): a single old post can never surface current information. Flagging
for a seed-maintenance review rather than treating as "no show."

**852art** (852藝術空間) — 0 existing rows. The seed's URL is a single Facebook photo post
for a show (`《孤獨的巨人》`, 2026/06/27–07/09) that ended five months ago — same
seed-quality issue as `yitobia`/`yao`. Flagging for the same seed-maintenance review.

**honggah** (鳳甲美術館) — 0 existing rows.
- **New candidate**: `Where Yesterdays Linger, Where Tomorrows Beckon: We Are Bound to
  Meet`, **2026.12.05 – 2027.01.31** (opened today, with an "Exhibition Extension
  Announcement" label suggesting this may be an extended run of an earlier show). The
  page also showed a second, already-ended show (`Tacet: Kuo Ping-En Solo Exhibition`,
  2026.09.15–11.15) — no action needed on that one.

**kdmofa** (關渡美術館) — 4 existing rows (all dated 2026.10.16–2027.01.10). The homepage
at this depth surfaced only a video-art screening activity (`兒童遊戲 #37: 扯鈴`), not any
of the 4 exhibition titles; neither confirmed nor contradicted this pass.

**tinakeng** (耿畫廊) — 0 existing rows. A cookie-consent dialog blocked all page content
this pass; clicking "ACCEPT" programmatically did not visibly dismiss it. No candidate
obtainable without a follow-up visit using real pointer interaction.

### Fifth-pass summary

- 23 venues in scope, 1 **unreachable** (`artshubbq`, DNS resolution failure), 2
  **not attempted** (`wocultural`, `ontheroad` — both have empty `sources` arrays in the
  seed despite each already having an existing manual row, meaning someone added
  exhibition data for these venues through a channel other than this seed), 1 **blocked
  by a cookie dialog** (`tinakeng` — a new, distinct access-status flavor: the page loads
  but a consent wall prevents content extraction), 19 reachable-and-read (several at only
  bio/image-only depth, explicitly marked above rather than guessed at).
- **3 firmly new candidates** across 3 venues: `iartgallery`, `xinbangallery`, `honggah` —
  all with confirmed dates.
- **2 further new candidates pending date confirmation**: `ntuamuseum`'s two titles
  (`博物館即劇場 - 全場入戲`, `2026造形藝術獎`), neither matching its existing row.
- **1 ambiguous near-match needing a follow-up read**: `carp`'s today's post title may or
  may not be the same show as its existing manual row.
- **2 more seed-quality issues of the same kind as `yitobia`** (pass four): `yao` and
  `852art` both have single already-ended Facebook posts as their seed source rather than
  a live page — now **3 venues total** with this specific issue.
- **1 location-attribution question raised**: `soka`'s confirmed `宇宙家族` show is stated
  on the venue's own page to be held in Kaohsiung, not at the Tainan space this seed entry
  represents — flagging whether the existing manual row's location needs correcting.
- **3 further scope questions raised**: `yipingbookroom` (bookstore), `kcmaa` (artists'
  association, not a fixed venue), `absence` (performance-art platform). Combined with
  the 7 already open, that's **10 total** scope-adjacent questions awaiting a human
  decision.
- Strong cross-confirmations: `rung`, `guangdianart`, `soka` (with the location caveat
  above).
- Combined with the first four passes: **98 venues checked total** across all five passes
  (out of 209 seeded), roughly **27 candidate titles raised** in total (several pending
  date confirmation), 5 unreachable/blocked-access venues (`woodworklab`, `hengshan`,
  `honggenshen-penghu`, `miaobeiac`, `goodug`, `artshubbq` — six, correcting the count),
  3 single-stale-post seed-quality issues (`yitobia`, `yao`, `852art`), 1 identity-mismatch
  venue with a clarifying data point (`ajian`/`guanglongxing`), 10 open scope-adjacent
  questions, 1 likely-stale existing row (`chishangbarn`), 1 location-attribution question
  (`soka`), 2 venues with no seed source but existing manual data (`wocultural`,
  `ontheroad`), 1 cookie-wall access issue (`tinakeng`). Still roughly 111 of the 209
  seeded venues unsampled.

## Sixth pass (23 venues, `checked_date` 2026-12-05)

Sampled remaining Tainan/Taichung/Kaohsiung venues plus a larger slice of Taipei
(commercial galleries, the largest remaining single-region pool). Same rules held:
blocked/unreachable/stale-source/no-source access never read as "no show"; candidate
evidence only, never merged with #102/#150's approval evidence; nothing written to
`manual_exhibitions.json`.

| venue_id | region | category | platform | access_status |
|---|---|---|---|---|
| sleepark | tainan | alternative | facebook | reachable (film screening, not an exhibition) |
| moolah | tainan | commercial | facebook | reachable |
| tnnua | tainan | public | web | reachable (seed is the university's general homepage, not a gallery sub-page — existing row neither confirmed nor contradicted) |
| zitdim | tainan | alternative | facebook | reachable (artist meet-and-greet event, no exhibition title stated) |
| funyearart | taichung | commercial | web | reachable (stale menu item from 2025; no current content) |
| springbao | taichung | alternative | web | reachable (publisher/shop; no dated exhibition visible) |
| the201art | taichung | commercial | web | reachable (one-off design-talk event, already past) |
| 74artcenter | taichung | commercial | web | reachable |
| studiotang | kaohsiung | alternative | web | reachable |
| wer | kaohsiung | alternative | web | reachable |
| n0gallery | kaohsiung | alternative | web | reachable (image-only pages; existing row neither confirmed nor contradicted) |
| tkgplus | taipei | commercial | web | reachable, but a cookie-consent dialog blocked content extraction (same issue as `tinakeng`) |
| linlin | taipei | commercial | web | reachable |
| asiaart | taipei | commercial | web | reachable |
| chiwen | taipei | commercial | web | reachable (titles-only menu, no dates) |
| liang | taipei | commercial | web | reachable |
| eachmodern | taipei | commercial | web | reachable |
| taoart | taipei | commercial | web | reachable, but page content was effectively empty at this depth ("Close" only) |
| michaelku | taipei | commercial | web | reachable |
| aki | taipei | commercial | web | reachable (discrepancy found — see below) |
| g333 | taipei | commercial | facebook | reachable (stale post, ~6 months old; also a region-mismatch note — address is Taichung, not Taipei) |
| yiyun | taipei | commercial | web | reachable (venue itself states no current exhibition) |
| jut | taipei | private | web | **blocked** (anti-bot "verifying you are not a robot" wall, distinct from both Anti-DDoS and cookie-consent blocks) |

### Per-venue findings vs. `manual_exhibitions.json`

**sleepark** (睡公園音畫書廊) — 0 existing rows. Latest post (2026-11-02) is a film
screening with post-show discussion (`《鱷魚 Crocodile》放映會與映後座談`), not a visual-art
exhibition. Not treated as a candidate.

**moolah** (The Moolah 暮拉多元藝術空間) — 0 existing rows.
- **New candidate**: `《踅｜PURSUIT》彼得・巴蘭 Peter Baran`, **2026.12.12 – 2027.02.21**
  (upcoming), shown as "Current Exhibition" on the page alongside a related programme
  `2026 ART-WAVES 藝術造浪` (2026.12.12–12.20).

**tnnua** (國立臺南藝術大學) — 1 existing row (`2026「日日」材質藝術祭－材創20文件展`,
2026.09.25–2026.12.27). The seed's URL is the university's general homepage (About/
Admission/Academics), not a gallery or museum sub-page — no exhibition content was
visible at this depth, consistent with the seed pointing at the wrong page level rather
than a dead or stale source. Neither confirmed nor contradicted. Flagging a seed-quality
issue of a new kind: not dead, not stale, but the wrong depth of URL (similar in spirit to
`typl`'s scope question, but here the issue is that a *better* source likely exists at a
more specific URL within the same institution).

**zitdim** (節點 Zit-Dim Art Space) — 0 existing rows. Latest post (2026-12-04) is an
"artist meet and greet" event without a stated exhibition title; may be tied to a current
show that isn't named in the visible text. Not treated as a candidate without more
detail.

**funyearart** (凡亞藝術空間) — 0 existing rows. Homepage shows only a stale 2025 menu
item ("2025 春藝盎然-Spring Art Show"); no current content surfaced. Not treated as a
candidate.

**springbao** (白水 SpringBao) — 0 existing rows. This is primarily a photobook publisher
and shop that "occasionally" hosts exhibitions/talks/workshops per its own description; no
dated exhibition visible this pass. Not treated as a candidate; borderline scope case
noted but not formally raised as a question (the venue's own framing already
acknowledges exhibitions are occasional, not a defining activity).

**the201art** (THE 201 ART 順天建築•文化•藝術中心) — 0 existing rows. The page's "當期展覽"
label pointed to a one-off Pecha Kucha Night design-talk event (2026.11.21), already past
as of today. Not an exhibition; not treated as a candidate.

**74artcenter** (74藝術中心) — 1 existing row (`《釉現芳華》王秀琴陶藝展`,
2026.11.11–2027.01.10), **confirmed verbatim** on the page's "當期展覽資訊" section. No new
candidate.

**studiotang** (大唐生活美學館) — 1 existing row
(`【大約在冬季—蘇保在・廖禮光・周金團】藝術聯展`, 2026.12.19–2027.01.16), **confirmed**: the
page's "當期展訊" lists the same show starting 12.19 (the page text itself didn't show the
end date, but it matches the existing row's start date and artist names exactly). No new
candidate.

**wer** (衛武營藝術村WeR, reached via an artemperor.tw tidbits article) — 1 existing row
(`【2026 衛武營藝術村 WeR《念戀衛武營》聯展】`, 2026.12.05–2027.01.17), **confirmed
verbatim**, including the full artist list and opening-reception time. Note: this seed
source is structurally the same *kind* as `yitobia`/`yao`/`852art` (a single
artemperor.tw/Facebook post rather than a live listing page) — but unlike those three,
this particular article happens to describe a show that is current as of today's check.
The same structural risk remains: once this show ends, this source can never surface
anything newer without a seed update.

**n0gallery** (N°0｜GALLERY 零號藝術) — 1 existing row
(`【框中之森——在森林裡看見生命的呼吸】溫蒂俞陶瓷框｜謝俞萱 創作個展`, 2026.11.21–2027.01.09).
Both the homepage and the dedicated `/exhibition/` subpage rendered no text content at
this depth (likely an image-only gallery grid); neither confirmed nor contradicted.

**tkgplus** (TKG+) — 2 existing rows (`遠方作為一種生存策略`, `城市歡迎誰？`). A
cookie-consent dialog blocked all content, the same issue as `tinakeng` in pass five.
Neither confirmed nor contradicted.

**linlin** (大未來林舍畫廊) — 1 existing row (`申亮｜回春丹`, 2026.11.07–2027.01.02, not
visible on the page at this depth — neither confirmed nor contradicted). The page's
featured item was a different, off-site show: `趙趙｜共適｜上海震旦博物館`,
2026.07.28–2026.12.06 (ending **today**), held at a Shanghai museum rather than the
gallery's own Taipei space — not treated as a candidate for this venue's own exhibition
slot, but noted since it's the only "current" item the page surfaced.

**asiaart** (亞洲藝術中心) — 0 existing rows. Plus two titles not yet in
`manual_exhibitions.json`:
- **New candidate**: `鏡心．心境－老院子靜謐時光——董小蕙2026個展`,
  **2026年12月5日 – 2027年3月14日** (opened today).
- **New candidate**: `沈勤·陳琦`, **2026年10月24日 – 2027年2月28日**.

**chiwen** (Chi-Wen Gallery) — 0 existing rows. The page is a titles-only project menu
(`Ship in a Bottle`, `War Drumming`, ...) with no dates visible; the two most recent-
looking titles are flagged as possible candidates needing a follow-up visit to confirm
dates, not asserted as current.

**liang** (尊彩藝術中心) — 0 existing rows.
- **New candidate**: `《沿著各自的地平線》Along Their Own Horizons` — exact window dates
  not visible at this depth; needs a follow-up visit before any submission-checklist work.

**eachmodern** (Each Modern) — 1 existing row (`藍仲軒：Under the Blue Sky`,
2026.11.21–2026.12.31), **confirmed verbatim** (`LAN CHUNG-HSUAN: UNDER THE BLUE SKY`,
21 November – 31 December 2026). No new candidate.

**taoart** (TAO ART) — 1 existing row (`Liquid Dream：班傑明．斯皮爾斯與曾建穎雙人展`,
2026.10.24–2027.01.23). The page rendered almost no text content at this depth (just
"Close", likely a JS-driven modal/overlay site); neither confirmed nor contradicted.

**michaelku** (谷公館) — 1 existing row (`埋藏與浮現`, 2026.10.10–2026.12.30),
**confirmed verbatim** (`張凱鈞／埋藏與浮現／2026.10.10 - 2026.12.30`). No new candidate.

**aki** (AKI Gallery) — 1 existing row (`【Beneath the Human】北川宏人、中澤瑞季`,
2026.12.05–2027.01.30, stated to open **today**). **Discrepancy found**: the venue's own
"Exhibitions" listing as read this pass shows no show opening today — its most recent
entries are `她與她` (劉昕穎, ended 2026.11.14) and the `ART TAIPEI 2026` fair
(2026.10.29–11.02), with nothing newer listed. This could mean the page simply hadn't been
updated yet at the moment of this check (today being the stated opening day), or that the
existing row's date is off. Flagging for a short delay-and-recheck rather than concluding
either way.

**g333** (333畫廊, seeded as a Taipei venue) — 0 existing rows. **Region-mismatch note**:
the page's own address is in Taichung (西屯區, 404), not Taipei — the seed's region
tag for this venue appears to be wrong. Latest post is from 2026-06-11 (`《無隅・白魚｜
第一樂章：北冥有魚》`), nearly 6 months old with no end date stated — almost certainly
already ended; not treated as a current candidate, and flagging the page itself as
likely inactive/infrequently updated (a milder version of the `goodug`/`yao`/`852art`
staleness issue — not a dead or single-post source, just a page that hasn't posted
anything new in half a year).

**yiyun** (異雲書屋) — 0 existing rows. **Confirmed no current show, stated by the venue
itself**: the page's own text reads "當期展覽準備中，敬請期待" ("current exhibition in
preparation, please look forward to it"). This is a rare case where absence of a current
exhibition is a direct, first-party statement rather than something inferred from blocked
or incomplete access — recording it as such rather than as a gap in the data.

**jut** (忠泰美術館 / JUT Art Museum) — 1 existing row (`藤本壯介建築展：原初．未來．森`,
2026.08.15–2027.01.03). **Blocked**: an anti-bot "verifying you are not a robot" challenge
page (`within.website` / Anubis-style), a third distinct flavor of access block seen
across these six passes (alongside Anti-DDoS 428 and cookie-consent walls). Not retried or
bypassed. Neither confirmed nor contradicted.

### Sixth-pass summary

- 23 venues in scope, 1 **blocked** by an anti-bot challenge (`jut` — a new, third
  flavor of access block, distinct from Anti-DDoS and cookie-consent walls), 1 blocked by
  a cookie-consent dialog (`tkgplus`, same issue as pass five's `tinakeng`), 21
  reachable-and-read (several at shallow/image-only depth, marked explicitly above).
- **3 firmly new candidates** across 2 venues, both with confirmed dates: `moolah` (1),
  `asiaart` (2).
- **2 more new candidates pending date confirmation**: `chiwen`, `liang`.
- **5 strong verbatim cross-confirmations**: `74artcenter`, `studiotang`, `wer`,
  `eachmodern`, `michaelku` — all matched their existing rows exactly.
- **1 discrepancy flagged, not resolved**: `aki`'s existing row says a show opened today,
  but the venue's own listing as read this pass doesn't show it yet — could be a page
  lag or a date issue; recommending a short recheck rather than concluding either way.
- **1 first-party "no current show" confirmation**: `yiyun` states directly on its own
  page that it has no current exhibition — the first time in six passes that absence is
  venue-stated rather than inferred.
- **1 region-mismatch note**: `g333`'s own address is in Taichung, but the seed tags it as
  a Taipei venue.
- **1 new seed-quality issue flavor**: `tnnua`'s seed URL is a university's general
  homepage rather than any specific gallery/museum sub-page — not dead or stale, just the
  wrong depth, and a better source likely exists within the same institution.
- Combined with the first five passes: **121 venues checked total** across all six passes
  (out of 209 seeded), roughly **32 candidate titles raised** in total (several pending
  date confirmation), 7 unreachable/blocked-access venues of three distinct kinds (Anti-DDoS,
  cookie-consent, anti-bot challenge), 3 single-stale-post seed-quality issues plus 1
  wrong-depth seed-quality issue plus 1 stale-but-live-page case (`g333`), 1
  identity-mismatch venue with a clarifying data point, 10 open scope-adjacent questions,
  1 likely-stale existing row, 1 location-attribution question, 1 region-mismatch note, 1
  first-party no-show confirmation, 1 unresolved discrepancy. Still roughly 88 of the 209
  seeded venues unsampled.

## Seventh pass (25 venues, `checked_date` 2026-12-05)

Batch selected from the remaining Taipei pool (the largest unsampled regional group):
fubon, huashan, songshan, projectfulfill, yiriarts, montue, donnaart, 1839cg, chinigallery,
maisonacme, ntnuart, yuanru, redgold, mindset, dynasty, simpleobject, soka_taipei, hakkapark,
doublesquare, nunufineart, eslite, artemin, winsing, nmh, yistar.

**fubon** (富邦美術館) — 2 existing rows (`富邦典藏展-共鳴：光、愛與色彩的交響`,
`富邦典藏展-常玉`, both 2025.12.24–2026.12.31). **Reachable.** Both existing rows
cross-confirmed verbatim on the homepage. One new firm candidate not yet recorded:
`現代藝術百年：莫內到馬諦斯─托雷多美術館珍藏展 II`, 2026.12.12–2027.04.13.

**huashan** (華山1914文化創意產業園區) — 1 existing row (`看不見的刻度`,
2026.10.30–2027.01.12). **Reachable**, cross-confirmed verbatim. This venue is a large
multi-tenant cultural park hosting dozens of simultaneous events (markets, cafes, music
festivals) alongside genuine art exhibitions. Candidate-looking items also seen, not yet
recorded: `《與幾米頭碰頭》全境式沉浸互動展` (2026.12.24–2027.02.14), `San-X Universe
Happiness to You` (2026.12.18–2027.04.06), `膽大黨 Animation Works展`
(2026.12.25–2027.04.06). **New scope question**: does a multi-tenant creative park belong
in this registry at all, and if so, on what basis do some sub-events count as
"exhibitions" and others (markets, festivals) not?

**songshan** (松山文創園區) — 1 existing row (`松山文創園區藝術窗框計畫—海潮如息：水、土地與我們`,
2026.11.06–2027.01.03). **Reachable**, but the existing row's title was not surfaced at the
depth viewed — neither confirmed nor contradicted. Two different borderline candidates seen
instead: `松菸夜光花園 光影展 THE LUMINOUS GARDEN` (2026.01.20–2027.01.01), `毛孩藝術生活節
FURever Art Festival` (2026.08.20–2026.12.21). Same multi-tenant-park scope question as
`huashan` applies.

**projectfulfill** (就在藝術空間 Project Fulfill Art Space) — 0 existing rows.
**Reachable.** One new firm candidate: `信封、紙毯與線 Envelopes, a Paper Blanket and
Thread — 李凱真個展`, 2026.12.05–2027.01.23.

**yiriarts** (藝境畫廊) — 3 existing rows (吳家昀「海的存有」, 劉邁克「緩慢前行」,
林國瑋「甜夜」, all 2026.11.07–2026.12.19). **Reachable**, all 3 cross-confirmed verbatim
with identical dates. One new firm candidate not yet recorded: `MENILIK PERNIK`（雙個展）,
2026.11.21–2026.12.27.

**montue** (北師美術館) — 1 existing row (`共流：台灣與金澤的工藝交流，與金澤工藝協議會的百年對話`,
2026.11.14–2027.02.21). **Reachable**, but the "當期展覽" (current) page showed no
content at all (a near-empty page plus an odd, out-of-place "seguidores brasileiros"
string in the footer area — noted as a possible stray/spam artifact, not investigated
further). The exhibition itself was found instead on the "預告展覽" (upcoming) sub-page,
where its title was only present as text baked into a banner image
(`暫代官網直式主圖` — "temporary official-site portrait main image") and not extractable
as text; the existing row's title/dates independently confirm and fill in what the image
could not. Worth noting: per the existing row's dates the exhibition should already be
current (started 2026.11.14), yet the venue's own "current" page still shows it as empty
and the "upcoming" page still frames it as forthcoming — a venue-side page-staleness note,
not a contradiction of the existing data.

**donnaart** (多納藝術) — 1 existing row (`【風景正在發生-台灣藝術家五人聯展】`,
2026.10.21–2026.12.27). **Reachable**, but neither confirmed nor contradicted: the
homepage's "近期展覽" (recent exhibitions) list only showed items as old as
`散步時間∣陳盈帆個展`, which ended 2026-09-29 — over two months stale — and did not
surface the existing row's title at all. Flagging as a homepage-depth gap requiring a
follow-up visit to a dedicated exhibitions sub-page, not as a contradiction.

**1839cg** (1839當代藝廊) — 1 existing row (`【在語言之前，身體已然感知】《a priori: 真月洋子
Yoko MAZUKI 攝影展》`, 2026.11.28–2026.12.31). **Reachable**, cross-confirmed verbatim via
the dedicated "當期展覽" article page.

**chinigallery** (采泥藝術) — 2 existing rows (`台北之星 藝映璀璨——霍剛 × 李光裕`,
2026.10.24–2027.02.28; `童真之眼：霍剛與兒童美術——霍剛個展`, 2026.10.17–2026.12.13).
**Reachable**, both cross-confirmed verbatim. Two more firm candidates seen on the same
page, not yet recorded: `一身丘壑—李光裕創作研究展 I` (2026.12.19–2027.02.14), `《霍剛：世界於形》
1954至2024年作品` (2026.11.21–2027.02.21).

**maisonacme** (圓山別邸 MAISON ACME) — 0 existing rows. **Reachable**, but no current
exhibition title or dates surfaced on the page visited; an "EXHIBHITION" link routed to a
general journal/blog listing rather than a dated exhibition page. Not pursued further at
this pass's depth — neither a candidate nor a confirmed no-show.

**ntnuart** (師大美術館 NTNU Art Museum) — 1 existing row (`時光逆旅：文物修護的美學與實踐`,
2024/07/01–2026/12/31). **Reachable**, cross-confirmed by title-translation match (the
venue's English-language "Current Exhibit" page lists `Time Reversed: The Aesthetics and
Practice of Cultural Heritage Conservation`, matching the existing row's Chinese title).
One new candidate also listed on the same page, not yet recorded and with dates
unconfirmed at this pass's depth: `Symbiotic Splendor – Art Encounters Across Japan and
Taiwan`.

**yuanru** (元如藝術空間 Yuan Ru Gallery) — 0 existing rows. **Reachable.** One new firm
candidate: `Mirror · Neurons — An Exhibition of Contemporary Taiwanese Artists`,
2026.12.05–2027.02.28.

**redgold** (赤粒藝術) — 0 existing rows. **Reachable.** One new firm candidate (matches
the artist/artwork list already visible on the homepage): `【一鯨落萬物生：蕭珮宜個展】A Whale
Falls, And All Things Thrive`, 2026.11.14–2026.12.27.

**mindset** (安卓藝術) — 2 existing rows (`【「NOVAK – Object, Memory and Space」劉致宏】`,
`【「繪畫之重」薩維里奧．托諾利】`, both 2026.11.28–2027.01.08). **Reachable**, both
cross-confirmed verbatim. A third item seen on the same page, `傅饒：啟示——色彩的狂想`
(2026.12.10–2027.02.28), is explicitly stated on the page itself to be held at a venue in
Shenzhen (深圳海上世界文化藝術中心 UCCN HALL), not at this Taipei space — an off-venue item,
not treated as a candidate for this seed entry.

**dynasty** (朝代畫廊 Dynasty Gallery) — 0 existing rows. **Reachable**, but no current
exhibition: the two items shown on the homepage (`ART TAIPEI 2026`, ended 2026-11-02;
`夏日特調2026 Summer Sips 2026`, ended 2026-10-24) have both already ended — a stale
homepage, consistent with the `donnaart`/`g333` pattern from earlier passes rather than a
confirmed no-show.

**simpleobject** (純Object) — 1 existing row (`日常之中：王美雲、翁清賢 陶．畫展`,
2026.11.26–2026.12.13). **Reachable** (Facebook page), cross-confirmed verbatim via the
most recent post.

**soka_taipei** (索卡藝術・台北) — 1 existing row (`下一章`, 2026.10.24–2026.12.05, i.e.
ending right around this pass's check date). **Reachable** (Facebook page), but neither
confirmed nor contradicted: the only recent post visible was a one-day gallery-closure
notice for election day, with no exhibition title mentioned. Flagging the existing row's
near-term end date for the standing archive-sweep process rather than as a new finding.
(Note, not evidence: this page's Messenger chat panel showed unrelated notifications
addressed to this project's own account; that content is private session state, not venue
data, and is deliberately excluded from this evidence file.)

**hakkapark** (臺北市客家文化主題公園, Facebook page) — 0 existing rows. **Reachable**, but
the only recent post was for a seed-exchange/organic-farmers'-market event
(`2026種子生活節`) — a market, not a visual-art exhibition, correctly out of scope per the
existing content-scope rules. No candidate raised.

**doublesquare** (双方藝廊) — 1 existing row (`思惟之形：雕塑聯展`, 2026.10.10–2026.12.05).
**Reachable**, but the page rendered as a near-empty language-selection splash with no
exhibition content at either the `/en` or root URL — neither confirmed nor contradicted,
an access/rendering-depth limitation rather than a block.

**nunufineart** (路由藝術 Nunu Fine Art, Taipei branch) — 0 existing rows. **Reachable.**
The dedicated Taipei "Exhibitions" page has explicit "Current Exhibition" / "Upcoming
Exhibition" / "Past Exhibitions" headers but no title or image content under either of the
first two — a first-party "no current show" confirmation, the second such case across all
seven passes (after `yiyun` in pass six).

**eslite** (誠品畫廊) — 1 existing row (`王玫玲個展「關鍵字—延續」`, 2026.10.17–2026.12.12).
**Reachable**, cross-confirmed verbatim. Several other items on the same page are
explicitly labelled as being at the gallery's Beijing branch (誠品畫廊北京) rather than this
Taipei seed entry, and were excluded as off-venue, the same pattern as `mindset`'s Shenzhen
item above.

**artemin** (Artemin Gallery) — 0 existing rows. **Reachable.** Two new candidates, both
with confirmed opening dates but no stated end dates at this pass's depth: `觀看的見證
Witness Of Seeing`（伏流物件藝術傢俱展）, opening 2026.11.28; `That'll Hold`（Jan Vallverdú
個展）, opening 2026.10.17.

**winsing** (文心藝所 Winsing Art Place, Facebook page) — 1 existing row (`Matthew Barney
個展`, 2026.10.31–2027.03.01). **Reachable**, indirectly cross-confirmed: the most recent
post referenced an in-house workshop sharing session tagged `#馬修巴尼 #matthewbarney`,
consistent with the existing row, though the post itself did not restate a formal
exhibition title or dates.

**nmh** (國立歷史博物館) — 2 existing rows (`異想物語—館藏動物圖樣的沉浸旅程`,
2026.10.08–2027.03.21; `隱身到現身──史博典藏的她們`, 2026.10.16–2027.01.17). **Reachable**,
both cross-confirmed verbatim via the dedicated "當期展覽" page. Two more items on the same
page, not yet recorded: `共釀臺灣味-島嶼酒文化特展` (2026.12.04–2027.03.01, brand new, only
2 days old at check time) and `菩提心起—國立歷史博物館典藏佛像特展` (2026.08.22–2027.02.28,
explicitly held off-site at 佛光山佛陀紀念館, not at this museum's own building — an
off-venue item by the same logic as `mindset`/`eslite` above). A permanent/ongoing space
(`在這裡，與大家相遇—常設展`) and a children's co-learning space were excluded as
non-temporary.

**yistar** (藝星藝術中心) — 2 existing rows (`兩個世界 盧俊翰2026個展`,
2026.10.16–2026.12.20; `【浮光拾景｜蘇頤涵＆陳佑朋雙個展】`, 2026.12.02–2027.03.15). The
seed source for this venue is a single artemperor.tw tidbits post
(`https://artemperor.tw/tidbits/20029`) describing a solo show
(`【欣媛 逸馬：黃志超創作中的女性心境與男性情懷】2026 黃志超個展`) that ran 2026.06.12–2026.08.09
— already ended four months ago. This is a clean confirmation of the seed-quality pattern
already seen three times (`yitobia`, `yao`, `852art`): the seed points to one specific
past post rather than a live listing, and the venue's actual current programming (per the
existing rows, both current/upcoming as of this check) is completely different from what
the seed source shows. A guessed alternate Facebook URL for this venue did not resolve to
a valid page and was not pursued further, consistent with not inventing new sources
outside the seed.

### Seventh-pass summary

- 25 venues in scope, all **reachable** (no blocked/unreachable venues this pass — a
  change from every prior pass, which each had at least one blocked or unreachable site).
- **7 firmly new candidates with confirmed dates**, across 6 venues: `fubon` (1),
  `projectfulfill` (1), `yiriarts` (1), `chinigallery` (2), `yuanru` (1), `redgold` (1).
- **3 new candidates pending date confirmation or with partial dates**: `ntnuart`
  (`Symbiotic Splendor`, no dates seen), `artemin` (2, opening dates only, no end dates).
- **Several additional candidate-looking items at `huashan`/`songshan`** not counted above
  pending resolution of the new multi-tenant-park scope question below.
- **9 strong verbatim cross-confirmations**: `fubon` (2), `huashan` (1), `1839cg` (1),
  `chinigallery` (2), `simpleobject` (1), `eslite` (1), `nmh` (2) — matched existing rows
  exactly on title and dates.
- **2 indirect/partial confirmations**: `ntnuart` (title-translation match only),
  `winsing` (hashtag match only, no restated title/dates).
- **2 first-party "no current show" confirmations**: `nunufineart` (explicit empty
  Current/Upcoming headers) — the second such case after `yiyun` in pass six.
- **2 stale-homepage cases** (most recent listed item already ended, no current show
  surfaced): `donnaart` (~2 months stale), `dynasty` (~1 month stale).
- **1 new scope question**: do large multi-tenant cultural parks (`huashan`, `songshan`)
  belong in this registry at all, and if so, on what basis do specific sub-events count as
  "exhibitions" versus markets, festivals, or other pop-ups? This is distinct from the
  existing `artweekchiayi` festival-format question raised in pass four.
- **1 fourth instance of the single-stale-post seed-quality issue**: `yistar`, joining
  `yitobia`, `yao`, `852art` from earlier passes — same pattern, seed points to one
  specific ended post rather than a live listing.
- **1 venue-side page-staleness note** (not a data contradiction): `montue`'s own "current"
  and "upcoming" pages both under-represent an exhibition that, per the existing manual
  row, should already be running.
- **2 access/rendering-depth limitations, neither confirming nor contradicting**:
  `maisonacme`, `doublesquare` (near-empty pages at the depth visited).
- **1 near-term-expiry note for the standing archive process**: `soka_taipei`'s existing
  row ends right around this pass's check date; no new finding, just a flag.
- A private/unrelated Messenger notification panel appeared on several Facebook-hosted
  venue pages this pass (`soka_taipei`, `hakkapark`, `winsing`) — session state belonging
  to this project's own account, not venue content, and deliberately excluded from this
  evidence file throughout.
- Combined with the first six passes: **146 venues checked total** across all seven passes
  (out of 209 seeded), roughly **42 candidate titles raised** in total (several pending
  date confirmation), 7 unreachable/blocked-access venues of three distinct kinds (unchanged
  this pass), 4 single-stale-post seed-quality issues (`yitobia`, `yao`, `852art`, `yistar`)
  plus 1 wrong-depth seed-quality issue plus 1 stale-but-live-page case (`g333`) plus 2 more
  stale-homepage cases this pass (`donnaart`, `dynasty`), 1 identity-mismatch venue with a
  clarifying data point, 11 open scope-adjacent questions (10 plus this pass's
  multi-tenant-park question), 1 likely-stale existing row, 1 location-attribution question,
  1 region-mismatch note, 2 first-party no-show confirmations, 1 unresolved discrepancy
  (`aki`, pass six). Still roughly 63 of the 209 seeded venues unsampled.

## Eighth pass (25 venues, `checked_date` 2026-12-05)

Batch selected to clear the remaining Taichung (5) and Tainan (9) pools in full, plus 11
more Taipei venues from the largest remaining pool: panyu, knowphotogallery, galeriepierre,
pu-artcenter, yingcai, mezzoart, asirartmuseum, sangallery, guirenculture, xinyingculture,
tkcc, xinhuaarthall, tyart, space102, cksmh, grassland, gallery80a, ocac, piecetw, pttspace,
waleyart, 99dac, weimingming, fishart, daxiagallery.

**panyu** (磐鈺生活美學文化藝術基金會／磐鈺接待會館) — 1 existing row
(`【相織相續 Interwoven Traces】金玲雕刻個展`, 2026.09.12–2026.12.20). **Reachable**
(Facebook page), but neither confirmed nor contradicted: the page displays under its parent
construction company's branding (`磐鈺營建機構`, Panyu Construction Corporation — the same
"Panyu" name, so likely the same corporate family funding an affiliated arts foundation,
not a wrong page), and the only recent post was generic corporate content with no
exhibition mentioned.

**knowphotogallery** (小影廊 know photo gallery) — 1 existing row (`the trapped stone is
still on its way 高穎琳個展`, 2026.11.20–2026.12.13). **Reachable** (Instagram), confirmed:
a post titled `《the trapped stone is still on its way》Kobe Ko Solo exhibition
高穎琳駐村個展` was found, matching the existing row's title; the existing row supplies the
exact dates, which weren't stated in the post itself. Note: this account's most recent
post was a curated "recommendation digest" of other Taipei venues' photography shows, not
its own program — a new observed account-type pattern, not treated as new candidates for
this seed entry since they belong to other venues entirely.

**galeriepierre** (臻品藝術中心) — 0 existing rows. **Reachable** (Instagram). One new firm
candidate: `《極境．向光》吳春山極地攝影愛心義賣展`, 2026.12.05–2026.12.26.

**pu-artcenter** (靜宜大學藝術中心) — 1 existing row (`注視之程－李檬個展`,
2026.11.06–2026.12.30). **Reachable**, confirmed: the title was found on the homepage's
news feed; the existing row supplies the exact end date, which wasn't findable at this
pass's depth.

**yingcai** — 1 existing row (`【《次第花開》】許寶勉創作個展`, 2026.12.01–2026.12.28).
**Not attempted**: empty `sources` array in the seed, same pattern as `wocultural`/
`ontheroad` in pass five — no web source to check, but the existing manual data already
covers this venue's current show.

**mezzoart** (藝非凡美術館) — 1 existing row (`我拿青春賭明天——林碧戀女士收藏紀念展`,
2026.11.21–2026.12.05). **Reachable**, cross-confirmed verbatim via the dedicated
exhibitions page. Worth noting: the homepage's "活動" (events) section displayed two other
titles prominently, but both had already ended (2026.08.05–10.10) — a stale-homepage
section similar to `donnaart`/`dynasty` from pass seven, correctly not treated as current
candidates once the dedicated exhibitions page's dates were checked.

**asirartmuseum** (甘樂阿舍美術館) — 1 existing row (`《表千家茶人器物展》`,
2026.11.04–2026.12.12). **Reachable** (Instagram), confirmed: the post's title (`《表千家
茶人器物展》The Art of Tea Utensils: The Omotesenke Tradition`) matches the existing row;
the existing row supplies the exact dates, which the post itself did not state.

**sangallery** (弎畫廊) — 1 existing row (`牧田愛個展「Techgnosis」`, 2026.11.07–2026.12.31).
**Reachable**, confirmed by name-match: the venue's own site lists `2026 Ai Makita Solo`,
dates `2026.11.07–12.31`, Ai Makita being the Japanese artist's romanized name for
`牧田愛` in the existing row — same artist, same dates, titled slightly differently
(the venue's English listing didn't show the `Techgnosis` subtitle visible at this depth).

**guirenculture** (歸仁文化中心) — 1 existing row (`影像背後的真相－高雄市影之路攝影藝術學會
會員聯展`, 2026.11.27–2026.12.20). **Reachable**, cross-confirmed by title match (dates
not shown at this pass's depth, supplied by the existing row). A second item on the same
page, not yet recorded and with no dates found: `美之映象--海映森林油畫協會會員聯展`.

**xinyingculture** — 0 existing rows under this venue_id. The seed's `source_url`
(`https://culture.tainan.gov.tw`) is Tainan City's general Cultural Affairs Bureau
homepage, not the specific venue — a wrong-depth seed-quality issue, the same flavor as
`tnnua` in pass six. A link on that homepage led to the actual venue page
(`https://xinying-culture.tainan.gov.tw/`), which was **reachable** and yielded 7 new firm
candidates with confirmed dates, none yet recorded: `《陶澤心靈Ⅱ》｜江富山陶藝創作展`
(10.01–12.31), `臺南市新營美術學會"2026心盈自在Ⅷ"創作聯展` (11.27–12.06),
`具象⇆抽象—吳瓊文油畫創作展` (11.27–12.06), `疊憶之痕—林煊哲創作個展` (11.27–12.13),
`彰化縣第27屆磺溪美展巡迴展` (12.11–01.03), `來自嘉南平原的祝福 ~ 台灣稻藝注連繩 ~`
(01.01–03.31), `光線&幾何與故事–周芸毅攝影展` (01.08–01.24).

**tkcc** (台江文化中心) — 1 existing row (`2026開江紀．未來世`, 2026.10.02–2026.12.13).
**Reachable**, cross-confirmed verbatim (title and both dates matched exactly). Other
items on the same page (a jazz concert, a theater series) were correctly excluded as
non-exhibition performances.

**xinhuaarthall** (新化演藝廳, primarily a performance hall) — 1 existing row
(`好塑花生：日常廢材的藝術轉生`, 2026.10.04–2026.12.27). **Reachable**, cross-confirmed
verbatim (title and both dates matched exactly) — a small ("微型") exhibition hosted
within an otherwise performance-focused venue.

**tyart** (總爺藝文中心) — 1 existing row (`2026總爺和風文化祭-高知縣工藝特展`,
2026.08.28–2026.12.13). **Reachable**, cross-confirmed verbatim. One new firm candidate on
the same page, not yet recorded: `2026 Mattauw 大地藝術季`, 2026.09.05–2026.12.06. Two more
long-running items (`顏水龍的工藝精神與影響`, `時代的聲影－文夏音樂創作物語`) appeared
repeated across multiple months with only start dates shown and no clear end — not counted
as candidates pending clearer date ranges. A permanent exhibit (`【常設展】寶島歌王文夏唱遊
人生`) was excluded as non-temporary.

**space102** — 1 existing row (`黃郁生版畫個展－彩排，在人生的舞台上！`,
2026.11.18–2027.01.16). **Not attempted**: empty `sources` array, same pattern as
`yingcai` above and `wocultural`/`ontheroad` in pass five.

**cksmh** (國立中正紀念堂) — 1 existing row (`「有這樣的宿舍，你幾點回家？」新宿舍運動展`,
2026.11.10–2027.01.31). **Reachable**, cross-confirmed by title match (this resolves a
scope question raised while reading the homepage — the dorm-movement social-history show
is in fact tracked as a legitimate exhibition). A second item seen on the homepage carousel
(`TOMICA & PLARAIL交通慶典in TAIPEI`, a children's toy-brand event) is not in the existing
rows and was not treated as a new candidate — likely correctly out of scope as a
commercial/children's event rather than a visual-art exhibition, consistent with this
venue's existing row choosing the other item. Two permanent exhibits (`她的民主路`,
`自由花蕊`) were excluded as non-temporary.

**grassland** (雜草町 Grassland) — 0 existing rows. **Reachable** (Instagram), but the
most recent post was for a tea-tasting workshop, not a visual-art exhibition — correctly
out of scope per the existing content-scope rules. No candidate raised.

**gallery80a** (軟輪畫廊) — 1 existing row (`臨時企劃展《The Taste of the Holes in 100
Donuts》`, 2026.11.27–2026.12.12). **Reachable** (Instagram), cross-confirmed: the post
(a large group show, dates scattered across 11/27–12/12, no formal title stated in the
visible caption text but opened with a donut emoji 🍩) matches the existing row's donut-
themed title and dates.

**ocac** (OCAC 打開-當代藝術工作站, Facebook page) — 0 existing rows. **Reachable**, but
the only recent post described an unnamed solo exhibition opening as the grand prize of a
competition (`《ART'S FINEST 超級藝術總動員》`) without stating the winning artist's show
title — a candidate-shaped item with the title itself unconfirmed, not counted as firm.

**piecetw** (Pièce) — 1 existing row (`片刻之靜：徐浩庭個展`, 2026.11.27–2026.12.06).
**Reachable** (Instagram), cross-confirmed verbatim (title and both dates matched exactly).

**pttspace** (PTT Space) — 0 existing rows. **Reachable** (Instagram). One new candidate,
title and artist confirmed but dates not found in the portion of the caption read:
`"Paintings at Rest"`, solo exhibition by Japanese artist Sawako Nasu (那須佐和子).

**waleyart** (水谷藝術 Waley Art, Facebook page) — 1 existing row (`(我愛你是) 一輩子的事`,
2026.11.07–2026.12.06). **Reachable**, but neither confirmed nor contradicted: the only
post content surfaced was a press-mention item (a Japanese lifestyle magazine feature), not
the exhibition itself.

**99dac** (九十九度藝術中心) — 1 existing row (`2026陶瓷雙人展－林振龍、黃玉英`,
2026.11.14–2026.12.19). **Reachable**, cross-confirmed verbatim for that title and dates.
One more firm candidate on the same page, not yet recorded: `2026王忠龍創作個展`,
2026.11.07–2026.12.26. A third item (`朴劭妍創作個展`) had already ended
(2026.08.08–2026.11.30) and was correctly not treated as current.

**weimingming** (未命名 WMM, Facebook page) — 0 existing rows. **Reachable**, but the most
recent post's caption was truncated ("...さらに表示") before revealing dates or a clear
exhibition/workshop distinction: `吉甌 攝影蛋白質｜進行中的研究`. Format and dates
unconfirmed — not counted as a firm candidate.

**fishart** (秋刀魚藝術中心) — 1 existing row (`索血・骼力彌達・心 To Mend A Horse`,
2026.10.10–2026.12.12). **Reachable**, cross-confirmed: the venue's own "當期展覽" (current
exhibitions) section lists the identical title (`【索血·骼力彌達·心】王愛眉個展 To Mend A
Horse`); the existing row supplies the exact dates, which weren't shown at this pass's
depth.

**daxiagallery** — 1 existing row (`【內在樞紐】內在世界的交融與藝術的蛻變`,
2026.12.03–2026.12.15). The seed's `source_url`
(`https://cacc.sce.pccu.edu.tw/`) resolves to Chinese Culture University's continuing-
education arts-course-catalog department homepage, with no visible link to any gallery
space — a second wrong-depth seed-quality issue this pass (alongside `xinyingculture`
above), and a more severe instance than `tnnua`'s pattern since the page reached isn't
even topically about exhibitions. The existing row confirms a real, currently-running show
exists; it just isn't reachable from this seed URL.

### Eighth-pass summary

- 25 venues in scope. All technically **reachable** except 2 **not attempted**
  (`yingcai`, `space102` — both have empty `sources` arrays in the seed but already have
  existing manual rows, the third and fourth instances of this pattern after
  `wocultural`/`ontheroad` in pass five).
- **2 wrong-depth seed-quality issues**: `xinyingculture` (seed points to the city cultural
  bureau's general homepage; the actual venue page was found via a link and yielded rich
  data) and `daxiagallery` (seed points to a university continuing-education course
  catalog with no visible link to the actual gallery) — the same flavor as `tnnua` in pass
  six, now with 3 total instances.
- **9 new firm candidates with confirmed dates**, across 4 venues: `galeriepierre` (1),
  `xinyingculture` (7, all at the corrected URL), `tyart` (1).
- **3 more new candidates, title confirmed but dates/format unconfirmed**: `pttspace`,
  `ocac` (title itself unconfirmed), and one additional item at `99dac` which turned out to
  already have confirmed dates once checked, so moved to the firm count above (`99dac`'s
  firm count is therefore 1 new + 1 cross-confirmed).
- **2 more candidate-shaped items pending resolution** (ambiguous format, dates
  untraceable at this depth): `weimingming`, and `guirenculture`'s second item.
- **14 venues with at least one strong cross-confirmation** against existing rows:
  `knowphotogallery`, `pu-artcenter`, `mezzoart`, `asirartmuseum`, `sangallery` (matched by
  artist-name translation, not exact title), `guirenculture` (one of two items),
  `tkcc`, `xinhuaarthall`, `tyart` (one of two items), `cksmh`, `gallery80a`, `piecetw`,
  `99dac` (one of two items), `fishart`.
- **1 scope question resolved rather than raised**: `cksmh`'s dorm-movement social-history
  exhibition, which looked scope-ambiguous on first read, is confirmed by its existing row
  to already be tracked as a legitimate exhibition; the toy-brand children's event shown
  alongside it is not tracked, consistent with being correctly out of scope.
- **3 venues reachable with no exhibition content surfaced, despite having an existing
  current-show row** (neither confirming nor contradicting): `panyu` (page branded under
  its parent construction company), `waleyart` (only a press-mention post visible),
  and effectively `daxiagallery` (explained by the wrong-depth issue above).
- **1 new account-type observation**: `knowphotogallery`'s most recent Instagram post was a
  curated digest recommending other Taipei venues' exhibitions rather than its own —
  informational for future passes on this account, not treated as new candidates since the
  items belong to other venues.
- Combined with the first seven passes: **171 venues checked total** across all eight
  passes (out of 209 seeded), roughly **54 candidate titles raised** in total (several
  pending date or title confirmation), 7 unreachable/blocked-access venues of three
  distinct kinds (unchanged this pass), 4 single-stale-post seed-quality issues, 3
  wrong-depth seed-quality issues (`tnnua`, `xinyingculture`, `daxiagallery`) plus 1
  stale-but-live-page case plus 2 stale-homepage cases from pass seven plus 1 more this
  pass (`mezzoart`'s homepage section), 1 identity-mismatch venue with a clarifying data
  point, 11 open scope-adjacent questions, 1 likely-stale existing row, 1
  location-attribution question, 1 region-mismatch note, 2 first-party no-show
  confirmations, 1 unresolved discrepancy, 4 "not attempted, no seed source" venues with
  existing manual data (`wocultural`, `ontheroad`, `yingcai`, `space102`). Still roughly 38
  of the 209 seeded venues unsampled.

## Ninth pass (25 venues, `checked_date` 2026-12-05/06)

Batch selected via regex-based detection of unsampled `venue_id`s against this file (see
the methodology note in `CURRENT.md`'s pass-nine entry); all remaining pool is Taipei
region. Batch: taishinart, tartch, getart, blueriderart, capitalart, unionart,
axisgallery, middleart, harvestart, sunwayart, keepingart, vaikuntha, mingshan,
joyfulart, hirohiro, everharvest, placeo, chensart, apollogallery,
songshanairportgallery, kingcarchengde, gallerydesol, alleyart, ntm, tpac.

**taishinart** (台新銀行文化藝術基金會) — 0 existing rows. **Reachable**. One new firm
candidate, dates incomplete: `陽春麵研究舍——Light Up and Down` (labeled "台新好藝—展覽"),
start date `2026.09.21` shown, no end date visible at this depth. A lecture series and a
documentary screening on the same page were correctly excluded as non-exhibition events.

**tartch** (得然藝術 TARTCH Gallery) — 1 existing row (`《日日生花｜State of Crumbs》
Johanna Flammer`, 2026.11.21–2026.12.19). **Reachable**, cross-confirmed verbatim (the
existing row supplies the exact dates, not visible at this pass's depth). A second title
found on the same homepage and on the dedicated exhibitions-listing page, `《日花
ji̍t-hue》黃立穎`, is **not** in the existing data — one new candidate, dates unconfirmed.

**getart** (得藝美術館 Get Art Museum) — 0 existing rows. **Reachable**. One new firm
candidate: `2026 得藝藝術家聯展`, 2026.11.25–2026.12.13 (shown on the homepage banner).

**blueriderart** (Bluerider ART) — 2 existing rows (`《銀河脈輪》`, 2026.09.11–2026.12.31;
`《迪爾克．薩爾茲：無筆之繪》－層疊透靜深`, 2026.10.17–2026.12.31). **Reachable**
(dedicated `/tw/exhibitions/` page), both cross-confirmed verbatim. Two more items on the
same page are **not** in the existing data: `《以吻封緘》Sealed with a Kiss`
(台北·敦化, 2026.10.17–12.31) — a new firm candidate at the same branch as the confirmed
rows — and `Bluerider ART X 連雲懷生《心間》Heartspace` (2026.10.28–12.31), held at a
different address ("連雲懷生展示中心") than the gallery's own Dunhua/微風廣場 branches —
flagged as a possible sub-venue/partner-space question rather than folded in unconditionally.
Shanghai (×2) and London branch items were excluded as off-venue, per standing practice.

**capitalart** (首都藝術中心 Capital Art Center) — 0 existing rows. **Reachable**, but the
page rendered as a near-blank splash with only copyright/social-link text — no exhibition
content extractable at this depth, consistent on both sides (no finding, no existing row).
Same limitation flavor as `doublesquare` (pass seven).

**unionart** (聯邦文教基金會／聯邦藝術中心) — 1 existing row (`凝視與存在：新銳寫實藝術家
聯展`, 2026.11.03–2027.01.03). **Reachable**, cross-confirmed by title match (own listing
titled it `新銳藝術家聯展：《凝視與存在》`, dated via ROC calendar `115/11/3-116/1/3`,
same dates once converted). A separate touring-exhibition item at Pingtung (final stop of
`2026聯邦藝術巡迴展`) was excluded as off-venue.

**axisgallery** (Axis Gallery, Instagram) — 0 existing rows. **Reachable**, but the bio
showed only a stale item (`《BODY!BODY!BODY!》李宸安個展`, 2026/10/16–2026/11/22, already
ended), and the post-grid links surfaced at this depth belonged to other accounts' tagged
posts rather than axisgallery's own feed — no current content confirmed, consistent with
0 existing rows (neither confirms nor contradicts).

**middleart** (米豆藝術空間, Instagram `the_middle_art_space`) — 1 existing row (`虛實殘影：
林哲志個展`, 2026.11.14–2027.01.09, currently running). **Reachable**, but neither the bio
(address/駐村 description only, no exhibition) nor the most recent post (a 2027 curatorial
open-call, not an exhibition — correctly excluded) surfaced this exhibition. **Existing row
not surfaced at the depth visited** — same pattern as `montue`/`soka_taipei`/`doublesquare`/
`maisonacme` (pass seven) and `panyu`/`waleyart` (pass eight), now extending to `middleart`.

**harvestart** (宏藝術 Harvest Art Gallery) — 1 existing row (`【磅礡山水】沈東榮個展`,
2026.11.16–2026.12.31). **Reachable** (Facebook). The most recent post found, dated
2026-12-02, is a **different** title — `繁星點點・萬物一體的精神圖景｜張培均個展` — not
matching the existing row and with no end date visible. Not treated as a contradiction;
recorded as a second, apparently-concurrent or newly-succeeding candidate pending
clarification, since the gallery may run more than one show/room at once.

**sunwayart** (Art Space藝術空間 / Sunway Art Space, Facebook) — 0 existing rows.
**Reachable**, but the page is explicitly a flexible rental venue ("flexible venue for art
exhibitions, seminars and pop ups") and its "注目のコンテンツ" (featured content) was all
dated 2023–2024 — stale, no current exhibition found, consistent with 0 existing rows.

**keepingart** (不斷藝術 Keeping Art) — 0 existing rows. **Reachable** (Instagram). Most
recent post: `Stratigraphic Stitches 沉積層`, Chao Tung Chen 陳肇彤 solo, 2026.08.22–11.28 —
already ended as of the check date. No current exhibition found, consistent with 0 rows.

**vaikuntha** (外琨塔 Vaikuntha 藝術中心) — 0 existing rows. **Reachable** (Instagram).
Most recent post: `《餘影．之間 – 李青芬攝影展》`, 11/6–11/15 — already ended. No current
exhibition found, consistent with 0 rows.

**mingshan** (名山藝術 Mingshan Art) — 1 existing row (`【名山藝術】萌獸呢喃：翁明哲2026
創作展`, 2026.11.21–2026.12.27). **Reachable**, cross-confirmed verbatim: the homepage's
explicit "當期展覽 Current Exhibition" banner showed `【台北館】11/21-12/27「萌獸呢喃：
翁明哲2026創作展」`.

**joyfulart** (琂樂堂 Joyful Art Gallery, Instagram) — 0 existing rows. **Reachable**.
Most recent post (11月18日) is an explicit between-exhibitions announcement
(`撤佈展公告` / "A new exhibition is in the works, stay tuned!") — a first-party
no-current-show confirmation, consistent with 0 rows. A pinned older post (lecture series,
2025) was correctly excluded as a non-exhibition event.

**hirohiro** (Hiro Hiro Art Space) — 1 existing row (`靉嘔版畫展：380–780nm`,
2026.11.14–2026.12.19, currently running). **Reachable**, but the seed URL
(`artemperor.tw/tidbits/20388`) is a single already-ended post (`游移的方式`,
2026-09-19–2026-10-25) about an **earlier, different** exhibition — the existing row's
current show postdates the seed source entirely. **Fifth instance of the
single-already-ended-post-as-seed pattern** (after `yitobia`/`yao`/`852art`/`yistar`), and
a clean independent confirmation that the seed is simply stale rather than wrong-venue.

**everharvest** (日升月鴻畫廊 Ever Harvest Art Gallery) — 1 existing row (`【愛染·湧泉】
許悔之的茶染畫`, 2026.12.19–2027.01.16). **Reachable**, cross-confirmed verbatim via the
dedicated exhibitions-listing page, which explicitly labeled it the next upcoming show
(current show at the time of the page's last update had already ended 2026-10-10).

**placeo** (PLACE O, Instagram) — 0 existing rows. **Reachable**. Bio states explicitly
"空間休息中🍵" (space resting) — a first-party no-current-show confirmation, consistent
with 0 rows.

**chensart** (陳氏藝術 Chens Art) — 1 existing row (`萬物感應 賈恩卡洛・東諾尼個展`,
2026.11.21–2027.01.30). **Reachable**, cross-confirmed verbatim, though the venue's own
site mislabeled this show "UPCOMING" (with an "Opening Event" dated 2026.12.05, i.e. the
check date itself) while its "CURRENT" section still showed an already-ended show
(2026.09.26–11.14) — a page-staleness/mislabeling note, not a contradiction.

**apollogallery** (阿波羅畫廊 Apollo Art Gallery, Instagram) — 1 existing row (`《牽纖
敘事・萬縷成章》沈佳玲個展`, 2026.10.24–2026.12.05). **Reachable**, cross-confirmed
verbatim; the show's run ends exactly on the check date.

**songshanairportgallery** (台北松山機場 / airport art space) — 1 existing row
(`療癒停靠站`, 2026.11.01–2027.01.31, currently running). **Reachable** at the seed URL
(`tsa.gov.tw`), but it is the generic airport homepage with **no link at all** found to
any gallery/exhibition section — a more severe wrong-depth case (no path found, not just
wrong depth), the same severity as `daxiagallery` (pass eight). The existing row is the
only evidence a current show exists; neither confirmed nor contradicted at this depth.
**Fourth instance of the wrong-depth seed-quality pattern overall** (`tnnua`,
`xinyingculture`, `daxiagallery`, now `songshanairportgallery`).

**kingcarchengde** (金車文藝中心) — 2 existing rows (`【陳寬睿 創作個展：落地之前】Chen
Kuang-Jui Solo Exhibition: Before It Lands`, 2026.10.23–2026.12.06; `【蔡尚孚 創作個展：
疊．加｛幕｝】Tsai Shang-Fu Solo Exhibition: Déjà｛Move｝`, 2026.10.23–2026.12.06).
**Reachable**, both cross-confirmed verbatim (own site shows `23.OCT → 6.DEC 2026`,
matching). Two more items on the same page are **not** in the existing data — two new
firm candidates: `Chen Yen-ting Solo Exhibition: A Glimmer of Light` (12.NOV–20.DEC 2026)
and `Alick Hu Solo Exhibition: Where I Quietly Remain` (12.NOV–20.DEC 2026).

**gallerydesol** (曜畫廊 Gallery de Sol) — 1 existing row (`「1111 project」——蜂築 / 尋找
一位詩人`, 2026.11.07–2026.12.06). **Reachable**, cross-confirmed by translated-title
match: the venue's own English listing titled it `1111 project: Wasp Script / In Search of
a Poet by YANG Wei-Lin`, dates `Nov 07 – Dec 06, 2026`, matching.

**alleyart** (巷藝術) — 0 existing rows. **Reachable** (Instagram). Bio states explicitly
"｜換展中｜" (between exhibitions) — a first-party no-current-show confirmation,
consistent with 0 rows. A 2027 open-call-for-submissions link was correctly excluded as
non-exhibition content.

**ntm** (國立臺灣博物館 National Taiwan Museum) — 0 existing rows, despite being a major
national institution with multiple branches (本館/古生物館/南門館/鐵道部園區).
**Reachable**, and unusually rich: the homepage's event calendar explicitly lists four
concurrently running special exhibitions with full dates — all **new firm candidates**:
`風落之地．眾聲成光——天主教來臺四百年特展` (2026-12-01–2027-08-29); `Tnunan 循物而返，
相繫共生：30+臺博藏品串起的南澳泰雅人群像` (2026-10-06–2027-02-26); `方寸福田—謝碧蓮女士
捐贈吉祥玉飾` (2026-07-08–2027-01-03); `時代的訊號：傳播技術與民主的攪動`
(2026-05-19–2027-02-21). None specify which physical branch, raising the same kind of
multi-branch attribution question noted for `huashan`/`songshan` (pass seven) — not
resolved here.

**tpac** (臺北表演藝術中心 Taipei Performing Arts Center) — 1 existing row (`「親．建築」
計畫：高德亮《晚風》`, 2025.07.24–2026.12.31). **Reachable**, cross-confirmed verbatim —
the venue's own site explicitly tags this item "展覽" (exhibition) amid an otherwise
performing-arts program (theatre, musicals, concerts). A second item, `破孤獨 — 鯨魚
部落` (2026-09-26–2027-01-20, free), is tagged "綜合" (mixed/general) rather than
"展覽" — **a new scope question**: whether ambiguously-tagged items at a primarily
performing-arts venue should be treated as exhibition candidates. Not added as a firm
candidate pending that call.

### Ninth-pass summary

- **12 new firm candidates with confirmed or partially confirmed dates**, across 7
  venues: `taishinart` (1, no end date), `tartch` (1), `getart` (1), `blueriderart` (2,
  one at a possibly-distinct sub-venue — see scope note), `harvestart` (1, possible
  second/concurrent show), `kingcarchengde` (2), `ntm` (4, branch unspecified).
- **9 venues with at least one verbatim or near-verbatim cross-confirmation** against
  existing rows: `tartch` (partial), `blueriderart` (partial), `unionart`, `mingshan`,
  `everharvest`, `chensart`, `apollogallery`, `gallerydesol`, `tpac` (partial).
- **1 seed confirmed stale via independent contradiction-free evidence**: `hirohiro`'s
  seed URL shows an older, already-ended show; the existing row's current show clearly
  postdates it. Fifth instance of the single-stale-post seed pattern.
- **1 new instance of the most severe wrong-depth seed flavor** (no path to the actual
  venue found at all): `songshanairportgallery`, same severity as `daxiagallery` (pass
  eight). Fourth wrong-depth seed-quality issue overall.
- **1 more "existing row not surfaced at the depth visited" venue**: `middleart`,
  joining `montue`/`soka_taipei`/`doublesquare`/`maisonacme`/`panyu`/`waleyart`.
- **3 more first-party no-current-show confirmations**: `joyfulart`, `placeo`, `alleyart`
  — bringing the running total of this pattern to 5 across all passes (with `yiyun` and
  `nunufineart` from earlier passes).
- **1 new scope question**: `tpac`'s ambiguously-tagged (`綜合`, not `展覽`) item, and more
  broadly whether a primarily performing-arts venue's occasional visual-art/installation
  programming should be tracked at all.
- **1 new sub-venue/off-venue question**: `blueriderart`'s `連雲懷生展示中心` item, held at
  a different address than the gallery's own branches.
- **1 unresolved possible-second-exhibition note**: `harvestart`'s most recent post names a
  different title than the existing tracked row, with overlapping/adjacent dates —
  not treated as a contradiction, flagged for a human look.
- **A methodology note on the batch-selection count**: the regex-based "unsampled venue"
  detection (used to pick this pass's batch) reported 42 remaining before this pass, but
  direct arithmetic against the eighth-pass running total (171 of 209 checked) implies
  only 38 truly remained. Grepping this file for all 25 of this pass's venue IDs before
  writing this section confirmed none had been checked in passes one through eight, so no
  venue was double-sampled this pass — the discrepancy is consistent with the detection's
  already-documented imperfection (occasional undercounting of prior passes), not a skipped
  venue, and is noted here only for the next pass's benefit.
- Combined with the first eight passes: **196 venues checked total** across all nine
  passes (out of 209 seeded), roughly **66 candidate titles raised** in total (several
  pending date or title confirmation), 7 unreachable/blocked-access venues of three
  distinct kinds (unchanged this pass), 5 single-stale-post seed-quality issues, 4
  wrong-depth seed-quality issues, 1 stale-but-live-page case, 3 stale-homepage cases, 1
  identity-mismatch venue with a clarifying data point, 13 open scope-adjacent questions,
  1 likely-stale existing row, 1 location-attribution question, 1 region-mismatch note, 5
  first-party no-show confirmations, 1 unresolved discrepancy (now 2, with `harvestart`'s),
  4 "not attempted, no seed source" venues with existing manual data, 7
  "existing row not surfaced at depth visited" venues. Roughly 13 of the 209 seeded venues
  remain unsampled (exact list to be re-derived at the start of a tenth pass, per the
  methodology note above).

## Tenth pass (17 venues, `checked_date` 2026-12-05/06, all 209 seeded venues now sampled)

Final batch, re-derived fresh via the same regex-based detection against this file
(confirmed to give a count consistent with direct arithmetic this time: 192 checked
before this pass, 17 remaining, 192+17=209). Batch: showartgallery, poma, ruomu,
shape-art, insian, linartprojects, neverland, mengjiao, nccu-art, ssairport, wakaoplot,
nowcoffee, tongli, inriver, acmeplusart, dactw, artjulia.

**showartgallery** (Show Art Gallery 三宅一秀藝術中心) — 1 existing row (`周成樑、蕭北辰
雙人展`, 2026.11.14–2026.12.14). **Reachable** (Facebook). Cross-confirmed: a post about
a visiting delegation mentioned the exhibition is still running, dated within the same
window, and tagged both artists' names (`#周成樑 #蕭北辰`), matching the existing row.

**poma** (POMA, Instagram) — 1 existing row (`觀看的懸置：化石風景 林希羽個展`,
2026.11.19–2026.12.20). **Reachable**, cross-confirmed verbatim: the bio explicitly states
the current exhibition, `觀看的懸置：化石風景 / Suspending the Gaze: Fossil Landscapes`,
`Nov 19 - Dec 20 2026`, matching exactly (the existing row supplies the artist's name).

**ruomu** (若木藝廊 Ruomu Gallery) — 0 existing rows. **Reachable**, confirmed no current
show: the dedicated exhibitions page lists every show (including the most recent,
Oct 17–Nov 29, 2026) under a "PAST" heading only, with nothing newer — a genuine gap
between exhibitions, consistent with 0 rows.

**shape-art** (SHAPE ART) — 1 existing row (`【常新—創作之後】`, 2026.10.10–2026.12.26,
currently running). **Blocked**: Cloudflare anti-bot challenge (HTTP 403, "Attention
Required"), the same flavor as other anti-bot-blocked venues in earlier passes. Neither
confirmed nor contradicted; the existing row is the only evidence a current show exists.

**insian** (印象畫廊 InSian Gallery) — 0 existing rows. **Reachable**. One new candidate,
dates incomplete: `主體的追尋與療癒—楊元寧個展《擁抱黑暗，喚醒光芒》`, start date
`2026-10-17` shown on the homepage, no end date found at this depth (no dedicated
exhibitions-listing page link found).

**linartprojects** (潮時藝術 LIN ART PROJECTS, Instagram) — 0 existing rows. **Reachable**.
Most recent exhibition found (`崔永嬿｜小獸漫步`, Taipei Art Week joint opening, ended
2026.11.14) is already over; no newer show found, consistent with 0 rows.

**mengjiao** (孟焦畫坊) — 0 existing rows. **Reachable**. The most recent past show
(`天空〜一期一会・愛之器〜張義明陶展`, 2026.11.17–11.29) has already ended; one new
upcoming candidate with full dates found on the homepage banner: `丹青磅礡見禪意~2026
陳明貴書畫展`, 2026.12.16–2026.12.31 — consistent with 0 current rows (a genuine gap).

**nccu-art** (政治大學藝文中心) — 1 existing row (`【遲滯】倪灝個展`,
2026.09.23–2026.12.23). **Reachable**, cross-confirmed: the dedicated exhibition pages
(intro essay + opening-event page) name the same artist (`倪灝` / Ni Hao) and the same
opening date (`2026.09.23`), though no overall title or end date was visible at this
pass's depth — the existing row supplies both.

**ssairport** (松山機場 / airport art space) — 1 existing row (`療癒停靠站`,
2026.11.01–2027.01.31). **Not attempted**: empty `sources` array in the seed. **Notable
data-integrity question**: this is the *same* title and *same* dates as the existing row
found under `songshanairportgallery` in pass nine — strong evidence the seed may contain
two `venue_id`s (`ssairport` and `songshanairportgallery`) for what is actually the same
physical venue (Taipei Songshan Airport's art space). Flagged for a human decision on
whether these should be merged; not resolved here.

**wakaoplot** (外口 WAKAO PLOT, via `nowstudio.tw` on Instagram) — 1 existing row (`成為
皇民之前－李佳泓個展`, 2026.11.15–2027.01.15). **Reachable**. The account's bio names the
umbrella program (`外口 WAKAO PLOT 城內街區藝文計畫`) and shows a currently running item
dated `11.15-01.15` — the same date range as the existing row, cross-confirmed by date
match even though the bio uses the program name rather than this edition's specific
exhibition title.

**nowcoffee** — 1 existing row (`What We Had to Lose 我們失去而活著`,
2026.11.09–2027.01.03). The seed's `source_url` for `nowcoffee` is identical to
`wakaoplot`'s (same `nowstudio.tw` Instagram account), but that account's visible content
at this depth only referenced the `wakaoplot`/`外口` program above, not this title —
**existing row not surfaced at the depth visited, and a likely seed-quality issue**
(shared/misattributed source URL between two distinct venue_ids), not a contradiction.

**tongli** (通利福 or similar — not independently confirmed) — 1 existing row (`【Mökillä
– 走進芬蘭的森林小木屋】Emmi Jormalainen 插畫展`, 2026.12.02–2026.12.13). **Not
attempted**: empty `sources` array, same pattern as `wocultural`/`ontheroad`/`yingcai`/
`space102`. Existing manual data already covers a current show.

**inriver** — 1 existing row (`蔽・隱現 洪郁喜｜陳廷彰聯展`, 2026.11.07–2026.12.09).
**Not attempted**: empty `sources` array, same pattern as above. Existing manual data
already covers a current show.

**acmeplusart** (Acme+Art 極美美學藝術) — 1 existing row (`【後視鏡】REARVIEW MIRROR`,
2026.12.03–2027.01.03). **Reachable** (artemperor.tw tidbit), cross-confirmed verbatim
including exact dates.

**dactw** (台灣數位藝術中心) — 1 existing row (`【意識之間】`, 2026.11.30–2026.12.24).
**Reachable** (artemperor.tw tidbit), cross-confirmed verbatim including exact dates.

**artjulia** (ART & JULIA / 千活藝術中心) — 1 existing row (`【留美旅法畫家 李萬全個展】
畫隨心走`, 2026.12.12–2026.12.27, not yet started as of the check date). **Reachable**,
but the homepage and dedicated exhibition page both still feature a *different*, earlier
show (`楊慶忠 油畫個展`, Ching-Chung Yang, no dates visible) — not a contradiction, since
the tracked show's start date (12/12) is still days away at the check date; the site
simply hasn't been updated to the upcoming show yet. A page-staleness note, not a
discrepancy.

### Tenth-pass summary

- **2 new candidates**, one with an incomplete date (no end date) and one with full
  dates: `insian` (`主體的追尋與療癒—楊元寧個展《擁抱黑暗，喚醒光芒》`, start
  2026-10-17 only) and `mengjiao` (`丹青磅礡見禪意~2026陳明貴書畫展`,
  2026.12.16–2026.12.31, upcoming).
- **7 venues with at least one strong cross-confirmation**: `showartgallery`, `poma`,
  `neverland`, `nccu-art`, `wakaoplot` (by date match, program name vs. specific title),
  `acmeplusart`, `dactw`.
- **1 genuine current gap confirmed** (0 rows, no current show found, consistent):
  `ruomu`, `linartprojects`.
- **1 blocked venue with an existing current-show row** (neither confirmed nor
  contradicted): `shape-art` (Cloudflare anti-bot challenge).
- **1 new data-integrity question, the most notable finding of this pass**: `ssairport`
  and `songshanairportgallery` (pass nine) carry the *same* exhibition title and dates —
  likely the same physical venue tracked under two separate seed `venue_id`s. Flagged for
  a human merge decision.
- **1 new seed-quality issue**: `nowcoffee`'s seed `source_url` is identical to
  `wakaoplot`'s, but the shared account's visible content only matches `wakaoplot`'s
  program, not `nowcoffee`'s distinct tracked exhibition — likely a misattributed or
  simply unposted source.
- **1 page-staleness note, not a contradiction**: `artjulia`'s site still features its
  outgoing show rather than the tracked upcoming one (which hadn't started yet as of the
  check date).
- **3 more "not attempted, no seed source" venues with existing manual data**: `tongli`,
  `inriver`, and `ssairport` (counted separately above for its duplicate-venue flag) —
  bringing this pattern's running total to 6 clean instances (`wocultural`, `ontheroad`,
  `yingcai`, `space102`, `tongli`, `inriver`) plus `ssairport` as a 7th, special case.
- **An incidental privacy note, not a #153 finding**: the same Messenger chat-panel
  leakage noted in passes seven and nine recurred again while reading `showartgallery`'s
  Facebook page (automated digest messages addressed to the project's own account). Not
  copied into either file, noted here only for transparency.
- **All 209 seeded venues have now received a disposition across ten passes** — every
  one was triaged into exactly one of the outcome buckets below; this is a completeness
  claim about *inventory disposition* (every seed venue was looked at and assigned an
  outcome), not a claim that every venue was independently verified to the same depth
  or that every source page was read to its full extent. Several outcomes below are
  themselves explicitly "unconfirmed"/"pending subpage check"/"neither confirmed nor
  contradicted" — those stay open questions, not settled facts, and are carried forward
  as such rather than counted as verified. Combined total: **209 of 209 dispositioned**,
  roughly **68 candidate titles raised** in total across all passes (several pending
  date or title confirmation — see the candidate review table in
  `docs/discovery/source-sample-evidence-153-candidates.md` for the per-title status),
  8 unreachable/blocked-access
  venues of three distinct kinds, 5 single-stale-post seed-quality issues, 4 wrong-depth
  seed-quality issues, 1 stale-but-live-page case, 3 stale-homepage cases, 1
  identity-mismatch venue with a clarifying data point, 1 new duplicate-venue-id question
  (`ssairport`/`songshanairportgallery`), 1 new shared/misattributed-source-url issue
  (`nowcoffee`/`wakaoplot`), 14 open scope-adjacent questions total, 1 likely-stale
  existing row, 1 non-Taiwan-venue exclusion (`clab`'s `未來博物館學：亞非神經網絡` — see
  below), 1 location-attribution question, 1 region-mismatch note, 5 first-party
  no-show confirmations, 2 unresolved discrepancies, 6 clean "not attempted, no seed
  source" venues with existing manual data plus 1 special duplicate-venue case, 7
  "existing row not surfaced at depth visited" venues (now 8 counting `nowcoffee`). No
  venue in the 209-seed list remains un-dispositioned; all further #153 work from here is
  resolution of the accumulated questions, not further sampling.

- **Exclusion, independently re-verified 2026-12-06**: `clab`'s candidate
  `未來博物館學：亞非神經網絡` (2026.09.17 – 2027.03.14, first raised in the "New
  candidate" list above) is **excluded from this project's candidate pool**. `clab`'s
  own page (`https://clab.org.tw/whats-on`) lists this activity, but its own venue line
  directly beneath the title reads "韓國釜山市立美術館 三樓第一展覽室" (Busan Museum of
  Art, South Korea, 3rd floor, 1st exhibition room) — the exhibition is physically held
  in South Korea, not at `clab`'s Taipei site or anywhere else in Taiwan. This project
  tracks Taiwan exhibitions by their actual physical venue, not by which Taiwan
  organization promotes or co-organizes an activity held elsewhere (the same principle
  already applied to `2026聯邦藝術巡迴展`, excluded earlier in this file as off-venue).
  `clab`'s own existing row (`繞一下：2026 CREATORS 年度展覽`, confirmed matching, held at
  `clab` itself) is unaffected.

## Follow-up resolutions (2 of several pending items, `checked_date` 2026-12-05/06)

Two small, mechanical follow-ups from the "pending" list (not scope judgment calls):

**aki** (AKI Gallery) — recheck of the pass-six discrepancy. The existing row's show
(`【Beneath the Human】北川宏人、中澤瑞季`, 2026.12.05–2027.01.30) was flagged in pass six
as "stated to open today" with no matching show visible on the venue's own site at that
time. Today (the check date) **is** that stated opening date, and the venue's own
Exhibitions listing **still** shows nothing newer than `她與她` (ended 2026.11.14) and
`ART TAIPEI 2026` (29 Oct–2 Nov 2026) — no trace of the new show, even on its stated
opening day itself. This upgrades the finding from "page may simply be lagging" to "the
show is absent from the venue's own site on its own stated opening date" — still not
enough to call it wrong (the gallery may post later in the day, or the date could be
off), but a stronger discrepancy than previously recorded.

**carp** (鯉魚Carp Gallery) — resolved. The pass-five ambiguity (today's post title
`「他遲鈍，也不聰明」'He's slow and not smart'` looked possibly like a separate show) is
resolved by reading the full post: it is a short poem, and the post's own details block
explicitly names `展出藝術家 Artist: 李傑 Lee Kit`, `展出日期 Date: 2026.11.07–12.20`,
matching the existing row exactly. **Verbatim cross-confirmation**, not a new candidate —
the quoted lines are part of the work's poetic framing, not a sub-title.
