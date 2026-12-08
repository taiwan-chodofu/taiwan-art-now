import contextlib
import io
import json
import os
import tempfile
import unittest

from scripts.validate_source_inventory_batches import (
    REAL_SCHEMA_KEYS,
    normalize_classification,
    report,
    run,
    validate_batch,
)

DEFAULT_FIELDS = {
    "museum": "moma",
    "title_zh": "測試展",
    "title_en": "Test Exhibition",
    "title_ja": "",
    "description": "",
    "description_en": "",
    "description_ja": "",
    "dates": "2026.01.01 – 2026.02.01",
    "link": "https://example.org/test",
    "location": "測試館",
    "added_at": None,
}


def _fully_filled_fields(added_at="2026-12-07T12:00:00+09:00"):
    """DEFAULT_FIELDS deliberately leaves several fields ("" for title_ja/
    description*) blank, since most existing tests don't care about
    content_ready. content_ready requires every field actually non-blank,
    so tests asserting it True need every key genuinely filled, not just
    DEFAULT_FIELDS with added_at swapped in."""
    fields = DEFAULT_FIELDS.copy()
    fields.update({
        "title_ja": "測試展（日本語）",
        "description": "説明",
        "description_en": "Description",
        "description_ja": "説明（日本語）",
        "added_at": added_at,
    })
    return fields


def _json_block(fields):
    # Mirrors the real files: a fenced ```json block``` inside the section body.
    return "```json\n" + json.dumps(fields, ensure_ascii=False, indent=2) + "\n```\n"


def build_batch_text(
    idx=1,
    table_museum="moma",
    table_title_zh="測試展",
    table_dates="2026.01.01 – 2026.02.01",
    table_classification="accepted-but-incomplete",
    json_fields=None,
    classification_note="accepted-but-incomplete",
    include_table_row=True,
    include_section=True,
    section_museum_header="moma",
    extra_rows=None,
):
    """Build a minimal one-record (plus optional extra rows) batch markdown
    text, structurally the same as the real normalized-batch files."""
    lines = ["# Test batch", "", "## Scope", "", "| # | museum | title_zh | dates | source | classification |", "|---|---|---|---|---|---|"]
    if include_table_row:
        lines.append(f"| {idx} | {table_museum} | {table_title_zh} | {table_dates} | test | **{table_classification}** |")
    if extra_rows:
        lines.extend(extra_rows)
    lines.append("")
    lines.append("## Normalized records")
    lines.append("")

    if include_section:
        if json_fields is not None:
            fields = json_fields
        else:
            fields = DEFAULT_FIELDS.copy()
            fields["museum"] = table_museum
            fields["title_zh"] = table_title_zh
            fields["dates"] = table_dates
        lines.append(f"### {idx}. {section_museum_header} — {table_title_zh}")
        lines.append("")
        lines.append(_json_block(fields))
        lines.append(f"- Classification: **{classification_note}**")
        lines.append("")

    return "\n".join(lines)


class NormalizeClassificationTests(unittest.TestCase):
    def test_pulls_bolded_word(self):
        self.assertEqual(normalize_classification("**flagged** (corrected from accepted)"), "flagged")

    def test_falls_back_to_raw_text(self):
        self.assertEqual(normalize_classification("accepted-but-incomplete"), "accepted-but-incomplete")


