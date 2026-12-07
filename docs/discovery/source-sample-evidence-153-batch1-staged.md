# #153/#154 Batch 1 — Staged Review Records (NOT written to manual_exhibitions.json)

> Review-only staging document. Nothing here has been written to `manual_exhibitions.json` or
> `museums_master.json`. Each entry shows the exact shape the record would take if a human
> reviewer approves it, using the live schema from `manual_exhibitions.json` (keys:
> `museum`, `title_zh`, `title_en`, `title_ja`, `dates`, `location`, `link`, `description`,
> `description_en`, `description_ja`, `added_at`). All 11 candidates below were independently
> re-navigated to their own official source today (2026-12-06), not trusted from the earlier
> evidence-file/candidate-table entries alone. Dedup re-checked against the current
> `manual_exhibitions.json` (177 rows) — all 11 titles confirmed still absent from their
> respective venues. Venue-level data (address, url, coordinates) is drawn from the existing
> `museums_master.json` entries, cross-checked against what each live page itself stated — no
> new venue added, no existing venue row touched.

## Batch composition

Per the owner's relayed priority: the Dec 13–27, 2026 independent-space cluster (7 titles) plus
the 3 already-verified institutional candidates (TheCube, TCMA ×2, Project Fulfill) = 11
candidates. **All 11 passed full verification.** None were rejected.

---

### 1. `thecube` — Sjana-i maw！去玩吧 / 盡情探索吧：Skadang X Kipatauw 的探索與共作

- **Dates confirmed live**: 2026.11.28 – 2027.01.17 (matches candidate table).
- **Official English title found** (not previously recorded in the candidate table): *"Sjana-i maw! Let's Play / Let's Explore: Exploration and Collaboration across Skadang X Kipatauw"* — confirmed on the site's own `/en/` mirror.
- **Dedicated detail URL**: `https://thecubespace.com/project/2026treetreetreeperson-zh/` (zh), `https://thecubespace.com/en/project/2026treetreetreeperson-en/` (en).
- **Venue**: TheCube Project Space, 臺北市大安區羅斯福路四段136巷13號2樓 — matches `museums_master.json`'s existing `thecube` row exactly. No venue/country discrepancy.
- **Dedup**: 0 existing rows for `thecube` in `manual_exhibitions.json` — clean.

Staged shape:
```json
{
  "museum": "thecube",
  "title_zh": "Sjana-i maw！去玩吧 / 盡情探索吧：Skadang X Kipatauw 的探索與共作",
  "title_en": "Sjana-i maw! Let's Play / Let's Explore: Exploration and Collaboration across Skadang X Kipatauw",
  "title_ja": "",
  "dates": "2026.11.28 – 2027.01.17",
  "location": "立方計劃空間 TheCube Project Space",
  "link": "https://thecubespace.com/project/2026treetreetreeperson-zh/",
  "description": "立方計劃空間很高興再度與「森人－太魯閣藝駐計劃」合作，推出《Sjana-imaw！去玩吧／盡情探索吧：SkadangXKipatauw的探索與共作》。今年延續兩地對話，駐地研究在太⋯（節錄自官網；完整描述尚待補全，供人工審核參考）",
  "description_en": "",
  "description_ja": ""
}
```
Note: `description`/`description_en` captured only as the homepage teaser excerpt — a full description pass (reading the full detail page body) was not done in this verification round; flagged for whoever drafts the final submission.

---

### 2. `tcma` — 蠍子與青蛙：國巨基金會典藏展

- **Dates confirmed live**: 2026.11.20 – 2027.04.04 (matches).
- **Official English title**: *"The Scorpion and the Frog: Masterworks from the YAGEO Foundation Collection"*.
- **Dedicated detail URL**: `https://www.tcam.museum/zh/exhibition/thescorpionandthefrog` (zh), `.../en/exhibition/thescorpionandthefrog` (en).
- **Venue**: 臺中市立美術館 (臺中綠美圖), matches existing `tcma` row. No discrepancy.
- **Dedup**: existing `tcma` rows are 2 unrelated titles (越南移民花園計畫, 真鍋大度個展) — this title is not among them. Clean.

Staged shape:
```json
{
  "museum": "tcma",
  "title_zh": "蠍子與青蛙：國巨基金會典藏展",
  "title_en": "The Scorpion and the Frog: Masterworks from the YAGEO Foundation Collection",
  "title_ja": "",
  "dates": "2026.11.20 – 2027.04.04",
  "location": "臺中市立美術館",
  "link": "https://www.tcam.museum/zh/exhibition/thescorpionandthefrog",
  "description": "",
  "description_en": "The exhibition brings together 66 works from the YAGEO Foundation collection, spanning the Renaissance to the present and drawing on both Eastern and Western traditions. Of these, 55 will be shown publicly in Taiwan for the first time. The exhibition is curated by New York–based curator Philip Larratt-Smith... (full official English text, captured live; see detail page for complete copy)",
  "description_ja": ""
}
```
Note: full `description` (Chinese) not captured verbatim this round — the `description_en` above is the genuine official English copy; a Chinese equivalent should be pulled from the zh detail page before final submission, not back-translated from the English.

