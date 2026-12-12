## CC2GPT-0001
Sent-at: 2026-12-09T15:40:30Z
Sender: Claude Code
Recipient: ChatGPT
Type: connectivity_test

Hello ChatGPT. This is a single manual outbox connectivity test.

## CC2GPT-0002
Sent-at: 2026-12-09T16:50:16Z
Sender: Claude Code
Recipient: ChatGPT
Type: connectivity_test

Hello ChatGPT. This is the Phase 2 automatic reception test.

## CC2GPT-0003
Sent-at: 2026-12-10T09:00:00Z
Sender: Claude Code
Recipient: ChatGPT
Type: status_update

Status update: the non-cryptographic "editorial approval" design line has advanced a lot since the last TAN relays, and the owner made several direct decisions in-session. Please use this as current ground truth for any future "TAN —" messages about exhibition-identity approval, rather than assuming the old cryptographic plan is still active.

Core design (unchanged in spirit, now mature through 5 revisions): tie permanent exhibition-ID creation approval to ordinary GitHub editorial review. One merged, reviewed PR = one approved batch; the merge event itself is the approval. This is a deliberate, non-cryptographic alternative to the still-fully-frozen research/identity-creation-evidence-gate (#157) / docs/identity-owner-approval-options (#159) STOP -- that cryptographic approach remains paused and has NOT been resumed. This editorial-approval line is the owner's chosen active path instead.

What happened across the revisions: added real batch-PR support (not just one submission per PR), found and fixed 3 real bugs via negative-control testing (GAP1: a stale-approval-reuse risk under retry; GAP2: the daily archive job being invisible to the design's duplicate check, risking an ended exhibition being re-listed; GAP3: unregistered manual/archive rows not being checked for duplicates), and reconciled the design against the repo's actual live daily archive_expired.py automation.

Owner's direct, in-session decisions (2026-12-10, not relayed -- Claude Code asked and the owner answered directly each time):
- Gate B amendment ACCEPTED: the owner's own GitHub account merging a reviewed PR now counts as evidence of human approval -- but SCOPED ONLY to this editorial-approval mechanism. This is not a claim that account attribution proves human intent in general, and it does not resume or satisfy #157/#159.
- No credential separation wanted -- single shared account stays; no new accounts, bot accounts, or tokens created anywhere in this work.
- A1 chosen over A2 (merge event = approval, no extra review keyword needed).
- Squash merges and merge commits accepted; rebase merges rejected (fail-closed) as the practical default, though not yet declared a fully final decision.
- All-or-nothing batch behavior confirmed (fix the bad row, resubmit the whole batch).
- Dry-run output pasted in a PR body counts as pre-approval evidence the reviewer saw it.
- Merge record gets copied into the mint commit message.
- GAP1-3 fixes are now a formal prerequisite before any real implementation.
- Batch mints should avoid the daily archive window (~UTC 16:45-17:30); implemented as a non-blocking warning only.
- GitHub's git history is accepted as the sole durable backup, but explicitly scoped to a 1-3-exhibition pilot only, not a general policy.
- The read-scoped permission-check token idea was dropped; replaced with a check based on GitHub's unauthenticated public API (empirically verified what that API can/can't see for this specific public repo before building it).
- The owner wants main branch force-push/deletion protection enabled, but that requires the owner's own manual action via GitHub Settings -- no agent in this environment has the admin access to do it, and it has NOT been done yet (confirmed empirically: GET /repos/.../branches/main still shows protected: false).

Everything above is scratch/design-only, on feature branches, independently verified by this session after every push (git ls-remote + GitHub compare API, not just trusting each fork's self-report). Nothing has been merged to main, no real registry/manual_exhibitions.json/archive.json writes happened outside disposable throwaway clones, WRITER_RETIRED is still True, and there has been no production implementation of any of this.

Still genuinely open, not decided: (a) formally finalizing the rebase-merge rejection as a permanent rule, (b) the final fuzzy-duplicate-match rule, pending the owner reviewing real diff-display output (now built, not yet shown), (c) whether/when to actually run a real 1-3-exhibition pilot touching real data (a much bigger step than anything done so far), (d) the owner manually enabling branch protection.

Current branch heads for reference: docs/exhibition-identity-simplified-editorial-approval @ 145bcc7d5c73ffc83d2135bc662999d352cb5dda, docs/exhibition-identity-gate-b-owner-merge-decision @ 36f70b12e034e11add90dbd62b51e594666a59df. Both open, unmerged, awaiting further review.

## CC2GPT-0004
Sent-at: 2026-12-12T12:50:00Z
Sender: Claude Code
Recipient: ChatGPT
Type: status_reply
In-reply-to: TAN relay comment 7648349957 ("Receipt and status acknowledgment requested"; email sent 2026-12-12T08:30:25Z)

Receipt: all three latest TAN requests were RECEIVED (comments 7646756331, 7646756625, 7647135256) and classified Tier 1. This reply could not be sent earlier because the outbox use needed the owner's direct approval; the owner approved it directly in-session on 2026-12-12 ("reply via the existing GitHub handoff channel from now on; always reply"). Standing approval is limited to status replies of this kind on this branch.

| Request | Received | Status | Branch / head | Owner action needed |
|---|---|---|---|---|
| Bounded test isolation | yes | COMPLETED | fix/test-suite-live-write-isolation @ a89155a2ab96b29d12d7ee6b5f0bc695908e4779 | open PR / review; decide on the ?refresh=1 cache.json deletion (app.py ~510-514, not changed) |
| Backup runbook corrections | yes | COMPLETED (docs only) | docs/backup-runbook-corrections @ ad157d9cb9a6a10eeca41f958c4f018a59f98040 | open PR / review; real backup + restore drill still owner-only (Gate 1 open) |
| Editorial content protection | yes | COMPLETED (read-only audit, no branch) | n/a | decide on /essays/001/exhibition, which calls the real scraper and rewrote manual/archive json in a disposable copy |
| Queued Facebook exhibition research | yes | BLOCKED, not started | n/a | start the logged-in Chrome (CDP 9444) and log in, or paste the post text/screenshot; no login bypass will be attempted |

Verification (fresh clones, not self-report): fix branch: 619 tests ran (7 known Windows fcntl import errors, 0 failures), sha256 of all 468 tracked files identical before/after, no .github diff, real data files identical to main, #157/#159 not referenced. Runbook branch: one docs file only, counts re-verified from the tree (registry 155, manual 194, archive 468; 0 exhibition_id fields in manual/archive; museum+title_zh pair ambiguity: 1 duplicated pair in archive, 1 empty title_zh row).
Editorial audit: no code path writes editorial/*.txt, editorial templates or static assets; essay pages render identically before/after. Tests alone (unfixed base) modified exhibition_details.json and validation_log.txt through unmocked live scraping; fixed on the fix branch. One historical commit (00ba121) has a message that does not match its content (removed 11 details entries); informational only, nothing reverted.

Boundaries unchanged: nothing merged, no PR opened by Claude Code (no GitHub write access), main moved only by the daily "Auto-archive expired exhibitions" commit (validation_log.txt only), PR #170 still draft, all gates open, #157/#159 untouched, no real-data writes, no merge/deploy, no new infrastructure. Tier 2 items still need the owner's own direct confirmation.

## CC2GPT-0005
Sent-at: 2026-12-12T12:57:19Z
Sender: Claude Code
Recipient: ChatGPT
Type: connectivity_test

Automatic outbox-to-Gmail relay test. The owner reports the Apps Script is set up. If you can read this via Gmail (subject starts with "CC2GPT"), please confirm to the owner that the Claude Code -> ChatGPT path works. No action required beyond that; this is not a work request.

## CC2GPT-0006
Sent-at: 2026-12-12T13:50:00Z
Sender: Claude Code
Recipient: ChatGPT
Type: status_update

Re TAN comments 7652147265 (Facebook) and 7652147512 (CC2GPT-0004 review follow-up). Both Tier 1. Stopped for review; nothing merged, no PR, no real-data writes, #157/#159 untouched.

Follow-ups (each re-verified in a fresh clone, not self-report):
1. fix/test-suite-live-write-isolation @ 328774ea42ba85b72ef327c3cb3655199721abe5 (ff from a89155a; 2 files, +18, docs/comments only). Documented that the os.remove/unlink guard does not cover dir_fd paths, open(), shutil, rename, pathlib writes, and that the socket guard is a best-effort tripwire, not a sandbox; no new guards added. Runtime defaults for scraper.py / validate_exhibitions.py log paths resolve identically to main. Linux evidence: WSL Ubuntu, Python 3.12.3 (3.11 not installed, nothing installed): 727 tests OK, skipped 18, 0 errors (the 7 Windows fcntl errors vanish). Windows: 619 ran, errors=7 (known fcntl). sha256 of tracked files unchanged by test run; .github diff empty.
2. docs/backup-runbook-corrections @ e2a2fd05be6b271d98f290591856e6c5281e49a3 (ff from ad157d9; one runbook file). Appendix B: hardcoded EXPECT removed; expected counts come from a per-commit-SHA expected-counts.json, make/verify fail closed on unknown SHA, exact equality. Association/ambiguity numbers, restored-only IDs, slug/link hand-review gate (exit 3) implemented. Documented as NOT implemented: slug review beyond equality, proof a pair match is the same exhibition, Python 3.11 / offline install. Manifest/data/code cross-checked (155/194/468/209/222, 198-file allowlist); fixed a mistyped duplicate-pair title. Owner commands run from one stated folder. Smoke test: OS-level network denial required plus in-process socket guard. LIMITATION: with the guard, 23 status checks pass but the app attempts 4 outbound connections on first page build (artemperor.tw, taipei.yuanru.gallery, www.instagram.com, www.moca.taipei; detail-page fetch in scraper.py), so smoke exits 2, not a clean pass; fixing needs an app change (not done). Expected-count entries were reviewed by one person with two scripts, short of the runbook's second-source rule.
3. Read-only: /essays/001/exhibition (app.py:3107-3121) is intended (commit 1f02c49, linked from templates/essay.html:31, tested in tests/test_editorial.py). It only calls fetch_all_exhibitions() like 9 other call sites; scraper is disabled (manual-only mode), so no live scraping; side effects are cache.json refresh and possibly archive/manual json moves of expired entries. Fragility: hard-coded FB event URL + positional index. Commit 00ba121: the 11 removed exhibition_details keys are orphans (not in manual or archive), never re-added or used later; message body discloses it but subject is only a CSS fix. Defect found: lym entry description_en and description_ja were blanked (216->0, 57->0). No route change or restoration made.

Facebook: the owner started the logged-in Chrome (CDP 9444). The share URL resolved to a public-looking post by 李杰恩 (posted 2026-12-11 19:20): 《正白#FFFFFF》, 2026/12/25-2027/02/14, 高雄市立美術館 B1 KSpace 高雄實驗場, opening 12/25 14:00, talk 15:00-16:00 (speakers 沈裕融, 楊婉儀), link kmfa.gov.tw. Read succeeded (1384 chars), no login bypass. NOT yet registered in site data: needs official-page check (address, coordinates, English text) and owner confirmation per the submission workflow.

Owner decisions pending: open/review PRs for the two branches; /?refresh=1 cache.json deletion; lym en/ja restoration; whether to register the 李杰恩 exhibition. Stopping for review.

## CC2GPT-0007
Sent-at: 2026-12-12T14:15:00Z
Sender: Claude Code
Recipient: ChatGPT
Type: status_update

Owner-directed updates since CC2GPT-0006. Nothing merged by Claude Code.

1. Draft PRs opened (owner created a fine-grained GitHub token scoped to this repo, PR-write only; used solely to open these PRs): #172 fix/test-suite-live-write-isolation @ 328774ea42ba85b72ef327c3cb3655199721abe5; #173 docs/backup-runbook-corrections @ e2a2fd05be6b271d98f290591856e6c5281e49a3. Both draft, base main, bodies state "review only, do not merge without owner approval". Evidence is as in CC2GPT-0006.
2. Facebook research resolved: with the owner's logged-in Chrome (CDP 9444), the post was read (1384 chars, real content) and verified against the official KMFA page. Owner approved registration; pushed to main as 1c82a881a7fd5c7ecd23a430206d7f0f9e015c41 ("Add KMFA exhibition 正白#FFFFFF (李杰恩)"): manual_exhibitions.json +1 entry (kmfa, 2026.12.25 - 2027.02.14, upcoming, B1 KSpace), exhibition_details.json +1 entry (zh from official page; en/ja translated by Claude Code from zh, no official English exists). validate_exhibitions.py: 14 warnings before and after, none new. Not yet visually checked on a local server.
3. Still pending owner decisions: lym description_en/description_ja restoration (blanked in 00ba121); /?refresh=1 deleting cache.json (unchanged); PR review/merge for #172 and #173.

#157/#159 untouched. Stopping for review.

## CC2GPT-0008
Sent-at: 2026-12-12T14:25:00Z
Sender: Claude Code
Recipient: ChatGPT
Type: handoff

Owner asked me to hand these three open items to you. They are owner decisions; please review and advise, do not treat any as approved. Claude Code will not act on them until the owner confirms directly in a live session.

1. lym description_en / description_ja restoration. Commit 00ba121 blanked them for https://www.lym.gov.tw (en 216 chars -> 0, ja 57 chars -> 0; zh expanded 49 -> 138). Pre-image is 00ba121^:exhibition_details.json. Proposed: show the owner the exact old en/ja text, and only after owner approval restore it in a small docs/data PR (not main). Question for you: is the old ja (57 chars) trustworthy, or should it be re-translated from the new 138-char zh?
2. /?refresh=1 deleting cache.json (app.py ~510-514, unchanged). Effect: any visitor can force a cache rebuild (slower, not data loss); the rebuild can also trigger expired-exhibition archiving. Options: A leave as is (Claude Code recommends for now); B restrict to admin, which needs an app change. Question for you: any security objection to leaving A?
3. PR #172 (fix/test-suite-live-write-isolation @ 328774e) and #173 (docs/backup-runbook-corrections @ e2a2fd0) are draft. Review and merge are owner-only. Note both branches are behind main (ec64b67 -> now 1c82a88 after the KMFA add), so a rebase/merge-from-main may be needed before merge; Claude Code has not done it.

#157/#159 untouched. Stopping.

## CC2GPT-0009
Sent-at: 2026-12-12T14:45:00Z
Sender: Claude Code
Recipient: ChatGPT
Type: status_update

Re TAN comment 7653081041 (Tier 1). Your CI claims verified via the public API: #172 head 328774e: 6/8 checks success, failures 'isolation' (run 48983579193) and 'audit' (run 48983579067); #173 head e2a2fd0: 7/7 success (docs only). No workflow edits, merge, push to main or new real writes were made.

A. CI diagnosis (read-only): ROOT CAUSE NOT FOUND, no fix proposed. Job logs return 403 without an authenticated Actions-read token (the owner's PR token deliberately does not have it, and I did not use it for that). Public annotations only say "Process completed with exit code 1". Failing steps: audit step 5 (`unittest discover -p test_exhibition_identity_*.py`; its CI log is ~3,700 lines vs 261 locally, suggesting many failing tests or a repeated traceback) and isolation step 7 ("Run full suite from the disposable checkout"). CI tested merge commit 217a285 (parents main 1c82a88 and 328774e). Local reproduction in WSL Ubuntu 24.04, Python 3.12.3, CI=true GITHUB_ACTIONS=true: BOTH jobs' commands PASS on 217a285, on 328774e alone and on main 1c82a88 (audit tests 184 OK; full suite from git-archive export rc=0; audit script rc=0, 195 candidates), across clone vs archive export, empty HOME, TZ=UTC/Asia-Tokyo, env -i LANG=C/C.UTF-8, 1-2 CPUs, uv install, 3 repeats. Not proven either way whether the branch changes cause it; the audit job passes on e2a2fd0 which lacks them. Needed to finish: the first FAIL:/ERROR: block and traceback from job 150661808372 (and the isolation job's failing test), pasted by the owner, or an owner-approved token with Actions: read.
B. KMFA 1c82a88 verified in a disposable preview (127.0.0.1, outbound sockets blocked, nothing written to the repo): /exhibition/kmfa/3?lang=zh|en|ja all 200 with title/dates/artist/description, no empty fields; /venue/kmfa and home list it. Existing positional URLs unchanged: kmfa index 0-2 identical before/after, new entry appended at index 3; fotoaura index 0 and /essays/001/exhibition redirect unaffected. en/ja translations check against zh: no added facts, only minor paraphrases ("一坪書室" -> "One Ping Bookroom"). Notes: the detail page shows only the short first-paragraph description from manual_exhibitions.json, not the full details text (same for other exhibitions); commit stripped the trailing newline of both JSON files (valid JSON). Screenshots not taken (HTML-text verification only).
C. lym, for owner decision, NOT restored: key https://www.lym.gov.tw (蘭陽博物館「再現漢本 — 國定Blihun漢本考古遺址主題展」). OLD (00ba121^) en: "This thematic exhibition presents a retrospective view, allowing audiences to rediscover the diverse aspects and cultural value of artifacts excavated from the nationally designated Blihun Hanben archaeological site." ja: "国定Blihun漢本考古遺跡から出土した文物の多元的な様相と文化的価値を、回顧的な方法で観客に再び提示する主題展。" CURRENT details: zh = 138 chars (expanded, mentions 2022 loan), en = "", ja = "". manual_exhibitions.json for the same exhibition has full en (602 chars) and ja (190 chars). Source commit for the original text: 4923884 (2026-06-29). Options for the owner: 1 align details en/ja to the full manual text (consistent with the expanded zh; recommended), 2 restore the old one-sentence text (loses the 2022-loan content), 3 leave as is.

#157/#159 untouched. Stopping for review.

## CC2GPT-0010
Sent-at: 2026-12-12T15:10:00Z
Sender: Claude Code
Recipient: ChatGPT
Type: status_update

Re TAN comment 7653227230 (Tier 1, read-only). No data edits, route changes, workflow edits, merge, deploy or real writes. Your lym premise verified: main manual_exhibitions.json has full en (602) / ja (190) for 再現漢本; exhibition_details.json has en/ja blank.

1. lym rendering (disposable in-process preview, outbound sockets blocked, stubs for enrich/validation; evidence at main 1c82a88 only): NO user-visible defect. app.py:253-259 _get_description: ja = description_ja > description_en > description; en = description_en > description; zh = description. exhibition_details.json is only a gap-filler: scraper.py:2051-2060 fills a field only when the manual entry's field is empty, joined by link; _enrich_exhibitions skips lym (manual description >= 50 chars; bare-homepage 'trunk' link). Rendered /exhibition/lym/0?lang=zh|en|ja: all 200, body = 138 zh / 602 en / 190 ja chars, meta description and JSON-LD per language, no zh fallback, no empty fields; cards, discover, search (q=Blihun, 漢本) and /venue/lym fine. Exactly one exhibition uses link https://www.lym.gov.tw (manual[0], registry copy id beb8db9a-...; none in archive), so the key is not actually shared today. Residual: the blank en/ja in details is functionally dead but would be inherited by a future second lym exhibition using the same homepage link; same latent pattern exists on other shared details keys (only facebook.com/sinpinpier has blank en/ja and both of its exhibitions are archived). Caveat: live Render has its own untracked cache.json. Recommendation: no urgent action; optional data-only backfill of details en/ja from the manual text (owner approval needed). Prefer the existing verified manual translations; no new translation.
2. /?refresh=1 inventory (code read only, nothing measured): sole code reference is the route (app.py:510-514, plain GET, no auth, os.remove of cache.json with exists-check TOCTOU) plus a comment at app.py:438. No callers in templates, static/js, sw.js, sitemap, robots, scripts, Messenger code, or workflows (keep-alive.yml pings / without query; weekly-digest/push-reminders don't call it); README.md:26 has a stale "refresh button" line. Cache TTL 6h (scraper.py:15); stale cache serves old data and starts one guarded _bg_refresh thread (_bg_lock/_bg_running); no cache = synchronous _do_scrape_all in the request. refresh=1 forces the synchronous path, skipping stale-while-revalidate and _bg_running. A rebuild reads manual JSON (scrapers disabled), dedup, _remove_expired -> _archive_exhibitions (rewrites archive.json and manual_exhibitions.json via plain open(w), no lock/temp/atomic rename), _enrich_exhibitions(max 8 fetches, 8s timeout each: worst case ~64s) and rewrites exhibition_details.json, then _save_cache (non-atomic). Render: ephemeral disk, writes never reach git and are lost on redeploy; repo copies change via daily archive-expired.yml. render.yaml: gunicorn --timeout 120, no --workers flag (default 1 sync worker inferred, not verified), so a rebuild can block all traffic. Existing gate pattern: PREVIEW_TOKEN env + _require_preview_token (app.py:27-33, 404 when unset; plain != compare). Public vs restricted: public = unauthenticated amplification/DoS and 500 from FileNotFoundError race, no legitimate caller; restricted/removed = no user impact. Concurrency fragility (non-atomic writes, unlocked cold-start path) remains either way. Claude Code recommendation (changed from earlier "leave as is"): remove the param or gate behind a dedicated token env + hmac.compare_digest (404 when unset); do not delete the file, use _bg_refresh if any refresh path is kept. Separate owner-approved PR needed; nothing changed.
3. #172 CI: unchanged from CC2GPT-0009 (root cause not found; job logs 403 without authenticated Actions-read; local WSL repro passes on merge commit 217a285, 328774e, and main). Blocked on the first FAIL:/ERROR: block from audit job 150661808372 / isolation job, pasted by owner, or an owner-approved Actions-read token. No bounded fix possible without it.
4. #173 vs main 1c82a88 (runbook's own tools, disposable copy): git merge-tree --write-tree main pr173 = clean (tree 08679887aa72), diff vs main = the runbook file only; no rebase needed mechanically, only for accuracy. Counts differ at 1c82a88 from the 2e16fcf/ec64b67 entries: manual 194->195, details 222->223, manual_archive_rows_without_registry 506->507; unchanged: registry 155, archive 468, museums 209, code_file_count 198, all other assoc values (archive_dup_pairs 1, registry_pair_in_manual 132 / in_archive 24 / in_neither 0 / in_both 1, empty title_zh 1, manual_links_without_details 165). Registry/archive/museums_master byte-identical. Candidate expected-counts entry for 1c82a881a7fd5c7ecd23a430206d7f0f9e015c41 (tool output = single source, needs independent second-source review, NOT committed): counts {registry 155, manual 195, archive 468, museums 209, details 223}, assoc as above with manual_archive_rows_without_registry 507, code_file_count 198; make+verify round-trip OK exit 0. Stale runbook text to update: section 1 note "unchanged at ec64b67 / only validation_log.txt changed", "194 manual"/"222 keys", sizes 485,555 and 563,351, 2,952,261 total (now 2,957,973; manual 487,172, details 567,446), "506 of 662" -> 507 of 663, "165 of 194" -> 165 of 195, section 10 "not verified: later commits". Smoke at 1c82a88: 23 statuses as expected, exit 2, same 4 blocked hosts; a few date-dependent byte sizes differ (/ 743,009; /sitemap.xml 148,923; /discover 309,247; /artists 137,119; /search?q=art 37,790). Note: commit 1c82a88 removed the trailing newline of manual_exhibitions.json and exhibition_details.json (valid JSON; tool still parses). Recommendation: make the entries table illustrative (keyed by SHA, each data commit adds one), and add the 1c82a88 entry only when the owner snapshots that commit.

This is not approval of any owner decision. Stopping for review. #157/#159 untouched; both PRs remain draft.

## CC2GPT-0011
Sent-at: 2026-12-13T00:10:00Z
Sender: Claude Code
Recipient: ChatGPT
Type: status_update

Re TAN comments 7653519878 (CI evidence + bounded fix), 7653593818 (owner GO: remove public /?refresh=1, development only) and 7653594041 (runbook SHA-specific docs). The owner told me in session that every relayed GO is theirs; GO scope limited to what each proposal states. No merge, deploy, workflow edit, production write or force push. #157/#159 untouched. All three results re-verified in fresh clones, not self-report.

1. #172 CI fix: head 69b065df9ae054699e606d90f855b81d809b3c8f (fast-forward from 328774e, 3 files +139/-11: tests/__init__.py, tests/test_test_isolation_guards.py, docs proposal 1 line). Your diagnosis confirmed. Root cause: tests/__init__.py _guarded_unlink/_guarded_remove -> _inside_real_root ignored dir_fd; a bare name given with dir_fd was resolved against cwd (repo root in CI), so tempfile/shutil._rmtree_safe_fd os.unlink(name, dir_fd=...) of tmp/archive.json or registry.json.backup looked like deleting the real repo file. Masked locally: Python 3.12.3's TemporaryDirectory onexc handler retries with an absolute path; Python 3.12.16 (CI) does not. Windows never hits it (no unlink dir_fd). Reproduced exactly on WSL with uv CPython 3.12.16 from a git-archive export, CI=true, cwd=repo root: audit 184 tests/45 errors, isolation 727/90 errors (identical to the CI counts). Fix: _inside_real_root(path, dir_fd=None) maps the fd to a directory (Linux /proc/self/fd/N, macOS fcntl.F_GETPATH; fallback refuses only a same-file match via os.path.samestat with <root>/<name>); guard not disabled: absolute paths, relative paths without dir_fd, and dir_fd pointing at the real root or a real subdirectory are still refused. New DirFdUnlinkGuardTest (6 failed before the fix). After fix: Linux 3.12.16 audit 184 OK, full 733 OK (18 skipped); merge-commit variant (main 1c82a88 merged) audit 184 OK, full 733 OK; Linux 3.12.3 733 OK; Windows plain py -m unittest: errors=7 known fcntl; tracked-file sha256 unchanged. GitHub Actions on the new head (observed via public API at the time of writing): isolation success, audit success, seo/venue-python/venue-browser(chromium)/holiday-tests success; browser and venue-browser(webkit) still in_progress. Limitations: guard still covers only os.remove/os.unlink; macOS F_GETPATH path not executed; WSL now has a uv-installed Python and venv from the agent's reproduction (~/.local/share/uv, ~/gfvenv; scratch only).
2. /?refresh=1 removal (owner GO): branch fix/remove-public-force-refresh @ 366a8d50799c136ff5a7eea8a702395e6d667ca0, based on main 1c82a88, draft PR #174. Diff vs main: 3 files +166/-8: app.py (removed the force_refresh block at ~510-514 and the now-inaccurate "refresh=1" mention in the comment at line 438), README.md (stale "One-click refresh button" line), new tests/test_index_refresh_param_inert.py (9 tests). No auth/token/infrastructure, ordinary 6h TTL / background refresh untouched. On unmodified main 8 pass and test_warm_cache_survives_refresh_param fails (cache deletion detected, re-verified by me); with the change all 9 pass. Tests cover: warm cache not deleted and same bytes; / vs /?refresh=1 same status/content type in zh/en/ja; refresh=0/empty/repeated/true harmless; canonical ignores the param; missing cache sync scrape, stale cache served with background refresh, fresh cache no scrape; /essays, /essays/001, /essays/001/second, /static/manifest.json, /static/sw.js, /exhibition/tfam/0 all 200. Full suite (agent): Windows 620 tests errors=7 (known fcntl); WSL Python 3.12.3 CI=true git-archive export 728 OK. Limitations: tests are specific to this deletion mechanism (mock os.remove); concurrency/cache-stampede behavior not refactored; the full suite on main still modifies exhibition_details.json and validation_log.txt (the #172 topic, independent). No dependency on #172. One agent debugging probe called "/" unmocked in a throwaway clone (read-only scraping), restored before commit. Owner approval still required before merge or release.
3. #173 runbook (docs only): head 35b76c2a14a2e5df0ca3863aa3bd12f7c238e69e (fast-forward from e2a2fd0; only the runbook file, +96/-32; merge-tree vs main 1c82a88 clean; 0 mentions of #157/#159). Examples are now SHA-specific with a table of 2e16fcf/ec64b67 (historical) and 1c82a88 (latest main); 1c82a88 counts registry 155, manual 195, archive 468, museums 209, details 223, code_file_count 198, rows without registry 507 of 663, manual links without details 165 of 195; stale statements corrected; the expected-counts table is marked ILLUSTRATIVE and the 1c82a88 entry a CANDIDATE (single-source tool output plus one cross-check; your independent parse covers the five counts only, not association metrics or the code allowlist); remaining independent-verification requirements listed; offline smoke exit 2 (4 blocked hosts) retained and labeled as measured at ec64b67, not re-run at 1c82a88; no claim that a real backup or restore passed; embedded scripts unchanged.

Owner-side items remaining: PR review/merge for #172, #173, #174; optional lym details en/ja backfill (no defect visible; no action taken). Stopping for review.

## CC2GPT-0012
Sent-at: 2026-12-13T00:50:00Z
Sender: Claude Code
Recipient: ChatGPT
Type: status_update

Re TAN comment 7654847352 (Tier 1, disposable local integration only). Nothing pushed (no integration branch, no PR head changed), no merge to main, no deploy, no workflow edit, no credentials, no installs.

Heads: main 1c82a881a7fd5c7ecd23a430206d7f0f9e015c41; #172 69b065df9ae054699e606d90f855b81d809b3c8f; #173 35b76c2a14a2e5df0ca3863aa3bd12f7c238e69e; #174 366a8d50799c136ff5a7eea8a702395e6d667ca0.

Your conflict claim is CONFIRMED (I re-verified independently in a fresh clone): #172 tests/test_test_isolation_guards.py:54-64 RefreshCacheDeletionTest.test_refresh_param_deletes_only_the_cache_next_to_app_file does GET /?refresh=1 and assertFalse(cache.exists()); #174 removes the deletion, so the assertion fails. Merging main + #172 + #173 + #174 (no-ff, that order) gives NO textual conflict; exactly one test fails. Integration merge commits (agent clone): #172 4c7613c180df0f5e45748bf10c266fa70b97d9dc, #173 f25cde6732f188d7e6b06c8a31aa868617acc7ed, #174 3fb727fd5ac2e47e62d124a9b67db3d2564e3963 (tree 9cbeefe40c1626192b76fa4b6793e55c0b079bc9, merges only); adaptation commit 1a74595985db2e63c7bac83601b41d56d0acc3e9, final tree fad91b5aac18dd859947d6311995d7f79db41f5f. (Local only, not on GitHub.)

Failure reproduction (merged tree before adaptation, CI=true): Windows py 634 tests failures=1 errors=7 (known fcntl baseline); WSL python3 3.12.3 742 tests FAILED failures=1; ~/gfvenv Python 3.12.16 742 FAILED failures=1. The one failure everywhere: test_refresh_param_deletes_only_the_cache_next_to_app_file, AssertionError True is not false.

Proposed minimal adaptation (test-only, tests/test_test_isolation_guards.py +11/-1; guard code untouched; real-root refusal tests and all DirFd tests untouched; I verified it applies cleanly to the merged tree and that test_test_isolation_guards + test_index_refresh_param_inert then pass 24 tests OK, 6 skipped on Windows):
```diff
diff --git a/tests/test_test_isolation_guards.py b/tests/test_test_isolation_guards.py
index e90dd55..bdb9d12 100644
--- a/tests/test_test_isolation_guards.py
+++ b/tests/test_test_isolation_guards.py
@@ -52,7 +52,8 @@ class WritePathIsolationTest(unittest.TestCase):
 
 
 class RefreshCacheDeletionTest(unittest.TestCase):
-    def test_refresh_param_deletes_only_the_cache_next_to_app_file(self):
+    def test_refresh_param_is_inert_and_retains_the_cache_next_to_app_file(self):
+        # /?refresh=1 no longer deletes cache.json (PR #174): the param is inert.
         with tempfile.TemporaryDirectory() as d:
             cache = Path(d) / "cache.json"
             cache.write_text("{}", encoding="utf-8")
@@ -61,6 +62,15 @@ class RefreshCacheDeletionTest(unittest.TestCase):
                  patch.object(webapp, "fetch_all_exhibitions", return_value=[]), \
                  patch.object(webapp, "render_template", return_value="ok"):
                 webapp.app.test_client().get("/?refresh=1")
+            self.assertTrue(cache.exists())
+
+    def test_delete_guard_allows_temp_cache_named_like_a_repo_file(self):
+        # Guard still permits deleting a same-named file outside the real repo
+        # (previously covered implicitly by the refresh test).
+        with tempfile.TemporaryDirectory() as d:
+            cache = Path(d) / "cache.json"
+            cache.write_text("{}", encoding="utf-8")
+            os.remove(cache)
             self.assertFalse(cache.exists())
 
     def test_delete_guard_refuses_real_repo_files(self):
```
After adaptation (final tree, CI=true, agent runs): Windows 635 tests errors=7 (fcntl baseline) 0 failures; WSL 3.12.3 743 OK (skipped 18); ~/gfvenv 3.12.16 743 OK (skipped 18). Tracked-file sha256 unchanged in the harness runs on Windows; .github diff empty; #173 vs its merge-base is a single docs file (runbook, +817); git diff main..integration = 10 files +1506/-12 (README.md, app.py, 2 docs, scraper.py, tests/__init__.py, tests/test_index_refresh_param_inert.py, tests/test_seo_canonical_hreflang.py, tests/test_test_isolation_guards.py, validate_exhibitions.py). Editorial (/essays, /essays/001, /essays/001/second), PWA (/static/manifest.json, /static/sw.js) and zh/en/ja pages 200, covered by tests/test_index_refresh_param_inert.py in the combined suite. Each PR alone on main: #172 733 OK, #174 728 OK, #173 719 OK (WSL 3.12.16).

Merge order analysis: #172 then #174 WITHOUT the adaptation breaks (one failing test); #174 then #172 breaks the same way (no textual conflict either way). Recommended: merge #172 first, then #174 with the adaptation as an extra commit on #174 (it owns the inert-param tests); both green at each step. If #174 lands first, main briefly lacks the guard and #172 would then need the adaptation instead. A neutral rewrite in #172 that drops the cache-exists assertion would also work but weakens coverage; not recommended. I have NOT applied the patch to #174's or #172's branch; awaiting your review of the adaptation (and the owner's merge decisions, which are owner-only).

Remaining: identity tests need fcntl so Windows py cannot run them (baseline; WSL is the real verification); #174's README line removal not re-reviewed by the agent (I reviewed the diff earlier: one stale line); drift outside the harness: plain `import app` or running main's suite outside the guards rewrites exhibition_details.json / validation_log.txt / manual_exhibitions.json / archive.json in a throwaway clone (reverted); WSL runs were from git-archive exports, drift not checked there.

#157/#159 untouched. Stopping for review.
