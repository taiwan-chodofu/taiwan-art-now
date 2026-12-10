# Exhibition identity: simplified editorial approval for permanent-ID creation (design proposal)

Status: **PROPOSAL ONLY. Not wired to anything.** Nothing here is called from any workflow, route,
cron, or production script. No change to `sync_exhibition_identity_registry.py`
(`WRITER_RETIRED = True` is unchanged), to `exhibition_identity_registry.json`, to
`manual_exhibitions.json`, to any `.github/workflows/*.yml`, or to user storage. No ID was minted
against real data. No backfill. No GitHub account, bot account, or access token was created and no
repository permission or setting was changed. This document does **not** resume, edit, or replace the
frozen #157 (`research/identity-creation-evidence-gate`) or #159 (`docs/identity-owner-approval-options`)
branches. Those stay frozen exactly as they are.

**Revision 2 (2026-12-10).** Revision 1 (commit `d25adfc`) made one PR carry exactly one exhibition
(`github_pr:<N>`). An independent review pointed out that this breaks the real editorial pattern of
adding many exhibitions (for example 24) in one reviewed PR. Revision 2:

- makes the unit of approval **one reviewed batch** (one PR) containing many items, each with its own
  immutable per-item submission ID (section 4);
- compares the design against the simplest alternatives, **including today's manual review**, before
  recommending anything (section 3);
- explains changed rows, partial failure, replay, duplicates, and concurrency for batches (section 5);
- keeps the shared-credential limitation exactly as documented, and does **not** amend Gate B
  (sections 7 and 10);
- reuses revision 1's 33 scratch tests where they still apply, and adds 8 small scratch tests only for
  failure modes that batches introduce (section 12).

The owner asked, in a live session, for a non-cryptographic alternative: tie approval of new
permanent `exhibition_id`s to ordinary GitHub editorial review of exact reviewed content, with
immutable submission IDs. The companion test file
`tests/test_exhibition_identity_editorial_approval_verification.py` ran only in throwaway clones. It
contains test-local prototypes. It is not production code.

