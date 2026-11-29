# Exhibition identity contract (research, #102)

- Production ID: opaque UUIDv4 assigned once at editorial creation and persisted in the authoritative record. Never regenerate from title, date, URL, venue or ordinal. Dryrun IDs are prohibited.
- Editorial updates retain the ID. New records receive a new ID. Missing or duplicate IDs block the identity-enabled release; never silently repair by generating a new ID.
- Keep a durable public exhibition registry independent of active listing and 365-day archive pruning. Preserve IDs and minimum display metadata for ended exhibitions. Storage durability and backup must be verified before rollout.
- Legacy keys are aliases, not identities. Historical evidence is required for alias mapping. Ambiguous aliases remain unresolved; never infer historical ordinal from today's order. Preserve original saved records.
- Stable detail route uses ID lookup, not position. Unknown IDs return 404; no fallback to another exhibition. Existing routes unchanged in initial rollout.
- Identity-aware dedup must not merge different IDs based on similar titles or shared URLs. Flag for editorial review instead.
- Phase 1: validate public dataset and registry in shadow mode. Phase 2: stable links for verified records, no user storage writes. Phase 3: separately approved sync migration coordinated with #87, preserving independent want/seen/deletion states.
- Test edits, reorder, repeated titles, archive transition, restart, missing/corrupt registry, duplicate IDs, unknown IDs, rollback and concurrent editorial updates.
- No production migration or release authorized by this document. Historical archive and actual persistent volume remain unverified.
