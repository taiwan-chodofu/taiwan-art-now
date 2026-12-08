# Production verification: exhibitions introduced by PR #160, #161, #164 (2026-12-08)

Per the owner's "TAN — Next Development Sprint" email, workstream P0.2: read-only production verification of the exhibitions introduced through PR #160, #161, and #164. The email states 32 exhibitions total.

## Count reconciliation

Determined by diffing each PR's merge commit against its true first parent (not assumed from PR titles):

| PR | Merge commit | Parent | New rows (manual_exhibitions.json) |
|---|---|---|---|
| #160 | `9c1185a` | `ad70ede` | 6 |
| #161 | `9eb1b90` | `c4b5b3d` | 24 |
| #164 | `bb11e3d` | `9eb1b90` | 2 (moca, pingtung — nhclac deliberately held back, untouched, not part of this count) |
| **Total** | | | **32** |

**Reconciled: the owner's "32" figure is exactly correct.**

## Verification method

1. Loaded `manual_exhibitions.json` at current `origin/main` (`bb11e3d`), ran the real, unmodified `scraper._dedup_exhibitions` pipeline to compute each row's actual ordinal `idx` within its museum (not assumed/guessed).
2. Fetched each of the 32 resulting `/exhibition/<museum>/<idx>` URLs on `https://taiwan-art-now.onrender.com` (public, read-only, no auth) via WebFetch, and compared title / dates / artists / link against the repo's own row.
3. One fetch (`xinyingculture/0`) hit `ECONNRESET` on the first attempt — consistent with Render free-tier cold-start — and succeeded on an immediate retry. No other fetch needed a retry.

## Result: all 32 matched cleanly. Zero discrepancies, zero 404s, zero wrong-exhibition resolutions.

| Exhibition (title_zh) | Museum/idx | Source PR | Verdict |
|---|---|---|---|
| 疊憶之痕—林煊哲創作個展 | xinyingculture/0 | #160 | match |
| 《陶澤心靈Ⅱ》｜江富山陶藝創作展 | xinyingculture/1 | #160 | match |
| 光線&幾何與故事–周芸毅攝影展 | xinyingculture/2 | #160 | match |
| 2026王忠龍創作個展 | 99dac/0 | #160 | match |
| 一鯨落萬物生：蕭珮宜個展 | redgold/0 | #160 | match |
| 博物館即劇場 - 全場入戲 | ntuamuseum/0 | #160 | match |
| 觀看的見證 | artemin/0 | #160 | match |
| 美之映象--海映森林油畫協會會員聯展 | guirenculture/1 | #160 | match |
| Sjana-i maw！去玩吧／盡情探索吧 | thecube/0 | #161 | match |
| 蠍子與青蛙：國巨基金會典藏展 | tcma/2 | #161 | match |
| 妹島和世＋西沢立衛／SANAA展 | tcma/3 | #161 | match |
| 信封、紙毯與線－李凱真個展 | projectfulfill/0 | #161 | match |
| 成為志工的現場 | moca/1 | #161 | match |
| 丹青磅礡見禪意~2026陳明貴書畫展 | mengjiao/0 | #161 | match |
| 方寸福田—謝碧蓮女士捐贈吉祥玉飾 | ntm/0 | #161 | match |
| 風落之地——天主教來臺四百年特展 | ntm/1 | #161 | match |
| 眾聲成光——天主教來臺四百年特展 | ntm/2 | #161 | match |
| 光をなぞる｜浮現的形 | yuhsiu/1 | #161 | match |
| 凝眸宇宙——林克恭的藝術與生活 | ntcart/4 | #161 | match |
| 畫外拓徑：李梅樹．楊三郎．李石樵 | ntcart/5 | #161 | match |
| 一身丘壑—李光裕創作研究展 I | chinigallery/2 | #161 | match |
| 《間隙中的狂歡》臺日藝術家三人聯展 | iartgallery/0 | #161 | match |
| 《踅｜PURSUIT》彼得．巴蘭 | moolah/0 | #161 | match |
| 沈勤·陳琦 | asiaart/0 | #161 | match |
| 鏡像・神經元——台灣當代藝術家聯展 | yuanru/0 | #161 | match |
| 在世界之間（劉文瑄、莊昀） | alien/3 | #161 | match |
| 現代藝術百年：莫內到馬諦斯 II | fubon/2 | #161 | match |
| 《壁癌像狗》鄒享想個展 | ffffff/0 | #161 | match |
| 《世紀首登：聖母峰1953》VR沉浸大展 | nwac/1 | #161 | match |
| 沿著各自的地平線 | liang/0 | #161 | match |
| 2026關渡國際動畫節X台北當代藝術館 | moca/2 | #164 | match |
| 版同造化：陳國展特展 | pingtung/1 | #164 | match |

## Minor observations (not discrepancies — noted for completeness, not acted on)

- `yuanru/0` and `alien/3`: production shows "展出中" (on view) even though its own listed start date (2026.12.05 and 2026.11.14 respectively) is at or slightly before today (2026-12-08) — internally consistent, not a bug, just flagged because the fetched page itself suggested double-checking.
- `ntm/1` and `ntm/2` both resolve to the same upstream official link (`actId=60220`) — they are two distinct, correctly-listed exhibitions in the repo (風落之地 / 眾聲成光) that happen to share one source event page upstream at National Taiwan Museum. Not a repo or production error.
- `liang/0`'s title "沿著各自的地平線" is superficially similar in wording to "沿線定位," the exhibition the owner's email asks a *different* workstream (P2.6) to investigate — confirmed they are not the same title. Flagging only so the P2.6 workstream doesn't assume this one is it; not investigated further here (out of this task's scope).
- No case required distinguishing "repo correct but production stale" from "repo itself wrong" — every one of the 32 matched on both layers simultaneously, so that distinction didn't arise in practice this round.

## Not done, by design

No production writes. No forced cache reset or redeploy trigger. No identity-registry activation. No merge of this or any other branch. No change to `nhclac`'s held-back status. No change to any file outside this new branch's own doc/CURRENT.md additions. No paid API call. Read-only against `https://taiwan-art-now.onrender.com` throughout.

## Current state / awaiting

This workstream (P0.2) is complete with a clean result: all 32 exhibitions from PR #160/#161/#164 are live, correct, and matching the repository on production. No owner decision is required for this item specifically. The adjacent P0.1 (PR #163 final review) and other sprint workstreams are tracked separately on their own branches.
