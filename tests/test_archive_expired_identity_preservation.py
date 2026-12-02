"""archive_expired.py must never silently lose an exhibition when it is
archived. Found via the exhibition-identity audit (#102/#108): the existing
dedup key -- (museum, title, dates) -- is a legacy alias, not an identity,
and a genuinely different exhibition that happens to collide with an
already-archived entry's key was being silently dropped (removed from
manual_exhibitions.json, never added to archive.json). This test reproduces
that scenario and the fix (an assigned exhibition_id, once present, is
authoritative for the "already archived" check instead of the collision-
prone legacy key)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import archive_expired


def run_archive(manual_exhibitions, archive_exhibitions):
    with tempfile.TemporaryDirectory() as d:
        manual_path = Path(d) / "manual_exhibitions.json"
        archive_path = Path(d) / "archive.json"
        manual_path.write_text(json.dumps({"exhibitions": manual_exhibitions}), encoding="utf-8")
        archive_path.write_text(json.dumps({"exhibitions": archive_exhibitions}), encoding="utf-8")
        with patch.object(archive_expired, "MANUAL_FILE", manual_path), \
             patch.object(archive_expired, "ARCHIVE_FILE", archive_path), \
             patch.object(archive_expired, "check_possible_extension", lambda ex, today, end: None), \
             patch.object(archive_expired, "send_recheck_notification", lambda *a, **kw: None):
            archive_expired.run()
        final_manual = json.loads(manual_path.read_text(encoding="utf-8"))["exhibitions"]
        final_archive = json.loads(archive_path.read_text(encoding="utf-8"))["exhibitions"]
        return final_manual, final_archive


EXPIRED_DATES = "2020/01/01 - 2020/02/01"


class ArchiveExpiredIdentityPreservationTests(unittest.TestCase):
    def test_legacy_record_without_identity_archives_as_before(self):
        ex = {"museum": "m1", "title_zh": "T", "dates": EXPIRED_DATES, "link": ""}
        final_manual, final_archive = run_archive([ex], [])
        self.assertEqual(final_manual, [])
        self.assertEqual(len(final_archive), 1)
        self.assertEqual(final_archive[0]["status"], "ended")

    def test_identified_record_colliding_with_a_different_archived_key_is_not_lost(self):
        # The exact regression: same (museum, title, dates) as an existing
        # archive entry, but a different exhibition_id -- a genuinely
        # different exhibition, not a re-run of the same one.
        already_archived = {"museum": "m1", "title_zh": "T", "dates": EXPIRED_DATES,
                             "exhibition_id": "old-id", "link": ""}
        colliding_new = {"museum": "m1", "title_zh": "T", "dates": EXPIRED_DATES,
                          "exhibition_id": "new-id", "link": ""}
        final_manual, final_archive = run_archive([colliding_new], [already_archived])
        self.assertEqual(final_manual, [])
        ids_in_archive = {e.get("exhibition_id") for e in final_archive}
        self.assertEqual(ids_in_archive, {"old-id", "new-id"})

    def test_identified_record_already_archived_under_its_own_id_is_not_duplicated(self):
        # A genuine idempotent re-run (the same exhibition, same ID, already
        # archived) must still be skipped -- not duplicated.
        record = {"museum": "m1", "title_zh": "T", "dates": EXPIRED_DATES,
                  "exhibition_id": "same-id", "link": ""}
        final_manual, final_archive = run_archive([dict(record)], [dict(record, status="ended")])
        self.assertEqual(final_manual, [])
        self.assertEqual(len(final_archive), 1)

    def test_legacy_records_still_deduplicate_by_key_without_an_identity(self):
        # Pre-existing behavior for today's real data (no identity assigned
        # yet anywhere) must be unchanged: same key already archived -> skip.
        already_archived = {"museum": "m1", "title_zh": "T", "dates": EXPIRED_DATES, "link": ""}
        same_key_again = {"museum": "m1", "title_zh": "T", "dates": EXPIRED_DATES, "link": ""}
        final_manual, final_archive = run_archive([same_key_again], [already_archived])
        self.assertEqual(final_manual, [])
        self.assertEqual(len(final_archive), 1)


if __name__ == "__main__":
    unittest.main()
