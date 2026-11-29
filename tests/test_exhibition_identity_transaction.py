import tempfile
import unittest
from pathlib import Path
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity_snapshot import save_snapshot,load_snapshot
from scripts.exhibition_identity_transaction import transaction

class TransactionTest(unittest.TestCase):
    def test_backup_and_rejection(self):
        records,rejected=bootstrap([dict(museum="m",title_zh="A")])
        self.assertFalse(rejected)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"registry.json"
            save_snapshot(path,records,initialize=True)
            updated=transaction(path,lambda rows:[dict(rows[0],title_zh="B")])
            self.assertEqual(load_snapshot(path),updated)
            backup=path.with_name(path.name+".backup")
            self.assertEqual(load_snapshot(backup),records)
            with self.assertRaises(ValueError):
                transaction(path,lambda rows:[])
            self.assertEqual(load_snapshot(path),updated)
            self.assertEqual(load_snapshot(backup),records)