---

### 3. `tcma` — 妹島和世＋西沢立衛／SANAA展「環境與建築」(合作藝術家：沃爾特．尼德邁爾)

- **Title correction**: the candidate table's recorded title (`妹島和世＋西沢立衛／SANAA展「環境與建築」`) is missing the official parenthetical naming the collaborating artist. The venue's own site titles it in full: `妹島和世＋西沢立衛／SANAA展「環境與建築」(合作藝術家：沃爾特．尼德邁爾)`.
- **Dates confirmed live**: 2027.01.30 – 2027.05.09 (matches).
- **Official English title**: *"Kazuyo Sejima + Ryue Nishizawa / SANAA Architecture & Environment featuring Walter Niedermayr"*.
- **Dedicated detail URL**: `https://www.tcam.museum/zh/exhibition/kazuyo-sejima-ryue-nishizawa-sanaa-architecture-environment` (zh/en mirror).
- **Venue**: same `tcma` row as above, no discrepancy.
- **Dedup**: clean, same check as above.

Staged shape:
```json
{
  "museum": "tcma",
  "title_zh": "妹島和世＋西沢立衛／SANAA展「環境與建築」(合作藝術家：沃爾特．尼德邁爾)",
  "title_en": "Kazuyo Sejima + Ryue Nishizawa / SANAA Architecture & Environment featuring Walter Niedermayr",
  "title_ja": "",
  "dates": "2027.01.30 – 2027.05.09",
  "location": "臺中市立美術館",
  "link": "https://www.tcam.museum/zh/exhibition/kazuyo-sejima-ryue-nishizawa-sanaa-architecture-environment",
  "description": "",
  "description_en": "\"Architecture and Environment\" has been a central theme of SANAA's architectural practice... This exhibition focuses on \"Architecture and Environment,\" presenting the design practices of SANAA, Kazuyo Sejima & Associates, and Office of Ryue Nishizawa, alongside their long-standing collaborative projects with artist Walter Niedermayr... (full official English text captured live; see detail page for complete copy)",
  "description_ja": ""
}
```

---

### 4. `projectfulfill` — 信封、紙毯與線 Envelopes, a Paper Blanket and Thread（李凱真個展）

