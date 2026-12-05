# Exhibition identity: idempotency, provenance, and fail-closed create design proposal

Status: **mechanism 1 (durable idempotency keys) and a cut-down form of mechanism 2's
authorization check are now implemented, scratch-only, on owner approval** -- see
`scripts/exhibition_identity_lifecycle.py` (`build_add_mutate()`'s `create_request_id`/
`authorize_create` parameters, `IdempotencyConflictError`/`CreateNotAuthorizedError`/
`CorruptIdempotencyRecordError`/`InvalidCreateRequestError`) and
`tests/test_exhibition_identity_create_idempotency.py`. This closes this document's
proposed acceptance tests 1 and 2 below. It still runs only against disposable scratch
git repositories, same as every other identity-pipeline test in this project; still no
write to the real `exhibition_identity_registry.json`, no route exposure, no flag, no
old-cron change, no merge/deploy without separate owner approval. Two rounds of HOLD
corrections from ChatGPT review (commits `0c92a77` then a focused follow-up) are both
folded into the implementation described below -- see the two "HOLD-fix correction"
paragraphs.

**HOLD-fix correction (ChatGPT review of commit c1270e6):** the first implementation let
`authorize_create` default to `True` and let an omitted/`None` `create_request_id` skip
the entire authorization check -- opt-in safety, not explicit authorization. Both are
fixed: the safe create path (`build_add_mutate()`/`add_exhibition()`) now requires a
valid, non-empty-string `create_request_id` (raises `InvalidCreateRequestError`
otherwise -- no implicit fallback) and defaults `authorize_create` to `False` (default
deny). The pre-idempotency, no-key manual-entry behavior is preserved only through an
explicitly separate pair of functions, `add_exhibition_legacy()`/
`build_add_mutate_legacy()`, which a caller must choose by name -- it is not reachable by
omitting the safe path's optional keyword arguments. `create_request_id`/
`create_request_fingerprint` are also now immutable once set: `update_record()`
(`scripts/exhibition_identity_editor.py`) rejects any edit payload that touches either
field, the same way it already rejects touching `exhibition_id` or stored `slugs`. A
whole-registry orphan scan (`_scan_for_orphaned_idempotency_fields()`) now also catches a
record carrying exactly one of the two fields, even when that record is unrelated to the
`create_request_id` currently being resolved.

**Second HOLD-fix correction (ChatGPT review of commit 0c92a77):** two bugs survived the
first fix. (1) `authorize_create` was checked with bare truthiness (`if not
authorize_create`), so a caller accidentally passing the *string* `'false'` -- truthy in
Python -- would have been treated as authorized. Fixed: `authorize_create` is now
strictly type-checked to be the literal boolean `True` or `False`; any other value
(`'false'`, `'true'`, `1`, `0`, `None`, ...) raises `InvalidCreateRequestError` rather
than being coerced one way or the other. (2) The orphan scan compared two *validity*
booleans (`_is_valid_fingerprint(key) != _is_valid_fingerprint(fingerprint)`), which
conflated "field absent" with "field present but malformed" -- both produced `False`, so
a record where BOTH fields were present-but-invalid (e.g. an int instead of a string)
looked identical to a record where both were legitimately absent, and silently escaped
detection. Fixed: the scan now checks raw presence (`is not None`) independently of
well-formedness, so "both present" always gets validated regardless of whether either
value happens to be malformed. While fixing this, well-formedness itself was tightened:
`create_request_id` must be non-whitespace-only (a `"   "` key no longer slips through as
"non-empty"), and `create_request_fingerprint` must match the exact SHA256 hex-digest
shape (`^[0-9a-f]{64}$`) `_fingerprint_fields()` always produces, not merely "is a
non-empty string". The scan also now detects any `create_request_id` shared by two or
more records ANYWHERE in the registry, regardless of whether either matches the key the
current request happens to be resolving -- not only a duplicate against the
current-request's own key.

**Do not expand scope:** this fix deliberately does NOT attempt to additionally detect
"both idempotency fields removed together" as some new capability. A record with both
fields legitimately absent (never had idempotency metadata -- e.g. a record from the
legacy path, or from before this increment existed) is, and must remain,
indistinguishable from one where both were stripped together after the fact; that is an
acknowledged limitation, not something this layer claims to solve. Provenance (who/what
process actually originated a create) remains entirely separate and unimplemented, same
as before this fix.

**Legacy path stays fenced from any future production pilot.** `add_exhibition_legacy()`/
`build_add_mutate_legacy()` (`scripts/exhibition_identity_lifecycle.py`) exist only to
preserve today's simple-manual-entry behavior inside this research/scratch pipeline's own
tests and dry-run scenarios. Neither this legacy path nor the safe idempotent path is a
sanctioned entry point for any future production identity pilot by virtue of existing
here. Promoting either one to write the real `exhibition_identity_registry.json`, to be
reachable from a registered route, or to run under any production cron/workflow requires
its own separate, explicit owner review and approval -- nothing in this document or the
code it describes pre-authorizes that.

