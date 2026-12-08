"""READ-ONLY final exhaustive duplicate-candidate survey (scratch-only, owner-timeboxed).

Owner-directed FINAL round for this investigation line, broader than the prior
museum-scoped fuzzy survey (duplicate_fuzzy_candidate_survey.py), which hard-gated
on "same museum" and only fuzzy-matched title_zh. This script adds three angles
that gate missed by construction:

  1. CROSS-VENUE: same/near-identical title+date pair recorded under two
     DIFFERENT museum ids (touring show, or a data-entry venue mismatch).
  2. MULTILINGUAL: title_zh matches (exact or fuzzy) but title_en diverges
     non-trivially, or vice versa -- a mismatch the prior zh-only fuzzy pass
     could not see because it only ever compared title_zh.
  3. DATE VARIANT: same museum + fuzzy-matching title, but start_date differs
     by MORE than the existing 3-day tolerance (up to a configurable wider
     window) -- catches a postponed/corrected start date between a manual and
     an archive copy of the same show. (End-date-only drift is already folded
     into _stable_key by design -- see app.py's _stable_key docstring -- so is
     NOT a new angle here.)

THIS SCRIPT PERFORMS NO WRITES, NO MERGES, NO bootstrap() CALLS, AND MINTS NO
IDENTITY. Read-only report only. Every candidate is left for manual owner
review with an evidence string and confidence label, same discipline as
duplicate_fuzzy_candidate_survey.py.

Timebox note: angle 1 (cross-venue) is the only O(n^2) pass across ALL 660
rows (irrespective of museum) -- it is gated by a title-similarity pre-filter
first so this stays a single feasible pass, not full semantic pairwise
comparison. Angles 2 and 3 reuse the museum-grouping already computed for
angle 1's pre-filter, so the whole script is one bounded pass over the data,
consistent with the owner's explicit timebox instruction.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Optional

try:
    from scripts.duplicate_resolution_policy_prototype import _normalize_artist, _start_date
except ImportError:
    from duplicate_resolution_policy_prototype import _normalize_artist, _start_date

ROOT = Path(__file__).resolve().parent.parent

# All 18 record-pairs/groups already examined and verdicted in
# docs/discovery/exhibition-identity-inventory-655-recalc.md sections 6 and 7.
# Any candidate this survey would re-surface among these exact keys is
# skipped -- this round is specifically about angles the prior rounds could
# not see (cross-venue, multilingual, wider date drift), not re-litigating
# already-verdicted pairs.
ALREADY_EXAMINED = {
    frozenset({("manual_exhibitions.json", 91), ("archive.json", 324)}),
    frozenset({("archive.json", 124), ("archive.json", 329)}),
    frozenset({("archive.json", 125), ("archive.json", 330)}),
    frozenset({("archive.json", 389), ("archive.json", 396)}),
    frozenset({("archive.json", 301), ("archive.json", 307)}),
    frozenset({("archive.json", 287), ("archive.json", 290)}),
    frozenset({("archive.json", 418), ("archive.json", 422)}),
    frozenset({("archive.json", 339), ("archive.json", 344)}),
    frozenset({("archive.json", 315), ("archive.json", 322)}),
    frozenset({("archive.json", 367), ("archive.json", 377)}),
    frozenset({("archive.json", 369), ("archive.json", 378)}),
    frozenset({("archive.json", 441), ("archive.json", 442)}),
    frozenset({("archive.json", 410), ("archive.json", 412)}),
    frozenset({("manual_exhibitions.json", 107), ("archive.json", 288)}),
    frozenset({("manual_exhibitions.json", 107), ("archive.json", 291)}),
    frozenset({("archive.json", 288), ("archive.json", 291)}),
    frozenset({("manual_exhibitions.json", 177), ("manual_exhibitions.json", 178)}),
    frozenset({("archive.json", 241), ("archive.json", 311)}),
    frozenset({("manual_exhibitions.json", 76), ("manual_exhibitions.json", 77)}),
    frozenset({("manual_exhibitions.json", 110), ("archive.json", 200)}),
}


def load_rows():
    manual = json.loads((ROOT / "manual_exhibitions.json").read_text(encoding="utf-8"))["exhibitions"]
    archive = json.loads((ROOT / "archive.json").read_text(encoding="utf-8"))["exhibitions"]
    rows = []
    for i, r in enumerate(manual):
        rows.append(("manual_exhibitions.json", i, r))
    for i, r in enumerate(archive):
        rows.append(("archive.json", i, r))
    return rows


def _norm_core_title(title: str) -> str:
    """Normalized "core" title for prefix/subset matching.

    BUG FOUND AND FIXED while running this survey: naively cutting at the
    first subtitle-separator character (as duplicate_fuzzy_candidate_survey.py
    does) truncates bracket-prefixed titles -- this dataset's dominant
    convention, e.g. "【（住）在山裡看山】林瑋詩個展" -- down to just "【",
    because the "（" immediately inside the opening "【" is mistaken for a
    subtitle separator. Every bracket-titled exhibition then trivially
    "prefix-matches" every other one (they all start with "【"), producing
    mass false positives (observed: one title false-matched ~15 unrelated
    venues' exhibitions in the raw first run). Fix: preserve any leading
    "【...】" bracket verbatim as the title's anchor, and only hunt for a
    subtitle separator in the text AFTER the closing bracket.
    """
    t = title or ""
    m = re.match(r"^(【[^】]*】)(.*)$", t)
    if m:
        head, rest = m.group(1), m.group(2)
    else:
        head, rest = "", t
    rest_cut = re.sub(r"[：:\-－—、，,。.！!（(].*", "", rest)
    core = re.sub(r"[\s　]+", "", head + rest_cut)
    return core


def _title_ratio(a: str, b: str) -> float:
    na = re.sub(r"[\s　]+", "", a or "")
    nb = re.sub(r"[\s　]+", "", b or "")
    if not na or not nb:
        return 0.0
    return SequenceMatcher(None, na, nb).ratio()


def _parse_date(s: str) -> Optional[datetime]:
    s = (s or "").strip()
    for fmt in ("%Y.%m.%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


@dataclass
class Candidate:
    angle: str
    key_a: tuple
    key_b: tuple
    museum_a: str
    museum_b: str
    title_a: str
    title_b: str
    confidence: str
    evidence: str


def main():
    rows = load_rows()
    candidates: list[Candidate] = []

    # ---- Pre-filter shared by all three angles: strong title_zh similarity
    # (ratio or prefix/subset on the subtitle-stripped core), computed once
    # across ALL pairs with a non-trivial normalized title. This is the
    # single O(n^2) pass that keeps angle 1 (cross-venue) feasible within the
    # timebox: 660 rows but most have unique/short titles, so the candidate
    # set surviving this filter is small.
    normed = []
    for src, idx, r in rows:
        core = _norm_core_title(r.get("title_zh") or r.get("title_en") or "")
        if core:
            normed.append((src, idx, r, core))

    seen_pairs_this_run = set()

    for i in range(len(normed)):
        src_a, idx_a, rec_a, core_a = normed[i]
        for j in range(i + 1, len(normed)):
            src_b, idx_b, rec_b, core_b = normed[j]
            key_a, key_b = (src_a, idx_a), (src_b, idx_b)
            pair_set = frozenset({key_a, key_b})
            if pair_set in ALREADY_EXAMINED or pair_set in seen_pairs_this_run:
                continue

            title_a_full, title_b_full = rec_a.get("title_zh", ""), rec_b.get("title_zh", "")
            ratio = _title_ratio(title_a_full, title_b_full)
            prefix_match = core_a == core_b or core_a.startswith(core_b) or core_b.startswith(core_a)
            title_signal = ratio >= 0.6 or prefix_match
            if not title_signal:
                continue  # not a title match at all -- not relevant to any of the 3 angles below

            museum_a, museum_b = rec_a.get("museum", ""), rec_b.get("museum", "")
            da, db = _start_date(rec_a), _start_date(rec_b)
            da_dt, db_dt = _parse_date(da), _parse_date(db)
            date_delta_days = abs((da_dt - db_dt).days) if (da_dt and db_dt) else None

            # ---- Angle 1: CROSS-VENUE (different museum ids)
            if museum_a and museum_b and museum_a != museum_b:
                # Require title match (already true here) AND dates close
                # (<=7 days, a bit wider than the same-venue 3-day tolerance
                # to allow for a touring show's per-stop opening-date drift)
                # to avoid flagging two unrelated venues that happen to use
                # a generic/common exhibition title.
                if date_delta_days is not None and date_delta_days <= 7:
                    seen_pairs_this_run.add(pair_set)
                    candidates.append(Candidate(
                        "cross-venue", key_a, key_b, museum_a, museum_b, title_a_full, title_b_full,
                        "same-exhibition-likely" if ratio >= 0.85 or prefix_match else "inconclusive",
                        f"title_ratio={ratio:.2f} prefix_match={prefix_match} museum_a={museum_a} museum_b={museum_b} date_delta_days={date_delta_days}",
                    ))
                elif ratio >= 0.95:
                    # Very high title similarity but dates far apart or
                    # missing -- report as inconclusive near-miss rather than
                    # silently dropping (transparency, per prior round's
                    # convention of reporting near-misses too).
                    seen_pairs_this_run.add(pair_set)
                    candidates.append(Candidate(
                        "cross-venue", key_a, key_b, museum_a, museum_b, title_a_full, title_b_full,
                        "inconclusive",
                        f"title_ratio={ratio:.2f} museum_a={museum_a} museum_b={museum_b} date_delta_days={date_delta_days} (title near-identical but dates not close or unparseable)",
                    ))
                continue

            # From here on, same museum (museum_a == museum_b) or one/both missing.
            if not (museum_a and museum_b):
                continue  # can't meaningfully classify angle 2/3 without a museum anchor

            # ---- Angle 3: DATE VARIANT (same museum, matching title, start
            # dates differ by MORE than the existing 3-day tolerance that
            # duplicate_fuzzy_candidate_survey.py already covers). Window
            # capped at 60 days to stay a plausible "same show, corrected or
            # postponed start date" rather than an unrelated later run.
            if date_delta_days is not None and 3 < date_delta_days <= 60:
                seen_pairs_this_run.add(pair_set)
                candidates.append(Candidate(
                    "date-variant", key_a, key_b, museum_a, museum_b, title_a_full, title_b_full,
                    "same-exhibition-likely" if (ratio >= 0.85 or prefix_match) else "inconclusive",
                    f"title_ratio={ratio:.2f} prefix_match={prefix_match} start_a={da} start_b={db} date_delta_days={date_delta_days}",
                ))
                continue

            # ---- Angle 2: MULTILINGUAL (title_zh matches/near-matches, but
            # title_en diverges non-trivially, or vice versa) -- only
            # evaluated for same-museum pairs not already caught above, and
            # only when dates are close (<=3 days, i.e. would ALREADY be a
            # same-museum exact/near-title match if title_en agreed -- the
            # divergent title_en is the only reason this wasn't already
            # flagged by the zh-only prior survey).
            if date_delta_days is not None and date_delta_days <= 3:
                en_a, en_b = (rec_a.get("title_en") or "").strip(), (rec_b.get("title_en") or "").strip()
                if en_a and en_b:
                    en_ratio = SequenceMatcher(None, en_a.lower(), en_b.lower()).ratio()
                    if en_ratio < 0.5 and (ratio >= 0.6 or prefix_match):
                        seen_pairs_this_run.add(pair_set)
                        candidates.append(Candidate(
                            "multilingual-divergence", key_a, key_b, museum_a, museum_b, title_a_full, title_b_full,
                            "inconclusive",
                            f"title_zh_ratio={ratio:.2f} title_en_ratio={en_ratio:.2f} en_a={en_a!r} en_b={en_b!r} date_delta_days={date_delta_days}",
                        ))

    return candidates


if __name__ == "__main__":
    cands = main()
    print(f"Final survey: {len(cands)} new candidate(s) across 3 angles beyond the 18 already-examined record-pairs.\n")
    by_angle: dict[str, int] = {}
    for c in cands:
        by_angle[c.angle] = by_angle.get(c.angle, 0) + 1
        print(f"[{c.angle}/{c.confidence}]")
        print(f"  A: {c.key_a[0]}[{c.key_a[1]}] museum={c.museum_a} title_zh={c.title_a!r}")
        print(f"  B: {c.key_b[0]}[{c.key_b[1]}] museum={c.museum_b} title_zh={c.title_b!r}")
        print(f"  evidence: {c.evidence}")
        print()
    print("By angle:", by_angle)
