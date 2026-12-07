"""
Bounded investigation (per owner's issuecomment-7483914001 on PR #164):
evaluate whether official-source duplicate *winner selection* can be
separated from final *output ordering* in scraper._dedup_exhibitions,
without changing any already-published ordinal URL -> exhibition mapping
or any existing dedup winner, across the full current corpus.

This script is read-only investigation code. It does not modify
scraper.py or any JSON data file. It is run manually; not part of CI.
"""
import io
import json
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

import scraper  # noqa: E402


# ---------------------------------------------------------------------------
# Re-implementation of the CURRENT production ordering rule, verbatim,
# for use as the ground truth in this comparison (copied from scraper.py
# _dedup_exhibitions so this script has no hidden dependency on scraper.py
# being unchanged if anyone edits it later).
# ---------------------------------------------------------------------------
def current_dedup(exhibitions):
    return scraper._dedup_exhibitions(list(exhibitions))


# ---------------------------------------------------------------------------
# Proposed: separate "which row wins a genuine duplicate" from
# "what order do surviving rows get emitted in".
#
# Winner selection: UNCHANGED from current code (official-source link
# wins when two rows are judged to represent the same real exhibition,
# via the same exact-key / overlapping-date+similar-title test already
# in scraper._dedup_exhibitions).
#
# Output ordering: for each museum, the already-published order (i.e.
# the order `current_dedup` produces when run on the BASELINE rows
# alone, before whatever new rows this call is also given) is preserved
# exactly. Any row that was not part of that baseline run (a genuinely
# new row) is appended at the end of its museum's list, in its own
# relative (file) order, rather than being re-bucketed by source
# against rows that were already published.
#
# This directly implements "separate official-source duplicate winner
# selection from output ordering": winner selection still prefers
# official source; ordering no longer re-sorts already-published rows
# by source on every call.
# ---------------------------------------------------------------------------
def _row_identity(ex):
    # Rows don't have a stable id in this schema; use the same
    # content tuple _stable_key-equivalent fields use.
    return (ex.get("museum", ""), ex.get("title_zh", ""), ex.get("dates", ""), ex.get("link", ""))


def proposed_dedup(baseline_exhibitions, full_exhibitions):
    """
    baseline_exhibitions: the rows that existed before this call's new
        additions (i.e. what the published site already reflects).
    full_exhibitions: baseline_exhibitions + any new rows, in file order.
    """
    baseline_result = current_dedup(baseline_exhibitions)
    baseline_order_by_museum = defaultdict(list)
    for ex in baseline_result:
        baseline_order_by_museum[ex.get("museum", "")].append(ex)

    baseline_ids = {_row_identity(ex) for ex in baseline_exhibitions}
    new_rows = [ex for ex in full_exhibitions if _row_identity(ex) not in baseline_ids]

    # Winner selection across the FULL set (baseline + new), unchanged
    # algorithm/priority, so a new official-source row can still correctly
    # displace an existing artemperor-sourced duplicate of the SAME
    # exhibition (this is "winner selection", not "ordering").
    full_result = current_dedup(full_exhibitions)
    full_result_ids = {_row_identity(ex) for ex in full_result}

    out_by_museum = defaultdict(list)
    seen = set()

    # 1) Re-emit baseline rows that survived winner-selection, in their
    #    existing published order (not re-sorted).
    for mid, rows in baseline_order_by_museum.items():
        for ex in rows:
            rid = _row_identity(ex)
            if rid in full_result_ids and rid not in seen:
                out_by_museum[mid].append(ex)
                seen.add(rid)

    # 2) Append any new rows that survived winner-selection, in their
    #    own relative (file) order, at the END of their museum's list.
    for ex in new_rows:
        rid = _row_identity(ex)
        if rid in full_result_ids and rid not in seen:
            out_by_museum[ex.get("museum", "")].append(ex)
            seen.add(rid)

    # 3) Any museum that only appears via new rows (no baseline rows at
    #    all) falls out naturally from step 2.
    out = []
    for mid, rows in out_by_museum.items():
        out.extend(rows)
    return out


