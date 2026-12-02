import unittest
from unittest.mock import patch
from scripts.exhibition_identity_editor import create_record, update_record
from scripts.exhibition_identity import valid_id

class EditorTest(unittest.TestCase):
    def test_create(self):
        fields = {"title_zh":"X"}
        a = create_record(fields, set())
        b = create_record(fields, {a["exhibition_id"]})
        self.assertTrue(valid_id(a["exhibition_id"]))
        self.assertNotEqual(a["exhibition_id"], b["exhibition_id"])
        self.assertNotIn("exhibition_id", fields)
    def test_update(self):
        a = create_record({"title_zh":"X"}, set())
        b = update_record(a, {"title_zh":"Y", "dates":"new", "museum":"other"})
        self.assertEqual(a["exhibition_id"], b["exhibition_id"])
        self.assertEqual(a["title_zh"], "X")
    def test_reject(self):
        a = create_record({}, set())
        for operation in (lambda: update_record({}, {}), lambda: update_record(a, {"exhibition_id":None}), lambda: create_record(a, set())):
            with self.assertRaises(ValueError):
                operation()
    def test_collision(self):
        a = create_record({}, set())
        with patch("scripts.exhibition_identity_editor.uuid4", return_value=a["exhibition_id"]):
            with self.assertRaises(ValueError):
                create_record({}, {a["exhibition_id"]})
