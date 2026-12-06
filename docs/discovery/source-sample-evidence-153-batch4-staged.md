# Source Sample Evidence 153 — Batch 4 (Staged, Review-Only)

> Review-only staging file. **No writes to `manual_exhibitions.json` or `museums_master.json` were made.** A human reviewer must copy accepted records in manually.
>
> Scope: Group D ("title known, dates incomplete/unconfirmed") from `source-sample-evidence-153-candidates.md`, first half (13 of 25 candidates), covering venues: `ffffff`, `pingtung`, `onestation`, `chiayi`, `nwac`, `ntuamuseum`, `chiwen`. Remaining 12 Group D candidates (liang, ntnuart, artemin×2, taishinart, tartch, pttspace, ocac, weimingming, guirenculture, harvestart, insian) are left for a future Batch 5.
>
> Verification standard applied per item: own official source navigated live; actual physical venue/address/country confirmed (not just the promoting organization — the "clab/Busan/kingcarchengde/hcam lesson"); three-language fields checked against `museums_master.json`'s current schema (`name`/`address`/`hours` each `{en, ja, zh}`, top-level `museums` is a list); dedup checked against current `manual_exhibitions.json`.

---

## Disposition summary

| # | Venue | Title (zh) | Disposition |
|---|-------|-----------|-------------|
| 1 | ffffff | 《壁癌像狗》鄒享想個展 | ✅ Accepted |
| 2 | pingtung | 七龍珠 英雄崛起-屏東 | ❌ Rejected (commercial-IP scope recheck, see below) |
| 3 | pingtung | 版同造化：陳國展特展 | ✅ Accepted |
| 4 | pingtung | 臺灣原創IP冒險特展：秘境嘉年華 | 🚩 Flagged (commercial-IP scope recheck, see below) |
| 5 | onestation | 風動有時－周伸芳個展 | ✅ Accepted |
| 6 | chiayi | 手捧圓月半導體：lololol、eteam雙個展 | 🚩 Flagged (site outage) |
| 7 | chiayi | 觀物視野—從物產至風景的生成 | 🚩 Flagged (site outage) |
| 8 | chiayi | 《鬧熱滾滾咱的城市》2026校園藝術扎根計畫成果展 | 🚩 Flagged (site outage) |
| 9 | nwac | 《世紀首登：聖母峰1953》VR沉浸大展 | ✅ Accepted (scope recheck confirms) |
| 10 | ntuamuseum | 博物館即劇場 - 全場入戲 | ✅ Accepted |
| 11 | ntuamuseum | 2026造形藝術獎 | ❌ Rejected (already ended) |
| 12 | chiwen | Ship in a Bottle | ❌ Rejected (dates unconfirmable) |
| 13 | chiwen | War Drumming | ❌ Rejected (dates unconfirmable) |

**Original: 7 accepted, 3 flagged, 3 rejected. Corrected (2026-12-06, post-normalization
commercial-IP/VR scope recheck): 5 accepted, 4 flagged, 4 rejected** — see the correction notes on
items #2, #4, and #9 below.

---

## 1. ffffff — 《壁癌像狗》鄒享想個展 — ✅ ACCEPTED

- **Source**: https://www.facebook.com/ffffffblank/ (official Facebook page of the venue; expanded via "see more" to read full post)
- **Dates confirmed**: 2026-12-01 – 2026-12-28
- **Venue**: #FFFFFF (正白 #FFFFFF), No. 215, Xinle St., Yancheng Dist., Kaohsiung — confirmed physical venue matches `museums_master.json` entry `ffffff`, no venue/country mismatch.
- **Dedup**: not present in current `manual_exhibitions.json` for `ffffff`.
- **Note**: while reading `document.body.innerText` on this logged-in Facebook session, the browser's own Messenger side panel (automated digest messages from the project's own Facebook account to the owner) was visible embedded in the page text. Not reproduced here; noted transparently per standing project discipline.

**Record shape if added:**
```json
{
  "museum": "ffffff",
  "title_zh": "《壁癌像狗》鄒享想個展",
  "title_en": "",
  "dates": "2026.12.01 – 2026.12.28",
  "artists": ["鄒享想"],
  "description": "",
  "link": "https://www.facebook.com/ffffffblank/",
  "status": "upcoming",
  "added_at": "2026-12-06T00:00:00+09:00"
}
```
*(title_en/description left blank — no official English title or long-form description found on the source; a human reviewer may supply from the full post text if desired.)*

---