**What this detection is, and is not:** the corruption checks above catch specific,
structurally-recognizable shapes (a malformed, non-SHA256-shaped, or missing fingerprint;
a whitespace-only or otherwise malformed key; more than one record anywhere in the
registry sharing a key; a record carrying exactly one of the key/fingerprint pair). This
is **not** independent, out-of-band
provenance verification, and cannot detect corruption that happens to still look
internally consistent (e.g. a fingerprint recomputed to match tampered fields, or a
valid-looking key/fingerprint pair copied onto the wrong record). See "Minimal next
increment: durable source authorization" below for what closing that gap would require.

**Mechanism 2's full provenance metadata (which process/job/workflow run initiated a
request; a stable triggering-source identifier) and mechanism 3 (fail-closed handling
for a record that already exists but lost its `exhibition_id`) remain PROPOSAL ONLY,
unimplemented** -- see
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
- **Retention: durable for the lifetime of the record, never expired.** An earlier draft
  of this document framed idempotency-key expiry/pruning as an open mitigation for
  unbounded growth risk. Per the HOLD-fix review: durable retention for the full
  lifetime of the identity record is preferred over any expiry policy, because expiry
  reintroduces exactly the hazard idempotency exists to prevent -- a key that "expires"
  and is then reused (intentionally or by a retrying caller that waited too long) can
  mint a duplicate for what the caller still considers the same logical request. The
  implemented version reflects this: `create_request_id`/`create_request_fingerprint`
  are stored as ordinary fields on the record itself, so they live exactly as long as
  the record does -- there is no separate TTL, no pruning job, and none should be added.
  Unbounded growth is two short string fields per record, not a side-index that grows
  independently of the registry; this is an accepted, bounded cost, not an open risk to
  mitigate later.
- Corruption/loss handling (if the mapping is lost or inconsistent, the system must fail
  closed to "ambiguous, do not create" rather than silently minting) -- implemented, see
  `CorruptIdempotencyRecordError` and the HOLD-fix correction above.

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

### 2a. Durable creation evidence as the sole create gate (PROPOSAL ONLY, 2026-12-05, no code, no backfill)

A first draft of this section (now superseded, kept out of this file's history only
via normal git history, not restated here) made a mistake flagged on review: it
treated "no legacy-key match found against the registry" as sufficient, on its own,
to authorize a create. That is backwards. **Absence of a match is not evidence of
newness** -- it only means detection (2b below) found nothing suspicious; it says
nothing about whether the submission is genuine, verified, or authorized. The
corrected design separates these two questions completely and gives detection zero
authority over the create decision:

1. **The only thing that may authorize a create is independent, durable creation
   evidence**, extending mechanism 1's already-implemented `create_request_id` /
   `create_request_fingerprint` rather than introducing a parallel, weaker channel:
   - An **immutable submission ID**, assigned once, at the moment a human reviewer
     verifies a specific submission (e.g. a GitHub Issue number, or a dedicated review
     ticket ID minted by the review tool itself) -- never derived from the row's own
     content (`museum`/`title`/`dates`), because those are exactly the mutable fields
     an ordinary edit changes. A legacy key is a *detection* signal (2b), never an
     *identity* key.
   - A **verified human approval record bound to the exact payload**: the approval
     must carry a content fingerprint (e.g. a SHA-256 of the canonicalized row) of
     precisely what was approved. If the row's content differs from that fingerprint
     at create time -- even by one field -- the binding is broken and the create must
     fail closed, not proceed on a stale approval for different content.
   - Both fields travel with the record, immutable once set, same protection class
     `exhibition_identity_editor.py:update_record()` already gives `slugs`.
2. **No match and a match are evaluated identically by the create gate**: neither
   detection outcome (2b) grants or denies a create by itself. A row with a verified,
   payload-bound submission ID is eligible for create *regardless* of whether
   detection also flagged it as resembling an existing record -- detection's only job
   in that case is to attach a warning to the human review step, not to block or wave
   through the create automatically either way.
3. **Ambiguous or missing evidence fails closed, unconditionally.** No submission ID,
   no approval record, a fingerprint mismatch, or a corrupt/unreadable evidence
   record all route to the same `pending_review` state mechanism 3 already defines --
   never a silent create, never a silent reject, never an inferred approval.
4. **This proposal does not backfill, and must never be used to backfill.** It governs
   only new submissions arriving through this gate going forward. It creates no
   mechanism, script, or code path to retroactively assign `exhibition_id` to any of
   the currently-unidentified rows already in `manual_exhibitions.json` (177 at last
   count, reconfirmed 2026-12-05) -- that is backfill, explicitly out of scope for
   this design, and remains its own separate, future, explicitly-reviewed decision if
   ever proposed at all.
