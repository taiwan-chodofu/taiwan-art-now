"""Pre-issuance cross-file duplicate resolution policy (DESIGN PROTOTYPE,
scratch-only). Owner-approved follow-up to docs/discovery/
exhibition-identity-inventory-655-recalc.md's P2.6 finding that
scripts/exhibition_identity_bootstrap.bootstrap() has no dedup logic of
its own and would mint two different exhibition_ids for a genuine
cross-file duplicate pair if run against the raw, undeduplicated combined
corpus.

THIS MODULE IS NOT WIRED INTO bootstrap() OR ANY PRODUCTION PATH. It is a
pure-function design prototype: given two candidate rows (plus optional
already-issued exhibition_ids), it decides whether they are the same
real-world exhibition and, if so, how to merge them -- without performing
any I/O, without calling bootstrap(), and without writing to
manual_exhibitions.json / archive.json / any identity registry.

Why corroboration beyond _stable_key is required (owner directive: "stable_key
equality alone is not proof"): this prototype's own fixture data contains a
pair (99dac "朴劭妍創作個展：夢遊石花園" vs "朴劭妍創作個展") that is a genuine
same-exhibition duplicate -- same link, same museum, same start date, same
artist -- but FAILS _stable_key's exact-title match, because the later
snapshot dropped the subtitle from title_zh. Relying on title string equality
alone would have missed this pair entirely (a false negative); relying on
link equality alone, by contrast, would falsely group dozens of unrelated
exhibitions that merely share a venue's generic Facebook/Instagram homepage
URL as their `link` field (a false positive -- confirmed by inspecting the
real combined corpus, where most venues reuse one generic social-media URL
across many distinct shows). Neither signal alone is reliable; this
prototype requires at least two independent corroborating signals before
declaring a pair "same exhibition," and quarantines everything else.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional


def _normalize_link(link: Optional[str]) -> Optional[str]:
    """Collapse a link to (base_path, id=param) so exhibition-detail URLs
    that differ only in unrelated query noise still compare equal, while
    NOT collapsing two different id= values or a bare venue homepage."""
    if not link:
        return None
    m = re.search(r"[?&]id=([\w-]+)", link)
    base = link.split("?")[0].rstrip("/")
    if m:
        return base + "::id=" + m.group(1)
    return None  # a link with no id= param is never treated as a unique signal


def _normalize_artist(name: str) -> str:
    """Strip parenthetical romanizations/annotations and whitespace so
    '張可昱（Koyu Chang）' and '張可昱' compare equal on their shared core."""
    core = re.sub(r"[（(].*?[）)]", "", name or "")
    return re.sub(r"\s+", "", core).strip()


def _artists_overlap(a: list, b: list) -> bool:
    na = {_normalize_artist(x) for x in (a or []) if x}
    nb = {_normalize_artist(x) for x in (b or []) if x}
    return bool(na and nb and (na & nb))


def _stable_key(record: dict) -> tuple:
    """Mirrors app.py's _stable_key(): (museum, title_zh, start_date),
    deliberately excluding end_date. Re-implemented locally so this
    prototype has no import-time dependency on app.py (consistent with
    this repo's existing scratch-pilot convention of not importing
    Flask-route-bearing modules from offline analysis code)."""
    museum = record.get("museum", "")
    title = record.get("title_zh", "")
    dates = record.get("dates", "") or ""
    start = dates.split("–")[0].split("-")[0].strip() if "–" in dates else dates.strip()
    return (museum, title, start)


def _start_date(record: dict) -> str:
    dates = record.get("dates", "") or ""
    if "–" in dates:
        return dates.split("–")[0].strip()
    return dates.strip()


@dataclass
class Corroboration:
    same_museum: bool
    same_stable_key_title: bool
    same_normalized_link: bool
    same_start_date: bool
    artists_overlap: bool
    signal_count: int
    verified: bool
    reason: str


def corroborate(record_a: dict, record_b: dict) -> Corroboration:
    """Compute independent corroborating signals for a candidate pair.
    `verified=True` requires at least two independent signals beyond
    mere museum equality (museum alone is never sufficient -- a venue
    hosts many distinct exhibitions)."""
    same_museum = record_a.get("museum") == record_b.get("museum")
    same_title = record_a.get("title_zh") == record_b.get("title_zh")
    link_a = _normalize_link(record_a.get("link"))
    link_b = _normalize_link(record_b.get("link"))
    same_link = bool(link_a and link_b and link_a == link_b)
    same_start = _start_date(record_a) == _start_date(record_b)
    overlap = _artists_overlap(record_a.get("artists"), record_b.get("artists"))

    # Independent signals eligible to count toward verification.
    # same_museum is required as a gate but does not itself count --
    # otherwise any two unrelated shows at the same venue would pass.
    independent_signals = sum([same_title, same_link, same_start, overlap])

    if not same_museum:
        return Corroboration(same_museum, same_title, same_link, same_start,
                              overlap, 0, False, "different museum: never a match")

    verified = same_link and independent_signals >= 2
    if verified:
        reason = "link-identified same exhibition, corroborated by >=1 additional signal"
    elif same_title and same_start and independent_signals >= 2:
        verified = True
        reason = "stable_key-identified same exhibition, corroborated by >=1 additional signal"
    else:
        reason = (
            f"insufficient corroboration ({independent_signals} independent "
            "signal(s); need a matching link AND one more signal, or a "
            "matching title+start_date AND one more signal)"
        )

    return Corroboration(same_museum, same_title, same_link, same_start,
                          overlap, independent_signals, verified, reason)


@dataclass
class ResolutionDecision:
    verdict: str  # "same" | "ambiguous"
    preserved_exhibition_id: Optional[str]
    winning_source: Optional[str]  # "a" | "b"
    merged_record: Optional[dict]
    provenance: Optional[dict]
    corroboration: Corroboration
    quarantine_reason: Optional[str] = None


def _is_current_manual(source_label: str) -> bool:
    return source_label == "manual_exhibitions.json"


def resolve_pair(
    record_a: dict,
    source_a: str,
    record_b: dict,
    source_b: str,
    existing_id_a: Optional[str] = None,
    existing_id_b: Optional[str] = None,
) -> ResolutionDecision:
    """Decide how to resolve one candidate duplicate pair. NEVER mints a
    new ID, never writes anything -- returns a decision object only.

    Preservation rule: if either side already carries an issued
    exhibition_id, that ID is preserved verbatim. If both sides somehow
    carry *different* already-issued IDs, that is itself a conflict and
    the pair is quarantined rather than silently picking one (this can
    only happen if a prior migration ran before this policy existed;
    it is not expected in the current, pre-mint state of this repo).
    """
    corr = corroborate(record_a, record_b)
    if not corr.verified:
        return ResolutionDecision(
            verdict="ambiguous",
            preserved_exhibition_id=None,
            winning_source=None,
            merged_record=None,
            provenance=None,
            corroboration=corr,
            quarantine_reason=corr.reason,
        )

    if existing_id_a and existing_id_b and existing_id_a != existing_id_b:
        return ResolutionDecision(
            verdict="ambiguous",
            preserved_exhibition_id=None,
            winning_source=None,
            merged_record=None,
            provenance=None,
            corroboration=corr,
            quarantine_reason=(
                f"conflicting already-issued IDs ({existing_id_a!r} vs "
                f"{existing_id_b!r}) for a verified-same pair -- requires "
                "manual owner review, never auto-resolved"
            ),
        )
    preserved_id = existing_id_a or existing_id_b  # None if neither has one yet

    # Precedence for winning metadata: manual_exhibitions.json (current,
    # live-maintained) beats archive.json (historical snapshot). Within
    # the same file, the later added_at wins (newer snapshot).
    a_is_manual = _is_current_manual(source_a)
    b_is_manual = _is_current_manual(source_b)
    if a_is_manual and not b_is_manual:
        winner, loser, winning_source, losing_source = record_a, record_b, source_a, source_b
    elif b_is_manual and not a_is_manual:
        winner, loser, winning_source, losing_source = record_b, record_a, source_b, source_a
    else:
        added_a = record_a.get("added_at") or ""
        added_b = record_b.get("added_at") or ""
        if added_b > added_a:
            winner, loser, winning_source, losing_source = record_b, record_a, source_b, source_a
        else:
            winner, loser, winning_source, losing_source = record_a, record_b, source_a, source_b

    merged_record = dict(winner)
    if preserved_id:
        merged_record["exhibition_id"] = preserved_id

    provenance = {
        "superseded_source": losing_source,
        "superseded_title_zh": loser.get("title_zh"),
        "superseded_dates": loser.get("dates"),
        "superseded_added_at": loser.get("added_at"),
        "superseded_link": loser.get("link"),
        "merge_reason": corr.reason,
    }

    return ResolutionDecision(
        verdict="same",
        preserved_exhibition_id=preserved_id,
        winning_source=winning_source,
        merged_record=merged_record,
        provenance=provenance,
        corroboration=corr,
    )
