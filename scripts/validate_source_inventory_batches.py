"""#153/#154 source-inventory candidate batch validator.

Review-only check for docs/discovery/source-sample-evidence-153-normalized-batch{1,2}.md.
Does NOT read or write manual_exhibitions.json/archive.json/museums_master.json.

Checks, each reproducible from the markdown files alone, matching each scope-table
row to its JSON section **by candidate index (the table's own `#` column), not by
museum alone** (several venues — huashan, xinyingculture, ntcart, tcma — have more
than one candidate, so museum alone cannot disambiguate):

  1. record/table reconciliation — every table row has a matching JSON section and
     vice versa, by index; a index present on only one side is an issue.
  2. exact-key set   — every JSON block has exactly the real 11-field schema
     (museum, title_zh, title_en, title_ja, description, description_en,
     description_ja, dates, link, location, added_at), no more, no fewer; a
     missing or extra key **excludes the record from eligible-set stats**
     (item 12), not just a reported issue, since a schema violation means the
     record cannot be trusted as a faithful representation either way.
  3. field types / required-nonblank — every field value is a string (added_at is
     the sole exception: null is intentional, see below); museum/title_zh/dates/
     link/location must be non-blank for every record regardless of disposition.
  4. dates match      — the table's own `dates` cell for a row must equal the
     JSON block's `dates` value for the same index (this is what would have
     caught the `liang` bug directly: a non-empty-but-wrong value, not just an
     absent key); a mismatch **excludes the record from eligible-set stats**
     (item 12), since which of the two conflicting values is authoritative
     cannot be determined automatically.
  5. museum match     — the table's `museum` cell must equal the JSON block's
     `museum` value for the same index; a mismatch **excludes the record from
     eligible-set stats** (item 12), for the same reason as item 4.
  6. classification match — the table's own classification cell and the record's
     own "- Classification: **X**" note must agree, for the same index.
  7. completeness / fallback / content-ready, reported per disposition — field
     emptiness and fallback-link counts are reported only over **eligible**
     records (see item 12); rejected/flagged/unknown/missing-classification/
     mismatched-classification/duplicate-index records are excluded from any
     publication-ready or accepted-set aggregate (they are reported separately,
     as counts only). `content_ready` = an eligible record with every
     non-added_at field (required *and* optional) a genuinely non-blank
     string by `.strip()`, not just Python truthiness — a whitespace-only
     optional field (e.g. `title_ja: "   "`) is truthy but not actually
     filled in, so it must not let `content_ready` go True (independent
     review finding, 2026-12-07) — plus a non-null `added_at` (see item 13).
     Currently expected to be 0 for all records, since none has been through
     manual copy-in yet.
  8. cross-batch uniqueness — no (museum, title_zh) pair appears in both batch
     files (would indicate the same candidate normalized twice).
  9. duplicate index — a `#` value repeated in the scope table, or a `### N.`
     header repeated in the JSON sections, is flagged rather than silently
     overwriting the earlier occurrence (dict-keyed-by-index would otherwise
     drop it with no trace), **and excluded from eligible-set stats** (item 12)
     since it is unclear which occurrence a reader meant.
 10. whitespace-only required fields — a REQUIRED_NONBLANK_KEYS value that is
     present but only whitespace (e.g. `"   "`) is treated as blank, not as a
     passing non-empty string. A present-but-non-string value (e.g. a list) is
     also treated as blank rather than raising on a `.strip()` call that
     assumes a string (independent review finding, 2026-12-07) — see item 12.
 11. classification known-set — a classification that cannot be determined at
     all, or that normalizes to something outside KNOWN_CLASSIFICATIONS (the
     set of values actually seen in the batch files), is flagged and excluded
     from eligible-set stats (item 12) rather than silently counted as accepted.
 12. explicit eligibility flag — every record carries one `eligible` boolean,
     computed once and used consistently by both `report()`'s accepted-stats
     filter and `content_ready` (independent review finding, 2026-12-07: the
     two had drifted apart -- report() filtered only by
     `classification not in DISPOSED_OUT`, so an unknown/missing/mismatched
     classification or a duplicate-index record was still silently counted
     as "accepted" in the printed stats, contradicting the very issue message
     raised for it). `eligible` is False for: rejected/flagged, missing
     classification, unknown classification, a table/record classification
     mismatch, a duplicate table or section index, any field with a type
     error, any blank required field, a museum or dates mismatch between
     table and record (items 4/5), a missing or extra JSON key (item 2), or
     an invalid non-null `added_at` (item 13). museum/title_zh are also
     always resolved to a plain string before being used as a dict key (a
     non-string JSON value there previously raised `TypeError: unhashable
     type` in the cross-batch dedup step instead of being reported as an
     issue).
 13. added_at validity — a non-null `added_at` must be a string matching the
     real publication-timestamp shape (`YYYY-MM-DDTHH:MM:SS+HH:MM`, e.g.
     `2026-12-07T21:50:00+09:00`); any other non-null value (wrong type, or a
     string in the wrong shape) is flagged and **excludes the record from
     eligible-set stats** (item 12) rather than being silently accepted as a
     real timestamp. `added_at: null` itself is still never flagged (see
     below) — this check only applies once it is non-null.

`added_at: null` is never flagged as a type/blank violation — per every batch's
own standing "Not done, by design" note, it is a publication-timestamp
placeholder intentionally held null until actual manual copy-in, not a defect.

Exit code: 1 if any correctness issue above was found, 0 otherwise. The
per-disposition counts (classification breakdown, fallback counts, content-ready
counts) are informational and never affect the exit code by themselves.

Run: py scripts/validate_source_inventory_batches.py
"""
import json
import os
import re
import sys

