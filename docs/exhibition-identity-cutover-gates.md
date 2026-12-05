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
- Correction 2026-12-05: a persistent registry exists (exhibition_identity_registry.json,
  155 records from the single owner-approved bootstrap e04d9b1) and a production writer
  existed and ran twice via cron before being found. Two distinct things happened about
  it, on two different timelines -- do not conflate them: (1) the live GitHub Actions
  workflow was disabled via the API as an interim, owner-approved, reversible measure,
  independent of any code change, and *is* in effect on main today (verified
  disabled_manually); (2) the code-level fail-closed gate (WRITER_RETIRED) and removal
  of the workflow's schedule trigger/write permissions exist only on draft PR #147 and
  are **not in effect on main until that PR is reviewed and merged** -- see
  docs/ai-handoff/CURRENT.md (2026-12-05). What is still missing, even after that PR
  merges, is any *real-write* mechanism authorized to add to that registry going
  forward; building one is a separate, explicitly-reviewed decision, not a resumption
  of the retired writer.
- Stripped-ID detection (idempotency mechanism 3 in
  docs/exhibition-identity-idempotency-design-proposal.md) must be implemented and
  verified -- not merely proposed -- before any future real-write mechanism is
  authorized. Without it, a row whose exhibition_id was accidentally stripped
  elsewhere cannot be told apart from a genuinely new exhibition, and a writer would
  mint a duplicate ID for already-identified content.
- Historical alias evidence not collected. Current data cannot prove past ordinal meaning.
- Preview related and venue records need active/archive eligibility and actual browser checks.
- Existing artist joins by shared official URL need disambiguation.
- No verified real deployment or physical Safari/PWA test.
- No production data access or migration authorization.
- PR #87 home/Discover, staging, backup and physical device gates remain open per handoff.
- No user history, raw keys, private identifiers or evidence payloads in public GitHub or GA.

## Rollback
Disable stable entry links and restore previous sitemap only after checking that already issued public IDs remain resolvable. Do not discard the registry or restore stale user maps over newer writes. Data rollback requires separate reviewed procedure.
