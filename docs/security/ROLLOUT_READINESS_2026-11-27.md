# Rollout readiness — consolidated status, 2026-11-27

**Draft only. No production data change, no merge, no deploy authorization.** This
document supersedes the acceptance-evidence table in `STAGING_INTEGRATION_EXIT_CRITERIA.md`
(written at an earlier baseline that predates Discover/Home integration, the
auth-bootstrap webhook trigger, and the browser-claim UI — several of its rows
say "NOT RUN" for work that is now done and CI-green). That file's process
description (steps 1–8) and `STALE_TAB_CUTOVER_RUNBOOK_DRAFT.md`'s stop
conditions are still accurate design/decision-gate guidance and are not
replaced; only the *status snapshot* is. Treat this file as the single source
of truth for "what's actually true right now" on branch
`feat/private-subscriber-storage-adapter-83` (Draft PR #87); treat the other
`docs/security/*_DRAFT.md` files as design rationale, not status.

## The one fact that matters most: production behavior is unchanged today

No `TAN_ISOLATED_*_SYNC` config flag is set anywhere in `app.py` — they exist
only in the test fixture (`tests/fixtures/serve_disposable_sync.py`). Every
real page render (`index.html`, `discover.html`, `nearby.html`,
`exhibition_detail_page.html`) therefore still evaluates
`config.get("TAN_ISOLATED_..._SYNC", false)` to `false` and renders 100% of
the original legacy localStorage behavior. **None of the versioned-sync
rewrite work in this PR is live for any real user today, regardless of how
complete it is in code.** Flipping any of those four flags in production is
itself a future production action needing its own explicit approval and is
not covered by anything below.

Two things *are* already live in production from this PR, both deliberately
designed to be inert/fail-closed until the two pending approvals below land:

- `app.py`'s real `/webhook` handler now calls `mark_meta_verified` on a Meta
  referral (wrapped in `try/except: pass` since the schema doesn't exist yet
  — a no-op today, confirmed safe).
- `claim_blueprint`, `POST /api/private-auth/initiate`, and `GET
  /connect-devices` are registered unconditionally and reachable now (the
  latter linked from the site's "more" menu as of commit `dd1c792`). Both
  auth endpoints fail closed with a 503 "unavailable"/retry message — not a
  crash, not a partial write — because `TAN_RATE_LIMIT_HMAC_KEY` is unset and
  the `tan_private.messenger_link_challenges`/`browser_sessions` schema is not
  applied. Confirmed by reading the route handlers directly (both wrap the DB
  call in `try/except Exception`).

## Top-priority finding (added same day, closed same day): existing users' data would have vanished from view on cutover

Found while working the cross-screen/offline bucket: `draft_migration_review.js` /
`draft_legacy_candidate_policy.js` / `draft_simple_review_ui.js` (the logic
that reconciles a user's existing legacy localStorage favorites/visited
against the server) had never been required by any of the four real
templates — confirmed by grep, zero matches at the time. Every
isolated-sync screen's `onState` renders purely from server state, never
from localStorage, so flipping any `TAN_ISOLATED_*_SYNC` flag would have
made every existing user's current favorites/visited data disappear from
their own view the instant they loaded that screen. **This is now fully
closed**: a submission orchestrator (`static/js/draft_legacy_migration_bootstrap.js`,
10 Node unit tests) was built as increment 1, then wired into **all four
real templates** — Home and Detail/Nearby (increments 2–3, reusing each
screen's `page.refresh()`) and finally Discover (increment 4, reusing its
existing `reconcileWithServerBookmarks(mode)` instead, since Discover has
no `TanDraftStagingPage`/`page.refresh()` to share). Each screen has its own
real Playwright E2E test against disposable Postgres proving a pre-existing
legacy favorite silently appears with zero clicks; Home's test additionally
proves the one case requiring human review (a server-tombstoned item)
surfaces the Japanese restore prompt correctly rather than being silently
dropped or resurrected — that code path is identical on every screen, so it
was deliberately not re-tested per screen. CI caught one real regression
along the way (a pre-existing Detail test's own legacy-storage fixture data
got silently migrated once Detail was wired, breaking its write-count
assertion) — fixed by opting that one test out via the same one-time guard,
not by changing migration behavior. All code-level work on this finding is
done; what's `## Production actions` below remains the only path to this
actually mattering in production.

## Done and CI-verified (code level, isolated-sync fixture only)

| Area | Status |
|---|---|
| Detail page authenticated read/write, explicit tombstone restore | Done |
| Nearby page, same pattern | Done |
| Discover: authenticated action path, `recover()`/`dispose()`, tombstone-swipe restore UI, `createdRevisions` ownership re-check | Done |
| Discover: template wiring (increment 1 — swipe/undo/skip actions only; deck build, filter, restart, `saveDeckOrder` still read legacy localStorage even in isolated mode, by design — see DECISIONS.md 2026-11-26) | Partial, as scoped |
| Discover: online/pageshow reconnect wired to `recover()` (fixes a real stuck-forever bug after any lost write) | Done |
| First genuine cross-screen test (Home + Detail, same item, one session) | Done |
| Home: `toggleAction`, `migrateStore` collision fix, mylist-nav badge, `markVisitedFromMylist`/`removeFromMylist` | Done |
| `stable_key` date disambiguator (closes the legacy `_normalizeKey` collision precondition for production migration) | Done |
| Auth-bootstrap webhook trigger (`mark_meta_verified` wired into `/webhook`) | Done |
| `issue_pair` endpoint, `claim_blueprint`, `ProxyFix(x_for=1)`, rate limiter | Done |
| Browser-side claim UI (`/connect-devices`) with real Postgres E2E | Done |
| `/connect-devices` discoverable from site navigation | Done |
| Legacy-to-server migration submission orchestrator (logic only, unit-tested) | Done |
| Legacy-to-server migration wired into Home (silent add + explicit review, real E2E) | Done |
| Legacy-to-server migration wired into Detail and Nearby (same pattern, real E2E) | Done |
| Legacy-to-server migration wired into Discover (final screen, reuses `reconcileWithServerBookmarks`) | Done |
| Backup/restore drill: independent manifest gate + corrupted/truncated-backup rejection test | Done |
| Two real CI coverage gaps found and fixed (`test_home_migrate_store.cjs` 2026-11-27; 8 Python test files + this session's new one, 2026-11-30) | Done |

All of the above pass in CI (`synthetic-unit-tests`, `disposable-postgres-cas`,
`browser-sync-tests`, `draft-real-browser-e2e`, `draft-legacy-browser-e2e`) as
of commit `dd1c792`. "CI-verified" here means: against the disposable-Postgres
fixture and sanitized template renders, not a real staging deployment with
production-shaped traffic, real Messenger accounts, or real device hardware.

## Not done — still blocks enabling any `TAN_ISOLATED_*_SYNC` flag in production

Carried forward unchanged from `STAGING_INTEGRATION_EXIT_CRITERIA.md` /
`STALE_TAB_CUTOVER_RUNBOOK_DRAFT.md`, because none of this has been attempted
yet in this PR:

1. **Cross-screen / multi-tab / multi-device conflict testing.** Two real
   tabs or devices acting on the same owner's data concurrently, including an
   old cached/legacy tab writing after a modern tab, was only ever tested
   per-screen (same template in both tabs) until today: a new test opens
   Home and Detail simultaneously against the same item (`/actual-detail`
   now accepts `?key=` for exactly this) and confirms each picks up the
   other's write only after its own reconnect, not before. What's still
   genuinely untested: three or more screens/tabs in one session, real
   multi-device (separate physical hardware, not just separate browser
   contexts in one CI job), and a genuinely stale service-worker-cached
   legacy tab (`isolated_sync=false`) coexisting with a modern tab — that
   last one is fundamentally a rollout-timing scenario (the two versions can
   only coexist during a deploy transition window) and needs either a second
   fixture route or a real staging rehearsal, not another synthetic test.
2. **Offline recovery.** ~~Discover/Home's own offline round-trip has not
   been separately exercised~~ — corrected same day: Home already shares
   detail/nearby's `draft_staging_page.js` reconnect bridge (`autoRefresh:true`),
   and Discover's own `online`/`pageshow` -> `recover()` wiring was added and
   CI-verified today (closing a real stuck-forever bug — see DECISIONS.md
   2026-11-27). All four screens now have *some* reconnect coverage. What
   remains genuinely untested is still real: true cross-screen/cross-tab
   conflict in one session (item 1 above), and reconnect behavior against a
   real flaky/offline network rather than a single simulated lost reply.
3. **Durable, independently-recoverable backup/restore.** Updated 2026-11-30:
   this drill is stronger than it sounds -- `pg_dump`/`pg_restore` already
   restores the ENTIRE `tan_private` schema into a genuinely separate
   database within the CI job, with a per-table byte-exact comparison, now
   gated by an independent SHA-256 manifest checked before restore, plus a
   dedicated negative test proving a bit-flipped or truncated backup is
   actually rejected (checksum mismatch / `pg_restore` failure respectively)
   rather than silently restored. What's still genuinely missing: everything
   stays within one disposable CI database's lifetime -- no
   owner-controlled encrypted snapshot, retention policy, real network
   transfer of a backup, or restore-time measurement against anything
   resembling production's actual data volume or Supabase-hosted RLS/grants
   (the disposable schema deliberately omits those, per
   `FOUR_PAGE_WRITER_MIGRATION_MATRIX_DRAFT.md`'s own convention).
4. **Physical device / installed-PWA verification.** Every claim about
   stale-tab and offline behavior so far is Chromium-in-CI; no real iOS/
   Android installed PWA has been exercised against this code.

Stop conditions from `STALE_TAB_CUTOVER_RUNBOOK_DRAFT.md` remain in force
unchanged: a single active writer able to overwrite a complete map without
coordination, reproducible stale-tab loss without independent recoverability,
an untested backup/restore, unresolved ownership/CAS/rollback handling, or any
test that only detects loss rather than preventing/recovering it — any one of
these is still grounds to halt, and none has been newly disproven by the work
listed as "done" above (that work is about the authenticated-write path
itself, not about these four broader gates).

## Production actions still requiring the user's explicit approval

Neither of these is a code change in this branch; both are infrastructure
actions against the real environment and are listed here, not performed:

1. Apply the reviewed migration SQL (`docs/security/VERSIONED_SUBSCRIBER_SCHEMA_DRAFT.sql`,
   `MESSENGER_LINK_SCHEMA_DRAFT.sql`, `CLAIM_RATE_LIMIT_SCHEMA_DRAFT.sql`,
   `BROWSER_SESSION_SCHEMA_DRAFT.sql`, `SUBSCRIBER_REVIEW_CONFIRMATION_SCHEMA_DRAFT.sql`)
   to the real production database.
2. Set `TAN_RATE_LIMIT_HMAC_KEY` (≥32 chars) in Render's environment for the
   production service.

Until both land, every endpoint this PR adds continues to fail closed in
production exactly as designed — this is a safety property to preserve, not
a blocker to rush past.

## Current decision

Unchanged: **NO-GO for enabling any isolated-sync flag or merging PR #87 into
a live-serving state** until section "Not done" above is actually attempted
against a real (not disposable-CI) staging environment, and until the two
production actions above are separately approved and executed. The amount of
code now complete does not by itself change this — completeness and
rollout-safety are being tracked as two different gates on purpose.
