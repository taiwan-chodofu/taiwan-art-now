import unittest
import json
from pathlib import Path
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_artist_occurrences import artist_occurrences

class ArtistOccurrencesTest(unittest.TestCase):
    def test_shared_url(self):
        records,rejected=bootstrap([dict(museum="m",title_zh="A",link="https://example.com",artists=["甲","乙","甲"]),dict(museum="m",title_zh="B",link="https://example.com",artists=["甲","丙"])])
        self.assertFalse(rejected)
        a,b=records
        index=artist_occurrences(records)
        self.assertEqual(set(index["甲"]),{a["exhibition_id"],b["exhibition_id"]})
        self.assertEqual(index["乙"],[a["exhibition_id"]])
        self.assertEqual(index["丙"],[b["exhibition_id"]])
        self.assertEqual(index,artist_occurrences(list(reversed(records))))
    def test_actual_dataset(self):
        rows=json.loads(Path("manual_exhibitions.json").read_text(encoding="utf-8"))["exhibitions"]
        records,rejected=bootstrap(rows)
        self.assertFalse(rejected)
        expected={(name.strip(),r["exhibition_id"]) for r in records for name in (r.get("artists") or []) if isinstance(name,str) and name.strip()}
        index=artist_occurrences(records)
        self.assertEqual(expected,{(name,i) for name,ids in index.items() for i in ids})
        print("ARTIST CREDIT names:",len(index),"associations:",len(expected))
