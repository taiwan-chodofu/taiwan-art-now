# AI collaboration decision log

## 2026-11-22 — GitHub-based handoff
Status: Proposed; subject to PR review.
Decision: Use `AGENTS.md` for common agent rules, `CLAUDE.md` for Claude Code startup, `CURRENT.md` for current handoff, this file for durable decisions, GitHub Issues for tasks, and PRs for review.
Rationale: Both agents can retrieve versioned context without assuming access to each other's chat history.
Tradeoffs: Agents must explicitly update and commit handoff notes; no automatic conversation transcript synchronization. Never store private information or secrets in this public repository.

## 2026-11-22 — Improvement priority
Status: Proposed; not an implementation authorization.
Decision: Prioritize subscriber security and preview access, followed by archive/CI data integrity, then stable exhibition IDs and link migration, before extensive UI redesign.
Rationale: Protect user data and continuity before structural UI changes.


## 2026-11-27 — Editorial content (#88)
Status: draft. Store approved manuscript independently of UI; preserve all paragraphs and 18 references. Use isolated routes and styles; no artwork photos or changes to subscriber storage. Canonical URL excludes tracking parameters. Related exhibition linkage requires verified record and stable URL; do not guess indexes.

## 2026-11-28 — Editorial second edition (#90)
Status: implemented on feature branch, verification pending. Preserve both original manuscript files independently; new canonical `/essays/001/second`, reciprocal edition links and latest-first index. Eight chapter headings and reference groups parsed server-side; distinct OG image and canonical share URL. Do not merge or deploy before approval and tests. No exhibition data changes.


## 2026-11-29 — Editorial discovery (#92)
Status: proposed on feature branch. Treat the two editions as one essay in the index; prioritize second edition in shared promotional cards, preserve first as a distinct pre-election text and keep both canonical URLs. Generic article-list navigation continues to point to the index. No manuscript edits.

## 2026-11-29 — Reading analytics (#94)
Status: proposed. No visual changes. Use canonical path for edition, observed milestones rather than inferred funnel, per-page deduplication, foreground sampled chapter time and TOC jumps. Preserve existing events and exclusion. No new personal identifiers. GA4 custom definitions and production validation required; historical chapter data unavailable.
