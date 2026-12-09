"""Phase 2B preview-only demonstration against the REAL, frozen
exhibition_identity_registry.json (155 records). Read-only: never writes,
mutates, or re-saves that file. Reuses the existing public_blueprint /
IdentityRegistry / load_snapshot / seo_context modules unchanged -- no new
production code, no route registration, no app.py changes.

Closes a narrow, real gap: every pre-existing identity-route test (e.g.
test_exhibition_identity_public_routes.py, test_exhibition_identity_public_url.py)
only exercises tiny synthetic fixture records with hand-written UUIDs. None of
them load the actual persisted registry file and resolve one of its real,
already-issued exhibition_id values through the route layer. This file does
that, against a representative sample (first, a middle, and the last record
in file order) plus one record with artist data for parity with
check_identity_preview_browser.py's own existing selection pattern.
"""
import os
import unittest

from flask import Flask

from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_identity_seo import seo_context
from scripts.exhibition_identity_snapshot import load_snapshot
from scripts.exhibition_public_routes import public_blueprint
from scripts.exhibition_public_url import public_path

REGISTRY_PATH = os.path.join(os.path.dirname(__file__), "..", "exhibition_identity_registry.json")


def _real_records():
    # load_snapshot() only reads and validates; it never writes.
    return load_snapshot(REGISTRY_PATH)


def _sample(records):
    sample = [records[0], records[len(records) // 2], records[-1]]
    artist_record = next((r for r in records if r.get("artists")), None)
    if artist_record is not None and artist_record not in sample:
        sample.append(artist_record)
    return sample


class RealRegistryUntouchedTest(unittest.TestCase):
    def test_file_not_modified_by_this_test_module(self):
        before = os.path.getmtime(REGISTRY_PATH)
        before_bytes = open(REGISTRY_PATH, "rb").read()
        _real_records()
        after_bytes = open(REGISTRY_PATH, "rb").read()
        self.assertEqual(before_bytes, after_bytes)
        self.assertEqual(before, os.path.getmtime(REGISTRY_PATH))

    def test_real_registry_has_155_records_zero_archived(self):
        records = _real_records()
        self.assertEqual(len(records), 155)
        archived = [r for r in records if r.get("identity_lifecycle") == "archived"]
        # Documented finding, not a bug: the real registry currently has no
        # archived records. Archived-record route behavior is therefore only
        # demonstrable via the existing synthetic ARCHIVED fixture in
        # test_exhibition_identity_public_routes.py, not from real data.
        self.assertEqual(archived, [])


class RealRegistryPreviewRouteTest(unittest.TestCase):
    def setUp(self):
        self.records = _real_records()
        self.sample = _sample(self.records)

    def _client(self):
        app = Flask(__name__)
        app.register_blueprint(
            public_blueprint(
                lambda: IdentityRegistry(self.records),
                lambda record, lang, seo: {
                    "id": record["exhibition_id"],
                    "lang": lang,
                    "canonical": seo["canonical"],
                    "alternates": seo["alternates"],
                },
            )
        )
        return app.test_client()

    def test_stable_uuid_urls_resolve_for_real_records_all_languages(self):
        c = self._client()
        for record in self.sample:
            for lang in ("zh", "ja", "en"):
                path = public_path(record, lang)
                r = c.get(path)
                self.assertEqual(r.status_code, 200, (record["exhibition_id"], lang, path))
                self.assertEqual(r.json["id"], record["exhibition_id"])
                self.assertEqual(r.json["lang"], lang)
                self.assertEqual(r.headers["X-Robots-Tag"], "noindex")

    def test_canonical_and_hreflang_cover_all_three_languages(self):
        c = self._client()
        record = self.sample[0]
        for lang in ("zh", "ja", "en"):
            r = c.get(public_path(record, lang))
            alt = r.json["alternates"]
            self.assertEqual(set(alt.keys()), {"zh-Hant", "ja", "en", "x-default"})
            # self-consistency: this response's own canonical must equal its
            # language's entry in its own alternates map.
            expected_key = {"zh": "zh-Hant", "ja": "ja", "en": "en"}[lang]
            self.assertEqual(r.json["canonical"], alt[expected_key])

    def test_unknown_id_is_404(self):
        c = self._client()
        self.assertEqual(c.get("/exhibition/id/00000000-0000-4000-8000-000000000000/x").status_code, 404)

    def test_unavailable_registry_is_503_not_crash(self):
        app = Flask(__name__)

        def broken_provider():
            raise OSError("registry unavailable")

        app.register_blueprint(
            public_blueprint(broken_provider, lambda record, lang, seo: "unused")
        )
        c = app.test_client()
        real_id = self.sample[0]["exhibition_id"]
        r = c.get("/exhibition/id/" + real_id)
        self.assertEqual(r.status_code, 503)

    def test_stored_slug_is_stable_across_hypothetical_title_edit(self):
        # Mirrors the existing unit assertion in
        # test_exhibition_identity_public_url.py::test_localized, repeated here
        # against a REAL record's slugs to confirm the same guarantee holds for
        # actual persisted data, not only a hand-written fixture. Mutates only
        # an in-memory copy; the real file is never touched (see
        # RealRegistryUntouchedTest above).
        record = self.sample[0]
        edited = dict(record, title_zh="A hypothetically edited title, never saved")
        self.assertEqual(public_path(record, "zh"), public_path(edited, "zh"))


if __name__ == "__main__":
    unittest.main()
