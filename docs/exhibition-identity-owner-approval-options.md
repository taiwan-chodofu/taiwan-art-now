# Owner approval options — design only

Companion to production acceptance plan (#158). No production writer, key generation, credentials, migration, real minting, paid calls or #146 work authorized.

## Decision proposal
Prefer an offline owner-controlled signing ceremony if GitHub native approval cannot demonstrate independent human authorization. GitHub remains transport and review history, not proof of human intent. Native GitHub reviews are simplest operationally but same-account connector attribution is insufficient; investigate actual provider evidence before adoption. A dedicated web admin with independent WebAuthn could provide stronger separation but adds hosting, session and recovery complexity. Local signing avoids a new server but requires an independent trusted device or hardware-backed key with owner verification and a trusted display of the exact payload. A key accessible to the AI terminal, or a mere touch prompt without verified intent, is insufficient. No assumption that existing hardware supports this.

## Proposed ceremony
1. Prepare immutable review package with submission ID, repository, schema/policy version, exact canonical exhibition payload and digest, explicit create/reattach/confirmed-new decision, candidate set and registry snapshot digest as applicable, unique nonce and expiry.
2. Owner independently views the exact package and approves on an isolated trusted interface. Sign a domain-separated canonical envelope, never a mutable branch name or free-text approval. Reject unknown fields, duplicate JSON keys and ambiguous serialization. Specify canonicalization and signature algorithm in a later reviewed protocol.
3. Independent verifier pins authorized public key and policy outside agent-controlled input; verifies signature, key status, expiry, repository, payload and snapshot bindings. Fail closed on unknown provenance. Consume event/submission once atomically with registry update; exact replay returns existing result, changed payload conflicts.
4. Separate publication authorization and writer; compare current snapshot under lock, no stale approval, partial write recovery and immutable audit. Protect trust roots and writer deployment from agent modification; if repository agents can replace verifier or keys, signature alone is not sufficient. No private evidence or keys in public GitHub or analytics.

## Bounded next step
Design-only threat model and synthetic fixture protocol. Compare native GitHub evidence with isolated signing using forged event, same-account connector, changed payload, replay, stale snapshot, revoked key, altered trust root, compromised agent workspace and partial failure cases. Define owner recovery and key rotation without bypass. No real keys or external integration until separate approval. Research #157 remains frozen pending explicit owner merge approval and current-main review. Resolve its persisted duplicate-resolution validation gap before production. #154 remains operational priority.

## Bounded comparison (per ChatGPT's `issuecomment-7477807343`, design-only)

Evaluated against this repo's actual, API-confirmed configuration, not a hypothetical one: the "ChatGPT Codex Connector" GitHub App that currently posts review comments on this repo declares permissions `{"actions":"write","checks":"read","contents":"write","emails":"read","issues":"write","metadata":"read","pull_requests":"write","statuses":"read","workflows":"write"}` and its comments carry `author_association: "OWNER"` — i.e. indistinguishable from the human owner's own account by GitHub's attribution alone, and already holding `contents: write` on this same repository. This is cited as concrete evidence, not assumed.

| Threat case | Native GitHub approval (PR review/merge/comment) | Isolated owner signing (proposed ceremony) |
|---|---|---|
| Forged event | Fails open — any actor with `issues:write`/`pull_requests:write` (the connector, a compromised token, a collaborator) can post a comment or approve a review indistinguishable from the owner's intent | Fails closed — verifier requires a signature over a canonical envelope; an unsigned or wrongly-signed event is rejected regardless of source |
| Same-account connector | Fails open — this repo's own connector already posts as `author_association: OWNER`; GitHub gives no way to tell "owner clicked merge" from "connector with `contents:write` pushed a commit/comment" | Passes by construction — the signing device/key is deliberately not reachable by the connector or by any agent workspace; a connector comment alone can never produce a valid signature |
| Changed payload | Weak — a review approves a PR diff at review time; nothing re-verifies the exact payload is still what the writer will mint from at mint time (TOCTOU gap between review and any later minting step) | Strong — envelope binds an exact canonical payload digest; verifier re-checks the digest at mint time and rejects any mismatch |
| Replay | Weak — GitHub has no built-in "this approval event is single-use for minting purposes"; the same merged PR/approval could in principle be pointed at by more than one downstream mint attempt | Strong — nonce + expiry, verifier consumes the submission atomically; exact replay returns the already-recorded result, a changed payload under the same nonce is rejected as conflict |
| Stale snapshot | Weak — review happens against whatever the registry/candidate state was at review time; no explicit snapshot-digest binding to what the writer sees at mint time | Strong — ceremony step 1 includes a registry snapshot digest; verifier compares current snapshot under lock before accepting (per step 4's existing design) |
| Revoked key | N/A in the review sense (GitHub's own account/token revocation is Amazon/GitHub-operated, outside this design) — but a revoked *connector* installation does not retroactively invalidate comments already posted and already acted on | Explicit gap, not yet solved here (see go/no-go below): the ceremony does not yet specify a rotation/revocation check at verify time; must be added before any real key is issued |
| Altered trust root | Fails open today — the connector's own `contents: write` means a compromised/malicious connector session could in principle edit the files this design itself would rely on (verifier config, pinned public key file) in the same repo it reviews | Depends entirely on where the pinned public key/policy actually lives; if it lives in a location the same `contents:write` principal can edit, this case still fails open — this is why "outside agent-controlled input" in the existing proposal is a hard requirement, not a nice-to-have (see Trust roots below) |
| Compromised agent workspace | Fails open — an agent workspace with repo push/PR rights can merge its own PR, or post a connector comment approving its own payload | Passes by construction, provided the signing device/key is physically/logically outside the agent workspace — the whole point of "isolated" |
| Partial failure | Undefined today — no explicit partial-write recovery path tied to GitHub review state | Defined in ceremony step 4 ("partial write recovery and immutable audit") but not yet exercised against a real failure injection; still a design, not a tested property |

**Recommendation**: a hybrid, not a binary choice. Keep GitHub PR review exactly as it is used today for *content* approval and audit trail — it is cheap, already in place, and good enough for "does this payload look right" review by a human or ChatGPT. But require the actual *minting authorization* (the step that creates a new public identity) to come from a separate, non-connector-attributable channel — the isolated signing ceremony already drafted above — precisely because this repo's own connector already has `contents: write` and `OWNER`-equivalent attribution, which defeats "same-account connector" and "altered trust root" if GitHub review alone were trusted as the minting gate. This keeps operational burden low (reviewers keep reviewing PRs as normal) while keeping the one high-consequence action (minting) behind a gate the connector cannot itself satisfy.

### Owner workflow (proposed, design-only)

1. PR review happens on GitHub as today (ChatGPT or owner comments, owner merges when content looks right). This produces no minting authorization by itself — it only advances the PR.
2. When a reviewed PR is ready for actual identity minting, the system (not the connector) assembles the immutable review package from §"Proposed ceremony" step 1 (submission ID, payload digest, candidate set, registry snapshot digest, nonce, expiry) and presents it on the isolated trusted interface/device — not inside the agent-reachable repo or chat session.
3. Owner independently reviews the exact package on that isolated surface (not a re-display inside this chat or inside the PR) and signs the canonical envelope, or rejects it.
4. The independent verifier (running outside agent-controlled input, per existing design) checks signature, key status, payload/snapshot bindings, and nonce/expiry, then atomically records the single-use consumption and triggers minting.
5. Publication/deployment is a further, separate authorization (existing Gate D/E boundary) — minting a record is not the same action as making it publicly resolvable.

### Trust roots

Two trust roots need real (not assumed) answers before any real key exists:

- **The owner's signing credential** (device/hardware key) — must be something the agent workspace and the GitHub connector cannot read, copy, or trigger. Not yet verified against real owner hardware; no assumption is made that current hardware supports this (per the existing Decision proposal text).
- **The verifier's pinned public key and policy location** — must sit somewhere the same `contents:write`-holding connector cannot edit. This needs to be checked against this repo's actual branch-protection and CODEOWNERS configuration (not assumed safe) before adoption; if the verifier's own config lives in a path the connector can push to, the "altered trust root" case above still fails open and the whole ceremony's integrity reduces to "did anyone notice the pinned key changed."

### Failure/recovery matrix

| Case | Failure mode if unaddressed | Recovery/mitigation |
|---|---:|---|
| Forged event | Unsigned/garbage event reaches verifier | Fail closed by default (no signature = no mint); no recovery needed, this is the designed-safe state |
| Same-account connector | Connector comment mistaken for owner intent | Minting gate never reads connector/PR state as authorization; recovery = verifier config review if this invariant is ever found violated |
| Changed payload | Mint uses stale/altered payload vs. what was reviewed | Verifier rejects digest mismatch; owner re-signs the new package from scratch |
| Replay | Same submission processed twice | Verifier's atomic single-use consumption returns the original result for exact replay, rejects changed-payload replay as conflict — no duplicate mint either way |
| Stale snapshot | Mint against an outdated registry view | Verifier's snapshot-under-lock check blocks the mint; owner re-initiates with a fresh snapshot digest |
| Revoked key | Minting proceeds on a key the owner no longer trusts | **Open gap** — rotation/revocation check is not yet specified; until it is, this is a go/no-go blocker, not a mitigated risk |
| Altered trust root | Pinned key/policy edited by a compromised principal | Depends on trust-root placement being genuinely outside connector/agent write scope (see Trust roots); if placement can't be confirmed safe, this stays an open gap too |
| Compromised agent workspace | Workspace tries to self-approve a mint | Isolated signing device is physically/logically unreachable from the workspace; no code-level recovery needed if isolation actually holds — recovery = incident review of how isolation was breached, if it ever is |
| Partial failure | Mint partially applied (e.g. registry updated, exhibition record not) | Ceremony step 4's "partial write recovery and immutable audit" — not yet exercised against an injected failure; must be tested with a synthetic fixture before any real key is issued |

### Go/no-go criteria (must all be satisfied before any real key, credential, or integration is introduced)

- [ ] Verifier's pinned key/policy location is confirmed, by actual inspection of this repo's branch protection/CODEOWNERS, to sit outside the GitHub connector's and any agent workspace's write scope — not assumed.
- [ ] Key/credential rotation and revocation check is specified and the verifier actually checks key status at verify time (currently an open gap, not solved by the existing ceremony draft).
- [ ] Nonce/expiry and atomic single-use consumption are implemented, reusing the same idempotency pattern already used/tested in #157's dedup/duplicate-resolution work rather than inventing a new one.
- [ ] Canonicalization and signature algorithm are specified in a reviewed protocol document (deferred in the existing "Proposed ceremony" step 2 — still deferred here; not resolved by this comparison).
- [ ] Partial-failure recovery (last row of the matrix above) is exercised against at least one synthetic injected failure, not just described.
- [ ] Deployment/publication authorization remains a separate, later gate from minting authorization (Gate D/E already enforce this; this proposal does not collapse them).
- [ ] At least one full dry-run of the owner workflow above is rehearsed by the owner, using a synthetic/fake submission, before any real submission is signed.

No real keys, credentials, production wiring, minting, migration, paid calls, or `#146` changes are introduced by this comparison. This PR remains Draft.
