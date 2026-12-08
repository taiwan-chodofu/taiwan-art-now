"""READ-ONLY fuzzy cross-file duplicate candidate survey (scratch-only).

Owner-approved follow-up to duplicate_resolution_policy_prototype.py's
exact/_stable_key-based 3-pair finding. The 3rd pair (99dac 朴劭妍創作個展)
was only caught because its subtitle-drop happened to still leave link +
start_date + artist intact; this survey widens detection to FUZZY title
similarity (tolerant of punctuation, whitespace, and subtitle differences)
so pairs where even the link or start_date also drifted are not missed.

THIS SCRIPT PERFORMS NO WRITES, NO MERGES, NO bootstrap() CALLS, AND MINTS
NO IDENTITY. It only reads manual_exhibitions.json / archive.json and
prints a report. Every candidate it surfaces beyond the 3 already-confirmed
pairs is left for manual owner review -- "ambiguous" and "ran" candidates
are reported with evidence and a confidence label, never auto-resolved.

Algorithm:
  1. Group all rows (from both files) by museum -- a different museum is
     never a match, same as the existing policy's hard gate.
  2. Within each museum group, compare every pair of rows (title identical
     already-confirmed pairs are skipped) using:
       - fuzzy title_zh similarity (difflib.SequenceMatcher ratio on a
         normalized title with whitespace/punctuation stripped), PLUS a
         prefix/subset check so "X" vs "X：subtitle" scores as a strong
         match even though their raw ratio alone may be mediocre
       - same normalized link (reusing the existing policy's normalizer)
       - same or near-same start_date (exact, or within +/-3 days to allow
         for a residency/opening-date correction)
       - artist overlap (reusing the existing policy's normalizer)
  3. A pair becomes a reportable "candidate" if title similarity is high
     (>=0.6 ratio or a clean prefix/subset match) OR if it has >=2 of the
     other independent signals (link/date/artist) -- i.e. the same
     corroboration discipline as the exact-match policy, just with a fuzzy
     title signal substituted for exact-title-equality.
  4. Confidence label:
       - "same-exhibition-likely": title match (fuzzy or exact) AND >=1
         other independent signal, OR link match AND >=1 other signal
         (mirrors the existing verified-pair bar)
       - "inconclusive": exactly one independent signal with no title
         corroboration, or a fuzzy title match alone with no other signal
       - "probably-coincidental": reported only if the fuzzy survey nearly
         flagged it but a hard disqualifier applies (different date entirely,
         no artist overlap, no link match) -- kept for transparency about
         near-misses that were NOT flagged as real candidates
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from pathlib import Path
from typing import Optional

try:
    from scripts.duplicate_resolution_policy_prototype import (
        _normalize_artist,
        _normalize_link,
        _start_date,
    )
except ImportError:
    from duplicate_resolution_policy_prototype import (
        _normalize_artist,
        _normalize_link,
        _start_date,
    )

ROOT = Path(__file__).resolve().parent.parent

# The 3 pairs already confirmed by the prior exact/_stable_key-based pass.
# Skip re-reporting these as "new" candidates.
ALREADY_CONFIRMED = {
    frozenset({("manual_exhibitions.json", 91), ("archive.json", 324)}),
    frozenset({("archive.json", 124), ("archive.json", 329)}),
    frozenset({("archive.json", 125), ("archive.json", 330)}),
}


def _normalize_title(title: str) -> str:
    t = title or ""
    t = re.sub(r"[：:\-－—、，,。.！!（(].*", "", t)  # drop trailing subtitle/punct clause
    t = re.sub(r"[\s　]+", "", t)
    return t


def _title_similarity(a: str, b: str) -> tuple[float, bool]:
    """Returns (sequencematcher_ratio_on_full_normalized_title,
    is_prefix_or_subset_match_on_the_subtitle-stripped_core)."""
    na_full = re.sub(r"[\s　]+", "", a or "")
    nb_full = re.sub(r"[\s　]+", "", b or "")
    ratio = SequenceMatcher(None, na_full, nb_full).ratio() if (na_full and nb_full) else 0.0
    core_a = _normalize_title(a)
    core_b = _normalize_title(b)
    prefix_match = bool(core_a and core_b and (core_a == core_b or core_a.startswith(core_b) or core_b.startswith(core_a)))
    return ratio, prefix_match


def _parse_date(s: str) -> Optional[datetime]:
    s = (s or "").strip()
    for fmt in ("%Y.%m.%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _dates_close(a: str, b: str, tolerance_days: int = 3) -> bool:
    da, db = _parse_date(a), _parse_date(b)
    if da is None or db is None:
        return a.strip() == b.strip() and bool(a.strip())
    return abs((da - db).days) <= tolerance_days


@dataclass
class FuzzyCandidate:
    key_a: tuple
    key_b: tuple
    museum: str
    title_a: str
    title_b: str
    title_ratio: float
    prefix_match: bool
    same_link: bool
    dates_close: bool
    artist_overlap: bool
    confidence: str
    evidence: str


def load_rows():
    manual = json.loads((ROOT / "manual_exhibitions.json").read_text(encoding="utf-8"))["exhibitions"]
    archive = json.loads((ROOT / "archive.json").read_text(encoding="utf-8"))["exhibitions"]
    rows = []
    for i, r in enumerate(manual):
        rows.append(("manual_exhibitions.json", i, r))
    for i, r in enumerate(archive):
        rows.append(("archive.json", i, r))
    return rows


def survey() -> list[FuzzyCandidate]:
    rows = load_rows()
    by_museum: dict[str, list] = {}
    for src, idx, r in rows:
        by_museum.setdefault(r.get("museum", ""), []).append((src, idx, r))

    candidates: list[FuzzyCandidate] = []
    for museum, group in by_museum.items():
        if not museum or len(group) < 2:
            continue
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                src_a, idx_a, rec_a = group[i]
                src_b, idx_b, rec_b = group[j]
                key_a, key_b = (src_a, idx_a), (src_b, idx_b)
                pair_set = frozenset({key_a, key_b})
                if pair_set in ALREADY_CONFIRMED:
                    continue

                title_a, title_b = rec_a.get("title_zh", ""), rec_b.get("title_zh", "")
                if title_a == title_b:
                    continue  # exact-title pairs are the existing policy's job, not fuzzy's

                ratio, prefix_match = _title_similarity(title_a, title_b)
                link_a, link_b = _normalize_link(rec_a.get("link")), _normalize_link(rec_b.get("link"))
                # The shared policy's _normalize_link only recognizes a
                # "?id=" / "&id=" query param (e.g. 99dac's URL shape). Many
                # other venues use a different param name (e.g. "actId=") or
                # a path-segment slug (e.g. an Instagram post shortcode), so
                # it misses exact-raw-URL matches that ARE a real signal.
                # Add a raw-string-equality fallback here (survey-only --
                # does not change the shared corroborate() used elsewhere).
                # Deliberately do NOT strip a "#fragment" -- some venues
                # (e.g. fubon) use the fragment itself to distinguish
                # different sub-exhibits on one page, so stripping it would
                # manufacture a false link match between genuinely distinct
                # exhibitions.
                raw_link_a = (rec_a.get("link") or "").rstrip("/")
                raw_link_b = (rec_b.get("link") or "").rstrip("/")
                # Confirmed false-positive pattern while running this survey:
                # many venues' `link` field is a bare venue homepage or a
                # bare social-media PAGE root (e.g. kdmofa.tnua.edu.tw,
                # facebook.com/ASIAMOMA, a generic .gov.tw homepage) reused
                # identically across many genuinely distinct exhibitions --
                # the exact false-positive risk the existing policy's
                # KDMOFA negative-control test already guards against for
                # exact-title matching. Raw equality must NOT count as a
                # signal unless the link actually points at a specific
                # item (a query string, or an opaque per-post path segment
                # such as Instagram's "/p/<shortcode>/"), not just a bare
                # domain or social-page root.
                def _is_specific_item_link(u: str) -> bool:
                    if not u or "?" in u:
                        return bool(u)
                    if "/p/" in u:  # Instagram individual post
                        return True
                    path = re.sub(r"^https?://[^/]+/?", "", u).strip("/")
                    return bool(path) and "/" in path  # more than a single page-root segment
                raw_link_equal = bool(
                    raw_link_a and raw_link_a == raw_link_b
                    and _is_specific_item_link(raw_link_a)
                )
                same_link = bool(link_a and link_b and link_a == link_b) or raw_link_equal
                dates_close = _dates_close(_start_date(rec_a), _start_date(rec_b))
                overlap = bool(
                    {_normalize_artist(x) for x in (rec_a.get("artists") or []) if x}
                    & {_normalize_artist(x) for x in (rec_b.get("artists") or []) if x}
                )

                title_signal = ratio >= 0.6 or prefix_match
                other_signals = sum([same_link, dates_close, overlap])

                if not (title_signal or other_signals >= 2):
                    continue  # not even a near-miss worth reporting

                if title_signal and other_signals >= 1:
                    confidence = "same-exhibition-likely"
                elif same_link and other_signals >= 1:
                    confidence = "same-exhibition-likely"
                elif title_signal or other_signals >= 1:
                    confidence = "inconclusive"
                else:
                    confidence = "probably-coincidental"

                evidence = (
                    f"title_ratio={ratio:.2f} prefix_or_subset_match={prefix_match} "
                    f"same_link={same_link} dates_close={dates_close} artist_overlap={overlap}"
                )
                candidates.append(FuzzyCandidate(
                    key_a, key_b, museum, title_a, title_b, ratio, prefix_match,
                    same_link, dates_close, overlap, confidence, evidence,
                ))
    return candidates


def main():
    candidates = survey()
    print(f"Fuzzy survey: {len(candidates)} new candidate(s) beyond the 3 already-confirmed pairs.\n")
    for c in candidates:
        print(f"[{c.confidence}] museum={c.museum}")
        print(f"  A: {c.key_a[0]}[{c.key_a[1]}] title_zh={c.title_a!r}")
        print(f"  B: {c.key_b[0]}[{c.key_b[1]}] title_zh={c.title_b!r}")
        print(f"  evidence: {c.evidence}")
        print()


if __name__ == "__main__":
    main()