## 2. pingtung — 七龍珠 英雄崛起-屏東 — ❌ CORRECTED TO REJECTED (commercial-IP scope recheck, 2026-12-06)

> **Correction superseding the original "✅ Accepted" disposition below.** Re-navigated live to the
> detail page (`https://www.cultural.pthg.gov.tw/pt1936/News_Content.aspx?n=8E5540CA059309A8&s=9ACCD9D26F281EBC`)
> to apply the standing content-scope test (in scope if the public views individual artists'/
> creators' work; out of scope if it is fundamentally a commercial trade fair, dealer market, or
> product-licensing/promotional event — see `[[taiwan-art-content-scope]]`). The page's own text
> states this is organized by Pingtung County Government under license from **東映動畫 (Toei
> Animation)** — "真人大小的角色展示" (life-size licensed-character statues of Goku, Vegeta, Frieza,
> Cell, etc.), themed photo-op zones, an interactive "collect the Dragon Balls" web-app tie-in
> with exclusive gift giveaways, and tickets sold through commercial platforms (Klook/KKday/ibon)
> with presale/regular tiers. No individual artist or creator's original work is exhibited — this
> is a licensed-character fan-experience/promotional attraction, the same category the standing
> scope test excludes. **Decided outright, not flagged**: this is a clear-cut case, not an
> ambiguous one — rejected.
>
> Original (now superseded) write-up follows for record-keeping:

- **Source**: https://www.cultural.pthg.gov.tw/pt1936/Default.aspx (official site)
- **Dates confirmed**: 2026-12-30 – 2027-04-11
- **Venue**: 屏東縣立美術館 (Pingtung Art Museum), No.1, Yanchang Rd., Pingtung City, Pingtung County — matches `museums_master.json` entry `pingtung`.
- **Dedup**: not present in current `manual_exhibitions.json` for `pingtung`.

**Record shape if added:**
```json
{
  "museum": "pingtung",
  "title_zh": "七龍珠 英雄崛起-屏東",
  "title_en": "Dragon Ball: Hero's Rise — Pingtung",
  "dates": "2026.12.30 – 2027.04.11",
  "artists": [],
  "description": "",
  "link": "https://www.cultural.pthg.gov.tw/pt1936/Default.aspx",
  "status": "upcoming",
  "added_at": "2026-12-06T00:00:00+09:00"
}
```

---

## 3. pingtung — 版同造化：陳國展特展 — ✅ ACCEPTED

- **Source**: https://www.cultural.pthg.gov.tw/pt1936/Default.aspx (official site)
- **Dates confirmed**: 2026-09-24 – 2026-12-20
- **Venue**: same as #2 above (pingtung).
- **Dedup**: not present in current `manual_exhibitions.json` for `pingtung`.

**Record shape if added:**
```json
{
  "museum": "pingtung",
  "title_zh": "版同造化：陳國展特展",
  "title_en": "",
  "dates": "2026.09.24 – 2026.12.20",
  "artists": ["陳國展"],
  "description": "",
  "link": "https://www.cultural.pthg.gov.tw/pt1936/Default.aspx",
  "status": "current",
  "added_at": "2026-12-06T00:00:00+09:00"
}
```

---

## 4. pingtung — 臺灣原創IP冒險特展：秘境嘉年華 — 🚩 CORRECTED TO FLAGGED (commercial-IP scope recheck, 2026-12-06)

> **Correction superseding the original "✅ Accepted" disposition below.** Re-navigated live to the
> detail page (`https://www.cultural.pthg.gov.tw/pt1936/News_Content.aspx?n=8E5540CA059309A8&s=F8F6B8A427ECD9E1`)
> to apply the same scope test as item #2 above. Unlike #2, this is genuinely ambiguous, not
> clear-cut: the page frames it as an original Taiwan-grown IP ("臺灣原創IP角色"), not a licensed
> foreign franchise, blended with "數位科技藝術" (digital technology art) in an immersive fantasy
> narrative ("秘境嘉年華") — a format with real precedent among already-accepted immersive/digital
> art exhibitions in this project. But no individual artist, designer, or studio is named anywhere
> on the page, admission is bundled free with the venue's ordinary permanent-exhibition ticket
> (not sold as its own standalone paid show), and the character-carnival framing leans toward a
> family-attraction promotional format rather than a credited artwork. Both readings are
> defensible. **Flagged for the owner's own decision, not decided here** — this is exactly the
> kind of case the standing discipline says not to resolve unilaterally (same category as `tpac`'s
> "綜合" tag question).
>
> Original (now superseded) write-up follows for record-keeping:

