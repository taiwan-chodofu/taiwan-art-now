import json
import unittest
from pathlib import Path
from copy import deepcopy
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity_migration import sitemap_candidates

class BootstrapTest(unittest.TestCase):
    def test_manual_dataset(self):
        rows=json.loads(Path("manual_exhibitions.json").read_text(encoding="utf-8"))["exhibitions"]
        original=deepcopy(rows)
        records,rejected=bootstrap(rows)
        self.assertEqual(rows,original)
        self.assertEqual(len(records)+len(rejected),len(rows))
        self.assertTrue(records)
        paths,invalid=sitemap_candidates(records)
        self.assertFalse(invalid)
        self.assertEqual(len(set(paths)),3*len(records))
        print("BOOTSTRAP candidates:",len(records),"rejected:",len(rejected))
    def test_same_title_and_shared_link(self):
        row=dict(museum="m",title_zh="同名",link="https://example.com")
        records,rejected=bootstrap([row,row])
        self.assertFalse(rejected)
        self.assertNotEqual(records[0]["exhibition_id"],records[1]["exhibition_id"])
        self.assertEqual(records[0]["slugs"],records[1]["slugs"])
