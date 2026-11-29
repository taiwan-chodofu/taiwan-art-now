"""Read DGPA annual CSV and emit review-only non-weekend holiday candidates."""
import csv
import json
import sys
from datetime import date, timedelta

def validate(path, year):
    days = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required = {"西元日期", "是否放假", "備註"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Unexpected official CSV schema")
        for row in reader:
            raw = row["西元日期"].strip()
            if len(raw) != 8 or not raw.isascii() or not raw.isdigit():
                raise ValueError("Unexpected date format")
            day = date(int(raw[:4]), int(raw[4:6]), int(raw[6:]))
            flag = row["是否放假"].strip()
            if day.year != year or day in days or flag not in {"0", "2"}:
                raise ValueError("Unexpected year, duplicate date or holiday flag")
            days[day] = (flag, row["備註"].strip())
    start = date(year, 1, 1)
    expected = {start + timedelta(days=i) for i in range((date(year+1,1,1)-start).days)}
    if set(days) != expected:
        raise ValueError("Incomplete calendar")
    return {"year": year, "review_required": True,
            "total_days": len(days),
            "days_off": sum(flag == "2" for flag, _ in days.values()),
            "weekday_holidays": {d.isoformat(): note for d, (flag, note) in sorted(days.items()) if flag == "2" and d.weekday() < 5},
            "weekend_notes": {d.isoformat(): note for d, (flag, note) in sorted(days.items()) if flag == "2" and d.weekday() >= 5 and note}}

if __name__ == "__main__":
    print(json.dumps(validate(sys.argv[1], int(sys.argv[2])), ensure_ascii=False, indent=2))
