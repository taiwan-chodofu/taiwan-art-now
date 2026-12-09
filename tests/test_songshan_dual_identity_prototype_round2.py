"""Scratch tests for the quarantined dual-UUID canonical+alias prototype
(scripts/songshan_dual_identity_prototype.py). No real data file is read
or written anywhere in this file -- everything runs against synthetic,
in-memory records standing in for exhibition_identity_registry.json and
a user's want/seen localStorage bucket.

Covers the 5 components the owner's sprint directive required:
  1. exact historical ordinal mapping (no inferred redirects)
  2. idempotent, lossless stable-key want/seen migration
  3. both UUIDs resolve to the same verified exhibition
  4. no cycles or reuse in the alias graph
  5. rollback
"""
import pytest

from scripts.songshan_dual_identity_prototype import (
    ALIAS_EXHIBITION_ID,
    CANONICAL_ALIAS_PROVENANCE,
    CANONICAL_EXHIBITION_ID,
    SONGSHAN_RELATION,
    AliasCycleError,
    AliasProvenance,
    AliasReuseError,
    CanonicalAliasRelation,
    DualIdentityRegistry,
    build_ordinal_mapping,
    migrate_want_seen_keys,
    rollback_migration,
)


HEALING_STOPOVER_CONTENT = {
    "title_zh": "療癒停靠站",
    "dates": "2026.11.01 – 2027.01.31",
}


def _songshan_records():
    """The real two already-minted records for 療癒停靠站, in the real
    registry's shape (museum + exhibition_id), standing in for a read of
    exhibition_identity_registry.json -- never the real file itself."""
    return [
        {
            "exhibition_id": CANONICAL_EXHIBITION_ID,
            "museum": "songshanairportgallery",
            **HEALING_STOPOVER_CONTENT,
            "link": "https://artemperor.tw/",
        },
        {
            "exhibition_id": ALIAS_EXHIBITION_ID,
            "museum": "ssairport",
            **HEALING_STOPOVER_CONTENT,
            "link": "https://artemperor.tw/tidbits/20683",
        },
    ]


class TestQuarantinePolicy:
    def test_provenance_is_quarantined_not_owner_approved_for_real_application(self):
        assert CANONICAL_ALIAS_PROVENANCE.approval_status == "quarantined_pending_owner_approval"

    def test_songshan_relation_uses_the_audited_canonical_and_alias_ids(self):
        assert SONGSHAN_RELATION.canonical_id == CANONICAL_EXHIBITION_ID
        assert SONGSHAN_RELATION.alias_id == ALIAS_EXHIBITION_ID


class TestOrdinalMapping:
    def test_exact_historical_mapping_matches_real_snapshot_order(self):
        snapshot = [
            {"museum": "songshanairportgallery", "exhibition_id": "aaaa0000-0000-4000-8000-000000000001"},
            {"museum": "ssairport", "exhibition_id": ALIAS_EXHIBITION_ID},
            {"museum": "songshanairportgallery", "exhibition_id": CANONICAL_EXHIBITION_ID},
        ]
        mapping = build_ordinal_mapping(snapshot)
        assert mapping[("songshanairportgallery", 0)] == "aaaa0000-0000-4000-8000-000000000001"
        assert mapping[("songshanairportgallery", 1)] == CANONICAL_EXHIBITION_ID
        assert mapping[("ssairport", 0)] == ALIAS_EXHIBITION_ID
        # never infers a pair that was not actually observed:
        assert ("ssairport", 1) not in mapping
        assert ("songshanairportgallery", 2) not in mapping

    def test_mapping_never_fabricates_entries_for_unobserved_ids(self):
        mapping = build_ordinal_mapping([])
        assert mapping == {}


class TestDualUuidResolution:
    def test_both_ids_resolve_to_the_same_exhibition_content(self):
        registry = DualIdentityRegistry(_songshan_records())
        registry.add_relation(SONGSHAN_RELATION)

        via_canonical = registry.resolve(CANONICAL_EXHIBITION_ID)
        via_alias = registry.resolve(ALIAS_EXHIBITION_ID)

        assert via_canonical["title_zh"] == via_alias["title_zh"] == "療癒停靠站"
        assert via_canonical["dates"] == via_alias["dates"]
        # resolve() returns the CANONICAL record's own content for both --
        # it does not synthesize a merged record:
        assert via_alias["museum"] == "songshanairportgallery"
        assert via_alias["link"] == "https://artemperor.tw/"

    def test_unrelated_id_without_a_relation_resolves_to_itself(self):
        registry = DualIdentityRegistry(_songshan_records())
        # no add_relation() call at all:
        assert registry.resolve(ALIAS_EXHIBITION_ID)["museum"] == "ssairport"
        assert registry.resolve(CANONICAL_EXHIBITION_ID)["museum"] == "songshanairportgallery"

    def test_underlying_ids_both_still_exist_after_relation_added(self):
        """Policy requirement: neither id is ever retired/deleted -- the
        relation only changes what resolve() returns, not what ids the
        registry knows about."""
        registry = DualIdentityRegistry(_songshan_records())
        registry.add_relation(SONGSHAN_RELATION)
        assert CANONICAL_EXHIBITION_ID in registry._by_id
        assert ALIAS_EXHIBITION_ID in registry._by_id


