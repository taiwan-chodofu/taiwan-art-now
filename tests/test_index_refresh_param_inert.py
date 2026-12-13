"""Regression coverage: the public `/?refresh=1` query must NOT delete cache.json.

Before this change any anonymous visitor could force a cold, synchronous
re-scrape of every museum by requesting `/?refresh=1` (app.py removed
cache.json). The query is still accepted -- it is just inert: `/?refresh=1`
behaves exactly like `/`. Ordinary TTL / stale-while-revalidate behaviour in
scraper.fetch_all_exhibitions is unchanged.

Isolation: every test uses its own temp dir and points scraper.CACHE_FILE at
it. The removed code derived its cache path from app.py's own directory
(the repo-root cache.json), not scraper.CACHE_FILE, so os.remove is replaced
by a recording no-op and os.path.exists reports the repo-root cache.json as
present (without touching it): any attempt to delete it is observed, never
executed. The scraper network entry point is patched; no real data file is
read or written by these tests.
"""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import app as webapp
import scraper
from tests import join_all_spawned_test_threads

ROW = {
    "museum": "tfam",
    "title_zh": "測試展",
    "title_en": "Test Show",
    "dates": "2099/01/01 - 2099/12/31",
    "status": "current",
    "link": "https://example.invalid/show",
}


def _write_cache(path, age_hours=0):
    cached_at = scraper._now_tw() - timedelta(hours=age_hours)
    path.write_text(
        json.dumps({"cached_at": cached_at.isoformat(), "exhibitions": [ROW]}, ensure_ascii=False),
        encoding="utf-8",
    )


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.cache = self.dir / "cache.json"
        self.removed = []
        real_exists = os.path.exists
        repo_cache = os.path.normcase(os.path.join(os.path.dirname(os.path.abspath(webapp.__file__)), "cache.json"))
        for p in (
            patch.object(scraper, "CACHE_FILE", str(self.cache)),
            patch("os.remove", side_effect=lambda path, *a, **k: self.removed.append(os.path.normcase(str(path)))),
            patch(
                "os.path.exists",
                side_effect=lambda path: True if os.path.normcase(str(path)) == repo_cache else real_exists(path),
            ),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.repo_cache = repo_cache
        self.client = webapp.app.test_client()


class RefreshParamDoesNotDeleteCacheTest(_Base):
    def test_warm_cache_survives_refresh_param(self):
        _write_cache(self.cache)
        before = self.cache.read_bytes()
        with patch.object(scraper, "_do_scrape_all", side_effect=AssertionError("must not scrape")):
            r = self.client.get("/?refresh=1")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(self.cache.exists(), "cache.json must not be deleted by ?refresh=1")
        self.assertEqual(self.cache.read_bytes(), before)
        self.assertEqual(self.removed, [], "no cache deletion may be attempted")

    def test_same_status_and_body_shape_as_plain_index_all_langs(self):
        _write_cache(self.cache)
        with patch.object(scraper, "_do_scrape_all", side_effect=AssertionError("must not scrape")):
            for lang in ("zh", "en", "ja"):
                with self.subTest(lang=lang):
                    plain = self.client.get(f"/?lang={lang}")
                    refreshed = self.client.get(f"/?lang={lang}&refresh=1")
                    self.assertEqual(plain.status_code, 200)
                    self.assertEqual(refreshed.status_code, plain.status_code)
                    self.assertEqual(refreshed.content_type, plain.content_type)
                    self.assertEqual(len(refreshed.data) > 1000, len(plain.data) > 1000)
                    self.assertIn("測試展".encode() if lang == "zh" else b"Test", refreshed.data)

    def test_refresh_param_with_other_values_is_harmless(self):
        _write_cache(self.cache)
        before = self.cache.read_bytes()
        for q in ("/?refresh=0", "/?refresh=", "/?refresh=1&refresh=1", "/?refresh=true"):
            with self.subTest(q=q):
                self.assertEqual(self.client.get(q).status_code, 200)
        self.assertEqual(self.cache.read_bytes(), before)

    def test_canonical_ignores_refresh_param(self):
        with webapp.app.test_request_context("/?refresh=1"):
            with_param = webapp._canonical_url()
        with webapp.app.test_request_context("/"):
            plain = webapp._canonical_url()
        self.assertEqual(with_param, plain)
        with webapp.app.test_request_context("/?lang=en&refresh=1"):
            self.assertEqual(webapp._canonical_url(), webapp.SITE_URL + "/?lang=en")


class NormalCachePathsUnchangedTest(_Base):
    def test_missing_cache_scrapes_synchronously(self):
        calls = []

        def fake_scrape():
            calls.append(1)
            return [ROW]

        with patch.object(scraper, "_do_scrape_all", side_effect=fake_scrape):
            r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(calls, [1])

    def test_missing_cache_with_refresh_param_behaves_the_same(self):
        calls = []
        with patch.object(scraper, "_do_scrape_all", side_effect=lambda: calls.append(1) or [ROW]):
            r = self.client.get("/?refresh=1")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(calls, [1])

    def test_stale_cache_served_and_background_refresh_started(self):
        _write_cache(self.cache, age_hours=scraper.CACHE_TTL_HOURS + 5)
        calls = []
        scraper._bg_running = False
        with patch.object(scraper, "_do_scrape_all", side_effect=lambda: calls.append(1) or [ROW]):
            r = self.client.get("/")
            join_all_spawned_test_threads()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(calls, [1])

    def test_fresh_cache_does_not_scrape(self):
        _write_cache(self.cache)
        with patch.object(scraper, "_do_scrape_all", side_effect=AssertionError("must not scrape")):
            self.assertEqual(self.client.get("/").status_code, 200)


class OtherSurfacesUnaffectedTest(_Base):
    def test_editorial_pwa_and_detail_routes(self):
        _write_cache(self.cache)
        with patch.object(scraper, "_do_scrape_all", side_effect=AssertionError("must not scrape")):
            for path in (
                "/essays",
                "/essays/001",
                "/essays/001/second",
                "/static/manifest.json",
                "/static/sw.js",
                "/exhibition/tfam/0",
            ):
                with self.subTest(path=path):
                    self.assertEqual(self.client.get(path).status_code, 200)


if __name__ == "__main__":
    unittest.main()
