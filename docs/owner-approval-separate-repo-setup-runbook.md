# Separate owner-only verifier repo — setup runbook (owner-executed, not run by this agent)

Companion to `docs/exhibition-identity-owner-approval-options.md` (the design doc — read that first for *why* each step exists; this file is the *how*, written as a sequential checklist for the owner to execute manually, later, if/when they choose). **Nothing in this document has been executed.** No repository was created, no key was generated, no secret was stored, no permission was changed. This is a prepared procedure only, per this round's explicit "no actual repository creation, credentials, settings changes, production activation" instruction.

Every step below is something only the owner can do — none of it is reachable from this agent's own git-push-only, unauthenticated-API-read-only access, by design (that lack of reach is the entire point of the design this runbook implements).

**Repository name used throughout this round, per the owner's directive: `tan-identity-verifier`** (this supersedes the placeholder name `taiwan-art-now-verifier` used in this file's prior draft — same design, exact name now fixed so every command below is copy-pasteable as written, not a template).

---

## Step 0 — Pre-creation verification (owner confirms BEFORE Step 1, not after)

**New this round, per the owner's explicit finding: the billing stop-spend setting and the connector allowlist must be verified actually-done BEFORE `tan-identity-verifier` exists, not recommended for "later" in a step that only runs after creation.** The prior draft of this runbook put the spending-cap instruction in Step 6 and the allowlist-tightening instruction in Step 1b — both reachable only *after* Step 1's repo already exists, which means a window exists, between creation and those later steps, where the new repo is live with neither protection confirmed. This step closes that window by moving both checks ahead of Step 1 and requiring the owner to CONFIRM each is already true, not merely "recommended" or "to do next":

