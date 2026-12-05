"""Scratch characterization of stable_key orphaning on edits (docs/ai-handoff/
CURRENT.md, 2026-12-05). This test does NOT fix anything -- it mechanically
demonstrates, with the real functions, that:

  1. exhibition_identity_editor.update_record() legitimately allows editing
     title_zh/dates (they are not in _IMMUTABLE_IDEMPOTENCY_FIELDS and are not
     exhibition_id/slugs), and explicitly forbids changing exhibition_id or
     slugs.
  2. app.py's real _stable_key(museum, record) -- used for the private
     favorites/visited localStorage keys -- is computed from title+dates, so
     the same edit that update_record() allows changes _stable_key()'s output.
  3. scripts.exhibition_public_url.public_path(), built only from exhibition_id
     and the frozen slugs, is unaffected by the same edit.

In other words: a legitimate, editor-sanctioned content correction orphans a
user's existing favorites/visited key for that exhibition, while the public
UUID URL for the same exhibition stays perfectly stable. This is a real,
live gap, not a hypothetical one -- see the tracking issue filed alongside
this test (linked from CURRENT.md) for remediation options. Fixing it is out
of scope for this file and for the writer-fencing PR it ships with.
"""
import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.exhibition_identity_editor import update_record  # noqa: E402
from scripts.exhibition_public_url import public_path  # noqa: E402

# Same AST-extraction pattern as test_stable_key.py: isolate the real
# _stable_key/_normalize_dates from app.py without importing its scraper/Flask
# dependency chain.
_source = (ROOT / "app.py").read_text(encoding="utf-8")
_tree = ast.parse(_source)
_wanted = {"_normalize_dates", "_stable_key"}
_nodes = [n for n in _tree.body if isinstance(n, ast.FunctionDef) and n.name in _wanted]
assert len(_nodes) == len(_wanted), "app.py helper(s) renamed or removed"
_code = compile(ast.Module(body=_nodes, type_ignores=[]), "app.py", "exec")
_scope = {}
exec(_code, _scope)
_stable_key = _scope["_stable_key"]


ORIGINAL = {
    "exhibition_id": "9b2b6e2a-2b3a-4a9a-8b0a-2a3a4a9a8b0a",
    "museum": "m1",
    "title_zh": "原始標題展",
    "dates": "2026/01/10 - 2026/02/10",
    "slugs": {"zh": "原始標題展", "ja": "原始標題展", "en": "original-title-show"},
}


class StableKeyOrphaningScratchTest(unittest.TestCase):
    def test_title_correction_is_allowed_by_the_editor_but_not_by_slugs(self):
        # update_record() is the real, in-production-shape editorial gate. A title
        # correction (no slugs/exhibition_id touched) must succeed.
        corrected = update_record(ORIGINAL, {"title_zh": "修正後標題展"})
        self.assertEqual(corrected["title_zh"], "修正後標題展")
        self.assertEqual(corrected["slugs"], ORIGINAL["slugs"])
        self.assertEqual(corrected["exhibition_id"], ORIGINAL["exhibition_id"])
        # Attempting the same correction while also touching slugs must still fail --
        # confirms slugs really are frozen, which is *why* the UUID path below is
        # stable even though the private key below is not.
        with self.assertRaises(ValueError):
            update_record(ORIGINAL, {"title_zh": "修正後標題展", "slugs": {"zh": "x", "ja": "x", "en": "x"}})

    def test_the_same_edit_changes_the_private_stable_key(self):
        corrected = update_record(ORIGINAL, {"title_zh": "修正後標題展"})
        before = _stable_key(ORIGINAL["museum"], ORIGINAL)
        after = _stable_key(corrected["museum"], corrected)
        self.assertNotEqual(
            before, after,
            "a legitimate title correction changed the private favorites/visited "
            "key -- this is the orphaning this scratch test characterizes, not a "
            "test bug",
        )

    def test_the_same_edit_does_not_change_the_public_uuid_path(self):
        corrected = update_record(ORIGINAL, {"title_zh": "修正後標題展"})
        for lang in ("zh", "ja", "en"):
            self.assertEqual(public_path(ORIGINAL, lang), public_path(corrected, lang))

    def test_a_dates_correction_orphans_the_key_the_same_way(self):
        # Mirrors the real archive.json case test_stable_key.py documents for a
        # *same-start* end-date correction (no orphan there, by deliberate design).
        # Here the start date itself changes, which test_stable_key.py's own
        # test_different_launch_dates_get_different_keys already shows changes the
        # key -- restated here specifically through update_record() to confirm the
        # editor permits exactly the edit that causes it.
        corrected = update_record(ORIGINAL, {"dates": "2026/03/01 - 2026/04/01"})
        before = _stable_key(ORIGINAL["museum"], ORIGINAL)
        after = _stable_key(corrected["museum"], corrected)
        self.assertNotEqual(before, after)
        for lang in ("zh", "ja", "en"):
            self.assertEqual(public_path(ORIGINAL, lang), public_path(corrected, lang))


if __name__ == "__main__":
    unittest.main()
