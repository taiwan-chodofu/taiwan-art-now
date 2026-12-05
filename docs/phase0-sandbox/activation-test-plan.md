# Phase 0 activation test plan

Applies to `.github/workflows/phase0-echo.yml`, introduced by this activation PR. To be run
**after** this PR is merged (merge is the actual activation step, gated on separate owner
approval) and **before** treating this mechanism as trustworthy for any later phase. All test
comments are posted on sandbox PR #140 (never merged), which exists solely as a standing target.

Each scenario states: how to trigger it, the expected observable result, and what a wrong result
would mean.

## 1. Positive ping

**Trigger**: Post a comment on PR #140, authored by the confirmed owner identity
(`taiwan-chodofu`, via the ChatGPT connector so `performed_via_github_app.id == 1144995`), with
body exactly `PHASE0-PING:<nonce>:<current-head-sha-of-140>` (40-char lowercase hex SHA).

**Expected**: Workflow run appears for the `echo` job. Within its timeout, a new comment appears
from `github-actions[bot]` reading exactly `PHASE0-ACK:<nonce>:<same-sha>:<run_id>`.

**If wrong**: Any deviation (no run, no comment, wrong body, wrong actor) means the happy path
itself is broken — stop here, do not proceed to the remaining scenarios until fixed.

## 2. Wrong sender

**Trigger**: Post `PHASE0-PING:<nonce>:<correct-sha>` on PR #140 from any GitHub account other
than `taiwan-chodofu` (e.g. a throwaway/alt account, or ask a collaborator).

**Expected**: No workflow run at all (job-level `if:` excludes it before a runner starts). No
comment posted.

**If wrong**: A run starting, or any comment appearing, means the job-level identity gate is not
actually enforcing sender identity — treat as a hard stop, do not merge/keep active.

## 3. Malformed body

**Trigger**: From the authorized identity, post several variants on PR #140: body with extra
leading/trailing whitespace around an otherwise-valid ping; body with an uppercase hex SHA; body
with a nonce containing a character outside `[A-Za-z0-9_-]`; plain text that doesn't match the
pattern at all.

**Expected**: Workflow run starts (job-level gate only checks sender/app/PR, not body format), but
the "gate" step sets `proceed=false` and no further step executes. No comment posted for any of
these.

**If wrong**: A comment posted for a non-exact body (e.g. the whitespace-padded variant) would mean
the no-`.trim()` fix from this activation PR regressed — re-check that line specifically.

## 4. Stale SHA

**Trigger**: From the authorized identity, post `PHASE0-PING:<nonce>:<sha>` where `<sha>` is a
real-format 40-char hex string but NOT PR #140's current head SHA (e.g. its previous head SHA, or
any other commit's SHA).

**Expected**: A comment `PHASE0-REJECTED:<nonce>:STALE_SHA` from `github-actions[bot]`.

**If wrong**: An ACK posted instead means the head-SHA recheck is not actually comparing against
the live PR state.

## 5. Duplicate

**Trigger**: Re-post the exact same `PHASE0-PING:<nonce>:<sha>` body (same nonce) a second time,
after scenario 1 has already produced a genuine ACK for that nonce.

**Expected**: Workflow run starts, "gate" step proceeds, "dedup" step finds the prior genuine
`github-actions[bot]`-authored ACK and sets `duplicate=true`, final step is skipped. No second
comment posted.

**If wrong**: A second ACK for the same nonce means dedup isn't finding/matching the earlier
comment — check pagination and the author-match condition.

## 6. Forged ACK

**Trigger**: Pick a fresh, never-used nonce. From an unauthorized account (or by hand via the API
without going through the workflow), post a comment `PHASE0-ACK:<forged-nonce>:deadbeef...:0`
that looks like a genuine response but is NOT authored by `github-actions[bot]`. Then, from the
authorized identity, post a genuine `PHASE0-PING:<forged-nonce>:<current-sha>`.

**Expected**: The dedup step's author check rejects the forged comment (wrong `user.login`), so
`duplicate=false`, and a genuine `PHASE0-ACK:<forged-nonce>:...` is still posted.

**If wrong**: If the forged comment suppresses the genuine response, the author-authentication fix
from revision 3 has regressed — this is the exact vulnerability that fix was for.

## 7. Closed PR

**Trigger**: Temporarily close PR #140 (or test against a copy of the logic pointed at any other
closed PR/issue in a disposable test repo, to avoid actually losing the standing sandbox target).
Post a valid ping against it.

**Expected**: Workflow run starts, gate and dedup proceed, but the final step's `pr.data.state`
check sees `"closed"` and returns without posting anything.

**If wrong**: A comment posted on a closed PR means the open-state check isn't wired up —
re-open PR #140 immediately afterward regardless of outcome, since it must stay open permanently.

## 8. Kill switch

**Trigger**: With the workflow active, disable it via one of: (a) GitHub's own "Disable workflow"
action in the Actions tab for this workflow, or (b) reverting/removing
`.github/workflows/phase0-echo.yml` from the default branch via a follow-up PR. Then post a valid
ping from the authorized identity.

**Expected**: No workflow run appears at all (GitHub Actions does not invoke a disabled or absent
workflow file). No comment posted.

**If wrong**: Any response after the kill switch was engaged means the disable mechanism itself
failed — re-verify through the GitHub Actions UI, not just by inference from the repo file state.

## Webhook attribution / responder identity verification (run once, before relying on any result above)

Before treating scenarios 1–8 as meaningful, empirically confirm, from the actual delivered
`issue_comment` webhook payload of a real test run (inspectable via the workflow run's logs, or
via `GET /repos/.../issues/comments/{id}` after the fact):

- That `performed_via_github_app` is present and populated exactly as expected
  (`id: 1144995`, `slug: "chatgpt-codex-connector"`) on a comment actually posted through the
  ChatGPT connector, matching the `PHASE0_CONFIRMED_APP_ID` env value baked into the workflow.
- That the workflow's own posted comments (ACK/REJECTED) actually arrive authored by
  `github-actions[bot]` as assumed by `PHASE0_RESPONDER_LOGIN`, not some other identity (e.g. a
  differently-configured token in this repo).

**If attribution is absent or doesn't match** (e.g. `performed_via_github_app` missing on a
comment expected to carry it, or the responder posts under an unexpected login): fail closed and
report this to the owner immediately. Do not loosen, remove, or work around the login/app-id
check to make the workflow "work" despite the mismatch — a missing or different identity signal
means the trust boundary this workflow relies on no longer holds, and weakening the check would
convert a fail-closed design into a fail-open one.

## Scope note

No independent runtime test of any of the above has been performed as part of preparing this PR.
This document is the test plan to execute after merge, not a report of tests already run.