5. This is still **not** signed/cryptographic provenance (full mechanism 2's
   verifiable/signed origin remains its own larger, separate proposal); it is a
   structured, fail-closed-*validated*, payload-bound human approval record, stored
   immutably -- stronger than a self-reported `source` field, weaker than cryptographic
   signing.

### 2b. Stripped-ID / resemblance detection -- informational only, never a create gate (PROPOSAL ONLY, 2026-12-05, no code)

Renamed and demoted from an earlier draft's "3a," per the correction above: this
mechanism exists only to flag a row for a human reviewer's attention, never to decide
anything about create eligibility on its own (see 2a.2).

1. For every row lacking a verified submission ID (2a), compute two comparisons
   against the registry, surfaced to the human reviewer, never consumed
   automatically:
   - **Exact legacy-key match**: `(museum, title_zh or title_en, dates)` equals an
     existing registered record's own stored legacy key exactly -- the same key
     `sync_exhibition_identity_registry.py` and `archive_expired.py` already use for
     dedup. Labeled for the reviewer as `"exact_match_candidate"` -- a hint that this
     might be a stripped-ID resubmission, not a determination that it is one.
   - **Fuzzy content match**: same `museum`, overlapping date range, and a title
     similarity above a conservative fixed threshold against some registry record
     with a *different* legacy key -- labeled `"fuzzy_match_candidate"`. Catches the
     case where a stripped ID coincided with a hand-edited title/dates.
2. Neither label authorizes, denies, or auto-attaches anything. A fuzzy match is never
   auto-reattached or auto-merged (issue #102's own "no fuzzy auto-merge" requirement),
   and -- per the 2a correction -- neither is an exact match: the *only* path to a
   mint is 2a's independent creation evidence, which a human reviewer supplies
   deliberately, informed by (but not bound by) whatever this detection step surfaces.
3. Proposed scratch characterization (not implemented this round, no code in this PR):
   a pure function `(candidate_row, registry_legacy_index, registry_fuzzy_index) ->
   label`, tested only against toy in-memory fixtures (mirroring
   `test_stable_key_orphaning_scratch.py`'s pattern), never reading or writing
   `exhibition_identity_registry.json` or `manual_exhibitions.json`, and never wired
   into any writer. Building and wiring this, and 2a's evidence gate, is explicitly
   separate, future, owner-reviewed work -- this section proposes algorithms, not an
   implementation.

**Neither 2a nor 2b mints, writes, modifies, or backfills any real identity record.
Both are proposals only, added at the explicit request of issue #102's follow-up
instruction; no code accompanies either in this change. 2a is a correction of an
earlier draft of this same section flagged on review -- that earlier framing (no
match implies eligible for create) must not be reintroduced in any future
implementation of this design.**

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

## Minimal next increment: durable source authorization (PROPOSAL ONLY -- not implemented)

`authorize_create=True` (implemented) answers "did the caller assert this create is
intentional?" It does **not** answer "can we verify *where* or *who* this request
actually came from?" -- it is a boolean the caller controls entirely; nothing checks that
the caller is who or what it claims to be. This gap is explicitly still open, same as
mechanism 3 below. A minimal next increment, smaller than full mechanism 2, could be:

- A caller-supplied, structured `source` field alongside `create_request_id` -- e.g.
  `{"kind": "manual_submission_review" | "ci_backfill" | ..., "reference": "<stable
  identifier of the triggering document, e.g. a GitHub Issue number or
  manual_exhibitions.json row index>"}` -- stored on the record next to
  `create_request_id`/`create_request_fingerprint`, with the same immutability
  protection.
- At minimum, this would require the field to be present and structurally valid (fail
  closed if missing/malformed) before authorizing a mint -- a straightforward extension
  of the existing default-deny pattern, no new mechanism.
- Full mechanism 2 (verifiable/signed provenance, not just a self-reported `source`
  field with no verification) is a materially larger increment and is NOT what this
  minimal proposal covers; it would need its own separate design and approval.
- This minimal increment does not, by itself, close mechanism 3 (stripped-ID
  re-minting): a `source` field only describes a genuinely-new create's origin, it does
  not help detect whether a "new" create is actually a disguised re-submission of a
  record that already existed and lost its `exhibition_id`. Mechanism 3's `pending_review`
  design above remains the proposed answer to that, still unimplemented.

**This section is a proposal only.** No code implementing it is included in this PR or
any prior one. Provenance metadata and stripped-ID re-mint detection both remain fully
open; nothing in this increment should be read as having solved either.

## Explicitly out of scope for this document

- No code implementing any of the above is included in this PR or any prior one.
- No change to the real `exhibition_identity_registry.json`, its daily-cron writer
  (`sync_exhibition_identity_registry.py`), or `scripts/exhibition_public_routes.py`.
- No decision here resolves which of the two writer mechanisms described in prior
  `docs/ai-handoff/CURRENT.md` entries should ultimately own idempotency-key storage;
  that is a separate, still-open architectural question this document does not answer.