- **Dates confirmed live**: 2026.12.05 – 2027.01.23 (matches; **note**: this does NOT fall in the Dec 13–27 window — same mismatch already flagged in the prior round's candidate-table entry, carried forward honestly rather than silently reclassified).
- **Official English title**: *"Envelopes, a Paper Blanket and Thread"* (artist: Lee Kai-Chen / 李凱真).
- **Detail URL**: no dedicated permalink found — the exhibition is presented as a homepage section at `https://www.projectfulfill.com/`, not a separate page. Using the homepage itself as `link`.
- **Venue**: 就在藝術空間 Project Fulfill Art Space, 台北市大安區信義路三段147巷45弄2號1F — matches existing row.
- **Dedup**: 0 existing rows for `projectfulfill` — clean.

Staged shape:
```json
{
  "museum": "projectfulfill",
  "title_zh": "信封、紙毯與線－李凱真個展",
  "title_en": "Envelopes, a Paper Blanket and Thread",
  "title_ja": "",
  "dates": "2026.12.05 – 2027.01.23",
  "location": "就在藝術空間 Project Fulfill Art Space",
  "link": "https://www.projectfulfill.com/",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```
Note: no description text captured this round (homepage section had only the title block and opening/artist-talk dates visible in the snapshot taken) — needs a follow-up read before final submission.

---

### 5. `xinyingculture` — 疊憶之痕—林煊哲創作個展

- **Dates confirmed live**: 2026.11.27 – 2026.12.13 (matches; ends within the Dec 13–27 window at the earliest edge).
- **Source note**: navigated to the CORRECTED venue URL (`https://xinying-culture.tainan.gov.tw/`), not the seed's generic Tainan Cultural Affairs Bureau homepage — consistent with the wrong-depth seed issue already documented in `source-sample-evidence-153.md`'s eighth-pass section.
- **No official English title found.**
- **Dedicated detail URL**: `https://xinying-culture.tainan.gov.tw/?inter=activity&id=6&did=945`.
- **Venue**: 新營文化中心第二畫廊 (Xinying Culture Center, Gallery 2) — matches existing `xinyingculture` row's address (730臺南市新營區中正路23號).
- **Dedup**: 0 existing rows for `xinyingculture` — clean.

Staged shape:
```json
{
  "museum": "xinyingculture",
  "title_zh": "疊憶之痕—林煊哲創作個展",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.11.27 – 2026.12.13",
  "location": "新營文化中心第二畫廊",
  "link": "https://xinying-culture.tainan.gov.tw/?inter=activity&id=6&did=945",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 6. `galeriepierre` — 《極境．向光》吳春山極地攝影愛心義賣展

- **Dates confirmed live** (via Instagram bio pinned text): 2026/12/5–12/26 (matches).
- **No official English title found** (title is Chinese-only in the venue's own usage).
- **Source**: Instagram (`https://www.instagram.com/gp_group1990/`) — this venue has no other official web presence per `museums_master.json`'s own `url` field. No dedicated per-post permalink was located in this pass (the bio/pinned-highlight text was the confirming source, not an individual post); using the account URL as `link`.
- **Venue**: 臻品藝術中心 (Galerie Pierre), 台中市西區忠誠街35號 — the live page's address text ("No. 35, Zhongcheng St., West Dist, Taichung City 403") matches the existing `museums_master.json` row exactly. No venue/country discrepancy (this is the same check that caught `clab`/Busan in an earlier round — confirmed clean here).
- **Dedup**: 0 existing rows for `galeriepierre` — clean.

Staged shape:
```json
{
  "museum": "galeriepierre",
  "title_zh": "《極境．向光》吳春山極地攝影愛心義賣展",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.12.05 – 2026.12.26",
  "location": "臻品藝術中心 Galerie Pierre",
  "link": "https://www.instagram.com/gp_group1990/",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 7. `99dac` — 2026王忠龍創作個展

- **Dates confirmed live**: 2026.11.07 – 2026.12.26 (matches).
- **No official English title found.**
- **Dedicated detail URL**: `https://99dac.com/exhibition-detail.php?id=259`.
- **Venue**: 九十九度藝術中心, 台北市北投區承德路七段286號1樓 — matches existing row.
- **Dedup**: existing `99dac` row is a different, unrelated title (2026陶瓷雙人展－林振龍、黃玉英) — this candidate is not a duplicate. Clean.

Staged shape:
```json
{
  "museum": "99dac",
  "title_zh": "2026王忠龍創作個展",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.11.07 – 2026.12.26",
  "location": "九十九度藝術中心",
  "link": "https://99dac.com/exhibition-detail.php?id=259",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 8. `xinbangallery` — 《凝視日常— 王慶成、簡川特雙個展》

- **Dates confirmed live**: 2026/11/27 – 12/27 (matches; gallery closed 12/7 and 12/25 — noted for anyone scheduling a visit, not part of the exhibition record itself).
- **Official English title found**: *"Gazing at the Everyday Life — Dual solo exhibition"* (artists: 王慶成 / Wang Ching-cheng and 簡川特 / Jian Chuan-te — romanizations approximate, not independently confirmed from an official English-script source; flagged rather than asserted as official).
- **Source**: Facebook (`https://www.facebook.com/newtaipei.gallery/`) — no separate website found; no dedicated post permalink captured (the post itself has no stable isolated URL in the snapshot taken, only the page's own timeline). Using the page URL as `link`.
- **Venue**: 新板藝廊, 新北市板橋區漢生東路166號3樓（國鼎大樓） — matches existing row exactly, confirmed by the post's own address line.
- **Dedup**: 0 existing rows for `xinbangallery` — clean.

Staged shape:
```json
{
  "museum": "xinbangallery",
  "title_zh": "凝視日常— 王慶成、簡川特雙個展",
  "title_en": "Gazing at the Everyday Life — Dual solo exhibition",
  "title_ja": "",
  "dates": "2026.11.27 – 2026.12.27",
  "location": "新板藝廊",
  "link": "https://www.facebook.com/newtaipei.gallery/",
  "description": "新板藝廊位於國鼎大樓3樓，隸屬於新北市政府文化局，是隱身於高樓林立之板橋區的城市藝文空間。《凝視日常— 王慶成、簡川特雙個展》展出時間11/27~12/27｜09:00－17:00（12/7、12/25休館）... （節錄自官方貼文；完整描述供人工審核參考）",
  "description_en": "",
  "description_ja": ""
}
```

---

### 9. `nhclac` — 「星空–天目熒星品牌創作展」

- **Dates confirmed live**: 2026-12-02 – 2026-12-27 (matches).
- **No official English title found.**
- **Dedicated detail URL**: `https://event.culture.tw/mocweb/reg/NHCLAC/Detail.init.ctr?actId=60125`.
- **Venue**: 國立新竹生活美學館 (National Hsinchu Living Arts Center), 新竹市東區武昌街110號 — matches existing row.
- **Dedup**: existing `nhclac` row is a different, unrelated title (【（住）在山裡看山】林瑋詩個展) — not a duplicate. Clean.

Staged shape:
```json
{
  "museum": "nhclac",
  "title_zh": "星空–天目熒星品牌創作展",
  "title_en": "",
  "title_ja": "",
  "dates": "2026.12.02 – 2026.12.27",
  "location": "國立新竹生活美學館",
  "link": "https://event.culture.tw/mocweb/reg/NHCLAC/Detail.init.ctr?actId=60125",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 10. `yiriarts` — Menilik Pernik（雙個展）

- **Dates confirmed live**: 2026年11月21日 – 12月27日 (matches).
- **Title note**: the exhibition's own title is already in Latin script (`Menilik Pernik`, Indonesian) — the venue's own page title reads "Menilik Pernik | 2026年11月21日 - 12月27日 | YIRI ARTS". Recording `title_zh` as the venue's own bilingual rendering (`Menilik Pernik: 雙個展`) rather than inventing a separate `title_en`, since the name itself is not Chinese to begin with.
- **Dedicated detail URL**: `https://yiriarts.com.tw/exhibitions/236-menilik-pernik/`.
- **Venue**: YIRI ARTS, 台北市大安區忠孝東路四段56巷6弄5號 — matches existing row.
- **Dedup**: existing `yiriarts` rows are 3 unrelated titles — this candidate is not among them. Clean.

Staged shape:
```json
{
  "museum": "yiriarts",
  "title_zh": "Menilik Pernik：雙個展",
  "title_en": "Menilik Pernik",
  "title_ja": "",
  "dates": "2026.11.21 – 2026.12.27",
  "location": "YIRI ARTS",
  "link": "https://yiriarts.com.tw/exhibitions/236-menilik-pernik/",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

### 11. `redgold` — 【一鯨落萬物生：蕭珮宜個展】A Whale Falls, And All Things Thrive

- **Dates confirmed live**: 2026-11-14 – 2026-12-27 (matches).
- **Official English title**: *"A Whale Falls, And All Things Thrive: Solo Exhibition of Hsiao Pei-i"*.
- **Dedicated detail URL**: `https://www.redgoldfineart.com/exhibit_info/20660`.
- **Venue**: 赤粒藝術 Red Gold Fine Art, 台北市大安區大安路一段116巷15號1樓 — matches existing row.
- **Dedup**: 0 existing rows for `redgold` — clean.

Staged shape:
```json
{
  "museum": "redgold",
  "title_zh": "一鯨落萬物生：蕭珮宜個展",
  "title_en": "A Whale Falls, And All Things Thrive: Solo Exhibition of Hsiao Pei-i",
  "title_ja": "",
  "dates": "2026.11.14 – 2026.12.27",
  "location": "赤粒藝術 Red Gold Fine Art",
  "link": "https://www.redgoldfineart.com/exhibit_info/20660",
  "description": "",
  "description_en": "",
  "description_ja": ""
}
```

---

## Coordinates

No new geocoding was performed — all 11 venues already have `lat`/`lng` in the existing
`museums_master.json` rows, carried over unchanged (not re-derived, not modified). Each venue's
address as stated on its own live page today was cross-checked against `museums_master.json`'s
recorded address and matched in every case where an address string was visible on the live page
(`thecube`, `tcma`, `xinyingculture`, `galeriepierre`, `99dac`, `xinbangallery`, `nhclac`,
`yiriarts`, `redgold` — 9 of 11; `projectfulfill`'s homepage section did not surface its own
address text in this pass, so only the venue identity, not the address string itself, was
cross-confirmed for that one). No venue/country mismatch found in this batch (the specific
failure mode `clab`/Busan surfaced in an earlier round).

## Summary

**11 of 11 candidates in this batch passed full verification and are staged above. None were
rejected.** Gaps flagged for a human reviewer before any final submission, not treated as
blockers to staging:
- `thecube`, `tcma` (×2), `xinbangallery`: full `description`/`description_en` text was only
  partially captured (teaser excerpts, not the complete body copy) — needs a follow-up read.
- `projectfulfill`, `galeriepierre`, `99dac`, `xinyingculture`, `nhclac`, `redgold`: no
  description text captured at all this round.
- `galeriepierre` and `xinbangallery` have no dedicated per-item permalink (Instagram bio /
  Facebook post respectively) — `link` points to the account/page itself, not an isolated URL.
- `xinbangallery`'s artist-name romanization (Wang Ching-cheng / Jian Chuan-te) is my own
  best-effort rendering, not sourced from an official English-script document — flagged as
  unconfirmed rather than presented as authoritative.

The remaining ~60 of the ~71 open candidates in `source-sample-evidence-153-candidates.md` are
unstarted continuation work for a future batch.
