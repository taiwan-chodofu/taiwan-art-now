"""Regression coverage for Priority B (SEO hygiene): self-referencing
canonical tags + reciprocal hreflang alternates site-wide, Nearby sitemap
inclusion, Nearby OG/structured-data parity with exhibition pages.

See docs/ai-handoff/CURRENT.md 2026-12-05 entry (the SEO audit that found
zero canonical tags anywhere and no Nearby sitemap/OG/JSON-LD) and the
2026-12-05/06 Priority B handoff that scoped this change: no redirects, no
positional URL treated as a permanent identity, no identity-architecture
changes (that's Priority C, separate work).
"""
import json
import unittest
from unittest.mock import patch
from flask import request
import app as webapp


class CanonicalUrlTest(unittest.TestCase):
    def test_self_references_exact_request_path_and_query_for_non_default_lang(self):
        # These all keep their query as-is because the only param present is
        # a non-default `lang` -- nothing here exercises normalization.
        cases = [
            "/",
            "/discover?lang=en",
            "/exhibition/tfam/2?lang=ja",
            "/nearby/absolute",
        ]
        for path in cases:
            with self.subTest(path=path):
                with webapp.app.test_request_context(path):
                    self.assertEqual(webapp._canonical_url(), webapp.SITE_URL + path)

    def test_default_lang_is_parameter_free_even_when_explicit(self):
        # Fixed 2026-12-05 per ChatGPT's PR #137 review: "/" and "/?lang=zh"
        # must canonicalize to the exact same URL -- previously they did
        # not (the explicit form kept "?lang=zh"), which told search engines
        # two different URLs both represent the same zh content.
        with webapp.app.test_request_context("/"):
            bare = webapp._canonical_url()
        with webapp.app.test_request_context("/?lang=zh"):
            explicit = webapp._canonical_url()
        self.assertEqual(bare, explicit)
        self.assertEqual(bare, "https://taiwan-art-now.onrender.com/")

    def test_content_param_and_normalized_lang_order_is_stable(self):
        # /search's content param (`q`) and a non-default `lang` must both
        # survive, in a fixed (sorted) order regardless of how the visitor's
        # URL happened to order them -- so two requests differing only in
        # param order produce a byte-identical canonical.
        with webapp.app.test_request_context("/search?q=%E9%9B%99%E5%B9%B4%E5%B1%95&lang=en"):
            a = webapp._canonical_url()
        with webapp.app.test_request_context("/search?lang=en&q=%E9%9B%99%E5%B9%B4%E5%B1%95"):
            b = webapp._canonical_url()
        self.assertEqual(a, b)
        self.assertEqual(a, "https://taiwan-art-now.onrender.com/search?lang=en&q=%E9%9B%99%E5%B9%B4%E5%B1%95")

    def test_never_invents_a_synthetic_permanent_url(self):
        # A positional exhibition URL's canonical must stay positional --
        # it must not point at an /exhibition/id/<uuid>/... style URL, since
        # that route isn't even registered in production (see CURRENT.md
        # 2026-12-05 entry, section A).
        with webapp.app.test_request_context("/exhibition/tfam/2?lang=zh"):
            canonical = webapp._canonical_url()
        # zh is default -> parameter-free, not "?lang=zh" (see the
        # parameter-free test above for why).
        self.assertEqual(canonical, "https://taiwan-art-now.onrender.com/exhibition/tfam/2")
        self.assertNotIn("/exhibition/id/", canonical)

    def test_tracking_and_unknown_params_never_reach_canonical(self):
        # utm_*/fbclid/gclid and any param this route doesn't declare as
        # content-bearing must be invisible to canonical -- every distinct
        # tracking-param combination must canonicalize to the identical URL.
        with webapp.app.test_request_context(
            "/discover?lang=en&utm_source=newsletter&utm_campaign=launch&fbclid=abc123&some_unknown_param=xyz"
        ):
            canonical = webapp._canonical_url()
        self.assertEqual(canonical, "https://taiwan-art-now.onrender.com/discover?lang=en")
        for leaked in ("utm_source", "utm_campaign", "fbclid", "some_unknown_param"):
            self.assertNotIn(leaked, canonical)

    def test_tracking_params_stripped_from_canonical_do_not_affect_the_real_request(self):
        # The normalization must be read-only: it must never mutate
        # request.args, or anything downstream reading the real query
        # string (GA4 attribution, analytics event params, etc.) would
        # silently lose the tracking params this test just stripped from
        # the *canonical value only*.
        with webapp.app.test_request_context("/discover?lang=en&utm_source=newsletter&fbclid=abc123"):
            webapp._canonical_url()
            webapp._hreflang_links()
            self.assertEqual(request.args.get("utm_source"), "newsletter")
            self.assertEqual(request.args.get("fbclid"), "abc123")
            self.assertEqual(request.args.get("lang"), "en")

    def test_repeated_param_first_value_wins(self):
        with webapp.app.test_request_context("/discover?lang=en&lang=ja"):
            canonical = webapp._canonical_url()
        self.assertEqual(canonical, "https://taiwan-art-now.onrender.com/discover?lang=en")

    def test_invalid_lang_value_falls_back_to_default(self):
        with webapp.app.test_request_context("/discover?lang=fr"):
            canonical = webapp._canonical_url()
        # fr is not a real variant -> falls back to zh, which is default ->
        # parameter-free, exactly as if no lang param had been sent at all.
        self.assertEqual(canonical, "https://taiwan-art-now.onrender.com/discover")


