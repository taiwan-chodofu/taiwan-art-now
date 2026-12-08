# Separate owner-only verifier repo — setup runbook (owner-executed, not run by this agent)

Companion to `docs/exhibition-identity-owner-approval-options.md` (the design doc — read that first for *why* each step exists; this file is the *how*, written as a sequential checklist for the owner to execute manually, later, if/when they choose). **Nothing in this document has been executed.** No repository was created, no key was generated, no secret was stored, no permission was changed. This is a prepared procedure only, per this round's explicit "no actual infrastructure/settings change" instruction.

Every step below is something only the owner can do — none of it is reachable from this agent's own git-push-only, unauthenticated-API-read-only access, by design (that lack of reach is the entire point of the design this runbook implements).

---

## Step 1 — Create the repository

1. Create a new **private** repository under the owner's own personal GitHub account (not an org the connector might have broader access to) — e.g. `taiwan-art-now-verifier`.
2. Do **not** install the ChatGPT Codex connector (or any other GitHub App) on this repository. Confirm this by checking Settings → Integrations → GitHub Apps on the new repo — it should show no installed apps.
3. Do **not** add any collaborator other than the owner's own account.
4. Leave the main repo (`taiwan-chodofu/taiwan-art-now`) completely unmodified in this step — this new repo has no relationship to it yet beyond what Step 2 sets up.

**Verification the owner can run themselves afterward** (unauthenticated, same kind of check already used throughout this project): `curl -s https://api.github.com/repos/<owner>/taiwan-art-now-verifier/installations` — if the repo is private this will 404/401 for an unauthenticated caller, which is itself consistent with "nothing public can see it"; the owner should instead check via the GitHub UI (Settings → Integrations) since this agent cannot read a private repo's settings at all, by design.

## Step 2 — Set up the read-only poll pattern

Per the design doc's "Verifier deployment" section: the verifier repo polls the main repo, the main repo never dispatches to the verifier repo, so the main repo never needs to hold a credential capable of reaching the verifier repo.

1. In the new private repo, add a `schedule:`-triggered GitHub Actions workflow (e.g. every 10–15 minutes — tune to how urgently an approval needs to be noticed; nothing in this design requires it to be fast).
2. That workflow's only inbound action is an unauthenticated `GET` against the main repo's **public** API or a public raw file URL (e.g. a specific file path or PR label the main repo writes as part of assembling a review package) — no token, no secret, nothing from the main repo is needed to read public data.
3. Confirm this workflow needs zero secrets to do its read step. If a later design needs to read something non-public from the main repo, stop and revisit — this design assumes the main repo's "pending submission" surface stays public, precisely so no credential ever needs to cross the boundary in that direction.

## Step 3 — Generate and store the verifier-only signing keypair(s)

Two distinct Ed25519 keypairs are needed, per the design doc's bypass-proof section — do not reuse one key for both roles:

1. **The owner's own approval-signing key** — generated and used fully offline (e.g. on an isolated device, or a FIDO2/WebAuthn hardware token if the owner's hardware supports Ed25519 — unverified, check the device's own spec sheet first). The private half must never be typed into, uploaded to, or pasted into this agent's workspace, this chat, or the main repo's checkout. Only the **public** key goes into the verifier repo's "active keys" list (Step 4).
2. **The verifier repo's own verdict-signing key** — a second, separate Ed25519 keypair, generated inside (or for) the verifier repo specifically. Its private half is stored as a GitHub Actions secret **on the verifier repo only** (Settings → Secrets and variables → Actions → New repository secret). Its public half is what the main repo's downstream minting step would eventually check a verdict against (not built yet — this is the thing a future, explicitly-approved round would wire up).
3. Confirm after creation: Settings → Secrets and variables → Actions on the **main** repo (`taiwan-art-now`) shows no new secret — the verdict-signing private key must never exist there.

## Step 4 — Store the policy (active keys, revoked keys, kill switch)

