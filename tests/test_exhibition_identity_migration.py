import unittest
from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_identity_migration import resolve_legacy, sitemap_candidates

class MigrationTest(unittest.TestCase):
    def setUp(self):
        self.a=dict(exhibition_id="c13b2097-03c7-4d8d-9e47-73df7cf8a129",slugs={"zh":"展覽","ja":"展示","en":"exhibition"})
        self.b=dict(self.a,exhibition_id="4a356cd0-cf7d-4cc3-87d0-23e6f9a3bd6e")
    def test_evidence(self):
        def row(path,record,verified=True):
            return dict(legacy_path=path,exhibition_id=record["exhibition_id"],verified=verified,source="reviewed historical capture")
        evidence=[row("/exhibition/m/0",self.a),row("/exhibition/m/1",self.a),row("/exhibition/m/1",self.b),row("/exhibition/m/2",self.b,False)]
        for records in ([self.a,self.b],[self.b,self.a]):
            resolved,unresolved=resolve_legacy(evidence,IdentityRegistry(records))
            self.assertEqual(resolved,{"/exhibition/m/0":self.a["exhibition_id"]})
            self.assertEqual(set(unresolved),{"/exhibition/m/1","/exhibition/m/2"})
    def test_sitemap(self):
        paths,rejected=sitemap_candidates([self.a,dict(self.b,slugs={})])
        self.assertEqual(len(paths),3)
        self.assertEqual(rejected,[self.b["exhibition_id"]])
        with self.assertRaises(ValueError):
            sitemap_candidates([self.a,self.a])
