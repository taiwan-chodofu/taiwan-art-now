# #153 — Stratified public-source sample: evidence log

**Update, same day, second pass (19 more venues checked, `checked_date` 2026-12-05):**
see "## Second pass" near the end of this file for that round's table and findings. The
sections below this line are the original first-pass write-up, unchanged.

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
confirmed matching). Plus one not yet in `manual_exhibitions.json`:
- **New candidate**: `未來博物館學：亞非神經網絡`, **2026.09.17 – 2027.03.14**, same page.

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
