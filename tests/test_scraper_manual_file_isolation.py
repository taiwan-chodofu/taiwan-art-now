"""Regression coverage for #148: the test suite was able to mutate the real,
live manual_exhibitions.json / archive.json because scraper.py's own write
path (_remove_expired_from_manual) computed its target path inline via
os.path.dirname(__file__) instead of a patchable module-level constant --
unlike ARCHIVE_FILE, which already was one. A test that remembered to patch
scraper.ARCHIVE_FILE to a temp path but not this unpatchable inline path
would still silently corrupt the real manual_exhibitions.json.

scraper.MANUAL_FILE is now that missing constant, and every manual-file
reader/writer in scraper.py (the validation diff-check, _load_all_manual,
_load_fb_json, and _remove_expired_from_manual) uses it instead of
recomputing the path. These tests prove: (1) it exists and is patchable,
(2) patching it fully redirects both reads and writes away from wherever it
pointed before, and (3) driving the actual end-to-end archiving pipeline
produces the exact expected mutation -- the expired row's content actually
lands in the archive, and is actually removed from the manual list -- not
merely that "something happened" or that a response came back 200.

These tests never open the real repo-root manual_exhibitions.json / archive.json
at all (per the 2026-12-05 review: suite-wide isolation in tests/__init__.py
makes those paths unreachable under the proven-safe invocation modes
documented there -- see that file's docstring for exactly which modes those
are -- so asserting a real-file hash is redundant and was itself an
unnecessary real-data touch inside the test suite). What they assert instead
is the *content* written to the isolated fixture paths this test itself
controls.
"""
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import scraper


class ManualFileIsAPatchableConstantTest(unittest.TestCase):
    def test_manual_file_is_a_module_level_constant(self):
        self.assertTrue(hasattr(scraper, "MANUAL_FILE"))
        self.assertTrue(str(scraper.MANUAL_FILE).endswith("manual_exhibitions.json"))


class RemoveExpiredFromManualIsolationTest(unittest.TestCase):
    """Directly exercises the exact function that used to be unpatchable."""

    def _run_with_temp_manual(self, rows, expired):
        with tempfile.TemporaryDirectory() as d:
            manual_path = Path(d) / "manual_exhibitions.json"
            manual_path.write_text(json.dumps({"exhibitions": rows}, ensure_ascii=False), encoding="utf-8")
            with patch.object(scraper, "MANUAL_FILE", manual_path):
                scraper._remove_expired_from_manual(expired)
            return json.loads(manual_path.read_text(encoding="utf-8"))

    def test_patched_manual_file_is_the_one_actually_modified(self):
        kept_row = {"museum": "m1", "title_zh": "開催中", "dates": "2099/01/01 - 2099/02/01"}
        expired_row = {"museum": "m1", "title_zh": "終了済み", "dates": "2020/01/01 - 2020/02/01"}
        result = self._run_with_temp_manual([kept_row, expired_row], [expired_row])
        self.assertEqual(len(result["exhibitions"]), 1)
        self.assertEqual(result["exhibitions"][0]["title_zh"], "開催中")


class LoadAllManualAndLoadFbJsonIsolationTest(unittest.TestCase):
    """The read-side helpers must honor the same patched constant, so a test
    that patches MANUAL_FILE gets fully isolated reads too, not just writes."""

    def test_load_all_manual_reads_from_patched_path_not_the_real_one(self):
        with tempfile.TemporaryDirectory() as d:
            manual_path = Path(d) / "manual_exhibitions.json"
            row = {"museum": "temp-only-museum", "title_zh": "一時データ", "dates": "2099/01/01 - 2099/02/01"}
            manual_path.write_text(json.dumps({"exhibitions": [row]}, ensure_ascii=False), encoding="utf-8")
            with patch.object(scraper, "MANUAL_FILE", manual_path):
                result = scraper._load_all_manual()
        self.assertTrue(any(ex.get("museum") == "temp-only-museum" for ex in result))

    def test_load_fb_json_reads_from_patched_path_not_the_real_one(self):
        with tempfile.TemporaryDirectory() as d:
            manual_path = Path(d) / "manual_exhibitions.json"
            row = {"museum": "temp-only-museum", "title_zh": "一時データ", "dates": "2099/01/01 - 2099/02/01"}
            manual_path.write_text(json.dumps({"exhibitions": [row]}, ensure_ascii=False), encoding="utf-8")
            with patch.object(scraper, "MANUAL_FILE", manual_path):
                result = scraper._load_fb_json("temp-only-museum")
        self.assertEqual(len(result), 1)


