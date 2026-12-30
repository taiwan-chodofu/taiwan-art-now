"""Boundary: manual_exhibitions.json already written by project() inside mutate, then the registry save fails.
Pre-existing ordering (not changed here). Asserts nothing is committed/published and nothing retries silently."""
import json
import unittest
from unittest import mock
from pathlib import Path

from tests import test_exhibition_identity_real_driver as base
from scripts import exhibition_identity_real_driver as drv
from scripts import exhibition_identity_transaction as tx

proto = base.proto


class ManualWrittenRegistrySaveFailsTests(base._Base):
    def _failing_save(self):
        real = tx.save_snapshot

        def save(path, records, **kw):
            if Path(path).name == drv.REAL_REGISTRY:  # backup save passes; the registry save itself fails
                raise OSError("simulated registry save failure")
            return real(path, records, **kw)
        return save

    def test_failure_leaves_no_commit_no_branch_push_and_no_silent_retry(self):
        pr = 261
        mc, head = self.merged(pr, proto.items_for(1, f"b{pr}"))
        fetch = base.layered(self.api(pr, mc, head), self.good_extras())
        wd = self.wd()
        branches0, main0 = self.bare_branches(), self.main_sha()
        with mock.patch.object(tx, "save_snapshot", self._failing_save()):
            with self.assertRaisesRegex(OSError, "simulated registry save failure"):
                drv.build_mint_branch(self.s.bare, wd, pr, fetch=fetch, repo_name="repo",
                                      allowed_urls=self.allowed, run_wrap=self.rec_wrap())
        # the pre-existing boundary is real: manual was written, registry was not
        man = json.loads((wd / drv.MANUAL).read_text(encoding="utf-8"))["exhibitions"]
        self.assertEqual(len(man), 2, "manual write happened before the registry save failed")
        git = lambda *a: proto.git(wd, *a).stdout.strip()
        self.assertEqual(git("rev-parse", "HEAD"), git("rev-parse", "origin/main"), "no commit was created")
        self.assertEqual(git("diff", "--cached", "--name-only"), "", "nothing staged")
        # nothing published, main untouched
        self.assertFalse([c for c in self.cmds if c[:2] == ["git", "push"]])
        self.assertEqual(self.bare_branches(), branches0)
        self.assertEqual(self.main_sha(), main0)
        # no silent retry: the dirty workdir is refused, never reset/cleaned
        with self.assertRaisesRegex(drv.DriverRefused, "not empty"):
            drv.build_mint_branch(self.s.bare, wd, pr, fetch=fetch, repo_name="repo",
                                  allowed_urls=self.allowed, run_wrap=self.rec_wrap())
        self.assert_never_reset_clean_or_force()
        # recovery is a brand-new clone, which starts from the untouched remote state
        rep = drv.build_mint_branch(self.s.bare, self.wd(), pr, fetch=fetch, repo_name="repo",
                                    allowed_urls=self.allowed, run_wrap=self.rec_wrap())
        self.assertEqual(rep["status"], "built")
        self.assertEqual(rep["base"], main0)

    def test_driver_never_calls_attempt_with_retry(self):
        src = Path(drv.__file__).read_text(encoding="utf-8")
        self.assertNotIn("attempt_with_retry", src)
        self.assertNotIn("commit_with_retry", src)


if __name__ == "__main__":
    unittest.main()
