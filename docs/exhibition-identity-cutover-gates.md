# Identity cutover gates

Status: research only; no production approval. PR #87 remains Claude Code owned (observed head dbcba4bee67668360578d777ad707aa3dfdbcf00).

## Sequence
1. Freeze a reviewed authoritative exhibition snapshot, issue IDs once, retain independent backup, verify restore and writer exclusivity. Never reuse dry-run IDs.
2. Shadow read-only registry and compare actual active/archive coverage. No changes to legacy keys, storage, sync or indexable URLs.
3. Review stable detail, venue, related, OG and all navigation on staging. No analytics, no registration writes. Confirm ended exhibitions remain reachable but are not recommended as current.
4. Separate approved public URL release: only verified historical aliases may redirect. Do not infer past identity from current ordinal. Keep old routes and rollback available. Validate canonical/hreflang, sitemap eligibility and Search Console.
5. Coordinate with PR #87 after its independent staging and physical PWA gates. Do not mount two writers. Keep want/seen independent; preserve tombstones, timestamps and unresolved records. Association review is read-only and cannot authorize merging, rekeying or restoring.
6. Separate approval for any user-data migration; encrypted independent backup, restore drill, stale tab and multi-device tests, explicit rollback and monitoring.

## Blockers
- Correction 2026-12-05 (superseded below): PR #147 merged to main as commit 54ec8b7
  (squash of reviewed head f101801) on 2026-12-05, with owner approval. The code-level
  fail-closed gate (WRITER_RETIRED) and the workflow YAML changes (schedule trigger and
  commit/push step removed, permissions: contents: read added) are now **in effect on
  main**, not merely on a draft PR -- verified post-merge: exhibition_identity_registry.json
  is byte-identical (same SHA-256) to the original e04d9b1 bootstrap, still 155 records,
  no new IDs minted by the merge itself. The GitHub Actions workflow (id 436801585)
  remains separately disabled_manually via the API, with zero queued/in-progress runs --
  this interim measure stays in effect and has not been re-enabled. What is still
  missing is any *real-write* mechanism authorized to add to that registry going
  forward; building one is a separate, explicitly-reviewed decision, not a resumption
  of the retired writer. See docs/ai-handoff/CURRENT.md (2026-12-05 entries) for the
  full merge-verification evidence.
- Independent durable creation evidence (idempotency section 2a in
  docs/exhibition-identity-idempotency-design-proposal.md) must be implemented and
  verified -- not merely proposed -- before any future real-write mechanism is
  authorized. A row's absence from a legacy-key/fuzzy match against the registry is
  **not** evidence that it is genuinely new; the only thing that may authorize a
  create is a verified, payload-bound human approval carrying an immutable submission
  ID, never a mutable legacy key and never the mere absence of a detected match.
  Ambiguous or missing evidence must fail closed. This design explicitly excludes any
  backfill of `exhibition_id` onto the 177 currently-unidentified manual rows -- it
  governs only new submissions arriving through this gate going forward.
  Cross-reference 2026-12-10: for the editorial-approval mechanism in
  docs/exhibition-identity-simplified-editorial-approval.md only, the owner directly
  accepted "the owner's GitHub account merged a reviewed PR" as the human-approval
  evidence, and declined credential separation. See "Gate B amendment" in
  docs/exhibition-identity-production-acceptance-plan.md for the exact scope. That
  amendment does not implement anything, and does not satisfy the remaining items of
  this blocker. Durable creation evidence must still be implemented and verified first.
- Historical alias evidence not collected. Current data cannot prove past ordinal meaning.
- Preview related and venue records need active/archive eligibility and actual browser checks.
- Existing artist joins by shared official URL need disambiguation.
- No verified real deployment or physical Safari/PWA test.
- No production data access or migration authorization.
- PR #87 home/Discover, staging, backup and physical device gates remain open per handoff.
- No user history, raw keys, private identifiers or evidence payloads in public GitHub or GA.
- Pilot-scope backup acceptance does not extend to production (clarification, 2026-12-12):
  item 14 of docs/exhibition-identity-simplified-editorial-approval.md (on branch
  docs/exhibition-identity-pilot-tool) records the owner accepting git history on GitHub as
  the sole durable backup, but that branch's own text scopes this explicitly and only to its
  1-3-exhibition pilot (section 15.9), calling it "not a general backup policy" and requiring
  an independent copy plus a restore drill again before any larger scale. That scratch-scoped
  pilot acceptance does not satisfy, waive or alter Sequence item 1 above ("retain independent
  backup, verify restore") for this project's actual production cutover. The independent-
  backup/restore-drill requirement remains open and binding for production regardless of the
  pilot's narrower, explicitly-caveated exception.

## Rollback
Disable stable entry links and restore previous sitemap only after checking that already issued public IDs remain resolvable. Do not discard the registry or restore stale user maps over newer writes. Data rollback requires separate reviewed procedure.
