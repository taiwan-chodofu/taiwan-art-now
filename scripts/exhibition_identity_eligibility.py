"""Pure classification; unknown dates are never asserted to be current."""
from datetime import datetime, timezone, timedelta

def viewing_state(record, normalize_dates, today=None):
    today = today or datetime.now(timezone(timedelta(hours=8))).date()
    if record.get("identity_lifecycle") == "archived":
        return "archived"
    raw = record.get("dates")
    if not isinstance(raw,str):
        return "unknown"
    _, start, end = normalize_dates(raw)
    if not start or not end or start > end:
        return "unknown"
    if end.date() < today:
        return "ended"
    if start.date() > today:
        return "upcoming"
    return "current"
