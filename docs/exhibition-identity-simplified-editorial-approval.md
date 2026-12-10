# Exhibition identity: simplified editorial approval for permanent-ID creation (design proposal)

Status: **PROPOSAL ONLY. Not wired to anything.** Nothing here is called from any workflow, route,
cron, or production script. No change to `sync_exhibition_identity_registry.py`
(`WRITER_RETIRED = True` is unchanged), to `exhibition_identity_registry.json`, to
`manual_exhibitions.json`, to any `.github/workflows/*.yml`, or to user storage. No ID was minted
against real data. No backfill. This document does **not** resume, edit, or replace the frozen
#157 (`research/identity-creation-evidence-gate`) or #159 (`docs/identity-owner-approval-options`)
branches. Those stay frozen exactly as they are.

The owner asked, in a live session, for a non-cryptographic alternative to explore: tie approval of
a new permanent `exhibition_id` to ordinary GitHub editorial review of an exact reviewed commit and
payload, with an immutable submission ID. This document describes that mechanism, says honestly
what it does not prove, and checks it against the gates that already exist. The companion test file
`tests/test_exhibition_identity_editorial_approval_verification.py` ran only in a throwaway clone.
It contains a test-local prototype; it is not production code.

Written against `main` at `b22f4761` (PR #169 merged). It also uses the read-only Phase 3 readiness
assessment on `docs/exhibition-identity-phase3-readiness-assessment` at `6ac6043`, which is not
merged.

## 1. What already exists (verified in the code, not taken from earlier summaries)

| Piece | Where | What it actually does |
|---|---|---|
| Idempotent create | `scripts/exhibition_identity_lifecycle.py` `build_add_mutate()` | Requires a `create_request_id` and a literal `authorize_create=True`. Stores `create_request_id` and `create_request_fingerprint` (a SHA-256 of the fields) on the record. Replaying the same key with the same payload returns the existing record. The same key with a different payload raises `IdempotencyConflictError`. A whole-registry orphan/duplicate scan fails closed. |
| Self-reported provenance (PR #166, merged as `f4086ea`) | same module: `_normalize_source()`, `add_exhibition_for_submission()`, `DuplicateSourceError`, `LikelyDuplicateRequiresReviewError`; `exhibition_identity_editor.py` `_IMMUTABLE_PROVENANCE_FIELDS = ("source",)` | `source = {"kind": "github_issue"\|"manual_review", "reference": ...}`, structurally validated and normalized (`"#151"` becomes `"151"`). The same `source` cannot mint twice under a different request ID. An exact or fuzzy content resemblance forces an explicit `duplicate_review_confirmed=True`. `source` cannot be changed by an edit. **Nothing verifies that the cited issue exists or that anyone approved it** (the module says so in its own docstring). |
| Atomic snapshot write | `scripts/exhibition_identity_snapshot.py` `save_snapshot()` | Writes a temp file, fsyncs it, re-validates it, then `os.replace`. Refuses any write that drops an existing ID. |
| Single-host transaction | `scripts/exhibition_identity_transaction.py` `transaction()` | Takes an `fcntl.flock` lock. It writes the previous state to `<registry>.backup` before writing the new state, then fsyncs the directory. |
| Cross-host retry | `scripts/exhibition_identity_commit_with_retry.py` `attempt_with_retry()` | When a push is rejected: `git fetch`, `git reset --hard @{u}`, then re-run the mutation against the current remote state. |
| Commit step | `scripts/exhibition_identity_git_commit.py` `commit_and_push()` | Runs `git add` on **exactly one path** (the registry), then commit and push. |
| Design text this builds on | `docs/exhibition-identity-idempotency-design-proposal.md` section 2a (proposal) | Already says the only valid authorization for a create is "a verified, payload-bound human approval carrying an immutable submission ID". It sets out a `"<kind>:<reference>"` namespace, an allowlist, an authenticated reviewer, act-based separation for the single-maintainer case, a one-to-one mapping to `create_request_id`, replay and conflict handling, and no backfill. |
| Gates | `docs/exhibition-identity-cutover-gates.md`, `docs/exhibition-identity-production-acceptance-plan.md` (Gate B) | See section 9. |

This proposal is essentially a **concrete realization of idempotency section 2a, using GitHub PR
review as the approval channel.** It reuses mechanism 1, the PR #166 `source` field, and the three
persistence primitives without changing them. It names exactly which small changes would still be
needed (section 5).

## 2. Self-reported provenance vs. verified editorial approval

| | Self-reported provenance (PR #166 `source`, exists today) | Verified editorial approval (this proposal) |
|---|---|---|
| Question answered | "Where does the caller *say* this came from?" | "Did an authorized account deliberately approve *exactly this payload at exactly this commit*?" |
| Who can produce it | Anyone who can call the create function or edit the submission file | Only a GitHub account on the approver allowlist that also has write permission, through a GitHub-recorded event |
| Checked against | Shape only (closed `kind` set, non-empty reference) | GitHub's authenticated actor field, collaborator permission, the PR number, the head commit SHA, a SHA-256 of the canonical payload, edit status, and event ordering |
| Bound to content | No (the `source` is outside `_fingerprint_fields()`) | Yes (the digest covers `submission_id` + `payload` + `source`) |
| Stored as | `record["source"]` (immutable under edit) | `record["editorial_approval"] = {submission_id, approval_event_id, approver_login, approved_commit, payload_sha256}` (**must be made immutable, see section 5**) |
| Cryptographic proof | None | **None either** (see section 6) |

The two are complementary. `source` stays what it is: an origin label such as the Messenger or issue
number. It is never treated as approval evidence. The acceptance plan already says "Source
evidence is not approval evidence", and this design keeps that rule.

## 3. The mechanism

### 3.1 Submission and immutable submission ID
- A submission is **one pull request that adds exactly one file**,
  `submissions/pending/github_pr-<N>.json`:
  `{"submission_id": "github_pr:<N>", "payload": {<exhibition fields>}, "source": {<PR #166 shape>}}`.
- **Submission ID = `github_pr:<N>`**, where `<N>` is the PR number GitHub assigns. It is immutable,
  unique within the repo (issues and PRs share one number space), and not chosen by the submitter.
  This is a new `kind` in idempotency 2a's closed namespace. It is deliberately **separate** from
  `source.kind` (`github_issue`/`manual_review`). A submission can cite issue #900 as its source
  while its own ID is PR #42.
- The file must name its own PR. A mismatch is ambiguous and rejected.
- The `create_request_id` is **derived deterministically**: `"editorial:" + submission_id`. This
  gives the strict one-to-one mapping that idempotency 2a asks for by construction. A
  "different create_request_id for the same submission" cannot exist.

### 3.2 Approval token
The approver posts, in a PR review (state `APPROVED` or `COMMENTED`) or in a PR conversation
comment, exactly one line:

```
IDENTITY-CREATE-APPROVE submission=github_pr:<N> commit=<40-hex head SHA> sha256=<64-hex digest>[ confirm-not-duplicate=yes]
```

- `digest = sha256(json.dumps({"submission_id", "payload", "source"}, sort_keys=True, ensure_ascii=False))`.
  This canonical form is the same one `_fingerprint_fields()` uses, extended to cover the ID and
  source, so a digest can never be carried over to a different submission.
- Prose such as "LGTM" or "approved!" is **never** approval. Only the structured token counts.
- `confirm-not-duplicate=yes` is the explicit, recorded human choice from idempotency 2b.3. It is
  passed through as `duplicate_review_confirmed=True` and is only meaningful when detection flagged
  a resemblance.
- **Why a token, rather than relying on GitHub's `APPROVED` review state:** GitHub does not let a
  PR author approve their own PR. In this repo PRs are authored by the owner account. I checked this
  through the public API on 2026-12-10: all 30 most recent PRs (#135–#169) have author
  `taiwan-chodofu`, and PR #166 was also merged by `taiwan-chodofu` with 0 reviews. Agent commits are also made under the owner's identity. So a formal `APPROVED` review
  cannot happen today. The token in a `COMMENTED` review or a comment is the channel that actually
  works. If PRs were authored by a separate account (section 11, Q2), the verifier could
  additionally require `state == APPROVED` with no other change.

### 3.3 Verification rules (all must hold; any failure fails closed with zero identity action)
The verifier reads, from the GitHub API, the PR's head SHA, the files changed relative to the merge
base, every review and comment, and, for each candidate actor, the collaborator permission.

1. **Exactly one submission file** is added or modified under `submissions/` in the PR, and its
   `submission_id` equals `github_pr:<N>`. Otherwise the result is `AmbiguousApproval`.
2. **A token must exist**; with no token the result is `MissingApproval`. Any event with two tokens
   or a malformed token gives `AmbiguousApproval`. A token naming a different submission ID, found
   anywhere in this PR, gives `AmbiguousApproval`. This is a hard reject, never "pick one".
3. **Authorized approver**: the actor login is on a fixed allowlist kept in the repo (today: the
   owner). The collaborator permission is also checked **at verification time** and must be
   `admin`, `maintain`, or `write`. If `performed_via_github_app` is set, the approval is rejected
   even when the login is allowlisted. All three cases give `UnauthorizedApprover`.
4. **Exact commit**: the token's commit equals the PR's **current** head SHA. For a review, GitHub's
   own `commit_id` must also equal it, or the result is `AmbiguousApproval`. Any force-push or new
   commit after approval changes the head, so the result is `StaleApproval`.
5. **Exact payload**: the token's digest equals the digest recomputed from the file **at that
   commit**. Otherwise the result is `PayloadMismatch`.
6. **Not edited**: an edited comment or review is rejected (`EditedApproval`). For comments this is
   `updated_at != created_at`. For review bodies the REST object has no `updated_at`; the verifier
   would need GraphQL `lastEditedAt`/`includesCreatedEdit` (to be confirmed before building).
7. **Act separation** (idempotency 2a, single-maintainer clause): the approval's server-set
   `created_at` must be strictly after the head commit's time. The approval must be a separate
   event from the one that created the submission. Otherwise the result is `StaleApproval`.
8. **Not replayed**: the event belongs to this PR number (`ReplayedApproval` otherwise). Its
   `approval_event_id` must not already appear on any registry record for a *different*
   submission. This second check runs **inside the `transaction()` lock**, so two concurrent mints
   cannot both consume one event.
9. Stale or invalid tokens are ignored when a later valid one exists. That is how a fresh approval
   replaces a stale one. If no valid token exists, the error for the most recent token is raised.

### 3.4 Mint (after verification only)
- Mint from the **approved commit's blob**, not from a working tree. Design rule, not
  scratch-verified: if the minting base (for example `main` after merge) also contains that path
  with a different blob, the result is `StaleApproval`.
- Mutation = `build_add_mutate(payload, create_request_id="editorial:"+sid, authorize_create=True,
  source=..., duplicate_review_confirmed=<from token>)`. After that, stamp
  `editorial_approval` on the new record. On idempotent replay, require that the existing record's
  `editorial_approval` has the same `submission_id` and `payload_sha256`, or raise
  `IdempotencyConflictError`.
- Publication row: in the same mutation, the matching `manual_exhibitions.json` row (with
  `exhibition_id`) is derived from the registry, which makes it idempotent and re-derivable on
  retry. It is written with the same temp+fsync+replace pattern.
- Persistence: `attempt_with_retry()` unchanged, with `commit_and_push()` staging **both** files
  (section 5), so the registry change and the exhibition-data change are one git commit and one
  push.
- Invocation: deliberate and manual only, by the owner, never scheduled. `WRITER_RETIRED` and the
  retired writer stay as they are. Any future writer is a separate module requiring separate Tier-2
  owner approval.

## 4. Rejection matrix (what each required rejection maps to)

| Required rejection | Rule | Scratch-verified by |
|---|---|---|
| Missing approval | 3.3.2 | `test_missing_approval_rejected`, `test_non_token_comment_is_not_approval` |
| Stale approval (payload changed since approval) | 3.3.4 / 3.3.7 | `test_stale_approval_after_payload_change_rejected_then_fresh_approval_accepted`, `test_approval_predating_commit_rejected` |
| Changed payload (hash/commit mismatch) | 3.3.5 / 3.3.4 | `test_changed_payload_digest_mismatch_rejected`, `test_review_commit_id_disagreeing_with_token_rejected` |
| Ambiguous approval | 3.3.1 / 3.3.2 | `test_ambiguous_two_submission_files_rejected`, `test_ambiguous_token_for_other_submission_rejected`, `test_ambiguous_two_tokens_in_one_event_rejected` |
| Replayed approval | 3.3.8 | `test_replayed_approval_from_another_pr_rejected`, `test_replayed_approval_event_already_consumed_rejected_under_lock` |
| Unauthorized approver | 3.3.3 | `test_unauthorized_actor_rejected` (not allowlisted / read-only / via GitHub App) |
| Edited approval | 3.3.6 | `test_edited_approval_rejected` |

Every rejection test also asserts **zero identity action**: no new remote commit, unchanged
registry bytes in the minting clone, and no `.backup` created (so `transaction()` never started).
The one exception is the under-lock replay case: there `transaction()` starts and the mutation
raises before any write.

## 5. Changes this design would still need before any real wiring (none made here)

1. **`editorial_approval` must become immutable** by adding it to `_IMMUTABLE_PROVENANCE_FIELDS` in
   `scripts/exhibition_identity_editor.py`. Today `update_record()` lets an edit overwrite it. This
   is confirmed by the characterization test
   `test_editorial_approval_is_NOT_yet_immutable_under_update_record_KNOWN_GAP`. The orphan scan
   should also check that `editorial_approval` and `create_request_id` with the `editorial:` prefix
   appear together.
2. **`commit_and_push()` must stage the publication file too.** As written, it commits only the
   registry. The negative-control test
   `test_negative_control_stock_commit_and_push_splits_the_two_files` shows the remote ending up
   with an approved ID and no publication row. The verification used a test-local `run` wrapper
   that stages `manual_exhibitions.json` alongside; a real version would be a small, reviewed
   change, such as a `paths=` argument.
3. **A real verifier client** that fetches reviews, comments, the PR head, changed files, and
   collaborator permission from the GitHub API. Public-repo reads work without authentication, but
   the collaborator-permission endpoint needs authentication (it returned `401` without a token
   during this work). So the verifier needs a read-scoped credential.
4. **Detection must be shown before approval** (idempotency 2b.2). In the prototype, resemblance
   detection runs at mint time and blocks unless `confirm-not-duplicate=yes` is present. That
   enforces "no silent duplicate" but **not** "the reviewer saw the warning before approving". A
   read-only, pre-approval detection report on the PR (for example a helper that prints the token
   together with the detection labels) is needed. This is not designed in detail here, and no
   workflow is proposed.
5. A persisted `pending_review` state (idempotency mechanism 3) is still not built. The prototype
   fails closed by **raising**, which is safe but leaves the queue state to the PR itself.

## 6. Trust assumptions, and what this does NOT prove

This is **not equivalent to cryptographic signing**, and it does **not** meet the production
acceptance plan's Gate B as that gate is written (section 9). It trusts:

- **GitHub as the authority** for who posted an event, when (server-set timestamps), on which PR,
  against which commit, and with what permission. A GitHub-side compromise or bug defeats it.
- **The GitHub account equals the human.** This is the weakest assumption, and in this project it
  is **currently false in practice**. Agents (Claude Code and the relay tooling) push commits under
  the owner's identity through the local credential helper. All recent `main` commits are authored
  `taiwan-chodofu`, and PR #166 was authored and merged by the same account. Any process holding
  that credential could post a well-formed token, and GitHub would report the owner as the actor.
  `performed_via_github_app` only catches GitHub Apps, not a personal access token or a credential
  helper. **The mechanism proves "the owner account posted this", not "the owner, a human,
  decided this."** Section 11 lists ways to narrow this gap. Until one is chosen, an approval made
  with an agent-reachable credential cannot be told apart from a human approval.
- **The verifier and mint code, and the host they run on.** A modified verifier can accept
  anything. Nothing here signs the verifier's output.
- **Git's commit SHA (SHA-1, with collision detection) as the commit binding**, and SHA-256 for the
  payload digest.
- **That the allowlist and permission check are read at verification time.** Permission revoked
  after minting does not undo the mint. An approver removed before verification does fail.

It does **not** prove: human presence or intent, the identity of whoever held the session, that
the reviewer actually read the payload rather than rubber-stamping a token a tool prepared, or
correctness of the exhibition content itself.

## 7. Residual tampering risks (even with this mechanism)

1. **Credential misuse**: any holder of the owner credential, human or agent, can approve (section 6).
2. **Forged stamp in the registry**: `editorial_approval` is plain JSON in the repo. Anyone with push
   access can hand-write a record with a plausible stamp and skip the verifier entirely. The
   mitigation is re-verification on audit: re-fetch the cited `approval_event_id` from GitHub and
   recompute the digest. That is possible because every field is a GitHub-resolvable reference,
   but it is not automatic, and it fails if the event was deleted.
3. **Deleted evidence**: a comment or review can be deleted after minting. The record keeps the
   event ID and digest, but the server-side proof is gone. Nothing here archives the event.
4. **Committer-time spoofing**: the act-order check compares a server-set approval time with a
   **committer-supplied** commit time, which the committer can backdate. This check is weak. The
   strong bindings are the commit SHA and the digest.
5. **Rubber-stamping, or a wrong `confirm-not-duplicate=yes`**: a human error mints a genuine
   duplicate. This is demonstrated, not hypothetical:
   `test_stripped_id_resubmission_with_wrong_human_confirmation_mints_duplicate_RESIDUAL_RISK`.
6. **Edits to `update_record`-mutable fields after minting**: the approved payload is only the
   create-time payload. Later ordinary edits (title or date corrections) are not re-approved by
   this mechanism, by design. It governs ID *creation*, not every edit.
7. **Until section 5.1 lands**, an ordinary edit can rewrite the approval stamp itself.

## 8. Stripped-ID resubmission

"Stripped-ID" means an exhibition that lost its `exhibition_id`, or never had one, and arrives
again as a submission.

- **Same PR or submission replayed**: the derived `create_request_id` resolves to the original
  record, so the original ID comes back and nothing new is minted
  (`test_original_submission_replayed_returns_original_id`).
- **Same content in a new PR with the same `source`**: blocked by PR #166's `DuplicateSourceError`
  or `LikelyDuplicateRequiresReviewError`
  (`test_same_payload_resubmitted_under_new_pr_cannot_mint_again`).
- **Same content in a new PR with a different `source`**: blocked by
  `LikelyDuplicateRequiresReviewError` unless the approver adds `confirm-not-duplicate=yes`
  (`test_stripped_id_resubmission_same_content_new_pr_blocked_without_explicit_confirmation`). If
  the human confirms wrongly, a duplicate ID is minted (risk 7.5).
- **Content edited before resubmission** (dates changed, for example): detection uses exact-dates
  matching, a limitation already documented in `_detect_likely_duplicate()`, so it may not flag
  the resubmission. Only the human reviewer catches it.
- **Reattaching an existing ID** to a stripped row ("actually a duplicate", 2b.3) is **not**
  provided by this mechanism. It approves *creation* only. Reattachment stays with mechanism 3's
  unbuilt `pending_review` path.
- The 177 currently unidentified manual rows are **out of scope. No backfill.** This mechanism
  must never be used to mint IDs for existing rows in bulk.

## 9. Reconciliation against existing gates (nothing is silently weakened)

**`docs/exhibition-identity-cutover-gates.md`**

| Gate / blocker | Effect of this design |
|---|---|
| 1. Issue IDs once; never reuse dry-run IDs | **Supports.** Double-mint prevention was scratch-verified (P1 below). Dry-run IDs are untouched. |
| 1. Retain **independent** backup; verify restore | **Not satisfied.** `.backup` is not independent (section 10). The remote (GitHub) is the only off-host copy. No restore drill was done. |
| 1. Writer exclusivity | **Partial.** flock plus fetch/reset/re-run was verified for same-host and cross-clone races. "Do not mount two writers" still requires that the retired writer stays retired and that any future writer is the single sanctioned one. |
| 2–6 (shadow, staging, URL release, PR #87, user data) | **Untouched.** No route, sitemap, client, or user storage change. Those gates still apply in full. |
| Blocker: "independent durable creation evidence … implemented and verified … verified, payload-bound human approval carrying an immutable submission ID" | **Not closed by this document.** This is a candidate realization. Payload binding, immutable submission ID, replay and ambiguity rejection, and fail-closed behaviour were scratch-verified. "**Human**" and "**verified**" are only met at the level of the GitHub-authenticated account (section 6). The owner must decide explicitly whether that is acceptable. |
| No backfill of the 177 rows | **Preserved** (section 8). |
| Rollback: never discard issued IDs | **Preserved.** Minted IDs live in git history. Recovery re-uses them (P5). |

**`docs/exhibition-identity-production-acceptance-plan.md`**
- **Gate B, stated plainly: this design does not satisfy Gate B as written.** Gate B says "Neither
  GitHub User actor nor null app attribution alone proves human action" and asks to "establish
  authenticity and tamper resistance". This design relies on the GitHub User actor. Adopting it
  means the owner **explicitly amends Gate B**, recording the accepted trust assumptions in
  section 6. It must not be read as having met Gate B. Gate B's other items are covered: payload
  digest, explicit decision, repository and submission binding, fixed owner policy (allowlist),
  replay prevention, and the tests for edited approval, reused event, stale snapshot, and revoked
  authorization (checked at verification time).
- Gates A, C, D, and E: unchanged. Gate D's 1–3-exhibition, new-only pilot remains the right first
  scope if the owner ever adopts this design.

**`docs/exhibition-identity-idempotency-design-proposal.md`**
- 2a: namespace (`github_pr:` kind) ✓; fingerprint-bound approval ✓; allowlist ✓;
  authenticated-actor field ✓ (account-level, section 6); act-based separation ✓ (server time;
  weak commit-time side, risk 7.4); one-to-one mapping to `create_request_id` ✓ (by construction);
  replay is idempotent and conflicts are rejected ✓; fields immutable ✗ until section 5.1; no
  backfill ✓; "still not signed/cryptographic" ✓ (this design says so too).
- 2b: detection never authorizes by itself ✓. **"Shown to the reviewer before approval" ✗** until
  section 5.4.
- Mechanism 3 (`pending_review` persistence, reattachment): unchanged, still unbuilt.

**`docs/exhibition-identity-contract.md`**: UUIDv4 assigned once at editorial creation, never
regenerated, missing IDs never silently repaired. All are kept. This mechanism only adds an
approval precondition in front of `create_record()`.

## 10. The `.backup` file is NOT an independent or off-host backup

`transaction()` writes `<registry>.backup`. I verified what it is
(`test_backup_is_local_untracked_single_generation_same_filesystem`):

- **Same directory and same filesystem** as the registry (`st_dev` is equal).
- **One generation only.** After two transactions it holds the state after the first, and the
  original is gone.
- **Untracked and never pushed.** `commit_and_push()` stages only the registry, so `.backup` never
  reaches the remote. On a GitHub Actions runner it disappears with the ephemeral VM.

**It protects against:** a bad or failed mutation in the *current* working copy (the validated
previous state is kept), and a crash during the primary write. `save_snapshot()`'s
temp+fsync+replace already covers that crash on its own.

**It does NOT protect against:** disk or filesystem loss, deleting the checkout (the test deletes
the clone and the `.backup` goes with it), a runner VM being recycled, loss or corruption more than
one generation back, a logically wrong mutation that passed validation, or GitHub-side loss. The
only durable copy today is **git history on GitHub, a single provider**. Gate 1's "independent
backup" and "restore drill" remain open.

## 11. Verification evidence (throwaway clone only)

Environment: a fresh `git clone` of the public repo at `b22f4761` in WSL Ubuntu
(`~/tan_editorial_throwaway`, Python 3.12.3, real `fcntl`). `git remote remove origin` was run
immediately, so the clone could not push anywhere. Every scenario creates its own bare remote and
clones under `tempfile.TemporaryDirectory()`. Each test's `tearDown` asserts that the real
`exhibition_identity_registry.json` and `manual_exhibitions.json` are byte-identical to the import
snapshot.

```
python3 -m unittest tests.test_exhibition_identity_editorial_approval_verification -v
Ran 33 tests in 16.752s
OK
python3 -m unittest discover -s tests -t . -p 'test_exhibition_identity_*.py'
Ran 217 tests in 21.027s        (184 pre-existing + 33 new)
OK
```

| Property | Tests (all `ok`) |
|---|---|
| P1 same submission cannot mint two IDs | `DoubleMintPreventionTests` (6): sequential repeat, a second valid approval, ambiguous push via the existing `_ambiguous_push_once`, a stale-clone race (2nd writer's first push really rejected), a 3-clone threaded race, and a resubmission under a new PR |
| P2 changed payload needs fresh approval | `test_stale_approval_after_payload_change_rejected_then_fresh_approval_accepted`, plus the matrix in section 4 |
| P3 concurrent updates preserve IDs | `test_mint_edit_mint_race_across_clones_preserves_all_ids` (mint, edit, and mint from three mutually stale clones; every seed record is byte-identical except the edited one; legacy rows untouched); `test_threads_in_one_checkout_serialize_through_flock` (6 mints + 1 edit in threads) |
| P4 registry and exhibition data in one commit | `test_mint_commit_contains_registry_and_manual_together` (the tip commit touches exactly `manual_exhibitions.json` and `registry.json`; invariant "approved IDs == published IDs" holds at **every** remote commit); `test_negative_control_stock_commit_and_push_splits_the_two_files` (the unmodified primitive splits the two files) |
| P5 crash and recover keeps all issued IDs | `CrashRecoveryTests`: a child process is killed with `os._exit(137)` (a) after the manual write but before the registry `os.replace`, (b) after both writes but before `git commit`, (c) after the push landed but before the caller saw it. Recovery is `fetch` + `reset --hard @{u}` in that scratch clone, then re-run. Every previously issued record is byte-identical, there is exactly one record for the submission, and case (c) re-uses the already-landed ID. Also: deleting the whole working clone loses no ID, because the remote has all of them. |

**Mutation check** (`sabotage_check.py`, throwaway only, not committed): each sabotage made the
suite fail. Disabling the commit check broke the stale test. Disabling the digest check broke the
mismatch test. A random `create_request_id` broke 7 tests; note that the resubmission path was
still caught by PR #166's duplicate gate, which shows the second defensive layer. Removing manual
staging broke 6 tests. Removing the under-lock replay check broke the replay test. Removing the
allowlist check broke the unauthorized test. Removing the edit check broke the edited test.

What was **not** verified: real GitHub API behaviour (all events are injected dicts in the shape of
API objects), GraphQL edit detection for reviews, the "post-merge blob differs" rule (3.4), and
pre-approval detection display (5.4).

## 12. Open questions for the owner

1. **Is "authenticated as the owner GitHub account" acceptable as "verified human approval"**, given
   that agents currently push with that account's credential? If yes, Gate B needs an explicit,
   recorded amendment. If no, this design does not unblock anything until Q2 is resolved.
2. **Separate the agent credential from the approval credential?** Options, none chosen:
   (a) agents use a separate bot account or a fine-grained token limited to pushing branches, so
   that tokens posted from the owner account can only come from the owner's own sessions;
   (b) submission PRs authored by a bot account, so the owner can give real `APPROVED` reviews
   (GitHub blocks self-approval); (c) keep the single account and accept risk 7.1.
3. Should approval events be archived (for example, the token's full API JSON copied into the
   minting commit message) so that later deletion does not erase the evidence (risk 7.3)?
4. Where should the pre-approval detection report appear (5.4), without adding a workflow? Is it
   acceptable as a manually run helper that prints the token and the detection labels together?
5. Are the section 5 changes (immutable `editorial_approval`, two-path commit) acceptable as the
   next scratch-only increment, separately from any production wiring?

## 13. Confirmation of scope

This branch adds only this document and the scratch-only test file. Not touched: `WRITER_RETIRED`
(still `True`), the real registry and manual data, any workflow, `docs/ai-handoff/outbox.md`, the
#157 and #159 branches, user storage, and routes. Nothing was merged and no PR was opened.
