"""Regression coverage for the permanent exhibition URL design (research,
P1.5 of the 2026-12-08 TAN sprint; see
docs/discovery/permanent-exhibition-url-architecture-design.md).

Claim under test: once a record carries an identity-scheme `exhibition_id`,
its permanent URL (scripts.exhibition_public_url.public_path, resolved via
scripts.exhibition_identity.IdentityRegistry.lookup) survives five realistic
editorial events that the LEGACY /exhibition/<museum>/<idx> address does
NOT reliably survive: adding a sibling exhibition, removing one (archive),
scraper._dedup_exhibitions's official-source-priority dedup/reorder, and a
plain date-range extension on an existing record.

This does not re-prove what tests/test_ordinal_url_identity_risk.py already
proves (that legacy idx shifts on archive) -- it reuses that fact as a given
and shows the identity-keyed URL is unaffected by the exact same events.
No scraper.py or route change; this only exercises existing, unmodified
code (scraper._dedup_exhibitions, IdentityRegistry, public_path) against
synthetic records that already carry an exhibition_id, which is how the
scheme is meant to work after a record has been migrated -- no backfill or
production write of any kind happens here or is implied by it.
"""
import unittest

import scraper
from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_public_url import public_path

ID_A = "a1a1a1a1-0000-4000-8000-000000000001"
ID_B = "b2b2b2b2-0000-4000-8000-000000000002"
ID_C = "c3c3c3c3-0000-4000-8000-000000000003"
ID_D = "d4d4d4d4-0000-4000-8000-000000000004"


def legacy_idx_map(exhibitions):
    """Reproduce app.py's own addressing: filter by museum, preserve list
    order, index by position -- exactly what /exhibition/<museum>/<idx>
    and sitemap.xml both do (see app.py's sitemap_xml() and the
    @app.route("/exhibition/<museum_id>/<int:idx>") handler)."""
    by_museum = {}
    for ex in exhibitions:
        by_museum.setdefault(ex.get("museum"), []).append(ex)
    out = {}
    for mid, rows in by_museum.items():
        for i, ex in enumerate(rows):
            out[(mid, i)] = ex.get("exhibition_id")
    return out


def record(identity, museum, title, dates, link, **extra):
    r = dict(
        exhibition_id=identity,
        museum=museum,
        title_zh=title,
        dates=dates,
        link=link,
        slugs={"zh": title, "ja": title, "en": title},
    )
    r.update(extra)
    return r


class AdditionTest(unittest.TestCase):
    def test_adding_a_sibling_shifts_legacy_idx_but_not_the_identity_url(self):
        # m1 already has one artemperor-sourced row (A). An official-source
        # row (B) for a DIFFERENT real exhibition at the same museum is
        # added later. scraper._dedup_exhibitions's existing, unmodified
        # official-source-first sort (see scraper.py:2383, already
        # characterized in docs/discovery/dedup-winner-selection-vs-
        # ordering-investigation.md) puts B ahead of A, so legacy idx0
        # silently changes meaning from A to B.
        a = record(ID_A, "m1", "A展", "2026.01.01 – 2026.02.01", "https://artemperor.tw/tidbits/1")
        before = scraper._dedup_exhibitions([a])
        self.assertEqual(legacy_idx_map(before)[("m1", 0)], ID_A)

        b = record(ID_B, "m1", "B展", "2026.03.01 – 2026.04.01", "https://m1.gov.tw/official-page")
        after = scraper._dedup_exhibitions([a, b])
        self.assertEqual(legacy_idx_map(after)[("m1", 0)], ID_B)  # legacy idx0 flipped meaning

        registry = IdentityRegistry(after)
        self.assertEqual(registry.lookup(ID_A)["title_zh"], "A展")
        self.assertEqual(registry.lookup(ID_B)["title_zh"], "B展")
        self.assertEqual(public_path(registry.lookup(ID_A), "zh"), f"/exhibition/id/{ID_A}/A%E5%B1%95?lang=zh")
        self.assertEqual(public_path(registry.lookup(ID_B), "zh"), f"/exhibition/id/{ID_B}/B%E5%B1%95?lang=zh")