Written against `main` at `b22f4761` (PR #169 merged). It also uses the read-only Phase 3 readiness
assessment on `docs/exhibition-identity-phase3-readiness-assessment` at `6ac6043`, which is not merged.

## 1. What already exists (verified in the code, not taken from earlier summaries)

| Piece | Where | What it actually does |
|---|---|---|
| Idempotent create | `scripts/exhibition_identity_lifecycle.py` `build_add_mutate()` | Requires a `create_request_id` and a literal `authorize_create=True`. Stores `create_request_id` and `create_request_fingerprint` (a SHA-256 of the fields) on the record. Replaying the same key with the same payload returns the existing record. The same key with a different payload raises `IdempotencyConflictError`. A whole-registry orphan/duplicate scan fails closed. |
| Self-reported provenance (PR #166, merged as `f4086ea`) | same module: `_normalize_source()`, `DuplicateSourceError`, `LikelyDuplicateRequiresReviewError`; `exhibition_identity_editor.py` `_IMMUTABLE_PROVENANCE_FIELDS = ("source",)` | `source = {"kind": "github_issue"\|"manual_review", "reference": ...}`, structurally validated and normalized. **The same `source` value cannot appear on two records** (`DuplicateSourceError`; this matters for batches, see 4.4). An exact or fuzzy content resemblance forces an explicit `duplicate_review_confirmed=True`. `source` cannot be changed by an edit. Nothing verifies that the cited issue exists or that anyone approved it. |
| Atomic snapshot write | `scripts/exhibition_identity_snapshot.py` `save_snapshot()` | Writes a temp file, fsyncs it, re-validates it, then `os.replace`. Refuses any write that drops an existing ID. |
| Single-host transaction | `scripts/exhibition_identity_transaction.py` `transaction()` | Takes an `fcntl.flock` lock. Writes the previous state to `<registry>.backup` before writing the new state, then fsyncs the directory. |
| Cross-host retry | `scripts/exhibition_identity_commit_with_retry.py` `attempt_with_retry()` | When a push is rejected: `git fetch`, `git reset --hard @{u}`, then re-run the mutation against the current remote state. |
| Commit step | `scripts/exhibition_identity_git_commit.py` `commit_and_push()` | Runs `git add` on **exactly one path** (the registry), then commit and push. |
| Design text this builds on | `docs/exhibition-identity-idempotency-design-proposal.md` section 2a | Says the only valid authorization for a create is "a verified, payload-bound human approval carrying an immutable submission ID", with a namespace, an allowlist, an authenticated reviewer, act-based separation, a one-to-one mapping to `create_request_id`, replay and conflict handling, and no backfill. |
| Gates | `docs/exhibition-identity-cutover-gates.md`, `docs/exhibition-identity-production-acceptance-plan.md` (Gate B) | See section 10. |

## 2. Self-reported provenance vs. editorial approval

| | Self-reported provenance (PR #166 `source`, exists today) | Editorial approval (this proposal) |
|---|---|---|
| Question answered | "Where does the caller *say* this came from?" | "Did an allowlisted account deliberately accept *exactly this reviewed batch*?" |
| Who can produce it | Anyone who can call the create function or edit the submission file | Only an allowlisted account with write permission, through an event GitHub records (the merge, section 4.3) |
| Bound to content | No (`source` is outside `_fingerprint_fields()`) | Yes: the merge commit SHA plus a SHA-256 of the whole batch, stored on every minted record |
| Stored as | `record["source"]` (immutable under edit) | `record["editorial_approval"]` (**must be made immutable, see section 6.1**) |
| Cryptographic proof | None | **None either** (section 7) |

`source` stays an origin label and is never treated as approval evidence. The acceptance plan already
says "Source evidence is not approval evidence", and this design keeps that rule.

## 3. Alternatives compared, simplest first

Every option below except A5 relies on the same single GitHub account. So against the main threat
(an agent holding the owner's credential), **A0–A3 give the same authenticity: none of them proves a
human decided** (section 7). They differ in cost, in what they bind, and in how durable their evidence
is.

| | Option | How approval happens | Batch-friendly | Owner types a SHA/digest | Evidence durability | Verdict |
|---|---|---|---|---|---|---|
| A0 | **Today's manual review.** The agent opens a PR that edits `manual_exhibitions.json`. The owner reads the diff and merges. | Merge | Yes | No | Merge record (cannot be edited) | Good enough for **publishing content and ordinary edits**, and stays the process for those. It **creates no permanent IDs**, because the writer is retired, so on its own it does not answer the question. |
| A1 | **A0 + a merge-bound batch** (recommended, section 4). The PR adds one batch file. Merging *is* the approval. Afterwards the owner runs a mint command by hand. | Merge | Yes | No (tooling computes and stores the digest) | Merge record | **Smallest option that creates IDs.** Compared with A0 it adds per-item exactly-once IDs, binding to the exact reviewed bytes, and a link from every ID to its merge. |
| A2 | A1 + an explicit review keyword. Before merging, the owner submits a "Comment" review containing the fixed line `IDENTITY-CREATE-APPROVE batch=github_pr:<N>`. GitHub records the review's `commit_id`. | Review, then merge | Yes | No | Review: can be edited or deleted | Adds an ID-specific act separate from "merge". Under A1, merging a batch PR has no other effect (the batch file is not published), so the merge already is that act. **Not justified now.** It stays available if the owner wants the separation (Q3). Revision 1's token-verifier tests (edit detection, review `commit_id`, act ordering) apply here. |
| A3 | Revision 1's token, carrying `commit=` and `sha256=` | Comment or review | Only one item per PR | Yes, or copy-paste of a tool-printed token | Comment: can be edited or deleted | **Superseded.** Not batch-friendly. A pasted, tool-printed token is a rubber stamp and adds nothing over the merge commit that GitHub records itself. |
| A4 | Approve each row separately (one token per item) | 24 events per batch | No | Yes | Same as A3 | **Rejected.** It contradicts "one owner decision approves one reviewed batch". |
| A5 | Cryptographic signing | — | — | — | — | Belongs to the frozen #157/#159 work. Out of scope and not touched. |

Honest conclusion: **A0 is good enough for everything except creating IDs.** A1 is the smallest
addition that creates IDs safely. Compared with A0, it adds a defined unit (the batch), exactly-once
behaviour per item, payload binding, and fail-closed handling. It does not add any proof of human
intent. For Gate D's 1–3-exhibition pilot, A1 amounts to "A0 review plus one mint command". The
machinery of A2 and A3 buys nothing extra in authenticity. For that reason the token mechanism from
revision 1 is no longer the recommendation.

## 4. Recommended design (A1): one merged PR = one reviewed batch

### 4.1 Batch file
- A batch PR **adds exactly one new file** under `submissions/pending/`. Any file name is allowed;
  tooling suggests one. The file does not need to contain its own PR number, which removes revision 1's
  "commit again after the PR number is known" step:
  `{"items": [{"key": "01", "payload": {<full exhibition row>}, "source": {<optional, PR #166 shape>}, "duplicate_review_confirmed": <optional bool>}, ...]}`
- The PR may also delete an older pending file (this is how a rejected batch is retired, section 5.2).
  It may not modify or rename any existing pending file.
- Content PRs that are not batch PRs (corrections, docs) continue under A0 unchanged.

### 4.2 Immutable IDs
- **Batch ID = `github_pr:<N>`**, where N is the number of the PR that GitHub merged.
- **Per-item submission ID = `github_pr:<N>/<key>`**. Tooling assigns `key` (`01`…`24`). It must match
  `^[a-z0-9][a-z0-9-]{0,63}$` and be unique within the file. It is immutable because the merge commit
  is immutable.
- **`create_request_id = "editorial:github_pr:<N>/<key>"`**, derived deterministically. This gives a
  one-to-one mapping per item by construction.

### 4.3 Approval and binding (no hand-typed SHA or digest)
The verifier reads GitHub's own merge record for PR N (`merged`, `merged_by`, `merge_commit_sha`)
and the merger's collaborator permission. All of these must hold, and any failure fails closed with
zero identity action:

1. `merged` is true. Otherwise the result is `MissingApproval`.
2. The record belongs to PR N. Otherwise `ReplayedApproval`.
3. `merged_by` is on the in-repo allowlist (today: the owner) and has `admin`, `maintain`, or `write`
   permission at verification time. It is not via a GitHub App. Otherwise `UnauthorizedApprover`.
4. `merge_commit_sha` is on `main`. Compared with its first parent, it **adds exactly one** pending
   file and modifies none. Otherwise `AmbiguousApproval`. Squash merges and merge commits work.
   Rebase merges must be rejected, because the first-parent diff then covers only the last commit;
   only squash merges were scratch-tested.
5. The batch file on current `main` is byte-identical to its blob at the merge commit. Otherwise
   `StaleApproval`.
6. Keys are unique and well-formed. Otherwise `AmbiguousApproval`.

`batch_sha256 = sha256(canonical json {"batch_id", "items" sorted by key})` is **computed by the
tooling** and stored on every record. The owner never types a SHA or a digest. The owner's only act is
the normal GitHub merge of the reviewed diff.

### 4.4 Sources inside a batch
PR #166 forbids two records sharing one `source` value (`DuplicateSourceError`, scratch-confirmed for a
batch). A batch of 24 rows from one sweep therefore **cannot give every row the same source**. If an
item has no natural source of its own, the tooling derives a per-item one:
`{"kind": "manual_review", "reference": "github_pr:<N>/<key>"}`. This also blocks a real case: one
Messenger issue that announces two exhibitions cannot cite `github_issue:<same number>` on both rows
(Q6).

### 4.5 Mint (after merge, deliberate and manual only)
- The owner runs the mint by hand. It is never scheduled. `WRITER_RETIRED` and the retired writer stay
  as they are. Any real mint tool is a separate module that needs separate Tier-2 owner approval.
- **All-or-nothing:** every item is minted in **one** mutation, inside one `transaction()` and one
  `attempt_with_retry()`, landing as **one** commit that contains both the registry and the publication
  rows. If any item fails (duplicate, shared source, conflict), the mutation raises and nothing is
  written or pushed.
- Each new record gets `editorial_approval = {batch_id, submission_id, merge_commit, merged_by, batch_sha256}`.
  Publication rows in `manual_exhibitions.json` are derived from the registry, so they are idempotent
  on retry.
- **A batch is closed once it is minted.** Re-running with the same items and digest gives
  `no_changes`. Any other item set or digest for an already-minted batch ID gives `BatchConflict`.
- Before merging, the owner should see a **read-only dry-run report**: the item table, keys, the batch
  digest, and duplicate-detection labels, computed against current `main`. This is not built (6.4).
  It is the place to catch row failures before approval, so that post-merge failures come only from
  races.

## 5. How the batch design handles the hard cases

### 5.1 A changed row within an approved batch
- **Before merge:** no approval exists yet. The merge approves exactly the final head that GitHub
  shows, so there is no "stale approval" state. Residual risk, the same as A0: if the owner reviewed
  earlier, an agent pushed a change, and the owner then merged without looking again, the merge still
  approves the newer content. GitHub's "changes since your last review" view is the mitigation. A2
  would add a binding to the reviewed `commit_id`.
- **After merge, before mint:** if anyone changes the pending file on `main`, the result is
  `StaleApproval` and nothing is minted. A fix needs a new batch PR.
  Test: `test_row_changed_on_main_after_merge_is_stale_and_mint_is_refused`.
- **After mint:** if a minted batch is presented again with a changed row or an extra row, the result
  is `BatchConflict` or `IdempotencyConflictError`. Corrections to a minted exhibition go through the
  ordinary edit path (A0 review). The ID does not change.
  Test: `test_altered_or_extended_batch_after_mint_is_batch_conflict`.

### 5.2 Partial failure
- One failing row rejects **the whole batch with zero identity action**: no commit, no pushed ID.
  Test: `test_partial_failure_rejects_whole_batch_then_corrected_batch_mints` (row 3 of 5 duplicates
  an existing record).
- Recovery is a new reviewed batch PR that deletes the old pending file and adds the corrected batch.
  The old batch can never mint afterwards: its file is gone from `main`, so the result is
  `StaleApproval`. Its approval cannot be moved to another batch (5.3).
- Why not mint the good rows and skip the bad ones? Then one approval would cover a half-applied
  batch. Re-approval after a fix would need per-item closure rules, and "approved batch == minted
  batch" would no longer hold. All-or-nothing keeps one invariant: **one approval, one commit, all
  items.** The cost is that one bad row blocks 23 good ones. The pre-merge dry-run is meant to make
  that rare (Q5).
- A crash in the middle of a mint is the single-commit case that revision 1 already verified (P5): the
  commit either lands whole or not at all, and a re-run is idempotent.

### 5.3 Replay of an old approval
- The same merge used again for the same batch gives `no_changes` with the same IDs (checked in the
  24-item test).
- A merge record for a different PR gives `ReplayedApproval`. A merge commit that another batch has
  already consumed gives `ReplayedApproval`; that check runs inside the `transaction()` lock. An
  unmerged PR, a non-allowlisted merger, read-only permission, or a GitHub App gives `MissingApproval`
  or `UnauthorizedApprover`. Test: `test_old_or_foreign_approval_cannot_be_replayed_for_another_batch`.
- A merge cannot be "re-done" or edited on GitHub, so A3's edited-token and old-token problems do not
  arise. Trust assumption: the verifier fetches the merge record for PR N from GitHub itself. A forged,
  hand-made record defeats the check. This is the verifier-trust assumption in section 7.

### 5.4 Duplicate submissions
- **Same exhibition twice in one batch:** the second item is checked against the first inside the same
  mutation, giving `LikelyDuplicateRequiresReviewError`, and the whole batch is rejected.
  Test: `test_same_exhibition_twice_in_one_batch_rejects_whole_batch`.
- **Same exhibition in two batches, one after the other:** PR #166 detection on the second batch
  (revision 1's `test_same_payload_resubmitted_under_new_pr_cannot_mint_again` uses the same
  `build_add_mutate` path).
- **Same `source` on two rows:** `DuplicateSourceError`.
  Test: `test_shared_source_across_items_is_rejected_but_derived_per_item_source_works`.
- **Deliberately "not a duplicate":** the item carries `duplicate_review_confirmed: true` inside the
  reviewed batch file, so the merge approves it. The agent writes that flag, so the owner has to notice
  it in the diff. The dry-run report should highlight it (Q7). Revision 1's residual-risk test still
  holds: a wrong confirmation mints a real duplicate.
- **Fuzzy limits:** detection needs exactly matching `dates`, a documented limitation. Only human
  review catches a resubmission whose dates were edited.

### 5.5 Concurrent changes
- **Two batches minting at once with an overlapping item:** the flock lock plus fetch/reset/re-run
  makes the second mint re-evaluate against the first one's landed state. The overlap is detected and
  the **second batch is rejected whole**, so none of its non-overlapping items are minted either.
  Test: `test_concurrent_overlapping_batches_from_stale_clones_second_rejected_whole`.
- **Batches that do not overlap, and edits racing a mint:** these use the same primitives as revision
  1's P3 tests (mint, edit, and mint from three mutually stale clones; threaded flock). The batch
  mutate was not re-run under those exact race tests.
- **Two batch PRs open at the same time:** they add different files, so there is no git conflict. Mint
  order decides which one wins on an overlap.
- **An A0 content PR to `manual_exhibitions.json` merged between batch merge and mint:** the mint's
  retry resets to the new `main` and re-derives the publication rows, so the content change is kept.
  This was **not separately scratch-tested**.

## 6. Changes still needed before any real wiring (none made here)

1. **`editorial_approval` must become immutable** (add it to `_IMMUTABLE_PROVENANCE_FIELDS`). Today an
   edit can overwrite it (`test_editorial_approval_is_NOT_yet_immutable_under_update_record_KNOWN_GAP`).
   The orphan scan should also require `editorial_approval` and an `editorial:` `create_request_id` to
   appear together.
2. **`commit_and_push()` must stage the publication file too.** The stock primitive splits the two
   files (`test_negative_control_stock_commit_and_push_splits_the_two_files`).
3. **A real merge-record client.** Public reads of the PR work without authentication. The
   collaborator-permission endpoint returned `401` without a token, so the check needs a read-scoped
   credential. **No token was created.** Whether to create one is an owner decision (Q2).
4. **The read-only pre-merge dry-run report** (4.5), as a manually run helper. No workflow.
5. Rejection of rebase merges, and a JSON-aware batch loader, which the prototype only sketches.
6. Mechanism 3 (`pending_review` persistence, reattaching an existing ID) is still unbuilt and is not
   provided by this design.

## 7. Trust assumptions, and what this does NOT prove (unchanged in substance from revision 1)

This is **not equivalent to cryptographic signing**, and it does **not** meet Gate B as written
(section 10). It trusts:

- **GitHub as the authority** for who merged, when, which commit, and with what permission.
- **The GitHub account equals the human.** This is the weakest assumption, and in this project it is
  **currently false in practice**. Agents (Claude Code and the relay tooling) push under the owner's
  identity through the local credential helper. All 30 most recent PRs (#135–#169, checked through the
  public API on 2026-12-10) were authored by `taiwan-chodofu`, and PR #166 was authored and merged by
  that same account with 0 reviews. Any process holding that credential can merge a PR through the API,
  and GitHub would report the owner as `merged_by`. `performed_via_github_app` only catches GitHub
  Apps. **A merge proves "the owner account merged this", not "the owner, a human, decided this."**
  Moving from tokens (A3) to merges (A1) does not change this in either direction.
- **The verifier, the mint code, and the host they run on.**
- **Git's commit SHA** (SHA-1 with collision detection) and SHA-256 for the batch digest.
- **The allowlist and permission check at verification time.** Revoking permission after a mint does
  not undo the mint.

It does **not** prove human presence or intent, or that the reviewer read all 24 rows rather than
merging on trust. It also does not prove that the exhibition content is correct.

## 8. Residual risks

1. **Credential misuse:** any holder of the owner credential, human or agent, can merge and therefore
   approve (section 7).
2. **Forged stamp:** `editorial_approval` is plain JSON. Anyone with push access can hand-write it.
   Audit by re-fetching the merge record for `batch_id` and recomputing `batch_sha256`. This is
   possible because every field can be resolved through GitHub, but it is not automatic.
3. **Deleted evidence:** this is weaker than in revision 1, because a merge cannot be deleted the way
   a comment can. The merge commit stays in git history unless history is rewritten.
4. **Rubber-stamping a large batch:** with 24 rows, the chance of a missed duplicate or a wrongly
   confirmed duplicate grows with batch size. A demonstrated residual risk (revision 1 test).
5. **Merged without re-reading after a late push** (5.1). The risk is the same as A0's today.
6. Later ordinary edits are not re-approved by this mechanism, by design. It governs ID *creation*
   only.
7. Until 6.1 lands, an ordinary edit can rewrite the approval stamp.

## 9. Stripped-ID resubmission and backfill

- Replaying the same batch returns the original IDs. Same content in a new batch is blocked by PR #166
  detection unless a human confirms "not a duplicate" in the reviewed file, which can be wrong (8.4).
  Content edited before resubmission may escape detection (5.4).
- Reattaching an existing ID is **not** provided (6.6).
- The 177 currently unidentified manual rows are **out of scope. No backfill.** A batch must contain
  only genuinely new exhibitions. A batch must never be used to mint IDs for existing rows in bulk.
  The verifier should reject an item whose payload exactly matches an existing unidentified row in
  `manual_exhibitions.json` (exact-match detection already does this for registry records; extending
  it to the 177 rows is a design rule that has not been scratch-verified).

## 10. Reconciliation against existing gates (nothing is silently weakened)

**`docs/exhibition-identity-cutover-gates.md`**

| Gate / blocker | Effect of this design |
|---|---|
| 1. Issue IDs once; never reuse dry-run IDs | **Supports.** Per-item exactly-once behaviour is scratch-verified for single submissions (P1) and batches (24-item replay). |
| 1. Retain **independent** backup; verify restore | **Not satisfied.** `.backup` is not independent (section 11). No restore drill was done. |
| 1. Writer exclusivity | **Partial.** Same as revision 1. |
| 2–6 (shadow, staging, URL release, PR #87, user data) | **Untouched.** |
| Blocker: "verified, payload-bound human approval carrying an immutable submission ID" | **Not closed.** Payload binding, immutable per-item IDs, replay and ambiguity rejection, and fail-closed batches were scratch-verified. "**Human**" and "**verified**" hold only at the level of the GitHub account. |
| No backfill of the 177 rows | **Preserved** (section 9). |
| Rollback: never discard issued IDs | **Preserved.** |

**`docs/exhibition-identity-production-acceptance-plan.md`, Gate B: this design does not satisfy Gate
B as written, and this revision does not amend Gate B.** Gate B says "Neither GitHub User actor nor
null app attribution alone proves human action". A1 relies on exactly that attribution (`merged_by`).
Whether to accept that attribution risk is a **separate owner decision that needs its own explicit
GO** (Q1), distinct from this batch-handling revision. Nothing in this branch edits
`docs/exhibition-identity-cutover-gates.md` or the acceptance plan. Gate B's other items are
addressed by the design: payload digest, repository and batch binding, the fixed allowlist, replay
prevention, stale snapshot detection, and revoked authorization checked at verification time. Gates
A, C, D, and E are unchanged. Gate D's new-only pilot of 1–3 exhibitions is still the right first
scope, as a batch of 1–3 items.

**Idempotency proposal 2a/2b:** namespace ✓ (`github_pr:<N>/<key>`), payload-bound ✓, allowlist ✓,
authenticated actor ✓ (account level only), one-to-one mapping to `create_request_id` ✓, replay and
conflict handling ✓, immutable fields ✗ until 6.1, no backfill ✓. "Shown to the reviewer before
approval" ✗ until 6.4. Act-based separation: in A1 the merge is a separate GitHub act from authoring
the PR, but the same credential can perform both (section 7).

## 11. The `.backup` file is NOT an independent or off-host backup (unchanged)

`transaction()`'s `<registry>.backup` is in the same directory and on the same filesystem. It holds
only one generation, is untracked, and is never pushed
(`test_backup_is_local_untracked_single_generation_same_filesystem`). It protects against a failed
mutation or a crash in the current working copy. It does not protect against disk or checkout loss,
runner recycling, loss more than one generation back, a logically wrong mutation, or GitHub-side loss.
The only durable copy today is git history on GitHub. Gate 1's "independent backup" and "restore drill"
remain open.

## 12. Verification evidence (throwaway clones only)

**Revision 1 (unchanged, at `d25adfc`):** 33 tests in a fresh WSL clone (`~/tan_editorial_throwaway`,
Python 3.12.3, real `fcntl`, `origin` removed). Which of them still apply:

| Revision 1 property | Still applies to A1 batches? |
|---|---|
| P1 double-mint prevention (6 tests) | **Yes** for the per-item mechanism (same `create_request_id` path). The batch-level replay is re-checked in the 24-item test. |
| P2 / rejection matrix: token parsing, edited, review `commit_id`, act ordering (14 tests) | **Only for A2/A3.** A1 has no token. Its rejections are covered by the new tests below. |
| P3 concurrency, P4 single commit + negative control, P5 crash recovery | **Yes, same primitives.** The batch mutate is a different function and was not re-run under the crash-injection tests. The single-commit property for batches is checked directly in the 24-item test. |
| `.backup`, immutability gap, stripped-ID residual risk | **Yes**, unchanged. |

**Revision 2 additions:** 8 tests in class `BatchTests`, appended to the same file. They reuse the
existing scratch harness. Each test simulates a batch PR and a squash merge in its own temporary bare
repository. Run in a new disposable WSL clone `~/tan_editorial_batch_throwaway`, checked out at
`d25adfc` with `origin` removed and the revised test file copied in:

```
python3 -m unittest tests.test_exhibition_identity_editorial_approval_verification.BatchTests -v
Ran 8 tests in 5.244s
OK
python3 -m unittest tests.test_exhibition_identity_editorial_approval_verification
Ran 41 tests in 32.750s        (33 revision-1 + 8 batch)
OK
python3 -m unittest discover -s tests -t . -p "test_exhibition_identity_*.py"
Ran 225 tests in 37.596s       (184 pre-existing + 41)
OK
```

| New test | Case |
|---|---|
| `test_24_item_batch_mints_all_in_one_commit_with_distinct_per_item_ids` | 24 distinct IDs and request IDs, one commit touching exactly both files, the same digest and merge on every record, the "approved == published" invariant at every remote commit, replay gives `no_changes` |
| `test_partial_failure_rejects_whole_batch_then_corrected_batch_mints` | 5.2 |
| `test_shared_source_across_items_is_rejected_but_derived_per_item_source_works` | 4.4 / 5.4 |
| `test_same_exhibition_twice_in_one_batch_rejects_whole_batch` | 5.4 |
| `test_row_changed_on_main_after_merge_is_stale_and_mint_is_refused` | 5.1 |
| `test_altered_or_extended_batch_after_mint_is_batch_conflict` | 5.1 |
| `test_old_or_foreign_approval_cannot_be_replayed_for_another_batch` | 5.3 (also not merged, stranger, read-only, GitHub App) |
| `test_concurrent_overlapping_batches_from_stale_clones_second_rejected_whole` | 5.5 |

**Sabotage check** (throwaway only, script not committed). Each change made the batch suite fail:

- Removing the stale-blob check broke the stale test.
- Removing the consumed-merge replay check broke the replay test.
- Deriving one shared source for all items broke 7 tests.
- Removing `BatchConflict` broke the conflict test.
- Turning the mutate into "skip failing rows" (partial mint) broke 4 tests.

The real `exhibition_identity_registry.json` and `manual_exhibitions.json` were byte-identical before
and after every test (`tearDown` guard), and `git diff` in the throwaway clone showed only the test
file.

**Not verified:** real GitHub API behaviour (merge records are injected dicts in the API's shape),
merge-commit and rebase merges (only squash was simulated), the dry-run report, the 177-row exclusion
rule, and an A0 content PR racing a mint.

## 13. Open decisions for the owner (consolidated; replaces revision 1's five questions)

1. **(Revision 1 Q1, a separate GO.)** Is "the owner GitHub account merged it" acceptable as "verified
   human approval" for Gate B, given that agents push with the same credential? Accepting it requires
   an explicit, recorded amendment of Gate B under its **own** owner GO. This revision does not make
   or propose that amendment. If the answer is no, nothing here unblocks ID creation until Q2 is
   resolved.
2. **(Revision 1 Q2.)** Separate the agent credential from the approving credential? Options listed in
   revision 1, none chosen and none created: (a) a separate restricted credential for agents; (b) PRs
   authored by another account so that real `APPROVED` reviews become possible; (c) keep one account
   and accept risk 8.1. Q2 also covers the read-scoped credential needed for the permission check (6.3).
3. **(New.)** A1 (merge = approval) or A2 (an explicit pre-merge review keyword, in addition to the
   merge)?
4. **(New.)** Where batch rows are authored: in a separate batch file (A1, tested), or, keeping today's
   habit, directly in `manual_exhibitions.json`, with the batch defined as the rows the merge added
   without an `exhibition_id` (not tested). The second option means those rows go live without IDs
   between merge and mint, and it needs a JSON-aware diff of rows.
5. **(New.)** Is all-or-nothing acceptable for partial failure (5.2)?
6. **(New.)** Sources inside a batch: is the derived per-item `manual_review` source acceptable, or
   should a later lifecycle change let one real `source` (one Messenger issue) cover several rows?
7. **(New.)** Is a `duplicate_review_confirmed: true` flag inside the reviewed batch file an acceptable
   form of the "explicit human choice" (idempotency 2b.3)?
8. **(Revision 1 Q3, narrowed.)** Merges are harder to erase than comments. Should the merge record
   still be copied into the mint commit message as an archive?
9. **(Revision 1 Q4.)** Is a manually run, read-only dry-run helper, with its output pasted into the PR
   body, acceptable as "shown before approval"? (No workflow is proposed.)
10. **(Revision 1 Q5, extended.)** Should the section 6 items be the next scratch-only increment
    (immutable `editorial_approval`, two-path commit, batch loader and dry-run), separately from any
    production wiring?
11. **(New.)** Should the verifier allow only squash merges and merge commits, rejecting rebase merges?
    (This is a verifier rule. No repository setting is proposed.)

## 14. Confirmation of scope

This branch changes only this document and the scratch-only test file. Not touched: `WRITER_RETIRED`
(still `True`), the real registry and manual data, any workflow,
`docs/exhibition-identity-cutover-gates.md`, the acceptance plan, `docs/ai-handoff/outbox.md`, the #157
and #159 branches, user storage, routes, accounts, tokens, and repository permissions. Nothing was
merged and no PR was opened.
