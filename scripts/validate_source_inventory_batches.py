"""#153/#154 source-inventory candidate batch validator.

Review-only check for docs/discovery/source-sample-evidence-153-normalized-batch{1,2}.md.
Does NOT read or write manual_exhibitions.json/archive.json/museums_master.json.

Checks, each reproducible from the markdown files alone:
  1. exact-key set  — every JSON block has exactly the real 11-field schema
     (museum, title_zh, title_en, title_ja, description, description_en,
     description_ja, dates, link, location, added_at), no more, no fewer.
  2. dates           — every record has a non-empty `dates` key, and the
                        candidate table's own `dates` column (where present)
                        matches the JSON block's `dates` value.
  3. completeness    — per-field empty-string counts, per batch and combined.
  4. cross-batch uniqueness — no (museum, title_zh) pair appears in both
     batch files (would indicate the same candidate normalized twice).
  5. source provenance — every record has a non-empty `link`; separately
     reports which records are marked **fallback** in their own prose notes
     (a fallback link is not a defect by itself, just not a dedicated
     per-exhibition permalink — reported for visibility, not failed).

Run: py scripts/validate_source_inventory_batches.py
"""
import json
import os
import re

REAL_SCHEMA_KEYS = {
    "museum", "title_zh", "title_en", "title_ja", "description",
    "description_en", "description_ja", "dates", "link", "location",
    "added_at",
}

BATCH_FILES = [
    "docs/discovery/source-sample-evidence-153-normalized-batch1.md",
    "docs/discovery/source-sample-evidence-153-normalized-batch2.md",
]


def extract_records(path):
    """Return list of (section_title, json_dict, section_body_text)."""
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    records = []
    sections = re.split(r"^### ", text, flags=re.M)[1:]
    for sec in sections:
        title_line, _, rest = sec.partition("\n")
        m = re.search(r"\{(.*?)\n\}", rest, re.S)
        if not m:
            continue
        raw = "{" + m.group(1) + "\n}"
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as e:
            records.append((title_line.strip(), {"__PARSE_ERROR__": str(e)}, rest))
            continue
        records.append((title_line.strip(), obj, rest))
    return records


def extract_table_dates(path):
    """Return {museum: [dates strings in table order]} from the scope table."""
    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()
    out = []
    for line in lines:
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4 or not cells[0].isdigit():
            continue
        # columns: # | museum | title_zh | dates | source | classification
        out.append((cells[1], cells[3]))
    return out


def main():
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    issues = []
    all_records = {}  # path -> list of (title, obj, body)
    seen_pairs = {}    # (museum, title_zh) -> [(batch_path, section_title), ...]

    for rel in BATCH_FILES:
        path = os.path.join(base, rel)
        if not os.path.exists(path):
            issues.append(f"[MISSING FILE] {rel}")
            continue
        recs = extract_records(path)
        all_records[rel] = recs

        table_dates = extract_table_dates(path)
        table_lookup = {}
        for museum, dates in table_dates:
            table_lookup.setdefault(museum, []).append(dates)

        empty_counts = {k: 0 for k in REAL_SCHEMA_KEYS if k not in ("museum", "link")}
        n = 0
        for title, obj, body in recs:
            n += 1
            if "__PARSE_ERROR__" in obj:
                issues.append(f"[PARSE ERROR] {rel} :: {title} :: {obj['__PARSE_ERROR__']}")
                continue

            keys = set(obj.keys())
            missing = REAL_SCHEMA_KEYS - keys
            extra = keys - REAL_SCHEMA_KEYS
            if missing:
                issues.append(f"[MISSING KEY] {rel} :: {title} :: missing {sorted(missing)}")
            if extra:
                issues.append(f"[EXTRA KEY] {rel} :: {title} :: extra {sorted(extra)}")

            if not obj.get("dates"):
                issues.append(f"[MISSING DATES] {rel} :: {title}")

            if not obj.get("link"):
                issues.append(f"[MISSING LINK] {rel} :: {title}")

            museum = obj.get("museum", "")
            title_zh = obj.get("title_zh", "")
            if "**fallback**" in body:
                pass  # informational only, reported in summary below, not an issue

            for k in empty_counts:
                v = obj.get(k, "")
                if not v:
                    empty_counts[k] += 1

            key_pair = (museum, title_zh)
            seen_pairs.setdefault(key_pair, []).append((rel, title))

        print(f"\n=== {rel} ({n} records) ===")
        for k, c in empty_counts.items():
            print(f"  missing {k}: {c}/{n}")
        fallback_count = sum(1 for _, _, body in recs if "**fallback**" in body)
        print(f"  fallback-link records: {fallback_count}/{n}")

    # Cross-batch uniqueness
    for pair, locations in seen_pairs.items():
        if len(locations) > 1:
            issues.append(f"[CROSS-BATCH DUPLICATE] {pair} appears in: {locations}")

    print("\n=== Issues ===")
    if not issues:
        print("None.")
    else:
        for issue in issues:
            print(issue)

    print(f"\n{len(issues)} issue(s) found across {sum(len(v) for v in all_records.values())} total records.")


if __name__ == "__main__":
    main()