class RemovalTest(unittest.TestCase):
    def test_removing_a_record_leaves_every_surviving_identity_url_resolvable(self):
        a = record(ID_A, "m1", "A展", "2020/01/01 - 2020/02/01", "https://artemperor.tw/tidbits/1")
        b = record(ID_B, "m1", "B展", "2099/01/01 - 2099/02/01", "https://artemperor.tw/tidbits/2")
        before = scraper._dedup_exhibitions([a, b])
        self.assertEqual(legacy_idx_map(before)[("m1", 1)], ID_B)  # legacy idx1 == B, today

        # Simulate archiving A (same effect as archive_expired.py / the
        # scenario in test_ordinal_url_identity_risk.py): A is removed
        # from the active list entirely.
        after = scraper._dedup_exhibitions([b])
        self.assertEqual(legacy_idx_map(after)[("m1", 0)], ID_B)  # B's legacy address silently moved

        registry = IdentityRegistry(after)
        self.assertEqual(registry.lookup(ID_B)["title_zh"], "B展")
        self.assertIsNone(registry.lookup(ID_A))  # A is gone from the active registry, as expected
        # B's permanent URL is identical before and after -- it never
        # depended on idx in the first place.
        self.assertEqual(public_path(registry.lookup(ID_B), "zh"), f"/exhibition/id/{ID_B}/B%E5%B1%95?lang=zh")


class DedupMergeTest(unittest.TestCase):
    def test_duplicate_collapses_to_the_official_survivor_identity_url_unaffected(self):
        # Same real exhibition, reported twice: one artemperor-sourced
        # duplicate (no exhibition_id -- never migrated, as a legacy
        # aggregator duplicate never would be) and one official-sourced
        # row that already carries an exhibition_id. _dedup_exhibitions's
        # existing exact-title+date duplicate logic keeps exactly one.
        dup_no_id = dict(museum="m1", title_zh="合併展", dates="2026.05.01 – 2026.05.31",
                          link="https://artemperor.tw/tidbits/9")
        official = record(ID_C, "m1", "合併展", "2026.05.01 – 2026.05.31", "https://m1.gov.tw/official")
        merged = scraper._dedup_exhibitions([dup_no_id, official])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["exhibition_id"], ID_C)  # the identified row survives the merge

        registry = IdentityRegistry(merged)
        self.assertEqual(registry.lookup(ID_C)["link"], "https://m1.gov.tw/official")
        self.assertEqual(public_path(registry.lookup(ID_C), "en"), f"/exhibition/id/{ID_C}/%E5%90%88%E4%BD%B5%E5%B1%95?lang=en")


class ReorderTest(unittest.TestCase):
    def test_two_non_duplicate_siblings_reorder_by_source_identity_urls_unaffected(self):
        # This is the exact, already-documented 99dac/ntuamuseum pattern
        # (docs/discovery/dedup-winner-selection-vs-ordering-investigation.md):
        # two DIFFERENT real exhibitions at one museum, neither a duplicate
        # of the other, get resorted (official-first) purely by source,
        # which silently reassigns their legacy idx0/idx1 meanings.
        older_file_order_artemperor = record(ID_A, "m1", "甲展", "2026.01.01 – 2026.02.01", "https://artemperor.tw/tidbits/1")
        later_file_order_official = record(ID_B, "m1", "乙展", "2026.02.01 – 2026.03.01", "https://m1.gov.tw/official")
        result = scraper._dedup_exhibitions([older_file_order_artemperor, later_file_order_official])
        idx = legacy_idx_map(result)
        self.assertEqual(idx[("m1", 0)], ID_B)  # official-sourced row wins idx0 despite later file position
        self.assertEqual(idx[("m1", 1)], ID_A)

        registry = IdentityRegistry(result)
        # Each record's own permanent URL is a pure function of its own
        # exhibition_id/slug -- it does not depend on where it landed.
        self.assertEqual(public_path(registry.lookup(ID_A), "zh"), f"/exhibition/id/{ID_A}/%E7%94%B2%E5%B1%95?lang=zh")
        self.assertEqual(public_path(registry.lookup(ID_B), "zh"), f"/exhibition/id/{ID_B}/%E4%B9%99%E5%B1%95?lang=zh")


class DateExtensionTest(unittest.TestCase):
    def test_extending_an_existing_records_end_date_does_not_change_or_drop_its_identity_url(self):
        original = record(ID_D, "m1", "丙展", "2026.01.01 – 2026.02.01", "https://m1.gov.tw/official")
        before = scraper._dedup_exhibitions([original])
        before_path = public_path(IdentityRegistry(before).lookup(ID_D), "zh")

        extended = dict(original)
        extended["dates"] = "2026.01.01 – 2026.04.30"  # same exhibition, extended run
        after = scraper._dedup_exhibitions([extended])
        self.assertEqual(len(after), 1)
        registry = IdentityRegistry(after)
        after_path = public_path(registry.lookup(ID_D), "zh")

        self.assertEqual(before_path, after_path)  # date edit alone never touches the permanent URL
        self.assertEqual(registry.lookup(ID_D)["dates"], "2026.01.01 – 2026.04.30")


if __name__ == "__main__":
    unittest.main()
