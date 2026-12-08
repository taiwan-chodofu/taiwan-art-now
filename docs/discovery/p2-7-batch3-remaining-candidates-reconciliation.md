# P2.7 — "Batch 3 remaining candidates" reconciliation + live reverification

> Research only. No `manual_exhibitions.json` changes on this branch. Base: `origin/main` @ `bb11e3d` (merge of PR #164).
> Live reverification performed 2026-12-08 via Playwright MCP attached to the persistent logged-in Chrome (CDP :9444), per `taiwan-art-chrome-cdp-prereq.md`.

## 1. Naming reconciliation (do this first — "Batch 3" is ambiguous)

The owner's email says "five remaining exhibition candidates from Batch 3." Two unrelated things in this repo's history use the word "batch":

1. **#153/#154 candidate-sourcing Batch 3** — one of five batches (1–5) covering the 71-candidate table in `source-sample-evidence-153-candidates.md`. Fully dispositioned as of 2026-12-06: 17 candidates in Batch 3 specifically (13 accepted, 3 flagged, 1 rejected). **Zero candidates remain outstanding in this Batch 3** — nothing to reverify here.
2. **"Publication package 3"** (branch `content/publication-package-3-batch1-reverify`, worktree `taiwan_art_wt_package3`) — 7 candidates; `moca` and `pingtung` released via PR #164; `nhclac` held back for a dedup/ordinal-shift reason unrelated to verification; 4 candidates (`galeriepierre`, `xinbangallery`, `onestation`, `ocac`) were left "not reverified this round" in `source-sample-evidence-153-154-publication-package-3.md` because that round's browser automation (logged-out WebFetch) only returned login-wall markup or truncated fragments.

**Conclusion: "Batch 3" in the email almost certainly means "package 3."** The package-3 branch name itself contains the substring `batch1`, which is a very plausible source of the mix-up. "Five remaining" = the 4 blocked candidates + `nhclac` (verified, but not yet published for its own, different reason) = 5 items from package 3 not currently live on production.

This does **not** match the #153/#154 Batch 3 numbering, and I'm not forcing that match — flagging explicitly in case the owner actually meant something else not yet identified.

## 2. Significant pre-existing finding

All 4 "blocked" package-3 candidates were, in fact, **already fully verified with complete record-shape JSON one day earlier**, in the #153/#154 staging docs — the package-3 investigation simply never cross-referenced them:

| Candidate | Already verified in | Confirmed title |
|---|---|---|
| `onestation` | `source-sample-evidence-153-batch4-staged.md` (lines 165-173) | 風動有時－周伸芳個展 |
| `ocac` | `source-sample-evidence-153-batch5-staged.md` (lines 22, 129) | Do you know how good it feels? |
| `galeriepierre` | `source-sample-evidence-153-batch1-staged.md` (lines 158-169) | 《極境．向光》吳春山極地攝影愛心義賣展 |
| `xinbangallery` | `source-sample-evidence-153-batch1-staged.md` (lines 210-221) | 《凝視日常—王慶成、簡川特雙個展》 |

The "blocking" in package-3 was a research-process gap (stale/failed live re-check not cross-checked against existing staging), not a genuine data gap.

## 3. Fresh live reverification (2026-12-08, this session)

Each candidate's own official source was opened live via the persistent logged-in Chrome (confirmed real content per the Step-2 content-shape check in `taiwan-art-chrome-cdp-prereq.md` — not just port-alive).

### ✅ `galeriepierre` — CONFIRMED, ready
- Source: `https://www.instagram.com/gp_group1990/` (bio pinned text)
- Venue display name: 臻品藝術中心 (bilingual branding for "Galerie Pierre" — not a mismatch, consistent with `museums_master.json`'s Taichung venue)
- Exhibition: 《極境．向光》吳春山極地攝影愛心義賣展
- Dates shown live: **2026/12/5–12/26** (currently running as of today 2026-12-08)
- Address shown: No. 35, Zhongcheng St., West Dist, Taichung City 403 — matches master data

### ✅ `xinbangallery` — CONFIRMED, ready, currently running
- Source: `https://www.facebook.com/newtaipei.gallery/` (venue's own pinned/dedicated post, 2026-11-17)
- Exhibition: 《凝視日常—王慶成、簡川特雙個展》Gazing at the Everyday Life — Dual solo exhibition
- Dates confirmed live: **2026/11/27–12/27** (closed 12/7, 12/25) — matches prior staging doc, currently running
- Artists: 王慶成 (Wang Ching-cheng), 簡川特 (Jian Chuan-te) — matches prior romanization

### ✅ `onestation` — CONFIRMED, ready
- Source: `https://www.facebook.com/onewetland` — dedicated event post created 2026-11-19
- Exhibition: 風動有時-周伸芳個展 Wind, Moving in Time — CHOU Shen-Fang Solo Exhibition
- Event post shows kickoff 11/29; prior staging doc's full window (2026-11-29–2026-12-26) stands as the authoritative range — not contradicted by anything seen live
- **Caveat worth noting**: this venue's FB page currently also prominently features a *second, unrelated* exhibition ("燒痕 Burn Scar – Tara Hornung", Oct 20–Dec 14, 2026). The two overlap in time at the same small venue. Not a conflict with this candidate, but worth being aware of if anyone later skims the page expecting only one "current" show.

### ⚠️ `ocac` — UNCONFIRMED (not negative — live check inconclusive)
- Source: `https://www.facebook.com/opencontemporary`
- Live read returned only **556 characters** of `innerText`, showing exactly 2 posts (a photo-tag notification and a cross-promotion for an *unrelated* event at a different venue, 鳳甲美術館/Hong-Gah Museum) — no sign of this candidate's own exhibition ("Do you know how good it feels?", staged dates 2026.12.06–12.13, which would be live today if genuine).
- This matches the **exact documented failure signature** from `taiwan-art-chrome-cdp-setup.md` / `taiwan-art-chrome-cdp-prereq.md`: port alive, genuinely logged in (comment box shows "川島 剛としてコメント"), but Facebook serving a reduced view — almost certainly automation-pattern detection, not a real absence of content.
- Recovery steps attempted and exhausted within this fork's scope: reload+wait (no change), scroll+wait (no change), mobile `m.facebook.com` URL (redirected back to the same reduced view). The remaining documented recovery step — asking the user to manually interact with the live Chrome window — requires a human-in-the-loop pause that this fork cannot perform (research task, no follow-up questions permitted).
- **Per the absolute rule in the prereq doc: this is reported as UNCONFIRMED, not as "no exhibition."** The prior staging doc (`source-sample-evidence-153-batch5-staged.md`) already has a fully-sourced ✅ Accepted record for this exact title; that record is the best currently-available evidence, but today's live spot-check could not independently corroborate it.

### ✅ `nhclac` — CONFIRMED, ready, currently running (verification succeeded cleanly — not an FB page, no reduced-view issue)
- Source: `https://www.nhclac.gov.tw/` (official venue site homepage, not social media)
- Exhibition: （住）在山裡看山 — 林瑋詩個展
- Dates confirmed live, directly on the homepage's "展覽資訊" (Exhibition Info) block: **2026-12-02 ~ 2026-12-27**, rooms 藝海閣 / 松曦坊 — currently running as of today
- Corroborated independently by the homepage's own news feed: "即時新聞 2026-12-02：對家鄉山林的細緻描繪 （住）在山裡看山-林瑋詩個展"
- This candidate's hold-back was for an unrelated dedup/ordinal-shift reason (see package-3 docs), not a verification gap — today's check removes any doubt about currency/accuracy of the underlying data itself.

## 4. Summary table

| Candidate | Status | Confirmed title/dates match prior staging? | Ready for a future publish decision? |
|---|---|---|---|
| `galeriepierre` | ✅ Confirmed | Yes | Yes (pending separate owner approval to publish — not done here) |
| `xinbangallery` | ✅ Confirmed | Yes | Yes |
| `onestation` | ✅ Confirmed | Yes | Yes |
| `ocac` | ⚠️ Unconfirmed (FB reduced-view) | N/A — could not independently verify live | Not yet — needs either a manual-Chrome-interaction retry or user-provided screenshot per the documented recovery path |
| `nhclac` | ✅ Confirmed | Yes | Already fully verified; blocked only by the separate ordinal-shift issue, not by data accuracy |

## 5. Explicit non-actions (scope discipline)

- No row was added to `manual_exhibitions.json` on any branch.
- No merge, no PR, no production write, no identity activation.
- No paid API calls.

## 6. Note on shared-browser concurrency (flagged for the dispatcher, not actioned here)

During this task the shared CDP-attached Chrome (port 9444) had **~24 open tabs**, the large majority being duplicate `sim.amazon.com` issue-search tabs and one `facebook.com/182artspace?_fresh=1` tab that do not belong to this task. This is consistent with [[taiwan-art-sns-check-methodology]]'s documented warning that the browser is shared mutable state across concurrently-dispatched forks/tasks. This fork navigated and read strictly sequentially and did not close or touch any tab it did not open itself, per the standing constraint — but if sibling forks from the same dispatch round are driving this same browser concurrently, their results should be treated with the same caution (tab-stealing risk), and the dispatcher may want to confirm none of the other 6 parallel forks collided.
