"""Review-only regression for the publication projection of an approved mint (CC2GPT-0108/0109/0110).

The approved payload is bound by batch_sha256. The manual_exhibitions.json row appended for a minted record must be
EXACTLY the allowlisted projection of that record (nothing dropped, nothing invented), and an incomplete payload must
fail closed through the REAL registry transaction with registry, manual and archive left byte-identical.
Synthetic data in temporary directories only; nothing real is read or written."""
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from scripts import exhibition_identity_editorial_approval as ap
from scripts import exhibition_identity_real_driver as drv
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity_snapshot import save_snapshot
from scripts.exhibition_identity_transaction import transaction

FULL = {"museum": "m1", "title_zh": "測試展", "title_en": "Test", "dates": "2027.01.01 – 2027.02.01",
        "link": "https://example.org/x", "artists": ["甲"], "description": "d", "description_en": "d",
        "description_ja": "d", "added_at": "2026-12-30T10:00:00+09:00", "location": "loc"}
EXISTING = {"museum": "m0", "title_zh": "舊", "dates": "2026.01.01 – 2026.12.31", "link": "https://example.org/old",
            "added_at": "2026-01-01T00:00:00+09:00", "description": "o"}
BATCH = "github_pr:300"


def approval_for(items):
    return {"batch_id": BATCH, "merge_commit": "a" * 40, "merged_by": "owner",
            "batch_sha256": ap.batch_sha256(BATCH, items)}


class Env:
    """Registry seeded through the real bootstrap, plus manual/archive files, all in a temp dir."""
    def __init__(self, tmp, payload):
        self.dir = Path(tmp)
        records, rejected = bootstrap([deepcopy(EXISTING)])
        assert not rejected
        self.registry = self.dir / "registry.json"
        save_snapshot(self.registry, records, initialize=True)
        self.manual = self.dir / "manual.json"
        self.archive = self.dir / "archive.json"
        self.manual.write_text(json.dumps({"generated": "g", "exhibitions": [deepcopy(EXISTING)]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self.archive.write_text(json.dumps({"exhibitions": []}) + "\n", encoding="utf-8")
        self.items = [{"key": "01", "payload": deepcopy(payload)}]
        self.approval = approval_for(self.items)
        self.captured = {}
        self.mutate = ap.build_batch_mint_mutate(
            self.items, self.approval, self.manual, self.captured,
            project=lambda mp, recs: ap.project_manual_real(mp, recs, self.archive))

    def snapshot(self):
        return {p.name: p.read_bytes() for p in (self.registry, self.manual, self.archive)} | \
               {"has_backup": self.registry.with_name(self.registry.name + ".backup").exists()}


class PublicationProjectionTests(unittest.TestCase):
    def test_full_payload_survives_the_real_transaction_and_existing_rows_are_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = Env(tmp, FULL)
            old_manual = json.loads(e.manual.read_text(encoding="utf-8"))
            old_reg = json.loads(e.registry.read_text(encoding="utf-8"))["exhibitions"]
            new_records = transaction(e.registry, e.mutate)
            manual = json.loads(e.manual.read_text(encoding="utf-8"))
            self.assertEqual(manual["exhibitions"][:1], old_manual["exhibitions"])
            self.assertEqual(len(manual["exhibitions"]), 2)
            row = manual["exhibitions"][-1]
            self.assertTrue(row["link"])
            self.assertEqual({k: row[k] for k in FULL}, FULL)
            self.assertEqual(set(row) - set(FULL), {"exhibition_id"})
            self.assertEqual(new_records[:len(old_reg)], old_reg)
            self.assertEqual(len(new_records), len(old_reg) + 1)
            self.assertEqual(row, ap.publication_row(new_records[-1]))

    def test_incomplete_or_unpublishable_payload_fails_closed_through_the_real_transaction(self):
        cases = {
            "missing link": {k: v for k, v in FULL.items() if k != "link"},
            "blank link": dict(FULL, link="  "),
            "missing added_at": {k: v for k, v in FULL.items() if k != "added_at"},
            "status key": dict(FULL, status="current"),
            "events key": dict(FULL, events=[]),
        }
        for name, payload in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                e = Env(tmp, payload)
                before = e.snapshot()
                with self.assertRaises(ap.IncompletePublicationPayload):
                    transaction(e.registry, e.mutate)
                self.assertEqual(e.snapshot(), before)  # registry, manual, archive byte-identical; no backup written

    def test_exact_diff_checks_accept_the_projection_and_reject_dropped_changed_or_extra_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = Env(tmp, FULL)
            old_man = json.loads(e.manual.read_text(encoding="utf-8"))
            old_reg = json.loads(e.registry.read_text(encoding="utf-8"))["exhibitions"]
            recs = transaction(e.registry, e.mutate)
            new_man = json.loads(e.manual.read_text(encoding="utf-8"))
            arc = json.loads(e.archive.read_text(encoding="utf-8"))
            rec, row = recs[-1], new_man["exhibitions"][-1]
            drv.verify_exact_append(old_reg, recs, old_man, new_man, arc, arc)
            drv.verify_binding(e.items, e.approval, old_reg, recs, row)

            def mutated(**row_changes):
                m = deepcopy(new_man)
                for k, v in row_changes.items():
                    if v is None:
                        m["exhibitions"][-1].pop(k, None)
                    else:
                        m["exhibitions"][-1][k] = v
                return m
            legacy = deepcopy(new_man)
            legacy["exhibitions"][-1] = {k: rec[k] for k in ("museum", "title_zh", "dates")} | {"exhibition_id": rec["exhibition_id"]}
            for name, bad in (("dropped fields (legacy 3-field row)", legacy), ("changed link", mutated(link="https://evil.example/")),
                              ("added unapproved field", mutated(status="current")), ("removed link", mutated(link=None))):
                with self.subTest(name):
                    with self.assertRaises(drv.DiffViolation):
                        drv.verify_exact_append(old_reg, recs, old_man, bad, arc, arc)
                    with self.assertRaises(drv.DiffViolation):
                        drv.verify_binding(e.items, e.approval, old_reg, recs, bad["exhibitions"][-1])


if __name__ == "__main__":
    unittest.main()
