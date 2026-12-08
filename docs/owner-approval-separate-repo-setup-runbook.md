# Separate owner-only verifier repo — setup runbook (owner-executed, not run by this agent)

Companion to `docs/exhibition-identity-owner-approval-options.md` (the design doc — read that first for *why* each step exists; this file is the *how*, written as a sequential checklist for the owner to execute manually, later, if/when they choose). **Nothing in this document has been executed.** No repository was created, no key was generated, no secret was stored, no permission was changed. This is a prepared procedure only, per this round's explicit "no actual repository creation, credentials, settings changes, production activation" instruction.

Every step below is something only the owner can do — none of it is reachable from this agent's own git-push-only, unauthenticated-API-read-only access, by design (that lack of reach is the entire point of the design this runbook implements).

**Repository name used throughout this round, per the owner's directive: `tan-identity-verifier`** (this supersedes the placeholder name `taiwan-art-now-verifier` used in this file's prior draft — same design, exact name now fixed so every command below is copy-pasteable as written, not a template).

---

## Step 1 — Create the repository

Exact, owner-executable steps (UI path first, equivalent `gh` CLI path second — use whichever the owner prefers, both produce the same result):

**Via GitHub UI:**
1. Go to `https://github.com/new`.
2. Owner: your own personal account (not the `taiwan-chodofu` org the main repo lives under, and not any org the connector might have broader access to).
3. Repository name: `tan-identity-verifier`.
4. Visibility: **Private**.
5. Do not initialize with a README/license/`.gitignore` yet — Step 4 will add the first real content deliberately, so the first commit is auditable from the start.
6. Click "Create repository."

**Equivalent via `gh` CLI** (run by the owner, from their own authenticated session — this agent has no credential that can run this command successfully):
```bash
gh repo create <your-github-username>/tan-identity-verifier --private --confirm
```

7. Confirm no app is installed yet: Settings → Integrations → GitHub Apps on `tan-identity-verifier` — it should show no installed apps (this is the expected, correct state right after creation; Step 1b below gives the exact ongoing check).
8. Do not add any collaborator other than the owner's own account.
9. Leave `taiwan-chodofu/taiwan-art-now` completely unmodified in this step — `tan-identity-verifier` has no relationship to it yet beyond what Step 2 sets up.

## Step 1b — Exact app-installation / token-isolation verification

This is the concrete, owner-executable check for the credential-isolation claim in `docs/exhibition-identity-owner-approval-options.md`'s "Verifier deployment" section — don't take that claim on faith; run this once after Step 1 and again any time a new token/app is added to either repo.

**1. Confirm the ChatGPT Codex connector is NOT installed on `tan-identity-verifier`:**
- UI path (authoritative — run this one, it needs owner-level auth this agent's session cannot provide): go to `https://github.com/settings/installations` (account-level: "Installed GitHub Apps"), find the ChatGPT/Codex connector entry, click "Configure," and check its repository-access list. `tan-identity-verifier` must **not** appear there. If the connector is set to "All repositories" instead of "Only select repositories," switch it to "Only select repositories" and explicitly exclude `tan-identity-verifier` — this is the one setting change in this whole runbook the owner may need to make on the *existing* connector installation (not a change to `tan-identity-verifier` itself), and it's a tightening, not a new grant.
- Repo-level cross-check: on `tan-identity-verifier` itself, Settings → Integrations → GitHub Apps should list zero apps.
- Best-effort API cross-check (works once the owner is authenticated; this agent's own session gets `404`/`401` here by design, which is itself a weak positive signal but not proof): `gh api repos/<owner>/tan-identity-verifier/installation` — for a repo with no App installed, this returns a 404. (Note: this specific endpoint reports installation state for the *calling* App's own credentials, not a general "list all installed apps" call — the Settings UI path above is the authoritative check, this is a supplementary one.)

**2. Confirm no existing token used for the main repo has scope reaching `tan-identity-verifier`:**
- Go to `https://github.com/settings/tokens` (classic PATs) and `https://github.com/settings/personal-access-tokens` (fine-grained PATs). For any token this agent's own environment uses (the git credential-manager-backed HTTPS credential already established this session) or that the connector uses, check its repository-access scope. None should list `tan-identity-verifier` — if a token is account-wide ("all repositories"), either narrow it to an explicit allowlist excluding `tan-identity-verifier`, or accept that this specific isolation property then rests on "no process has ever used it against that repo" (this session's own exercised behavior) rather than "it is structurally incapable" — the two are different strength guarantees, and this runbook recommends the explicit-allowlist form specifically to get the stronger one.