REAL_SCHEMA_KEYS = {
    "museum", "title_zh", "title_en", "title_ja", "description",
    "description_en", "description_ja", "dates", "link", "location",
    "added_at",
}

REQUIRED_NONBLANK_KEYS = {"museum", "title_zh", "dates", "link", "location"}

DISPOSED_OUT = {"rejected", "flagged"}

# Every classification value actually used across both batch files as of this
# writing (verified by direct extraction, not guessed). A classification that
# normalizes to anything outside this set -- or that could not be determined at
# all -- is excluded from accepted-set stats and flagged as an issue, rather
# than silently defaulting into the "accepted" bucket.
KNOWN_CLASSIFICATIONS = {"accepted-but-incomplete", "flagged", "rejected"}

BATCH_FILES = [
    "docs/discovery/source-sample-evidence-153-normalized-batch1.md",
    "docs/discovery/source-sample-evidence-153-normalized-batch2.md",
]

SECTION_HEADER_RE = re.compile(r"^(\d+)\.\s+(\S+)\s+—")
CLASSIFICATION_RE = re.compile(r"Classification:\s*\*\*([^*]+)\*\*")
BOLD_WORD_RE = re.compile(r"\*\*([a-zA-Z][a-zA-Z-]*)\*\*")

# Matches every real added_at value seen across both batch files, e.g.
# "2026-12-07T21:50:00+09:00". A non-null added_at that doesn't match this
# (wrong type, or a string that isn't this exact shape) cannot be trusted as
# a real publication timestamp.
ADDED_AT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$")


def normalize_classification(raw):
    """Pull the first bolded word out of a table classification cell, e.g.
    '**flagged** (corrected from accepted-but-incomplete...)' -> 'flagged'.
    Falls back to the raw text, lowercased, if nothing is bolded."""
    m = BOLD_WORD_RE.search(raw)
    if m:
        return m.group(1).strip().lower()
    return raw.strip().lower()


def extract_table_rows(text):
    """Return (rows, dup_issues, dup_indices). rows is {index: {museum,
    title_zh, dates, source, classification_raw}}. A duplicate `#` index in
    the scope table (e.g. a copy-paste typo) would otherwise silently
    overwrite the earlier row with no record it ever existed; dup_issues
    reports each case instead, and dup_indices (the set of affected indices)
    lets callers exclude that index from eligible-stats, since which
    occurrence is "the real one" cannot be determined automatically."""
    rows = {}
    dup_issues = []
    dup_indices = set()
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 6 or not cells[0].isdigit():
            continue
        idx = int(cells[0])
        if idx in rows:
            dup_issues.append(
                f"[DUPLICATE TABLE INDEX] #{idx}: appears more than once in the scope "
                f"table; only the last occurrence ({cells[1]!r}) was checked, earlier "
                f"occurrence(s) silently dropped"
            )
            dup_indices.add(idx)
        rows[idx] = {
            "museum": cells[1],
            "title_zh": cells[2],
            "dates": cells[3],
            "source": cells[4],
            "classification_raw": cells[5],
        }
    return rows, dup_issues, dup_indices


