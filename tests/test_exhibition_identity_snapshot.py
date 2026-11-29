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
