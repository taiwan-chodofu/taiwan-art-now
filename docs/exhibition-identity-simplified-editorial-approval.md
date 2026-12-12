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

**Revision 3 (2026-12-10), final bounded gap check.** Section 15 checks the design against the real
daily writer on `main` (`.github/workflows/archive-expired.yml` → `archive_expired.py`), duplicate
detection against unidentified and archived rows, the two properties "immutable approval" and
"exact two-file staging", and backup options. It found three gaps in the revision 2 prototype, adds 8
scratch tests, gives the 1–3-exhibition pilot shape, and **supersedes section 13 with the consolidated
open-decisions list in 15.8**. Sections 1–14 are otherwise unchanged.

**Owner decisions on 15.8 items 3–13 (2026-12-10).** Recorded verbatim, with how firm each one is,
in **section 15.12**, plus one more scratch-only increment (7 tests) for items 4, 10 and 12. Items 5 and
8 stay conditional and unresolved. Items 14, 15 and the 6.3 permission-check token question are not
addressed.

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

## 15. Final bounded gap check (revision 3)

Written against `main` at `4532650` (itself an `Auto-archive expired exhibitions` commit by
`github-actions[bot]`, which shows the job is live). Scope: the existing A1 design only. No new
framework, no production code, and no change to sections 1–14 beyond the pointer at the top.

### 15.1 The real daily writer (read from `main`, not assumed)

`.github/workflows/archive-expired.yml` runs daily at `0 17 * * *` UTC (01:00 Taiwan) and on
`workflow_dispatch`. It runs `python archive_expired.py || true`, then `python validate_exhibitions.py
|| true`, then `git add manual_exhibitions.json archive.json validation_log.txt` and, if anything is
staged, commits as `github-actions[bot]` and runs a plain `git push`, with **no fetch and no retry**.

`archive_expired.py` `run()`:
- reads `manual_exhibitions.json` as `{"generated", "exhibitions": [...]}` and `archive.json` as `{"exhibitions": [...]}`;
- for every row whose end date (second date in `dates`) is before today in Taiwan: re-fetches `link`
  to look for a possible extension. If it finds one, the row stays; a failed fetch or a missing link
  returns `None`, and the row is archived;
- **moves the row dict as-is**, so `exhibition_id` and any other field go with it, sets `status = "ended"`, and appends it to
  `archive.json`. The exception: if the row is already archived it is only dropped from manual. "Already archived"
  means **identity match if the row has an `exhibition_id`**, otherwise a `(museum, title, dates)` match;
- rewrites both files with `json.dump(..., ensure_ascii=False, indent=2)`. That is byte-identical to how
  `main`'s `manual_exhibitions.json` is serialized today (checked);
- never reads or writes the registry.

So it is a second writer of `manual_exhibitions.json`, independent of any mint. Today on `main`
there are 192 manual rows and 468 archive rows, **none with an `exhibition_id`**, and a 155-record
registry. 60 manual rows and 445 archive rows match no registry record by `(museum, title, dates)`.

### 15.2 How it was simulated (throwaway only)

A fresh WSL clone `~/tan_editorial_final_throwaway` was checked out at `8689ec6` with `origin`
removed, and the revised test file was copied in. Each new test (class `FinalGapCheckTests`) builds a
temporary bare remote seeded in the **real** file formats (manual dict with `generated`, archive
dict, registry). It copies the **unmodified** `archive_expired.py` into a scratch clone, runs it as a
subprocess, then runs the workflow's own `git add` / `commit` / plain `git push`. The YAML is
not copied or executed, and `validate_exhibitions.py` is not run. Seed rows have no `link`, so the
network recheck returns early. Races are injected right after the mint's local commit and right
before its first `git push`. The new mint wrapper `mint_final()` reuses revision 2's
`verify_batch_merge()`, `build_batch_mint_mutate()`, `stage_manual_too()` and the stock
`attempt_with_retry()` unchanged. The only change to revision 2 code is an optional `project=` hook
whose default keeps the old behaviour, so all 41 earlier tests are unaffected.

### 15.3 Race results (scenarios from the request)