def extract_sections(text):
    """Return (sections, dup_issues, dup_indices). sections is {index:
    {museum_header, obj, parse_error, classification, body}}. A duplicate
    `### N. museum --` header (e.g. a copy-paste typo) would otherwise
    silently overwrite the earlier section with no record it ever existed;
    dup_issues reports each case instead, and dup_indices (the set of
    affected indices) lets callers exclude that index from eligible-stats."""
    sections = {}
    dup_issues = []
    dup_indices = set()
    parts = re.split(r"^### ", text, flags=re.M)[1:]
    for part in parts:
        header_line, _, body = part.partition("\n")
        hm = SECTION_HEADER_RE.match(header_line.strip())
        if not hm:
            continue
        idx = int(hm.group(1))
        museum_header = hm.group(2)

        jm = re.search(r"\{(.*?)\n\}", body, re.S)
        obj = None
        parse_error = None
        if jm:
            raw = "{" + jm.group(1) + "\n}"
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError as e:
                parse_error = str(e)

        cm = CLASSIFICATION_RE.search(body)
        classification = cm.group(1).strip().lower() if cm else None

        if idx in sections:
            dup_issues.append(
                f"[DUPLICATE SECTION INDEX] #{idx}: appears more than once as a "
                f"'### N.' header; only the last occurrence ({museum_header!r}) was "
                f"checked, earlier occurrence(s) silently dropped"
            )
            dup_indices.add(idx)
        sections[idx] = {
            "museum_header": museum_header,
            "obj": obj,
            "parse_error": parse_error,
            "classification": classification,
            "body": body,
        }
    return sections, dup_issues, dup_indices


