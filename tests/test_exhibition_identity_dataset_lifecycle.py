import json
import tempfile
import unittest
from pathlib import Path
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity_snapshot import load_snapshot, save_snapshot
from scripts.exhibition_identity_editor import update_record
from scripts.exhibition_identity_migration import sitemap_candidates
from scripts.exhibition_identity import IdentityRegistry

class DatasetLifecycleTest(unittest.TestCase):
    def test_full_dataset_restart_and_edit(self):
        rows=json.loads(Path("manual_exhibitions.json").read_text(encoding="utf-8"))["exhibitions"]
        records,rejected=bootstrap(rows)
        self.assertFalse(rejected)
        original_paths,_=sitemap_candidates(records)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"registry.json"
            save_snapshot(path,records,initialize=True)
            restored=load_snapshot(path)
            self.assertEqual(restored,records)
            edited=update_record(restored[0],{"title_zh":"Edited title","dates":"2027-01-01 ~ 2027-02-01"})
            changed=list(reversed([edited]+restored[1:]))
            save_snapshot(path,changed)
            final=load_snapshot(path)
            self.assertEqual(set(sitemap_candidates(final)[0]),set(original_paths))
            registry=IdentityRegistry(final)
            self.assertEqual(registry.lookup(edited["exhibition_id"]),edited)
            with self.assertRaises(ValueError):
                save_snapshot(path,final[:-1])
            self.assertEqual(load_snapshot(path),final)
            with self.assertRaises(FileExistsError):
                save_snapshot(path,records,initialize=True)
