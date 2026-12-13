"""Tests for the suite-wide isolation added in tests/__init__.py (follow-up to #148):
redirected DETAILS/validation/dedup log paths, the repo-root delete guard, the
/?refresh=1 inert-parameter check (PR #174 removed the public cache deletion),
and the external-network denial guard."""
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


class RefreshParamInertTest(unittest.TestCase):
    def test_refresh_param_is_inert_and_retains_the_cache_next_to_app_file(self):
        # /?refresh=1 no longer deletes cache.json (PR #174): the param is inert.
        with tempfile.TemporaryDirectory() as d:
            cache = Path(d) / "cache.json"
            cache.write_text("{}", encoding="utf-8")
            before = cache.read_bytes()
            with patch.object(webapp, "__file__", str(Path(d) / "app.py")), \
                 patch.object(webapp, "_load_master", return_value={"museums": [], "regions": {}, "categories": {}}), \
                 patch.object(webapp, "fetch_all_exhibitions", return_value=[]), \
                 patch.object(webapp, "render_template", return_value="ok"):
                resp = webapp.app.test_client().get("/?refresh=1")
            self.assertEqual(resp.status_code, 200)
            self.assertTrue(cache.exists())
            self.assertEqual(cache.read_bytes(), before)

    def test_delete_guard_allows_temp_cache_named_like_a_repo_file(self):
        # Guard still permits deleting a same-named file outside the real repo
        # (previously covered implicitly by the refresh test).
        with tempfile.TemporaryDirectory() as d:
            cache = Path(d) / "cache.json"
            cache.write_text("{}", encoding="utf-8")
            os.remove(cache)
            self.assertFalse(cache.exists())

    def test_delete_guard_refuses_real_repo_files(self):
        with self.assertRaises(PermissionError):
            os.remove(REAL_ROOT / "cache.json")
        with self.assertRaises(PermissionError):
            os.unlink(REAL_ROOT / "cache.json")


_HAS_DIR_FD = tests._real_unlink in os.supports_dir_fd
_REAL_NAMES = ("registry.json", "archive.json", "registry.json.backup")


@unittest.skipUnless(_HAS_DIR_FD, "os.unlink(dir_fd=...) unsupported on this platform")
class DirFdUnlinkGuardTest(unittest.TestCase):
    """CI regression (Python 3.12.16): shutil.rmtree / tempfile cleanup calls
    os.unlink(<bare name>, dir_fd=<tmpdir fd>). The guard used to resolve the
    bare name against the process cwd (the repo root in CI), refusing to delete
    temp files that merely share a name with a real repo file."""

    def _open_dir(self, path):
        fd = os.open(str(path), os.O_RDONLY)
        self.addCleanup(os.close, fd)
        return fd

    def test_dir_fd_unlink_of_temp_file_named_like_repo_file_succeeds(self):
        for name in _REAL_NAMES:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as d:
                (Path(d) / name).write_text("x", encoding="utf-8")
                fd = os.open(d, os.O_RDONLY)
                try:
                    os.unlink(name, dir_fd=fd)
                finally:
                    os.close(fd)
                self.assertFalse((Path(d) / name).exists())

    def test_rmtree_and_tempdir_cleanup_with_repo_like_names_succeed(self):
        import shutil
        td = tempfile.TemporaryDirectory()
        for name in _REAL_NAMES:
            (Path(td.name) / name).write_text("x", encoding="utf-8")
        td.cleanup()  # must not raise PermissionError
        self.assertFalse(Path(td.name).exists())
        with tempfile.TemporaryDirectory() as d2:
            (Path(d2) / "sub").mkdir()
            (Path(d2) / "sub" / "archive.json").write_text("x", encoding="utf-8")
            shutil.rmtree(Path(d2) / "sub")
            self.assertFalse((Path(d2) / "sub").exists())

    def test_dir_fd_pointing_at_real_root_is_refused(self):
        # Nonexistent probe name: if the guard ever failed this would raise
        # FileNotFoundError (test fails) instead of deleting a real file.
        fd = self._open_dir(REAL_ROOT)
        with self.assertRaises(PermissionError):
            os.unlink("no_such_probe_file.json", dir_fd=fd)
        with self.assertRaises(PermissionError):
            os.remove("no_such_probe_file.json", dir_fd=fd)

    def test_dir_fd_pointing_at_real_subdirectory_is_refused(self):
        fd = self._open_dir(REAL_ROOT / "tests")
        with self.assertRaises(PermissionError):
            os.unlink("no_such_probe_file.json", dir_fd=fd)

    def test_absolute_and_relative_paths_to_real_files_still_refused(self):
        with tempfile.TemporaryDirectory() as fake:
            fake_root = Path(fake).resolve()
            victim = fake_root / "registry.json"
            victim.write_text("keep", encoding="utf-8")
            cwd = os.getcwd()
            with patch.object(tests, "_REAL_ROOT", fake_root):
                os.chdir(fake_root)
                try:
                    with self.assertRaises(PermissionError):
                        os.unlink(str(victim))  # absolute
                    with self.assertRaises(PermissionError):
                        os.unlink("registry.json")  # relative, no dir_fd
                    fd = self._open_dir(fake_root)
                    with self.assertRaises(PermissionError):
                        os.unlink("registry.json", dir_fd=fd)  # existing real file
                finally:
                    os.chdir(cwd)
            self.assertEqual(victim.read_text(encoding="utf-8"), "keep")

    def test_fallback_without_fd_path_lookup_refuses_same_file_only(self):
        # Platforms where the fd cannot be mapped to a path: the guard falls
        # back to a same-file (dev/inode) check against <real root>/<name>.
        with tempfile.TemporaryDirectory() as fake, tempfile.TemporaryDirectory() as other:
            fake_root = Path(fake).resolve()
            (fake_root / "archive.json").write_text("keep", encoding="utf-8")
            (Path(other) / "archive.json").write_text("tmp", encoding="utf-8")
            with patch.object(tests, "_REAL_ROOT", fake_root), \
                 patch.object(tests, "_dir_fd_path", return_value=None):
                fd = self._open_dir(fake_root)
                with self.assertRaises(PermissionError):
                    os.unlink("archive.json", dir_fd=fd)
                ofd = self._open_dir(other)
                os.unlink("archive.json", dir_fd=ofd)  # same name, different file: allowed
            self.assertTrue((fake_root / "archive.json").exists())
            self.assertFalse((Path(other) / "archive.json").exists())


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
