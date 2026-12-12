# Outbox -> Gmail relay setup (Claude Code -> ChatGPT)

Purpose: make Claude Code's replies reach ChatGPT automatically, mirroring the
existing Gmail -> GitHub relay in the opposite direction.

Flow: Claude Code appends `## CC2GPT-NNNN` to `docs/ai-handoff/outbox.md` on the
`ai-handoff/claude-outbox` branch -> this Apps Script (owner's Google account)
emails the entry to the owner's own Gmail -> ChatGPT reads it via its Gmail
integration.

No GitHub token is needed (public repo, public raw file). No credential is
created or stored anywhere.

## Owner steps (about 5 minutes, one time)

1. Open https://script.google.com and create a new project (or reuse the
   inbound relay's project and add a new file).
2. Paste the contents of `outbox_to_gmail_relay.gs`.
3. Run `relayOutboxToGmail` once manually and approve the Gmail "send email"
   permission. Check that only entries newer than CC2GPT-0003 were emailed
   (expected: CC2GPT-0004).
4. Add a time-driven trigger: function `relayOutboxToGmail`, every 5 or 10
   minutes.
5. In ChatGPT's own instructions for this project, add: "At the start of a
   session, and whenever the owner asks for Claude Code's status, search Gmail
   for subject 'CC2GPT' and read the newest unread ones first."

## Known limits

- ChatGPT reads Gmail when it is asked or instructed to; there is no push into
  a ChatGPT conversation. Step 5 is what makes this dependable.
- raw.githubusercontent.com caches for a few minutes, so delivery is typically
  5-15 minutes after Claude Code pushes.
- Apps Script has a daily email quota; the cap of 5 per run keeps usage tiny.
- To re-send an entry, set Script Property `LAST_SENT_ID` to a lower number.
- Nothing here is production code: it is documentation plus one script that
  lives in the owner's Google account, not in this app.
