# Production acceptance plan — proposal only (2026-12-06)

Companion to exhibition-identity-cutover-gates.md. Research PR #157 at fbbb4c23f9d37ae0f43d3eabac0448fc415f64e6 has seven successful CI workflows; scratch implementation is not production authorization. Keep #146 untouched. No real writes, minting, backfill, migration, paid calls or activation.

## Gate A — research closeout
Record reviewed SHA, CI, isolation evidence and known gaps. Persisted duplicate-resolution evidence validation remains incomplete. Resolve before production, not by indefinite scratch expansion. Merge research only after explicit owner approval and review against current main.

## Gate B — trust boundary (design proposal)
Compare dedicated human-only approval interface with authenticated external event retrieval. Neither GitHub User actor nor null app attribution alone proves human action. Require independently verified immutable event, repository and submission binding, exact payload digest, explicit decision, candidate set and registry snapshot where applicable, fixed owner policy and replay prevention across all roles. Establish authenticity and tamper resistance; do not assume provider signatures exist. Unknown provenance fails closed. Test connector impersonation, forged event, edited approval, stale snapshot, reused event and revoked authorization. No external integration authorized by this plan.

### Gate B amendment — owner decision recorded 2026-12-10 (scoped; documentation only)
Recorded from the owner's own direct statements in a live Claude Code session on 2026-12-10 (not relayed, not inferred). No further paper trail exists beyond that statement; none is implied.

- **Decision B-1 (accepted).** Asked whether "the owner's GitHub account merged this PR" is accepted as evidence of human approval, the owner answered: "GOでよいです。承認" ("GO is fine. Approved."). Therefore, **for the purposes of the editorial-approval mechanism proposed in `docs/exhibition-identity-simplified-editorial-approval.md` only** (one merged, reviewed batch PR = one approved batch; the merge event is the approval), a merge of a reviewed PR by the owner's GitHub account is accepted as evidence of human approval for Gate B. The other Gate B requirements still apply to that mechanism (repository and batch binding, exact payload digest, fixed owner allowlist, replay prevention, stale-snapshot detection, revoked-authorization check, fail-closed on unknown provenance).
- **Scope limits.** This is a deliberate, owner-accepted risk, not a finding that account attribution proves human intent. The sentence above ("Neither GitHub User actor nor null app attribution alone proves human action") remains true as a general statement and still governs every other context. The accepted residual risk is that agents use the same account and could, technically, perform the merge (see section 7 and risk 8.1 of the editorial-approval design). This decision does not resume, satisfy or supersede the separate cryptographic approach on #157 (`research/identity-creation-evidence-gate`) and #159 (`docs/identity-owner-approval-options`). That approach stays frozen under its own STOP. This is a different, narrower, non-cryptographic path that the owner chose.
- **Decision B-2 (no credential separation).** Asked whether to separate the agent credential from the approving credential, the owner answered: "わけなくてよい" ("no need to separate them"). The single shared account stays as it is. No new account, bot account or access token was created, and no repository permission was changed.
- **What this does not authorize.** It does not implement the editorial-approval mechanism, approve any mint, write, backfill, migration or merge to `main`, or change Gates A, C, D or E. `WRITER_RETIRED` stays `True`. The remaining open decisions in the editorial-approval design (items 3–15 of its section 15.8) stay open, and so do the cutover-gates blockers other than the "verified human approval" question.

## Gate C — read-only and staging
Use isolated snapshots, verify active/archive coverage, related/venue eligibility, three languages, canonical/hreflang and sitemap, unknown IDs, ended exhibitions, Chromium and physical Safari/PWA. No historical ordinal redirects without evidence. No production analytics or writes. Review writer exclusivity and restore drill. Existing cutover gates remain binding.

## Gate D — owner-approved pilot
Separate approval for production writer and a small new-submission-only cohort (proposed 1–3 exhibitions). No existing row backfill. Validate registry and exhibition publication consistency, retries and partial failures; no private-key or sync changes. #146 stays frozen; if safe private-history preservation cannot be demonstrated without it, pilot remains blocked. No indexable stable URL until separately approved.

## Gate E — release and monitoring
Require zero unauthorized or duplicate mints, zero wrong associations, zero lost user records, successful restore drill and resolvability of every issued public ID. Stop new writes on any invariant violation. Preserve issued IDs and routes; never restore stale user maps. Separate approval for indexing, broader rollout or migration. No private identifiers or evidence payloads in public GitHub or analytics.

## Parallel discovery
#153/#154 candidate preparation remains highest operational priority. Source evidence is not approval evidence. No production publication authorized here. Do not duplicate Claude Code's active work.
