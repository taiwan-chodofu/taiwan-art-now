import tempfile
import unittest
from pathlib import Path
from scripts.exhibition_identity_snapshot import save_snapshot,load_snapshot
from scripts.exhibition_identity_lifecycle import add_exhibition_legacy,edit_exhibition,archive_exhibition
from scripts.exhibition_public_url import public_path

class LifecycleTest(unittest.TestCase):
    def test_lifecycle(self):
        # add_exhibition_legacy(): the pre-idempotency, no-key manual-entry
        # path (see scripts/exhibition_identity_lifecycle.py). This test
        # predates create_request_id/authorize_create; add_exhibition()
        # itself now requires a valid create_request_id and always
        # default-denies authorization for an unresolved key, so the
        # everyday-manual-entry case this test covers uses the explicitly
        # separate legacy entry point instead.
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"registry.json"
            save_snapshot(path,[],initialize=True)
            a=add_exhibition_legacy(path,dict(museum="m",title_zh="展覽"))
            b=add_exhibition_legacy(path,dict(museum="m",title_zh="展覽"))
            identity=a["exhibition_id"]
            url=public_path(a,"zh")
            self.assertNotEqual(identity,b["exhibition_id"])
            edited=edit_exhibition(path,identity,{"title_zh":"新展覽"})
            self.assertEqual(public_path(edited,"zh"),url)
            with self.assertRaises(ValueError):
                edit_exhibition(path,identity,{"slugs":{"zh":"new"}})
            with self.assertRaises(KeyError):
                archive_exhibition(path,"unknown")
            archived=archive_exhibition(path,identity)
            self.assertEqual(archived["identity_lifecycle"],"archived")
            self.assertEqual(public_path(archived,"zh"),url)
            self.assertEqual(len(load_snapshot(path)),2)