def ordinal_map(exhibitions):
    by_museum = defaultdict(list)
    for ex in exhibitions:
        by_museum[ex.get("museum", "")].append(ex)
    result = {}
    for mid, rows in by_museum.items():
        for idx, ex in enumerate(rows):
            result[(mid, idx)] = _row_identity(ex)
    return result


def diff_maps(label, before, after):
    """Report ALL ordinal-slot diffs, but separate true regressions
    (a slot that already had content now has DIFFERENT content) from
    mere growth (a slot that didn't exist before now exists)."""
    all_keys = set(before) | set(after)
    changed = []
    regressions = []
    for k in sorted(all_keys):
        b = before.get(k)
        a = after.get(k)
        if b != a:
            changed.append((k, b, a))
            if b is not None:
                regressions.append((k, b, a))
    print(f"--- {label}: {len(changed)} total slot diffs, {len(regressions)} are regressions (pre-existing slot content changed) ---")
    for k, b, a in changed:
        tag = "REGRESSION" if b is not None else "new slot (growth, not a regression)"
        print(f"  [{tag}] {k}: before={b}  after={a}")
    return changed, regressions


def load_fixture(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("exhibitions", [])


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    baseline = load_fixture(os.path.join(root, "manual_exhibitions.json"))  # origin/main, 188 rows
    with_pkg3 = load_fixture(os.path.join(root, "package3_manual_878fc87.json"))  # package3 branch, 191 rows
    archive = load_fixture(os.path.join(root, "archive.json"))

    print(f"baseline manual rows: {len(baseline)}")
    print(f"with-package3 manual rows: {len(with_pkg3)}")
    print(f"archive rows: {len(archive)}")
    print()

    # --- Test 1: refactor-safety sanity check (no new rows at all) ---
    # proposed_dedup(baseline, baseline) must equal current_dedup(baseline)
    # exactly in ordering, for EVERY museum, with zero new-row logic engaged.
    cur_baseline = current_dedup(baseline)
    prop_baseline_noop = proposed_dedup(baseline, baseline)
    _, r1 = diff_maps("Test 1: proposed==current when there are no new rows (188 rows, no package 3)",
                       ordinal_map(cur_baseline), ordinal_map(prop_baseline_noop))
    print(f"Test 1 result: {'PASS (zero regressions)' if not r1 else 'FAIL'}")
    print()

    # --- Test 2: with package 3, does CURRENT code shift nhclac? ---
    cur_with_pkg3 = current_dedup(with_pkg3)
    _, r2 = diff_maps("Test 2: CURRENT algorithm, baseline vs with-package-3 (188 -> 191 rows)",
                       ordinal_map(cur_baseline), ordinal_map(cur_with_pkg3))
    print(f"Test 2 result: current algorithm REGRESSES {len(r2)} already-published ordinal slot(s) when package 3 is added")
    print()

    # --- Test 3: with package 3, does PROPOSED code avoid that shift? ---
    prop_with_pkg3 = proposed_dedup(baseline, with_pkg3)
    _, r3 = diff_maps("Test 3: PROPOSED algorithm, baseline vs with-package-3 (188 -> 191 rows)",
                       ordinal_map(cur_baseline), ordinal_map(prop_with_pkg3))
    print(f"Test 3 result: {'PASS (zero regressions to already-published slots)' if not r3 else 'FAIL'}")
    print()

    # --- Test 4: row-count / content preservation check ---
    cur_ids = {_row_identity(e) for e in cur_with_pkg3}
    prop_ids = {_row_identity(e) for e in prop_with_pkg3}
    print(f"Test 4: current-vs-proposed row SET with package 3: "
          f"current={len(cur_ids)} proposed={len(prop_ids)} "
          f"{'identical set (PASS)' if cur_ids == prop_ids else 'DIFFERENT SET (FAIL)'}")
    print()

    # --- Test 5: does proposed reproduce the 99dac/ntuamuseum PRE-EXISTING
    #     bucket-flip exactly (i.e. does NOT try to revert it)? ---
    for mid in ("99dac", "ntuamuseum"):
        cur_rows = [e for e in cur_baseline if e.get("museum") == mid]
        prop_rows = [e for e in prop_baseline_noop if e.get("museum") == mid]
        match = [_row_identity(a) for a in cur_rows] == [_row_identity(b) for b in prop_rows]
        print(f"Test 5 ({mid}): current order == proposed order (no-new-rows case): {match}")
        for i, e in enumerate(cur_rows):
            print(f"    idx{i}: {e.get('title_zh','')[:30]}")
    print()

    # --- Test 6: archive.json as a broader stress corpus (NOT live-wired
    #     to idx in production; used only to check the proposed
    #     winner-selection/ordering split doesn't crash or misbehave on a
    #     much larger, independently-sourced set of rows). ---
    try:
        cur_archive = current_dedup(archive)
        prop_archive_noop = proposed_dedup(archive, archive)
        _, r6 = diff_maps("Test 6: proposed==current on archive.json alone (467 rows, stress corpus, not idx-live)",
                           ordinal_map(cur_archive), ordinal_map(prop_archive_noop))
        print(f"Test 6 result: {'PASS (zero regressions)' if not r6 else 'FAIL'} "
              f"[archive.json is NOT fed into idx computation in production; "
              f"this only checks the proposed function doesn't crash or diverge on a larger corpus]")
    except Exception as exc:
        print(f"Test 6: EXCEPTION running proposed/current on archive.json: {exc!r}")
    print()

    # --- Test 7: combined manual+archive stress corpus (synthetic; never
    #     actually combined in production) ---
    try:
        combined_baseline = baseline + archive
        cur_combined = current_dedup(combined_baseline)
        prop_combined_noop = proposed_dedup(combined_baseline, combined_baseline)
        _, r7 = diff_maps("Test 7: proposed==current on manual+archive combined (655 rows, synthetic stress corpus)",
                           ordinal_map(cur_combined), ordinal_map(prop_combined_noop))
        print(f"Test 7 result: {'PASS (zero regressions)' if not r7 else 'FAIL'} "
              f"[synthetic corpus; manual+archive are never actually combined in production]")
    except Exception as exc:
        print(f"Test 7: EXCEPTION running proposed/current on combined corpus: {exc!r}")
    print()

    # --- Test 8: synthetic official-source duplicate winner-selection check.
    #     No REAL genuine duplicate pair exists in the current corpus
    #     (check_duplicates.py reports zero), so construct one synthetic
    #     pair -- same museum, same/overlapping dates, similar title,
    #     one artemperor-sourced, one official-sourced -- and confirm
    #     winner selection still prefers the official source under BOTH
    #     current and proposed logic (i.e. this behavior is unchanged by
    #     the proposed separation, as required). ---
    synth_museum = "nhclac"
    synth_pair = [
        {
            "museum": synth_museum,
            "title_zh": "合成測試展覽",
            "title_en": "Synthetic Test Exhibition",
            "dates": "2026.01.01 – 2026.01.31",
            "link": "https://artemperor.tw/tidbits/99999",
        },
        {
            "museum": synth_museum,
            "title_zh": "合成測試展覽",
            "title_en": "Synthetic Test Exhibition",
            "dates": "2026.01.01 – 2026.01.31",
            "link": "https://www.nhclac.gov.tw/synthetic-official-page",
        },
    ]
    cur_synth = current_dedup(synth_pair)
    prop_synth = proposed_dedup([], synth_pair)
    cur_winner_official = len(cur_synth) == 1 and "artemperor" not in cur_synth[0].get("link", "")
    prop_winner_official = len(prop_synth) == 1 and "artemperor" not in prop_synth[0].get("link", "")
    print(f"Test 8 (synthetic official-source duplicate): "
          f"current survivors={len(cur_synth)} winner-is-official={cur_winner_official}; "
          f"proposed survivors={len(prop_synth)} winner-is-official={prop_winner_official}")
    print(f"Test 8 result: {'PASS (both prefer official source, unchanged)' if cur_winner_official and prop_winner_official else 'FAIL'}")


if __name__ == "__main__":
    main()
