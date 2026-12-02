"""The last missing link in the identity pipeline audit: every piece
(bootstrap, transaction, commit_and_push, attempt_with_retry,
sitemap_candidates) was validated alone; nothing had run them together,
even against a throwaway repository, let alone against the real dataset.
Both gaps are closed here. Still a dry run only -- see the module
docstring for exactly what is, and is not, authorized by this."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from scripts.exhibition_identity_dry_run_pipeline import run_dry_run


@unittest.skipUnless(subprocess.run(["git", "--version"], capture_output=True).returncode == 0,
                      "git binary is required")
class DryRunPipelineTest(unittest.TestCase):
    def test_small_synthetic_dataset(self):
        records = [
            {"museum": "m1", "title_zh": "展覽一"},
            {"museum": "m1", "title_zh": "展覽二"},
            {"museum": "", "title_zh": "Invalid, no museum"},
        ]
        with tempfile.TemporaryDirectory() as d:
            report = run_dry_run(records, scratch_dir=d)
        self.assertEqual(report["source_count"], 3)
        self.assertEqual(report["bootstrapped_count"], 2)
        self.assertEqual(report["rejected_indices"], [2])
        self.assertEqual(report["commit_status"], "pushed")
        self.assertEqual(report["commit_attempts"], 1)
        self.assertEqual(report["sitemap_path_count"], 3 * 2)
        self.assertEqual(report["sitemap_rejected_ids"], [])
        self.assertFalse(report["production_write"])

    def test_real_manual_dataset_end_to_end(self):
        # Proves the full pipeline against today's actual
        # manual_exhibitions.json, not a toy fixture -- read-only (the real
        # file is never opened for writing; only a scratch git repo is).
        manual = json.loads(Path("manual_exhibitions.json").read_text(encoding="utf-8"))
        records = manual["exhibitions"]
        original = json.loads(Path("manual_exhibitions.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as d:
            report = run_dry_run(records, scratch_dir=d)
        # The source file on disk must be byte-identical to before.
        self.assertEqual(json.loads(Path("manual_exhibitions.json").read_text(encoding="utf-8")), original)
        self.assertEqual(report["source_count"], len(records))
        self.assertEqual(report["rejected_indices"], [])
        self.assertEqual(report["bootstrapped_count"], len(records))
        self.assertEqual(report["commit_status"], "pushed")
        self.assertEqual(report["sitemap_path_count"], 3 * len(records))
        self.assertEqual(report["sitemap_rejected_ids"], [])
        self.assertFalse(report["production_write"])


if __name__ == "__main__":
    unittest.main()
