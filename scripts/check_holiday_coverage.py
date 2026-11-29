"""Fail when the current or upcoming Taiwan calendar year is missing."""
import ast
from datetime import datetime, timezone, timedelta
from pathlib import Path

def check(year, month):
    tree = ast.parse((Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8"))
    mapping = next(n.value for n in tree.body if isinstance(n, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "TAIWAN_HOLIDAYS_BY_YEAR" for t in n.targets))
    years = {ast.literal_eval(k) for k in mapping.keys}
    required = {year, year + 1} if month >= 9 else {year}
    missing = required - years
    if missing:
        raise SystemExit("Missing Taiwan holiday calendar: " + ", ".join(map(str, sorted(missing))))
    print("Calendar year keys present; official accuracy requires separate review.")

if __name__ == "__main__":
    today = datetime.now(timezone(timedelta(hours=8)))
    check(today.year, today.month)
