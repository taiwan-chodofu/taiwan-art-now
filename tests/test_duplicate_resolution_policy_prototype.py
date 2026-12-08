"""Scratch-only tests for scripts/duplicate_resolution_policy_prototype.py.

Fixtures below are literal snapshots of the three real cross-file
duplicate pairs found in the current manual_exhibitions.json / archive.json
combined corpus (captured during this analysis; see
docs/discovery/exhibition-identity-inventory-655-recalc.md for the
original 2-pair baseline and this workstream's CURRENT.md update for the
3rd pair). Embedding literal snapshots -- rather than reading the live
files -- keeps this test deterministic even if other concurrent
workstreams edit manual_exhibitions.json/archive.json; it asserts the
POLICY's behavior against known real-world data shapes, not against
whatever the files happen to contain at test-run time. No I/O, no writes,
no bootstrap() call, no real exhibition_id ever minted.
"""
import unittest

from scripts.duplicate_resolution_policy_prototype import (
    corroborate,
    resolve_pair,
)

# --- Pair 1: soulangh / 沿線定位 -- manual_exhibitions.json[91] vs archive.json[324] ---
SOULANGH_MANUAL = {
    "museum": "soulangh",
    "title_zh": "沿線定位",
    "dates": "2026.07.10 – 2027.02.28",
    "link": "https://soulangh.tnc.gov.tw/index.php?inter=exhibition&id=130&type=1&kind=current",
    "artists": ["葉馨文 Yashin"],
    "added_at": "2026-11-17T17:44:47.564911+09:00",
}
SOULANGH_ARCHIVE = {
    "museum": "soulangh",
    "title_zh": "沿線定位",
    "dates": "2026.07.10 – 2026.10.31",
    "link": "https://soulangh.tnc.gov.tw/index.php?inter=exhibition&id=130&type=1&kind=current",
    "artists": ["葉馨文"],
    "added_at": "2026-08-26",
}

# --- Pair 2: 99dac / 維度游移Ⅱ -- archive.json[124] vs archive.json[329] ---
DAC_DIM_OLD = {
    "museum": "99dac",
    "title_zh": "維度游移Ⅱ-張可昱創作個展",
    "dates": "2026.08.08 – 2026.08.29",
    "link": "https://99dac.com/exhibition-detail.php?id=252",
    "artists": ["張可昱（Koyu Chang）"],
    "added_at": "2026-08-26",
}
DAC_DIM_NEW = {
    "museum": "99dac",
    "title_zh": "維度游移Ⅱ-張可昱創作個展",
    "dates": "2026.08.08 – 2026.10.31",
    "link": "https://99dac.com/exhibition-detail.php?id=252",
    "artists": ["張可昱"],
    "added_at": "2026-10-05T21:32:38.449947+09:00",
}

# --- Pair 3 (the "one-pair wording issue"): 99dac / 朴劭妍創作個展 --
# archive.json[125] ("朴劭妍創作個展：夢遊石花園") vs archive.json[330]
# ("朴劭妍創作個展") -- same link/museum/start_date/artist, but title_zh
# differs because the later snapshot dropped the subtitle. This pair
# FAILS an exact-title stable_key match -- it is why title/stable_key
# equality alone cannot be the only detection signal.
DAC_PARK_OLD = {
    "museum": "99dac",
    "title_zh": "朴劭妍創作個展：夢遊石花園",
    "dates": "2026.08.08 – 2026.08.29",
    "link": "https://99dac.com/exhibition-detail.php?id=253",
    "artists": ["朴劭妍（Park So Yeon）"],
    "added_at": "2026-08-26",
}
DAC_PARK_NEW = {
    "museum": "99dac",
    "title_zh": "朴劭妍創作個展",
    "dates": "2026.08.08 – 2026.10.31",
    "link": "https://99dac.com/exhibition-detail.php?id=253",
    "artists": ["朴劭妍"],
    "added_at": "2026-10-05T21:32:38.449947+09:00",
}

# --- Negative control: kdmofa -- 4 genuinely DISTINCT exhibitions that
# merely share one generic venue homepage URL (no id= param). Confirmed
# false-positive risk found while scanning the real corpus: most venues
# reuse one generic Facebook/Instagram/homepage link across many unrelated
# shows. The policy must never treat this as a duplicate signal. ---
KDMOFA_A = {
    "museum": "kdmofa",
    "title_zh": "【共同的註腳－二二八事件教育工作坊成果展】",
    "dates": "2026.10.16 – 2027.01.10",
    "link": "https://kdmofa.tnua.edu.tw",
    "artists": [],
    "added_at": "2026-10-13T14:29:49.989979+09:00",
}
KDMOFA_B = {
    "museum": "kdmofa",
    "title_zh": "【機制校園生活】",
    "dates": "2026.10.16 – 2027.01.10",
    "link": "https://kdmofa.tnua.edu.tw",
    "artists": [],
    "added_at": "2026-10-13T14:29:49.989979+09:00",
}


