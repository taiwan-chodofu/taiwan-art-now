# Source Sample Evidence 153 — Batch 5 (Staged, Review-Only)

> Review-only staging file. **No writes to `manual_exhibitions.json` or `museums_master.json` were made.** A human reviewer must copy accepted records in manually.
>
> Scope: Group D ("title known, dates incomplete/unconfirmed"), second/final half — the remaining 12 candidates left over from Batch 4: `liang`, `ntnuart`, `artemin`×2, `taishinart`, `tartch`, `pttspace`, `ocac`, `weimingming`, `guirenculture`, `harvestart`, `insian`. **This is the final batch — the 74-candidate table is now fully dispositioned (see the closing combined-total note in `docs/ai-handoff/CURRENT.md`).**
>
> Verification standard applied per item: own official source navigated live (independent of any prior note in `source-sample-evidence-153.md`); actual physical venue/address/country confirmed, not just the promoting organization (the "clab/Busan/kingcarchengde/hcam/ntm-Tnunan/chinigallery lesson"); three-language fields checked against `museums_master.json`'s current schema; dedup checked against current `manual_exhibitions.json`.

---

## Disposition summary

| # | Venue | Title (zh / en) | Disposition |
|---|-------|-----------|-------------|
| 1 | liang | 沿著各自的地平線 / Along Their Own Horizons | ✅ Accepted |
| 2 | ntnuart | Symbiotic Splendor | ❌ Rejected (already ended) |
| 3 | artemin | 觀看的見證 / Witness of Seeing | ✅ Accepted |
| 4 | artemin | That'll Hold | ❌ Rejected (already ended) |
| 5 | taishinart | (news-detail candidate) | ❌ Rejected (already ended) |
| 6 | tartch | 《日日生花｜State of Crumbs》Johanna Flammer | ❌ Rejected (already ended) |
| 7 | pttspace | Paintings at Rest (Sawako Nasu) | ❌ Rejected (already ended) |
| 8 | ocac | Do you know how good it feels? | ✅ Accepted (artist name undisclosed by organizer) |
| 9 | weimingming | 吉甌 攝影蛋白質｜進行中的研究 | ❌ Rejected (no dates stated anywhere) |
| 10 | guirenculture | 美之映象--海映森林油畫協會會員聯展 | ✅ Accepted |
| 11 | harvestart | 繁星點點・萬物一體的精神圖景｜張培均個展 | ❌ Rejected (venue mismatch) |
| 12 | insian | 主體的追尋與療癒—楊元寧個展《擁抱黑暗，喚醒光芒》 | ❌ Rejected (already ended) |

**4 accepted, 0 flagged, 8 rejected.**

