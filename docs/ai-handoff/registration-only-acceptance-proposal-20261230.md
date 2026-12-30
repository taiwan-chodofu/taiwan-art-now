# One-new-exhibition registration: acceptance clarification for review

Status: PROPOSAL ONLY, 2026-12-30. Not an owner decision, rollout approval, gate waiver or configuration instruction. Main reviewed: ae206b31529c2fe2971494c77c8f28b63d10d9df. #246 is merged/live; the tooling has not been invoked against production.

## Proposed amendment to the production acceptance plan

Append the following under Gate C, only after independent review and explicit owner acceptance:

"For the new-submission-only registration milestone, Gate C checks apply to the surfaces actually changed. The pilot appends exactly one genuinely new, explicitly approved exhibition consistently to the identity registry and ordinary manual publication data. It preserves all existing records, identifiers, archival state, ordinal/legacy associations and private user storage. It must verify the ordinary exhibition remains readable, complete publication fields, duplicate prevention, exact approval binding, writer exclusivity, current-base protection, failure containment and independently recoverable backups.

Stable-ID public routes, navigation/canonical/sitemap changes, historical redirects and private-history migration are not part of this milestone and must remain inactive. Their existing browser and physical Safari/PWA acceptance requirements remain in force before their respective releases. Existing ordinary publication behaviour is still exercised for the new record. Passing registration acceptance does not imply completion of the public-URL or private-history milestones."

Append under Gate D:

"The current implementation supports exactly ONE item (MAX_ITEMS=1); the older 1–3 wording is not authority to submit multiple items. A real pilot requires a separate, concrete owner approval identifying the exact exhibition payload and immutable submission ID, reviewed code and data base, protection-change window if needed, write/publish/merge sequence, and stop/recovery procedure. An inert-code merge approval is insufficient."

These paragraphs are not yet operative. The existing plan remains binding pending acceptance. Gate B's already accepted shared-account limitation and all other binding/replay/stale-state requirements remain unchanged.

## Evidence and remaining work

| Requirement | Evidence / status |
|---|---|
| Complete approved publication row | #246; full Python1108/18skips and CI10/10, independent0112 no findings |
| Partial-save containment | Tested: no staging/commit/push after injected registry-save failure; dirty clone cannot be reused. Not multi-file rollback |
| Reader/public-URL/PWA activation | Excluded from proposed registration scope, still separately gated; device work paused |
| Protection precondition | Current ruleset29259398 has deletion + non_fast_forward only, no bypass actors; it does NOT meet driver preconditions |
| Required protection | Seven exact Actions-bound checks, strict current-main requirement, merge-only PR rule and no bypass; no settings change approved |
| Existing archive writer | Daily direct-push workflow conflicts with a PR-only protection window; previously reviewed window remains a proposal. Recheck queued/running jobs and human write pause immediately before any approved window |
| Backup/restore | Prior independent Drive backup and drills cover4c62d05, not current ae206b3. Never describe old snapshot as current. A pilot needs an independently stored pre-write baseline appropriate to its exact base |
| Candidate / payload | Not yet selected, source-verified or approved. Never invent exhibition facts or timestamps |
| Ordinal and user history preservation | Compare all existing records/associations against exact pre-write base; no existing-row backfill, rename or private-store write |
| Actual registration | Not authorized or executed |

## Concrete owner approval packet to prepare

1. One exhibition: official source URLs and exact supported publication fields, immutable submission ID, explicit approved added_at, museum, duplicate/ambiguous-candidate review across registry/manual/archive. Evidence of genuinely new submission; absence of a match alone is insufficient.
2. Exact code/base and existing-file preservation results. Existing entries and ordinal/legacy associations remain unchanged; intended diff is exactly one registry and one manual row.
3. Exact short-lived protection delta and restoration baseline, tested evidence checks, named operator and time window, archive-job/human-write coordination. Do not enable bypass or silently disable jobs.
4. Pre-write independent backup at the actual base and recovery procedure. Never roll back newer writes indiscriminately.
5. Explicit action boundary: approval of payload, production registration/build, branch publication, PR merge/automatic deployment and settings changes must each be covered by the scoped owner decision. A fresh base after an editorial approval merge must be checked again.
6. Post-write verification: exactly one ID and complete manual row; previous rows/archive/associations preserved; readback and ordinary publication check; no duplicate on a verified replay.
7. Stop on stale base, unknown approval/protection, ambiguous match, partial save or uncertain push. No automatic retries. Preserve evidence; use a new clone only after confirming the remote outcome. Any failure after commit/publication needs separate assessment.

No actual exhibition record or production approval is contained here. Do not ask the owner to approve an incomplete packet.

## Requested independent review

Assess whether the proposed Gate C/D wording accurately separates registration from public reader/private-history release without dropping a real safety dependency. Return any blocker with the concrete dependency and minimum correction. No new code, infrastructure, device setup, ruleset edits, mint, deployment or changes to #157/#159. If wording is acceptable, report that as a recommendation, not as owner acceptance.
