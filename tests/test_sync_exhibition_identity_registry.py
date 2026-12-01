"""sync_exhibition_identity_registry.py mints a permanent exhibition_id for
any manual_exhibitions.json row not yet represented in
exhibition_identity_registry.json. It must never touch, reassign, or
duplicate an ID already issued (see docs/exhibition-identity-contract.md
and docs/exhibition-identity-cutover-gates.md: "Never reuse dry-run IDs"
applies to any already-issued ID the same way)."""
import json
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch
import sync_exhibition_identity_registry as sync_mod


def run_sync(manual_exhibitions, registry_exhibitions=None):
    with tempfile.TemporaryDirectory() as d:
        manual_path = Path(d) / "manual_exhibitions.json"
        registry_path = Path(d) / "exhibition_identity_registry.json"
        manual_path.write_text(json.dumps({"exhibitions": manual_exhibitions}), encoding="utf-8")
        if registry_exhibitions is not None:
            registry_path.write_text(
                json.dumps({"schema_version": 1, "exhibitions": registry_exhibitions}),
                encoding="utf-8",
            )
        with patch.object(sync_mod, "MANUAL_FILE", manual_path), \
             patch.object(sync_mod, "REGISTRY_FILE", registry_path):
            changed = sync_mod.run()
        final_registry = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else None
        return changed, final_registry


EXISTING = {
    "museum": "m1", "title_zh": "既存展覽", "dates": "2026/01/01 - 2026/02/01",
    "exhibition_id": str(uuid.uuid4()), "slugs": {"zh": "既存展覽", "ja": "既存展覽", "en": "existing"},
}


class SyncRegistryTests(unittest.TestCase):
    def test_new_exhibition_gets_a_permanent_id(self):
        new_row = {"museum": "m2", "title_zh": "新展覽", "dates": "2026/03/01 - 2026/04/01"}
        changed, registry = run_sync([EXISTING, new_row], [EXISTING])
        self.assertTrue(changed)
        self.assertEqual(len(registry["exhibitions"]), 2)
        minted = next(r for r in registry["exhibitions"] if r.get("title_zh") == "新展覽")
        self.assertTrue(minted["exhibition_id"])
        self.assertEqual(minted["exhibition_id"].count("-"), 4)  # looks like a UUID
        self.assertEqual(set(minted["slugs"]), {"zh", "ja", "en"})
        # the pre-existing record must be byte-for-byte untouched
        self.assertEqual(registry["exhibitions"][0], EXISTING)

    def test_rerun_is_idempotent(self):
        new_row = {"museum": "m2", "title_zh": "新展覽", "dates": "2026/03/01 - 2026/04/01"}
        with tempfile.TemporaryDirectory() as d:
            manual_path = Path(d) / "manual_exhibitions.json"
            registry_path = Path(d) / "exhibition_identity_registry.json"
            manual_path.write_text(json.dumps({"exhibitions": [EXISTING, new_row]}), encoding="utf-8")
            registry_path.write_text(json.dumps({"schema_version": 1, "exhibitions": [EXISTING]}), encoding="utf-8")
            with patch.object(sync_mod, "MANUAL_FILE", manual_path), \
                 patch.object(sync_mod, "REGISTRY_FILE", registry_path):
                self.assertTrue(sync_mod.run())
                after_first = json.loads(registry_path.read_text(encoding="utf-8"))
                self.assertFalse(sync_mod.run())
                after_second = json.loads(registry_path.read_text(encoding="utf-8"))
        self.assertEqual(after_first, after_second)

    def test_no_registry_file_yet_bootstraps_from_empty(self):
        new_row = {"museum": "m2", "title_zh": "新展覽", "dates": "2026/03/01 - 2026/04/01"}
        changed, registry = run_sync([new_row], registry_exhibitions=None)
        self.assertTrue(changed)
        self.assertEqual(len(registry["exhibitions"]), 1)

    def test_row_missing_museum_is_skipped_not_minted(self):
        bad_row = {"museum": "", "title_zh": "無効", "dates": ""}
        changed, registry = run_sync([EXISTING, bad_row], [EXISTING])
        self.assertFalse(changed)
        self.assertEqual(len(registry["exhibitions"]), 1)

    def test_two_new_rows_with_the_same_legacy_key_mint_only_one_id(self):
        a = {"museum": "m2", "title_zh": "同名展覽", "dates": "2026/05/01 - 2026/06/01"}
        b = dict(a)
        changed, registry = run_sync([EXISTING, a, b], [EXISTING])
        self.assertTrue(changed)
        self.assertEqual(len(registry["exhibitions"]), 2)

    def test_never_generates_an_id_colliding_with_an_existing_one(self):
        new_row = {"museum": "m2", "title_zh": "新展覽", "dates": "2026/03/01 - 2026/04/01"}
        with patch("uuid.uuid4", return_value=uuid.UUID(EXISTING["exhibition_id"])):
            with self.assertRaises(AssertionError):
                run_sync([EXISTING, new_row], [EXISTING])


if __name__ == "__main__":
    unittest.main()