class HreflangLinksTest(unittest.TestCase):
    def test_four_entries_zh_hant_en_ja_x_default(self):
        with webapp.app.test_request_context("/discover"):
            links = webapp._hreflang_links()
        tags = [tag for tag, _ in links]
        self.assertEqual(sorted(tags), sorted(["zh-Hant", "en", "ja", "x-default"]))
        self.assertEqual(len(links), 4)

    def test_reciprocal_only_lang_param_changes(self):
        with webapp.app.test_request_context("/discover?lang=en"):
            links = webapp._hreflang_links()
        by_tag = dict(links)
        # zh is default -> parameter-free (fixed 2026-12-05, see
        # test_default_lang_is_parameter_free_even_when_explicit above).
        self.assertEqual(by_tag["zh-Hant"], "https://taiwan-art-now.onrender.com/discover")
        self.assertEqual(by_tag["en"], "https://taiwan-art-now.onrender.com/discover?lang=en")
        self.assertEqual(by_tag["ja"], "https://taiwan-art-now.onrender.com/discover?lang=ja")
        self.assertEqual(by_tag["x-default"], by_tag["zh-Hant"])

    def test_preserves_content_query_params_but_not_tracking_params(self):
        # /search?q=... must keep its content-bearing query across every
        # language variant; a tracking param riding along must not.
        with webapp.app.test_request_context("/search?q=biennial&lang=ja&utm_source=newsletter"):
            links = webapp._hreflang_links()
        for tag, href in links:
            with self.subTest(tag=tag):
                self.assertIn("q=biennial", href)
                self.assertNotIn("utm_source", href)

    def test_every_destination_is_reciprocal_with_its_own_canonical(self):
        # The strong form of reciprocity: for each href this page's hreflang
        # block points at, re-issuing a request to that exact href must
        # compute the identical URL as its own canonical -- i.e. no entry
        # ever points at a URL that wouldn't canonicalize to itself.
        cases = ["/discover?lang=en&utm_source=x", "/search?q=biennial&lang=ja", "/exhibition/tfam/2"]
        for path in cases:
            with self.subTest(path=path):
                with webapp.app.test_request_context(path):
                    links = webapp._hreflang_links()
                for tag, href in links:
                    destination_path = href[len(webapp.SITE_URL):]
                    with webapp.app.test_request_context(destination_path):
                        self_canonical = webapp._canonical_url()
                    with self.subTest(tag=tag):
                        self.assertEqual(href, self_canonical)

    def test_sitemap_home_entry_matches_the_canonical_zh_convention(self):
        # sitemap.xml's own home entry has always been the bare "/" (see
        # app.py's sitemap_xml()) -- this is the convention canonical/
        # hreflang must align with, not introduce a second one.
        with webapp.app.test_request_context("/"):
            canonical = webapp._canonical_url()
        self.assertEqual(canonical, webapp.SITE_URL + "/")


