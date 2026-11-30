"""Unit tests for the CI-only backup-corruption drill helper."""
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from corrupt_backup_byte import corrupt


class CorruptBackupByteTests(unittest.TestCase):
    def test_changes_checksum_without_changing_length(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'dump.bin'
            original = bytes(range(256)) * 4
            path.write_bytes(original)
            before = hashlib.sha256(original).hexdigest()
            corrupt(path)
            after_bytes = path.read_bytes()
            self.assertEqual(len(after_bytes), len(original))
            self.assertNotEqual(hashlib.sha256(after_bytes).hexdigest(), before)
            self.assertNotEqual(after_bytes, original)

    def test_refuses_an_empty_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'empty.bin'
            path.write_bytes(b'')
            with self.assertRaises(ValueError):
                corrupt(path)


if __name__ == '__main__':
    unittest.main()
