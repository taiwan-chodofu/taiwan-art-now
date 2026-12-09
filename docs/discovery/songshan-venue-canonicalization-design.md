# Songshan Airport venue-id canonicalization — design (deferred)

> Scratch/design only. No `museums_master.json`/`manual_exhibitions.json`/`archive.json` write. No merge, no PR. Owner-approved directive: "Songshan airport: separate draft PR or scratch design, prefer songshanairportgallery metadata but choose canonical ID only after reference/history audit; preserve ssairport old URLs and stable keys, no deletion or inferred redirects, verify physical subspace and official evidence, test user want/seen and ordinal mappings. If compatibility cannot be guaranteed defer retirement."

## 1. Background

`research/exhibition-identity-inventory-655-recalc` @ `d562a78` found `ssairport` and `songshanairportgallery` resolve to identical coordinates (25.0675657 / 121.5526993, 7 decimal places) and the same street address written two ways — same physical venue, duplicate master record.

## 2. Canonical-ID audit (not just the owner's stated preference)

| | `songshanairportgallery` | `ssairport` |
|---|---|---|
| First introduced | `00fccb353` 2026-10-06 ("5 new venues from batch 2 of artemperor.tw cross-reference") | `41f997221` 2026-11-17 ("artemperor.tw sweep part 1") — **42 days later** |
| Exhibitions attached | 2 (1 current in `manual_exhibitions.json[126]`, 1 archived in `archive.json[319]`, distinct show, 2026.08.05–10.30) | 1 (the duplicate itself, `manual_exhibitions.json[69]`) |
| `museums_master.json` metadata | Full: real `url` (`tsa.gov.tw`), real `hours` (zh/en/ja), descriptive name "Taipei Songshan Airport Culture Gallery" | Thin: empty `url`, empty `hours`, name describes the terminal/floor rather than the gallery |
| Already-minted identity (`exhibition_identity_registry.json`, bootstrapped #102/#108) | `8983d087-5576-4d42-94b6-5d82b0650763` | `9bf3c9fa-1a8d-47c4-a372-1eb7fd78c0d8` — **a second, independent UUID already issued for the same real exhibition** |

**The audit supports the owner's stated preference, with evidence, not just by default**: `songshanairportgallery` is the older id (by 42 days), has strictly more history (2 exhibitions vs. 1, including one `ssairport` has no equivalent of), and has materially richer official metadata. `ssairport` was created later by an independent data-entry pass (the 2026-11-17 artemperor.tw sweep) that evidently did not cross-check against the existing venue, and carries no information `songshanairportgallery` lacks.

**New complication found during this audit, not in scope of the original finding**: both ids already have a real `exhibition_id` minted in `exhibition_identity_registry.json` for what is the same real exhibition (`療癒停靠站` / "Healing Stopover", 2026.11.01–2027.01.31). This is a second, independent duplicate-identity problem layered on top of the venue-duplicate problem — see §5.

## 3. Physical-subspace re-verification

Re-checked independently of the coordinate match alone: both records' `address`/`hours` fields describe the same single location — "departure hall" / "international terminal, departure hall 2F" past airport security — consistent with Taipei Songshan Airport having one public art/culture gallery space in its departure area (per `songshanairportgallery`'s own `url: https://www.tsa.gov.tw`, the airport's official domain). No evidence of two distinct physical gallery spaces was found; `ssairport`'s own address field is a less-complete restatement of the same place, not a different one. **Confirms, independently, the original coordinate-based finding: one physical venue, two master records.**

## 4. Preserve-old-URLs requirement — confirmed as a REAL, not hypothetical, break

Per Gate 4 in `docs/exhibition-identity-cutover-gates.md` ("only verified historical aliases may redirect. Do not infer past identity from current ordinal. Keep old routes and rollback available"), this design must not silently delete `ssairport` or auto-redirect its URLs. Two concrete compatibility breaks were proven with real code execution (not just reasoning) in `tests/test_songshan_venue_canonicalization_compat_round1.py`:

1. **`_stable_key()` embeds `museum_id`** (`app.py:355`). Changing an exhibition's `museum` field from `ssairport` to `songshanairportgallery` changes its stable key (`ssairport__療癒停靠站__20261101` → `songshanairportgallery__療癒停靠站__20261101`). Any user's want/seen `localStorage` entry recorded under the old key would silently stop matching post-consolidation — confirmed by direct test of the real `app._stable_key()`.
2. **`/exhibition/<museum_id>/<idx>` has no fallback** (`app.py:1705`). It filters live by `ex.get("museum") == museum_id` with zero alias lookup. A naive consolidation (remove `ssairport` from `museums_master.json`, rewrite its exhibition's `museum` field) makes `/exhibition/ssairport/0` 404 — confirmed by a real Flask test-client request against the real route, before/after.

### Proposed compat design (NOT implemented)

An explicit, hand-curated `LEGACY_VENUE_ALIASES = {"ssairport": "songshanairportgallery"}` map (this specific pair only — never inferred/auto-generated from any heuristic), consulted in two places:
- `exhibition_detail()`: if `museum_id` is a known legacy alias and direct lookup finds nothing, resolve against the canonical id's exhibition list instead, but preserve the OLD `museum_id` in the rendered URL/canonical tag only if genuinely still distinct content — otherwise serve under the canonical id and emit a `rel=canonical` pointing to the canonical URL (consistent with this project's existing canonical/hreflang conventions from the SEO-hygiene work).
- Client-side want/seen migration: a one-time, explicit key-rewrite pass (same pattern already used for the pre-existing `museum_name_to_id` localStorage migration at `app.py:713`) that, on load, checks for any stored key beginning with `ssairport__` and copies it to the `songshanairportgallery__` equivalent (additive, never deleting the old key, so a rollback stays possible).

This was designed but **not implemented or tested end-to-end** this round — see §6.

## 5. Dual-minted-identity complication (new finding, blocks retirement on its own)

Both `ssairport`'s and `songshanairportgallery`'s copies of the same real exhibition already have independently-minted, real `exhibition_id` UUIDs in the bootstrapped registry. This project's own inventory-workstream policy (`research/exhibition-identity-inventory-655-recalc`) requires ≥2 corroborating signals and explicit verification before merging identity, and quarantines ambiguous/conflicting IDs rather than auto-resolving them. Two already-real, already-issued IDs for one exhibition is exactly that quarantine case — resolving it is an identity-merge decision, not a venue-data decision, and is outside this design's scope to decide unilaterally.

## 6. Recommendation: DEFER retirement

Compatibility cannot yet be guaranteed:
- The alias/compat-layer design in §4 is a proposal only — not implemented, not tested end-to-end (the scratch tests in §4 prove the *break*, not that a fix works).
- §5's dual-minted-identity conflict has no resolution policy decided yet.

**Recommend**: do not retire/consolidate `ssairport` yet. Next steps, in order, before any real consolidation: (a) owner decision on which of the two already-minted `exhibition_id`s (if either) is canonical, or whether both are quarantined pending a fresh decision; (b) implement and test the alias/compat layer from §4 for real (server-side fallback route + client-side key migration), including a rollback drill; (c) only then perform the actual `museums_master.json` edit, as its own reviewed, non-draft change.

## 7. Test results

`tests/test_songshan_venue_canonicalization_compat_round1.py` — 2/2 passing:
- `test_stable_key_changes_when_museum_id_changes` — confirms break #1.
- `test_old_ordinal_url_404s_after_naive_consolidation` — confirms break #2 (before: 200; after a simulated naive consolidation: 404; canonical id's own URL: still 200).

No production/data-file writes. No regression check against the full suite was run this round (this branch adds one new, isolated test file and two new docs; no existing code was touched).

## 8. Owner-approved dual-UUID policy — design + scratch prototype (quarantined, not applied)

The owner approved the SHAPE of a policy for §5's dual-minted-identity conflict, and authorized building/testing a prototype of it. This is a separate decision from applying it to real data — see `approval_status` below.

### 8.1 Policy

- **Both already-issued UUIDs are preserved forever.** Neither `8983d087-5576-4d42-94b6-5d82b0650763` (`songshanairportgallery`) nor `9bf3c9fa-1a8d-47c4-a372-1eb7fd78c0d8` (`ssairport`) is ever retired or deleted.
- `songshanairportgallery`'s UUID is **canonical** — per §2's audit (older id, more history, richer official metadata).
- `ssairport`'s UUID is an **alias** pointing to the same real, independently-verified exhibition.
- The relation carries an explicit `AliasProvenance` record (`scripts/songshan_dual_identity_prototype.py`): when established, what evidence/audit it rests on, and an `approval_status` field. That field is deliberately `"quarantined_pending_owner_approval"`, **not** `"owner_approved"` — the owner approved what the policy should look like and authorized this prototype; applying it to the real registry/data files is a separate, later decision this round does not make.

### 8.2 Scratch prototype (`scripts/songshan_dual_identity_prototype.py`, `tests/test_songshan_dual_identity_prototype_round2.py`)

Real working code and tests, exercised against synthetic records standing in for `exhibition_identity_registry.json` and a user's want/seen `localStorage` bucket — **no real data file is read or written anywhere in this module or its tests.**

1. **Exact historical ordinal mapping, no inferred redirects** — `build_ordinal_mapping()` derives `(museum_id, idx) -> exhibition_id` purely from one real, already-recorded snapshot's own order (the same ordering `app.py`'s route uses), and never fabricates an entry for a pair that was not actually observed. 2/2 tests passing.
2. **Idempotent, lossless stable-key want/seen migration** — `migrate_want_seen_keys()` is additive only: never drops the legacy key, never overwrites an existing, different canonical-key value, and running it twice on its own output is byte-for-byte identical to running it once. Tested against a realistic synthetic dataset including unrelated keys. 4/4 tests passing.
3. **Both UUIDs resolve to the same verified exhibition** — `DualIdentityRegistry.resolve()` returns the one real exhibition record for either id once the relation is added, while both ids remain independently present in the registry (neither is deleted). 3/3 tests passing.
4. **No cycles or reuse** — `add_relation()` rejects a direct 2-cycle, a chained alias-of-an-alias, and reusing an already-aliased-away id for a different canonical (`AliasCycleError`/`AliasReuseError`); re-adding the identical relation is an idempotent no-op, not an error. 4/4 tests passing.
5. **Rollback** — `rollback_migration()` cleanly restores the exact pre-migration state (migration is purely additive, so rollback is just discarding what it added) and raises if the lossless invariant was ever violated. 2/2 tests passing.

**Test results**: 17/17 passing (`py -m pytest tests/test_songshan_dual_identity_prototype_round2.py -v`). Full-suite regression check (`py -m unittest discover -s tests`): 560 run, 11 errors (all pre-existing `ModuleNotFoundError: fcntl` on Windows — the same pre-existing Windows limitation flagged in every prior round, not a regression from this change), 18 skipped — identical baseline to before this round's 2 new files were added.

**Still not done, by design**: this prototype is not wired into `app.py`, `scripts/exhibition_identity.py`, or any production route; the real `exhibition_identity_registry.json`/`museums_master.json`/`manual_exhibitions.json`/`archive.json` are untouched. §4's server-side-fallback-route-plus-client-side-migration design is still the plan for the *application* layer once the owner separately approves real application — this round only builds and proves the *identity-relation* layer underneath it.