class RoutesPassCanonicalAndHreflangTest(unittest.TestCase):
    """Every page type Priority B covers must hand canonical_url/hreflang_links
    to its template -- not just compute them and drop them."""

    def _assert_kwargs(self, render_mock, expected_canonical):
        kwargs = render_mock.call_args.kwargs
        self.assertEqual(kwargs.get("canonical_url"), expected_canonical)
        self.assertEqual(len(kwargs.get("hreflang_links") or []), 4)

    def test_index(self):
        # app.py binds fetch_all_exhibitions at import (`from scraper import
        # ...`), so patch the app-bound name; patching scraper.* is a no-op.
        with patch.object(webapp, "fetch_all_exhibitions", return_value=[]), \
             patch.object(webapp, "render_template", return_value="ok") as render:
            webapp.app.test_client().get("/")
        self._assert_kwargs(render, "https://taiwan-art-now.onrender.com/")

    def test_discover(self):
        with patch.object(webapp, "_load_master", return_value={"museums": [], "regions": {}, "categories": {}}), \
             patch.object(webapp, "fetch_all_exhibitions", return_value=[]), \
             patch("scraper.fetch_all_exhibitions", return_value=[]), \
             patch.object(webapp, "render_template", return_value="ok") as render:
            webapp.app.test_client().get("/discover?lang=en")
        self._assert_kwargs(render, "https://taiwan-art-now.onrender.com/discover?lang=en")

    def test_archive(self):
        with patch("scraper.load_archive", return_value=[]), \
             patch.object(webapp, "_load_master", return_value={"museums": [], "regions": {}, "categories": {}}), \
             patch.object(webapp, "render_template", return_value="ok") as render:
            webapp.app.test_client().get("/archive")
        self._assert_kwargs(render, "https://taiwan-art-now.onrender.com/archive")

    def test_search(self):
        with patch("scraper.fetch_all_exhibitions", return_value=[]), \
             patch("scraper.get_artist_index", return_value={}), \
             patch.object(webapp, "render_template", return_value="ok") as render:
            webapp.app.test_client().get("/search?q=biennial&utm_source=newsletter")
        self._assert_kwargs(render, "https://taiwan-art-now.onrender.com/search?q=biennial")

    def test_artists_index(self):
        with patch("scraper.get_artist_index", return_value={}), \
             patch.object(webapp, "render_template", return_value="ok") as render:
            webapp.app.test_client().get("/artists")
        self._assert_kwargs(render, "https://taiwan-art-now.onrender.com/artists")

    def test_artist_detail_found_and_not_found(self):
        index = {"a1": {"name": "Artist One", "exhibitions": []}}
        with patch("scraper.get_artist_index", return_value=index), \
             patch.object(webapp, "_load_master", return_value={"museums": [], "regions": {}, "categories": {}}), \
             patch.object(webapp, "render_template", return_value="ok") as render:
            webapp.app.test_client().get("/artist/a1")
        self._assert_kwargs(render, "https://taiwan-art-now.onrender.com/artist/a1")

        with patch("scraper.get_artist_index", return_value={}), \
             patch.object(webapp, "render_template", return_value="ok") as render:
            resp = webapp.app.test_client().get("/artist/does-not-exist")
        self._assert_kwargs(render, "https://taiwan-art-now.onrender.com/artist/does-not-exist")
        # Fixed 2026-12-05 per ChatGPT's PR #137 review: a nonexistent
        # artist is a real 404, not a soft-404 (content + implicit 200).
        self.assertEqual(resp.status_code, 404)

    def test_featured_and_taishin(self):
        with patch.object(webapp, "render_template", return_value="ok") as render:
            webapp.app.test_client().get("/featured")
        self._assert_kwargs(render, "https://taiwan-art-now.onrender.com/featured")

        with patch.object(webapp, "render_template", return_value="ok") as render:
            webapp.app.test_client().get("/taishin")
        self._assert_kwargs(render, "https://taiwan-art-now.onrender.com/taishin")

    def test_nearby(self):
        master = {"museums": [{"id": "a", "name": {"zh": "A", "en": "A"}, "lat": 25.0, "lng": 121.5}]}
        with patch.object(webapp, "_load_master", return_value=master), \
             patch("scraper.fetch_all_exhibitions", return_value=[]), \
             patch.object(webapp, "render_template", return_value="ok") as render:
            webapp.app.test_client().get("/nearby/a?lang=en")
        self._assert_kwargs(render, "https://taiwan-art-now.onrender.com/nearby/a?lang=en")
        self.assertEqual(render.call_args.kwargs.get("museum_id"), "a")

    def test_exhibition_detail_legacy_path(self):
        exhibitions = [{"museum": "tfam", "title_zh": "展覽", "dates": "2026.01.01 - 2026.02.01"}]
        master = {"museums": [{"id": "tfam", "name": {"zh": "TFAM", "en": "TFAM"}}]}
        with patch.object(webapp, "_load_master", return_value=master), \
             patch("scraper.fetch_all_exhibitions", return_value=exhibitions), \
             patch.object(webapp, "render_template", return_value="ok") as render:
            webapp.app.test_client().get("/exhibition/tfam/0?lang=zh")
        # zh is default -> parameter-free canonical, same URL as no lang
        # param at all (see test_default_lang_is_parameter_free_even_when_explicit).
        self._assert_kwargs(render, "https://taiwan-art-now.onrender.com/exhibition/tfam/0")
        # identity_seo stays unset (None) on the legacy call path -- this
        # test must not start exercising Priority C's identity route.
        self.assertIsNone(render.call_args.kwargs.get("identity_seo"))


