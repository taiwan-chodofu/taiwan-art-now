"""Detect exhibitions held away from their listed venue, using only the existing
``location`` field of an exhibition row (no new schema).

An exhibition is treated as off-site when its ``location`` text contains at least
one street address of the form ``<road><number>號`` and NONE of those addresses
equals an address of the venue (same road name AND same number). Everything else
returns ``""`` (not flagged).

Guarantees
- Never raises on missing / non-string / malformed fields.
- Never flags a row whose ``location`` contains no ``<road><number>號`` token, or
  whose venue has no such token (it cannot tell, so it stays silent).
- 台/臺, full-width digits, spaces before 號 and ``N之M號`` forms are normalised.

Known limitations (NOT covered)
- English-only addresses ("No. 112, Sec. 2 ...") and Chinese-numeral numbers
  ("一號") are not parsed, so such rows are never flagged.
- A token such as "邊境9號" (a room/building label, not a street address) is read
  as a road-and-number pair; it is compared literally.
- Two different places that share road name and number cannot be told apart.
- Evidence is a regex over free text; it is not a geocoder.
"""
import re
import unicodedata

_ADDR = re.compile(r"([^\s（）()，,、;；：:]{2,14}?)(\d+)(?:之\d+)?號")
_ADMIN = "區鄉鎮市縣里村"


def _norm(value):
    if not isinstance(value, str):
        return ""
    s = unicodedata.normalize("NFKC", value).replace("臺", "台")
    s = re.sub(r"\s+(?=\d+\s*號)", "", s)
    return re.sub(r"(\d)\s+號", r"\1號", s)


def _keys(text):
    keys = set()
    for prefix, number in _ADDR.findall(_norm(text)):
        cut = max(prefix.rfind(ch) for ch in _ADMIN)
        road = prefix[cut + 1:] if cut >= 0 else prefix
        if not road and cut >= 0:
            # village-level address ("大崎里66號"): use the village name as the key
            prev = max((prefix.rfind(ch, 0, cut) for ch in _ADMIN), default=-1)
            road = prefix[prev + 1:cut + 1]
        if road:
            keys.add((road, number))
    return keys


def offsite_location(exhibition, venue_addresses):
    """Return the row's ``location`` text if it is held at a different address.

    ``venue_addresses`` is an iterable of the venue's address strings (any
    languages, may contain None). Returns ``""`` when the exhibition is at its own
    venue or when nothing conclusive can be said.
    """
    if not isinstance(exhibition, dict):
        return ""
    loc = exhibition.get("location", "")
    loc_keys = _keys(loc)
    if not loc_keys:
        return ""
    venue_keys = set()
    for a in venue_addresses or ():
        venue_keys |= _keys(a)
    if not venue_keys:
        return ""
    return "" if loc_keys & venue_keys else loc.strip()