class SoulanghPairTest(unittest.TestCase):
    def test_verified_same_exhibition(self):
        corr = corroborate(SOULANGH_MANUAL, SOULANGH_ARCHIVE)
        self.assertTrue(corr.verified)
        self.assertTrue(corr.same_normalized_link)
        self.assertTrue(corr.same_stable_key_title)

    def test_manual_wins_over_archive_and_preserves_wider_dates(self):
        decision = resolve_pair(
            SOULANGH_MANUAL, "manual_exhibitions.json",
            SOULANGH_ARCHIVE, "archive.json",
        )
        self.assertEqual(decision.verdict, "same")
        self.assertEqual(decision.winning_source, "manual_exhibitions.json")
        self.assertEqual(decision.merged_record["dates"], "2026.07.10 – 2027.02.28")
        self.assertEqual(decision.provenance["superseded_source"], "archive.json")
        self.assertEqual(decision.provenance["superseded_dates"], "2026.07.10 – 2026.10.31")

    def test_existing_issued_id_is_preserved_not_reminted(self):
        decision = resolve_pair(
            SOULANGH_MANUAL, "manual_exhibitions.json",
            SOULANGH_ARCHIVE, "archive.json",
            existing_id_a="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        )
        self.assertEqual(decision.preserved_exhibition_id,
                          "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
        self.assertEqual(decision.merged_record["exhibition_id"],
                          "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")

    def test_conflicting_existing_ids_are_quarantined_not_auto_resolved(self):
        decision = resolve_pair(
            SOULANGH_MANUAL, "manual_exhibitions.json",
            SOULANGH_ARCHIVE, "archive.json",
            existing_id_a="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            existing_id_b="bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
        )
        self.assertEqual(decision.verdict, "ambiguous")
        self.assertIn("conflicting already-issued IDs", decision.quarantine_reason)


class DimensionalDriftPairTest(unittest.TestCase):
    def test_verified_same_exhibition_despite_different_description_wording(self):
        corr = corroborate(DAC_DIM_OLD, DAC_DIM_NEW)
        self.assertTrue(corr.verified)
        self.assertTrue(corr.same_normalized_link)

    def test_later_snapshot_wins_when_neither_file_is_manual(self):
        decision = resolve_pair(
            DAC_DIM_OLD, "archive.json",
            DAC_DIM_NEW, "archive.json",
        )
        self.assertEqual(decision.verdict, "same")
        self.assertEqual(decision.merged_record["dates"], "2026.08.08 – 2026.10.31")
        self.assertEqual(decision.provenance["superseded_added_at"], "2026-08-26")


class ParkSoYeonWordingPairTest(unittest.TestCase):
    """The owner-flagged "one-pair wording" case: title_zh differs
    (subtitle dropped) between the two snapshots, so exact stable_key
    title equality alone would NOT catch this pair."""

    def test_title_zh_differs_so_naive_stable_key_equality_fails(self):
        self.assertNotEqual(DAC_PARK_OLD["title_zh"], DAC_PARK_NEW["title_zh"])

    def test_link_plus_start_date_plus_artist_corroborate_same_exhibition_anyway(self):
        corr = corroborate(DAC_PARK_OLD, DAC_PARK_NEW)
        self.assertTrue(corr.same_normalized_link)
        self.assertTrue(corr.same_start_date)
        self.assertTrue(corr.artists_overlap)
        self.assertFalse(corr.same_stable_key_title)
        self.assertTrue(corr.verified)

    def test_resolves_to_single_merged_identity(self):
        decision = resolve_pair(
            DAC_PARK_OLD, "archive.json",
            DAC_PARK_NEW, "archive.json",
        )
        self.assertEqual(decision.verdict, "same")
        # later snapshot's (shorter) title wins because it is simply the
        # more recent snapshot of the same exhibition
        self.assertEqual(decision.merged_record["title_zh"], "朴劭妍創作個展")


class GenericVenueLinkFalsePositiveTest(unittest.TestCase):
    """Confirms the policy does NOT merge genuinely distinct exhibitions
    that merely happen to share one venue's generic homepage link with no
    id= parameter -- this was the dominant false-positive pattern found
    when scanning the real corpus by link alone."""

    def test_distinct_exhibitions_sharing_a_generic_link_are_not_verified(self):
        corr = corroborate(KDMOFA_A, KDMOFA_B)
        self.assertFalse(corr.same_normalized_link)
        self.assertFalse(corr.verified)

    def test_distinct_exhibitions_are_quarantined_not_merged(self):
        decision = resolve_pair(KDMOFA_A, "manual_exhibitions.json",
                                 KDMOFA_B, "manual_exhibitions.json")
        self.assertEqual(decision.verdict, "ambiguous")
        self.assertIsNotNone(decision.quarantine_reason)


class DifferentMuseumNeverMatchesTest(unittest.TestCase):
    def test_different_museum_is_never_verified_even_with_other_overlaps(self):
        other_museum = dict(SOULANGH_ARCHIVE)
        other_museum["museum"] = "someothermuseum"
        corr = corroborate(SOULANGH_MANUAL, other_museum)
        self.assertFalse(corr.same_museum)
        self.assertFalse(corr.verified)
        decision = resolve_pair(SOULANGH_MANUAL, "manual_exhibitions.json",
                                 other_museum, "archive.json")
        self.assertEqual(decision.verdict, "ambiguous")


if __name__ == "__main__":
    unittest.main()
