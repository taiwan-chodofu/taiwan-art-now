import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.exhibition_identity_snapshot import load_snapshot, save_snapshot

A = {"exhibition_id":"c13b2097-03c7-4d8d-9e47-73df7cf8a129", "title_zh":"X"}

class SnapshotTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/"registry.json"
    def test_restart_and_edit(self):
        save_snapshot(self.path,[A],initialize=True)
        save_snapshot(self.path,[dict(A,title_zh="Y")])
        self.assertEqual(load_snapshot(self.path)[0]["title_zh"],"Y")
    def test_corruption(self):
        self.path.write_text("{")
        with self.assertRaises(ValueError):
            save_snapshot(self.path,[A])
        self.assertEqual(self.path.read_text(),"{")
    def test_no_removal_or_duplicates(self):
        save_snapshot(self.path,[A],initialize=True)
        original=self.path.read_bytes()
        for records in ([],[A,A],[{}]):
            with self.assertRaises(ValueError):
                save_snapshot(self.path,records)
            self.assertEqual(self.path.read_bytes(),original)
    def test_interrupted_replace(self):
        save_snapshot(self.path,[A],initialize=True)
        original=self.path.read_bytes()
        with patch("scripts.exhibition_identity_snapshot.os.replace",side_effect=OSError("failure")):
            with self.assertRaises(OSError):
                save_snapshot(self.path,[dict(A,title_zh="Y")])
        self.assertEqual(self.path.read_bytes(),original)
        self.assertEqual(list(self.path.parent.iterdir()),[self.path])
    def test_explicit_initialization(self):
        with self.assertRaises(FileNotFoundError):
            save_snapshot(self.path,[A])
        save_snapshot(self.path,[A],initialize=True)
        with self.assertRaises(FileExistsError):
            save_snapshot(self.path,[A],initialize=True)
    def test_restoring_a_stale_backup_over_newer_writes_is_rejected(self):
        # Contract (exhibition-identity-cutover-gates.md, "Rollback"): "Do not
        # discard the registry or restore stale user maps over newer writes."
        # A stale backup/export taken before B was added must never be
        # writable back over current state once B exists -- that would
        # silently erase B's identity, not "roll back" anything.
        B = dict(A, exhibition_id="2f6a6e1d-8b8a-4a7b-9e0e-6a6c1a9a9b11", title_zh="B")
        save_snapshot(self.path,[A],initialize=True)
        stale_backup=[A]
        save_snapshot(self.path,[A,B])
        current=self.path.read_bytes()
        with self.assertRaises(ValueError):
            save_snapshot(self.path,stale_backup)
        self.assertEqual(self.path.read_bytes(),current)
        self.assertEqual({r["exhibition_id"] for r in load_snapshot(self.path)},
                          {A["exhibition_id"], B["exhibition_id"]})