def validate_batch(path_label, text):
    """Validate one batch file's already-read text. Returns (issues, info)
    where info is {index: {museum, classification, fallback, content_ready,
    eligible, obj}} for every index that had a usable JSON record.

    `eligible` is the single explicit flag for "safe to include in
    accepted-set/content_ready stats" -- True only when the record is not
    disposed-out (rejected/flagged), not missing/unknown classification, not
    involved in a table/section classification mismatch, not part of a
    duplicate index, and has no type error or blank-required-field issue.
    `report()` and `content_ready` both key off this one flag so the two
    never drift apart."""
    issues = []
    info = {}

    table_rows, table_dup_issues, table_dup_idx = extract_table_rows(text)
    sections, section_dup_issues, section_dup_idx = extract_sections(text)
    duplicated_indices = table_dup_idx | section_dup_idx
    issues.extend(f"{path_label}: {msg}" for msg in table_dup_issues)
    issues.extend(f"{path_label}: {msg}" for msg in section_dup_issues)

    all_idx = set(table_rows) | set(sections)
    for idx in sorted(all_idx):
        trow = table_rows.get(idx)
        sec = sections.get(idx)

        if trow is None:
            issues.append(f"[TABLE ROW MISSING] {path_label} #{idx}: JSON section exists but no scope-table row")
            continue
        if sec is None:
            issues.append(f"[RECORD MISSING] {path_label} #{idx} ({trow['museum']}): scope-table row exists but no JSON section")
            continue
        if sec["parse_error"]:
            issues.append(f"[PARSE ERROR] {path_label} #{idx}: {sec['parse_error']}")
            continue
        obj = sec["obj"]
        if obj is None:
            issues.append(f"[RECORD MISSING] {path_label} #{idx} ({trow['museum']}): scope-table row exists but no parsable JSON block")
            continue

        keys = set(obj.keys())
        missing = REAL_SCHEMA_KEYS - keys
        extra = keys - REAL_SCHEMA_KEYS
        if missing:
            issues.append(f"[MISSING KEY] {path_label} #{idx}: missing {sorted(missing)}")
        if extra:
            issues.append(f"[EXTRA KEY] {path_label} #{idx}: extra {sorted(extra)}")

        # Type-check every field before any string/hash operation touches it --
        # a record can carry a truthy non-string value (e.g. a list) for any
        # key, and calling .strip() or hashing it directly would crash the
        # whole run instead of reporting an issue (independent review finding,
        # 2026-12-07).
        has_type_error = False
        for k, v in obj.items():
            if k == "added_at":
                continue  # null is intentional, see module docstring
            if not isinstance(v, str):
                issues.append(f"[TYPE ERROR] {path_label} #{idx}: field {k!r} is {type(v).__name__}, expected str")
                has_type_error = True

        has_blank_required = False
        for k in REQUIRED_NONBLANK_KEYS:
            v = obj.get(k)
            if isinstance(v, str) and v.strip():
                continue  # non-blank string, fine
            has_blank_required = True
            if isinstance(v, str):
                issues.append(f"[REQUIRED FIELD BLANK] {path_label} #{idx}: {k!r} is blank")
            else:
                # non-string (including missing/None) can never satisfy a
                # required-nonblank field; the type/missing-key issue above
                # already explains why, this just states the consequence.
                issues.append(
                    f"[REQUIRED FIELD BLANK] {path_label} #{idx}: {k!r} is blank "
                    f"(non-string value, see type/key error above)"
                )

        # museum/title_zh feed a dict key in run()'s cross-batch dedup; a
        # non-string value there would raise TypeError: unhashable type
        # instead of being reported as an issue. Always resolve to a plain
        # string (falling back to the table's own string cell) before use.
        museum_json = obj.get("museum", "")
        museum_str = museum_json if isinstance(museum_json, str) else ""
        title_zh_json = obj.get("title_zh", "")
        title_zh_str = title_zh_json if isinstance(title_zh_json, str) else ""

        museum_mismatch = bool(museum_str and museum_str != trow["museum"])
        if museum_mismatch:
            issues.append(
                f"[MUSEUM MISMATCH] {path_label} #{idx}: table says {trow['museum']!r}, JSON says {museum_json!r}; "
                f"excluded from accepted-set stats since the authoritative museum is ambiguous"
            )

        json_dates = obj.get("dates", "")
        date_mismatch = bool(
            isinstance(json_dates, str) and json_dates and trow["dates"] and json_dates != trow["dates"]
        )
        if date_mismatch:
            issues.append(
                f"[DATE MISMATCH] {path_label} #{idx} ({museum_str or trow['museum']}): "
                f"table says {trow['dates']!r}, JSON says {json_dates!r}; "
                f"excluded from accepted-set stats since the authoritative dates are ambiguous"
            )

        has_key_schema_error = bool(missing or extra)

        added_at_val = obj.get("added_at")
        invalid_added_at = False
        if added_at_val is not None:
            if not isinstance(added_at_val, str) or not ADDED_AT_RE.match(added_at_val):
                invalid_added_at = True
                issues.append(
                    f"[INVALID ADDED_AT] {path_label} #{idx} ({museum_str or trow['museum']}): "
                    f"added_at is {added_at_val!r}, expected null or an ISO-8601 "
                    f"'YYYY-MM-DDTHH:MM:SS+HH:MM' timestamp string; "
                    f"excluded from accepted-set stats since the value cannot be trusted"
                )

        table_class = normalize_classification(trow["classification_raw"])
        record_class = sec["classification"]
        classification_mismatch = bool(record_class and table_class and record_class != table_class)
        if classification_mismatch:
            issues.append(
                f"[CLASSIFICATION MISMATCH] {path_label} #{idx} ({museum_str or trow['museum']}): "
                f"table says {table_class!r}, record note says {record_class!r}; "
                f"excluded from accepted-set stats since the authoritative classification is ambiguous"
            )

        missing_classification = not record_class and not table_class
        classification = record_class or table_class or "accepted-but-incomplete"
        unknown_classification = classification not in KNOWN_CLASSIFICATIONS
        if missing_classification:
            issues.append(
                f"[MISSING CLASSIFICATION] {path_label} #{idx} ({museum_str or trow['museum']}): "
                f"neither the table cell nor the record note yields a classification; "
                f"excluded from accepted-set stats rather than silently counted as accepted"
            )
        elif unknown_classification:
            issues.append(
                f"[UNKNOWN CLASSIFICATION] {path_label} #{idx} ({museum_str or trow['museum']}): "
                f"{classification!r} is not one of {sorted(KNOWN_CLASSIFICATIONS)}; "
                f"excluded from accepted-set stats rather than silently counted as accepted"
            )
        is_duplicate = idx in duplicated_indices
        if is_duplicate and not (missing_classification or unknown_classification):
            # table_dup_issues/section_dup_issues already reported the
            # duplicate itself; this just states the stats consequence once
            # the record is otherwise fine, so it isn't silently counted
            # despite coming from an ambiguous (overwritten) source.
            issues.append(
                f"[DUPLICATE INDEX EXCLUDED] {path_label} #{idx} ({museum_str or trow['museum']}): "
                f"index {idx} was involved in a duplicate table/section entry; "
                f"excluded from accepted-set stats since it is unclear which occurrence this is"
            )

        disposed_out = classification in DISPOSED_OUT or missing_classification or unknown_classification
        # The single explicit eligibility flag: every reason a record cannot
        # be trusted for accepted-set/content_ready stats, folded into one
        # place so report() and content_ready can never drift apart again.
        eligible = not (
            disposed_out
            or classification_mismatch
            or is_duplicate
            or has_type_error
            or has_blank_required
            or museum_mismatch
            or date_mismatch
            or has_key_schema_error
            or invalid_added_at
        )
        fallback = "**fallback**" in sec["body"]
        content_ready = (
            eligible
            # Every non-added_at field, required or optional, must be a
            # genuinely non-blank string -- a whitespace-only optional field
            # (e.g. title_ja: "   ") is truthy by plain Python truthiness but
            # not actually filled in, so content_ready must check .strip(),
            # not just isinstance+truthiness.
            and all(
                isinstance(obj.get(k), str) and obj.get(k).strip()
                for k in REAL_SCHEMA_KEYS if k != "added_at"
            )
            and added_at_val is not None
        )

        info[idx] = {
            "museum": museum_str or trow["museum"],
            "title_zh": title_zh_str or trow["title_zh"],
            "classification": classification,
            "fallback": fallback,
            "eligible": eligible,
            "content_ready": content_ready,
            "obj": obj,
        }

    return issues, info


