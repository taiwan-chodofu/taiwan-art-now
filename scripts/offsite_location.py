"""Detect exhibitions held away from their listed venue, using only the existing
``location`` field of an exhibition row (no new schema).

An exhibition is "off-site" when its ``location`` text contains a street address
(``...N號``) and none of those addresses matches the venue address in
``museums_master.json``. Rows without a street number are never flagged, so the
function is conservative: it only returns text when a different address is
explicitly written down.
"""
import re

_ADDR = re.compile(r"([^\s（）()，,、;；]{1,12}?)(\d+)(?:之\d+)?號")


def _norm(s):
    return (s or "").replace("臺", "台")


def _keys(text):
    return {(p[-3:], n) for p, n in _ADDR.findall(_norm(text))}


def offsite_location(exhibition, venue_addresses):
    """Return the row's ``location`` text if it is held at a different address.

    ``venue_addresses`` is an iterable of the venue's address strings (any
    languages). Returns ``""`` when the exhibition is at its own venue or when
    nothing conclusive can be said.
    """
    loc = (exhibition or {}).get("location", "") or ""
    loc_keys = _keys(loc)
    if not loc_keys:
        return ""
    venue_keys = set()
    for a in venue_addresses:
        venue_keys |= _keys(a)
    if not venue_keys:
        return ""
    return "" if loc_keys & venue_keys else loc.strip()
