# Exhibition identity: idempotency, provenance, and fail-closed create design proposal

Status: **mechanism 1 (durable idempotency keys) and a cut-down form of mechanism 2's
authorization check are now implemented, scratch-only, on owner approval** -- see
`scripts/exhibition_identity_lifecycle.py` (`build_add_mutate()`'s `create_request_id`/
`authorize_create` parameters, `IdempotencyConflictError`/`CreateNotAuthorizedError`/
`CorruptIdempotencyRecordError`) and
`tests/test_exhibition_identity_create_idempotency.py`. This closes this document's
proposed acceptance tests 1 and 2 below. It still runs only against disposable scratch
git repositories, same as every other identity-pipeline test in this project; still no
write to the real `exhibition_identity_registry.json`, no route exposure, no flag, no
old-cron change, no merge/deploy without separate owner approval. **Mechanism 2's full
provenance metadata (which process/job/workflow run initiated a request; a stable
triggering-source identifier) and mechanism 3 (fail-closed handling for a record that
already exists but lost its `exhibition_id`) remain PROPOSAL ONLY, unimplemented** -- see
`KnownGapsUnchangedByThisLayerTests.test_stripped_id_gap_is_unchanged_by_idempotency_layer_KNOWN_GAP`
in the same test file, which confirms this increment does not close that gap. Implementing
either of those requires its own separate, explicit owner approval, same as this increment
required before it was built.

## Why this document exists

PR #138's scratch-only pilot tests (`tests/test_exhibition_identity_scratch_pilot.py`,
`AdditionalGapAndSafetyTests`) deliberately documented two confirmed gaps in the current
identity pipeline as characterization tests, not fixes:

1. **Repeated-create is not idempotent.** `create_record()`
   (`scripts/exhibition_identity_editor.py`) mints a fresh `uuid4()` with zero dependence
   on input fields. Two byte-identical create requests mint two different
   `exhibition_id`s. Any caller that retries a create (e.g. an at-least-once CI job
   retrying after an ambiguous network/push outcome) can duplicate a real exhibition.
2. **A stripped/missing `exhibition_id` is silently re-minted as new.** `bootstrap()`
   (`scripts/exhibition_identity_bootstrap.py`) treats "no `exhibition_id` present" as
   "this is a brand-new exhibition." A source-data bug, a bad merge, or a careless
   transform that drops the field produces a second, duplicate record with a new
   identity -- indistinguishable, from the pipeline's point of view, from an actually-new
   exhibition.

Both gaps exist because the pipeline currently has no concept of request identity or
provenance separate from the record's own content, and no explicit signal for "this
record previously had an ID and lost it" versus "this record never had one."

## Proposed mechanisms

### 1. Durable idempotency keys for create requests -- IMPLEMENTED (scratch-only)

Actual implementation stores the mapping as two extra fields directly on the minted
record (`create_request_id`, `create_request_fingerprint`) rather than a side-index file,
so it is written atomically with the record by construction -- the same
`save_snapshot()` call persists both or neither, with no separate commit or file that
could exist out of sync with the record it describes.

Each create request would carry a caller-supplied idempotency key (e.g. a UUID the
caller generates once per logical request and reuses on every retry of that same
request -- not derived from record content, since two legitimately different
exhibitions can share identical title/dates at the same venue, as the live registry's
duplicate-UUID audit already confirmed happens in practice).

- The registry (or a side-index keyed on idempotency key -> `exhibition_id`) would
  record the mapping the first time a key is seen.
- A second create carrying the same idempotency key would return the existing
  `exhibition_id` instead of minting a new one, regardless of whether the first
  attempt's result was ever observed by the caller.
- Idempotency keys would need their own retention/expiry policy (unbounded growth risk)
  and their own corruption/loss handling (if the side-index is lost, the system must
  fail closed to "ambiguous, do not create" rather than silently minting).

### 2. Explicit create authorization and provenance