| # | Scenario | Result | Test |
|---|---|---|---|
| 1a | Archive job lands on `main` between the mint's commit and push | Mint push rejected → `attempt_with_retry()` fetch + `reset --hard @{u}` → mutate re-run on the archive commit (asserted: attempt-2 base == archive commit; final tip's parent == archive commit) → pushed. The archive result is kept (`archive.json` at tip byte-equal to the archive commit's). Nothing is overwritten | `test_archive_job_lands_between_mint_commit_and_push_retry_rebases_on_it_and_loses_nothing` |
| 1b | Mint lands while the archive job is mid-run | The job's plain `git push` is **rejected** (the run goes red). It cannot clobber the mint. The next run archives normally and keeps the minted rows. Cost: one day's archiving is delayed, no data loss | `test_mint_lands_while_archive_job_is_running_archive_push_is_rejected_and_next_run_catches_up` |
| 1c | An A0 content edit lands between commit and push | Preserved after the retry (this closes revision 2's "not separately scratch-tested" item in 5.5) | `test_manual_edit_lands_between_mint_commit_and_push_is_preserved` |
| 1d | The pending batch file is **retired (deleted) on `main`** between commit and push | **GAP 1.** Revision 2 checks the approved blob **once**, before `attempt_with_retry()`. The retry re-runs only the mutate, so the retired batch **still minted** (negative control). Fix (prototype): re-check `HEAD:<batch path>` == approved blob **inside the mutate**, so on every attempt and against the exact base it writes on. Result: `StaleApproval`, no mint commit, remote registry unchanged | `test_batch_retired_on_main_during_retry_GAP_without_per_attempt_blob_revalidation` |
| 2 | A minted exhibition that the job then ends | It moves to `archive.json` **with its `exhibition_id`** and `status: ended`. The registry is byte-identical across the archive commit, so `editorial_approval` is untouched. | `test_minted_row_archived_by_real_job_keeps_its_id_and_is_not_republished` |
| 2' | …followed by another batch mint | **GAP 2.** Revision 2's projection ("append every approved record not present in manual") ignores `archive.json`, so it **re-published the ended exhibition as current** (negative control). The next nightly run drops it again by identity, without a duplicate archive row, so the damage lasts until 01:00. Fix (prototype): the projection treats IDs in `archive.json` as present | same test |
| 3 | Archive continuity | For every mint commit: `git diff <c>^ <c> -- archive.json` is empty. The pre-existing archive row is unchanged in every scenario | all tests via `assert_mint_commits_two_files_archive_untouched_pure_append` |
| 4 | Unrelated rows | For every mint commit, every pre-existing manual row is unchanged by value and position, only ID-bearing rows are appended, and the only removed diff line is at most the old last row's `    }` (which gains a comma). This needs the projection to use the archive job's serializer. Revision 2's toy wrote a sorted, unindented list. Real wiring must keep the `{"generated", "exhibitions"}` dict. By code reading, a list would make `archive_expired.py` raise a `TypeError` on `manual["exhibitions"]`, which the workflow's `|| true` would silently swallow every night. That case was not executed | all tests |

### 15.4 Retry revalidation (request item 3)

`attempt_with_retry()` re-runs **only the mutate** after `fetch` + `reset --hard @{u}`. Everything
inside the mutate is therefore revalidated against the latest base on every attempt:
`build_add_mutate` duplicate and source checks against the current registry, `BatchConflict`, the
consumed-merge replay check, and the projection. Revision 2's **approval** checks
(`verify_batch_merge`: merged, allowlist, blob unchanged on `main`) sit **outside** that loop, which
is GAP 1. Rule for real wiring: every check that depends on repository content (the batch blob and
the duplicate guard below) runs inside the mutate. The GitHub merge-record facts (`merged`,
`merged_by`, `merge_commit_sha`) cannot change after a merge, so checking them once is enough.
Permission revocation in the seconds between attempts is accepted (section 7). No failure mode
silently overwrites data: a stale base becomes a rejected push, then a full re-run. A failed
revalidation raises inside the transaction, and the reset leaves the clone at the remote state.

### 15.5 Duplicate detection vs. unidentified and archived rows (request item 4)

**GAP 3.** `build_add_mutate` compares only against **registry** records. A batch item identical to
an active manual row without an ID (60 such rows today) or an archived row (445) is invisible to it.
In the negative control it minted, and a **second publication row** for the same exhibition landed
(`test_unregistered_manual_or_archived_duplicate_GAP_without_guard`). Section 9's "reject an exact
match against an unidentified row" rule was unverified until now, and is now shown to be required.

Prototype fix `guard_against_unregistered_rows()`: it reuses PR #166's own
`_detect_likely_duplicate()` over all manual and archive rows that lack `exhibition_id`, and runs
inside the mutate (so it is re-checked on retry):
- **exact** `(museum, title, dates)` match → `UnregisteredDuplicateRefused`, **not overridable even
  with `duplicate_review_confirmed: true`**, because minting it would be a backfill;
- **fuzzy** match (same museum and dates, title similarity ≥ 0.8) → `LikelyDuplicateRequiresReviewError`
  unless the reviewed batch file itself sets `duplicate_review_confirmed: true` for that item. That is an explicit reviewed choice,
  never an automatic one.

`test_unregistered_duplicate_guard_fails_closed_exact_and_fuzzy_on_manual_and_archive` covers exact
active, exact archived, exact archived *with* confirmation, fuzzy active inside a 2-item batch (whole batch
rejected), fuzzy archived, and the one allowed path (fuzzy + confirmation). All rejections have no mint
commit and an unchanged remote registry.
`test_duplicate_guard_is_revalidated_on_retry_against_a_row_published_mid_race`: an A0 PR publishes
the same exhibition without an ID between commit and push → the retry refuses it. No minting or
backfill touched real data. Same documented limit as 5.4: a different `dates` string defeats both
matchers.

### 15.6 The two properties (request item 5)

**Immutable editorial approval.** It holds for the *mint path*: a recorded approval cannot be reused for another
batch (`ReplayedApproval`), extended or altered (`BatchConflict` / `IdempotencyConflictError`), or
honoured after the batch file changed or was retired (`StaleApproval`, now also mid-retry). A replay
gives `no_changes` with the original IDs. The archive job never touches the registry (asserted byte-equal),
and publication or archive rows do not carry `editorial_approval`. It does **not** hold for the
*edit path*: `test_editorial_approval_is_NOT_yet_immutable_under_update_record_KNOWN_GAP` still
passes, so an ordinary edit can overwrite the stamp. That stays change 6.1. Separately, anyone with push
access can hand-edit the registry JSON (risk 8.2). Audit is possible by re-deriving from GitHub. It is not
prevented.

**Exact two-file staging.** It holds with the prototype's second-path staging. Every mint commit in all 8
new tests touches exactly `manual_exhibitions.json` + `registry.json`, never `archive.json`, including
after a retry on top of an archive commit. `test_mint_commit_contains_registry_and_manual_together`
passes. The negative control `test_negative_control_stock_commit_and_push_splits_the_two_files` still shows
that the **stock** `commit_and_push()` splits the two files, so change 6.2 is still required. Note: the archive job
commits manual + archive without the registry, which is correct because it never changes identity data.
Mint commits use the same `github-actions[bot]` committer name as the archive job (stock
`commit_and_push()`), so audit should key on the commit message, not the author.

### 15.7 Backup and restore with what exists today (request item 6; nothing built or transferred)

| Resource | What it really gives | What it does not |
|---|---|---|
| `<registry>.backup` (`transaction()`) | Previous generation of the registry, in the same directory, for a failed or crashed local mutation | Independence (same filesystem, untracked, never pushed, one generation). It does not cover manual or archive (section 11) |
| Git history on GitHub | The only durable copy. Every mint, archive run, and edit is a commit, so restore = check out or revert to a known commit. An issued ID can be recovered from any later commit (`test_working_clone_total_loss_recovers_every_id_from_remote`). The archive job's daily commits are themselves a history of `manual`/`archive` | Independence from GitHub (account loss or compromise, force-push, repository deletion). A force-push to `main` could erase IDs everywhere at once |
| Local clones and worktrees on the owner's PC | Incidental copies of history as of their last fetch | Independence: one disk, not scheduled, staleness unknown. Not a backup by policy |

Real independent backup would need, at minimum, a periodic copy of the repository (for example
`git bundle` or `clone --mirror`) to storage that a GitHub-credential holder cannot delete, kept for
more than one generation, plus one recorded restore drill. Protecting `main` against force-pushes is a
repository setting. **None of this is proposed as built.** These are owner decisions (15.8 c).
Gate 1's "independent backup / restore drill" stays open.

### 15.8 Consolidated open decisions (supersedes section 13; nothing decided here)

**(a) Gate B / shared credential**
1. *(was Q1)* Accept "the owner account merged it" as verified human approval, given that agents push
   and can merge with the same credential? This needs an explicit Gate B amendment under its **own** GO.
   **Gate B is not amended here.** If the answer is no, no ID creation is unblocked.
   **RESOLVED 2026-12-10 (owner, directly in a live session): accepted.** The owner's words: "GOでよいです。承認"
   ("GO is fine. Approved."). The amendment is recorded, scoped to this mechanism only, under "Gate B amendment"
   in `docs/exhibition-identity-production-acceptance-plan.md` on branch
   `docs/exhibition-identity-gate-b-owner-merge-decision` (commit `36f70b12e034e11add90dbd62b51e594666a59df`;
   not merged to `main`). It does not resume or satisfy #157/#159.
2. *(was Q2)* Separate the agent credential from the approving one (restricted agent credential,
   PRs from another account, or accept risk 8.1)? Includes the read-scoped credential for the
   permission check (6.3). No token was created.
   **RESOLVED 2026-12-10 (owner, directly): no separation.** The owner's words: "わけなくてよい" ("no need to separate
   them"). The single shared account is kept and risk 8.1 is accepted. No new account, bot account or token was created
   and no permissions were changed. Recorded in the same Gate B amendment (branch and commit above).

**(b) Exact-reviewed-head binding mechanics**

*The owner answered items 3–13 on 2026-12-10. The answers and their firmness are in **15.12**. Some
of them are conditional, and item 4's rebase part and items 5 and 8 remain open there. The questions
below are kept unchanged as asked. A second round (items 5, 8, 14, 15 and the 6.3 token question) is
recorded in **15.14**.*

3. *(was Q3)* A1 (merge = approval) or A2 (an additional pre-merge review keyword bound to the reviewed `commit_id`, which
   closes the "late push before merge" residual in 5.1)?
4. *(was Q11)* The verifier accepts squash and merge-commit merges only, and rejects rebase merges?
5. *(was Q4)* Batch rows in a separate pending file (tested) or directly in `manual_exhibitions.json` (untested;
   the rows go live without IDs, and 15.5's guard would then see the batch's own rows as unidentified
   duplicates, so that option needs a different exclusion rule)?
6. *(was Q5)* All-or-nothing per batch?
7. *(was Q6)* Derived per-item `manual_review` source, or a later lifecycle change for one shared real source?
8. *(was Q7, extended)* Is a `duplicate_review_confirmed: true` inside the reviewed file acceptable for
   **fuzzy** matches, and is "exact match against an unidentified/archived row is never overridable"
   (15.5) the right rule?
9. *(was Q9)* Is a manual read-only dry-run with its output pasted into the PR acceptable as "shown before
   approval"? It should now also show 15.5's guard labels.
10. *(was Q8)* Copy the merge record into the mint commit message?
11. *(new)* Accept the three revision 3 rules as design requirements for any real wiring: per-attempt
    blob revalidation inside the mutate (GAP 1), archive-aware real-format projection with the archive job's
    serializer (GAP 2 and 15.3 #4), and the unregistered-row guard (GAP 3)?
12. *(new)* Run the mint only outside the archive window (avoid roughly 00:45–01:30 Taiwan), or rely on the
    tested retry? The retry is sufficient for the mint. The cost of a collision is a red archive run that is
    delayed one day.
13. *(was Q10)* Should the section 6 items plus 11 be the next scratch-only increment, separate from production?

**(c) Backup / durability**
14. *(new, was implicit in Gate 1)* Is git history on GitHub accepted as the only durable copy for a
    1–3-item pilot, or is an independent copy plus restore drill (15.7) required first?
15. *(new)* Protect `main` against force-pushes and deletion (a repository setting, not changed here)?

### 15.9 Smallest real pilot (recommendation only; not run, nothing real touched)

Only after (a)1 or (a)2 and the 6.1/6.2 + 15.8 #11 changes are approved and built under their own
Tier-2 GO:

1. One batch PR adds `submissions/pending/<file>.json` with **1 item** (at most 3). The exhibition must be
   **genuinely new**, still running well past the next 01:00 archive run, and absent from `manual`, `archive`, and the
   registry. The dry-run output (digest, keys, duplicate and guard labels, all "none") goes in the PR
   body. The owner reviews the diff and squash-merges it. That merge is the only approval act.
2. Mint by hand once, from a fresh clone, outside the archive window. Expected result: one commit touching exactly
   `registry.json` + `manual_exhibitions.json`, with an empty `archive.json` diff and one appended row.
3. Check right after: replay gives `no_changes`. Re-derive `batch_sha256` and the merge record from GitHub and compare
   them with the stamp. All other manual and archive rows are unchanged (`git diff` shows only the append).
4. Check after the next nightly archive run: it succeeds, and the row and its ID are untouched. When the
   exhibition later ends, check that the row moves to `archive.json` with the same ID and is never re-published.
5. Abort criteria: any refusal or unexpected diff stops the pilot. Never discard an issued ID (rollback rule).
   Restore is from git history only (15.7).

### 15.10 Verification evidence for this revision

In `~/tan_editorial_final_throwaway` (Python 3.12.3, real `fcntl`, `origin` removed):

```
python3 -m unittest tests.test_exhibition_identity_editorial_approval_verification.FinalGapCheckTests -v
Ran 8 tests in 9.498s
OK
python3 -m unittest tests.test_exhibition_identity_editorial_approval_verification
Ran 49 tests in 31.949s        (33 revision-1 + 8 batch + 8 final gap check)
OK
python3 -m unittest discover -s tests -t . -p "test_exhibition_identity_*.py"
Ran 233 tests in 40.833s       (184 pre-existing + 49)
OK
```

Sabotage check (throwaway only, not committed). Each change made `FinalGapCheckTests` fail:
- disabling per-attempt blob revalidation → 1 failure;
- disabling the unregistered-row guard → 2 failures;
- archive-blind projection → 1 failure;
- making exact matches overridable → 1 failure;
- letting the mint also rewrite and stage `archive.json` → 3 failures and 1 error.

Real `exhibition_identity_registry.json`, `manual_exhibitions.json`, and `archive.json`: `sha256sum -c`
was OK before and after, and `tearDown` guards the registry and manual. **Not verified:** real GitHub API
responses, the real Actions runner (only the script and the workflow's git commands were run), the
`validate_exhibitions.py` step, a network recheck that finds an extension, and a mint whose item ends
before the next archive run.

### 15.11 Scope

This revision changes only this document and the scratch test file. Unchanged: `WRITER_RETIRED`
(`True`), the real registry, manual and archive data, all `.github/workflows/*.yml` (read only),
`archive_expired.py`, `docs/exhibition-identity-cutover-gates.md` (Gate B not amended), the acceptance
plan, `docs/ai-handoff/outbox.md`, and the #157/#159 branches. Nothing was merged, no PR was opened, no
pilot was run, and no backup was made. This is intended as the last gap check in this line of work.
It is ready for independent review.

### 15.12 Owner decisions on items 3–13 (recorded 2026-12-10)

The owner answered 15.8 items 3–13 directly, in a live session. Each answer below is quoted exactly
and then labelled with how firm it is:

- **firm**: decided;
- **firm-with-caveat**: decided, but with a stated limit;
- **conditional**: accepted only if a stated condition is met; the condition is not yet shown to hold;
- **operational**: guidance for the person running the command; the verifier cannot enforce it.

A conditional answer is **not** treated as an unconditional yes anywhere in this document.

| # | Question (short) | Owner's words (verbatim) | Firmness | What it means here |
|---|---|---|---|---|
| 3 | A1 or A2 | 「PRをmergeした瞬間が承認」 | **firm** | **A1.** The merge event itself is the approval. No extra pre-merge keyword (A2). The "late push before merge" residual in 5.1 stays accepted, with GitHub's "changes since your last review" view as the mitigation. |
| 4 | Allowed merge methods | 「squashとmerge commitのみ許可で一旦はよいかな。rebase mergeはどうしようかね。」 | **firm-with-caveat** for squash and merge commit ("for now", 一旦). **Open** for rebase merge: the owner was thinking aloud and did not decide | Squash and merge-commit merges are accepted for now. **Rebase merges are rejected (fail closed). This is implemented as a practical default and is the agent's recommendation, pending the owner's explicit confirmation. It is not a final decision like item 3.** The reason for the recommendation: it matches the design's "fail closed on ambiguous cases" rule. A rebase merge's first-parent diff shows only the last commit, so it can hide part of what was reviewed (shown in `test_rebase_merge_is_rejected_fail_closed`). Revisit if a real need for rebase merges appears. |
| 5 | Pending file or direct write to `manual_exhibitions.json` | 「事前の自動チェックのクオリティが高ければ直接書いてもよい気がする」 | **conditional** (a soft lean, "気がする") | Direct write is acceptable **only if** the automated pre-check is shown to be high quality. Nothing has shown that yet: the dry-run report (6.4) is not built, and 15.5's guard would need a different exclusion rule for the batch's own rows. **Item 5 is therefore not resolved.** The separate pending file stays the default in the scratch work. Moving to direct write first needs evidence of pre-check quality, then a confirmation from the owner. |
| 6 | All-or-nothing | 「失敗したのを直してから全パッチするのが矛盾が生じなくて安全かな」 | **firm** | Confirms all-or-nothing. Fix the failing item, then re-submit the **whole** batch as a new reviewed PR (5.2). No partial success. This is already the behaviour of the rev2/rev3 prototype. It was not rebuilt (see 15.13). |
| 7 | Derived per-item source | 「OKです」 | **firm** | The derived `{"kind": "manual_review", "reference": "github_pr:<N>/<key>"}` per-item source (4.4) is accepted. |
| 8 | `duplicate_review_confirmed` for fuzzy matches | 「何が異なるのかを明示できるかによって判断」 | **conditional** (depends on a capability that does not exist yet) | Accepted **in principle**, only if the dry-run/review surface clearly shows **what differs** between a new item and its near-duplicate before a reviewer can set `duplicate_review_confirmed: true`. **Remaining gap:** no existing scratch test or design element guarantees that diff display. `guard_against_unregistered_rows()` and `_detect_likely_duplicate()` only return a label (`fuzzy_match_candidate`), not a field-by-field difference, and the dry-run report is not built. **Item 8 is therefore not resolved.** The rule "an exact match against an unidentified or archived row is never overridable" (15.5) was not separately questioned and stays as designed. |
| 9 | Dry-run pasted into the PR as pre-approval evidence | 「みとめる」 | **firm** | A manually run, read-only dry-run whose output is pasted into the PR body before merge counts as evidence that the reviewer saw it. The helper itself is still unbuilt (6.4). |
| 10 | Copy the merge record into the mint commit message | 「デメリットがとくにないならやったほうがよいのでは」 | **firm** (the stated condition, "if there is no particular downside", holds: it only adds metadata to a commit message, and the subject line that audit keys on is unchanged) | Implemented in scratch: `mint_commit_message()` adds PR number, `merge_commit_sha`, `merged_by`, `merged_at`, merge method and `batch_sha256` to the commit body. |
| 11 | GAP1–3 fixes required before implementation | 「認める」 | **firm** | Per-attempt blob revalidation (GAP 1), the archive-aware real-format projection (GAP 2 / 15.3 #4) and the unregistered-row guard (GAP 3) are now **required** for any real wiring, not optional. |
| 12 | Avoid the archive window when minting | 「避ける」 | **firm** as a decision. **operational**: it cannot be enforced | Run batch mints outside about 00:45–01:30 Taiwan (about 16:45–17:30 UTC; the job runs at `0 17 * * *` UTC). The verifier cannot control when a person runs a command. The scratch tooling therefore only **warns** (`ArchiveWindowWarning`) and **never blocks**. The tested retry (15.3) remains the safety net if the warning is ignored. |
| 13 | Proceed with the next scratch-only increment | 「進めてよい」 | **firm**, limited to scratch work | This authorizes the scratch-only increment in 15.13 and nothing more: no production implementation, no real mint, no wiring. |

**Not addressed by this owner message, left exactly as they were:** item 14 (git history as the only
durable copy for a pilot), item 15 (protecting `main` against force-push and deletion), and the
section 6.3 sub-question of whether to create a read-scoped token for the collaborator-permission
check. Items 1–2 were already resolved (15.8 a).

**Still open after this round:** item 4's rebase part (practical default in place, owner confirmation
pending), item 5 (conditional on proven pre-check quality), item 8 (conditional on a diff display that
does not exist yet), items 14 and 15, and the 6.3 token question.

### 15.13 Scratch-only increment for items 4, 6, 10, 12 (throwaway only)

The new class `OwnerDecisionTests` adds 7 tests. It reuses `mint_final()`, `verify_batch_merge()`, the
real-format seed and the FinalGapCheck assertion helpers. The only change to existing code is an
optional `message=` argument on `mint_final()`. Its default keeps the old message, so all 49 earlier
tests are unaffected. The new wrapper `mint_owner()` runs `verify_batch_merge()`, then
`classify_merge_method()`, then `mint_final()` with the extended message. It calls
`archive_window_warning()` first.

**Item 4, merge method.** Merge records now also carry the PR head SHA (GitHub's `head.sha`) and
`merged_at`. `classify_merge_method()` uses only git plus that SHA:

- 2 parents means a merge commit, and the second parent must be the PR head;
- 1 parent means a squash, but only if the merge commit's first-parent diff equals the PR's whole diff
  (`(status, path, blob)` from merge-base to head);
- otherwise it is a rebase merge, and the result is `RebaseMergeRejected` (a subclass of
  `AmbiguousApproval`), with zero identity action;
- a missing head SHA or a wrong second parent also fails closed.

**Documented limitation:** a *single-commit* PR merged by rebase is structurally identical to a squash
merge. It is classified as squash. Its first-parent diff is the whole PR, so the binding still holds.
A *multi-commit* rebase merge, the case that can hide reviewed content, is rejected.

| Test | Shows |
|---|---|
| `test_squash_and_merge_commit_are_accepted_and_mint` | Positive: a 2-commit PR merged by squash, and one merged by merge commit, both classify correctly and mint. Exact two-file staging and the real invariant hold. Section 4.3's "only squash was scratch-tested" is now also covered for merge commits |
| `test_rebase_merge_is_rejected_fail_closed` | Negative: a 2-commit PR adding two batch files, rebase-merged. **Negative control:** the rev2/rev3 checks alone (`verify_batch_merge`) accept it, because the first-parent diff shows only the second file. With the new check: `RebaseMergeRejected`, no mint commit, remote registry unchanged |
| `test_merge_record_must_name_the_pr_head` | A missing head SHA, or a merge commit whose second parent is not the head, fails closed |
| `test_single_commit_rebase_is_indistinguishable_from_squash_LIMITATION` | Records the limitation above |
| `test_mint_commit_message_copies_the_merge_record` | Item 10: the commit subject is unchanged, and the body has `pr`, `merge_commit_sha`, `merged_by`, `merged_at`, `merge_method` and `batch_sha256`. A replay adds no commit. A missing `merged_at` fails closed |
| `test_archive_window_warning_boundaries` | Item 12: warns at 16:45, 17:00 and 17:29 UTC. No warning at 16:44, 17:30 or 03:00 |
| `test_mint_inside_archive_window_warns_but_is_not_blocked` | Item 12: a mint at 16:50 UTC raises `ArchiveWindowWarning` **and still pushes** |

**Item 6, all-or-nothing: already covered, not rebuilt.** The existing tests still pass:
`BatchTests.test_partial_failure_rejects_whole_batch_then_corrected_batch_mints` (1 bad row of 5 →
whole batch rejected → the corrected batch mints),
`test_same_exhibition_twice_in_one_batch_rejects_whole_batch`,
`test_concurrent_overlapping_batches_from_stale_clones_second_rejected_whole`, and
`FinalGapCheckTests.test_unregistered_duplicate_guard_fails_closed_exact_and_fuzzy_on_manual_and_archive`
(case PR 103: a 2-item batch with one fuzzy item → whole batch rejected). `mint_owner()` only wraps
`mint_final()`, so the same single-mutation behaviour applies.

**Items 5 and 8 were deliberately not implemented** (15.12). The pending-file layout is unchanged,
and no diff display was added.

Evidence, in a fresh WSL clone `~/tan_editorial_owner_throwaway` (Python 3.12.3, real `fcntl`). It was
checked out at `e88c344` with `origin` removed, and the revised test file was copied in:

```
python3 -m unittest tests.test_exhibition_identity_editorial_approval_verification.OwnerDecisionTests -v
Ran 7 tests in 2.407s
OK
python3 -m unittest tests.test_exhibition_identity_editorial_approval_verification
Ran 56 tests in 13.674s        (33 revision-1 + 8 batch + 8 final gap check + 7 owner decisions)
OK
python3 -m unittest discover -s tests -t . -p "test_exhibition_identity_*.py"
Ran 240 tests in 17.623s       (184 pre-existing + 56)
OK
```

Sabotage check (throwaway only, not committed). Each change made `OwnerDecisionTests` fail, and the
file was restored byte-identical afterwards (`cmp`):

- rebase rejection disabled → 1 failure;
- merge record dropped from the message → 2 failures;
- the window warning turned into a blocking exception → 2 errors;
- the second-parent head check disabled → 1 failure.

`sha256sum -c` for the real `exhibition_identity_registry.json`, `manual_exhibitions.json` and
`archive.json` was OK before and after every run. **Not verified:** real GitHub API responses (records
are injected dicts; GitHub's own rebase merge was simulated with `git rebase --force-rebase` and a
fast-forward), and the real `head.sha` and `merged_at` fields.

Scope is unchanged from 15.11. Only this document and the scratch test file changed. Unchanged:
`WRITER_RETIRED` (`True`), the real registry, manual and archive data, all workflows,
`docs/ai-handoff/outbox.md`, and the #157 and #159 branches. Nothing was merged and no PR was opened.
Ready for independent review.

### 15.14 Owner decisions on items 5, 8, 14, 15 and 6.3 (recorded 2026-12-10)

The owner answered the remaining open items directly, in a live session, by choosing one option per
question. Each option text is quoted exactly. Status labels follow 15.12.

| # | Question (short) | Owner's choice (verbatim option text) | Status |
|---|---|---|---|
| 5 | Pending file or direct write to `manual_exhibitions.json` | 「承認待ち用の別ファイルに一時置く（推奨）」 | **RESOLVED, firm.** This confirms the design's existing default (4.1, `submissions/pending/`). The conditional "direct write" lean in 15.12 is superseded. No code changed. |
| 8 | Fuzzy-duplicate handling (`duplicate_review_confirmed`) | 「差分表示を実装してから最終決定（推奨）」 | **Decision recorded; condition now built in scratch; final rule still pending the owner.** The owner made the final decision depend on a diff display existing first. That display now exists as a scratch prototype (below). The fuzzy-match-with-confirm-flag rule is **not yet finalized**. That needs the owner to look at this display and confirm. The rule "an exact match against an unidentified or archived row is never overridable" (15.5) is unchanged. |
| 14 | Git history on GitHub as the only durable copy | 「認める（パイロット規模なので十分）」 | **RESOLVED, firm-with-caveat.** Accepted **only for the 1–3-exhibition pilot (15.9)**. This is **not** a general backup policy. Before any larger scale, an independent copy plus a restore drill (15.7) is required again. Gate 1's "independent backup / restore drill" stays open beyond the pilot. |
| 15 | Protect `main` against force-push and deletion | (owner decided to enable it) | **Owner-decided, PENDING MANUAL EXECUTION BY THE OWNER. Not done (at the time this row was written).** The owner wants branch protection on `main` that blocks force-pushes and deletion. This needs repository admin rights through GitHub Settings → Branches (or an authenticated API call). No agent session in this environment has that access, and executing it is **explicitly out of scope for any agent here**. No write API call was attempted. **Read-only check (unauthenticated, 2026-12-10):** `GET /repos/taiwan-chodofu/taiwan-art-now/branches/main` returns `"protected": false` and `protection.enabled: false`. After the owner enables it, the same public call can confirm `"protected": true`. (`GET .../branches/main/protection`, which shows the detailed rules, returns `401` without auth.) *(2026-12-12 follow-up, superseding the "Not done" status above: the owner has since performed this manual action. A fresh unauthenticated check on 2026-12-12 now returns `"protected": true`. See §20 for the full re-confirmation. The text above is kept as it was written at the time.)* |
| 6.3 | Permission check: read-scoped token or not | 「認証なしの公開 APIで代替（推奨）」 | **RESOLVED, with a narrower guarantee than the token check.** No token is created. A scratch prototype derives the merger's permission from unauthenticated public responses. It works only in the single case described below, and it fails closed in every other case. |

#### Item 8: diff display (scratch prototype)

New pure functions sit next to `guard_against_unregistered_rows()` in the scratch test file:

- `describe_duplicate_diff(new_item, candidate_item) -> dict` compares the two field by field. The
  primary fields come first (`museum`, `title_zh`, `title_en`, `dates`), then all other keys sorted
  (`exhibition_id` is ignored). Each field gets one status: `same`, `formatting_only` (the values differ
  only in whitespace, full-width/half-width form, or dash/tilde variants), `differs`, `only_in_new`, or
  `only_in_candidate`. The result also carries the title similarity ratio and `substantive`. That flag is
  true if any field `differs` or the new item carries a primary field that the candidate lacks.
  Candidate-only fields, such as `description` and `status` on a real row, are listed but are not
  substantive. Formatting normalization is used **only** to label a difference. It never decides
  whether something is a duplicate.
- `render_duplicate_diff()` turns the result into plain text for a dry-run report or a PR body.
- `duplicate_guard_report(items, manual, archive)` is a **read-only** dry-run report. It lists every
  unidentified manual or archive row that PR #166's unchanged `_detect_likely_duplicate()` labels as a
  candidate, with file, row index, label, the diff, and whether the reviewed file already set
  `duplicate_review_confirmed`. Confirmed items are listed too, so the reviewer sees the diff before
  trusting the confirmation.
- **Wiring:** `guard_against_unregistered_rows()` makes the same accept/refuse decision as before (all
  earlier tests pass unchanged). When it refuses, the exception now carries `duplicate_diffs` and has
  the rendered diff in its message.

**Limitation (unchanged detector):** `_detect_likely_duplicate()` flags a fuzzy match only when `museum`
and `dates` are equal. A near-duplicate that differs only in dates or only in venue is therefore never
surfaced by the guard or the report, even though `describe_duplicate_diff()` handles such pairs when
called directly. `test_dates_or_venue_only_difference_is_not_surfaced_by_guard_LIMITATION` records
this. Widening the detector would be a new matching subsystem and was not done.

| Test | Shows |
|---|---|
| `DuplicateDiffDisplayTests` (7) | Dates-only, venue-only and multi-field differences; whitespace/full-width/dash-only differences labelled `formatting_only` and not substantive; identical rows; one-sided fields; list fields such as `artists` |
| `test_fuzzy_refusal_carries_field_by_field_diff` | A refused fuzzy item carries a diff naming `manual_exhibitions.json` row #0, `differs: [title_zh]`, `same: [museum, dates]`, with zero identity action |
| `test_exact_refusal_against_archive_shows_identical_diff` | An exact match against `archive.json` is still refused, and the diff shows no substantive difference |
| `test_formatting_only_near_duplicate_is_labelled_as_such` | A title differing only by a trailing space is still refused (fuzzy, unconfirmed), and the diff says "substantive difference: NO" |
| `test_dry_run_report_shows_diff_for_confirmed_item_and_is_read_only` | The report shows the diff for an already-confirmed item, lists nothing for a genuinely new item, and leaves all three files byte-identical |
| `test_dates_or_venue_only_difference_is_not_surfaced_by_guard_LIMITATION` | The limitation above |

#### 6.3: what the unauthenticated public API can and cannot establish

**Empirical findings, real `curl` / `urllib` GETs without any token against this repository on
2026-12-10:**

| Endpoint (under `/repos/taiwan-chodofu/taiwan-art-now`) | Status | Usable data |
|---|---|---|
| `/` | 200 | `private: false`, `visibility: public`, `owner.login: taiwan-chodofu`, `owner.id: 272108177`, `owner.type: User`, `default_branch` |
| `/collaborators`, `/collaborators/taiwan-chodofu`, `/collaborators/{u}/permission` (owner and a non-owner) | **401** "Requires authentication" | none |
| `/pulls/166` | 200 | `merged: true`, `merged_at`, `merge_commit_sha`, `merged_by` (`login`, `id`, `type: User`), `head.sha`, `base.ref`, and `author_association: OWNER` (for the PR **author** only; there is no association field for the merger) |
| `/pulls/166/reviews` | 200 | `[]` (no reviews) |
| `/issues/166/events` | 200 | exactly one `merged` event: actor `taiwan-chodofu`, `commit_id` = the merge commit, `performed_via_github_app: null` |
| `/issues/166/comments` | 200 | `author_association` per comment (`OWNER`) |
| `/commits/f4086ea…` (the merge commit) | 200 | committer `web-flow`, `verification.verified: true` (`valid`), 2 parents |
| `/branches/main` | 200 | `protected: false` (as of 2026-12-10; see 2026-12-12 follow-up note below) |
| `/branches/main/protection` | **401** | none |
| `POST https://api.github.com/graphql` | **403** (returned a rate-limit message) | none; not usable without auth |

The unauthenticated REST limit is 60 requests per hour **per IP address**. The remaining count was seen
falling from 54 to 45 during this check, and this egress IP may be shared with other users. Any
`401/403/404/429` is treated as "not approved", never as "approved".

(2026-12-12 follow-up, superseding the `/branches/main` row above: the owner has since enabled branch
protection on `main`. A fresh unauthenticated `GET /branches/main` on 2026-12-12 now returns
`"protected": true`. `/branches/main/protection` is unaffected by this and still returns `401` without
auth. See §20 for the full re-confirmation. The table row above is kept as it was written at the time.)

**What the prototype does.** `merge_record_from_public_api(fetch, owner, repo, pr)` never reads a
permission level, because no unauthenticated endpoint provides one. It derives `admin` for exactly one
case, the case GitHub's permission model fixes for personal-account repositories: the repository is
**public** and **owned by a User account**, and the PR's `merged_by` has the **same numeric user id** as
the repository owner (the id is compared, not the renameable login). It also requires:

- exactly one `merged` event, whose actor id and `commit_id` agree with the PR;
- a merge commit created and signed by GitHub (committer `web-flow`, `verified: true`);
- a merge into the default branch.

It returns a record in the shape `verify_batch_merge()` and `mint_owner()` already use, with
`merged_by_permission: "admin"` and `permission_basis: "public-api:owner-of-user-repo"`. A
`performed_via_github_app` value is passed through, and `verify_batch_merge()` refuses it as before.
**Live run (read-only, 2026-12-10) on real PR #166:** it returned `merged_by: taiwan-chodofu`,
`merged_by_permission: admin`, `merge_commit_sha: f4086ea120080f7e039ce6efa84dc443c5594c90`,
`head_sha: 5bd28aae2f2255fdfbf3c0ed3a51ef06d1314573`, `merged_at: 2026-12-09T10:46:43Z`,
`performed_via_github_app: null`. Nothing was minted or written.

**What it CAN establish:** that GitHub recorded the owner account (by id) merging this PR into
`main`, at this merge commit, from this head, not via a GitHub App, through GitHub's own merge
machinery. For a user-owned repository, the owner always has full control, so write access at merge
time follows. In addition, GitHub itself refuses a PR merge from an account without write access.

**What it CANNOT establish, compared with the envisioned token-based check:**

- the permission of **any collaborator other than the owner**: this fails closed
  (`PermissionUndeterminable`), so in practice **only the owner can approve**. That matches the
  current policy (`approvers = {owner}`), but adding a second approver later would need a token
  again, or a change of design;
- the merger's **current** access (only the state at merge time is inferred);
- anything for a private repository, or for an organization-owned one (both fail closed);
- that the account is the human (risk 8.1, accepted in 15.8 a2, is unchanged);
- availability: unauthenticated rate limits can block the check, which then fails closed;
- the authenticity of the response beyond TLS to `api.github.com`, the same as the token variant.

Tests in `PublicPermissionCheckTests` (3) use dicts shaped like the real responses above. No network
is used.

| Test | Shows |
|---|---|
| `test_owner_merge_derives_admin_and_mints_without_any_token` | Derivation from public shapes only, with no `collaborators` call. The derived record passes `mint_owner()` and mints |
| `test_real_shape_of_pr_166_derives_owner_admin` | The real PR #166 values derive `admin` |
| `test_every_undeterminable_or_inconsistent_case_fails_closed` | 14 cases with zero identity action, plus the GitHub App case: private repo, org-owned repo, a collaborator merger, the same login with a different id, a Bot merger, not merged, a non-default base, no or wrong `merged` event, an unverified or non-`web-flow` merge commit, and a public-API failure (simulated 403) |

#### Evidence (throwaway only)

A fresh WSL clone `~/tan_editorial_r2_throwaway` (Python 3.12.3, real `fcntl`) was checked out at
`a0a9ab8` with `origin` removed. Only the revised test file was copied in.

```
python3 -m unittest <DuplicateDiffDisplayTests DuplicateDiffGuardWiringTests PublicPermissionCheckTests>
Ran 15 tests in 2.604s
OK
python3 -m unittest tests.test_exhibition_identity_editorial_approval_verification
Ran 71 tests in 15.842s        (56 earlier + 15 new)
OK
python3 -m unittest discover -s tests -t . -p "test_exhibition_identity_*.py"
Ran 255 tests in 26.072s       (240 earlier + 15)
OK
python3 -m unittest discover -s tests -t .
Ran 790 tests in 44.032s       (the whole tests/ tree; baseline at a0a9ab8: 775)
OK (skipped=18)
```

The whole-tree run modifies `exhibition_details.json` and `validation_log.txt` inside the throwaway.
The same happens at the `a0a9ab8` baseline without the new tests, so this comes from pre-existing tests.

Sabotage check (throwaway only, not committed; the file was restored byte-identical, `cmp`):

- diffs not attached to the refusal → 3 errors;
- formatting normalization disabled → 3 failures;
- owner-id check disabled → 1 failure and 1 error;
- public-repo check disabled → 1 failure;
- `web-flow` / verified check disabled → 2 failures.

`sha256sum -c` for the real `exhibition_identity_registry.json`, `manual_exhibitions.json` and
`archive.json` was OK before and after.

**Still open after this round:** the final fuzzy-duplicate rule (item 8, pending the owner's look at
the diff display), item 4's rebase part (15.12), item 15's manual execution by the owner, and a
backup policy beyond the pilot scale (item 14).

Scope is unchanged from 15.11. Only this document and the scratch test file changed. Unchanged:
`WRITER_RETIRED` (`True`), the real registry, manual and archive data, all workflows,
`docs/ai-handoff/outbox.md`, and the #157 and #159 branches. No GitHub write API call was made, no
token or account was created, nothing was merged, and no PR was opened. Ready for independent review.

## 16. Addendum (2026-12-11): minimal pilot tool (manual, default-deny; scratch-only mint)

This section is an **addendum**. Sections 1–15 are unchanged. It records one Tier-1 increment: a small,
manually invoked CLI, `scripts/exhibition_identity_editorial_pilot.py`, plus its scratch tests,
`tests/test_exhibition_identity_editorial_pilot.py`. Branch `docs/exhibition-identity-pilot-tool`,
branched from `docs/exhibition-identity-simplified-editorial-approval` at `145bcc7`.

### 16.1 What the tool does

- **`preflight` (default; read-only).** Input: a repository checkout (fetched by the caller; the tool
  never fetches), a PR number, the pending batch file, and the merge evidence. The evidence comes either
  from unauthenticated GETs to `api.github.com` (`--live-public-api`; no token, no `Authorization`
  header, and more than one page of events fails closed) or from a JSON fixture (disposable tests).
  It reports:
  - the owner-account merge evidence (`merge_record_from_public_api()`, unchanged);
  - the batch binding on `main` (`verify_batch_merge()`, with the approver set to `--owner`);
  - the merge method (`classify_merge_method()`, unchanged; rebase is rejected);
  - the exact payload binding: merge commit, batch path, batch blob and `batch_sha256`, all computed by
    the tool. The given batch file must equal the merged blob by path and by `git hash-object`;
  - field-by-field duplicate diffs against unidentified manual and archive rows
    (`duplicate_guard_report()`) and against registry records (`_detect_likely_duplicate()` +
    `describe_duplicate_diff()`). Records already minted by the same batch count as replay, not as
    candidates;
  - an in-memory dry run of the exact mint mutation (`build_batch_mint_mutate()` with the projection
    disabled), and the archive-window warning (non-blocking).

  `READY` (exit 0) only if every blocking check passes; otherwise `BLOCKED` (exit 2). A test hashes
  every file under the clone, including `.git`, before and after: preflight writes nothing.
- **`mint` (disposable scratch repositories only).** It needs `--confirm-disposable-scratch-repo`. It
  refuses the code checkout itself, any checkout with real-layout markers
  (`exhibition_identity_registry.json`, `sync_exhibition_identity_registry.py`, `.github`), and any
  remote that is not a local bare directory. It re-runs preflight and refuses unless `READY`. Then it calls
  the prototype `mint_owner()` **unchanged**. That function already has the GAP1 per-attempt blob
  revalidation, the per-attempt unregistered-row guard, the archive-aware projection, exact two-file
  registry+manual staging, the merge record in the commit message, and the rebase rejection. Finally, it
  re-reads `origin/main` and requires every minted ID exactly once, published exactly once, with the
  approved `batch_sha256`. If not, it fails closed. (Corrected 2026-12-12, commit `290ce96`: a push
  confirmed absent after all attempts is reported as a refusal, but a push whose outcome cannot be
  confirmed either way -- present or absent -- on re-reading `origin/main` is now reported as a
  distinct, explicitly-worded "unknown" state, `PushOutcomeUnknown`, never silently folded into
  "refused"/"nothing pushed". The CLI prints "PUSH OUTCOME UNKNOWN (do NOT assume nothing was
  pushed)" and tells the owner to check `origin/main` and the push/network logs directly. This section
  originally described both outcomes as "a refusal"; that was imprecise and is corrected here, not
  rewritten below.) The mint is idempotent, so a later preflight shows the batch as
  `already_minted`. `mint_owner()` writes the scratch `registry.json` and enforces the scratch approver
  policy. So this mode cannot reach the real data files without a separate, reviewed promotion step.
- **Fuzzy-duplicate override stays disabled.** `FUZZY_DUPLICATE_OVERRIDE_ENABLED = False`. The tool
  refuses any batch item that carries `duplicate_review_confirmed`, so every exact or fuzzy candidate
  fails closed. The hidden `--allow-fuzzy-duplicate-override` flag only makes the tool exit with code 3.
  This stays in place until the owner finalizes the rule.
- **Not wired.** No `.github/workflows/*.yml`, `app.py` or `sync_exhibition_identity_registry.py`
  references the tool. It never reads or writes `WRITER_RETIRED` (still `True`; a test checks this by AST
  and source). Reuse is by import from the reviewed prototype module. A tool importing a test module is a
  deliberate pilot-stage property and an open item (16.3).

### 16.2 What this does and does not prove (explicit)

- **A shared credential does not prove human intent in general.** The owner's single account can be used
  by the owner, by an AI session acting through it, or by anything holding its session. This mechanism
  treats "the owner's own account merged a reviewed PR" as sufficient approval **only** because of the
  owner's Gate B decision (branch `docs/exhibition-identity-gate-b-owner-merge-decision`, `36f70b1`,
  unchanged). It is not a general proof that a human approved anything.
- **The public-API check proves less than it may seem to.** It shows only that the owner account merged
  the PR through GitHub's own merge function (a `merged` event whose actor is the owner's numeric ID, and
  a `web-flow`-signed, verified merge commit on a public, user-owned repository). It does **not** show
  the account's permissions at the current time, and it does not show who was at the keyboard.
- **Single-commit rebase merges are indistinguishable from fast-forward / squash.** Their first-parent
  diff is the whole PR. Multi-commit rebase merges are detected and rejected fail-closed. The
  single-commit case is a documented limitation that is not solved by design (the binding to the
  reviewed blob still holds in that case).
- **`main` branch protection is still NOT enabled (as of 2026-12-11).** On 2026-12-11, an unauthenticated
  `GET /repos/taiwan-chodofu/taiwan-art-now/branches/main` returned `"protected": false`. Enabling
  force-push and deletion protection is the owner's own manual action in GitHub Settings. Nothing here
  attempts it. *(2026-12-12 follow-up, superseding this bullet: the owner has since performed that
  manual action. A fresh unauthenticated check on 2026-12-12 now returns `"protected": true`. See §20
  for the full re-confirmation. The text above is kept as it was written at the time.)*
- **Backup.** The owner accepted git history as the sole durable backup **only for the 1–3-exhibition
  pilot**. Independent backup beyond that remains an open gap.

### 16.3 Open items after this increment

1. `main` branch protection (owner's manual action; still `protected: false` as of 2026-12-11 --
   **RESOLVED 2026-12-12: the owner has since enabled it, and an independent unauthenticated check on
   2026-12-12 confirms `protected: true`. See §20.**).
2. Independent backup beyond git history, if the pilot grows beyond 1–3 exhibitions.
3. Final fuzzy-duplicate override rule (owner decision; the tool refuses every override until then).
4. Single-commit rebase ambiguity: rejected only where detectable; unresolved by design.
5. Promotion: before any real mint, the reused prototype functions would need to move out of the test
   module into a reviewed module. Mint would need the real registry layout and a policy taken from the
   real owner. That is a separate, Tier-2 step. It was not done here.
6. No draft PR was opened (no GitHub write access). If one is wanted, the owner or ChatGPT must open it.

### 16.4 Verification evidence (throwaway only)

Fresh clones of the branch (`~/pilot_work/fresh_new`) and of `145bcc7` (`~/pilot_work/fresh_base`),
with `origin` removed. Python 3.12.3, real `fcntl`:

```
                                      145bcc7 (base)   this branch
tests.test_exhibition_identity_editorial_pilot   --        22  OK
tests.test_exhibition_identity_editorial_approval_verification   71 OK   71 OK
discover -p "test_exhibition_identity*.py"     255 OK      277 OK
discover (whole tests/ tree)                   790 OK      812 OK   (skipped=18 in both)
```

The whole-tree run modifies `exhibition_details.json` and `validation_log.txt` inside the throwaway
clone. This happens identically at `145bcc7` and comes from pre-existing tests (same as 15.14).
`sha256sum -c` for the real `exhibition_identity_registry.json`, `manual_exhibitions.json`,
`archive.json` and every `.github/workflows/*.yml` was OK before and after, in both clones.

New tests (22): preflight READY with binding and a strict read-only check covering every file including
`.git`; fuzzy candidates fail closed with and without `duplicate_review_confirmed`; registry and archive
exact candidates are reported with diffs; a given batch file must be the reviewed blob (path + content);
rebase merge and a batch retired on `main` are rejected; untrusted or unavailable merge evidence
(collaborator merger, private repo, unverified commit, API failure, unmerged) fails closed; the
archive-window warning does not block. Mint covers: the two-file commit, the merge record in the
message, existing IDs and `archive.json` preserved, and replay as `no_changes` with the same per-item
IDs. It also covers: refusal for anything not disposable (no flag, code checkout, real-layout marker,
non-local push URL; a control preflight on the same clone is READY); refusal of a confirmed fuzzy item;
GAP1 (batch retired mid-retry → `StaleApproval`); an archive job racing the push (rebased on, archive
result kept); an ambiguous push that landed (idempotent, exactly one mint commit); a push unresolved
after all attempts (refused); an exact or fuzzy duplicate published mid-race (refused); and post-push
verification catching a remote change. CLI and fetch tests check exit codes 0/2/3, that mint requires
the flag, and that the live fetch sends no `Authorization` header (even with `GITHUB_TOKEN` set) and
refuses pagination. Not-wired tests check workflows, `app.py`, the sync script, `WRITER_RETIRED`, and
that the override flag is off.

Sabotage check (throwaway only, not committed; the tool file was restored byte-identical, checked by
sha256). One fault at a time, pilot tests re-run, **12 of 12 caught**: disposable guard disabled;
override-request check disabled; batch-file blob comparison disabled; post-push verification disabled;
no-candidates check disabled; own-batch replay exclusion removed; pagination refusal removed; mint
ignores the preflight verdict; CLI override refusal removed; unresolved-push handling removed;
`mint_owner(..., revalidate=False)` (GAP1 off); `mint_owner(..., guard=False)`.

Live read-only demonstration in the throwaway clone of real `main`: `preflight --pr 166 --live-public-api`
derived `merged_by: taiwan-chodofu`, `permission_basis: public-api:owner-of-user-repo` and merge method
`merge`. It then reported `BLOCKED` (PR #166 adds no batch file), and the real data files stayed
`sha256sum -c` OK.

Scope: only this document (addendum), the new tool, and its new test file changed. Unchanged:
`WRITER_RETIRED` (`True`), real registry/manual/archive data, all workflows, `docs/ai-handoff/outbox.md`,
the Gate B branch (`36f70b1`), and the #157 (`690e1df`) and #159 (`254b7cd`) branches. No GitHub write
API call, no token or account, nothing merged, no PR opened.

## 17. Addendum (2026-12-11): owner decision on the fuzzy-duplicate override (item 8 / 16.3 item 3)

### 17.1 The decision, verbatim

The owner was asked to choose between (A) keeping the fuzzy-duplicate override permanently disabled
(fail closed, no override ever) and (B) allowing an override only when a human reviewer explicitly
confirms it with `duplicate_review_confirmed` after seeing the field-by-field diff. The owner chose
**B**, with an added condition, in these exact words:

> B。ただ、私に判断をあおぐさいは、対比の参考となるソースのURLなどを明示すること。また、判断を仰ぐ前にいくつかのサイトで比較参照すること。当然ながら当該スペースのオフィシャルSNS（FBやIG）やウェブページの情報が基本的には正となり、他のサイトはあくまで比較参考となる。

Faithful translation: "B. But when you ask me to judge, you must explicitly show the URLs (and similar)
of the sources used for the comparison. Also, before asking me to judge, compare and cross-reference
several sites. Naturally, the information on that space's own official SNS (FB or IG) or web page is,
as a rule, the correct one; other sites are only references for comparison."

This is **narrower than "fuzzy override enabled"**. It is: fuzzy override enabled **only** with
structured source evidence attached, anchored to the venue's own official URL.

### 17.2 The rule the pilot tool now enforces

A fuzzy-duplicate candidate may proceed only if the reviewed batch item carries both fields below.
Both fields are inside the merged batch file, so `batch_sha256` and the blob binding cover them. They
cannot be added or edited after the owner's merge without failing the existing binding checks.

```json
{"key": "01", "payload": {...},
 "duplicate_review_confirmed": true,
 "duplicate_review_sources": [
   {"url": "https://www.facebook.com/<venue page>/posts/...", "role": "official", "note": "optional"},
   {"url": "https://artemperor.tw/tidbits/...", "role": "reference"}
 ]}
```

`validate_override_evidence()` in `scripts/exhibition_identity_editorial_pilot.py` refuses the
override unless all of the following hold:

1. `duplicate_review_confirmed` is exactly `true`. Sources without a confirmation are refused as
   ambiguous.
2. `duplicate_review_sources` is a non-empty list. Each entry is `{url, role[, note]}`, `role` is
   `official` or `reference`, `url` is an absolute http(s) URL, no unknown keys, no repeated URL.
3. `museums_master.json` is readable in the checkout and has a non-empty `url` for the item's
   `payload.museum`. If not, the override is refused ("official URL not found in museums_master.json").
4. At least one `official` entry exists. Reference-only evidence is refused.
5. Every `official` entry is on the venue's registered URL (matching rule in 17.3). An `official` entry
   that is not on it is refused, with the message "mark them 'reference'". The tool does not quietly
   reclassify it.

Exact-match candidates are **never** overridable, with or without evidence. This holds for
manual/archive rows and for registry records alike. Without valid evidence, the path is the same
fail-closed path as before: the `duplicate_override_evidence` check fails and so does
`no_duplicate_candidates`. Preflight is BLOCKED, and mint pushes nothing.

Enforcement is in preflight and in **mint mode**, on every attempt. `pilot.mint()` passes
`item_gate=make_override_gate(repo/"museums_master.json")` to `mint_owner()` → `mint_final()`. The
prototype gained one optional, backward-compatible parameter, `item_gate` (default `None`, so no
existing behavior changes). That gate runs inside the per-attempt mutation, after fetch + reset, next
to the GAP1 revalidation and the unregistered-row guard. On every attempt it re-reads
`museums_master.json` from the base that attempt writes on and re-validates the evidence. It also
refuses an exact registry match even when the item is confirmed; `build_add_mutate()` alone would
accept that. The CLI flag `--allow-fuzzy-duplicate-override` is still refused (exit 3): an override
exists only inside the reviewed batch file. `FUZZY_DUPLICATE_OVERRIDE_ENABLED = True` now means
"enabled under `FUZZY_DUPLICATE_OVERRIDE_POLICY = "official-source-evidence-required"`". Setting it
to `False` is a kill switch that restores refuse-every-override.

### 17.3 "Is this URL the official one?" — strict offline matching (fail closed)

`official_url_matches(submitted, registered)` makes no network call and follows no redirects. The
submitted URL must:

- be on the same host (only a leading `www.` is ignored; `m.facebook.com`, other subdomains and other
  hosts are refused);
- have a path equal to the registered path, or below it at a `/` boundary (case-sensitive, so
  `/u1space-fake` and `/U1space` are refused);
- carry an identical query string if the registered URL has one (e.g. `profile.php?id=…`);
- carry no `user:pass@`.

A registered URL on a third-party listing host (`NOT_OFFICIAL_HOSTS = {artemperor.tw}`; 6 venues
today) never anchors an official claim. Neither does a root-path URL on a shared platform (facebook,
instagram, threads, x/twitter, line, youtube). Only the `url` field is consulted, not
`exhibition_url`.

### 17.4 What the tool verifies and what it cannot verify

**Verified mechanically:** that the evidence is present; that its shape is valid; that at least one
`official` source exists; and that every `official` URL sits structurally on the venue's registered
URL in `museums_master.json`. It also checks that the evidence was part of the owner-merged batch
blob, and that it still holds on the base each mint attempt writes on.

**Not verified, and cannot be:** the tool is not a web scraper or a fact-checker. It never fetches
the URLs. It cannot tell whether the venue's live FB/IG page or website actually says what the
reviewer claims, or whether a URL redirects elsewhere. It cannot tell whether the page still exists,
or whether the `museums_master.json` URL is itself correct and current. It cannot judge whether the
cross-referencing was thorough. The owner's "compare several sites before asking me" is a procedural
instruction for the human reviewer and PR author. For that reason the tool enforces no minimum count
of `reference` entries. Its job is to make sure the *evidence of having done so* is present,
structured, and officially anchored. Fetching and comparing the sites is an editorial step that
happens **before** the batch PR is submitted.

### 17.5 What the owner sees before being asked to judge

For each duplicate candidate, the preflight report now adds three things after the field-by-field
diff. First, the venue's registered official URL from `museums_master.json`, so the owner knows what
"official" must point to. If it is missing, the report says "official URL not found in
museums_master.json for this venue", or "museums_master.json not available in this checkout"; it
never crashes. Second, every submitted source in order, with its role, marked "NOT fetched or checked
by this tool". If no sources were submitted, it shows a prompt telling the reviewer to cross-reference
several sites first and list them, with the official SNS/website as the primary source. Third, the
verdict: `override evidence: ACCEPTED (shape + official-URL anchoring only)` or `REFUSED -- <reason>`.

### 17.6 Open questions left for the owner (each currently fails closed)

(2026-12-11 follow-up: the owner has answered questions 1, 3 and 4. Section 18 records the answers
and the new rules. Question 2 is still open. The text below is kept as it was written.)

1. Should `m.facebook.com`, other mobile hosts, or case variants of FB/IG handles count as official?
   Currently refused.
2. 6 venues are registered with an `artemperor.tw` listing URL. 8 have no URL. A few have a single FB
   post/photo URL (`story.php` / `photo.php`) rather than a page. No override is possible for these
   until their `museums_master.json` URL is corrected, and that is a separate data change, not done
   here.
3. Should the venue's other official account count as official when it is not registered (e.g. IG
   when FB is registered)? Currently it must be listed as `reference`, and the registered one must be
   present.
4. Should `exhibition_url` ever count as an anchor? Currently it does not.

### 17.7 Verification evidence (throwaway only)

Fresh WSL clones of this commit and of `b617d07` (`~/ovr/new`, `~/ovr/base`), with `origin` removed.
Python 3, real `fcntl`:

```
                                                    b617d07 (base)   this change
tests.test_exhibition_identity_editorial_pilot           22 OK          34 OK
tests.test_exhibition_identity_editorial_approval_verification   71 OK   71 OK
discover -p "test_exhibition_identity*.py"               277 OK         289 OK
discover (whole tests/ tree)                             812 OK         824 OK   (skipped=18 in both)
```

New tests (12). Unit tests: acceptance with anchored official and optional reference entries;
refusal of missing, empty, reference-only and malformed evidence, a non-`true` confirmation, and a
repeated URL; official URLs that are not on the registered URL (other handle, lookalike path, `m.`
host, other platform, case variant, URL embedded in a path); a mixed official set; a venue with no URL,
an unknown venue and an absent `museums_master.json`; matching-rule edges (aggregator host, platform
root, `profile.php?id=` query, credentials in the URL); the kill switch; the mint gate refusing an
exact registry match. Scratch tests: a confirmed fuzzy item with evidence is READY, the report shows
the registered URL, every source with its role, and "ACCEPTED", and the item then mints (two-file
commit, real-format invariant on every commit). Six insufficient-evidence variants each block
preflight and push nothing. An exact candidate with valid evidence still blocks. The no-evidence report
prompts for sources and degrades when `museums_master.json` is absent. The registered official URL
changed on `main` mid-race → the per-attempt gate refuses (`OverrideEvidenceRefused`), nothing pushed.

Sabotage check (throwaway only, not committed; both files were restored byte-identical, checked by
sha256). One fault at a time, pilot tests re-run, **18 of 18 caught**: missing or empty sources
accepted; reference-only accepted; host mismatch accepted; path `/` boundary dropped; unanchored
official accepted; a mixed official set accepted; absent `museums_master.json` accepted; a venue
without a URL accepted; the aggregator host allowed as an anchor; any subdomain stripped (`m.`
accepted); confirmation not required to be exactly `true`; the kill switch ignored; an exact candidate
made overridable; the mint gate not passed to `mint_owner`; the prototype ignoring `item_gate`; the
gate's exact-registry check removed; the report omitting the official URL; the report omitting the
submitted sources.

`sha256sum` of the real `exhibition_identity_registry.json`, `manual_exhibitions.json`,
`archive.json`, `museums_master.json` and every `.github/workflows/*.yml` (34 files) was identical
between base and this change, both before and after the runs. The whole-tree run touches
`exhibition_details.json` and `validation_log.txt` in the throwaway clone. It does the same at
`b617d07`, from pre-existing tests; both were reverted. Changed files: this document,
`scripts/exhibition_identity_editorial_pilot.py`, `tests/test_exhibition_identity_editorial_pilot.py`,
and `tests/test_exhibition_identity_editorial_approval_verification.py` (only the optional
`item_gate` parameter of `mint_final`, +6/−2). Unchanged: `WRITER_RETIRED = True`, all workflows,
`docs/ai-handoff/outbox.md`, the Gate B branch, #157 (`690e1df`) and #159 (`254b7cd`). No GitHub write
API call, no token, nothing merged, no PR opened.

## 18. Addendum (2026-12-11): owner follow-up decisions on 17.6 questions 1, 3 and 4

The owner answered three of the open questions in 17.6 in the same session. Each answer is quoted
verbatim below. Each rule is implemented narrowly: it removes only the surface difference the owner
accepted, and the identity check stays strict. Everything else still fails closed, exactly as in
section 17.

### 18.1 Decision 1: mobile hosts and case variants (17.6 question 1)

> みとめる。ただアカウントが施設名などであるかの確認をしっかりね。

Faithful translation: "Accept it. But make sure to properly confirm that the account actually
corresponds to the facility."

The tool reads this as two parts: accept the surface variants, and keep the account check strict. The
rule in `_split_url()` / `official_url_matches()` is:

- `m.facebook.com` is folded to `facebook.com`, and `m.instagram.com` to `instagram.com`
  (`SOCIAL_HOST_ALIASES`). A leading `www.` is still dropped on every host, as before.
- On `facebook.com` and `instagram.com` only (`CASE_INSENSITIVE_PATH_HOSTS`), the path is lowercased
  on both sides before comparing. FB and IG handles are case-insensitive. Hosts are lowercased
  everywhere, as before.
- After that normalization, the handle must still be **identical**. The submitted path must equal the
  registered path or sit below it at a `/` boundary, the same rule as 17.3. There is no fuzzy,
  substring, prefix or similarity matching.

Still refused, with tests: `m.facebook.com/RealVenueFanPage`, `m.facebook.com/realvenue2`,
`m.facebook.com/RealVenu`, `real.venue` and `Real_Venue` when `RealVenue` is registered. Also refused:
`mbasic.`, `web.`, `touch.`, `m.m.`, and `l.facebook.com` redirect links;
`m.facebook.com.evil.example` and `mfacebook.com`; a different `profile.php?id=` (the query is still
compared exactly); an `m.` prefix on any non-social host; and a case difference in the path on a
non-social host (`/News` vs `/news`). This is not a general loosening. Only the two named platforms are
affected.

What the tool still cannot do: it cannot confirm from the URL alone that a handle really belongs to the
facility. That is why the handle must equal the one registered in `museums_master.json`. The owner's
"確認をしっかり" (confirm properly) is the human reviewer's job, done before the batch PR, plus that
exact-handle rule.

### 18.2 Decision 2: an unregistered IG account when FB is registered (17.6 question 3)

> FBページが公式登録済みの施設で、未登録のIGアカウントも「official」扱いにする。

Faithful translation: "For venues whose FB page is registered as official, treat an unregistered IG
account as official too."

The rule is `instagram_matches_registered_facebook()`. It is mechanical, and it applies decision 1's
"confirm properly" condition: the URL is not accepted on its `official` label alone, it must be linked
to the registered page. An Instagram URL counts as official only if both of these hold:

1. The venue's **`museums_master.json` `url`** is a Facebook page of the exact form
   `facebook.com/<handle>`, with `www.`/`m.`, case and a trailing `/` normalized. It has one path
   segment, no query, and that segment is not a reserved Facebook path (`FB_NON_HANDLE_SEGMENTS`:
   `profile.php`, `p`, `pages`, `story.php`, `photo.php`, `groups`, `events`, and so on).
   `facebook_handle()` returns that handle, lowercased.
2. The submitted URL is exactly the IG **profile** `instagram.com/<the same handle>`, with `www.`/`m.`,
   case and a trailing `/` normalized. It has no query string (so `?igsh=…` share links are refused)
   and no deeper path.

Still refused, with tests:

- Any IG handle that differs at all, however similar: `u1space_official`, `u1space.tw`, `u1spac`,
  `u1space2`.
- IG posts and reels, because they live at `instagram.com/p/<id>` and do not carry the handle; and
  `instagram.com/<handle>/reels`.
- The IG root, `mbasic.instagram.com`, and Threads.
- The exception when the registered url is not a Facebook page: a website, an IG account (the reverse
  direction, FB-when-IG-is-registered, is not covered), `profile.php?id=`, `/p/<Name>-<id>/`, or a
  platform root.
- The exception derived from a candidate row's `exhibition_url` (18.3), even if that URL is a Facebook
  page. Only the `museums_master.json` url can trigger it.

An IG URL accepted this way may be the only `official` entry. The registered FB URL itself need not
be listed. The preflight report adds the line `also accepted as official:
https://www.instagram.com/<handle>` for such venues, so the owner sees what the exception allows.

**Open question for the owner (not built):** some venues' real IG account has a different name from
their FB page, for example `art182` FB `182artspace`. Should these ever be supported? A safe way would
be an explicit, reviewed allow-list field in `museums_master.json` itself, for example a second
registered official URL per venue. That would be a data-correctness extension and a data-file change.
It is out of scope for this pilot-stage code change and has not been built. Until then, such an IG
account must be listed as `reference`.

### 18.3 Decision 3: `exhibition_url` as an anchor (17.6 question 4)

> 認める

Faithful translation: "Yes, accept it."

The decision as relayed to this change: when an `official` source is checked, the valid anchors are
the **union** of two URLs:

- the venue's `museums_master.json` `url`, if present;
- the **specific candidate row's own** `exhibition_url` field, if present. That is the one
  manual/archive row or registry record that the item is being compared with in the fuzzy-duplicate
  check.

The code that does this is `official_anchors()`, `validate_override_evidence(item, official_urls,
candidate)` and `validate_against_candidates()`.

The narrowness, with tests:

- **Per candidate, not blanket.** When an item has several fuzzy candidates, the evidence must hold
  for each one separately, and each candidate may use only its own `exhibition_url`. If one candidate
  is anchored and another is not, the item is refused. Another row's `exhibition_url` never counts.
  This holds even when that row is at the same venue and is not a candidate.
- The candidate row must be at the same `museum` as the item.
- The same matching rule applies as for the venue url: exact host and path after normalization, `/`
  boundary, no fuzzy matching, and aggregator hosts never anchor. A candidate `exhibition_url` on
  `artemperor.tw` anchors nothing.
- `museums_master.json` must still be readable, and the venue must still be listed in it. A venue
  whose `url` is empty (`null`) can now be overridden through its candidate row's `exhibition_url`.
  An unknown venue cannot.
- If neither anchor is present, or no anchor matches, the item is refused, exactly as before.
- Preflight validates against the rows it reports. In mint mode,
  `make_override_gate(museums, manual, archive)` re-reads `museums_master.json` and the unregistered
  manual/archive rows from the base that each attempt writes on. It recomputes the fuzzy candidates
  there and re-validates. A test removes the candidate's `exhibition_url` on `main` in the middle of a
  race; that attempt refuses, and nothing is pushed.

**Data caveat the owner should know (important).** In the current real data, **no exhibition row has
an `exhibition_url` field.** I checked `manual_exhibitions.json`, `archive.json` and
`exhibition_identity_registry.json`: 0 occurrences in each. Exhibition rows store their URL in `link`.
The only `exhibition_url` fields are **venue-level**: 23 venues in `museums_master.json`, for example
`kmfa` → `https://www.kmfa.gov.tw/exhibition`, used by the scraper. The 17.3 sentence "Only the `url`
field is consulted, not `exhibition_url`" referred to that venue-level field.

This change implements the decision as relayed: the candidate row's own `exhibition_url`. On today's
real data it therefore has **no effect yet**. The tool does not guess between the other two readings
(a row's `link`, or the venue-level `museums_master.json` `exhibition_url`); it fails closed on both.
The owner should say which field was meant:

- (a) The venue-level `museums_master.json` `exhibition_url`. Most of these 23 are already below the
  venue's `url` and are already accepted by 17.3.
- (b) The row's `link`. This needs care: many `link` values are aggregator or third-party URLs.
- (c) A new row-level field, as implemented now.

(2026-12-12 follow-up, superseding the paragraphs above: the implementation described here -- the
candidate row's `exhibition_url` counting as an anchor -- was disabled behind
`CANDIDATE_ROW_ANCHORS_ENABLED = False` in a later correction round, precisely because which field the
owner meant was still ambiguous between (a)/(b)/(c). The owner has since resolved option (b) only.
Section 19 records the final state: the row's own `link` field is now a separate, always-evaluated,
host-match-gated anchor, not gated by that flag; options (a) and (c) remain open, and the
`exhibition_url` anchor described in this section stays disabled. The text above is kept as it was
written at the time.)

### 18.4 Edge cases deliberately left failing closed (for the owner to decide)

- `mbasic.facebook.com`, `web.facebook.com`, `touch.facebook.com`, `l.facebook.com` redirect links,
  `fb.com` / `fb.me` short links, and `instagr.am`.
- Threads (`threads.net/@handle`), X/Twitter, LINE and YouTube. These get no mobile-host folding, no
  case-folding, and no cross-platform linkage.
- IG share links with a query string (`?igsh=`, `?utm_source=`), and IG post/reel URLs
  (`instagram.com/p/<id>`), under the decision-2 exception. A query string on a non-exception URL is
  still allowed, as in 17.3, unless the registered URL has one.
- Percent-encoded and raw-Unicode forms of the same path (for example `/p/光隆行…` vs
  `/p/%E5%85%89…`). They are compared as written, so they do not match.
- FB pages registered as `/p/<Name>-<id>/`, `profile.php?id=` or `story.php` / `photo.php`. The
  decision-2 exception gives these no handle. Decision 1 still applies to them: `m.` and case are
  folded, and the query must be identical.
- A trailing `/` is ignored everywhere, as before. Repeated slashes (`//`) are not collapsed.

### 18.5 Verification evidence (throwaway only)

The code commit for this section is `34404d8`. It was tested in fresh WSL clones of `34404d8` and
`2178436`, with `origin` removed from both. Python 3, real `fcntl`:

```
                                                    2178436 (base)   34404d8
tests.test_exhibition_identity_editorial_pilot           34 OK          42 OK
tests.test_exhibition_identity_editorial_approval_verification   71 OK   71 OK
discover -p "test_exhibition_identity*.py"               289 OK         297 OK
discover (whole tests/ tree)                             824 OK         832 OK   (skipped=18 in both)
```

There are eight new tests: four unit tests and four scratch end-to-end tests.

- Decision 1: mobile-host and case variants are accepted only for the same handle. Lookalike handles,
  other prefixes, other hosts, a different query, and non-social hosts are all refused.
- Decision 2: a same-handle IG profile is accepted only when the registered url is a FB page. A
  different handle, an IG post or reel, a query string, a non-FB registered url, a reserved FB path, or
  a candidate-row FB URL never triggers the exception.
- Decision 3: a candidate's own `exhibition_url` anchors that candidate only. Another row's URL, a
  second unanchored candidate, a different museum, an aggregator URL, an absent `museums_master.json`
  and an unknown venue are all refused. The mint gate checks this separately for each row.
- Scratch end to end: an IG plus `m.`/case-variant evidence is READY and mints, while a mismatched IG
  handle blocks and pushes nothing. A candidate `exhibition_url` anchor is READY and mints. Another
  row's `exhibition_url` blocks and pushes nothing. When the candidate's `exhibition_url` is removed on
  `main` mid-race, the per-attempt gate refuses and nothing is pushed.

One existing test changed. `test_official_url_must_be_on_the_registered_venue_url` listed
`m.facebook.com/u1space`, `facebook.com/U1space` and `instagram.com/u1space` as refused. The owner's
decisions now accept those three, so the test now lists variants that are still refused.

Sabotage check (throwaway only, not committed). Faults were applied one at a time to the pilot module,
then the pilot tests were re-run. **19 of 19 were caught.** The module was restored byte-identical,
verified by sha256 `025e9d39…`.

- Decision 1: a handle prefix match without the `/` boundary; a substring match; `m.` stripped on any
  host; the path case-folded on every host; `mbasic.`/`web.` folded; the query ignored.
- Decision 2: the exception allowed when the registered url is not FB; an IG handle prefix match; an IG
  deeper path or query allowed; the exception fed by a candidate `exhibition_url`; a reserved FB
  segment treated as a handle.
- Decision 3: any same-venue row's `exhibition_url` used as an anchor, in preflight and in the mint
  gate; the union of all candidates' URLs; only the first candidate validated; the candidate museum
  check dropped; the gate reading rows once instead of per attempt; the row anchor accepted with
  `museums_master.json` absent; an unknown venue allowed through the row anchor.

`sha256sum` of the real `exhibition_identity_registry.json`, `manual_exhibitions.json`,
`archive.json`, `museums_master.json` and every `.github/workflows/*.yml` (34 files) was identical
between base and this change, both before and after the runs. As in 17.7, the whole-tree run touches
`exhibition_details.json` and `validation_log.txt` in the throwaway clones, at base too, from
pre-existing tests; both were reverted.

Changed files: this document, `scripts/exhibition_identity_editorial_pilot.py`, and
`tests/test_exhibition_identity_editorial_pilot.py`. The prototype test module is unchanged.

Unchanged: `WRITER_RETIRED = True`, all workflows, `docs/ai-handoff/outbox.md`, the Gate B branch,
#157 and #159. No GitHub write API call, no token, nothing merged, no PR opened.

## 19. Addendum (2026-12-12): owner decision on 18.3 option (b) -- `link` is host-matched, not flag-gated

This section documents a correction and a follow-up decision, both made after section 18 was written,
neither reflected above. It is a factual sync only; nothing here changes any data file.

**What changed since 18.3.** A later correction round (commit `290ce96`) disabled the anchor 18.3
implemented -- the candidate row's `exhibition_url` counting as an anchor -- behind
`CANDIDATE_ROW_ANCHORS_ENABLED = False`, because 18.3 itself left open which field the owner's
"認める" actually meant: (a) the venue-level `museums_master.json` `exhibition_url`, (b) the row's own
`link`, or (c) a new row-level `exhibition_url` field (what 18.3 had implemented). The flag made that
implementation inert without deleting it, so it would stay reviewable and testable pending
clarification.

**The owner's decision (2026-12-12), as recorded in the code:** option (b) only. A candidate row's own
`link` field is now a genuine, always-evaluated anchor in `official_anchors()` -- but it counts only
when its host matches the venue's own registered `museums_master.json` `url`, reusing
`official_url_matches()` (the same primitive that already anchors the settled `museums_master_url`
anchor, 17.3), not new comparison logic. When the venue has no registered `url`, or `link`'s host does
not match it, `link` simply never anchors anything for that candidate -- that is not an error, the
anchor just does not fire. This is **no longer gated by `CANDIDATE_ROW_ANCHORS_ENABLED`**: option (b)
is settled, not open.

**What remains open.** `CANDIDATE_ROW_ANCHORS_ENABLED` still exists and still defaults to `False`, but
now gates only option (c), the row-level `exhibition_url` field -- which remains a genuinely
unresolved, disabled anchor with zero effect on matching. Option (a), wiring in the venue-level
`museums_master.json` `exhibition_url` as a candidate-row anchor, was never built and remains open.
Both (a) and (c) are tracked as open items for the owner, same as in 18.3; only (b) has moved from open
to settled.

**Tests.** Commit `8950d699` adds unit tests covering: `link` host-matching the registered url (counts
as an anchor); `link` not matching (aggregator host, or a different handle -- does not count); no
registered `url` at all (`link` never counts); and a regression check that `exhibition_url` stays
gated by the flag (unaffected by this change). It replaces the now-obsolete test that had asserted
`link` was flag-gated the same way as `exhibition_url`.

**Scope of this correction.** Only `scripts/exhibition_identity_editorial_pilot.py` and
`tests/test_exhibition_identity_editorial_pilot.py` changed in commit `8950d699`; this document was not
updated in that commit, which is why sections 18.3-18.5 above still read as if `exhibition_url` were
the resolved anchor. `WRITER_RETIRED = True`, every real data file
(`exhibition_identity_registry.json`, `manual_exhibitions.json`, `museums_master.json`, `archive.json`,
`exhibition_details.json`) and every `.github/workflows/*.yml` file remained byte-identical against
`main` after this commit, verified by sha256 on 2026-12-12. No GitHub write API call, no token, nothing
merged, no PR opened.

## 20. Addendum (2026-12-12): correction -- `main` branch protection is now enabled

This section is a factual sync only; nothing here changes any code or data file, and only this
document was touched.

**What changed since item 15 (15.12/16.2) and 16.3 item 1.** Those passages, and the matching line in
the 6.3 empirical-findings table (16.2), record that as of 2026-12-10/11 the owner had *decided* to
enable branch protection on `main` but had not yet done so, and that an unauthenticated
`GET /repos/taiwan-chodofu/taiwan-art-now/branches/main` returned `"protected": false`. The owner has
since performed that manual action in GitHub Settings -> Branches (or an equivalent Ruleset), outside
of any agent session, consistent with "executing it is explicitly out of scope for any agent here"
as written at the time.

**Independent re-confirmation (2026-12-12).** A fresh, unauthenticated
`GET https://api.github.com/repos/taiwan-chodofu/taiwan-art-now/branches/main` was run again today and
now returns `"protected": true` (top-level field). For completeness: the same response's nested
`protection.enabled` field reads `false` and `protection.required_status_checks.enforcement_level`
reads `"off"` -- this is the documented GitHub REST quirk where the top-level `protected` boolean (the
one that governs force-push/deletion protection, which is what item 15 asked for) and the legacy nested
`protection` object are not the same signal; `/branches/main/protection`, which would show the detailed
rule set, still returns `401` without auth, same as before, so the specific rules (e.g. whether linear
history or required reviews are also on) remain unconfirmed by this public check. What is now confirmed
is exactly what item 15 asked about: `main` is protected.

**Correction applied.** Item 15's status line (15.12/16.2 table), the 6.3 findings-table row for
`/branches/main`, the 16.2 bullet, and 16.3 item 1 are all superseded by this section; each now carries
a forward-pointer note rather than being silently rewritten. The text at each of those locations is
kept as it was written at the time, per the same convention used for the 18.3 -> 19 correction above.
