"""sync_exhibition_identity_registry.py mints a permanent exhibition_id for
any manual_exhibitions.json row not yet represented in
exhibition_identity_registry.json. It must never touch, reassign, or
duplicate an ID already issued (see docs/exhibition-identity-contract.md
and docs/exhibition-identity-cutover-gates.md: "Never reuse dry-run IDs"
applies to any already-issued ID the same way).

RETIRED 2026-12-05 (see the module's own docstring and docs/ai-handoff/CURRENT.md,
same date): this writer ran autonomously via a daily cron, committing and pushing
straight to main, with no idempotency/provenance field and no identity_lifecycle
tag. `WriterRetirementGateTests` below is the actual regression coverage for the
retirement; `SyncRegistryMintingLogicTests` (unchanged logic, now run with the gate
explicitly patched open) is kept only as historical coverage for the minting logic
itself, in case a future, separately-reviewed real-write mechanism wants to reuse it
-- it is not evidence that this script may run in production today."""
import ast
import json
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import Mock, patch
import sync_exhibition_identity_registry as sync_mod

ROOT = Path(__file__).resolve().parents[1]


def run_sync(manual_exhibitions, registry_exhibitions=None):
    """Historical-coverage helper only -- explicitly patches WRITER_RETIRED to False
    so the underlying minting logic can still be exercised in tests even though the
    real module defaults to retired. Never do this outside a test."""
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
             patch.object(sync_mod, "REGISTRY_FILE", registry_path), \
             patch.object(sync_mod, "WRITER_RETIRED", False):
            changed = sync_mod.run()
        final_registry = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else None
        return changed, final_registry


EXISTING = {
    "museum": "m1", "title_zh": "既存展覽", "dates": "2026/01/01 - 2026/02/01",
    "exhibition_id": str(uuid.uuid4()), "slugs": {"zh": "既存展覽", "ja": "既存展覽", "en": "existing"},
}


class SyncRegistryMintingLogicTests(unittest.TestCase):
    """Historical coverage of the minting logic only, via run_sync()'s explicit
    WRITER_RETIRED=False patch. Does not exercise, and must not be read as evidence
    for, whether this script may run unpatched in production (it may not --
    see WriterRetirementGateTests)."""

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
                 patch.object(sync_mod, "REGISTRY_FILE", registry_path), \
                 patch.object(sync_mod, "WRITER_RETIRED", False):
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


class WriterRetirementGateTests(unittest.TestCase):
    """Regression coverage for the actual retirement. These are the tests that
    matter now -- they must keep passing with no patching of WRITER_RETIRED."""

    def test_writer_is_retired_by_default(self):
        self.assertTrue(sync_mod.WRITER_RETIRED)

    def _unpatched_run_raises(self, manual_path, registry_path):
        with patch.object(sync_mod, "MANUAL_FILE", manual_path), \
             patch.object(sync_mod, "REGISTRY_FILE", registry_path):
            with self.assertRaises(sync_mod.WriterRetiredError):
                sync_mod.run()

    def test_run_raises_without_touching_either_file(self):
        """Covers cron, workflow_dispatch and direct invocation uniformly, since all
        three call this same run(). No patch of WRITER_RETIRED here -- this is the
        real, shipped default."""
        new_row = {"museum": "m2", "title_zh": "新展覽", "dates": "2026/03/01 - 2026/04/01"}
        with tempfile.TemporaryDirectory() as d:
            manual_path = Path(d) / "manual_exhibitions.json"
            registry_path = Path(d) / "exhibition_identity_registry.json"
            manual_bytes = json.dumps({"exhibitions": [EXISTING, new_row]}).encode("utf-8")
            registry_bytes = json.dumps({"schema_version": 1, "exhibitions": [EXISTING]}).encode("utf-8")
            manual_path.write_bytes(manual_bytes)
            registry_path.write_bytes(registry_bytes)

            self._unpatched_run_raises(manual_path, registry_path)

            # Byte-for-byte unchanged -- the guard fires before any read or write.
            self.assertEqual(manual_path.read_bytes(), manual_bytes)
            self.assertEqual(registry_path.read_bytes(), registry_bytes)

    def test_run_raises_even_when_no_registry_file_exists_yet(self):
        """A missing registry file must not be treated as "nothing to protect" --
        the guard has to fire before the file-existence branch, not after."""
        new_row = {"museum": "m2", "title_zh": "新展覽", "dates": "2026/03/01 - 2026/04/01"}
        with tempfile.TemporaryDirectory() as d:
            manual_path = Path(d) / "manual_exhibitions.json"
            registry_path = Path(d) / "exhibition_identity_registry.json"
            manual_path.write_text(json.dumps({"exhibitions": [new_row]}), encoding="utf-8")
            self._unpatched_run_raises(manual_path, registry_path)
            self.assertFalse(registry_path.exists())

    def test_run_never_calls_any_file_io_method_on_either_path(self):
        """Corrected 2026-12-05 per independent review of PR #147: this test used to
        exercise the actual repo-root exhibition_identity_registry.json directly --
        running a test against live production data, which review correctly flagged
        (a bug in the test runner's own isolation, or in this test, could have
        mutated or deleted the real 155-record registry). Replaced with a fully
        isolated fixture: MANUAL_FILE/REGISTRY_FILE are bare Mocks, not real paths or
        even tempfiles, so this test can assert directly -- via the mock's own call
        log, not by inferring from before/after bytes -- that the guard fires before
        a single read_text/write_text/exists call reaches either path object. This is
        strictly stronger than a before/after byte comparison: it proves no I/O
        method was ever invoked at all, not merely that whatever happened left the
        same result."""
        mock_manual = Mock(spec=Path)
        mock_registry = Mock(spec=Path)
        with patch.object(sync_mod, "MANUAL_FILE", mock_manual), \
             patch.object(sync_mod, "REGISTRY_FILE", mock_registry):
            with self.assertRaises(sync_mod.WriterRetiredError):
                sync_mod.run()
        mock_manual.read_text.assert_not_called()
        mock_manual.write_text.assert_not_called()
        mock_registry.read_text.assert_not_called()
        mock_registry.write_text.assert_not_called()
        mock_registry.exists.assert_not_called()

    def test_no_production_reader_depends_on_the_registry_file(self):
        """app.py (the actual production Flask app) must not reference the registry
        file or module -- if it ever does, that becomes a real reader dependency this
        retirement would silently break, and this test must be revisited first."""
        app_source = (ROOT / "app.py").read_text(encoding="utf-8")
        tree = ast.parse(app_source)
        imported_names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_names.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_names.add(node.module)
        self.assertNotIn("sync_exhibition_identity_registry", imported_names)
        self.assertNotIn("exhibition_identity_registry.json", app_source)
        self.assertNotIn("exhibition_identity_registry", app_source)


if __name__ == "__main__":
    unittest.main()
