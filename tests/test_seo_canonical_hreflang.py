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
import app as webapp


class CanonicalUrlTest(unittest.TestCase):
    def test_self_references_exact_request_path_and_query(self):
        cases = [
            "/",
            "/discover?lang=en",
            "/exhibition/tfam/2?lang=ja",
            "/search?q=%E9%9B%99%E5%B9%B4%E5%B1%95&lang=en",
            "/nearby/absolute",
        ]
        for path in cases:
            with self.subTest(path=path):
                with webapp.app.test_request_context(path):
                    self.assertEqual(webapp._canonical_url(), webapp.SITE_URL + path)

    def test_never_invents_a_synthetic_permanent_url(self):
        # A positional exhibition URL's canonical must stay positional --
        # it must not point at an /exhibition/id/<uuid>/... style URL, since
        # that route isn't even registered in production (see CURRENT.md
        # 2026-12-05 entry, section A).
        with webapp.app.test_request_context("/exhibition/tfam/2?lang=zh"):
            canonical = webapp._canonical_url()
        self.assertEqual(canonical, "https://taiwan-art-now.onrender.com/exhibition/tfam/2?lang=zh")
        self.assertNotIn("/exhibition/id/", canonical)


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
        self.assertEqual(by_tag["zh-Hant"], "https://taiwan-art-now.onrender.com/discover?lang=zh")
        self.assertEqual(by_tag["en"], "https://taiwan-art-now.onrender.com/discover?lang=en")
        self.assertEqual(by_tag["ja"], "https://taiwan-art-now.onrender.com/discover?lang=ja")
        self.assertEqual(by_tag["x-default"], by_tag["zh-Hant"])

    def test_preserves_non_lang_query_params(self):
        # /search?q=... must keep its query across every language variant,
        # not just the one the visitor happened to land on.
        with webapp.app.test_request_context("/search?q=biennial&lang=ja"):
            links = webapp._hreflang_links()
        for tag, href in links:
            with self.subTest(tag=tag):
                self.assertIn("q=biennial", href)


class RoutesPassCanonicalAndHreflangTest(unittest.TestCase):
    """Every page type Priority B covers must hand canonical_url/hreflang_links
    to its template -- not just compute them and drop them."""

    def _assert_kwargs(self, render_mock, expected_canonical):
        kwargs = render_mock.call_args.kwargs
        self.assertEqual(kwargs.get("canonical_url"), expected_canonical)
        self.assertEqual(len(kwargs.get("hreflang_links") or []), 4)

    def test_index(self):
        with patch.object(webapp, "render_template", return_value="ok") as render:
            webapp.app.test_client().get("/")
        self._assert_kwargs(render, "https://taiwan-art-now.onrender.com/")

    def test_discover(self):
        with patch.object(webapp, "_load_master", return_value={"museums": [], "regions": {}, "categories": {}}), \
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
            webapp.app.test_client().get("/search?q=biennial")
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
            webapp.app.test_client().get("/artist/does-not-exist")
        self._assert_kwargs(render, "https://taiwan-art-now.onrender.com/artist/does-not-exist")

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
        self._assert_kwargs(render, "https://taiwan-art-now.onrender.com/exhibition/tfam/0?lang=zh")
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


if __name__ == "__main__":
    unittest.main()
