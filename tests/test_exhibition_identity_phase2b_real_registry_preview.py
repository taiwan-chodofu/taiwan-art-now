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

IMPORTANT -- JSON-renderer vs. real-HTML coverage, stated explicitly so it is
not mistaken for something it is not: every test in this file (and in
test_exhibition_identity_public_routes.py) exercises `public_blueprint`, whose
own module docstring says "Research-only public URL blueprint; not registered
in production" -- confirmed unregistered by grepping app.py. These tests pass
a `render_detail` callback that returns a plain dict (JSON shape), never real
Jinja templates. They prove routing/identity/SEO-header plumbing is correct,
nothing about actual rendered HTML. The ONLY test in this repo that renders
the real, production HTML templates through `main._render_exhibition_detail`
and drives them with an actual browser is
`scripts/check_identity_preview_browser.py` (Playwright) -- but it exercises
exactly one real-registry-shaped record (synthetic, from manual_exhibitions.json
bootstrap) across 3 languages, checking client-side JS/localStorage behavior,
not canonical/hreflang/noindex breadth across the full registry. The two
suites are complementary, not overlapping: this file proves breadth over the
real persisted identity data at the JSON/route layer; the browser script
proves real-HTML/client-JS correctness on one representative record. Neither
one provides the other's coverage.

Extended below (this revision) to close the specific remaining gap requested
in the Phase 2B acceptance review: all 155 real records x all 3 languages
(465 combinations), not just the 4-record sample, for identity resolution,
language handling, noindex, and reciprocal canonical/hreflang; plus in-memory
date edits (not just title edits) proven not to affect the stored public URL,
across the full registry.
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


class RealRegistryFullCoverageTest(unittest.TestCase):
    """Closes the remaining gap from the Phase 2B acceptance review: the
    4-record sample above proves the route layer works at all, but did not
    prove it holds for *every* real record. This class repeats the same
    assertions (never new behavior) across the full 155 x 3-language = 465
    combination space. Still JSON-renderer coverage, not real-HTML coverage
    -- see the module docstring."""

    def setUp(self):
        self.records = _real_records()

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

    def test_all_real_records_all_languages_resolve_with_correct_identity_and_noindex(self):
        c = self._client()
        checked = 0
        for record in self.records:
            for lang in ("zh", "ja", "en"):
                path = public_path(record, lang)
                r = c.get(path)
                self.assertEqual(r.status_code, 200, (record["exhibition_id"], lang, path))
                self.assertEqual(r.json["id"], record["exhibition_id"])
                self.assertEqual(r.json["lang"], lang)
                self.assertEqual(r.headers["X-Robots-Tag"], "noindex")
                checked += 1
        # 155 records x 3 languages, confirming the full space was actually
        # exercised and this test did not silently skip anything.
        self.assertEqual(checked, len(self.records) * 3)
        self.assertEqual(len(self.records), 155)

    def test_all_real_records_canonical_and_hreflang_are_reciprocal(self):
        c = self._client()
        for record in self.records:
            responses = {}
            for lang in ("zh", "ja", "en"):
                r = c.get(public_path(record, lang))
                responses[lang] = r.json
            expected_key = {"zh": "zh-Hant", "ja": "ja", "en": "en"}
            for lang, body in responses.items():
                alt = body["alternates"]
                self.assertEqual(set(alt.keys()), {"zh-Hant", "ja", "en", "x-default"})
                # Self-consistency: this language's own canonical equals its
                # own entry in its own alternates map.
                self.assertEqual(body["canonical"], alt[expected_key[lang]])
                # Reciprocity across languages: every language's response for
                # this same record must agree on the full alternates map (the
                # map is a function of the record, not of which language you
                # fetched it as).
                self.assertEqual(alt, responses["zh"]["alternates"])

    def test_all_real_records_title_and_date_edits_preserve_public_url(self):
        # Extends test_stored_slug_is_stable_across_hypothetical_title_edit
        # (which only covered sample[0], title only, zh only) to the full
        # registry and to date fields as well, since public_path() is
        # documented to depend only on exhibition_id + stored slugs -- a
        # title or date edit must never be able to change it. Mutates only
        # in-memory copies; the real file is never touched.
        for record in self.records:
            for lang in ("zh", "ja", "en"):
                original = public_path(record, lang)
                title_edited = dict(record, title_zh="Hypothetical title edit, never saved")
                self.assertEqual(original, public_path(title_edited, lang))
                date_edited = dict(record, window_start="1999-01-01", window_end="1999-01-02")
                self.assertEqual(original, public_path(date_edited, lang))
                both_edited = dict(title_edited, window_start="1999-01-01", window_end="1999-01-02")
                self.assertEqual(original, public_path(both_edited, lang))


def setUpModule():
    global _REGISTRY_BYTES_BEFORE_MODULE
    _REGISTRY_BYTES_BEFORE_MODULE = open(REGISTRY_PATH, "rb").read()


def tearDownModule():
    # Belt-and-suspenders check requested by the Phase 2B acceptance review:
    # not just one call to load_snapshot() (RealRegistryUntouchedTest already
    # covers that), but the real registry file byte-for-byte unchanged across
    # this entire test module's full run, including the new full-coverage
    # (465-combination) tests above.
    after = open(REGISTRY_PATH, "rb").read()
    assert after == _REGISTRY_BYTES_BEFORE_MODULE, (
        "exhibition_identity_registry.json was modified during this test "
        "module's run -- this must never happen; all tests here are "
        "documented as read-only."
    )


if __name__ == "__main__":
    unittest.main()
