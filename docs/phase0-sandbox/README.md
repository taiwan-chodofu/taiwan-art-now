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

## Status

Sandbox / preparation only. Not for merge. See `docs/ai-handoff/CURRENT.md` for the current handoff
state and `docs/github-review-automation-pilot-design.md` for the full design.
