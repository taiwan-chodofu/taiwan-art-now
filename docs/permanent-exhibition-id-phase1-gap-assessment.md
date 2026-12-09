# Permanent exhibition ID — Phase 1 gap assessment (read-only, no code)

Status: **read-only investigation only.** No runtime code, no real ID
minting/backfill, no migration, no merge, no deployment, no settings or
infrastructure change, no paid calls, no new repo. Written in response to the
owner-approved "Phase 1 only" directive (2026-12-09), which keeps the #157/#159
STOP fully in force and asks for a bounded gap assessment reusing the existing
#102 contracts and `docs/permanent-exhibition-id-minimal-design.md`.

## SHA discrepancy, checked independently

The directive flagged that GitHub shows `690e1df` for
`research/identity-creation-evidence-gate`, not `8888b2a`. Checked directly
(`git ls-remote` + `git log`): this is correct, but it is not new #157 work —
`690e1df` is a merge commit ("Merge remote-tracking branch 'origin/main' into
research/identity-creation-evidence-gate", 2026-12-09T15:53:19+09:00) that
only brings in `main`'s routine "Auto-archive expired exhibitions" bot commit
(`1148e97`). Its parent is `8888b2a`, which remains the last substantive
commit on this branch. **No new #157 feature work exists past `8888b2a`; the
STOP has not been violated.** Both branches are otherwise untouched: `254b7cd`
(#159) is unchanged.

## 1. What already works vs. what's missing

**Already built (scratch-only; never touches the real registry/app):**
- Identity contract and bootstrap: `exhibition_identity_registry.json` holds
  155 UUIDv4 records, bootstrapped once (`e04d9b1`), verified byte-identical
  post-PR #147 merge.
- Writer retirement: `sync_exhibition_identity_registry.py` sets
  `WRITER_RETIRED = True` and raises rather than writing; its GitHub Actions
  workflow has both its schedule trigger/commit-push step removed in YAML and
  is separately `disabled_manually` via the API.
- A substantial existing pipeline: 16 scripts (bootstrap, editor, migration,
  dry-run pipeline, commit-with-retry, snapshot, transaction, eligibility,
  preview/rendering, SEO, audit, an opt-in route blueprint) and 30+ dedicated
  test files already implement and characterize this pipeline's behavior —
  all against disposable scratch git repos, never the real registry.
- Idempotency (mechanism 1 of `docs/exhibition-identity-idempotency-design-proposal.md`):
  `create_request_id`/`create_request_fingerprint`, default-deny
  `authorize_create`, corruption/orphan detection — implemented and tested,
  scratch-only.
- A public route (`scripts/exhibition_identity_routes.py`, `/exhibition/id/<id>`):
  exists as an **opt-in Blueprint factory, explicitly "Not registered in
  production app."**

**Missing:**
- Any mechanism currently authorized to write a new ID into the real registry
  — not reinstating the retired writer; this is a deliberate gap.
- Durable creation-evidence/authorization (idempotency doc sections 2a/2b) —
  proposal only, no code.
- Provenance/source-of-request metadata (idempotency doc's "minimal next
  increment") — proposal only, no code.
- Verified historical legacy-URL alias evidence — not collected (see §4).
- Production route registration for `/exhibition/id/<uuid>` — code exists but
  is unregistered/opt-in.

## 2. Smallest change set for new editorial submissions (no crypto, no separate infra)

The idempotency design doc already names the smallest viable next increment
("Minimal next increment: durable source authorization"), and nothing
narrower is needed:

- Add one caller-supplied, structured `source` field (`{"kind": ..., "reference": ...}`,
  e.g. a GitHub Issue number) alongside the already-implemented
  `create_request_id`, with the same immutability protection. Fail closed
  (refuse to create) if the field is missing or malformed.
- Pair it with an ordinary, non-cryptographic human approval step: a specific
  person reviews a specific submission and sets `authorize_create=True` with
  that `source` reference recorded. No signing, no checkpoint chain, no second
  repository — just a deliberate, recorded human action, reusing the
  already-implemented default-deny gate.
- **Estimated files**: `scripts/exhibition_identity_lifecycle.py` (extend the
  create path with the `source` field + validation), `scripts/exhibition_identity_editor.py`
  (immutability protection for the new field, mirroring existing `slugs`/
  `create_request_id` protection), one new thin "real-write" entry-point
  script separate from the retired cron (run deliberately per approved
  submission, not scheduled), plus tests mirroring the existing idempotency
  test file's pattern.
- **Estimated effort**: small. Most of the hard logic (idempotency, fail-closed
  defaults, orphan/corruption detection) is already built and tested; the net
  new work is the `source` field and the deliberate entry point. Given this
  project's own convention of heavy characterization-test coverage per
  increment (most of the effort in every prior round went to tests, not the
  feature itself), a rough order of magnitude is a small, single-increment
  change — not a new subsystem.
- **User impact**: none on its own. No existing exhibition's ID, URL, or
  saved/visited record changes. Nothing runs automatically; the real-write
  entry point only does anything when a human deliberately invokes it for one
  specific, already-approved submission. Still requires its own separate,
  explicit owner approval before implementation, per the owner's standing
  rule for this pipeline.

## 3. want/seen `stable_key` verification, and the "positional" description

Checked directly in `app.py` (`_stable_key()`, line 355): the key is
`museum_id + title + start_date` — **content-derived, not positional.** It
falls back to `museum_id + title` only when no parseable start date exists.
The function's own docstring documents a known, already-acknowledged
limitation: the end date is deliberately excluded (so a later date correction
to the same exhibition doesn't fracture its saved/visited record), and it
references `docs/ai-handoff/DECISIONS.md` (2026-11-26, "stable_key is not yet
safe...") for the acknowledged no-date-fallback collision risk.

This is the same category of fragility the idempotency doc already flagged
for `sync_exhibition_identity_registry.py`'s own matching key: a
content-derived key changes when the underlying content (title, date) is
edited, which can silently detach a saved/visited record from its exhibition.
This is a real, pre-existing, already-documented risk, not a new finding — and
it is exactly why `exhibition-identity-contract.md`'s phase 3 requires
want/seen migration to the permanent UUID to be its own separately-approved
step, after the identity rollout itself is stable.

**Correction**: any description of this key as "positional" is inaccurate — it
is content-derived. I did not open, comment on, or modify GitHub issue #146 —
per the standing instruction to leave that issue untouched. If #146's own text
currently calls this key "positional," correcting that text is the owner's
call to make, not something done unilaterally here.

## 4. Historical URL reconstruction vs. new stable URLs — kept separate

Already investigated in `docs/permanent-exhibition-id-minimal-design.md`'s
evidence-collection section: no positional history is stored in the registry,
no sitemap history is kept in git, and an external Wayback Machine check was
inconclusive (service unavailable at check time).

**New angle checked this round**: could git history of
`manual_exhibitions.json` (370 commits) plus actual deployment timing recover
past ordinal mappings? In principle, replaying each commit and computing
per-museum ordinal positions at that commit would produce a timeline of "this
exhibition held position N as of commit C at time T." The missing piece is
knowing which commit was actually *live* in production at a given real-world
moment — Render's deployment history is external to this repo and was not
queried in this read-only pass (no credentials here for it). Without that
cross-reference, a git-only reconstruction describes what the file looked
like, not what URL a real visitor or search engine actually saw — the same
gap `exhibition-identity-cutover-gates.md` already names ("historical alias
evidence not collected; current data cannot prove past ordinal meaning").
Obtaining Render's own deploy-time history (if still retained) would be the
next concrete, bounded, still-read-only step.

Per the existing contract, this is correctly **not** a blocker for new IDs:
new editorial submissions get a new permanent ID going forward regardless of
whether any historical URL is ever successfully mapped. An old URL with no
recovered mapping stays unredirected — the designed fail-closed outcome.

## 5. Cutover requirements that can be simplified, plus focused tests/rollback

From `exhibition-identity-cutover-gates.md`'s 6-step sequence, steps 2
(shadow read-only registry comparison) and 3 (staging review of stable
detail/venue/OG routes) do not depend on any real-write mechanism existing —
they can run entirely against the frozen 155-record registry as it is today,
and are already low-risk/read-only. Steps 4 (public URL release, verified
aliases only) and 6 (user-data migration) stay correctly gated behind
per-record evidence, not an all-or-nothing blocker — per §4, most exhibitions
may never get that evidence, and that's an acceptable, designed outcome, not
a reason to block everything else. Step 5 (coordination with PR #87, no two
writers) is unaffected by this proposal.

**Focused acceptance tests for the §2 minimal increment** (narrower than the
idempotency doc's full existing list, which already covers retry/concurrency/
corruption):
1. A submission with a valid `source` field + explicit human approval mints
   exactly one ID.
2. Replaying the same submission returns the same ID, never a second one.
3. A submission with a missing/malformed `source` field fails closed to
   `pending_review`.
4. The `source` field is immutable once set, mirroring existing protection for
   `create_request_id`/`slugs`.
5. A whole-registry scan still flags any record with the field missing,
   malformed, or duplicated.

**Rollback**: unchanged from the existing design — disable the new,
separate write entry point (not a modification to the retired cron), confirm
no existing record lost its `exhibition_id`, restore from the verified
pre-increment backup only if the registry itself were found corrupted (not
expected, since this increment only ever adds new records, never rewrites
existing ones).

## Explicitly out of scope / not performed

- No runtime code, no real ID minting or backfill, no migration, no merge, no
  deployment, no settings change, no paid API calls, no new repository.
- #157 (`research/identity-creation-evidence-gate`) and #159
  (`docs/identity-owner-approval-options`) were not modified — only read for
  the SHA-discrepancy check above.
- GitHub issue #146 was not opened, commented on, or modified.
- Explicit owner approval is required before any of §2's or §5's proposed
  changes are implemented.
