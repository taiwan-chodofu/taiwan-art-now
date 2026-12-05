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
(2) patching it fully redirects both reads and writes away from the real
file, and (3) the real repo-root manual_exhibitions.json is byte-for-byte
untouched by driving the actual archiving pipeline end to end.

Never remove the real-file untouched assertions below to "simplify" this
file -- that is the entire point of this regression test.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import scraper

REPO_MANUAL_FILE = Path(__file__).resolve().parents[1] / "manual_exhibitions.json"
REPO_ARCHIVE_FILE = Path(__file__).resolve().parents[1] / "archive.json"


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

    def test_real_repo_manual_file_is_never_touched_while_patched(self):
        before = REPO_MANUAL_FILE.read_bytes() if REPO_MANUAL_FILE.exists() else None
        expired_row = {"museum": "zzz-does-not-exist", "title_zh": "終了済み", "dates": "2020/01/01 - 2020/02/01"}
        self._run_with_temp_manual([expired_row], [expired_row])
        after = REPO_MANUAL_FILE.read_bytes() if REPO_MANUAL_FILE.exists() else None
        self.assertEqual(before, after)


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
    (the real call chain _do_scrape_all uses) end to end, fully isolated, and
    proves both real files are untouched -- this is the direct regression
    check for the #148 incident itself, not just the unit-level fix."""

    def test_full_archiving_chain_never_touches_either_real_file(self):
        manual_before = REPO_MANUAL_FILE.read_bytes() if REPO_MANUAL_FILE.exists() else None
        archive_before = REPO_ARCHIVE_FILE.read_bytes() if REPO_ARCHIVE_FILE.exists() else None

        with tempfile.TemporaryDirectory() as d:
            manual_path = Path(d) / "manual_exhibitions.json"
            archive_path = Path(d) / "archive.json"
            expired_row = {
                "museum": "zzz-isolation-test",
                "title_zh": "隔離テスト終了済み",
                "dates": "2020/01/01 - 2020/02/01",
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

            self.assertTrue(archive_path.exists())
            remaining = json.loads(manual_path.read_text(encoding="utf-8"))["exhibitions"]
            self.assertEqual(len(remaining), 1)
            self.assertEqual(remaining[0]["title_zh"], "隔離テスト開催中")

        manual_after = REPO_MANUAL_FILE.read_bytes() if REPO_MANUAL_FILE.exists() else None
        archive_after = REPO_ARCHIVE_FILE.read_bytes() if REPO_ARCHIVE_FILE.exists() else None
        self.assertEqual(manual_before, manual_after)
        self.assertEqual(archive_before, archive_after)


if __name__ == "__main__":
    unittest.main()
