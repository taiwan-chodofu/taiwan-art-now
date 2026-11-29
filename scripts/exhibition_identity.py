"""Pure identity validation and lookup; no storage writes or route changes."""
from uuid import UUID
from copy import deepcopy

def valid_id(value):
    if not isinstance(value, str):
        return False
    try:
        parsed = UUID(value)
        return parsed.version == 4 and str(parsed) == value
    except ValueError:
        return False

class IdentityRegistry:
    def __init__(self, records):
        self._records = {}
        for record in records:
            if not isinstance(record, dict):
                raise ValueError("Invalid exhibition record")
            identity = record.get("exhibition_id")
            if not valid_id(identity):
                raise ValueError("Missing or invalid exhibition ID")
            if identity in self._records:
                raise ValueError("Duplicate exhibition ID")
            self._records[identity] = deepcopy(record)

    def lookup(self, identity):
        if not valid_id(identity):
            return None
        return deepcopy(self._records.get(identity))

    def for_museum(self, museum):
        return [deepcopy(r) for r in self._records.values() if r.get("museum") == museum]

    def all_records(self):
        return deepcopy(list(self._records.values()))