class SitemapNearbyInclusionTest(unittest.TestCase):
    def test_only_venues_with_coordinates_are_included(self):
        master = {"museums": [
            {"id": "has-coords", "lat": 25.0, "lng": 121.5},
            {"id": "no-coords"},
        ]}
        with patch.object(webapp, "_load_master", return_value=master), \
             patch("scraper.fetch_all_exhibitions", return_value=[]), \
             patch("scraper.get_artist_index", return_value={}):
            xml = webapp.app.test_client().get("/sitemap.xml").get_data(as_text=True)
        self.assertIn("<loc>https://taiwan-art-now.onrender.com/nearby/has-coords</loc>", xml)
        self.assertNotIn("/nearby/no-coords", xml)

    def test_nearby_url_count_matches_venues_with_coordinates(self):
        master = {"museums": [
            {"id": "v1", "lat": 25.0, "lng": 121.5},
            {"id": "v2", "lat": 24.1, "lng": 120.6},
            {"id": "v3"},
        ]}
        with patch.object(webapp, "_load_master", return_value=master), \
             patch("scraper.fetch_all_exhibitions", return_value=[]), \
             patch("scraper.get_artist_index", return_value={}):
            xml = webapp.app.test_client().get("/sitemap.xml").get_data(as_text=True)
        self.assertEqual(xml.count("/nearby/"), 2)


class NearbyTemplateOgAndJsonLdTest(unittest.TestCase):
    def test_renders_valid_jsonld_and_og_matching_exhibition_page_tier(self):
        master = {"museums": [{"id": "a", "name": {"zh": "A館", "en": "Venue A"}, "address": {"zh": "台北市", "en": "Taipei"}, "lat": 25.0, "lng": 121.5}]}
        with patch.object(webapp, "_load_master", return_value=master), \
             patch("scraper.fetch_all_exhibitions", return_value=[]):
            for lang in ("zh", "ja", "en"):
                with self.subTest(lang=lang):
                    html = webapp.app.test_client().get(f"/nearby/a?lang={lang}").get_data(as_text=True)
                    self.assertIn('<link rel="canonical"', html)
                    self.assertEqual(html.count("hreflang="), 4)
                    self.assertIn('property="og:title"', html)
                    self.assertIn('property="og:description"', html)
                    self.assertIn('property="og:url"', html)
                    self.assertIn('property="og:image"', html)
                    start = html.index('<script type="application/ld+json">') + len('<script type="application/ld+json">')
                    end = html.index("</script>", start)
                    data = json.loads(html[start:end])
                    self.assertEqual(data["@type"], "Place")
                    expected_name = "A館" if lang == "zh" else "Venue A"  # ja falls back to en, no ja name in fixture
                    self.assertEqual(data["name"], expected_name)
                    self.assertEqual(data["address"], "台北市" if lang == "zh" else "Taipei")