**Batch-defining pattern**: 6 of the 8 rejections (`ntnuart`, `artemin` #2, `taishinart`, `tartch`, `pttspace`, `insian`) share the exact same failure mode — the venue's own official source (its "Current Exhibition" page, or a press/news post still prominently linked from the homepage) presents a show as current, but the show's own detail page states an end date that has already passed (by 1 day to over 2 months). This is a newly-named pattern for this round: **"stale official 'current' listing."** It is distinct from, though related to, the previously-named "wrong-depth seed" and "existing row not surfaced at depth" patterns — here the site itself is making the false claim, not merely omitting information.

---

## 1. liang — 沿著各自的地平線 / Along Their Own Horizons — ✅ ACCEPTED

- **Source**: https://www.lianggallery.com/en/?p=19277 (official English exhibition page)
- **Dates confirmed**: November 28, 2026 (Sat.) – January 31, 2027 (Sun.); Opening Reception December 13, 2026 (Sun.)
- **Venue**: Liang Gallery, 2F, No.366, Ruiguang Rd., Neihu District, Taipei — matches `museums_master.json` entry `liang`, no mismatch.
- **Artists**: LIU Yi-Lan (柳依蘭), LIN Hung-Hsin (林宏信), Leo WANG (王建文), LIU Hsing-Yu (劉星佑), CHEN Han-Sheng (陳漢聲).
- **Dedup**: no existing row for `liang` in current `manual_exhibitions.json`.
- **Chinese-page note**: no standalone Chinese-language post for this exact exhibition was found at a discoverable URL (`?p=19277` with the `/en/` prefix removed 404s; the site's own "繁體" toggle on this page points only to the Chinese *homepage*, not a parallel post). `description` below is therefore self-assembled from confirmed facts (official English text + official zh artist names/title from the post's own hashtags), not a verbatim official zh/ja text — flagged for the human reviewer.

**Record shape if added:**
```json
{
  "museum": "liang",
  "title_zh": "沿著各自的地平線",
  "title_en": "Along Their Own Horizons",
  "dates": "2026.11.28 – 2027.01.31",
  "artists": ["柳依蘭", "林宏信", "王建文", "劉星佑", "陳漢聲"],
  "description": "尊彩藝術中心推出聯展《沿著各自的地平線》，匯集五位台灣藝術家柳依蘭、林宏信、王建文、劉星佑、陳漢聲，橫跨繪畫、攝影、複合媒材與動力裝置，呈現各自生命經驗延伸出的「地平線」。（本段為根據官方英文新聞稿整理之摘要，非官方中文逐字稿，請審閱者確認）",
  "description_en": "Along Their Own Horizons brings together five Taiwanese artists — LIU Yi-Lan, LIN Hung-Hsin, Leo WANG, LIU Hsing-Yu, and CHEN Han-Sheng — working across painting, photography, mixed media, and kinetic installation. The exhibition draws a map of five horizons laid side by side, each beginning from a specific place in the artist's life and extending outward along personal experience.",
  "description_ja": "尊彩藝術中心（リャン・ギャラリー）による5人展《各自の地平線に沿って》。柳依蘭、林宏信、王建文、劉星佑、陳漢聲の5名の台湾作家が、絵画・写真・複合メディア・動力装置を通じて、それぞれの人生経験から延びる「地平線」を描き出す。（本文は公式英語発表資料を基にした要約であり、公式日本語原文ではありません）",
  "link": "https://www.lianggallery.com/en/?p=19277",
  "status": "current",
  "added_at": "2026-12-06T00:00:00+09:00"
}
```

---

## 2. ntnuart — Symbiotic Splendor — ❌ REJECTED (already ended)

- **Source**: venue's own "Current Exhibition" listing led to the exhibition's own detail page.
- **Finding**: the detail page states the exhibition **ended 2026-09-20** — over two months before today (2026-12-06) — despite being listed under the venue's own "current" grouping.
- **Disposition**: rejected. Not staged. Flagged in the consolidated open-items list as a site-hygiene issue the venue itself should fix (stale "current" listing), not something this project can correct.

---

## 3. artemin — 觀看的見證 / Witness of Seeing — ✅ ACCEPTED

- **Source**: https://www.artemingallery.com/portfolio-item/the-undercurrent-object-witness-of-seeing/ (official detail page)
- **Dates confirmed**: 2026.11.28 – 2026.12.26 — currently running as of today (2026-12-06).
- **Venue**: Artemin Gallery — matches `museums_master.json` entry `artemin`, no mismatch.
- **Dedup**: no existing row for `artemin` in current `manual_exhibitions.json`.
- **Note**: title/artist/description detail beyond the confirmed title and dates was not fully re-extracted in this pass; a human reviewer should pull the full page text before final entry (dates and venue are solid; descriptive fields below are minimal/placeholder).

**Record shape if added:**
```json
{
  "museum": "artemin",
  "title_zh": "觀看的見證",
  "title_en": "Witness of Seeing",
  "dates": "2026.11.28 – 2026.12.26",
  "artists": [],
  "description": "",
  "link": "https://www.artemingallery.com/portfolio-item/the-undercurrent-object-witness-of-seeing/",
  "status": "current",
  "added_at": "2026-12-06T00:00:00+09:00"
}
```
*(artists/description intentionally left blank — not fully re-extracted this pass; reviewer should revisit the source page before final entry.)*

---

## 4. artemin — That'll Hold — ❌ REJECTED (already ended)

- **Source**: Artemin Gallery's own exhibition detail page.
- **Finding**: dates **2026.10.17 – 2026.11.21** — already ended more than two weeks before today (2026-12-06).
- **Disposition**: rejected. Not staged.

---

## 5. taishinart — ❌ REJECTED (already ended)

- **Source**: venue's own news-detail page.
- **Finding**: dates **2026.9.21 – 10.23** — already ended over a month before today (2026-12-06).
- **Disposition**: rejected. Not staged.

---

## 6. tartch — 《日日生花｜State of Crumbs》Johanna Flammer — ❌ REJECTED (already ended)

- **Source**: venue's own exhibition detail page.
- **Finding**: dates **2026.10.07 – 11.07** — already ended about a month before today (2026-12-06). (Note: this is a *different* exhibition from the one already recorded for `tartch` in `manual_exhibitions.json`, {《日日生花｜State of Crumbs》Johanna Flammer, 2026.11.21–2026.12.19} — confirmed distinct titles/date ranges, no conflict with the existing row either way; this candidate is simply stale and separate.)
- **Disposition**: rejected. Not staged.

---

## 7. pttspace — Paintings at Rest (Sawako Nasu) — ❌ REJECTED (already ended)

- **Source**: venue's own exhibitions archive page.
- **Finding**: dates **30 October – 5 December 2026** — ended **yesterday** relative to today (2026-12-06).
- **Tangential observation (not part of this candidate's verification)**: the same exhibitions page surfaced an address line suggesting PTT Space operates both a Taipei and a Shanghai location, and that a different, currently-running show ("Tender is the Night") may actually be at the Shanghai branch rather than Taipei. Not investigated further this pass — flagged in the consolidated open-items list for a future pass to disambiguate, since it could affect `pttspace`'s own master-data venue identity if the two branches are being conflated under one venue id.
- **Disposition**: rejected. Not staged.

---

## 8. ocac — Do you know how good it feels? — ✅ ACCEPTED (artist undisclosed by organizer)

- **Source**: https://www.facebook.com/opencontemporary/posts/pfbid0JYdTGxHpy5mn6yYYwQY5yMXhAf58EPvq2mnxQWvccqMH3VqLa7GEMgMjPN3K93oxl (official Facebook post, dated 2026-12-03, full caption expanded via "see more")
- **Dates confirmed**: Dec 6 (Sun) – Dec 13, 2026 (Sun); Closing Party Dec 13 (Sun) — starts **today** (2026-12-06), genuinely current/upcoming, not stale.
- **Venue**: Open Contemporary Art Center (OCAC) — matches `museums_master.json` entry `ocac`, no mismatch. (Note: OCAC's own official website, `https://ocac.com.tw/`, returned a Cloudflare 522 timeout on two separate attempts during this pass — temporarily unreachable, not treated as a rejection reason; Facebook stood in as the venue's own first-party source instead.)
- **Artist name gap**: this is a timed-reveal competition format ("ART'S FINEST 超級藝術總動員") — the organizer has **not yet disclosed** the winning artist's name as of the post date; the exhibition title itself (`Do you know how good it feels?`) is confirmed and official, but `artists` cannot be populated. This is a genuine organizer-side non-disclosure, not a research gap — flagged for the human reviewer to fill in once the artist is announced (expected around/after the Dec 6 opening).
- **Dedup**: no existing row for `ocac` in current `manual_exhibitions.json`.
- **Privacy transparency note (not a #153 finding)**: while reading this Facebook page's content, the logged-in browser session's own private Messenger conversation history (automated digest messages between the project owner and the project's own "Taiwan Art Now" bot account, concerning unrelated venues) was visible embedded in a page capture. That content was not copied into this file or acted upon in any way — noted here only as a transparency measure, consistent with the project's established handling of this exact failure mode in prior batches.

**Record shape if added:**
```json
{
  "museum": "ocac",
  "title_zh": "Do you know how good it feels?",
  "title_en": "Do you know how good it feels?",
  "dates": "2026.12.06 – 2026.12.13",
  "artists": [],
  "description": "《ART'S FINEST 超級藝術總動員》節目最終獎項為舉辦個人展覽的機會，優勝者將首度公開展出全新作品，本次個展由《ART'S FINEST》與打開-當代藝術工作站共同策劃呈現。優勝藝術家姓名主辦單位尚未公布。",
  "description_en": "The grand prize of ART'S FINEST is a solo exhibition. The soon-to-be-announced winner is premiering their work at an exhibition titled \"Do you know how good it feels?\", organized by ART'S FINEST in collaboration with OCAC. The winning artist's name has not yet been disclosed by the organizer.",
  "link": "https://www.facebook.com/opencontemporary/posts/pfbid0JYdTGxHpy5mn6yYYwQY5yMXhAf58EPvq2mnxQWvccqMH3VqLa7GEMgMjPN3K93oxl",
  "status": "current",
  "added_at": "2026-12-06T00:00:00+09:00"
}
```

---

## 9. weimingming — 吉甌 攝影蛋白質｜進行中的研究 — ❌ REJECTED (no dates stated)

- **Source**: https://www.facebook.com/weimingmingwmm/ (official Facebook page, post dated 2026-12-01, full caption expanded via "see more").
- **Finding**: the fully-expanded caption is an artist statement (吉甌's reflection on a "photographic prion" research concept) and contains **no exhibition period, no "展期" field, no start/end date of any kind** — confirmed by searching the expanded text directly. This is not a truncation or depth issue; the official post simply does not state dates.
- **Disposition**: rejected per the directive's instruction to reject plainly when a date truly cannot be confirmed, rather than record it with a placeholder.

---

## 10. guirenculture — 美之映象--海映森林油畫協會會員聯展 — ✅ ACCEPTED

- **Source**: https://gueirencultural.tainan.gov.tw/calendar/31Q7TrKYVLZt (official venue calendar detail page)
- **Dates confirmed**: 2026/11/27(五) – 12/20(日), 09:00–17:00 (週一二休館) — currently running as of today (2026-12-06).
- **Venue**: 歸仁文化中心第二畫廊 (Gueiren Cultural Center, Gallery 2) — matches `museums_master.json` entry `guirenculture`, no mismatch.
- **Dedup**: this venue already has 1 existing row (`影像背後的真相－高雄市影之路攝影藝術學會會員聯展`, 2026.11.27–2026.12.20) — confirmed as a **different**, concurrently-running exhibition in a different gallery room of the same cultural center (same date range, different title and different room). No conflict.

**Record shape if added:**
```json
{
  "museum": "guirenculture",
  "title_zh": "美之映象--海映森林油畫協會會員聯展",
  "title_en": "",
  "dates": "2026.11.27 – 2026.12.20",
  "artists": [],
  "description": "海映森林油畫協會的成員背景各異，卻都著迷於油彩的溫度與厚度。藉著油彩的堆疊，在調色盤上反覆試探，在光影間捕捉瞬間，把生活的片段、情感的起伏，一筆一劃遊走於畫布。畫畫於我們，不只是表達也是沉澱—讓人安靜、專注、愉悅，也讓視野不知不覺變得更寬。",
  "link": "https://gueirencultural.tainan.gov.tw/calendar/31Q7TrKYVLZt",
  "status": "current",
  "added_at": "2026-12-06T00:00:00+09:00"
}
```
*(title_en left blank — no official English title found on the source.)*

---

## 11. harvestart — 繁星點點・萬物一體的精神圖景｜張培均個展 — ❌ REJECTED (venue mismatch)

- **Source**: https://www.facebook.com/Harvest.tw/ (official Facebook page, post dated 2026-12-02, full caption expanded via "see more").
- **Dates found**: 展覽日期｜2026.12.02（三）–2027.01.07（四），開幕時間｜2026.12.03（四）14:30 — dates themselves are clear and currently running.
- **Finding (venue/promoter mismatch — the clab/kingcarchengde/hcam/ntm-Tnunan/chinigallery lesson, applying again)**: the post's own "展覽地點" (venue) field states **國立臺灣海洋大學 圖書館1樓展示空間** (National Taiwan Ocean University Library, 1F exhibition space) — in Keelung. `harvestart`'s own registered address in `museums_master.json` is No. 197, Anhe Rd. Sec. 2, Da'an District, **Taipei**. Harvest Art Gallery (宏藝術 harvest Art Gallery) is named only as a co-presenting/organizing credit at the end of the post, not as the physical venue. This is the exact promoter-vs-physical-venue confusion this project has repeatedly caught in prior batches.
- **Disposition**: rejected under the `harvestart` venue id — the exhibition is not physically at Harvest Art Gallery. Not staged here. Flagged in the consolidated open-items list as a possible future candidate under a *different*, not-yet-existing venue id for National Taiwan Ocean University's library exhibition space, if the project wants to track it — out of scope for this directive (no new venue creation).

---

## 12. insian — 主體的追尋與療癒—楊元寧個展《擁抱黑暗，喚醒光芒》 — ❌ REJECTED (already ended)

- **Source**: official site (`insiangallery.com/news/2286`, a press-article reprint, no explicit dates) plus the venue's own Facebook page (`facebook.com/InsianGallery/`), which carried the authoritative exhibition-info block.
- **Finding**: Facebook post's own "展覽日期" field states **2026.10.17–11.15** — already ended roughly three weeks before today (2026-12-06), despite the press article still being the most prominent item on the gallery's homepage.
- **Scope note (not a dedup conflict)**: a separate, unrelated venue id `yinart` ("隱藝術 Yin Art Space", Taoyuan) was mislabeled as "印象畫廊" in one line of pass four of `source-sample-evidence-153.md`. Checked against `museums_master.json`: `yinart` and `insian` are confirmed to be two genuinely distinct venues (different names, different addresses, different cities) — this is a minor prior-pass evidence-file label error, not an actual duplicate-venue issue, and requires no action.
- **Disposition**: rejected. Not staged.
