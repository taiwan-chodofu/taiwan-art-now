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