class RealRenderedMetadataTest(unittest.TestCase):
    """Fixed 2026-12-05 per ChatGPT's PR #137 review: assertions above this
    point mostly check what was *passed into* render_template, not what the
    template actually *output*. These hit the real Flask test client with
    render_template unmocked and parse the real response body/status, so a
    template bug that drops or mis-renders a tag would actually be caught."""

    def test_index_canonical_strips_tracking_params_in_real_html(self):
        # "/" resolves fetch_all_exhibitions via app.py's own module-level
        # `from scraper import fetch_all_exhibitions` binding, so patching
        # scraper.fetch_all_exhibitions alone is a no-op here -- it never
        # intercepts the call and this test was silently falling through to
        # the real scraper against real manual_exhibitions.json (see #148).
        # Patch webapp.fetch_all_exhibitions (the effective target); keep the
        # scraper.-level patch too as defense if this route's import style
        # ever changes back.
        with patch.object(webapp, "_load_master", return_value={"museums": [], "regions": {}, "categories": {}}), \
             patch.object(webapp, "fetch_all_exhibitions", return_value=[]), \
             patch("scraper.fetch_all_exhibitions", return_value=[]):
            html = webapp.app.test_client().get("/?utm_source=newsletter&fbclid=abc123").get_data(as_text=True)
        self.assertIn('<link rel="canonical" href="https://taiwan-art-now.onrender.com/">', html)
        self.assertNotIn("utm_source", html.split("</head>")[0])
        self.assertNotIn("fbclid", html.split("</head>")[0])

    def test_search_real_response_is_noindex_and_canonical_keeps_only_q(self):
        with patch("scraper.fetch_all_exhibitions", return_value=[]), \
             patch("scraper.get_artist_index", return_value={}):
            resp = webapp.app.test_client().get(
                "/search?q=biennial&utm_source=newsletter&gclid=xyz&lang=ja"
            )
        html = resp.get_data(as_text=True)
        self.assertEqual(resp.status_code, 200)  # search itself still works
        self.assertIn('<meta name="robots" content="noindex">', html)
        self.assertIn(
            '<link rel="canonical" href="https://taiwan-art-now.onrender.com/search?lang=ja&amp;q=biennial">',
            html,
        )
        head = html.split("</head>")[0]
        self.assertNotIn("utm_source", head)
        self.assertNotIn("gclid", head)

    def test_missing_artist_real_response_is_a_genuine_404(self):
        with patch("scraper.get_artist_index", return_value={}):
            resp = webapp.app.test_client().get("/artist/this-artist-does-not-exist")
        self.assertEqual(resp.status_code, 404)
        html = resp.get_data(as_text=True)
        # Still a real, human-readable page -- not a bare error -- just with
        # the correct status code now.
        self.assertIn('<link rel="canonical"', html)

    def test_existing_artist_real_response_is_200(self):
        index = {"a1": {"name": "Artist One", "exhibitions": []}}
        with patch("scraper.get_artist_index", return_value=index), \
             patch.object(webapp, "_load_master", return_value={"museums": [], "regions": {}, "categories": {}}):
            resp = webapp.app.test_client().get("/artist/a1")
        self.assertEqual(resp.status_code, 200)

    def test_discover_hreflang_reciprocity_in_real_html(self):
        # Same ineffective-mock issue as test_index_canonical_strips_tracking_params_in_real_html
        # above: "/discover" also uses app.py's module-level-bound
        # fetch_all_exhibitions reference, not a live lookup on scraper (#148).
        with patch.object(webapp, "_load_master", return_value={"museums": [], "regions": {}, "categories": {}}), \
             patch.object(webapp, "fetch_all_exhibitions", return_value=[]), \
             patch("scraper.fetch_all_exhibitions", return_value=[]):
            html = webapp.app.test_client().get("/discover?lang=en&utm_source=x").get_data(as_text=True)
        self.assertIn('hreflang="zh-Hant" href="https://taiwan-art-now.onrender.com/discover"', html)
        self.assertIn('hreflang="en" href="https://taiwan-art-now.onrender.com/discover?lang=en"', html)
        self.assertIn('hreflang="ja" href="https://taiwan-art-now.onrender.com/discover?lang=ja"', html)
        self.assertNotIn("utm_source", html.split("</head>")[0])


class SitemapZhConventionConsistencyTest(unittest.TestCase):
    def test_sitemap_exhibition_and_artist_entries_are_parameter_free(self):
        # sitemap.xml has never written a `?lang=` suffix on any entry --
        # canonical/hreflang's zh (default) variant must match that exactly,
        # not introduce a second "canonical" form for the same zh content.
        exhibitions = [{"museum": "tfam", "title_zh": "展覽", "dates": "2026.01.01 - 2026.02.01"}]
        master = {"museums": [{"id": "tfam", "name": {"zh": "TFAM", "en": "TFAM"}}]}
        with patch.object(webapp, "_load_master", return_value=master), \
             patch("scraper.fetch_all_exhibitions", return_value=exhibitions), \
             patch("scraper.get_artist_index", return_value={"a1": {"name": "Artist One", "exhibitions": []}}):
            xml = webapp.app.test_client().get("/sitemap.xml").get_data(as_text=True)
        self.assertIn("<loc>https://taiwan-art-now.onrender.com/exhibition/tfam/0</loc>", xml)
        self.assertIn("<loc>https://taiwan-art-now.onrender.com/artist/a1</loc>", xml)
        self.assertNotIn("lang=", xml)
        # And the zh-default canonical for that same exhibition URL must be
        # the identical parameter-free form the sitemap already lists.
        with webapp.app.test_request_context("/exhibition/tfam/0"):
            canonical = webapp._canonical_url()
        self.assertIn(f"<loc>{canonical}</loc>", xml)


if __name__ == "__main__":
    unittest.main()
