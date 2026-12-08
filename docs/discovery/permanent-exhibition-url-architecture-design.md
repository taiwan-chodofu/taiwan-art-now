# Permanent exhibition URL architecture — design (P1.5, 2026-12-08 TAN sprint)

Status: **research / proposed, not applied**. No production route, redirect, or
data write happens because of this document. Scope: decouple an exhibition's
public URL from its venue-relative ordinal position (`idx`), consistent with
the production HOLD on minting real identities and with the existing
identity-registry effort (PR #157 family, `WRITER_RETIRED` gate).

## 0. Owner approval (2026-12-08, same-day follow-up)

The owner has **explicitly approved the §2 deviation**: parallel UUID routes
alongside the existing ordinal route, with no inferred historical redirect,
is the accepted design — not the literal "redirect/alias layer" originally
relayed. Nothing in §§1–6 below changes as a result; this section records
the approval and adds the one new binding rule that came with it:

**Activation-gate rule for `sitemap.xml`:** `sitemap.xml` (`app.py:sitemap_xml()`,
~line 2816) must continue enumerating only the current `/exhibition/<museum>/<idx>`
ordinal URLs exactly as it does today. It must **not** be switched to list
identity (`/exhibition/id/<exhibition_id>/<slug>`) URLs now, or as part of
this round. That switch — named only as a future recommendation in §4 — may
happen only after real exhibition-identity issuance is actually activated
(i.e. after the still-pending production-acceptance gate for the PR #157
family is cleared, not before). This round does not touch `app.py`'s
`sitemap_xml()` in any way; §5 below adds tests proving the identity route's
addition doesn't implicitly change what `sitemap_xml()` emits.

Builds directly on prior work in this repo rather than re-designing from
scratch:
- `docs/discovery/dedup-winner-selection-vs-ordering-investigation.md`
  (branch `research/dedup-winner-vs-ordering-separation`, commit `304b0ce`) —
  characterizes *why* ordinal URLs shift: `scraper._dedup_exhibitions` uses
  one sort key for both duplicate-winner selection and output order.
- `tests/test_ordinal_url_identity_risk.py` — characterizes the archive-driven
  idx-reassignment case specifically.
- `docs/exhibition-identity-contract.md`, `docs/exhibition-identity-cutover-gates.md`,
  `docs/exhibition-public-url-contract.md`, `scripts/exhibition_public_routes.py`,
  `scripts/exhibition_public_url.py`, `scripts/exhibition_identity.py`,
  `scripts/exhibition_identity_migration.py`, `scripts/audit_exhibition_identity.py`
  — an already-built, already-gated identity + permanent-URL scheme from the
  earlier PR #102 line of work. This document adopts that scheme rather than
  inventing a second one, and adds the piece it didn't yet have: a
  regression-test proof that the scheme survives realistic data edits, plus
  an explicit reconciliation with this sprint's "redirect/alias layer"
  phrasing against that scheme's existing, deliberately stricter governance.

## 1. The URL scheme

**Already built, not reinvented.** The permanent address for an exhibition is:

```
/exhibition/id/<exhibition_id>/<slug>?lang=zh|ja|en
```

(`scripts/exhibition_public_url.py:public_path`), served by
`scripts/exhibition_public_routes.py:public_blueprint`, backed by
`scripts/exhibition_identity.py:IdentityRegistry` keyed on `exhibition_id`
(a UUIDv4, assigned once, never regenerated from title/date/URL/venue/ordinal
— `scripts/exhibition_identity.py:valid_id`, `docs/exhibition-identity-contract.md`).

This **coexists with, does not replace**, the current production route:

```
/exhibition/<museum_id>/<idx>            (app.py, line ~1705)
/og-image/exhibition/<museum_id>/<idx>   (app.py, line ~1886)
```

Both routes can be registered in the same Flask app simultaneously. The
identity route is additive. Nothing about the ordinal route's matching,
rendering, or behavior needs to change for the identity route to exist.
Today the identity blueprint still forces `X-Robots-Tag: noindex` and
`Cache-Control: no-store` (research-only, per the existing contract) — this
document does not propose lifting that; doing so is a separate, later,
explicitly-gated decision.

## 2. Backward compatibility — not a redirect layer

The sprint instruction (as relayed) asked for "a redirect/alias layer: old
idx-based URL → resolves via a lookup table to the new permanent URL."
Read literally and implemented as a blanket rule, this would mean: for every
currently-live `/exhibition/<museum>/<idx>`, infer which exhibition
identity it "really" points to today, and 302 it to the identity URL.

That is **exactly the move this project's own governance already forbids**:

- `docs/exhibition-identity-cutover-gates.md`, Gate 4: *"Do not infer past
  identity from current ordinal... only verified historical aliases may
  redirect. Keep old routes and rollback available."*
- `docs/exhibition-identity-production-acceptance-plan.md`: *"No historical
  ordinal redirects without evidence."*

The reason this restriction exists is concrete, not theoretical — see §3
below: a nontrivial number of real `(museum, idx)` slots today are
genuinely ambiguous (could map to more than one real exhibition depending on
*when* you ask), and some have no sane mapping at all once the record that
occupied that slot is archived. Inferring a redirect target from "whatever
occupies that slot right now" would silently send an old bookmark/shared-link
to the *wrong* exhibition, with no way to tell the difference from a correct
resolution.

**Design decision:** backward compatibility is "do no harm," not "redirect
everything":

1. **Old routes are left completely untouched.** `/exhibition/<museum>/<idx>`
   keeps serving exactly as it does today, including its pre-existing,
   separately-documented ordinal-shift risk (`test_ordinal_url_identity_risk.py`).
   This is an accepted, already-known, separately-scoped limitation — not
   something this document's scope fixes.
2. **New identity routes are added in parallel**, resolving by
   `exhibition_id`, immune to reordering/dedup/archiving by construction
   (proven in §5).
3. **True legacy→identity aliasing is evidence-gated, not inferred**, using
   the already-implemented `scripts/exhibition_identity_migration.py:resolve_legacy`:
   a legacy path resolves to an identity *only if* every piece of evidence
   mapped to it agrees on exactly one `exhibition_id` and each piece of
   evidence is independently `verified=True` with a recorded `source`.
   Otherwise it resolves to `"ambiguous_or_unverified"` — never guessed.
   Turning *this* into live 302s for old URLs is Gate 4's "separate approved
   public URL release" step — a distinct, later, explicitly-approved rollout,
   not something this document activates.

So: directive point 2 is satisfied in spirit (old URLs keep working, a
lookup-table-backed new URL exists) but not in its literal "blanket redirect"
form, because the literal form would violate this project's own stricter,
already-adopted safety rule. This is flagged here rather than silently
implemented either way.

## 3. Concrete ambiguous historical URLs (real data, not hypothetical)

Ran `scripts/audit_exhibition_identity.py` against the current
`manual_exhibitions.json` on `origin/main` (190 rows, commit `bb11e3d`).
`shared_urls` groups — rows whose `link` collides — are the direct evidence
for why an idx→identity inference would be unsafe:

| Group | museum(s) | shared `link` | titles | dates |
|---|---|---|---|---|
| idx 50–53 | `kdmofa` (same venue, 4 rows) | `https://kdmofa.tnua.edu.tw` | 共同的註腳－二二八事件教育工作坊成果展 / 機制校園生活 / 《版知道自然與人類的備忘史》 / 《當代主義狗：李兆起個展》 | all `2026.10.16 – 2027.01.10` |
| idx 76–77 | `ncpi` (same venue, 2 rows) | `https://ncpi.ntmofa.gov.tw/` | 時尚流聲：穿在身上的語言 (2026.10.27–2027.03.10) / 時尚流聲：身上的風景 (2026.11.11–2027.03.14) |
| idx 112/113/131/132 | **four different venues**: `hcfam`, `goodug`, `yistar`, `unionart` | `https://artemperor.tw/tidbits` (bare aggregator page) | 靈魂的回聲：慈悲的符號 / 美女的練習 Practicing Beauty／周芳伃個展 / 兩個世界 盧俊翰2026個展 / 凝視與存在：新銳寫實藝術家聯展 | — |
| idx 177–178 | `ntm` (same venue, 2 rows) | `.../NTM/Detail.init.ctr?actId=60220` | 風落之地——天主教來臺四百年特展 / 眾聲成光——天主教來臺四百年特展 | both start `2026.12.01` |

The idx 112/113/131/132 group is the most severe case: a single bare
aggregator URL is shared across **four unrelated venues**, so even "same
link ⇒ same exhibition" heuristics fail outright — this can only ever be
resolved by genuine per-record verified evidence, never inference, which is
exactly what Gate 4 requires.

A URL-shared group is a *necessary* but not sufficient signal for idx
ambiguity — even museums with zero link collisions still have idx values
that silently shift on archive/reorder (per
`test_ordinal_url_identity_risk.py::test_real_dataset_has_many_museums_exposed_to_this_risk`,
which currently asserts more than 10 museums have 2+ active exhibitions and
are therefore exposed to this risk even without any link collision).

## 4. Protecting SEO, bookmarks, favorites, watched, watchlist, Discover

**Already safe, confirmed by direct code read — not idx-keyed:**

- Favorites / visited (`templates/index.html`): rendered as
  `data-key="{{ ex.stable_key }}"` (lines ~1148/1152/1157/1160); JS helpers
  `_getFavs()`/`_getVisited()`/`_saveFavs()`/`_saveVisited()`/`_normalizeKey()`
  and `toggleAction()` all operate on this `stable_key` string, stored under
  localStorage keys `taiwan_art_favs` / `taiwan_art_visited`. `stable_key` is
  `app.py:_stable_key(museum_id, exhibition)` — a content hash of
  museum+title+start_date, *not* position-derived, and unaffected by
  reordering, dedup, or archiving.
- Discover (`templates/discover.html`, lines ~317–351): deck filtering and
  seen-tracking (`allowedKeys[c.stable_key]`, `byKey[_normalizeKey(c.stable_key)]`,
  `seen[...]`, `visitedKeys[...]`) is also entirely `stable_key`-keyed.
- Conclusion: none of favorites/watched/watchlist/Discover need any
  migration or redirect work from this document. They were already designed
  around a stable, content-derived key.

**Real, confirmed exposure — tied to the ordinal route itself:**

- `sitemap.xml` (`app.py:sitemap_xml()`, ~line 2816) explicitly **enumerates
  and submits every `/exhibition/<museum>/<idx>` URL** to search engines.
  This is the literal mechanism connecting the ordinal-shift risk to real
  SEO harm: if Google indexed `idx=2` under one exhibition's title/content
  and a later archive/reorder silently changes what `idx=2` serves, the
  indexed snippet goes stale or wrong — not just a 404.
  (Project memory: [[taiwan-art-seo-indexing-issue]] records that organic
  search traffic was near-zero as of the 2026-08-06 investigation referenced
  in this same route's docstring — i.e. the current actual exposure may be
  low in practice, but the mechanism is real and present in code regardless
  of current traffic volume.)
- `/og-image/exhibition/<museum_id>/<idx>` (~line 1886) has the identical
  idx-based exposure for any social-preview image already shared/cached
  externally.
- `copyLink()` (`templates/index.html`, ~lines 185–200) is a generic
  in-app-browser-escape "copy current URL" utility, not exhibition-specific
  — it simply inherits whatever URL the current page happens to be on, so
  it inherits the ordinal route's exposure today and would automatically
  start inheriting the identity route's stability once/if that route is
  promoted to indexable, user-facing status (a separate future decision).

**What this document recommends, without implementing it:** once an
exhibition is assigned a permanent identity, `sitemap.xml` should list its
identity URL instead of (or in addition to, with the identity URL marked
canonical) its ordinal URL. This is the natural lever for de-risking SEO —
but changing `sitemap.xml`'s output is a production behavior change gated
by the same cutover plan as everything else here, so it is named, not done.

## 5. Regression tests

New file: `tests/test_permanent_url_regression_add_remove_dedup_reorder_extend.py`
(5 tests, all passing). Each test runs the real, unmodified
`scraper._dedup_exhibitions` against small synthetic records that already
carry an `exhibition_id` (i.e. records in the already-migrated state), then
shows the **legacy** `(museum, idx)` address can silently change meaning
while the **identity** URL (`IdentityRegistry.lookup` + `public_path`) does
not:

| Scenario | What happens to legacy `(museum, idx)` | What happens to the identity URL |
|---|---|---|
| **Add** a sibling exhibition (`AdditionTest`) | idx0 flips from exhibition A to newly-added, official-sourced exhibition B | A's and B's identity URLs are each exactly what they were / what they should be |
| **Remove** one (archive) (`RemovalTest`) | survivor's idx silently moves from 1 to 0 | survivor's identity URL is byte-identical before and after; removed record is simply absent from the registry, not mis-resolved |
| **Dedup** merge (`DedupMergeTest`) | n/a (duplicate collapses to 1 row) | the surviving (identified) row's identity URL is unaffected by the duplicate's presence/removal |
| **Reorder** by source priority (`ReorderTest`) | idx0/idx1 meanings swap between two distinct, non-duplicate exhibitions | each exhibition's identity URL is unaffected by which idx it currently occupies |
| **Date-range extension** (`DateExtensionTest`) | n/a (no ordinal change) | identity URL is byte-identical before and after the edit; confirms the edit doesn't accidentally get treated as a new/lost record by dedup |

```
$ py -I -X utf8 -m pytest tests/test_permanent_url_regression_add_remove_dedup_reorder_extend.py -v
5 passed in 0.60s
```

Also reconfirmed the pre-existing identity-scheme test suites still pass
unmodified on this branch (no code under test was touched):
`test_exhibition_identity_public_routes.py`,
`test_exhibition_identity_public_url.py`,
`test_ordinal_url_identity_risk.py` — 8/8 passing.

**2026-12-08 follow-up (owner-approved), new file:**
`tests/test_permanent_url_userstate_and_legacy_risk.py` (9 tests, all
passing) adds the two proofs the approval asked for:

- `UserStatePreservationTests` (5 tests) — runs the same
  add/remove/dedup-merge/reorder/date-extension events against
  `app.py:_stable_key`, the actual key want/seen/watchlist/Discover persist
  under (confirmed by code read in §4), and asserts it is unaffected by any
  of them — the server-side half of "introducing the parallel identity
  route doesn't break existing user state."
- `LegacyIdxRiskScanTests` (4 tests) — a static scan over `app.py`,
  `templates/index.html`, and `templates/discover.html` proving: (1) no
  `localStorage`/cookie write anywhere interpolates an `idx`-named variable
  into its key; (2) no `lru_cache`/`@cache`/Flask-Caching decorator wraps
  any idx-resolving function (`fetch_all_exhibitions`,
  `exhibition_detail`, `og_image_exhibition` all recompute fresh per
  request, confirmed by direct read — no module-level cache exists for any
  of them today); (3) every remaining mention of `idx` in `app.py` belongs
  to an already-enumerated, already-known legacy-route call site (the
  ordinal route itself, its `og-image` counterpart, or `sitemap_xml()`'s
  enumeration) — the full allowlist is in the test's source, so a new,
  unrecognized `idx` usage added later fails this test instead of passing
  silently; (4) `sitemap_xml()`'s own source builds its exhibition `loc`
  entries only from the ordinal f-string and contains no reference to the
  identity-route path or `exhibition_id` — a direct proof backing the
  activation-gate rule in §0, not just a code-read claim.

```
$ py -I -X utf8 -m pytest tests/test_permanent_url_userstate_and_legacy_risk.py tests/test_permanent_url_regression_add_remove_dedup_reorder_extend.py tests/test_exhibition_identity_public_routes.py tests/test_exhibition_identity_public_url.py tests/test_ordinal_url_identity_risk.py -q
22 passed
```

## 6. What this document does NOT do

- Does not change `scraper.py`, `app.py`, or any production route/behavior.
- Does not register `public_blueprint` in the production Flask app.
- Does not lift `noindex`/`no-store` on the identity route.
- Does not implement or activate any redirect (evidence-gated or otherwise)
  from old to new URLs.
- Does not change `sitemap.xml`'s output (named as a future recommendation
  only, §4).
- Does not mint, backfill, or migrate any real `exhibition_id` — all test
  identities here are synthetic UUIDs in test fixtures only, never written
  to `exhibition_identity_registry.json` or `manual_exhibitions.json`.
- Does not touch PR #87 (want/seen sync) or issue #146.
- Does not merge anything; stays on
  `research/permanent-exhibition-url-architecture`.
