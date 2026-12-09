"""Scratch, QUARANTINED prototype for the owner-approved dual-UUID
canonical+alias policy covering the ssairport/songshanairportgallery
venue duplicate (see docs/discovery/songshan-venue-canonicalization-design.md
Sec 5 and 8).

NOT applied to any real data file (manual_exhibitions.json,
archive.json, museums_master.json, exhibition_identity_registry.json
are all untouched by this module). NOT imported by app.py or any
production route. NOT activated.

Requires the owner's own explicit, SEPARATE sign-off before any of this
is applied to real data -- see CANONICAL_ALIAS_PROVENANCE.approval_status
below, which is deliberately "quarantined_pending_owner_approval", not
"owner_approved", even though the *policy shape* itself was approved by
the owner in the forwarded "Songshan: approve design policy ..." sprint
email dated 2026-12-08/09. The distinction: the owner approved WHAT the
policy should look like and authorized building/testing this prototype;
applying it to the real registry/data files is a separate, later
decision this module does not make for them.

Policy (owner-approved shape):
  - BOTH already-issued exhibition_id UUIDs are preserved forever.
    Neither is ever retired or deleted.
  - songshanairportgallery's UUID is canonical (per the canonical-id
    audit in the design doc Sec 2: older id, more history, richer
    official metadata).
  - ssairport's UUID is an alias pointing to the same real, independently
    verified exhibition ("療癒停靠站" / "Healing Stopover",
    2026.11.01-2027.01.31 -- see Sec 2 and 5 of the design doc for the
    evidence that these two already-minted ids are the same exhibition).
  - The relation carries an explicit provenance record (when
    established, on what evidence, under what approval scope) and stays
    quarantined until the owner separately approves real application.
"""
from dataclasses import dataclass
from typing import Dict, List, Tuple


CANONICAL_EXHIBITION_ID = "8983d087-5576-4d42-94b6-5d82b0650763"  # songshanairportgallery
ALIAS_EXHIBITION_ID = "9bf3c9fa-1a8d-47c4-a372-1eb7fd78c0d8"  # ssairport


class AliasCycleError(ValueError):
    """Raised when adding a relation would form a cycle in the alias graph."""


class AliasReuseError(ValueError):
    """Raised when an already-aliased id is re-pointed to a different
    canonical id without an explicit, separately-approved re-pointing
    step -- this module never allows silent reuse."""


@dataclass(frozen=True)
class AliasProvenance:
    established_at: str
    evidence_ref: str
    audit_ref: str
    approval_status: str  # "quarantined_pending_owner_approval" | "owner_approved"


@dataclass(frozen=True)
class CanonicalAliasRelation:
    canonical_id: str
    alias_id: str
    provenance: AliasProvenance


CANONICAL_ALIAS_PROVENANCE = AliasProvenance(
    established_at="2026-12-09T00:00:00+00:00",
    evidence_ref=(
        "docs/discovery/songshan-venue-canonicalization-design.md Sec 2 "
        "(canonical-id audit: songshanairportgallery older by 42 days, "
        "2 exhibitions vs 1, richer official metadata) and Sec 5 "
        "(dual-minted-identity finding: both ids already have real "
        "exhibition_id UUIDs for the same exhibition, '療癒停靠站' / "
        "'Healing Stopover', 2026.11.01-2027.01.31)"
    ),
    audit_ref="research/songshan-venue-canonicalization @ 1eeeadc",
    approval_status="quarantined_pending_owner_approval",
)

SONGSHAN_RELATION = CanonicalAliasRelation(
    canonical_id=CANONICAL_EXHIBITION_ID,
    alias_id=ALIAS_EXHIBITION_ID,
    provenance=CANONICAL_ALIAS_PROVENANCE,
)


