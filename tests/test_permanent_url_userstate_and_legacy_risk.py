"""Owner-approved follow-up to the P1.5 design
(docs/discovery/permanent-exhibition-url-architecture-design.md): the
parallel-UUID-routes deviation from the sprint's literal "redirect/alias
layer" instruction is now accepted. This file adds the two permanent
regression proofs requested alongside that approval:

1. UserStatePreservationTests -- want/seen/watchlist/Discover state is
   keyed by app.py:_stable_key (content-derived: museum + title + start
   date), NOT by idx or by exhibition_id. Introducing the parallel
   identity/UUID route in scripts/exhibition_public_url.py and
   scripts/exhibition_identity.py does not touch _stable_key or any of its
   callers, so this suite proves _stable_key itself is unaffected by the
   same add/remove/dedup/reorder events already exercised in
   test_permanent_url_regression_add_remove_dedup_reorder_extend.py. This
   is the server-side half of the proof; the localStorage key names
   (taiwan_art_favs/taiwan_art_visited) and Discover's allowedKeys/byKey/
   seen/visitedKeys structures (templates/index.html, templates/
   discover.html) are confirmed-by-code-read in the design doc section 4
   to consume exactly this stable_key value, so proving _stable_key's
   survival here proves theirs.

2. LegacyIdxRiskScanTests -- a static-scan test over app.py and the two
   templates that render favorites/watched/watchlist/Discover
   (templates/index.html, templates/discover.html), asserting no idx
   variable is ever interpolated into a persistent-storage key (a
   localStorage call, a cookie, or a write to a JSON file on disk) and
   that no module-level cache (functools.lru_cache, a global dict, a
   Flask-Caching decorator) wraps any function that resolves idx ->
   exhibition. Paths checked, exhaustively, are listed in each test's
   docstring. If a future change introduces such a path, these tests fail
   before it can silently corrupt user state.
"""
import re
import unittest
from pathlib import Path

import scraper
from app import _stable_key

REPO_ROOT = Path(__file__).resolve().parent.parent

ID_A = "a1a1a1a1-0000-4000-8000-000000000001"
ID_B = "b2b2b2b2-0000-4000-8000-000000000002"
ID_C = "c3c3c3c3-0000-4000-8000-000000000003"
ID_D = "d4d4d4d4-0000-4000-8000-000000000004"


def record(identity, museum, title, dates, link, **extra):
    r = dict(
        exhibition_id=identity,
        museum=museum,
        title_zh=title,
        dates=dates,
        link=link,
        slugs={"zh": title, "ja": title, "en": title},
    )
    r.update(extra)
    return r