class ValidateBatchTests(unittest.TestCase):
    def test_clean_record_has_no_issues(self):
        text = build_batch_text()
        issues, info = validate_batch("fixture.md", text)
        self.assertEqual(issues, [])
        self.assertEqual(info[1]["classification"], "accepted-but-incomplete")
        self.assertFalse(info[1]["fallback"])

    def test_missing_dates_key_is_flagged(self):
        fields = DEFAULT_FIELDS.copy()
        del fields["dates"]
        text = build_batch_text(table_dates="2026.01.01 – 2026.02.01", json_fields=fields)
        issues, _ = validate_batch("fixture.md", text)
        self.assertTrue(any("MISSING KEY" in i and "'dates'" in i for i in issues), issues)

    def test_date_mismatch_is_flagged_even_when_both_nonblank(self):
        fields = DEFAULT_FIELDS.copy()
        fields["dates"] = "2026.03.01 – 2026.04.01"  # does not match table's 2026.01.01-02.01
        text = build_batch_text(json_fields=fields)
        issues, _ = validate_batch("fixture.md", text)
        self.assertTrue(any("DATE MISMATCH" in i for i in issues), issues)

    def test_museum_mismatch_is_flagged(self):
        fields = DEFAULT_FIELDS.copy()
        fields["museum"] = "wrongmuseum"
        text = build_batch_text(table_museum="moma", json_fields=fields)
        issues, _ = validate_batch("fixture.md", text)
        self.assertTrue(any("MUSEUM MISMATCH" in i for i in issues), issues)

    def test_extra_key_is_flagged(self):
        fields = DEFAULT_FIELDS.copy()
        fields["artists"] = ["Someone"]
        text = build_batch_text(json_fields=fields)
        issues, _ = validate_batch("fixture.md", text)
        self.assertTrue(any("EXTRA KEY" in i and "artists" in i for i in issues), issues)

    def test_non_string_field_is_flagged(self):
        fields = DEFAULT_FIELDS.copy()
        fields["title_en"] = ["not", "a", "string"]
        text = build_batch_text(json_fields=fields)
        issues, _ = validate_batch("fixture.md", text)
        self.assertTrue(any("TYPE ERROR" in i and "title_en" in i for i in issues), issues)

    def test_added_at_null_is_not_flagged_as_type_error(self):
        # added_at: null is intentional (publication-timestamp placeholder); must
        # never be reported as a type/blank violation by itself.
        text = build_batch_text()  # DEFAULT_FIELDS already has added_at=None
        issues, _ = validate_batch("fixture.md", text)
        self.assertFalse(any("added_at" in i for i in issues), issues)

    def test_blank_required_field_is_flagged(self):
        fields = DEFAULT_FIELDS.copy()
        fields["title_zh"] = ""
        text = build_batch_text(table_title_zh="", json_fields=fields)
        issues, _ = validate_batch("fixture.md", text)
        self.assertTrue(any("REQUIRED FIELD BLANK" in i and "title_zh" in i for i in issues), issues)

    def test_table_row_without_json_section_is_flagged(self):
        text = build_batch_text(include_section=False)
        issues, _ = validate_batch("fixture.md", text)
        self.assertTrue(any("RECORD MISSING" in i for i in issues), issues)

    def test_json_section_without_table_row_is_flagged(self):
        text = build_batch_text(include_table_row=False)
        issues, _ = validate_batch("fixture.md", text)
        self.assertTrue(any("TABLE ROW MISSING" in i for i in issues), issues)

    def test_classification_mismatch_between_table_and_record_note_is_flagged(self):
        text = build_batch_text(
            table_classification="accepted-but-incomplete",
            classification_note="rejected",
        )
        issues, _ = validate_batch("fixture.md", text)
        self.assertTrue(any("CLASSIFICATION MISMATCH" in i for i in issues), issues)

    def test_rejected_record_is_excluded_from_accepted_set(self):
        text = build_batch_text(
            table_classification="rejected",
            classification_note="rejected",
        )
        issues, info = validate_batch("fixture.md", text)
        self.assertEqual(issues, [])
        self.assertEqual(info[1]["classification"], "rejected")
        # a rejected record is still reported (for visibility) but a caller
        # computing "accepted" stats must filter it out by classification.
        accepted = {i: r for i, r in info.items() if r["classification"] not in ("rejected", "flagged")}
        self.assertEqual(accepted, {})

    def test_fallback_marker_detected_from_prose(self):
        text = build_batch_text()
        text = text.replace(
            "- Classification: **accepted-but-incomplete**",
            "- `link`: **fallback** — venue homepage.\n- Classification: **accepted-but-incomplete**",
        )
        issues, info = validate_batch("fixture.md", text)
        self.assertEqual(issues, [])
        self.assertTrue(info[1]["fallback"])

    def test_museum_with_multiple_candidates_disambiguated_by_index(self):
        # Regression for the real bug: huashan has 3 candidates. museum-only
        # matching cannot tell them apart; index-based matching must.
        rows = [
            "| 2 | huashan | 第二展 | 2026.02.01 – 2026.03.01 | test | **accepted-but-incomplete** |",
        ]
        text = build_batch_text(
            idx=1,
            table_museum="huashan",
            table_title_zh="第一展",
            table_dates="2026.01.01 – 2026.02.01",
            extra_rows=rows,
        )
        fields2 = DEFAULT_FIELDS.copy()
        fields2.update({"museum": "huashan", "title_zh": "第二展", "dates": "2026.02.01 – 2026.03.01"})
        text += "\n" + f"### 2. huashan — 第二展\n\n{_json_block(fields2)}\n- Classification: **accepted-but-incomplete**\n"
        issues, info = validate_batch("fixture.md", text)
        self.assertEqual(issues, [])
        self.assertEqual(info[1]["title_zh"], "第一展")
        self.assertEqual(info[2]["title_zh"], "第二展")


