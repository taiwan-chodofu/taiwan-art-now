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
- No authoritative persistent registry or production writer integration yet.
- Historical alias evidence not collected. Current data cannot prove past ordinal meaning.
- Preview related and venue records need active/archive eligibility and actual browser checks.
- Existing artist joins by shared official URL need disambiguation.
- No verified real deployment or physical Safari/PWA test.
- No production data access or migration authorization.
- PR #87 home/Discover, staging, backup and physical device gates remain open per handoff.
- No user history, raw keys, private identifiers or evidence payloads in public GitHub or GA.

## Rollback
Disable stable entry links and restore previous sitemap only after checking that already issued public IDs remain resolvable. Do not discard the registry or restore stale user maps over newer writes. Data rollback requires separate reviewed procedure.
