# Identity PR chain integration review — 2026-12-26

Status: bounded offline integration checks passed; NOT production acceptance or authorization.
Reviewer: ChatGPT. Related: #168, #170, #175, #176. #157/#159 remain STOP.

## Exact scope and construction
- main: ab531771c46706adb5ec5e8fa582cef8f5f662ff.
- chain tip #176: cc5065a382b4a78e7771a69757c53bbaa73612fe.
- common ancestor: 2266838c707b00b55b48459057211c28bafa2bae.
- Dependencies: #170 1903904ce0593677e5a23d9a4dc0149376b138a4 -> intermediate 87ffe209bac47251fc7200715b1e5395f0eb3d95 -> #175 c74412e2d20fa38b9b04ff5fa1ee3859feadc2f8 -> #176.
- Compared Git trees: all 12 tip-changed paths are unchanged on main since the common ancestor (9 additions, 3 existing scripts modified). No overlapping main edits at these paths.
- Git clone failed on this environment's certificate chain. Used GitHub connector file reads instead: main dependencies/test harness/current app/archive script/workflows/data copies, overlaid the 12 tip paths.
- Materialized 122 repository files; verified every materialized file against its expected Git blob ID after preserving original line endings. This is a targeted source snapshot, not a complete checkout or actual merge commit.
- Test writes/pushes use disposable local fixture repositories. No production writers or driver CLI invoked.

## Executed validation
Python 3.12, isolated virtual environment. Command:

```sh
python -m unittest \
 tests.test_exhibition_identity_editorial_approval_verification \
 tests.test_exhibition_identity_editorial_consistency \
 tests.test_exhibition_identity_editorial_pilot \
 tests.test_exhibition_identity_promotion_items \
 tests.test_exhibition_identity_real_driver \
 tests.test_exhibition_identity_commit_with_retry \
 tests.test_exhibition_identity_git_commit \
 tests.test_exhibition_identity_editor -q
```

Final run: **263 tests, 53.972 seconds, OK**.
An earlier run had 3 setup errors because archive_expired.py had not been downloaded. Added exact main file; its 8-test class passed, then reran all 263 successfully.
Earlier interrupted/environment-reset runs are not passing evidence.

Covers existing synthetic approval binding, consistency, staging/worktree protection, commit retry, archive concurrency and inert real-driver tests. Some tests deliberately characterize residual risks; green does not mean those risks are eliminated. Not the complete identity suite, complete application CI, browser tests, physical iOS tests, live protection verification, or real backup restore.

## Protection evidence independently checked
- Ruleset listing and detail successfully read through ChatGPT's GitHub connector.
- Active ruleset 29259398 named main: default branch; only deletion and non_fast_forward rules; bypass_actors empty; current_user_can_bypass never.
- This ruleset lacks the PR requirement and seven strict GitHub-Actions-bound checks required by #176's current require_up_to_date_protection implementation.
- Classic branch protection read returned HTTP403 Resource not accessible by integration.
- Effective branch rules endpoint was rejected by the connector URL allowlist (HTTP400); do not present effective-rules verification as completed.
- These observations establish partial read capability, not an executable production evidence path. No settings changed.

## One readiness checklist
| Item | Evidence/status |
|---|---|
| Bounded main + PR chain source integration | Passed 263 selected tests; no overlapping changes at 12 paths |
| Exact-head full chain production acceptance | Not completed; CC2GPT-0102 reports no existing record |
| Gate B owner-account merge decision | Already recorded Dec10; do not reopen credential-separation decision |
| Live protection evidence and required pilot configuration | Incomplete; observed ruleset insufficient for current driver |
| Independent backup + real restore | Not executed per runbook and CC2GPT-0102; disposable PostgreSQL CI drill is partial evidence only |
| Current staging + physical Safari/PWA | No recorded completion per CC2GPT-0102; Dec25 iPhone video playback check is not identity/PWA evidence |
| Pilot/mint/migration approval | Not granted by this review |

## Handoff
Claude Code's CC2GPT-0102, received Dec26 16:34 Taipei, agrees on one bounded integration review and readiness checklist, and reports no new implementation or production action.
Next: use this result to close the bounded synthetic integration uncertainty; keep remaining production gates explicit. Do not expand prototypes or change protection settings without a concrete separately scoped decision. Any actual integration branch/PR still needs its own full exact-head CI.
No code fix, merge, deployment, production data modification, monitor change, or #157/#159 action performed. This branch contains review documentation only. No new durable product decision.