class DualIdentityRegistry:
    """Wraps real exhibition_id -> record lookups (same record shape as
    scripts/exhibition_identity.IdentityRegistry -- dicts keyed by
    'exhibition_id') with a canonical+alias relation layer on top. The
    layer only ever ADDS an "these two ids mean the same exhibition"
    fact; it never deletes, renumbers, or mutates the underlying
    per-id records, and both ids keep resolving independently via
    resolve() -- the canonical/alias distinction only matters for
    *which record* a lookup returns, never for whether the id itself
    still exists.
    """

    def __init__(self, records: List[dict]):
        self._by_id: Dict[str, dict] = {}
        for record in records:
            eid = record["exhibition_id"]
            if eid in self._by_id:
                raise ValueError(f"duplicate exhibition_id in source records: {eid}")
            self._by_id[eid] = dict(record)
        self._relations: List[CanonicalAliasRelation] = []
        self._alias_to_canonical: Dict[str, str] = {}

    def add_relation(self, relation: CanonicalAliasRelation) -> None:
        if relation.canonical_id not in self._by_id:
            raise ValueError(f"canonical_id not a known exhibition_id: {relation.canonical_id}")
        if relation.alias_id not in self._by_id:
            raise ValueError(f"alias_id not a known exhibition_id: {relation.alias_id}")
        if relation.alias_id == relation.canonical_id:
            raise ValueError("alias_id and canonical_id must differ")

        # --- no-cycles ---
        # A two-hop chain (X canonical-for alias_id, alias_id canonical-for Y)
        # would exist if alias_id is already used as SOMEONE ELSE's canonical_id.
        if relation.alias_id in {r.canonical_id for r in self._relations}:
            raise AliasCycleError(
                f"{relation.alias_id} is already canonical for another alias; "
                "cannot also make it an alias (would form a 2-hop chain)"
            )
        # A direct A<->B or longer cycle back to canonical_id would exist if
        # canonical_id is itself already someone's alias.
        if relation.canonical_id in self._alias_to_canonical:
            raise AliasCycleError(
                f"{relation.canonical_id} is itself already an alias of "
                f"{self._alias_to_canonical[relation.canonical_id]}; cannot "
                "also make it canonical for another id (would form a chain)"
            )

        # --- no-reuse ---
        existing_target = self._alias_to_canonical.get(relation.alias_id)
        if existing_target is not None and existing_target != relation.canonical_id:
            raise AliasReuseError(
                f"{relation.alias_id} is already an alias of {existing_target}; "
                f"cannot re-point it to {relation.canonical_id} -- reuse of an "
                "aliased-away id for a different canonical is forbidden by "
                "this policy without an explicit, separately-approved step"
            )
        if existing_target == relation.canonical_id:
            return  # exact same relation re-added: idempotent no-op, not an error

        self._relations.append(relation)
        self._alias_to_canonical[relation.alias_id] = relation.canonical_id

    def resolve(self, exhibition_id: str):
        """Return the one real exhibition record for EITHER a canonical
        or an alias exhibition_id. Both ids must resolve to the SAME
        record object/content -- that "same verified exhibition"
        precondition is established by the caller via add_relation's
        provenance (an independent audit), never re-derived here from
        content-similarity guesswork."""
        canonical = self._alias_to_canonical.get(exhibition_id, exhibition_id)
        return self._by_id.get(canonical)

    def relations(self) -> List[CanonicalAliasRelation]:
        return list(self._relations)


def build_ordinal_mapping(exhibitions_snapshot: List[dict]) -> Dict[Tuple[str, int], str]:
    """Exact historical (museum_id, idx) -> exhibition_id mapping,
    derived from one real, already-recorded snapshot of exhibitions
    (same list shape fetch_all_exhibitions() returns: dicts with
    'museum' and 'exhibition_id'). idx is the 0-based position among
    all exhibitions sharing the same museum_id, in that snapshot's own
    order -- identical to the ordering app.py's exhibition_detail()
    route uses today.

    This is explicitly NOT a redirect generator and never infers a
    mapping for any (museum_id, idx) pair that was not actually present
    in the snapshot -- it only answers "what exhibition_id did this
    historical URL resolve to, as recorded", per Gate 4's "do not infer
    past identity from current ordinal."
    """
    mapping: Dict[Tuple[str, int], str] = {}
    counters: Dict[str, int] = {}
    for ex in exhibitions_snapshot:
        museum_id = ex["museum"]
        idx = counters.get(museum_id, 0)
        counters[museum_id] = idx + 1
        mapping[(museum_id, idx)] = ex["exhibition_id"]
    return mapping


def migrate_want_seen_keys(
    stored_state: Dict[str, object],
    legacy_to_canonical_stable_key: Dict[str, str],
) -> Dict[str, object]:
    """Remap a user's want/seen state (stable_key -> value, mirroring
    one user's localStorage bucket) from legacy stable keys onto their
    canonical equivalents.

    legacy_to_canonical_stable_key is an explicit, pre-computed map
    (never inferred inside this function -- building that map from real
    exhibition content is a separate, already-audited step).

    Additive and lossless: no existing key, old or new, is ever
    dropped. If the canonical key already holds a DIFFERENT value than
    the legacy key would produce, the canonical value wins and the
    legacy key is left exactly as-is (never overwritten) -- this
    function only ever fills in a missing canonical key from its legacy
    counterpart, it never clobbers real user data either direction.

    Idempotent: calling this twice, feeding the first call's own output
    back in as stored_state, produces byte-for-byte the same dict as
    calling it once.
    """
    migrated = dict(stored_state)
    for old_key, new_key in legacy_to_canonical_stable_key.items():
        if old_key not in stored_state:
            continue
        if new_key not in migrated:
            migrated[new_key] = stored_state[old_key]
        # old_key is deliberately NEVER deleted -- see rollback_migration.
    return migrated


def rollback_migration(
    pre_migration_state: Dict[str, object],
    migrated_state: Dict[str, object],
) -> Dict[str, object]:
    """Cleanly undo migrate_want_seen_keys(). Because migration is
    purely additive, rollback is just discarding whatever migration
    added and restoring the pre-migration dict -- this function also
    asserts the lossless invariant held (every pre-migration key/value
    is still present, unchanged, inside migrated_state) before
    returning, so a violation surfaces immediately rather than being
    silently "rolled back" over.
    """
    for key, value in pre_migration_state.items():
        if migrated_state.get(key) != value:
            raise AssertionError(
                f"lossless invariant violated during migration: "
                f"{key!r} changed from {value!r} to {migrated_state.get(key)!r}"
            )
    return dict(pre_migration_state)