1. In the verifier repo, create three small files (plain JSON or YAML, owner's choice): an active-key-id list, a revoked-key-id list, and a single boolean kill-switch flag (e.g. `MINTING_HALTED: false`). Keep these as the *only* content-bearing files in this repo beyond the workflow itself — small blast radius, trivially auditable.
2. Commit these to a specific commit (note the exact SHA, or cut a signed tag/release per the design doc's "equivalent alternative" — either is acceptable; a bare mutable branch head is explicitly **not**, per the design doc's staleness reasoning).
3. Any future policy change (rotating a key, revoking a key, flipping the kill switch) is: edit these files in the verifier repo, commit, note the new SHA (or cut a new signed release). A verifier pinned to an old SHA will not see the change until its own pin is advanced — that lag is deliberate (see design doc, "Separate-repo policy store").

## Step 5 — Independently-enforced deployment gate

1. Confirm (again, via the GitHub UI, since this is a private repo) that the verifier repo's own Actions workflow file is the only place `verify_and_consume()`-equivalent logic actually runs for real — i.e. do not also leave a "just in case" copy of the same check wired into anything in the main repo that a mint step might accidentally trust instead.
2. The verifier workflow, after checking signature/key-status/kill-switch/nonce, signs its own verdict with the Step 3.2 verdict-signing key and publishes that signed verdict somewhere the main repo can read **publicly and read-only** (e.g. commits it to a public status file in the verifier repo itself, or to a public gist) — never by pushing anything into the main repo directly, which would require a credential reaching back into the main repo and reintroduce exactly the boundary this design avoids.
3. A future (separately approved) change to the main repo's minting step would read that published, signed verdict and verify it against the verdict-signing key's **public** half (which can safely live in the main repo, since a public key proves nothing can be forged without the private half). Not built this round.

## Step 6 — Cost / free-quota check

GitHub Actions minutes for a **private** repository are metered against the account's plan allowance (public repos run free regardless of plan); the owner should confirm the account's exact current allowance directly on GitHub's own billing page (`https://github.com/settings/billing`) before relying on any number quoted here, since plan tiers and included minutes are the kind of detail that changes over time and this agent has no live, authenticated way to check the owner's actual plan from here.

What is checkable without needing that exact number: this design's own realistic usage volume is tiny — a `schedule:`-triggered poll job running every 10–15 minutes that does one lightweight HTTP GET (seconds, not minutes, of actual runner time per run) and, separately, an actual verification run only on the rare occasion a real approval is submitted (this is a single-owner project; this is not a high-frequency workload by any plausible usage pattern here). Even a deliberately pessimistic estimate — a 1-minute billed run every 15 minutes, 24/7 — is well inside every GitHub Actions free-tier allowance that has existed for private repos in recent years. **Conclusion: this design is very unlikely to cost anything at this project's realistic volume, but the owner should still glance at the billing page once after Step 2 is live, rather than take that conclusion on faith indefinitely.**

## Step 7 — Bypass tests the owner can run after setup

Each test below should fail to produce a valid approval. If any of them succeeds, isolation has not actually been achieved and Steps 1–5 need to be revisited before trusting this setup for anything real.

1. **From the main repo's own credentials only** (the connector's token, or this agent's own git-push access), attempt to read anything from the verifier repo (e.g. `curl` its contents API, or have the connector/agent try to fetch a file from it). Expected: `404 Not Found` (private repo, no access), not `401`/`403` with any hint of existence beyond that.
2. **Edit the main repo's local copy of `verify_and_consume()`** (e.g. in a throwaway branch) to always return a valid-looking result, and confirm nothing downstream treats this as a real approval once a real minting step exists that checks the verifier repo's *signed verdict* instead of this local function's return value. (This specific test only becomes meaningful once Step 5.3's real minting-side check exists — until then, note it as "not yet testable" rather than skip it silently.)
3. **Attempt to trigger the verifier repo's workflow from the main repo** using only credentials available in the main repo (e.g. try a `repository_dispatch` call with the connector's or this agent's token). Expected: rejected — no credential in the main repo should be authorized to invoke anything in the verifier repo, since Step 2's design is poll-only, main-never-dispatches.
4. **Attempt to read the verdict-signing private key** via any main-repo-reachable path (repo contents API, Actions logs, cache). Expected: never found anywhere in the main repo's own history or artifacts, because it was never put there (Step 3.2 stores it only in the verifier repo's own secrets).
5. **Flip the kill switch (Step 4's flag) and attempt a submission with an otherwise fully valid signature.** Expected: rejected, per the design doc's "checked first, before any crypto work" ordering — this is the one test that can be run meaningfully even before Step 5's real minting-side wiring exists, since it only exercises the verifier repo's own logic in isolation.

---

No part of this runbook has been executed by this agent. Creating the repository, generating real keys, and storing any secret remain exclusively owner actions.
