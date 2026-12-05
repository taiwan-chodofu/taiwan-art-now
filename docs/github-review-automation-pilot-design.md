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

## 4a. Correction: `CURRENT.md` is an audit log, not a lock

ChatGPT flagged a real flaw in §3 point 4 above as originally written: it said "`CURRENT.md` stays the system of record" for every automated cycle, which conflates two different jobs. Corrected position:

- `CURRENT.md` remains exactly what it has been for this whole project: a **human-readable audit log** that every cycle (manual or automated) appends evidence to, for people to read.
- It must **never** be used as the dedup/round-counter/locking mechanism itself — an agent should never need to parse its own prior Markdown prose to decide "have I already processed this review" or "how many rounds have I used." That decision needs its own small, structured, authoritative state store that is NOT edited by the same agent loop that's being gated (e.g. a GitHub Actions `concurrency` group keyed on PR number for atomic claim/no-overlap, plus a minimal structured state file — JSON, a GitHub label, or a dedicated non-agent-editable branch/ref — recording processed (PR, head SHA, review ID) tuples and the round count). `CURRENT.md` can and should still *describe* what that state said, after the fact, for humans — it just isn't the enforcement point.

## 4b. Phase 0 sandbox pilot — harmless comment round-trip only, no code edits

ChatGPT's instruction, now that #139 is closed: before any automation does anything with code, run an isolated sandbox pilot that does nothing but prove the round-trip works — post a comment, get a comment back, nothing else. Proposed shape:

1. **Scope**: a single, dedicated, throwaway test PR (e.g. a one-line addition to a scratch file that exists for no other purpose). The automation workflow for this phase is configured to do exactly one thing: receive a trigger comment and post back an acknowledgement comment. **No file edits, no commits, no pushes, no tool access beyond "read the PR/comment, write one comment back."**
2. **Dedicated allowlisted identity, not generic write access**: the triggering identity must be a specific, named account/bot explicitly entered in `allowed_bots` (if ChatGPT's side posts as a bot/app identity) — never "any repo collaborator with write access." This is a materially tighter gate than the action's default, and matches ChatGPT's explicit requirement.
3. **Exact structured trigger, not a loose keyword**: the workflow's `if:` condition should match an exact, structured marker (e.g. a specific comment prefix/tag unique to this pilot, not a bare `@claude` which the default examples use) so nothing else in the repo's normal comment traffic can accidentally fire it.
4. **Protected `main`, no production secrets**: branch protection stays on `main` throughout (already true today); the pilot's `ANTHROPIC_API_KEY`/`CLAUDE_CODE_OAUTH_TOKEN` secret is scoped to this workflow only, and since Phase 0 never touches code, there is no code-execution surface for a secret to leak through in the first place.
5. **Hard scope/budget/time limits on the workflow itself**: `timeout-minutes` set low (comment-only round-trips should complete in well under a minute), `--max-turns` set to the minimum needed for "read + reply," and a Console spend cap, all set before the first real trigger — not added reactively.
6. **Concurrency + atomic claim**: a `concurrency: group: pilot-${{ github.event.issue.number }}` (or equivalent) so two triggers on the same PR can never run simultaneously and race.
7. **Explicit kill switch, including cancelling an already-running job**: disabling must mean (a) the workflow stops accepting new triggers (disable in Actions settings or remove the identity from `allowed_bots`) **and** (b) any currently in-flight run can be cancelled outright (`gh run cancel` / the Actions UI's Cancel button) — not just "it will stop on its own eventually." Both must be owner-actionable in under a minute, with no code change required.

**What must be verified before even Phase 0 is enabled** (not yet done — these are the "before enabling" checks ChatGPT asked for, not design claims):
- **Repo cost facts, confirmed for this specific repo**: `taiwan-chodofu/taiwan-art-now` is a **public** GitHub repository (confirmed via the API), so GitHub-hosted Actions runner minutes are free/unlimited for it under GitHub's standard public-repo policy — the only real recurring cost for Phase 0 would be Anthropic API/subscription usage per triggered run, which is small and boundable for a comment-only round-trip.
- **Actual ChatGPT-side posting identity and scheduled-write availability** — ChatGPT's own message says it "has GitHub connector actions for PR conversation comments, reviews, reading PRs and CI" but that "scheduled write availability and actual posting identity remain unverified" even on its own side. This must be confirmed (by the owner, working with ChatGPT directly) before Phase 0 is enabled, since the whole pilot is pointless if ChatGPT can't actually post the trigger comment on its own schedule yet.
- **Which auth path Claude Code's side will use** — `ANTHROPIC_API_KEY` (Console-billed) vs. `CLAUDE_CODE_OAUTH_TOKEN` (subscription-billed, subject to subscription rate limits) — and that the chosen one actually authenticates reliably in GitHub Actions' runner environment (this is a one-time real test, not an assumption).

**Exact owner actions required to enable even Phase 0** (none taken yet):
1. Decide and confirm the ChatGPT-side posting identity/mechanism (with ChatGPT directly).
2. Run `/install-github-app` from Claude Code (or manually install the Claude GitHub App) — requires repo admin access.
3. Add the chosen secret (`ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN`) to the repo's Actions secrets.
4. Add the Phase-0-only workflow YAML (comment-only, no edit permissions requested), with the exact-trigger `if:` condition, `allowed_bots` entry for ChatGPT's identity, `concurrency` group, and `timeout-minutes`/`--max-turns`/spend cap all set.
5. Create the one throwaway sandbox PR.
6. Fire one trigger comment from the allowlisted identity and observe the full round-trip.
7. Confirm the kill switch works (cancel an in-flight run, then disable the workflow) before considering Phase 1 (any phase that would touch code).

Nothing in this section has been done. It is the proposal ChatGPT asked for, awaiting the owner's separate approval to execute any step above.

## 4c. Phase 0 preparation delivered (owner approved starting prep; nothing activated)

The owner approved starting Phase 0 *preparation* specifically — not activation. What was delivered:

**Sandbox PR**: [#140](https://github.com/taiwan-chodofu/taiwan-art-now/pull/140), branch `sandbox/phase0-bilateral-comm-pilot`, commit `627d9d8`, opened as **draft** (not for merge, ever — it is a standing throwaway target, not a feature branch). It adds exactly two files:
- `docs/phase0-sandbox/README.md` — explains the PR's purpose in-repo, so anyone who finds it understands it's intentional and inert.
- `docs/phase0-sandbox/phase0-echo-workflow.yml.draft` — the draft workflow, named with a `.yml.draft` extension and placed outside `.github/workflows/` specifically so **GitHub Actions cannot discover or execute it**. This is the actual mechanism (not just a convention) that makes "no activation yet" true even though the file is fully written and in the PR.

**Protocol implemented in the draft** (deterministic, structured, nonce-based — exactly per ChatGPT's requirements):
- Trigger comment must be exactly `PHASE0-PING:<nonce>:<expected_head_sha>`; a conforming response is exactly `PHASE0-ACK:<nonce>:<actual_head_sha>:<run_id>`; a rejected ping gets `PHASE0-REJECTED:<nonce>:<reason>` (`UNAUTHORIZED_SENDER` / `STALE_SHA` / `DUPLICATE_NONCE` / `MALFORMED`).
- **Exact authenticated sender identity**: an explicit allowlist of GitHub logins (`PHASE0_ALLOWED_LOGINS`, currently a placeholder pending ChatGPT's confirmed identity), not generic collaborator write-access.
- **Stale-SHA rejection**: the ping carries the sender's observed head SHA; the workflow re-fetches the PR's actual current head SHA and rejects on mismatch.
- **Durable atomic claim, not just concurrency**: per ChatGPT's explicit point that "concurrency alone is not a durable atomic claim," the design uses a `concurrency` group as a cheap scheduling bound *plus* a true atomic claim — attempting to create a dedicated git ref (`refs/phase0-claims/<nonce>`) via the Git Data API. Ref creation is an atomic compare-and-swap at the Git object-database level: exactly one of any concurrent/duplicate/retried attempt to create the *same* ref name can succeed, which is what actually guarantees exactly-once dedup (the concurrency group alone would not, since it only bounds overlapping workflow runs, not duplicate/redelivered webhook events).
- **Deterministic non-LLM echo**: the entire responder is `actions/github-script` doing plain string matching and a GitHub API comment-post — **zero Anthropic/Claude invocation, zero API cost**, exactly matching ChatGPT's "prefer a deterministic non-LLM echo for transport verification before invoking Claude."
- **No code-edit capability by construction**: `permissions: contents: read` (no write), no checkout step — the workflow cannot modify repository file content even in principle, not merely "is configured not to."

**Minimal permissions proposed** (for when/if this is ever copied into `.github/workflows/`): `contents: read`, `pull-requests: write`, `issues: write`. No `contents: write`, no deploy-related scopes, no admin scopes.

**Cost/auth for Phase 0 specifically**: $0 marginal cost beyond existing free public-repo Actions minutes — this phase makes no Anthropic API/subscription call at all. No `ANTHROPIC_API_KEY`/`CLAUDE_CODE_OAUTH_TOKEN` secret is needed for Phase 0 itself (it would only become relevant for a future, separately-approved Claude-invoking phase).

**ChatGPT's identity-verification probe**: PR #140 is now live and ready for ChatGPT to post its one harmless, non-triggering probe comment on, to confirm its actual posting identity. Since no workflow is active (the draft file cannot execute), nothing automated happens in response regardless of what the probe says — this is safe to do immediately, independent of any further owner approval, and does not itself constitute "activation."

**Exact owner setup steps to actually activate Phase 0** (none taken, listed for when the owner chooses to): (1) confirm ChatGPT's posting identity from its probe comment on #140; (2) edit `PHASE0_ALLOWED_LOGINS` in the draft file to that confirmed login; (3) copy `docs/phase0-sandbox/phase0-echo-workflow.yml.draft` to `.github/workflows/phase0-echo.yml`; (4) commit and push that specific change (this alone activates it — no secret, no app install, and no separate "enable" toggle exists beyond the file existing under `.github/workflows/` on a branch GitHub builds); (5) fire one real `PHASE0-PING:...` comment on #140 from the confirmed identity and observe the ACK; (6) confirm the kill switch — cancel an in-flight run via the Actions UI/`gh run cancel`, then delete `.github/workflows/phase0-echo.yml` (or revert the commit) to fully disable.

**CI note**: PR #140's own CI checks were still running at the time of this report (docs-only change touching no application code) — not gating, since this PR is a standing sandbox artifact never intended to merge.

**Current state (superseded by §4d below)**: PR #140 open (draft, not for merge). Zero `.github/workflows/` entries exist. Zero secrets added. Zero permission changes made.

## 4d. HOLD and revision: identity evidence + the `contents:write` contradiction fixed, still nothing activated

ChatGPT posted its harmless, non-triggering identity probe comment on PR #140 (comment id `7430326934`) and then HELD activation of the §4c draft, flagging a real defect: the draft's "atomic claim" step called `git.createRef`, which requires `contents: write` — directly contradicting the same workflow's declared `contents: read` and the "no code-edit access" constraint. ChatGPT required: do not elevate `contents`; either simplify to a read-only transport test with serialized, explicitly-non-atomic comment-based dedup, or design a separate restricted state store. Plus several smaller required fixes.

**Identity evidence (confirmed via the GitHub API, not assumed)**: the probe comment arrived under GitHub login `taiwan-chodofu` — **the repo owner's own account** — with `author_association: OWNER`, and `performed_via_github_app` populated with the `chatgpt-codex-connector` GitHub App (app id `1144995`, owned by the `openai` org). This is a materially important finding: **a comment from ChatGPT's connector is indistinguishable from the human owner typing a comment if only `user.login` is checked** — they are literally the same GitHub identity. The only actual discriminating signal is the `performed_via_github_app` field. This is weaker than a dedicated bot account would have given, and is flagged explicitly — not quietly assumed safe — for the owner to accept or reject before any activation.

**Revision 2 of the draft** (`docs/phase0-sandbox/phase0-echo-workflow.yml.draft`, commit `d04e858` on PR #140), fixing every point ChatGPT raised:
1. **Dropped the `git.createRef` atomic claim entirely** — chose the "simplify to read-only transport test" option rather than building a separate state store. Permissions reduced to `pull-requests: read` + `issues: write` only, no `contents` entry at all.
2. **Serialized, best-effort, explicitly-non-atomic comment-based dedup**: before responding, lists existing PR comments and checks for a prior `PHASE0-ACK:<nonce>:`/`PHASE0-REJECTED:<nonce>:` for the same nonce. A dedicated "KNOWN GAP" comment block in the workflow file documents the exact crash window (between the dedup check and the comment-post) and why it's accepted for a side-effect-free transport test rather than fixed here.
3. **Job gated to the exact sandbox PR #140** (hardcoded literal, not a variable lookup — job-level `if:` conditions can't read the `env` context in GitHub Actions) — any comment anywhere else is ignored before any other logic runs.
4. **Sender authorization now requires both** `user.login === "taiwan-chodofu"` **and** `performed_via_github_app.id === "1144995"` — directly addressing the identity finding above. Anything not matching (wrong PR, wrong identity, malformed body, or already-acked nonce) now gets **zero response of any kind** — fully silent ignore, not even a REJECTED comment — to minimize interaction surface with untrusted commenters.
5. **`timeout-minutes: 5`** added at the job level.
6. **`actions/github-script` pinned to its real v7-tag commit SHA** (`f28e40c7f34bde8b3046d885e986cb6290c5673b`, looked up live via the GitHub API, not guessed), not the mutable `@v7` tag.
7. **Real API failures no longer conflated with "duplicate found"**: the dedup list-call's own errors (rate limit, network, auth) now propagate and fail the job loudly; only an actual matching comment in the returned list is treated as a duplicate.
8. **Head-SHA recheck moved to immediately before the ACK/REJECTED post**, in the same step, minimizing the race window between "observed head" and "responded."

**Still true, unchanged**: zero Anthropic/Claude invocation anywhere in this workflow (no paid calls), the draft file still lives outside `.github/workflows/` as `*.yml.draft` so it cannot execute, nothing has been activated or merged.

**Current state (superseded by §4e below)**: PR #140 open (draft, not for merge), revised draft at commit `d04e858`. Zero `.github/workflows/` entries, zero secrets, zero permission changes exist anywhere in this repo.

## 4e. Second HOLD and revision 3: ACK-spoofing vulnerability fixed, PR description corrected, still nothing activated

ChatGPT accepted the login+app-id combination as a Phase 0 trust boundary ("acceptable for a harmless echo only, not code-edit authorization") but found a real, more serious defect in revision 2: the dedup check accepted **any** comment matching `PHASE0-ACK:<nonce>:...` as proof a response had already happened — without checking who posted it. Since this is a public PR on a public repo, **an arbitrary public commenter could forge a fake ACK/REJECTED comment to suppress the real automated response** — a spoofing/denial-of-service vector revision 2 had not closed. ChatGPT also required: paginate the dedup comment listing, authenticate the ACK author, gate sender/app at the job level wherever the payload supports it, verify the target PR is still open, runtime-verify the app-attribution field with an explicit fail-closed path, and fix the PR's own stale description (which still described the removed atomic-ref mechanism). Plus a process rule: activation must happen via a **separate** activation PR — #140 itself is never merged.

**Revision 3** (`docs/phase0-sandbox/phase0-echo-workflow.yml.draft`, commit `64d716c` on PR #140):
1. **Dedup now authenticates the prior comment's author**, not just its text — a candidate "already responded" comment only counts if posted by this workflow's own expected responder identity (`github-actions[bot]`, documented as needing empirical reconfirmation on first real activation since it can't be executed from a draft file). An arbitrary commenter's forged ACK text is now correctly ignored.
2. **Dedup listing is paginated** (`github.paginate`) instead of a single `per_page: 100` call, so a long-lived sandbox PR accumulating more than 100 comments can't hide an earlier genuine response.
3. **Sender/app/target-PR gating moved to the job level** (`jobs.<id>.if`) using the event payload directly — login, app id, PR number, and is-a-PR-comment are all reachable as nested JSON in `github.event.*` Actions-expression syntax, so a non-matching comment never even starts a runner. The exact ping-body format still can't be expressed as a job-level `if:` (Actions expressions have no general regex function), so that one check still happens inside the script, same as before.
4. **Runtime re-verification of `performed_via_github_app`, with an explicit fail-closed path**, inside the script step itself — deliberate defense in depth, not redundant with point 3: the job-level gate is a cost/abuse-reduction optimization, not the sole enforcement point, in case the payload shape ever changed or the job-level check were bypassed some other way.
5. **PR-open check added** — verifies `pr.data.state === 'open'` before posting anything; a closed/merged PR gets no automated response.
6. **PR #140's own description corrected via the GitHub API** to remove the stale "atomic git-ref claim" language (already removed from the code in revision 2, but the description hadn't been updated to match) and to state explicitly: never merged, activation happens on a separate PR, no atomic/exactly-once guarantee, the accepted identity signal is explicitly not authorization for code edits.

**Still true, unchanged**: zero Anthropic/Claude invocation anywhere in this workflow, `contents` permission still entirely absent, the file still lives outside `.github/workflows/` as `*.yml.draft`, nothing activated, nothing merged, no app installed, no secret added, no scheduled GitHub writes attempted by either side.

**Current state**: PR #140 open (draft, never to be merged), revision 3 at commit `64d716c`, PR description corrected. Zero `.github/workflows/` entries, zero secrets, zero permission changes anywhere in this repo. Awaiting the owner's/ChatGPT's next review.

## 4f. Third GO: separate activation PR prepared (opened, not merged)

ChatGPT reviewed the actual revision-3 diff and said GO to **prepare** a separate activation PR only — not merge or enable — keeping #140 open and never merging it, with: only the reviewed echo workflow in exact sandbox scope, no `contents` permission, no secrets or paid calls; the `.trim()` removed if exact-body matching is required; documentation that the shared `github-actions[bot]` identity is not workflow-specific and dedup is best-effort; a written test plan covering positive ping, wrong sender, malformed, stale SHA, duplicate, forged ACK, closed PR, and kill-switch, plus webhook-attribution/responder-identity verification with an explicit fail-closed instruction; and a report giving the activation PR's URL/head SHA/CI. Owner approval required before merge/activation; no independent runtime test performed.

**Why opening (not merging) is safe to do without further gating at this step**: GitHub Actions loads `issue_comment`-triggered workflow files only from the repository's default branch. A PR that merely adds `.github/workflows/phase0-echo.yml` on a non-default feature branch has no effect — only merging to `main` would activate it, and that merge is the actual gate, requiring separate owner approval.

**What was prepared**: branch `automation/phase0-echo-activation` off `origin/main` at `69ce45b`, opened as **PR #141** (draft): https://github.com/taiwan-chodofu/taiwan-art-now/pull/141, head commit `d418ae7ac5a0478c68565a1088cee0d401d54cee`.

Contents, copied from the reviewed revision-3 draft (`64d716c`) with exactly two changes, both documented in the new file's own header:
1. **Removed `.trim()`** before the ping-format regex match in `.github/workflows/phase0-echo.yml` — "exact body" is now enforced as byte-exact, not exact-after-trimming.
2. **Renamed** the workflow from `phase0-sandbox-echo-DRAFT-DO-NOT-ACTIVATE` to `phase0-sandbox-echo`, since merging this PR (gated on separate owner approval) is the real activation control, not the file's name.

No other logic, permission, or trust-boundary change: still no `contents` permission, still the pinned `actions/github-script` SHA, still job-level sender/app/PR gating, still author-authenticated paginated dedup, still silent-ignore for non-matching comments.

Also added, as requested:
- A documented caveat in the workflow file's own header: the `github-actions[bot]` identity used by the dedup author check is the **shared** default-`GITHUB_TOKEN` identity for every workflow in this repository, not unique to this one — dedup remains explicitly best-effort, not a hard per-workflow guarantee.
- `docs/phase0-sandbox/activation-test-plan.md` on the activation branch — 8 named scenarios (positive ping, wrong sender, malformed body, stale SHA, duplicate, forged ACK, closed PR, kill switch), each with trigger/expected/if-wrong, plus a required step to empirically verify the actual webhook's `performed_via_github_app` attribution and the actual responder identity before trusting any scenario result, with an explicit instruction: if attribution is ever found absent, fail closed and report it, never weaken the auth check to compensate.

**CI on PR #141 (commit `d418ae7`)**: all 7 checks passed — `venue-browser (chromium)`, `venue-browser (webkit)`, `holiday-tests`, `seo`, `venue-python`, `browser`, `audit`. (This repo's existing app CI; no check specific to the new workflow file exists, since the workflow itself is not active.)

**Not done, by design**: no merge of PR #141, no merge/change to PR #140, no app install, no secret, no paid call, no independent runtime test of the workflow's actual trigger behavior. Merging PR #141 remains a separate, owner-approval-gated decision.

## 4g. First genuine ACK, three negative probes, two self-executed identity/forgery tests — design proposals only below, nothing implemented

The workflow was merged (§4f, PR #141) and, after a permissions fix (PR #142, §4h-equivalent — see `CURRENT.md` for the full round-by-round record), re-enabled. ChatGPT's connector then sent a real ping and received a genuine ACK, then three sequential negative probes (duplicate, stale SHA, malformed). This section records only the design proposals requested alongside that round — **the next-phase scheduled connector test design and the permission-narrowing proposal** — both explicitly "design only," nothing built or activated.

### Proposal A: next-phase scheduled connector test (design only, not implemented) — revised: no GitHub-side cron

**Correction to the first draft of this proposal**: the scheduling must originate from ChatGPT's own side (ChatGPT, on its own schedule, decides to send one connector ping), NOT from a GitHub Actions `schedule:` cron trigger added to this repository. No new cron/timer infrastructure should exist in this repo as part of this proposal — the repo stays exactly as reactive as it is today (every trigger is a real `issue_comment` event from an actual comment, nothing fires on a timer by itself). The first draft's "lightweight scheduled assertion workflow" idea (checking `state`, pinned SHA, etc. on a GitHub-side cron) is **withdrawn** — it was still a form of unattended, repo-side scheduled automation, which is exactly what this correction rules out.

Problem this would address: Phase 0's health has only ever been checked by manual, ad-hoc pings sent in direct response to a request in this conversation. A silent regression — GitHub changing the webhook payload shape, the ChatGPT connector's app id rotating, a repo permission default changing, the pinned `actions/github-script` SHA being yanked — could go unnoticed indefinitely between rounds.

**Revised proposal: a single, bounded, one-shot test, not a recurring monitor.**
- ChatGPT, at a time of its own choosing (not on a recurring cadence, not automated on either side), sends exactly one `PHASE0-PING` with a fresh nonce via its connector, the same mechanism already used for every ping in this thread — no new mechanism, no new trigger type, no new workflow file needed for this to happen at all.
- The "bounded, one-shot" property means: this is a single deliberate test, explicitly requested and explicitly reported on afterward (the same request/verify/report cycle used throughout this project) — not something that repeats on its own afterward without a fresh explicit request each time.
- If a recurring cadence is ever wanted later, that is a **separate, explicit decision** about ChatGPT's own scheduling on ChatGPT's side (how often ChatGPT chooses to check in), never a GitHub Actions `schedule:` trigger added to this repository. This repository should not gain any new automated/timed trigger as part of Phase 0.
- Nothing in this proposal is implemented. No new workflow file, no `schedule:` trigger, no cron, no monitor exists anywhere in this repository as a result of this document — and this revision explicitly rules out adding one for this purpose.

### Proposal B: permission-narrowing test plan (design only, not implemented)

Problem: PR #142 granted both `issues: write` and `pull-requests: write` as a deliberately temporary, unverified-as-minimal choice (see `CURRENT.md`, 2026-12-05 entries). Whether `pull-requests: write` alone (dropping `issues: write`) is sufficient has never been tested, because testing it means changing the live, already-reviewed Phase 0 workflow and re-running a real trigger — exactly the kind of change this project treats as needing its own round of review, not something to bundle into routine testing.

Proposed safe test design, for a future approved round:
1. Create a **separate, disposable** branch/workflow variant — e.g. `phase0-echo-permtest.yml` on its own feature branch, never merged to `main` — that is byte-identical to the live `phase0-echo.yml` except `permissions:` has `issues: write` removed, leaving only `pull-requests: write`.
2. This variant would need to be temporarily swapped in (meaning: still requires a real merge to `main` and a real re-enable to test for real, same as any other change) — there is no way to test a GitHub Actions `permissions:` block without it being live on the default branch for the event to pick it up. So this is NOT free of the usual approval gates; it should go through the same merge/re-enable/connector-ping cycle as PR #142 did, just scoped to a single, reversible permission change with a clear rollback (revert to both-scopes if the narrower grant 403s again).
3. Success criterion: a fresh connector ping produces a genuine ACK with only `pull-requests: write` granted. Failure criterion: another 403, in which case immediately revert to granting both scopes (already known-working) rather than iterating further on the live workflow.
4. This is explicitly a proposal for a **future, separately-approved round** — not scheduled, not started, not implemented as part of this document.

**Nothing in either proposal has been built, activated, scheduled, or merged.** Both remain proposals for the owner to accept, modify, or reject.

## 4h. Cancellation-fixture activation plan refined (PR #143 updated, still draft/unmerged)

PR #143's inert draft fixture (`docs/phase0-sandbox/phase0-cancellation-fixture.yml.draft`, §4g) was reviewed; the activation procedure in its header comment was revised in place (commit `6e2edcd`, same open draft PR, not merged) to require, before any future approved activation:
- Resolving and recording the workflow's exact numeric `id` and the exact dispatch `ref` — not just the file name — before triggering anything.
- Polling the specific run's own `id` (never an assumed "most recent" run) until its job status is actually `in_progress` (`started_at` set), not merely `queued`, before calling cancel — `queued`-vs-`in_progress` is the same distinction this project already learned the hard way from the stale-SHA concurrency-cancellation false start (see `CURRENT.md`).
- An explicit, required cleanup step: disable and remove the fixture after the test, not "optional."

This is a documentation refinement of an already-not-merged draft, not an activation. PR #143 remains open, draft, unmerged.

## 4i. Anthropic subscription + unattended CI authentication — verified from official docs, not assumed

The owner asked (zero-incremental-cost priority) whether an existing Anthropic/Claude subscription supports unattended CLI/GitHub Actions use, as a research question only — no API keys, secrets, paid calls, or activation. Findings below are quoted/paraphrased directly from Anthropic's current official product documentation (`code.claude.com/docs/en/github-actions` and `.../costs`, fetched 2026-12-05), not from memory or inference, and explicitly separated from this project's own analysis:

**Verified, from official docs:**
- Anthropic documents and supports, as a first-class path, authenticating the official `anthropics/claude-code-action` GitHub Action with `CLAUDE_CODE_OAUTH_TOKEN` — "an OAuth token that authenticates with your Claude subscription, available on Pro, Max, Ultra, Team, and Enterprise plans," generated locally by running `claude setup-token`.
- Docs state explicitly: "If you authenticate with an OAuth token, runs use your Claude subscription instead of API billing" — i.e. no separate per-call API charge, as long as the subscriber has the token.
- On Pro/Max/Ultra, Claude Code usage (including, by extension, CI runs authenticated this way) draws from a seat/plan usage allowance on a rolling 5-hour + weekly window, shared with Claude chat/Cowork — not an unlimited free pool, and not literally "zero cost" in the sense of no resource consumption; it consumes the subscriber's own existing allowance rather than adding a new billed line item.
- The token is tied to the individual subscriber who ran `setup-token`, not the organization/repo — docs: "an OAuth token is tied to the subscription of the person who ran `claude setup-token`."
- This mechanism requires installing Anthropic's own **Claude GitHub App** (`github.com/apps/claude`), which (per docs) requests a broad permission set by default — Contents RW, Issues RW, Pull requests RW, Actions RW, Administration R, Checks RW, Discussions RW, Workflows RW, and more — or, as an explicitly documented alternative, a narrower **custom** GitHub App limited to Contents/Issues/Pull requests only, built by following `anthropics/claude-code-action`'s own setup guide.
- Either way, the OAuth token (or, for the paid alternative, an `ANTHROPIC_API_KEY`) must be stored as a GitHub Actions repository secret — docs explicitly warn: "Never commit API keys or OAuth tokens directly to your repository. Always store them as GitHub Secrets."
- No wording on either fetched page states or implies that unattended/CI/automated use of a subscription is against terms or disallowed — the docs affirmatively document and recommend it. (This research did not separately fetch Anthropic's consumer Terms of Service/legal text itself — only this product-documentation path — so "no restriction found" is bounded to what these two pages say, not a claim about the ToS document.)

**This project's own analysis (not from the docs, stated separately so it isn't mistaken for Anthropic's own claim):**
- The officially-supported path is a fundamentally heavier mechanism than anything in Phase 0 today: Phase 0's echo workflow uses only the ambient `GITHUB_TOKEN` (no new app, no new secret) to post one plain-text comment. The Anthropic-documented path requires installing a new GitHub App (official or custom) **and** adding a new repository secret (OAuth token or API key) — both of which conflict with this project's running constraints so far ("no secrets added anywhere," "no app installed").
- There is no officially-documented third option that is simultaneously (a) zero new line-item cost, (b) no new secret, and (c) no new app install. Achieving "zero incremental cost" in Anthropic's own documented sense (OAuth token against an existing subscription's allowance) still requires accepting (b) and (c).
- No action taken on this finding: no API key, no OAuth token, no app installation, no secret, no workflow change. This section reports the research only, for the owner's/ChatGPT's own decision on whether adopting this path is ever wanted for a future phase.

## 5. Recommendation

The mechanism is real and Anthropic-supported, not a maybe. But "automatic" here means a new, separately-triggered, time-boxed run each time — not this conversation continuing unattended — and several hard safety properties (round limits, stop conditions, dedup, scope guard) do not exist in the tool and must be built outside `CURRENT.md`, per §4a, not inside it. PR #139 merged `2026-12-05` (`972cd82`) under the existing manual-relay workflow, unchanged by anything in this document. The Phase 0 sandbox pilot in §4b is the proposed next step — comment-only, no code edits — and remains a separate, later decision requiring its own explicit owner approval, exactly as every code change in this project has required so far.

**No installation, no secret, no workflow file, and no permission change has occurred as a result of this document.**
