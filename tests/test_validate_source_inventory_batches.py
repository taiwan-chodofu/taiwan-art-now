import json
import os
import tempfile
import unittest

from scripts.validate_source_inventory_batches import (
    normalize_classification,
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
        text = build_batch_text(table_classification="pending", classification_note="pending")
        issues, info = validate_batch("fixture.md", text)
        self.assertTrue(any("UNKNOWN CLASSIFICATION" in i and "'pending'" in i for i in issues), issues)
        accepted = {i: r for i, r in info.items() if r["classification"] not in ("rejected", "flagged") and i in info}
        # Confirm the record is NOT silently treated as part of the accepted set:
        # content_ready must be False even though every field is otherwise filled in,
        # because classification is unknown.
        self.assertFalse(info[1]["content_ready"])

    def test_missing_classification_is_flagged_and_excluded_from_accepted(self):
        text = build_batch_text(table_classification="accepted-but-incomplete", classification_note="accepted-but-incomplete")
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
        self.assertFalse(info[1]["content_ready"])

    def test_known_classification_still_counts_as_accepted(self):
        # Non-regression: the default "accepted-but-incomplete" path used by
        # every real record today must still work exactly as before.
        text = build_batch_text()
        issues, info = validate_batch("fixture.md", text)
        self.assertFalse(any("UNKNOWN CLASSIFICATION" in i or "MISSING CLASSIFICATION" in i for i in issues), issues)
        self.assertEqual(info[1]["classification"], "accepted-but-incomplete")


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
