"""Optional per-exhibition venue override (row key ``venue_override``).

An exhibition row belongs to a venue in museums_master.json. When a show is held
elsewhere, the row may carry an explicit, owner-validated ``venue_override``:

    {"name": {"zh","en","ja"}, "address": {"zh","en","ja"}, "region": "<regions key>",
     "lat": 25.0, "lng": 121.5}

Every key is optional. Unknown stays unknown: nothing is inferred from free text,
and an override never inherits the owning venue's hours, region or coordinates.
Absent override means "held at the owning venue" (current behaviour).
"""

TAIWAN_LAT = (21.5, 26.5)
TAIWAN_LNG = (118.0, 123.0)
LANGS = ("zh", "en", "ja")


def _loc(d, lang):
    if not isinstance(d, dict):
        return ""
    for k in (lang, "zh", "en", "ja"):
        v = d.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def _num(v, lo, hi):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v) if lo <= v <= hi else None


def venue_override(exhibition, regions=None):
    """Return a validated override dict or None. Never raises.

    ``regions`` (optional) is the master's regions mapping; an unknown region is
    dropped (treated as unknown) rather than trusted.
    """
    try:
        raw = exhibition.get("venue_override")
        if not isinstance(raw, dict) or not raw:
            return None
        out = {"name": raw.get("name") if isinstance(raw.get("name"), dict) else {},
               "address": raw.get("address") if isinstance(raw.get("address"), dict) else {},
               "region": None, "lat": None, "lng": None}
        region = raw.get("region")
        if isinstance(region, str) and region and (regions is None or region in regions):
            out["region"] = region
        lat = _num(raw.get("lat"), *TAIWAN_LAT)
        lng = _num(raw.get("lng"), *TAIWAN_LNG)
        if lat is not None and lng is not None:  # both or neither
            out["lat"], out["lng"] = lat, lng
        if not (_loc(out["name"], "zh") or _loc(out["address"], "zh") or out["region"]):
            return None
        return out
    except Exception:
        return None


def override_name(ov, lang):
    return _loc(ov.get("name"), lang) if ov else ""


def override_address(ov, lang):
    return _loc(ov.get("address"), lang) if ov else ""


def override_text(ov, lang):
    """One display line: 'Name（Address）', or whichever part exists."""
    n, a = override_name(ov, lang), override_address(ov, lang)
    if n and a:
        return "%s（%s）" % (n, a)
    return n or a