class ArchivingPipelineEndToEndIsolationTest(unittest.TestCase):
    """Drives _remove_expired -> _archive_exhibitions -> _remove_expired_from_manual
    (the real call chain _do_scrape_all uses) end to end against isolated
    fixture files only, and asserts the *actual content* of the mutation --
    the expired row's own title/museum/dates reaching the archive file, and
    disappearing from the manual file -- not merely a byte-count or a status
    code. This is the direct regression check for the #148 incident itself,
    not just unit-level coverage of the individual functions."""

    def test_full_archiving_chain_moves_expired_content_from_manual_to_archive(self):
        # Relative to "now" at test-run time, not a fixed calendar date: must
        # stay in the past (expired) AND within ARCHIVE_RETENTION_DAYS (365
        # days) of "now" no matter how far in the future this test actually
        # runs. A fixed date (e.g. a literal "2026/10/01") would eventually
        # either still be in the past-but-safe window, or -- if this test is
        # run far enough into the future -- fall outside the 365-day
        # retention window and get silently dropped by _archive_exhibitions()
        # before the assertion below ever sees it, exactly as happened once
        # already with an earlier fixed-"2020"-date version of this fixture.
        now = datetime.now()
        expired_start = (now - timedelta(days=30)).strftime("%Y/%m/%d")
        expired_end = (now - timedelta(days=15)).strftime("%Y/%m/%d")
        with tempfile.TemporaryDirectory() as d:
            manual_path = Path(d) / "manual_exhibitions.json"
            archive_path = Path(d) / "archive.json"
            expired_row = {
                "museum": "zzz-isolation-test",
                "title_zh": "隔離テスト終了済み",
                "dates": f"{expired_start} - {expired_end}",
            }
            current_row = {
                "museum": "zzz-isolation-test",
                "title_zh": "隔離テスト開催中",
                "dates": "2099/01/01 - 2099/02/01",
            }
            manual_path.write_text(
                json.dumps({"exhibitions": [expired_row, current_row]}, ensure_ascii=False),
                encoding="utf-8",
            )
            with patch.object(scraper, "MANUAL_FILE", manual_path), \
                 patch.object(scraper, "ARCHIVE_FILE", archive_path):
                scraper._remove_expired([dict(expired_row), dict(current_row)])

            # Content check on the archive: the expired row's own title must
            # actually be present there, not merely "some file got created."
            self.assertTrue(archive_path.exists())
            archived = json.loads(archive_path.read_text(encoding="utf-8"))["exhibitions"]
            self.assertEqual(len(archived), 1)
            self.assertEqual(archived[0]["title_zh"], "隔離テスト終了済み")
            self.assertEqual(archived[0]["museum"], "zzz-isolation-test")

            # Content check on the manual file: the expired row must actually
            # be gone, and the current one must actually remain -- a removal
            # check, not just a changed byte count.
            remaining = json.loads(manual_path.read_text(encoding="utf-8"))["exhibitions"]
            self.assertEqual(len(remaining), 1)
            self.assertEqual(remaining[0]["title_zh"], "隔離テスト開催中")
            self.assertNotIn("隔離テスト終了済み", [ex.get("title_zh") for ex in remaining])


class BackgroundThreadIsTrackedAndJoinableTest(unittest.TestCase):
    """fetch_all_exhibitions() spawns threading.Thread(target=_bg_refresh,
    daemon=True) when a stale (TTL-expired but non-empty) cache already
    exists. No other test in this suite populates the isolated CACHE_FILE
    with stale content, so this path is not otherwise exercised -- this test
    exists specifically to prove tests/__init__.py's tracking-thread shim
    lets a test deterministically join that thread before asserting on
    shared state, rather than leaving it to finish on its own schedule
    (which could otherwise race a later test's own path patches)."""

    def test_stale_cache_spawns_a_trackable_thread_that_can_be_explicitly_joined(self):
        import tests as tests_pkg

        with tempfile.TemporaryDirectory() as d:
            cache_path = Path(d) / "cache.json"
            stale_payload = {
                "cached_at": (datetime.now() - timedelta(hours=100)).isoformat(),
                "exhibitions": [{"museum": "stale-seed", "title_zh": "x", "dates": "2099/01/01 - 2099/02/01"}],
            }
            cache_path.write_text(json.dumps(stale_payload, ensure_ascii=False), encoding="utf-8")

            calls = []

            def fake_do_scrape_all():
                calls.append("ran")
                return []

            with patch.object(scraper, "CACHE_FILE", cache_path), \
                 patch.object(scraper, "_bg_running", False), \
                 patch.object(scraper, "_do_scrape_all", fake_do_scrape_all):
                result = scraper.fetch_all_exhibitions()
                # The stale data is returned immediately, before the
                # background refresh necessarily completes...
                self.assertEqual(len(result), 1)
                self.assertEqual(result[0]["museum"], "stale-seed")
                # ...so without an explicit join, asserting on `calls` or
                # `_bg_running` right here would be a race. Explicitly join
                # every thread this call may have spawned before asserting.
                tests_pkg.join_all_spawned_test_threads()

            self.assertEqual(calls, ["ran"])
            self.assertFalse(scraper._bg_running)


if __name__ == "__main__":
    unittest.main()
