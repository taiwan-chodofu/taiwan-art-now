"""Fail-closed behaviour of scraper._archive_exhibitions (disposable temp files only)."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import scraper


def _fmt(d):
    return d.strftime("%Y/%m/%d")


class RuntimeArchiveWriterFailClosedTest(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        d = Path(self._td.name)
        self.manual = d / "manual_exhibitions.json"
        self.archive = d / "archive.json"
        now = datetime.now()
        self.expired = {"museum": "m1", "title_zh": "終了済み",
                        "dates": "%s - %s" % (_fmt(now - timedelta(days=30)), _fmt(now - timedelta(days=15)))}
        self.active = {"museum": "m1", "title_zh": "開催中", "dates": "2099/01/01 - 2099/02/01"}
        self.manual_text = json.dumps({"exhibitions": [self.expired, self.active]}, ensure_ascii=False, indent=2) + "\n"
        self.manual.write_text(self.manual_text, encoding="utf-8", newline="")
        p1 = patch.object(scraper, "MANUAL_FILE", self.manual)
        p2 = patch.object(scraper, "ARCHIVE_FILE", self.archive)
        p1.start(); p2.start()
        self.addCleanup(p1.stop); self.addCleanup(p2.stop)

    def _bytes(self, p):
        return p.read_bytes() if p.exists() else None

    def _leftovers(self):
        return [p.name for p in Path(self._td.name).iterdir() if p.name.endswith(".tmp")]

    def test_malformed_or_schema_invalid_archive_leaves_both_files_untouched(self):
        for bad in (b"{not json", b'{"other": []}', b'{"exhibitions": {}}',
                    b'{"exhibitions": [1, "x"]}', b"[]", b"\xff\xfe"):
            with self.subTest(bad=bad):
                self.archive.write_bytes(bad)
                before_m = self._bytes(self.manual)
                scraper._archive_exhibitions([dict(self.expired)])
                self.assertEqual(self.archive.read_bytes(), bad)
                self.assertEqual(self._bytes(self.manual), before_m)
                self.assertEqual(self._leftovers(), [])

    def test_malformed_manual_leaves_both_files_untouched(self):
        self.manual.write_bytes(b'{"exhibitions": "oops"}')
        self.archive.write_text('{"exhibitions": []}', encoding="utf-8")
        scraper._archive_exhibitions([dict(self.expired)])
        self.assertEqual(self.manual.read_bytes(), b'{"exhibitions": "oops"}')
        self.assertEqual(self.archive.read_text(encoding="utf-8"), '{"exhibitions": []}')

    def test_staging_failure_preserves_both_originals_and_manual_records(self):
        self.archive.write_text('{"exhibitions": []}', encoding="utf-8")
        before_a = self.archive.read_bytes()
        real = scraper._stage_text
        calls = []

        def flaky(path, text):
            calls.append(path)
            if len(calls) == 2:  # archive staged OK, manual staging fails
                raise OSError("disk full")
            return real(path, text)

        with patch.object(scraper, "_stage_text", flaky):
            scraper._archive_exhibitions([dict(self.expired)])
        self.assertEqual(self.archive.read_bytes(), before_a)
        self.assertEqual(self.manual.read_text(encoding="utf-8"), self.manual_text)
        self.assertEqual(self._leftovers(), [])

    def test_manual_replace_failure_keeps_archive_and_is_retryable(self):
        real = os.replace
        n = []

        def flaky(src, dst):
            n.append(dst)
            if len(n) == 2:
                raise OSError("replace failed")
            return real(src, dst)

        with patch.object(scraper.os, "replace", flaky):
            scraper._archive_exhibitions([dict(self.expired)])
        self.assertEqual(self.manual.read_text(encoding="utf-8"), self.manual_text)
        self.assertEqual(len(json.loads(self.archive.read_text(encoding="utf-8"))["exhibitions"]), 1)
        self.assertEqual(self._leftovers(), [])
        scraper._archive_exhibitions([dict(self.expired)])  # retry
        self.assertEqual(len(json.loads(self.archive.read_text(encoding="utf-8"))["exhibitions"]), 1)
        rows = json.loads(self.manual.read_text(encoding="utf-8"))["exhibitions"]
        self.assertEqual([r["title_zh"] for r in rows], ["開催中"])

    def test_normal_run_moves_row_and_missing_archive_is_created(self):
        scraper._archive_exhibitions([dict(self.expired)])
        arch = json.loads(self.archive.read_text(encoding="utf-8"))["exhibitions"]
        self.assertEqual([r["title_zh"] for r in arch], ["終了済み"])
        self.assertEqual([r["title_zh"] for r in json.loads(self.manual.read_text(encoding="utf-8"))["exhibitions"]], ["開催中"])
        self.assertTrue(self.manual.read_bytes().endswith(b"\n"))

    def test_dedup_and_retention_unchanged(self):
        old = {"museum": "m1", "title_zh": "古い", "dates": "2000/01/01 - 2000/02/01"}
        self.archive.write_text(json.dumps({"exhibitions": [old, self.expired]}, ensure_ascii=False), encoding="utf-8")
        scraper._archive_exhibitions([dict(self.expired)])
        arch = json.loads(self.archive.read_text(encoding="utf-8"))["exhibitions"]
        self.assertEqual([r["title_zh"] for r in arch], ["終了済み"])

    def test_standalone_manual_cleanup_fails_closed(self):
        self.manual.write_bytes(b"{broken")
        scraper._remove_expired_from_manual([dict(self.expired)])
        self.assertEqual(self.manual.read_bytes(), b"{broken")


if __name__ == "__main__":
    unittest.main()
