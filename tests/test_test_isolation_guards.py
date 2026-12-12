"""Tests for the suite-wide isolation added in tests/__init__.py (follow-up to #148):
redirected DETAILS/validation/dedup log paths, the repo-root delete guard, the
?refresh=1 cache deletion, and the external-network denial guard."""
import hashlib
import os
import socket
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

import app as webapp
import scraper
import tests
import validate_exhibitions

REAL_ROOT = Path(scraper.__file__).resolve().parent


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class WritePathIsolationTest(unittest.TestCase):
    def test_paths_are_redirected_out_of_the_repo(self):
        for path in (scraper.DETAILS_FILE, scraper.VALIDATION_LOG_FILE,
                     scraper.DEDUP_LOG_FILE, validate_exhibitions.VALIDATION_LOG_FILE,
                     scraper.MANUAL_FILE, scraper.ARCHIVE_FILE, scraper.CACHE_FILE):
            with self.subTest(path=str(path)):
                self.assertNotEqual(Path(path).resolve().parent, REAL_ROOT)

    def test_saving_details_and_validation_log_leave_real_files_untouched(self):
        real_details = REAL_ROOT / "exhibition_details.json"
        real_log = REAL_ROOT / "validation_log.txt"
        before = (_sha(real_details), _sha(real_log))
        scraper._save_details_cache({"https://example.invalid/x": {"description": "t"}})
        with open(validate_exhibitions.VALIDATION_LOG_FILE, "a", encoding="utf-8") as f:
            f.write("probe\n")
        self.assertEqual(before, (_sha(real_details), _sha(real_log)))

    def test_runtime_default_paths_are_unchanged(self):
        # Load scraper.py from source under another name (no isolation applied):
        # the new constants must equal the old inline os.path.join(<repo>, name).
        import importlib.util
        spec = importlib.util.spec_from_file_location("scraper_default_probe", REAL_ROOT / "scraper.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.VALIDATION_LOG_FILE, os.path.join(str(REAL_ROOT), "validation_log.txt"))
        self.assertEqual(mod.DEDUP_LOG_FILE, os.path.join(str(REAL_ROOT), "dedup_log.txt"))
        self.assertEqual(mod.DETAILS_FILE, os.path.join(str(REAL_ROOT), "exhibition_details.json"))


class RefreshCacheDeletionTest(unittest.TestCase):
    def test_refresh_param_deletes_only_the_cache_next_to_app_file(self):
        with tempfile.TemporaryDirectory() as d:
            cache = Path(d) / "cache.json"
            cache.write_text("{}", encoding="utf-8")
            with patch.object(webapp, "__file__", str(Path(d) / "app.py")), \
                 patch.object(webapp, "_load_master", return_value={"museums": [], "regions": {}, "categories": {}}), \
                 patch.object(webapp, "fetch_all_exhibitions", return_value=[]), \
                 patch.object(webapp, "render_template", return_value="ok"):
                webapp.app.test_client().get("/?refresh=1")
            self.assertFalse(cache.exists())

    def test_delete_guard_refuses_real_repo_files(self):
        with self.assertRaises(PermissionError):
            os.remove(REAL_ROOT / "cache.json")
        with self.assertRaises(PermissionError):
            os.unlink(REAL_ROOT / "cache.json")


class NetworkDenialTest(unittest.TestCase):
    def test_external_dns_and_connect_are_blocked(self):
        with self.assertRaises(tests.NetworkAccessBlocked):
            socket.getaddrinfo("example.com", 443)
        with self.assertRaises(tests.NetworkAccessBlocked):
            socket.create_connection(("93.184.216.34", 80), timeout=1)

    def test_requests_and_urllib_are_blocked(self):
        import requests
        with self.assertRaises(Exception) as cm:
            requests.get("https://example.com/", timeout=2)
        self.assertIn("test isolation", str(cm.exception))
        with self.assertRaises(Exception) as cm:
            urllib.request.urlopen("https://example.com/", timeout=2)
        self.assertIn("test isolation", str(cm.exception))

    def test_loopback_is_allowed_by_the_guard(self):
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        try:
            cli = socket.create_connection(("127.0.0.1", srv.getsockname()[1]), timeout=2)
            cli.close()
        finally:
            srv.close()


if __name__ == "__main__":
    unittest.main()