class TestNoCyclesOrReuse:
    def test_direct_two_cycle_is_rejected(self):
        registry = DualIdentityRegistry(_songshan_records())
        registry.add_relation(SONGSHAN_RELATION)
        reverse = CanonicalAliasRelation(
            canonical_id=ALIAS_EXHIBITION_ID,
            alias_id=CANONICAL_EXHIBITION_ID,
            provenance=CANONICAL_ALIAS_PROVENANCE,
        )
        with pytest.raises(AliasCycleError):
            registry.add_relation(reverse)

    def test_chained_alias_of_an_alias_is_rejected(self):
        third = {
            "exhibition_id": "bbbb0000-0000-4000-8000-000000000002",
            "museum": "somewhereelse",
            **HEALING_STOPOVER_CONTENT,
            "link": "https://example.test/",
        }
        registry = DualIdentityRegistry(_songshan_records() + [third])
        registry.add_relation(SONGSHAN_RELATION)
        chained = CanonicalAliasRelation(
            canonical_id=ALIAS_EXHIBITION_ID,  # already an alias itself
            alias_id=third["exhibition_id"],
            provenance=CANONICAL_ALIAS_PROVENANCE,
        )
        with pytest.raises(AliasCycleError):
            registry.add_relation(chained)

    def test_reusing_an_aliased_away_id_for_a_different_canonical_is_rejected(self):
        unrelated_exhibition = {
            "exhibition_id": "cccc0000-0000-4000-8000-000000000003",
            "museum": "someotherunrelatedvenue",
            "title_zh": "完全不同的展覽",
            "dates": "2030.01.01 – 2030.02.01",
            "link": "https://example.test/other",
        }
        registry = DualIdentityRegistry(_songshan_records() + [unrelated_exhibition])
        registry.add_relation(SONGSHAN_RELATION)

        attempted_reuse = CanonicalAliasRelation(
            canonical_id=unrelated_exhibition["exhibition_id"],
            alias_id=ALIAS_EXHIBITION_ID,  # already aliased to CANONICAL_EXHIBITION_ID
            provenance=CANONICAL_ALIAS_PROVENANCE,
        )
        with pytest.raises(AliasReuseError):
            registry.add_relation(attempted_reuse)
        # the original, correct relation must still be intact:
        assert registry.resolve(ALIAS_EXHIBITION_ID)["museum"] == "songshanairportgallery"

    def test_re_adding_the_identical_relation_is_an_idempotent_no_op_not_an_error(self):
        registry = DualIdentityRegistry(_songshan_records())
        registry.add_relation(SONGSHAN_RELATION)
        registry.add_relation(SONGSHAN_RELATION)  # must not raise
        assert len(registry.relations()) == 1


class TestMigration:
    def _legacy_map(self):
        old_key = "ssairport__療癒停靠站__20261101"
        new_key = "songshanairportgallery__療癒停靠站__20261101"
        return old_key, new_key

    def test_migration_is_lossless_realistic_dataset(self):
        old_key, new_key = self._legacy_map()
        stored = {
            old_key: "want",
            "unrelated_venue__其他展覽__20260101": "seen",
            "another__展覽__20250505": "want",
        }
        migrated = migrate_want_seen_keys(stored, {old_key: new_key})

        # old key never dropped:
        assert migrated[old_key] == "want"
        # new canonical key now present with the same value:
        assert migrated[new_key] == "want"
        # unrelated keys completely untouched:
        assert migrated["unrelated_venue__其他展覽__20260101"] == "seen"
        assert migrated["another__展覽__20250505"] == "want"
        assert len(migrated) == len(stored) + 1

    def test_migration_never_overwrites_an_existing_different_canonical_value(self):
        old_key, new_key = self._legacy_map()
        stored = {old_key: "want", new_key: "seen"}  # user already has real data at new_key
        migrated = migrate_want_seen_keys(stored, {old_key: new_key})
        assert migrated[new_key] == "seen", "real existing canonical-key data must never be clobbered"
        assert migrated[old_key] == "want", "legacy key must never be dropped either"

    def test_migration_is_idempotent(self):
        old_key, new_key = self._legacy_map()
        stored = {
            old_key: "want",
            "unrelated_venue__其他展覽__20260101": "seen",
        }
        once = migrate_want_seen_keys(stored, {old_key: new_key})
        twice = migrate_want_seen_keys(once, {old_key: new_key})
        assert once == twice

    def test_migration_no_op_when_legacy_key_absent(self):
        old_key, new_key = self._legacy_map()
        stored = {"totally_unrelated__x__20200101": "want"}
        migrated = migrate_want_seen_keys(stored, {old_key: new_key})
        assert migrated == stored


class TestRollback:
    def test_rollback_restores_exact_pre_migration_state(self):
        old_key, new_key = self._legacy_map_static()
        pre_migration = {
            old_key: "want",
            "unrelated_venue__其他展覽__20260101": "seen",
        }
        migrated = migrate_want_seen_keys(pre_migration, {old_key: new_key})
        assert migrated != pre_migration  # sanity: migration actually did something

        rolled_back = rollback_migration(pre_migration, migrated)
        assert rolled_back == pre_migration

    def test_rollback_detects_a_violated_lossless_invariant(self):
        old_key, new_key = self._legacy_map_static()
        pre_migration = {old_key: "want"}
        corrupted_migrated = {old_key: "DIFFERENT_VALUE_SOMETHING_CORRUPTED_IT"}
        with pytest.raises(AssertionError):
            rollback_migration(pre_migration, corrupted_migrated)

    @staticmethod
    def _legacy_map_static():
        return (
            "ssairport__療癒停靠站__20261101",
            "songshanairportgallery__療癒停靠站__20261101",
        )
