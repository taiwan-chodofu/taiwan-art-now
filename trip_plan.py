"""Trip planner: which exhibitions can be seen on which day of a trip.

Pure functions (no Flask) so the rules are easy to test. A venue is treated
as closed on a day when its weekly / monthly / temporary closure rule says so.
On a public holiday the weekly closure is not applied (same rule as the home
page's "closed today" badge) and the day is flagged so the page can warn that
opening hours need checking.
"""
from datetime import date, timedelta

MAX_DAYS = 14


def venue_closed_on(venue, day, is_holiday=False):
    start, end = venue.get("temp_closure_start"), venue.get("temp_closure_end")
    if start and end and start <= day.isoformat() <= end:
        return True
    if is_holiday:
        return False
    wd = day.weekday()
    monthly = venue.get("closed_monthly_weekday")
    if monthly is not None:
        nth = venue.get("closed_monthly_nth") or 1
        return wd == monthly and (day.day - 1) // 7 + 1 == nth
    days = venue.get("closed_days")
    if days:
        return wd in days
    cd = venue.get("closed_day")
    return cd is not None and wd == cd


def running_on(start, end, day):
    """start/end are date or None. An open end means a one-day event."""
    if start is None:
        return False
    if end is None:
        return start == day
    return start <= day <= end


def build_plan(items, venues, first, last, holiday_of=lambda d: None):
    """items: dicts with museum, start, end (date|None) and any display fields.
    venues: {museum_id: master venue dict}. Returns a list of day dicts."""
    last = min(last, first + timedelta(days=MAX_DAYS - 1))
    plan = []
    day = first
    while day <= last:
        holiday = holiday_of(day)
        by_venue, closed = {}, set()
        for it in items:
            if not running_on(it["start"], it["end"], day):
                continue
            v = venues.get(it["museum"], {})
            if venue_closed_on(v, day, bool(holiday)):
                closed.add(it["museum"])
                continue
            by_venue.setdefault(it["museum"], []).append(it)
        groups = sorted(by_venue.items(), key=lambda kv: min(i["end"] or day for i in kv[1]))
        plan.append({"date": day, "holiday": holiday,
                     "venues": [{"museum": m, "items": its} for m, its in groups],
                     "closed_venues": sorted(closed - set(by_venue))})
        day += timedelta(days=1)
    return plan