Every create mutation would carry verifiable origin metadata, e.g.:

- Which process/job/workflow run initiated it (not just "a human" vs "a cron").
- A timestamp and the triggering source document's known-stable identifier (a
  `manual_exhibitions.json` row, a GitHub Issue number, etc.), separate from the
  record's own mutable fields.
- This metadata would travel with the record (or an audit-only side-log) so that a
  future investigation can distinguish "this ID exists because a verified submission
  created it" from "this ID exists because of an unexplained, unauthorized write" --
  closing the same class of gap the live registry's duplicate-minting cron bug exposed
  (an unattributed second UUID with no record of why it was minted).

### 3. Fail-closed handling when `exhibition_id` is missing or stripped

Rather than treating a missing `exhibition_id` as "new," the pipeline would:

- Treat any row whose shape otherwise matches an already-registered record (same
  idempotency key if known; otherwise ambiguous by content) as **not eligible for
  silent create**.
- Route it to a `pending_review` state (mirroring the existing fail-closed pattern in
  `scripts/exhibition_identity_migration.py:resolve_legacy()` and the test-only stand-in
  in `ScratchOnlyAmbiguousIdentityResolver`) rather than minting a new identity or
  guessing a match.
- Require a human or a verified-evidence resolver (not current-ordinal inference) to
  either confirm it as genuinely new or reattach the original `exhibition_id`.

## Proposed acceptance tests for this future design

Tests 1 and 2 below are now IMPLEMENTED and passing against scratch repositories --
see `RetryStackIdempotencyTests` in `tests/test_exhibition_identity_create_idempotency.py`.

Any implementation of the above would need to pass, at minimum, the five original
pilot scenarios plus the six additional cases already required for PR #138, plus the
following two cases this HOLD review specifically called out as missing from the
original scope:

1. **Retry after an ambiguous push outcome.** Not merely a clean push rejection (already
   covered by PR #138's concurrent-race tests): a push whose *result* is ambiguous (the
   process is killed, the connection drops, or the server response is lost after the
   commit may or may not have actually landed on the remote). A retrying caller must be
   able to determine, from the idempotency key alone, whether its create already landed
   -- without re-deriving that answer from content matching, and without double-creating
   if the original attempt actually succeeded.
2. **Same-request concurrent creation.** Two callers submit the literal same create
   request (same idempotency key) at the same time, racing each other -- a stricter case
   than PR #138's existing concurrent-*different*-request race test
   (`run_dry_run_concurrent_race`, which proves two different mutations both land with no
   lost update, not that two identical ones collapse into one record). Both callers must
   end up with the same single `exhibition_id`; neither may observe or create a
   duplicate.

Additional cases any implementation should cover, mirroring PR #138's existing rigor:

- Idempotency-key-to-record mapping surviving the same forced-push-rejection retry path
  PR #138 added for edit/archive (`run_dry_run_edit_concurrent_race`,
  `run_dry_run_archive_concurrent_race`), verified against a fresh clone of final remote
  state, not local state/counts.
- Loss or corruption of the idempotency side-index must fail closed (refuse to create /
  route to `pending_review`), never fall back to silently minting.
- A record that is fail-closed into `pending_review` must be verifiable as taking "zero
  identity action" (no `create_record`, `update_record`, or `transaction()` call),
  matching `Scenario5AmbiguousIdentityTest`'s existing invariant for the sibling
  missing-ID-content-matching case.

## Explicitly out of scope for this document

- No code implementing any of the above is included in this PR or any prior one.
- No change to the real `exhibition_identity_registry.json`, its daily-cron writer
  (`sync_exhibition_identity_registry.py`), or `scripts/exhibition_public_routes.py`.
- No decision here resolves which of the two writer mechanisms described in prior
  `docs/ai-handoff/CURRENT.md` entries should ultimately own idempotency-key storage;
  that is a separate, still-open architectural question this document does not answer.