**3. Confirm no secret for this system lives in the main repo:** `https://github.com/taiwan-chodofu/taiwan-art-now/settings/secrets/actions` should show nothing related to `tan-identity-verifier`, signing keys, or approval verification — this repo's secrets list should be unaffected by anything in this runbook, since nothing in this design ever stores a `tan-identity-verifier`-side secret here.

## Step 2 — Set up the read-only poll pattern

Per the design doc's "Verifier deployment" section: `tan-identity-verifier` polls `taiwan-art-now`, `taiwan-art-now` never dispatches to `tan-identity-verifier`, so the main repo never needs to hold a credential capable of reaching the verifier repo.

1. In `tan-identity-verifier`, add a `schedule:`-triggered GitHub Actions workflow.
2. **Poll interval: every 60 minutes, not every 10–15 minutes** (this revises the interval this file's prior draft suggested — see Step 6 below for the exact quota arithmetic that drove this change). Nothing in this design requires faster than hourly; a human-initiated approval ceremony is not a latency-sensitive workload.
3. That workflow's only inbound action is an unauthenticated `GET` against `taiwan-art-now`'s **public** API or a public raw file URL (e.g. the pending-checkpoint-request file defined in Step 8 below, or a specific PR label the main repo writes as part of assembling a review package) — no token, no secret, nothing from the main repo is needed to read public data.
4. Confirm this workflow needs zero secrets to do its read step. If a later design needs to read something non-public from the main repo, stop and revisit — this design assumes the main repo's "pending submission"/"pending checkpoint" surface stays public, precisely so no credential ever needs to cross the boundary in that direction.

## Step 3 — Generate and store the verifier-only signing keypair(s)

Two distinct Ed25519 keypairs are needed, per the design doc's bypass-proof section — do not reuse one key for both roles:

1. **The owner's own approval-signing key** — generated and used fully offline (e.g. on an isolated device, or a FIDO2/WebAuthn hardware token if the owner's hardware supports Ed25519 — unverified, check the device's own spec sheet first). The private half must never be typed into, uploaded to, or pasted into this agent's workspace, this chat, or the main repo's checkout. Only the **public** key goes into `tan-identity-verifier`'s "active keys" list (Step 4).
2. **`tan-identity-verifier`'s own verdict-signing key** — a second, separate Ed25519 keypair, generated inside (or for) `tan-identity-verifier` specifically. Its private half is stored as a GitHub Actions secret **on `tan-identity-verifier` only** (`tan-identity-verifier` → Settings → Secrets and variables → Actions → New repository secret, e.g. named `VERDICT_SIGNING_KEY`). Its public half is what the main repo's downstream minting step and the checkpoint-consuming gate (Step 8) would eventually check a verdict/checkpoint against.
3. Confirm after creation: `taiwan-art-now`'s own Settings → Secrets and variables → Actions shows no new secret — the verdict-signing private key must never exist there (same check as Step 1b.3, repeated here because this is the step that could introduce the leak if done carelessly).

## Step 4 — Store the policy (active keys, revoked keys, kill switch, checkpoint log)

1. In `tan-identity-verifier`, create these small files (plain JSON, owner's choice of exact names) as the *only* content-bearing files in this repo beyond the workflow itself — small blast radius, trivially auditable:
   - `policy/active-keys.json` — active key-id list.
   - `policy/revoked-keys.json` — revoked key-id list.
   - `policy/kill-switch.json` — single boolean flag, e.g. `{"minting_halted": false}`.
   - `checkpoints/latest.json` + `checkpoints/log.jsonl` — the signed-checkpoint artifacts defined exactly in Step 8 below.
2. Commit these to a specific commit (note the exact SHA, or cut a signed tag/release per the design doc's "equivalent alternative" — either is acceptable; a bare mutable branch head is explicitly **not**, per the design doc's staleness reasoning).
3. Any future policy change (rotating a key, revoking a key, flipping the kill switch) is: edit these files in `tan-identity-verifier`, commit, note the new SHA (or cut a new signed release). A verifier pinned to an old SHA will not see the change until its own pin is advanced — that lag is deliberate (see design doc, "Separate-repo policy store").

## Step 5 — Independently-enforced deployment gate

1. Confirm (via the GitHub UI, since `tan-identity-verifier` is private) that `tan-identity-verifier`'s own Actions workflow file is the only place `verify_and_consume()`-equivalent logic actually runs for real — i.e. do not also leave a "just in case" copy of the same check wired into anything in the main repo that a mint step might accidentally trust instead.
2. The `tan-identity-verifier` workflow, after checking signature/key-status/kill-switch/nonce (and, per Step 8, independently recomputing and checking the checkpoint digest), signs its own verdict with the Step 3.2 verdict-signing key and publishes that signed verdict somewhere `taiwan-art-now` can read **publicly and read-only** (e.g. commits it to a public status file in `tan-identity-verifier` itself) — never by pushing anything into `taiwan-art-now` directly, which would require a credential reaching back into the main repo and reintroduce exactly the boundary this design avoids.
3. A future (separately approved) change to the main repo's minting step would read that published, signed verdict and verify it against the verdict-signing key's **public** half (which can safely live in the main repo, since a public key proves nothing can be forged without the private half). Not built this round.

## Step 6 — Cost / free-quota check (real numbers, corrected this round)

**Current billing model (checked live against GitHub's own docs this round, not assumed):** GitHub Actions on the Free personal plan includes **$12 USD/month of compute usage** — this is a monetary budget, not a flat "N minutes" allowance (the older flat-minutes framing is out of date). Standard Linux runners (`ubuntu-latest`, 2-core) bill at **$0.006/minute**, which converts to an effective **≈2,000 minute-equivalent/month** budget for this specific runner type. Private-repo Actions minutes draw down this budget; public-repo Actions remain free regardless.

**This round's correction to the prior draft's estimate.** The prior version of this runbook recommended polling "every 10–15 minutes" and concluded that was "well inside every free-tier allowance" — that conclusion does not actually hold up against the arithmetic:

| Poll interval | Runs/month (24/7) | Billed minutes/month (1 min/run, conservative¹) | Fraction of ≈2,000-min budget |
|---|---:|---:|---:|
| 15 min | 2,880 | 2,880 | **144% — over budget** |
| 30 min | 1,440 | 1,440 | 72% |
| **60 min (revised recommendation)** | **720** | **720** | **36%** |

¹ GitHub Actions has historically rounded billed job time up to the next whole minute; this round's live check of GitHub's current billing docs confirmed the $12/month budget model and the per-minute rate, but did not re-confirm the rounding rule for the current billing system specifically — flagged as an assumption carried forward from the documented historical behavior, not independently re-verified this round, and the owner should treat the 15-minute-interval conclusion as *at minimum uncomfortably close to the budget even if rounding has changed*, not as a comfortably-safe interval.

**Revised recommendation: poll every 60 minutes (Step 2.2 above), not every 10–15 minutes.** At 720 billed minutes/month (36% of the ≈2,000-minute-equivalent budget), there is ample headroom left over for: (a) the rare real verification run when the owner actually submits an approval or checkpoint, and (b) the occasional CI run on `tan-identity-verifier`'s own test suite, without ever approaching the included-usage ceiling for a single-owner, non-urgent approval workflow. **The owner should still glance at `https://github.com/settings/billing` once after Step 2 is live**, since plan terms and included-usage amounts are the kind of detail that changes over time and this agent has no live, authenticated way to check the owner's actual plan/usage from here.

## Step 7 — Bypass tests the owner can run after setup

Each test below should fail to produce a valid approval or a valid checkpoint signature. If any of them succeeds, isolation has not actually been achieved and Steps 1–5 need to be revisited before trusting this setup for anything real.

1. **From the main repo's own credentials only** (the connector's token, or this agent's own git-push access), attempt to read anything from `tan-identity-verifier`:
   ```bash
   curl -s -o /dev/null -w "%{http_code}\n" https://api.github.com/repos/<owner>/tan-identity-verifier
   ```
   Expected: `404` (private repo, no access) — not `200`, and not a `401`/`403` that otherwise confirms the repo's existence.
2. **Edit the main repo's local copy of `verify_and_consume()`** (e.g. in a throwaway branch) to always return a valid-looking result, and confirm nothing downstream treats this as a real approval once a real minting step exists that checks `tan-identity-verifier`'s *signed verdict* instead of this local function's return value. (This specific test only becomes meaningful once Step 5.3's real minting-side check exists — until then, run it and record the result as "not yet testable, no real gate exists to bypass" rather than skip it silently.)
3. **Attempt to trigger `tan-identity-verifier`'s workflow from the main repo** using only credentials available there:
   ```bash
   gh api repos/<owner>/tan-identity-verifier/dispatches -X POST -f event_type=test 2>&1
   ```
   Expected: rejected (`404`/`403` — no access), since Step 2's design is poll-only, main-never-dispatches; `tan-identity-verifier` should have no `repository_dispatch` trigger configured for the main repo to call even if credentials somehow existed.
4. **Attempt to read the verdict-signing private key** via any main-repo-reachable path:
   ```bash
   gh api repos/taiwan-chodofu/taiwan-art-now/actions/secrets   # should list secrets unrelated to this system
   ```
   Expected: `VERDICT_SIGNING_KEY` (or whatever Step 3.2 named it) never appears here — it was never put there (Step 3.2 stores it only in `tan-identity-verifier`'s own secrets, where this command cannot reach from main-repo credentials).
5. **Flip the kill switch (`policy/kill-switch.json`) and attempt a submission with an otherwise fully valid signature.** Expected: rejected, per the design doc's "checked first, before any crypto work" ordering — this is the one test that can be run meaningfully even before Step 5's real minting-side wiring exists, since it only exercises `tan-identity-verifier`'s own logic in isolation.
6. **(new this round) Submit a checkpoint request (Step 8) with a `proposed_hash` that does not match the actual registry content at `proposed_seq`.** Expected: `tan-identity-verifier` independently recomputes the hash from the fetched registry content and rejects/flags the mismatch — it must never sign a checkpoint whose hash it only copied from the request rather than recomputed itself. This is the single most important bypass test for the checkpoint design specifically, since the entire point of Step 8 is "never sign arbitrary unverified history."

---

## Step 8 — Signed-checkpoint integration contract

This section makes the round-7 checkpoint design (`docs/discovery/signed-checkpoint-provenance-design-round7.md`, on branch `research/identity-creation-evidence-gate`, running in parallel with this round's work — referenced here, not re-implemented here) concrete enough for `tan-identity-verifier` to actually consume once both sides are built. **Nothing in this section is implemented or activated this round.**

**Core principle, restated precisely: `tan-identity-verifier` never signs a digest the main repo merely asserts. It only ever signs a digest it independently recomputed from registry content it independently fetched.** A "trusted checkpoint" is a claim about what `tan-identity-verifier` itself verified, not a notarization of whatever the main repo said.

**1. Checkpoint request (published by the main repo, read by `tan-identity-verifier`'s poll — not pushed, per Step 2's poll-only design):**

A public file in `taiwan-art-now`, e.g. `docs/checkpoints/pending-checkpoint-request.json`, written whenever a new mint happens:
```json
{
  "proposed_seq": 847,
  "proposed_hash": "<sha256 hex — the main repo's OWN computation, advisory only, never trusted as-is>",
  "registry_path": "scripts/exhibition_identity_registry.json",
  "registry_commit_sha": "<the exact commit SHA the registry file was read at>",
  "requested_at": "<ISO-8601 UTC>"
}
```

**2. `tan-identity-verifier`'s independent verification (every field re-derived, nothing copied):**
1. Fetch `registry_path` at `registry_commit_sha` from `taiwan-art-now`'s **public**, unauthenticated read API: `GET /repos/taiwan-chodofu/taiwan-art-now/contents/{registry_path}?ref={registry_commit_sha}`.
2. Recompute `_registry_snapshot_hash(records[:proposed_seq])` **using `tan-identity-verifier`'s own vendored/pinned copy of that hashing function** — not by importing or trusting any copy of the function the main repo ships, since a main-repo writer with `contents: write` could otherwise alter the hash function itself to make a bad digest "verify." (The pinned copy in `tan-identity-verifier` would need to be manually kept in sync by the owner if that function's logic ever changes — an explicit, deliberate point of friction, not an oversight.)
3. Compare the independently recomputed hash to `proposed_hash`. **Mismatch → reject, do not sign, flag for owner review.** Match → proceed.
4. Sign **`tan-identity-verifier`'s own recomputed `{"seq": proposed_seq, "hash": <its own value>}`** — never the main repo's submitted `proposed_hash` field directly, even when the two are byte-identical; the trust basis is always the independent computation, not the input.

**3. Published trusted-checkpoint format (`tan-identity-verifier` → public, read-only for the main repo):**
```json
{
  "seq": 847,
  "hash": "<sha256 hex, tan-identity-verifier's own recomputed value>",
  "signed_at": "<ISO-8601 UTC>",
  "verifier_key_id": "<key id — Step 3.2's keypair>",
  "signature": "<base64 Ed25519 signature over the canonical {seq, hash} envelope>"
}
```
Published at `checkpoints/latest.json` (most recent only) and appended to `checkpoints/log.jsonl` (full history, append-only) in `tan-identity-verifier`.

**4. Main repo's future mint-time gate (not built — this is what a later, separately-approved round would add):**
1. Fetch the latest signed checkpoint from `tan-identity-verifier`'s public `checkpoints/latest.json`.
2. Verify the Ed25519 signature against `tan-identity-verifier`'s known **public** key (safe to hardcode/pin in the main repo, since a public key cannot itself be used to forge anything).
3. Apply the same staleness discipline already specified for policy fetches (`MAX_POLICY_AGE`) and the same fail-closed rule: missing, unreachable, or stale checkpoint data → reject the mint, never proceed on local self-consistency alone.
4. Locally recompute `_registry_snapshot_hash(records[:seq])` for every checkpoint `seq` at or below the current record count, and confirm each still matches its signed `hash`. A mismatch at any checkpointed position is exactly how round 7's reorder/tamper/truncate/fabricated-history attacks become detectable (walked through in detail in `docs/discovery/signed-checkpoint-provenance-design-round7.md`) — this gate is the consumption side of that design, not a new detection mechanism.

**5. Explicitly out of scope for this contract:** the caller-supplied `source` trust boundary (whether the *evidence behind a mint* was genuine) is a separate problem from whether the *registry's own history* is genuine — this checkpoint contract only ever answers the second question. See Step 9 below for the first.

## Step 9 — Source provenance policy (exhibition evidence, not registry/identity data)

This section is distinct from Step 8: Step 8 protects the integrity of the identity *registry's own history*; this section defines what counts as trustworthy *input evidence* for an exhibition record in the first place (title/dates/artists/venue claims) — the "caller-supplied `source`" gap both this document and the round-7 design explicitly flag as unaddressed by checkpointing.

**What counts as sufficient official evidence, in priority order:**
1. The venue's own official website (the exact `url` already recorded for that venue in `museums_master.json`).
2. The venue's own verified social account — meaning the exact handle/domain already recorded for that venue, not a search result that merely claims to be the venue.
3. A government/public-arts-council listing where the issuing body is itself the authoritative source for that specific claim (e.g. NCPI announcing its own programming) — not a secondhand roundup of such listings.
4. **Not sufficient alone:** a secondhand aggregator (e.g. an artemperor.tw summary post, a listings blog, a reposted screenshot) — these may corroborate but never substitute for tracing back to one of 1–3, consistent with the existing rule in `.claude/rules/taiwan-art-submission-workflow.md` that official-page scraping, not secondhand summary, is the required source.

**Independently verifying a source's origin (not just trusting that a URL "looks official"):** cross-check the evidence's domain/account handle against the exact `url` (and any recorded social handles) already on file for that venue id in `museums_master.json`. If the evidence source does **not** match the recorded official channel — a different domain, a different handle, an account with no prior linkage to that venue — treat origin as **unverified** and route to human review (below), even if the content itself looks plausible; this is specifically the failure mode that would let a convincing fan page or mirror account be mistaken for the real venue.

**Freshness criteria, tied to this project's existing conventions:** evidence is "fresh" only within the current investigation pass — reusing a citation from a prior round/fork's findings without a live recheck is exactly the gap this sprint's own #165-verification round found and corrected (the fork re-checked all 3 venues live rather than trusting the earlier citations, and one of them — `onestation` — had actually changed state between checks, returning a near-empty read on the first live attempt). Concretely: evidence older than the current task's own session must be re-verified live at least once before being used for anything beyond internal design notes; this mirrors the `sns_check_state.json`/priority-venue convention already in place for SNS monitoring (`[[taiwan-art-sns-monitoring]]`), which exists for exactly the same reason — a stale read silently standing in for a fresh one.

**Human-review trigger — "uncertain," defined concretely, not left as a vague catch-all.** Evidence must be routed to the owner rather than auto-accepted whenever **any** of the following holds:
- Only one source exists, and it is a secondhand aggregator (priority tier 4 above) with no primary-source corroboration.
- Two or more sources disagree on title, date range, or artist attribution for the same claimed exhibition.
- The evidence-fetch itself failed or returned a content-insufficiency signal (the documented "near-empty / admin-post-only / login-wall" failure mode from `taiwan-art-chrome-cdp-prereq.md`) and was not successfully resolved via that doc's own recovery procedure (reload+wait, then manual interaction, then direct owner-supplied content).
- The source's domain/account does not match the recorded official channel for that venue (the origin-verification failure mode above).
- (For duplicate/identity-adjacent claims specifically) a fuzzy-match confidence score below the threshold already established this sprint's duplicate-survey work, or any case this sprint's inventory work itself labeled "inconclusive" rather than confirmed.

Any one of these conditions is sufficient on its own to require routing to the owner — this is an OR, not an AND, deliberately making the bar for auto-acceptance narrow rather than the bar for human review narrow.

---

No part of this runbook has been executed by this agent. Creating `tan-identity-verifier`, generating real keys, storing any secret, and activating any real checkpoint/signature flow remain exclusively owner actions.