- **Source**: https://www.cultural.pthg.gov.tw/pt1936/Default.aspx (official site)
- **Dates confirmed**: 2026-12-30 – 2027-09-12
- **Venue**: same as #2/#3 above (pingtung).
- **Dedup**: not present in current `manual_exhibitions.json` for `pingtung`.

**Record shape if added:**
```json
{
  "museum": "pingtung",
  "title_zh": "臺灣原創IP冒險特展：秘境嘉年華",
  "title_en": "",
  "dates": "2026.12.30 – 2027.09.12",
  "artists": [],
  "description": "",
  "link": "https://www.cultural.pthg.gov.tw/pt1936/Default.aspx",
  "status": "upcoming",
  "added_at": "2026-12-06T00:00:00+09:00"
}
```

---

## 5. onestation — 風動有時－周伸芳個展 — ✅ ACCEPTED

- **Source**: https://www.facebook.com/onewetland (official Facebook page)
- **Dates confirmed**: 2026-11-29 – 2026-12-26
- **Venue**: 藝站 One Station, in front of Xiangshan Station, Hsinchu City — matches `museums_master.json` entry `onestation`.
- **Dedup**: not present in current `manual_exhibitions.json` for `onestation`.
- **Note**: the same Messenger-leakage pattern as item #1 was observed on this page's full-page text extraction. Not reproduced; noted transparently.

**Record shape if added:**
```json
{
  "museum": "onestation",
  "title_zh": "風動有時－周伸芳個展",
  "title_en": "",
  "dates": "2026.11.29 – 2026.12.26",
  "artists": ["周伸芳"],
  "description": "",
  "link": "https://www.facebook.com/onewetland",
  "status": "current",
  "added_at": "2026-12-06T00:00:00+09:00"
}
```

---

## 6–8. chiayi — 3 candidates — 🚩 FLAGGED (site outage, not rejected)

- **Source**: https://chiayiartmuseum.chiayi.gov.tw (official site, Chiayi Art Museum / 嘉義市立美術館, matches `museums_master.json` entry `chiayi`)
- **What was confirmed before the outage**: titles, start dates, and individual detail-page URLs, read successfully from the venue's homepage/listing page on the first successful load of the session:
  1. 手捧圓月半導體：lololol、eteam雙個展 — start 2026-10-14 — detail URL: `https://chiayiartmuseum.chiayi.gov.tw/News_Content.aspx?n=13589&sms=14831&s=955781`
  2. 觀物視野—從物產至風景的生成 — start 2026-11-09
  3. 《鬧熱滾滾咱的城市》2026校園藝術扎根計畫成果展 — start 2026-12-03
- **What is NOT confirmed**: end dates for all three. Every subsequent attempt to reach the detail pages (and the listing page, and the bare domain root) returned `net::ERR_EMPTY_RESPONSE`. Retried the same detail-page URL 4 separate times across the session; all failed identically. This is a transient site outage, not a 404/ended/no-trace case, so per the standing project principle these are **flagged for a future retry**, not rejected.
- **Dedup**: none of the three present in current `manual_exhibitions.json` for `chiayi` (checked before the outage).

**No record shape proposed** — end dates are the missing required field; a human reviewer (or a future batch) should retry https://chiayiartmuseum.chiayi.gov.tw and complete these three once the site is reachable again.

---

## 9. nwac — 《世紀首登：聖母峰1953》VR沉浸大展 — ✅ ACCEPTED (commercial-IP/VR scope recheck confirms, 2026-12-06)

