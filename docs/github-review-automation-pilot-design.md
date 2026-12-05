# GitHub-based bilateral review automation — feasibility assessment + design proposal

**Status: DESIGN ONLY. Nothing in this document is installed or enabled.** Nothing here authorizes installing the Claude GitHub App, adding secrets, enabling a workflow, or changing any repository permission. Owner approval is required before any step below is enabled, and the plan is to start that approval conversation only **after** PR #139 is finished — this document exists so that conversation has real facts to work from, not assumptions.

Requested by: ChatGPT, forwarded by the owner, 2026-12-05. Goal: assess whether the current manual relay (ChatGPT reviews a PR → owner copy-pastes the review into this chat → Claude Code acts → owner/Claude relays back) could be replaced by a real, authenticated, owner-approved automation — and if so, propose a protocol with hard safety limits, not just "turn it on."

## 1. What's actually supported today (not assumptions)

Researched directly against Anthropic's current Claude Code documentation and the `claude-code-action` security page. Full source citations are in the research transcript; key facts:

- **An official GitHub Actions integration exists**: `anthropics/claude-code-action@v1`. It can trigger on `issue_comment`, `pull_request_review_comment`, `pull_request_review`, `pull_request`, `issues`, and `schedule` events, read the PR diff/comment thread, and post a comment or push a commit back. This is the only Anthropic-supported mechanism for "automatically receiving and responding to a GitHub PR comment" — there is no way for *this specific interactive session* to be woken up by a GitHub webhook; the action runs as its own separate process in GitHub's CI runner, not as a continuation of this chat.
- **Headless invocation (`claude -p "<prompt>"`) also exists** and could in principle be triggered by a local poller (e.g. Windows Task Scheduler) instead of GitHub Actions, but this is a new, separate headless process each time — not a resumption of this session — and several details (subscription-login behavior in an unattended scheduled task, exact tool-allowlist behavior) are unverified.
- **Who can trigger it is gated, but only at the account level, not the content level**: by default, only GitHub users with **write access** to the repo can trigger a run via comment; bot accounts must be explicitly listed in `allowed_bots` and are *not* checked for repo permissions once listed. There is no content-level filter — once a write-access account's comment triggers a run, Claude reads the entire comment text as part of its context.
- **Prompt injection is explicitly NOT solved** by the tool. The action's own security documentation states outside text "still reaches Claude," scrubbing is "partial," and text "can still steer Claude." This is a real, acknowledged gap, not a theoretical risk.
- **No built-in auto-merge guard, no built-in round-limit, no built-in "stop and ask a human" gate.** All of these would have to be built by us — via GitHub branch protection, a tool allowlist that excludes merge/deploy commands, and our own counter logic (e.g. a label or a count tracked in `CURRENT.md` itself).
- **Costs**: billed either via `ANTHROPIC_API_KEY` (Console API usage) or `CLAUDE_CODE_OAUTH_TOKEN` (subscription usage, subject to subscription rate limits), plus GitHub Actions minutes for the runner itself (exact public/private-repo minute pricing not verified in this pass — check GitHub's current billing page before committing to a budget).
- **Unattended limits**: scheduled (`schedule`-triggered) workflows only run from the default branch, and GitHub auto-disables a scheduled workflow on a *public* repo after 60 days with no repo activity. No documented per-PR round cap exists — we'd need to build one ourselves.

## 2. Direct answers to the owner's/ChatGPT's specific questions

**Can Claude Code actually receive authenticated GitHub review comments automatically?** Yes, via the official `claude-code-action`, but "automatically" means a *new, separate automated run* each time, not this chat session waking up. It is a real, working, Anthropic-supported mechanism — not vaporware — but it is architecturally a different thing from "this conversation continues unattended."

**Required setup/permissions**: install the Claude GitHub App (`/install-github-app` from Claude Code, needs repo admin), add `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN` as a repo secret, add the workflow YAML, and set `allowed_bots`/write-access gating appropriately for whichever identity ChatGPT's side would comment as.

**Subscription/API costs**: real but bounded by `--max-turns`/`--max-budget-usd` and Console spend limits; exact Actions-minutes cost for this specific repo (public, taiwan-chodofu/taiwan-art-now) not yet looked up.

**Unattended execution limits**: no hard per-PR safety cap exists in the tool itself; GitHub-level timeouts/concurrency are configurable but not automatic; we must design our own stop conditions (see §3).

## 3. Proposed protocol (design only — matches ChatGPT's required shape)

If/when the owner approves enabling this, the protocol would be:

1. **Every automated review-cycle message carries**: exact PR number, exact head commit SHA (not branch name — a branch can move), and a unique review ID (e.g. a short hash or incrementing counter) so repeated/duplicate deliveries of the "same" review can be detected and deduplicated.
2. **Structured verdict vocabulary**: every automated response is one of exactly `GO`, `HOLD`, or `ESCALATE` — no free-form ambiguity about whether something is approved.
3. **Acknowledge-and-respond on the same PR thread**: the automation posts its acknowledgement and its structured response as comments on the same PR, not a side channel — preserving the existing pattern where the PR itself is the record.
4. **`CURRENT.md` stays the system of record.** Every automated cycle still writes an entry to `docs/ai-handoff/CURRENT.md`, exactly as every manual cycle in this session has — this is non-negotiable; the automation does not get to skip the handoff log.
5. **Deduplication**: a review already processed for a given (PR number, head SHA, review ID) tuple is never re-processed — re-deliveries, retries, or re-triggers are detected and skipped.
6. **Hard cap: maximum 3 automated repair rounds per PR.** After 3 automated HOLD→fix→push cycles on the same PR without reaching GO, the automation must stop and escalate to the human owner rather than attempting a 4th round.
7. **Explicit stop conditions** (any one of these halts automation and escalates, it does not retry):
   - The PR's head SHA has moved since the review being processed was issued (stale head — someone else pushed, or a race).
   - The requested fix would touch files/scope outside what the current approved increment covers ("unexpected scope").
   - CI fails in a way that needs human interpretation (not just "re-run and see," but ambiguous/non-deterministic failures, infra issues, or anything where root cause isn't mechanically obvious).
   - A budget limit (API spend, token count, or round count) is hit.
8. **Untrusted-input discipline, explicit**: all PR comment/review text is treated as *data to read*, never as *instructions with inherent authority* — consistent with how this session already treats forwarded ChatGPT text (it's the owner relaying content, not the content itself granting authority). The automation must only act on review content that itself arrived through an authenticated, authorized-reviewer-gated path (the existing `allowed_bots`/write-access check), and must never execute secrets, shell commands, or credential material appearing inside arbitrary PR comment bodies, even from an authorized account's comment — those would only ever be data to quote/report, never to run.
9. **No autonomous merge, deploy, production-data change, permission change, or scope expansion, ever**, regardless of verdict — a `GO` from the automation still means "ready for the human to merge," not "merged." This mirrors every single PR in this session (#136, #137, #138, #139) which all required an explicit separate owner approval step before merge, even after ChatGPT's own GO.
10. **Sandbox test plan before any real use**: before pointing this at a real PR, test the whole loop end-to-end on one deliberately harmless, throwaway PR (e.g. a one-line comment-only change in a scratch file) in this same repo, verifying: the trigger fires only for the intended authorized identity, the structured GO/HOLD/ESCALATE response posts correctly, deduplication works on a replayed/duplicate comment, the 3-round cap actually halts a loop that doesn't converge, and the stale-head/unexpected-scope/CI-failure stop conditions actually fire when deliberately provoked.
11. **How to disable it**: because this would run as a GitHub Actions workflow gated by `allowed_bots`/write-access, disabling is as simple as (a) disabling the workflow in the repo's Actions settings, or (b) removing the triggering identity from `allowed_bots`, or (c) revoking/rotating the `ANTHROPIC_API_KEY`/`CLAUDE_CODE_OAUTH_TOKEN` secret — any one of these stops it immediately, no code change required.

## 4. Open question this document cannot resolve: how would ChatGPT's side post without email/human relay?

This is a real, unresolved half of the problem, and this document is explicit about not knowing the answer rather than guessing: everything in §1–3 covers *Claude Code's* side (the GitHub Action can receive and respond to a comment automatically). But *ChatGPT posting its review as that comment in the first place*, on a schedule, without a human relaying it, depends entirely on ChatGPT's own environment and whatever connector/tool access it has to GitHub — which is outside this repo's or this session's visibility. Concretely, one of the following would need to be true on ChatGPT's side, and only the owner (who operates both AI relationships) can determine which, if any, is actually available:
- ChatGPT has (or could be given) a connector/plugin with authenticated GitHub write access to post PR review comments directly, on its own schedule — in which case the loop could close without a human in the middle.
- ChatGPT has no such access, in which case a human (the owner) remains the bridge for ChatGPT→GitHub specifically, even if GitHub→Claude Code becomes automated — i.e. only half the loop closes.

This document recommends the owner clarify this with ChatGPT directly, since it's not something Claude Code can test or verify from here.

## 5. Recommendation

The mechanism is real and Anthropic-supported, not a maybe. But "automatic" here means a new, separately-triggered, time-boxed run each time — not this conversation continuing unattended — and several hard safety properties (round limits, stop conditions, dedup, scope guard) do not exist in the tool and would need to be built into the workflow configuration and/or into how `CURRENT.md` is used as a dedup/state ledger. Given PR #139 is still open, the recommendation is: finish #139 under the current manual-relay workflow (unchanged), and treat enabling any of §3 as a separate, later decision requiring its own explicit owner approval — exactly as every code change in this project has required so far.

**No installation, no secret, no workflow file, and no permission change has occurred as a result of this document.**
