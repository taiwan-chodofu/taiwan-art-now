# Production acceptance plan — proposal only (2026-12-06)

Companion to exhibition-identity-cutover-gates.md. Research PR #157 at fbbb4c23f9d37ae0f43d3eabac0448fc415f64e6 has seven successful CI workflows; scratch implementation is not production authorization. Keep #146 untouched. No real writes, minting, backfill, migration, paid calls or activation.

## Gate A — research closeout
Record reviewed SHA, CI, isolation evidence and known gaps. Persisted duplicate-resolution evidence validation remains incomplete. Resolve before production, not by indefinite scratch expansion. Merge research only after explicit owner approval and review against current main.

## Gate B — trust boundary (design proposal)
Compare dedicated human-only approval interface with authenticated external event retrieval. Neither GitHub User actor nor null app attribution alone proves human action. Require independently verified immutable event, repository and submission binding, exact payload digest, explicit decision, candidate set and registry snapshot where applicable, fixed owner policy and replay prevention across all roles. Establish authenticity and tamper resistance; do not assume provider signatures exist. Unknown provenance fails closed. Test connector impersonation, forged event, edited approval, stale snapshot, reused event and revoked authorization. No external integration authorized by this plan.

## Gate C — read-only and staging
Use isolated snapshots, verify active/archive coverage, related/venue eligibility, three languages, canonical/hreflang and sitemap, unknown IDs, ended exhibitions, Chromium and physical Safari/PWA. No historical ordinal redirects without evidence. No production analytics or writes. Review writer exclusivity and restore drill. Existing cutover gates remain binding.

## Gate D — owner-approved pilot
Separate approval for production writer and a small new-submission-only cohort (proposed 1–3 exhibitions). No existing row backfill. Validate registry and exhibition publication consistency, retries and partial failures; no private-key or sync changes. #146 stays frozen; if safe private-history preservation cannot be demonstrated without it, pilot remains blocked. No indexable stable URL until separately approved.

## Gate E — release and monitoring
Require zero unauthorized or duplicate mints, zero wrong associations, zero lost user records, successful restore drill and resolvability of every issued public ID. Stop new writes on any invariant violation. Preserve issued IDs and routes; never restore stale user maps. Separate approval for indexing, broader rollout or migration. No private identifiers or evidence payloads in public GitHub or analytics.

## Parallel discovery
#153/#154 candidate preparation remains highest operational priority. Source evidence is not approval evidence. No production publication authorized here. Do not duplicate Claude Code's active work.