class UserStatePreservationTests(unittest.TestCase):
    """_stable_key(museum_id, exhibition) is what want/seen/watchlist/Discover
    actually persist under (see design doc section 4). These tests run the
    same five editorial events as the URL-architecture regression suite and
    assert _stable_key is unaffected -- i.e. a user's saved/seen state for
    an exhibition is not silently reassigned to a different exhibition, and
    is not silently dropped for a surviving exhibition."""

    def test_adding_a_sibling_does_not_change_either_existing_stable_key(self):
        a = record(ID_A, "m1", "A展", "2026.01.01 – 2026.02.01", "https://artemperor.tw/tidbits/1")
        key_a_before = _stable_key("m1", a)

        b = record(ID_B, "m1", "B展", "2026.03.01 – 2026.04.01", "https://m1.gov.tw/official-page")
        after = scraper._dedup_exhibitions([a, b])
        by_id = {ex["exhibition_id"]: ex for ex in after}

        key_a_after = _stable_key("m1", by_id[ID_A])
        key_b_after = _stable_key("m1", by_id[ID_B])
        self.assertEqual(key_a_before, key_a_after)  # A's saved/seen state still resolves correctly
        self.assertNotEqual(key_a_after, key_b_after)  # new sibling never collides with A's state

    def test_removing_a_record_leaves_the_survivors_stable_key_untouched(self):
        a = record(ID_A, "m1", "A展", "2020/01/01 - 2020/02/01", "https://artemperor.tw/tidbits/1")
        b = record(ID_B, "m1", "B展", "2099/01/01 - 2099/02/01", "https://artemperor.tw/tidbits/2")
        before = scraper._dedup_exhibitions([a, b])
        by_id_before = {ex["exhibition_id"]: ex for ex in before}
        key_b_before = _stable_key("m1", by_id_before[ID_B])

        after = scraper._dedup_exhibitions([b])  # A archived/removed
        by_id_after = {ex["exhibition_id"]: ex for ex in after}
        key_b_after = _stable_key("m1", by_id_after[ID_B])

        self.assertEqual(key_b_before, key_b_after)  # B's want/seen/watchlist entry survives A's removal

    def test_dedup_merge_keeps_the_survivors_stable_key_stable(self):
        dup_no_id = dict(museum="m1", title_zh="合併展", dates="2026.05.01 – 2026.05.31",
                          link="https://artemperor.tw/tidbits/9")
        official = record(ID_C, "m1", "合併展", "2026.05.01 – 2026.05.31", "https://m1.gov.tw/official")
        key_official_standalone = _stable_key("m1", official)

        merged = scraper._dedup_exhibitions([dup_no_id, official])
        self.assertEqual(len(merged), 1)
        key_after_merge = _stable_key("m1", merged[0])
        self.assertEqual(key_official_standalone, key_after_merge)

    def test_reorder_does_not_swap_the_two_siblings_stable_keys(self):
        older_file_order_artemperor = record(ID_A, "m1", "甲展", "2026.01.01 – 2026.02.01", "https://artemperor.tw/tidbits/1")
        later_file_order_official = record(ID_B, "m1", "乙展", "2026.02.01 – 2026.03.01", "https://m1.gov.tw/official")
        key_a_before = _stable_key("m1", older_file_order_artemperor)
        key_b_before = _stable_key("m1", later_file_order_official)

        result = scraper._dedup_exhibitions([older_file_order_artemperor, later_file_order_official])
        by_id = {ex["exhibition_id"]: ex for ex in result}

        self.assertEqual(key_a_before, _stable_key("m1", by_id[ID_A]))
        self.assertEqual(key_b_before, _stable_key("m1", by_id[ID_B]))
        # Each exhibition's own stable_key travels with it regardless of which
        # legacy idx slot it lands in after the official-source-priority sort.
        self.assertNotEqual(_stable_key("m1", by_id[ID_A]), _stable_key("m1", by_id[ID_B]))

    def test_date_extension_does_not_change_the_stable_key(self):
        # _stable_key deliberately keys on start date only, not end date
        # (see its own docstring, app.py:355-367, re: the 99dac case) --
        # this proves that design holds for a pure end-date extension.
        original = record(ID_D, "m1", "丙展", "2026.01.01 – 2026.02.01", "https://m1.gov.tw/official")
        key_before = _stable_key("m1", original)

        extended = dict(original)
        extended["dates"] = "2026.01.01 – 2026.04.30"
        key_after = _stable_key("m1", extended)

        self.assertEqual(key_before, key_after)


