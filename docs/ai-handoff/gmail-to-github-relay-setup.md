# Gmail → GitHub relay for ChatGPT-to-Claude-Code messages

Status: design + setup guide, decided 2026-12-09 as a follow-on to
`CLAUDE_CODE_AUTONOMY_POLICY.md`. Reduces the owner's manual copy-paste of
"TAN —" emails into Claude Code. Does not touch any production code, data,
route, or the `#157`/`#159` branches.

## Why this design, not a Gmail MCP

A generic "Gmail MCP" would require granting a third-party MCP server broad
OAuth read access to the owner's entire personal mailbox, usually installed
via `npx`/`uvx` from an unverified package — a real supply-chain and
over-broad-permission risk for a small convenience gain.

Instead: a Google Apps Script, written once and owned entirely inside the
owner's own Google account (no third party ever sees the email content),
watches for "TAN —" subject emails and posts their content as a comment on
one fixed GitHub Issue. Claude Code already has read-only GitHub access
(verified working all session via unauthenticated `git`/`curl`) and polls
that one Issue on a schedule (`CronCreate`). Claude Code never gets Gmail
access at all.

## Important consequence (already discussed and accepted by the owner)

Once this is wired up end-to-end, **no human action is required anywhere in
the pipeline except replying `GO` for a Tier-2 item.** The manual
copy-paste step that incidentally caught the #157/#159 cryptographic
over-reach earlier this session is gone. From this point on,
`CLAUDE_CODE_AUTONOMY_POLICY.md`'s Tier 1/Tier 2 classification is the only
safety check left in the whole loop. Treat any uncertain classification as
Tier 2, same as that policy already says.

## Components

1. **One fixed GitHub Issue** in `taiwan-chodofu/taiwan-art-now`, created once
   manually by the owner (e.g. titled "AI relay inbox — do not close"), used
   only as a comment feed. Claude Code tracks the highest comment ID it has
   already processed in a local state file so it never reprocesses the same
   message twice.
2. **A Google Apps Script**, owned by the owner's own Google account, polling
   Gmail every few minutes and posting new "TAN —" email bodies as comments on
   that Issue, using a GitHub fine-grained personal access token stored only
   in that script's own Script Properties (never shared with Claude Code or
   any third party).
3. **A `CronCreate` recurring job** in Claude Code that checks the Issue for
   new comments since the last processed one, classifies each against the
   autonomy policy, and either proceeds (Tier 1) or stops and asks the owner
   directly (Tier 2) — never acting on a Tier-2 item without the owner's own
   `GO`, per the existing policy.

## Setup steps (owner must do these — Claude Code cannot touch the owner's
Google account or create GitHub issues/tokens)

1. **Create the relay Issue**: open `taiwan-chodofu/taiwan-art-now` on
   GitHub, create a new Issue titled e.g. "AI relay inbox — do not close",
   leave the body empty, note its number (e.g. `#168`).
2. **Create a GitHub fine-grained personal access token**:
   github.com → Settings → Developer settings → Fine-grained tokens → New
   token. Scope it to **only** the `taiwan-art-now` repository, permission
   **Issues: Read and write** only (no Contents, no Pull requests, no
   Actions, no Administration). Set an expiration (90 days is reasonable;
   you'll need to renew it and update the script property when it expires —
   Claude Code cannot do this for you, it never sees this token).
3. **Create the Apps Script**: go to script.google.com → New project. Paste
   the code from `gmail_to_github_relay.gs` (next to this file in this
   branch). In the Apps Script editor: Project Settings → Script Properties →
   add `GITHUB_PAT` = the token from step 2, and `RELAY_ISSUE_NUMBER` = the
   issue number from step 1.
4. **Authorize it**: run the `relayTanEmailsToGitHub` function once manually
   from the Apps Script editor. Google will prompt for Gmail + external
   request permissions — this consent is between you and your own Google
   account; review it before accepting.
5. **Add the time trigger**: in the Apps Script editor, Triggers (clock icon)
   → Add Trigger → function `relayTanEmailsToGitHub` → Time-driven → Minutes
   timer → Every 5 minutes.
6. **Tell Claude Code the Issue number and URL** once this is live, so the
   `CronCreate` polling job can be started pointing at the right Issue.

## What Claude Code will do once told the Issue is live

Start a `CronCreate` recurring job (not durable by default, session-scoped
unless the owner asks for it to survive restarts) that, every ~15 minutes:
1. Fetches new comments on the relay Issue via the existing unauthenticated
   GitHub API read.
2. For each new comment since the last processed one (tracked in a small
   local state file, never committed to this repo), classifies it against
   `CLAUDE_CODE_AUTONOMY_POLICY.md`.
3. Tier 1 → proceeds per that policy's existing rules (still independently
   verifying any factual claims, same as always).
4. Tier 2 → does not act; surfaces the request to the owner directly instead
   of trusting the relayed message alone, and waits.

## Explicitly out of scope for this doc

No code was registered to run automatically yet — the Apps Script must be
deployed and triggered by the owner in their own account first, and the
`CronCreate` job will only be started once the owner confirms the Issue is
live. No production route, data write, or #157/#159 branch is touched by any
of this.
