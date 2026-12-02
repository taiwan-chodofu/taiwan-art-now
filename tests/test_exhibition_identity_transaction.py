import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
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

    def test_concurrent_transactions_serialize_without_lost_updates(self):
        # Proves the fcntl.flock actually does its job: without it, two
        # overlapping read-modify-write cycles on the same path would race
        # and silently lose whichever one wrote last to be read first.
        records,rejected=bootstrap([dict(museum="m",title_zh="seed")])
        self.assertFalse(rejected)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"registry.json"
            save_snapshot(path,records,initialize=True)
            errors=[]
            def worker(title):
                def mutate(rows):
                    new,rej=bootstrap([dict(museum="m",title_zh=title)])
                    if rej:
                        raise ValueError("unexpected rejection")
                    return rows+new
                try:
                    transaction(path,mutate)
                except Exception as e:
                    errors.append(e)
            threads=[threading.Thread(target=worker,args=(f"concurrent-{i}",)) for i in range(8)]
            for t in threads: t.start()
            for t in threads: t.join()
            self.assertEqual(errors,[])
            final=load_snapshot(path)
            self.assertEqual(len(final),1+8)
            self.assertEqual(len({r["exhibition_id"] for r in final}),1+8)

    def test_interrupted_atomic_rename_leaves_previous_state_intact(self):
        # Simulates a process kill (or any failure) between the temp file's
        # fsync and the final atomic rename -- the one moment save_snapshot
        # cannot make atomic by itself. The main file must still read back
        # exactly what it was before this transaction ever started; never a
        # partial, empty, or otherwise corrupted file.
        records,rejected=bootstrap([dict(museum="m",title_zh="A")])
        self.assertFalse(rejected)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"registry.json"
            save_snapshot(path,records,initialize=True)
            with patch("os.replace",side_effect=OSError("simulated kill before rename")):
                with self.assertRaises(OSError):
                    transaction(path,lambda rows:rows+bootstrap([dict(museum="m",title_zh="B")])[0])
            self.assertEqual(load_snapshot(path),records)

    def test_simulated_disk_full_during_write_leaves_previous_state_intact(self):
        records,rejected=bootstrap([dict(museum="m",title_zh="A")])
        self.assertFalse(rejected)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"registry.json"
            save_snapshot(path,records,initialize=True)
            with patch("os.fsync",side_effect=OSError(28,"No space left on device")):
                with self.assertRaises(OSError):
                    transaction(path,lambda rows:rows+bootstrap([dict(museum="m",title_zh="B")])[0])
            self.assertEqual(load_snapshot(path),records)

    def test_malformed_json_on_disk_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"registry.json"
            path.write_text("{not valid json",encoding="utf-8")
            with self.assertRaises(json.JSONDecodeError):
                transaction(path,lambda rows:rows)

    def test_mutation_producing_a_duplicate_id_is_rejected_before_any_write(self):
        records,rejected=bootstrap([dict(museum="m",title_zh="A")])
        self.assertFalse(rejected)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"registry.json"
            save_snapshot(path,records,initialize=True)
            with self.assertRaises(ValueError):
                transaction(path,lambda rows:rows+[dict(rows[0])])
            self.assertEqual(load_snapshot(path),records)

    def test_mutation_producing_a_missing_id_is_rejected_before_any_write(self):
        records,rejected=bootstrap([dict(museum="m",title_zh="A")])
        self.assertFalse(rejected)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"registry.json"
            save_snapshot(path,records,initialize=True)
            with self.assertRaises(ValueError):
                transaction(path,lambda rows:rows+[dict(museum="m",title_zh="no id")])
            self.assertEqual(load_snapshot(path),records)

    def test_corrupted_backup_blocks_further_transactions_rather_than_silently_skipping_it(self):
        # Once a backup exists, every later transaction's own backup write
        # re-validates the OLD backup content via load_snapshot (see
        # save_snapshot's own subset check) before overwriting it. A
        # corrupted backup file therefore fails the whole transaction
        # closed, rather than silently proceeding with no safety net --
        # worth knowing operationally: a corrupted backup is a hard stop,
        # not a soft warning, until someone repairs or removes it by hand.
        records,rejected=bootstrap([dict(museum="m",title_zh="A")])
        self.assertFalse(rejected)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"registry.json"
            save_snapshot(path,records,initialize=True)
            transaction(path,lambda rows:rows+bootstrap([dict(museum="m",title_zh="B")])[0])
            backup=path.with_name(path.name+".backup")
            backup.write_text("{corrupted",encoding="utf-8")
            with self.assertRaises(json.JSONDecodeError):
                transaction(path,lambda rows:rows+bootstrap([dict(museum="m",title_zh="C")])[0])
            # The main file is untouched by the failed transaction (mutate's
            # result was never reached far enough to overwrite it).
            self.assertEqual(len(load_snapshot(path)),2)