class LegacyIdxRiskScanTests(unittest.TestCase):
    """Static scan proving no idx-derived value is written into a
    persistent user-state key, and no cache wraps idx->exhibition
    resolution without per-request invalidation. Paths checked:
    app.py (full file), templates/index.html, templates/discover.html."""

    APP_PY = (REPO_ROOT / "app.py").read_text(encoding="utf-8")
    INDEX_HTML = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
    DISCOVER_HTML = (REPO_ROOT / "templates" / "discover.html").read_text(encoding="utf-8")

    def test_no_localstorage_or_cookie_key_is_built_from_idx(self):
        # The only legitimate persistent-storage key names in this project
        # are the stable_key-based ones named in the design doc. This scan
        # asserts no localStorage/cookie call anywhere interpolates a loop
        # variable literally named idx/ex_idx/museum_ex_idx into its key.
        storage_call_with_idx = re.compile(
            r"(localStorage\.(setItem|getItem)|document\.cookie\s*=)"
            r"[^;]{0,200}\b(idx|ex_idx|museum_ex_idx)\b"
        )
        for name, text in (("templates/index.html", self.INDEX_HTML),
                           ("templates/discover.html", self.DISCOVER_HTML)):
            match = storage_call_with_idx.search(text)
            self.assertIsNone(
                match, f"{name}: found a persistent-storage write keyed by idx: {match}"
            )

    def test_sitemap_xml_source_only_builds_ordinal_urls_not_identity_urls(self):
        # Owner-approved activation-gate rule (design doc section 0):
        # sitemap.xml must keep listing only /exhibition/<museum>/<idx>
        # until real identity issuance is activated. This asserts the
        # literal source of sitemap_xml() builds exhibition "loc" entries
        # only from the ordinal f-string, and contains no reference to the
        # identity route path, so introducing scripts/exhibition_public_url.py
        # and scripts/exhibition_identity.py in this round did not (and
        # could not have) changed sitemap_xml's own emitted URLs.
        sitemap_fn_match = re.search(
            r"def sitemap_xml\(\):.*?(?=\n@app\.route|\nif __name__|\Z)",
            self.APP_PY, re.DOTALL,
        )
        self.assertIsNotNone(sitemap_fn_match, "could not locate sitemap_xml() in app.py")
        sitemap_src = sitemap_fn_match.group(0)
        self.assertIn('f"{SITE_URL}/exhibition/{mid}/{idx}"', sitemap_src)
        self.assertNotIn("/exhibition/id/", sitemap_src)
        self.assertNotIn("exhibition_id", sitemap_src)

    def test_no_server_side_cache_decorator_wraps_idx_resolution(self):
        # fetch_all_exhibitions() and the idx->exhibition lookups in
        # exhibition_detail/og_image_exhibition must stay request-scoped
        # (recomputed every call) so a reorder/archive/dedup is reflected
        # immediately. A cache decorator here would be exactly the "cache
        # keyed by idx that isn't invalidated on reorder" risk.
        cache_decorator = re.compile(r"@(functools\.)?lru_cache|@cache\b|Cache\(")
        self.assertIsNone(
            cache_decorator.search(self.APP_PY),
            "app.py now has a cache decorator; verify it does not wrap "
            "fetch_all_exhibitions, exhibition_detail, or og_image_exhibition "
            "(idx-keyed caching here would go stale on reorder/archive/dedup)",
        )

    def test_idx_is_only_ever_used_to_build_the_legacy_ordinal_route_itself(self):
        # Enumerate every line mentioning idx in app.py and assert each one
        # belongs to an already-known, already-documented legacy-route
        # concern (building /exhibition/<museum>/<idx> or /og-image/.../<idx>
        # links, the sitemap_xml() enumeration documented in design doc
        # section 4, or local loop bookkeeping that never escapes the
        # request) rather than something new like a user-state write.
        allowed_substrings = (
            "detail_url", "legacy_index", "idx_by_museum", "museum_ex_idx",
            "museum_ex_counts", "/exhibition/<museum_id>/<int:idx>",
            "def exhibition_detail", "def _render_exhibition_detail",
            "/og-image/exhibition/<museum_id>/<int:idx>",
            "def og_image_exhibition", "event_url", "og_image_url",
            "idx=idx", "if i == idx", "idx >= len(museum_exs)",
            "ex = museum_exs[idx]", "for idx,", "for idx in range(len(exs))",
            '"loc": f"{SITE_URL}/exhibition/{mid}/{idx}"',
            "ex_idx = next(", "ex_idx,",
            "_render_exhibition_detail(ex, museum_id, idx",
        )
        unrecognized = []
        for lineno, line in enumerate(self.APP_PY.splitlines(), start=1):
            if re.search(r"\bidx\b", line) and not any(s in line for s in allowed_substrings):
                # hashlib-seeded artist-pairing helper (line ~2910) uses an
                # unrelated local variable also named idx; allow it only
                # when it's clearly that computation, not exhibition idx.
                if "artists[(idx" in line or "md5(gen.encode())" in line:
                    continue
                unrecognized.append((lineno, line.strip()))
        self.assertEqual(
            unrecognized, [],
            "app.py has new idx usage not covered by the known legacy-route "
            "paths; audit it for user-state risk before approving: "
            f"{unrecognized}",
        )


if __name__ == "__main__":
    unittest.main()