1. **Actions spending limit — confirm it is already $0 (or the lowest the UI permits), right now, at the account level, before any repo tied to this design exists:**
   - Go to `https://github.com/settings/billing/spending_limits` (owner's own account — this is an account-wide setting, not per-repo, so it is checkable before `tan-identity-verifier` exists at all).
   - Confirm the Actions spending limit field already reads `$0` (or the lowest non-zero value the UI permits, per Step 6's full reasoning on why a literal zero may not be selectable in every billing UI version).
   - If it does not already read that value, set it now and re-check the page reflects the saved value — do not proceed to Step 1 on the assumption that "I'll set it later in Step 6"; Step 6 remains in this document only as the detailed arithmetic/reasoning reference, not as the point where this gets done.
2. **ChatGPT/Codex connector allowlist — confirm it is already tightened away from "All repositories," before any repo tied to this design exists:**
   - Go to `https://github.com/settings/installations`, find the ChatGPT/Codex connector entry, click "Configure."
   - Confirm its repository-access setting already reads "Only select repositories" with an explicit list — not "All repositories." If it currently reads "All repositories," narrow it now, before Step 1, specifically so that `tan-identity-verifier` is never implicitly in-scope for even the brief window between its creation and whatever later check might catch it.
   - (Step 1b below remains the step that re-confirms `tan-identity-verifier` specifically is excluded, once it exists — that is a different check: this Step 0 check is about the connector's *default* reach being narrow *before* the new repo is born into it; Step 1b is about verifying the *specific new repo* ended up excluded. Both are needed; neither substitutes for the other.)
3. **Only after both 1 and 2 are confirmed already-true (not merely planned) does Step 1 proceed.** If either check fails, stop and fix it first — do not create `tan-identity-verifier` while either protection is still only "intended for later."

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

1. In `tan-identity-verifier`, add a GitHub Actions workflow with **both** `workflow_dispatch:` (manual trigger) and `schedule:` triggers defined — but see step 1a below for the order they're actually turned on in.
   1a. **New this round, per the owner's explicit instruction: the FIRST real run of this workflow after real setup must be manual-trigger-only (`workflow_dispatch`), never on the `schedule:` cron.** Concretely: when the workflow file is first committed, either omit the `schedule:` trigger entirely and add it in a follow-up commit, or add it but leave the repository/environment in a state where the schedule cannot fire yet (e.g. the workflow checks a `policy/kill-switch.json`-style gate that defaults to "halted" until the owner flips it) — either way, the owner must trigger that first run themselves via `workflow_dispatch` (Actions tab → "Run workflow" button, or `gh workflow run <workflow-file> --repo <owner>/tan-identity-verifier`) and **watch it complete successfully** before the `schedule:` trigger is allowed to be live. Do not enable the cron schedule and the first run in the same commit/moment — the point is a human-observed first success, not an unattended one.
2. **Poll interval once the schedule is live: every 60 minutes, not every 10–15 minutes** (this revises the interval this file's prior draft suggested — see Step 6 below for the exact quota arithmetic that drove this change). Nothing in this design requires faster than hourly; a human-initiated approval ceremony is not a latency-sensitive workload.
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

**Hard spending cap — set this BEFORE Step 2's workflow goes live, not after, per this round's explicit instruction.** The $12/month included-usage figure above is a budget, not a hard ceiling by itself — GitHub Actions on a personal account can be configured to allow spending *beyond* the included amount unless a spending limit is explicitly set. Before enabling any real polling workflow:
1. Go to `https://github.com/settings/billing/spending_limits` (owner's own account).
2. Set the **Actions spending limit to $0** if the UI allows a literal zero. A $0 limit means: once the $12/month included usage is exhausted, further runs simply fail/queue rather than silently billing the owner's card — the correct fail mode for a background polling job that should never need to exceed the included allowance in the first place (720/2,000 minute-equivalent, per the table above).
3. If the UI does not accept a literal $0 (some GitHub billing UIs require a minimum non-zero cap to be set at all, as opposed to "unlimited"), set the lowest non-zero value the UI permits, and treat anything beyond $0 actually being spent as a signal to immediately investigate why usage exceeded the 36%-of-budget estimate above — it should not happen under the recommended 60-minute interval, and if it does, that itself indicates something is misconfigured (e.g. a runaway retry loop), not just "pay the overage."
4. Recommended default cadence given this cap: **hourly scheduled polling, or purely manual on-demand runs** (`workflow_dispatch`, triggered by the owner by hand when an actual approval/checkpoint is pending) — never a sub-hourly interval, and never a continuously-running/long-poll process, both of which would risk the $0 cap being hit during ordinary, non-urgent operation rather than only during a genuine misconfiguration.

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
7. **(new this round, owner-review item 1) Claim a `registry_commit_sha` for a checkpoint without ever obtaining `tan-identity-verifier`'s own signed source-binding statement (§8a) for it.** Expected: nothing downstream should treat that unsigned claim as provenance — only a binding whose own signature verifies, whose `domain` reads `"tan-identity-source-binding-v1"`, and whose `seq`/`registry_digest` match an already-trusted checkpoint, counts. A `registry_commit_sha` read directly off the public pending-request file, with no accompanying verified binding, must stay "advisory only."
8. **(new this round, owner-review item 2) Stop `tan-identity-verifier`'s poller entirely and confirm a downstream consumer actually notices.** Expected: once `poll_sequence` (§8b) stops advancing while real wall-clock time keeps passing (as observed by the consumer, never by a timestamp inside the signed heartbeat itself), the consumer must flag "poller stalled" — distinct from the legitimate "nothing changed, heartbeat still advancing" case, which must NOT be flagged as a problem.

---

## Step 8 — Signed-checkpoint integration contract

**Reconciled 2026-12-08 (this round) against the ACTUAL round-8 code**, not the round-7 design doc's simplified sketch. The round-7 doc (`docs/discovery/signed-checkpoint-provenance-design-round7.md`) proposed a 2-field `{"seq", "hash"}` checkpoint; the real implementation that was actually built this round, `scripts/exhibition_identity_signed_checkpoint.py` on branch `research/identity-creation-evidence-gate` (commit `6478291`, read directly for this reconciliation, not assumed), signs **five** fields per checkpoint, per the owner's explicit structural requirement, and this section is corrected to match it exactly. **Nothing in this section is implemented or activated this round** — `tan-identity-verifier` itself still does not exist.

**Core principle, restated precisely: `tan-identity-verifier` never signs a digest the main repo merely asserts. It only ever signs a digest it independently recomputed from registry content it independently fetched.** A "trusted checkpoint" is a claim about what `tan-identity-verifier` itself verified, not a notarization of whatever the main repo said.

**0. Exact signed fields, per the real `sign_checkpoint()` (do not drift from these again without re-reading the actual code):**

| Field | Lives in | Meaning |
|---|---|---|
| `seq` | inner `checkpoint` object | monotonic sequence number — how many records this checkpoint attests to (`records[:seq]`) |
| `registry_digest` | inner `checkpoint` object | `_registry_snapshot_hash(records[:seq])`, always independently recomputed by the signer, never copied from a caller |
| `prev_checkpoint_hash` | inner `checkpoint` object | `checkpoint_hash()` (sha256 of the *previous* checkpoint's own canonical bytes) — the hash-chain link; literal sentinel string `"genesis"` for seq 0 |
| `policy_version` | inner `checkpoint` object | identifies which policy/schema version this checkpoint was signed under |
| `domain` | inner `checkpoint` object | domain-separation tag (default `"tan-identity-checkpoint-v1"`) — refuses cross-context signature reuse |
| `signature` | outer envelope, sibling of `checkpoint` | hex-encoded Ed25519 signature over the **canonical bytes of the `checkpoint` object only** (not the envelope) |
| `key_id` | outer envelope, sibling of `checkpoint` | identifies which signing key produced `signature` — checked against the active/revoked-key lists (Step 4) before trusting the signature at all |

There is no `hash` field (the real field is `registry_digest`), no `signed_at` field (not part of the signed bytes at all — see freshness note in §4 below for why that's a feature, not an omission), and no `verifier_key_id` field (the real field is `key_id`, at the envelope's top level, not nested under `checkpoint`). The prior draft of this section used all three of those incorrect names; this revision replaces every occurrence.

**1. Canonicalization spec (exact, matching the real `_canonicalize()`):** `json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")`, applied to the inner `checkpoint` object only (the envelope's `signature`/`key_id` are never part of the signed bytes). Any float anywhere in the payload — including nested — is refused outright (`CheckpointError`) rather than serialized, the identical floats-forbidden convention PR #159's own `owner_approval_prototype.py` already uses for approval envelopes, for the identical reason: plain JSON float serialization is not guaranteed byte-identical across languages/library versions, which would silently break cross-process verification. Every real field a checkpoint needs (int seq, hex-string digests, string policy/domain tags) is representable without a float, so this costs nothing in practice here. **If `tan-identity-verifier`'s own implementation is ever written in a different language than this repo's Python, it must reproduce this exact canonicalization — sorted keys, these exact separators, UTF-8, floats forbidden — byte-for-byte, or a payload that canonicalizes differently between the two sides will produce a signature that verifies against one implementation and not the other.**

**2. Checkpoint request (published by the main repo, read by `tan-identity-verifier`'s poll — not pushed, per Step 2's poll-only design) — commit/source binding:**

A public file in `taiwan-art-now`, e.g. `docs/checkpoints/pending-checkpoint-request.json`, written whenever a new mint happens:
```json
{
  "proposed_seq": 847,
  "proposed_registry_digest": "<sha256 hex — the main repo's OWN computation, advisory only, never trusted as-is>",
  "registry_path": "scripts/exhibition_identity_registry.json",
  "registry_commit_sha": "<the exact commit SHA the registry file was read at>",
  "requested_at": "<ISO-8601 UTC — metadata for humans/logs only, NOT part of anything signed>"
}
```
`registry_commit_sha` is the commit/source binding this checkpoint traces back to: it is what lets a human (or a future audit) answer "which exact main-repo state did checkpoint seq=847 attest to?" without ambiguity — a checkpoint by itself (seq + digest) proves the registry's *content* at that position was genuine, but says nothing about *when* or under *what commit* that content existed without this field. `requested_at` is published alongside for human/log readability but is explicitly **not** part of the signed `checkpoint` object in §0 — timestamps are exactly the kind of field that invites clock-skew/replay confusion if folded into a cryptographically-verified payload; freshness is instead handled structurally, per §4 below.

**3. `tan-identity-verifier`'s independent verification (every field re-derived, nothing copied) — matching the real `sign_checkpoint()`/`verify_registry_against_checkpoint_history()` logic exactly:**
1. Fetch `registry_path` at `registry_commit_sha` from `taiwan-art-now`'s **public**, unauthenticated read API: `GET /repos/taiwan-chodofu/taiwan-art-now/contents/{registry_path}?ref={registry_commit_sha}`.
2. Recompute `_registry_snapshot_hash(records[:proposed_seq])` **using `tan-identity-verifier`'s own vendored/pinned copy of that hashing function** — not by importing or trusting any copy of the function the main repo ships, since a main-repo writer with `contents: write` could otherwise alter the hash function itself to make a bad digest "verify." (The pinned copy in `tan-identity-verifier` would need to be manually kept in sync by the owner if that function's logic ever changes — an explicit, deliberate point of friction, not an oversight.)
3. Compare the independently recomputed digest to `proposed_registry_digest`. **Mismatch → reject (the real code's `SignerDigestMismatchError`), do not sign, flag for owner review.** Match → proceed.
4. Build `checkpoint = {"seq": proposed_seq, "registry_digest": <its own recomputed value>, "prev_checkpoint_hash": checkpoint_hash(the verifier's own last-published checkpoint, or the literal string "genesis" if this is seq 0), "policy_version": <current policy version>, "domain": "tan-identity-checkpoint-v1"}` and sign **that exact object's canonical bytes** (per §1) with the Step 3.2 verdict-signing key — never the main repo's submitted digest field directly, even when the two are byte-identical; the trust basis is always the independent computation, not the input.

**4. Published trusted-checkpoint format (`tan-identity-verifier` → public, read-only for the main repo) — exact real shape:**
```json
{
  "checkpoint": {
    "seq": 847,
    "registry_digest": "<sha256 hex, tan-identity-verifier's own recomputed value>",
    "prev_checkpoint_hash": "<sha256 hex of the immediately preceding published checkpoint's own canonical bytes, or \"genesis\" at seq 0>",
    "policy_version": "<e.g. \"v1\">",
    "domain": "tan-identity-checkpoint-v1"
  },
  "signature": "<hex Ed25519 signature over the canonical bytes of \"checkpoint\" above — see §1>",
  "key_id": "<Step 3.2's verdict-signing keypair's id>"
}
```
Published at `checkpoints/latest.json` (most recent only, used as the pin a real verifier like the real code's `TrustedCheckpointPin` advances monotonically — rejecting any seq that isn't strictly greater than what's already pinned, and any `prev_checkpoint_hash` that doesn't chain correctly) and appended to `checkpoints/log.jsonl` (full ordered history, append-only — this is what a real mint-time gate needs to check a mismatch at *any* historical seq, not just the latest one, since round 7's truncation/tamper/restore attacks very often target a position that is NOT the latest).

**Freshness, concretely:** a checkpoint's own signed fields deliberately carry no timestamp (§1) — staleness here is never "is this checkpoint old by the clock," since a genuinely old, correctly-chained checkpoint for an old seq is still perfectly valid for verifying *that* seq. What must be fresh is the **poll cycle that produces new checkpoints at all**: tied to Step 2's 60-minute poll interval (Step 6), a mint-time gate should treat "no new checkpoint has been published covering the registry's current record count within roughly 2–3 poll cycles (≈2–3 hours)" as the operational staleness signal — i.e. the *absence* of an expected new checkpoint, not the age of an existing one, is what should trigger a reject-and-flag per the same fail-closed discipline (`MAX_POLICY_AGE`) already specified for the policy files in §"Separate-repo policy store" of the design doc. This is a distinct check from §3's per-seq digest verification, which has no clock in it at all and needs none.

**5. The verifier maintains its own independent latest-anchor, never derived from caller input — reaffirmed:** `TrustedCheckpointPin` (the real code's own stand-in for this) holds its pin in `tan-identity-verifier`'s own environment, advanced only by checkpoints `tan-identity-verifier` itself signed (§3–4) — never by whatever a caller (including a compromised main-repo writer) merely asserts is "the latest." This is the checkpoint-specific instance of the same "independent deployment gate" argument already made in the design doc's "Verifier deployment" section: downstream enforcement (whether a given registry state is accepted as genuine) happens entirely inside `tan-identity-verifier`'s own Actions run, against its own pinned state, which is structurally outside the main repo writer's reach for exactly the credential-isolation reasons already walked through there (App-installation scoping; poll-not-dispatch; no credential in the main repo that can reach the verifier repo).

**6. Main repo's future mint-time gate (not built — this is what a later, separately-approved round would add):**
1. Fetch the latest signed checkpoint from `tan-identity-verifier`'s public `checkpoints/latest.json`.
2. Verify the Ed25519 signature against `tan-identity-verifier`'s known **public** key (safe to hardcode/pin in the main repo, since a public key cannot itself be used to forge anything), checking `domain` matches the expected signing context first (the real code's `CheckpointDomainMismatchError`).
3. Apply the freshness discipline from §4 above (missing an expected new checkpoint for ≈2–3 poll cycles) and the same fail-closed rule: missing, unreachable, or stale checkpoint data → reject the mint, never proceed on local self-consistency alone.
4. Locally recompute `_registry_snapshot_hash(records[:seq])` for every checkpoint `seq` in the full `checkpoints/log.jsonl` history at or below the current record count, and confirm each still matches its signed `registry_digest`, and that the `prev_checkpoint_hash` chain itself is unbroken end to end — exactly what the real code's `verify_registry_against_checkpoint_history()` already does and already has 13 passing tests for. A mismatch at any checkpointed position is exactly how round 7's reorder/tamper/truncate/fabricated-history attacks become detectable (walked through in detail in `docs/discovery/signed-checkpoint-provenance-design-round7.md`) — this gate is the consumption side of that design, not a new detection mechanism.

**7. Explicitly out of scope for this contract:** the caller-supplied `source` trust boundary (whether the *evidence behind a mint* was genuine) is a separate problem from whether the *registry's own history* is genuine — this checkpoint contract only ever answers the second question. See Step 9 below for the first.

**8a. (New this round, owner-review item 1) The commit/source binding in §2 is unsigned and therefore not a real guarantee on its own.** `registry_commit_sha` in the pending-checkpoint-request file is published by the main repo, over its own unauthenticated public API, with no signature — anyone who can write to that public file can claim any `registry_commit_sha` they like, and nothing before this round's fix would have caught it. **Fix (design chosen: a separate signed statement, not folding the field into §0's checkpoint):**
- `tan-identity-verifier` signs a **second, distinct statement** — `{"seq": <int>, "registry_digest": <sha256 hex, the SAME value it independently recomputed per §3>, "registry_commit_sha": <the commit SHA it actually fetched the registry from in §3.1>, "domain": "tan-identity-source-binding-v1"}` — wrapped the same envelope-shape way as a checkpoint (`{"binding": {...above...}, "signature": <hex>, "key_id": <...>}`), canonicalized and signed exactly per §1.
- **Why a separate signed statement (option b) rather than adding `registry_commit_sha` as a sixth field inside §0's checkpoint object (option a):** the checkpoint's own five-field shape is already the real, already-tested contract on the unmerged `research/identity-creation-evidence-gate` branch (13 passing tests there, plus this round's own interop tests against it) — changing that shape mid-round to add a field would mean editing a different branch's already-settled contract for a concern the design doc's own Step 8 §7 already treats as distinct ("the caller-supplied `source` trust boundary... is a separate problem from whether the registry's own history is genuine"). A sibling signed statement, sharing the same `seq`/`registry_digest` values so it can be matched back to the checkpoint it accompanies, gets the same cryptographic guarantee without touching the checkpoint's own field shape.
- A consumer trusts `registry_commit_sha` for a given `seq` only if: the binding's own signature verifies against `tan-identity-verifier`'s public key, its `domain` reads exactly `"tan-identity-source-binding-v1"` (never `"tan-identity-checkpoint-v1"` — domain separation prevents a checkpoint being replayed as if it were a source-binding or vice versa), and its `seq`/`registry_digest` match the checkpoint already trusted for that `seq` (per §3–5). An unsigned `registry_commit_sha` claim — e.g. one read directly off the public pending-request file without this binding — must never be trusted for provenance, only as the advisory hint it already was before this round.
- Covered by `tests/test_checkpoint_integration_contract_e2e_round9.py::test_source_binding_is_signed_and_verifiable`, `::test_source_binding_domain_differs_from_checkpoint_domain`, `::test_unsigned_commit_claim_is_not_trusted_for_provenance`, `::test_source_binding_signature_forged_by_wrong_key_is_rejected`, `::test_source_binding_mismatched_seq_or_digest_against_checkpoint_log_is_detectable` (5 new tests, this round).

**8b. (New this round, owner-review item 2) Freshness needs an explicit heartbeat, not just inference from checkpoint cadence.** §4's original freshness discipline ("no new checkpoint within ≈2–3 poll cycles") cannot by itself distinguish "the registry genuinely hasn't changed" from "the poller died" — both look identical from the outside (no new checkpoint either way). **Fix:** on every poll cycle, whether or not a new checkpoint is produced, `tan-identity-verifier` signs a heartbeat statement — `{"poll_sequence": <int, monotonically incrementing once per poll, independent of and never reset by `seq`>, "latest_checkpoint_hash": <sha256 of the currently-pinned checkpoint's own canonical bytes, or "genesis" if none yet>, "domain": "tan-identity-heartbeat-v1"}`, wrapped and signed the same way (`{"heartbeat": {...}, "signature": <hex>, "key_id": <...>}`). Deliberately **no wall-clock timestamp inside the signed bytes** — same reasoning as §2/§4 for checkpoints: a monotonic counter avoids clock-skew/replay ambiguity entirely; the **consumer** correlates `poll_sequence` against its own locally-observed wall-clock time when it fetches the heartbeat, not the signer. A consumer can now tell the two failure modes apart: `poll_sequence` keeps advancing while `latest_checkpoint_hash` stays constant → nothing changed, verifier is alive; `poll_sequence` itself stops advancing → the poller is stalled/dead, independent of whether the registry changed. Covered by `tests/test_checkpoint_integration_contract_e2e_round9.py::test_heartbeat_advances_even_with_no_new_checkpoint`, `::test_heartbeat_reflects_latest_checkpoint_after_a_real_checkpoint`, `::test_heartbeat_signature_forged_by_wrong_key_is_rejected`, `::test_consumer_can_distinguish_stalled_poller_from_unchanged_state` (4 new tests, this round).

**8. Synthetic end-to-end integration test (new, this round):** `tests/test_checkpoint_integration_contract_e2e_round9.py` (new file, this branch) exercises this exact §0 field shape end to end — a synthetic stand-in "main repo" proposing a checkpoint request, a synthetic stand-in "verifier" independently recomputing and signing its own checkpoint, and a synthetic stand-in "mint-time gate" checking the published result before accepting it — without importing across branches into the real `research/identity-creation-evidence-gate` module (consistent with that module's own documented no-cross-branch-import convention, since the two branches remain separate and unmerged). It is a test of **this contract's shape being sufficient**, not a re-test of the real module's own internal logic, which already has its own 13 passing tests on its own branch. Results below in "Reconciliation and test results."

**8c. (New this round, owner-review item 3) Real-module interoperability, not just a synthetic lookalike.** The round-9 synthetic E2E test above (§8) proves this contract's *shape* is internally sufficient, but by itself never proves the real `scripts/exhibition_identity_signed_checkpoint.py` on `research/identity-creation-evidence-gate` actually agrees with it byte-for-byte. New file `tests/test_real_module_interop_round9.py` (this branch) closes that gap: it pulls the real module's exact source via `git show research/identity-creation-evidence-gate:scripts/exhibition_identity_signed_checkpoint.py` at pinned commit `fb37b717b182bc7d8ab7755829f60bd2ceab14e8` (read-only, no branch merge, no reimplementation — the real bytes are `exec()`'d into a synthetic module), calls the real `sign_checkpoint()`/`verify_registry_against_checkpoint_history()`/`TrustedCheckpointPin` directly, and cross-verifies in **both directions**: a checkpoint signed by this branch's own synthetic verifier is accepted by the real module's own verification function, and a checkpoint signed by the real module is accepted by this branch's own gate logic. This round's run of that test **found and fixed a real, previously undetected divergence**: this branch's own synthetic test digest formula did not match the real `_registry_snapshot_hash()` byte-for-byte (the synthetic side used `sha256(canon({"records": records}))`; the real function uses `sha256(json.dumps(records, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8"))` directly on the records list, no wrapping object) — exactly the kind of drift §1's own warning ("the pinned copy in `tan-identity-verifier` would need to be manually kept in sync... an explicit, deliberate point of friction") flagged as a risk in the abstract. Fixed this round; see `CURRENT.md` for the exact before/after. **This pin does not move automatically if `research/identity-creation-evidence-gate` changes again** — re-running this interop test against a new pin after any further change to that module is a standing follow-up, not something this file can verify about itself.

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

## Owner setup checklist (short derived summary — read Steps 1–9 above for the *why* and the exact commands; this is just the sequence, for a quick second pass)

0. [ ] **BEFORE creating anything:** confirm the Actions spending limit is already $0 (or lowest allowed) at `https://github.com/settings/billing/spending_limits`, AND confirm the ChatGPT/Codex connector's repository allowlist already reads "Only select repositories" (not "All repositories") at `https://github.com/settings/installations` — both must be already-true, not merely planned for a later step — Step 0.
1. [ ] Create `tan-identity-verifier` (private, owner's personal account, no README yet) — Step 1.
2. [ ] Verify the ChatGPT connector is NOT installed on it, and no existing token's scope reaches it; confirm no related secret exists in the main repo — Step 1b.
3. [ ] Add the poll workflow with BOTH `workflow_dispatch:` and `schedule:` defined, but trigger the FIRST real run manually via `workflow_dispatch` and watch it succeed before the `schedule:` cron is allowed to fire on its own; once confirmed working, poll interval is 60 minutes — Step 2.
4. [ ] Generate the owner's own approval-signing keypair fully offline (private half never touches this agent/chat/main-repo checkout) — Step 3.1.
5. [ ] Generate `tan-identity-verifier`'s own separate verdict-signing keypair; store its private half as a `tan-identity-verifier`-only Actions secret — Step 3.2.
6. [ ] Create `policy/active-keys.json`, `policy/revoked-keys.json`, `policy/kill-switch.json`, `checkpoints/latest.json`, `checkpoints/log.jsonl` in `tan-identity-verifier`; note the commit SHA (or cut a signed release) — Step 4.
7. [ ] Confirm `tan-identity-verifier`'s own workflow is the only place real verification logic runs; wire its signed-verdict publication (public, read-only), its signed source-binding publication (§8a), and its signed heartbeat publication (§8b) — Step 5, Step 8a/8b.
8. [ ] Re-confirm the Actions spending limit is still $0 (or lowest allowed) now that the poll workflow is about to go live for real — Step 6 (Step 0 already required this before repo creation; this is the final re-check right before the schedule actually turns on).
9. [ ] Run all 8 bypass tests; every one must fail to produce a valid approval/checkpoint/source-binding, and the stalled-poller test must be distinguishable from the nothing-changed case — Step 7.
10. [ ] Once comfortable: rehearse one full dry run with a synthetic/fake submission before signing anything real.

## Reconciliation and test results (this round, 2026-12-08)

- Step 8's checkpoint contract was reconciled against the real `scripts/exhibition_identity_signed_checkpoint.py` (`research/identity-creation-evidence-gate`, commit `6478291`) rather than the round-7 design doc's simplified 2-field sketch — the correct field set is `seq` / `registry_digest` / `prev_checkpoint_hash` / `policy_version` / `domain` inside the signed `checkpoint` object, plus `signature` / `key_id` at the envelope's top level. The prior draft's `hash`, `signed_at`, and `verifier_key_id` field names were wrong and have been replaced throughout Step 8.
- New synthetic end-to-end test file `tests/test_checkpoint_integration_contract_e2e_round9.py` (this branch) — see its own header for exact scope and the pass/fail count, reported in the commit message and `CURRENT.md` for this round.
- Free-quota numbers were re-verified (not newly re-derived) against the same figures already established in Step 6; this round's addition is the explicit hard-spending-cap recommendation, not new quota research.

### Integration-acceptance round (2026-12-08, this round, timeboxed to one pass — see `CURRENT.md` for the full report)

- **§8a (owner-review item 1, signed source binding):** closed. Design chosen: a separate signed statement (domain `tan-identity-source-binding-v1`), not a sixth field inside the existing checkpoint shape — reasoning in §8a above. 5 new tests, all passing.
- **§8b (owner-review item 2, heartbeat):** closed. Monotonic `poll_sequence`, no wall-clock in the signed bytes, domain `tan-identity-heartbeat-v1`. 4 new tests, all passing.
- **§8c (owner-review item 3, real-module interop):** closed. New file `tests/test_real_module_interop_round9.py`, pinned against `research/identity-creation-evidence-gate` commit `fb37b717b182bc7d8ab7755829f60bd2ceab14e8`, calls the real module's functions directly (not a lookalike), cross-verifies in both directions. **Found and fixed a real digest-formula divergence** between this branch's synthetic test helper and the real module — see §8c for the exact before/after. 9 new tests, all passing.
- **Separate-repo setup checklist refinements (item 4):** closed. New Step 0 (pre-creation verification of the $0 spending cap and the tightened connector allowlist, both required already-true before repo creation, not merely planned); Step 2 revised to require a manual `workflow_dispatch` first run, watched by the owner, before the `schedule:` cron is allowed to fire.
- Full suite this round: `tests/test_checkpoint_integration_contract_e2e_round9.py` + `tests/test_real_module_interop_round9.py` — 29 passed, 0 failed.
- **No blockers remaining from this round's 4 items** — all four were closed within this timeboxed pass. (The separate #157 findings and the Songshan venue audit, both named in the same directive email, are out of scope for this file/round and are being handled separately — see `CURRENT.md`.)

---

No part of this runbook has been executed by this agent. Creating `tan-identity-verifier`, generating real keys, storing any secret, and activating any real checkpoint/signature flow remain exclusively owner actions.