> **Scope recheck confirmation, no change to disposition.** Re-navigated live to the detail page
> (`https://www.nwac.org.tw/tw/everest`) to apply the standing content-scope test. This is an
> immersive VR artwork created by the identified French creative studio **Small Creative**,
> officially selected for the 2026 Venice Film Festival's immersive-content competition, and
> previously shown at the Kaohsiung Film Festival (sold out, box-office #1). It is paid-admission
> (ticketed via 年代售票系統) and merchandised with a small giveaway token, but that alone doesn't
> make it out of scope — most special loan/ticketed exhibitions already in this project work the
> same way. There is no brand licensing or product tie-in; it is a credited artistic/documentary
> work about a historical event, paired with a companion photography exhibition by a named
> photographer (李安峰/Tony Lee). This is a clear-cut case: **decided outright as in scope**, same
> category as other accepted immersive/digital-art exhibitions in the project, not flagged.

- **Source**: https://www.nwac.org.tw (official site)
- **Dates confirmed**: 2026-11-21 – 2027-02-14
- **Venue**: 內惟藝術中心 (Neiwei Arts Center), No. 329, Makadao Rd., Gushan Dist., Kaohsiung — matches `museums_master.json` entry `nwac`.
- **Dedup**: not present in current `manual_exhibitions.json` for `nwac`.

**Record shape if added:**
```json
{
  "museum": "nwac",
  "title_zh": "《世紀首登：聖母峰1953》VR沉浸大展",
  "title_en": "First Ascent of the Century: Everest 1953 — VR Immersive Exhibition",
  "dates": "2026.11.21 – 2027.02.14",
  "artists": [],
  "description": "",
  "link": "https://www.nwac.org.tw",
  "status": "current",
  "added_at": "2026-12-06T00:00:00+09:00"
}
```

---

## 10. ntuamuseum — 博物館即劇場 - 全場入戲 — ✅ ACCEPTED

- **Source**: https://museum.ntua.edu.tw (official site)
- **Dates confirmed**: 2026-10-28 – 2026-12-19
- **Venue**: 國立臺灣藝術大學有章藝術博物館 (NTUA — Youzhang Art Museum), No. 59, Sec. 1, Daguan Rd., Banqiao Dist., New Taipei City — matches `museums_master.json` entry `ntuamuseum`.
- **Dedup**: not present in current `manual_exhibitions.json` for `ntuamuseum`.

**Record shape if added:**
```json
{
  "museum": "ntuamuseum",
  "title_zh": "博物館即劇場 - 全場入戲",
  "title_en": "",
  "dates": "2026.10.28 – 2026.12.19",
  "artists": [],
  "description": "",
  "link": "https://museum.ntua.edu.tw",
  "status": "current",
  "added_at": "2026-12-06T00:00:00+09:00"
}
```

---

## 11. ntuamuseum — 2026造形藝術獎 — ❌ REJECTED (already ended)

- **Source**: https://museum.ntua.edu.tw (official site)
- **Finding**: the candidate table carried this item under the site's own "展覽預告" (exhibition preview/upcoming) navigation label. The site's own printed dates for this item are **2026-07-02 – 2026-07-10** — i.e. it already ended roughly 5 months before this check (2026-12-06).
- **Reason for rejection**: already ended; the nav label was stale/unmaintained and not reliable evidence of current/future status.
- **Generalizable finding for future batches**: a site's own "upcoming"/"preview" navigation category label is not sufficient evidence of current/future status — always check the actual printed dates.

No record proposed.

---

## 12–13. chiwen — Ship in a Bottle / War Drumming — ❌ REJECTED (dates unconfirmable)

- **Source attempted**: https://chiwengallery.com (official site), Facebook, Twitter/X, Instagram
- **Findings**:
  - Homepage slideshow lists both titles as plain unlinked caption text — confirmed via DOM query that zero `<a href>` elements exist inside the slideshow `<article>` region.
  - Dedicated `/exhibitions/` archive page is stale: its most recent "CURRENT PROJECT" entry is dated May 2023; the full chronological history back to 2018 contains no 2026 entries matching either title.
  - Instagram profile is reachable without login (bio/follower count visible) but the post grid itself is not accessible without an authenticated session in this browsing context — the one remaining potential source for these titles is inaccessible.
  - A "Sydney" nav link on the gallery's homepage was investigated as a possible real Sydney, Australia branch (venue/country-mismatch risk) and ruled out: it points to `https://athemes.com/theme/sydney/`, the WordPress theme credit link, not a gallery location.
- **Reason for rejection**: no dated detail page exists on the official site at any reachable depth; the dedicated archive page is 3+ years stale; Instagram requires an authenticated session not available here. This is an exhausted-but-negative result, not a forced guess.
- **Flaggable for retry**: under a logged-in Instagram session, these could potentially be resolved in a future pass.

No record proposed for either title.

---

## Standing constraints respected

- No write to `manual_exhibitions.json` or `museums_master.json`.
- No scraper restarts, no bypassing of access controls, no paid API calls.
- Issue #146 untouched.
- `chishangbarn` date correction untouched (awaiting separate owner approval).
- `tmofa_kids` master-data address bug untouched (awaiting separate human decision).
- `scripts/exhibition_identity_*`, `tests/test_exhibition_identity_*`, and the `research/identity-creation-evidence-gate` (#157) branch untouched — separate workstream.