class ValidatorHardeningTests(unittest.TestCase):
    """Regression tests for the three gaps flagged in independent review
    (2026-12-07): duplicate indices silently overwriting, whitespace-only
    required fields passing, and unknown/missing classifications counting
    as accepted. No production data (manual_exhibitions.json/archive.json)
    is read or written by these tests."""

    def test_duplicate_table_index_is_flagged(self):
        rows = [
            "| 1 | otherm | 其他展 | 2026.03.01 – 2026.04.01 | test | **accepted-but-incomplete** |",
        ]
        text = build_batch_text(idx=1, extra_rows=rows)
        issues, _ = validate_batch("fixture.md", text)
        self.assertTrue(any("DUPLICATE TABLE INDEX" in i and "#1" in i for i in issues), issues)

    def test_duplicate_section_index_is_flagged(self):
        text = build_batch_text(idx=1)
        fields2 = DEFAULT_FIELDS.copy()
        fields2.update({"museum": "otherm", "title_zh": "其他展"})
        text += "\n" + f"### 1. otherm — 其他展\n\n{_json_block(fields2)}\n- Classification: **accepted-but-incomplete**\n"
        issues, _ = validate_batch("fixture.md", text)
        self.assertTrue(any("DUPLICATE SECTION INDEX" in i and "#1" in i for i in issues), issues)

    def test_whitespace_only_required_field_is_flagged(self):
        fields = DEFAULT_FIELDS.copy()
        fields["title_zh"] = "   "
        text = build_batch_text(json_fields=fields)
        issues, _ = validate_batch("fixture.md", text)
        self.assertTrue(any("REQUIRED FIELD BLANK" in i and "title_zh" in i for i in issues), issues)

    def test_unknown_classification_is_flagged_and_excluded_from_accepted(self):
        # added_at is set (non-null) here specifically so the content_ready
        # assertion below is meaningful -- with added_at left null (as in
        # DEFAULT_FIELDS), content_ready is False for every record regardless
        # of classification, making this assertion vacuous (independent
        # review finding, 2026-12-07).
        fields = DEFAULT_FIELDS.copy()
        fields["added_at"] = "2026-12-07T12:00:00+09:00"
        text = build_batch_text(table_classification="pending", classification_note="pending", json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        self.assertTrue(any("UNKNOWN CLASSIFICATION" in i and "'pending'" in i for i in issues), issues)
        self.assertFalse(info[1]["eligible"])
        # Confirm the record is NOT silently treated as part of the accepted set:
        # content_ready must be False even though every field is otherwise filled in
        # and added_at is set, because classification is unknown.
        self.assertFalse(info[1]["content_ready"])

    def test_missing_classification_is_flagged_and_excluded_from_accepted(self):
        fields = DEFAULT_FIELDS.copy()
        fields["added_at"] = "2026-12-07T12:00:00+09:00"
        text = build_batch_text(
            table_classification="accepted-but-incomplete",
            classification_note="accepted-but-incomplete",
            json_fields=fields,
        )
        # Blank out the table cell's bolded classification (so it normalizes to
        # "", not just a different known value) and drop the record's own
        # "- Classification: **...**" note line entirely, so neither source
        # yields a classification at all.
        text = text.replace("**accepted-but-incomplete**", "")
        text = "\n".join(
            line for line in text.splitlines() if not line.strip().startswith("- Classification:")
        )
        issues, info = validate_batch("fixture.md", text)
        self.assertTrue(any("MISSING CLASSIFICATION" in i for i in issues), issues)
        self.assertFalse(info[1]["eligible"])
        self.assertFalse(info[1]["content_ready"])

    def test_known_classification_still_counts_as_accepted(self):
        # Non-regression: the default "accepted-but-incomplete" path used by
        # every real record today must still work exactly as before.
        text = build_batch_text()
        issues, info = validate_batch("fixture.md", text)
        self.assertFalse(any("UNKNOWN CLASSIFICATION" in i or "MISSING CLASSIFICATION" in i for i in issues), issues)
        self.assertEqual(info[1]["classification"], "accepted-but-incomplete")


class ValidatorHardeningRound2Tests(unittest.TestCase):
    """Regression tests for the three gaps flagged in independent review
    round 2 (2026-12-07, issuecomment-7480352558): crashes on truthy
    non-string required/hashed fields, report() not actually excluding
    unknown/missing/mismatched/duplicate records from its printed
    eligible-stats despite claiming to, and content_ready going True for
    rows that are not actually valid. No production data
    (manual_exhibitions.json/archive.json) is read or written by these
    tests."""

    def test_content_ready_true_for_fully_valid_record_with_added_at_set(self):
        # Positive control: with DEFAULT_FIELDS' added_at left null, this
        # could never be asserted True by any test, since content_ready
        # always requires added_at is not None.
        fields = _fully_filled_fields()
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        self.assertEqual(issues, [])
        self.assertTrue(info[1]["eligible"])
        self.assertTrue(info[1]["content_ready"])

    def test_malformed_museum_type_does_not_crash_and_is_excluded(self):
        # Old code: `(obj.get(k) or "").strip()` on a truthy non-string value
        # (a list, here) raised AttributeError instead of reporting an issue.
        fields = DEFAULT_FIELDS.copy()
        fields["museum"] = ["not", "a", "string"]
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)  # must not raise
        self.assertTrue(any("TYPE ERROR" in i and "museum" in i for i in issues), issues)
        self.assertFalse(info[1]["eligible"])
        self.assertFalse(info[1]["content_ready"])
        # museum_json was unusable (wrong type), so info[1]["museum"] must
        # fall back to the table's own string cell, not the list itself --
        # otherwise run()'s cross-batch dedup would try to hash a list.
        self.assertEqual(info[1]["museum"], "moma")

    def test_malformed_dates_type_does_not_crash_required_field_check(self):
        # Old code: REQUIRED_NONBLANK_KEYS includes "dates"; a non-string
        # truthy value here hit the exact same .strip() crash site.
        fields = DEFAULT_FIELDS.copy()
        fields["dates"] = 20260101
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)  # must not raise
        self.assertTrue(any("TYPE ERROR" in i and "dates" in i for i in issues), issues)
        self.assertTrue(any("REQUIRED FIELD BLANK" in i and "dates" in i for i in issues), issues)
        self.assertFalse(info[1]["eligible"])

    def test_malformed_title_zh_type_does_not_crash_cross_batch_dedup(self):
        # Old code: run()'s `seen_pairs.setdefault((rec["museum"],
        # rec["title_zh"]), [])` raised TypeError: unhashable type when
        # title_zh's JSON value was a list/dict, since museum_json/title_zh
        # were stored in info as-is, unchecked.
        with tempfile.TemporaryDirectory() as tmp:
            fields = DEFAULT_FIELDS.copy()
            fields["title_zh"] = {"not": "a string"}
            text = build_batch_text(json_fields=fields)
            rel = "batch1.md"
            with open(os.path.join(tmp, rel), "w", encoding="utf-8") as f:
                f.write(text)
            issues, per_file_info = run(tmp, batch_files=[rel])  # must not raise
            self.assertTrue(any("TYPE ERROR" in i and "title_zh" in i for i in issues), issues)
            self.assertFalse(per_file_info[rel][1]["eligible"])

    def test_content_ready_false_for_type_error_even_when_otherwise_complete(self):
        # Regression: a field with a non-string truthy value (e.g. a list)
        # must not let content_ready become True just because every field is
        # non-empty by plain Python truthiness -- each field's type matters,
        # not just its truthiness.
        fields = {k: "x" for k in REAL_SCHEMA_KEYS if k != "added_at"}
        fields.update({
            "museum": "moma",
            "title_zh": "測試展",
            "dates": "2026.01.01 – 2026.02.01",
            "link": "https://example.org/test",
            "location": "測試館",
            "added_at": "2026-12-07T12:00:00+09:00",
            "title_en": ["Not", "a", "string"],  # truthy, but wrong type
        })
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        self.assertTrue(any("TYPE ERROR" in i and "title_en" in i for i in issues), issues)
        self.assertFalse(info[1]["eligible"])
        self.assertFalse(info[1]["content_ready"])

    def test_content_ready_false_for_whitespace_only_required_field_with_added_at_set(self):
        # Regression: a whitespace-only required field is truthy by plain
        # Python truthiness ("   " is a non-empty string), so the old
        # content_ready's `all(obj.get(k) for k in ...)` check would not by
        # itself catch it -- only the dedicated REQUIRED FIELD BLANK check
        # (via .strip()) does, and content_ready must actually depend on
        # that check's result, not bypass it.
        fields = DEFAULT_FIELDS.copy()
        fields["added_at"] = "2026-12-07T12:00:00+09:00"
        fields["location"] = "   "
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        self.assertTrue(any("REQUIRED FIELD BLANK" in i and "location" in i for i in issues), issues)
        self.assertFalse(info[1]["eligible"])
        self.assertFalse(info[1]["content_ready"])

    def test_classification_mismatch_excluded_from_eligible(self):
        # Old code: a CLASSIFICATION MISMATCH was reported as an issue, but
        # `classification` (used by report()'s old
        # `classification not in DISPOSED_OUT` filter) still resolved to
        # record_class ("rejected" here) -- DISPOSED_OUT does contain
        # "rejected", so this *specific* case happened to still be excluded
        # by luck. A mismatch where neither side's value is itself
        # "rejected"/"flagged" would not have been, which is exactly what
        # the explicit `eligible` flag now closes regardless of which side's
        # value classification happens to end up holding.
        fields = DEFAULT_FIELDS.copy()
        fields["added_at"] = "2026-12-07T12:00:00+09:00"
        text = build_batch_text(
            table_classification="accepted-but-incomplete",
            classification_note="flagged",
            json_fields=fields,
        )
        issues, info = validate_batch("fixture.md", text)
        self.assertTrue(any("CLASSIFICATION MISMATCH" in i for i in issues), issues)
        self.assertFalse(info[1]["eligible"])
        self.assertFalse(info[1]["content_ready"])

    def test_duplicate_index_excluded_from_eligible(self):
        # Old code: a duplicate table/section index was reported as an issue,
        # but the surviving (last-written) dict entry's classification could
        # still be a perfectly ordinary "accepted-but-incomplete" -- nothing
        # stopped it from being silently counted as accepted despite coming
        # from an ambiguous, overwritten source.
        rows = [
            "| 1 | otherm | 其他展 | 2026.03.01 – 2026.04.01 | test | **accepted-but-incomplete** |",
        ]
        fields = DEFAULT_FIELDS.copy()
        fields["added_at"] = "2026-12-07T12:00:00+09:00"
        text = build_batch_text(idx=1, extra_rows=rows, json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        self.assertTrue(any("DUPLICATE TABLE INDEX" in i and "#1" in i for i in issues), issues)
        self.assertFalse(info[1]["eligible"])
        self.assertFalse(info[1]["content_ready"])

    def test_report_eligible_count_actually_excludes_unknown_classification(self):
        # The core bug: report() printed "excluded from accepted-set stats"
        # in the issue message but its own accepted-count computation
        # (`classification not in DISPOSED_OUT`) did not actually exclude an
        # unknown classification, since "pending" is not in DISPOSED_OUT
        # either. Assert on the real printed count, not just an internal
        # flag, so this can't silently regress again.
        fields = DEFAULT_FIELDS.copy()
        fields["added_at"] = "2026-12-07T12:00:00+09:00"
        text = build_batch_text(table_classification="pending", classification_note="pending", json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            report(issues, {"fixture.md": info})
        output = buf.getvalue()
        self.assertIn("computed over 0 eligible records", output)
        self.assertIn("publication-ready (content_ready, accepted only): 0/0", output)

    def test_report_eligible_count_actually_excludes_duplicate_index(self):
        rows = [
            "| 1 | otherm | 其他展 | 2026.03.01 – 2026.04.01 | test | **accepted-but-incomplete** |",
        ]
        fields = DEFAULT_FIELDS.copy()
        fields["added_at"] = "2026-12-07T12:00:00+09:00"
        text = build_batch_text(idx=1, extra_rows=rows, json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            report(issues, {"fixture.md": info})
        output = buf.getvalue()
        self.assertIn("computed over 0 eligible records", output)

    def test_report_eligible_count_includes_one_genuinely_valid_record(self):
        # Non-regression: a real, fully-valid, uniquely-indexed, known-
        # classification record must still show up in the eligible count --
        # the new exclusions above must not over-exclude.
        fields = _fully_filled_fields()
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        self.assertEqual(issues, [])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            report(issues, {"fixture.md": info})
        output = buf.getvalue()
        self.assertIn("computed over 1 eligible records", output)
        self.assertIn("publication-ready (content_ready, accepted only): 1/1", output)


class ValidatorHardeningRound3Tests(unittest.TestCase):
    """Regression tests for the four remaining eligibility gaps named in the
    owner's final bounded review-only hardening request (2026-12-07,
    issuecomment-7484727988): museum/date mismatch, missing/extra keys, and
    invalid non-null added_at were reported as issues but did not exclude a
    record from `eligible`; a whitespace-only *optional* field (title_ja/
    description*) did not stop `content_ready` from going True. No
    production data (manual_exhibitions.json/archive.json) is read or
    written by these tests."""

    def test_museum_mismatch_excluded_from_eligible(self):
        fields = DEFAULT_FIELDS.copy()
        fields["added_at"] = "2026-12-07T12:00:00+09:00"
        fields["museum"] = "wrongmuseum"
        text = build_batch_text(table_museum="moma", json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        self.assertTrue(any("MUSEUM MISMATCH" in i for i in issues), issues)
        self.assertFalse(info[1]["eligible"])
        self.assertFalse(info[1]["content_ready"])

    def test_date_mismatch_excluded_from_eligible(self):
        fields = DEFAULT_FIELDS.copy()
        fields["added_at"] = "2026-12-07T12:00:00+09:00"
        fields["dates"] = "2026.03.01 – 2026.04.01"  # does not match table's dates
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        self.assertTrue(any("DATE MISMATCH" in i for i in issues), issues)
        self.assertFalse(info[1]["eligible"])
        self.assertFalse(info[1]["content_ready"])

    def test_missing_key_excluded_from_eligible(self):
        # title_ja is optional (not in REQUIRED_NONBLANK_KEYS), so the old
        # code's eligible flag was untouched by a missing optional key even
        # though the schema requires exactly the real 11-field set (item 2).
        fields = DEFAULT_FIELDS.copy()
        fields["added_at"] = "2026-12-07T12:00:00+09:00"
        del fields["title_ja"]
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        self.assertTrue(any("MISSING KEY" in i and "title_ja" in i for i in issues), issues)
        self.assertFalse(info[1]["eligible"])
        self.assertFalse(info[1]["content_ready"])

    def test_extra_key_excluded_from_eligible(self):
        fields = DEFAULT_FIELDS.copy()
        fields["added_at"] = "2026-12-07T12:00:00+09:00"
        fields["artists"] = ["Someone"]
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        self.assertTrue(any("EXTRA KEY" in i and "artists" in i for i in issues), issues)
        self.assertFalse(info[1]["eligible"])
        self.assertFalse(info[1]["content_ready"])

    def test_invalid_non_null_added_at_wrong_type_excluded_from_eligible(self):
        fields = _fully_filled_fields()
        fields["added_at"] = 20261207  # not a string at all
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        self.assertTrue(any("INVALID ADDED_AT" in i for i in issues), issues)
        self.assertFalse(info[1]["eligible"])
        self.assertFalse(info[1]["content_ready"])

    def test_invalid_non_null_added_at_wrong_shape_excluded_from_eligible(self):
        fields = _fully_filled_fields()
        fields["added_at"] = "2026-12-07"  # a string, but not the real timestamp shape
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        self.assertTrue(any("INVALID ADDED_AT" in i for i in issues), issues)
        self.assertFalse(info[1]["eligible"])
        self.assertFalse(info[1]["content_ready"])

    def test_valid_non_null_added_at_is_not_flagged(self):
        # Non-regression: the real, correctly-shaped added_at values used
        # throughout this project must not be flagged by the new check.
        fields = _fully_filled_fields(added_at="2026-12-07T21:50:00+09:00")
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        self.assertFalse(any("INVALID ADDED_AT" in i for i in issues), issues)
        self.assertTrue(info[1]["eligible"])
        self.assertTrue(info[1]["content_ready"])

    def test_whitespace_only_optional_field_blocks_content_ready(self):
        # Regression: title_ja (optional, not in REQUIRED_NONBLANK_KEYS) is
        # not checked by the REQUIRED FIELD BLANK path at all, so the old
        # content_ready's plain-truthiness check (`obj.get(k)`) saw "   " as
        # non-empty and could go True despite the field being logically blank.
        fields = _fully_filled_fields()
        fields["title_ja"] = "   "
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        # Not a required field, so this is not itself a REQUIRED FIELD BLANK/
        # eligibility issue -- only content_ready, which demands every field
        # genuinely filled, must reflect it.
        self.assertTrue(info[1]["eligible"])
        self.assertFalse(info[1]["content_ready"])

    def test_report_eligible_count_excludes_museum_mismatch(self):
        fields = DEFAULT_FIELDS.copy()
        fields["added_at"] = "2026-12-07T12:00:00+09:00"
        fields["museum"] = "wrongmuseum"
        text = build_batch_text(table_museum="moma", json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            report(issues, {"fixture.md": info})
        output = buf.getvalue()
        self.assertIn("computed over 0 eligible records", output)

    def test_report_eligible_count_excludes_invalid_added_at(self):
        fields = _fully_filled_fields()
        fields["added_at"] = "not-a-timestamp"
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            report(issues, {"fixture.md": info})
        output = buf.getvalue()
        self.assertIn("computed over 0 eligible records", output)

    def test_report_still_includes_genuinely_valid_record_after_round3_fixes(self):
        # Non-regression: none of the four new checks must over-exclude a
        # real, fully-valid record.
        fields = _fully_filled_fields()
        text = build_batch_text(json_fields=fields)
        issues, info = validate_batch("fixture.md", text)
        self.assertEqual(issues, [])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            report(issues, {"fixture.md": info})
        output = buf.getvalue()
        self.assertIn("computed over 1 eligible records", output)
        self.assertIn("publication-ready (content_ready, accepted only): 1/1", output)


class RunCrossBatchTests(unittest.TestCase):
    def test_cross_batch_duplicate_is_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            rel1 = "batch1.md"
            rel2 = "batch2.md"
            with open(os.path.join(tmp, rel1), "w", encoding="utf-8") as f:
                f.write(build_batch_text())
            with open(os.path.join(tmp, rel2), "w", encoding="utf-8") as f:
                f.write(build_batch_text())  # same museum/title_zh as batch1
            issues, _ = run(tmp, batch_files=[rel1, rel2])
            self.assertTrue(any("CROSS-BATCH DUPLICATE" in i for i in issues), issues)

    def test_no_false_positive_duplicate_for_distinct_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            rel1 = "batch1.md"
            rel2 = "batch2.md"
            with open(os.path.join(tmp, rel1), "w", encoding="utf-8") as f:
                f.write(build_batch_text(table_title_zh="展覽A"))
            with open(os.path.join(tmp, rel2), "w", encoding="utf-8") as f:
                f.write(build_batch_text(table_title_zh="展覽B"))
            issues, _ = run(tmp, batch_files=[rel1, rel2])
            self.assertEqual(issues, [])


if __name__ == "__main__":
    unittest.main()