def run(base, batch_files=BATCH_FILES):
    """Run the full validator over the given batch files (paths relative to
    `base`). Returns (issues, per_file_info) for programmatic use (tests)."""
    all_issues = []
    per_file_info = {}
    seen_pairs = {}

    for rel in batch_files:
        path = os.path.join(base, rel)
        if not os.path.exists(path):
            all_issues.append(f"[MISSING FILE] {rel}")
            continue
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        issues, info = validate_batch(rel, text)
        all_issues.extend(issues)
        per_file_info[rel] = info

        for idx, rec in info.items():
            key_pair = (rec["museum"], rec["title_zh"])
            seen_pairs.setdefault(key_pair, []).append((rel, idx))

    for pair, locations in seen_pairs.items():
        if len(locations) > 1:
            all_issues.append(f"[CROSS-BATCH DUPLICATE] {pair} appears in: {locations}")

    return all_issues, per_file_info


def report(all_issues, per_file_info):
    empty_field_keys = sorted(REAL_SCHEMA_KEYS - {"museum", "link", "added_at"})

    for rel, info in per_file_info.items():
        by_class = {}
        for rec in info.values():
            by_class.setdefault(rec["classification"], []).append(rec)

        print(f"\n=== {rel} ({len(info)} records) ===")
        for cls in sorted(by_class):
            print(f"  {cls}: {len(by_class[cls])}")

        accepted = [r for r in info.values() if r["eligible"]]
        n = len(accepted)
        print(f"  --- stats below computed over {n} eligible records only "
              f"(rejected/flagged/unknown/missing/mismatched-classification/duplicate-index excluded) ---")
        for k in empty_field_keys:
            c = sum(1 for r in accepted if not r["obj"].get(k))
            print(f"  missing {k}: {c}/{n}")
        fallback_count = sum(1 for r in accepted if r["fallback"])
        print(f"  fallback-link records: {fallback_count}/{n}")
        content_ready_count = sum(1 for r in accepted if r["content_ready"])
        print(f"  publication-ready (content_ready, accepted only): {content_ready_count}/{n}")

    print("\n=== Issues ===")
    if not all_issues:
        print("None.")
    else:
        for issue in all_issues:
            print(issue)

    total_records = sum(len(v) for v in per_file_info.values())
    print(f"\n{len(all_issues)} issue(s) found across {total_records} total records.")


def main():
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    all_issues, per_file_info = run(base)
    report(all_issues, per_file_info)
    sys.exit(1 if all_issues else 0)


if __name__ == "__main__":
    main()
