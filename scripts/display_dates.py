"""Taiwan-local timestamps used only for display freshness."""
from datetime import datetime, timedelta, timezone

_TAIWAN = timezone(timedelta(hours=8))


def _taiwan_timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=_TAIWAN)
        return parsed.astimezone(_TAIWAN)
    except (ValueError, OverflowError):
        return None


def _display_now(now):
    if now is None:
        return datetime.now(_TAIWAN)
    if now.tzinfo is None:
        now = now.replace(tzinfo=_TAIWAN)
    return now.astimezone(_TAIWAN)


def recently_added(value, now=None):
    """Preserve the inclusive 0..7 calendar-day window, excluding future times."""
    now = _display_now(now)
    added = _taiwan_timestamp(value)
    return (added is not None and added <= now
            and 0 <= (now.date() - added.date()).days <= 7)


def latest_update_date(values, now=None):
    """Return the newest valid nonfuture timestamp's Taiwan date, or None."""
    now = _display_now(now)
    timestamps = (_taiwan_timestamp(value) for value in values)
    eligible = [value for value in timestamps if value is not None and value <= now]
    return max(eligible).strftime("%Y.%m.%d") if eligible else None
