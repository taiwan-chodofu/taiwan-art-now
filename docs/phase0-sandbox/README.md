# Phase 0 bilateral communication sandbox

This file exists for exactly one purpose: to give the Phase 0 comment-round-trip pilot (see
[`docs/github-review-automation-pilot-design.md`](../github-review-automation-pilot-design.md), §4b)
a harmless, throwaway PR to test against.

**This PR makes no functional change to the project.** It adds this README and a draft (non-active)
workflow file for review. Nothing in this PR installs, activates, or enables any automation. The
draft workflow file is intentionally named with a `.yml.draft` extension and lives outside
`.github/workflows/` so GitHub Actions cannot execute it, even accidentally.

## What this PR is for

1. A stable, dedicated place for the Phase 0 ping/ack protocol to be exercised once (and only once)
   the owner approves actually activating the draft workflow.
2. A safe place for ChatGPT to post one harmless, non-triggering identity-verification probe comment,
   to confirm what GitHub identity its posts actually arrive as. That probe is expected to NOT match
   the structured trigger format below, and is not expected to produce any automated response, because
   no workflow is active yet.

## Identity probe result (2026-12-05)

ChatGPT posted its probe comment (id `7430326934`). Findings: it arrived under GitHub login
`taiwan-chodofu` (the repo owner's own account) with `author_association: OWNER`, and
`performed_via_github_app` set to the `chatgpt-codex-connector` GitHub App (app id `1144995`,
owned by the `openai` org). In other words, a comment from ChatGPT's connector is
**indistinguishable from the human owner typing a comment** if only `user.login` is checked —
both are the same GitHub identity. The revised draft workflow (`phase0-echo-workflow.yml.draft`)
requires both the login AND the confirmed app-id match for this reason. This is a materially
weaker trust boundary than a dedicated bot account would have given, and is called out
explicitly for the owner to accept or reject before any activation.

## Revision 2 (2026-12-05)

The first draft was held by ChatGPT: it used `git.createRef` for an atomic claim, which actually
requires `contents: write` — contradicting the workflow's own declared `contents: read` and the
"no code-edit access" constraint. The draft has been rewritten to drop that mechanism entirely
and use a read-mostly design with best-effort, explicitly-non-atomic comment-based dedup instead
(plus several other fixes: exact-PR gating, silent-ignore for anything not matching, a job
timeout, a pinned action SHA, separating real API failures from "duplicate found," and rechecking
the head SHA as late as possible). Full rationale is in the workflow file's own header comment.

## Status

Sandbox / preparation only. Not for merge. Still NOT activated — the draft file remains outside
`.github/workflows/`. See `docs/ai-handoff/CURRENT.md` for the current handoff state and
`docs/github-review-automation-pilot-design.md` for the full design.
