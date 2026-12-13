"""Negative controls for the three owner-approved promotion items (scratch/disposable only):

1. the pilot tool no longer depends on a test module (promoted to
   scripts/exhibition_identity_editorial_approval.py);
2. `editorial_approval` is immutable under update_record();
3. commit_and_push(extra_paths=...) stages the registry and the publication file in ONE
   `git add`, so either both are committed together or nothing is.

Every git repository is a disposable bare remote + clones (tests.*Scratch); nothing real is read
for writing, and nothing talks to GitHub.
"""
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

from scripts.exhibition_identity_editor import update_record
from scripts.exhibition_identity_git_commit import commit_and_push
from tests import test_exhibition_identity_editorial_approval_verification as proto

REPO_ROOT = Path(__file__).resolve().parent.parent


class NoTestModuleDependencyTests(unittest.TestCase):
    def test_pilot_tool_imports_without_pulling_in_any_tests_module(self):
        code = ("import sys, scripts.exhibition_identity_editorial_pilot as p; "
                "bad = sorted(m for m in sys.modules if m == 'tests' or m.startswith('tests.')); "
                "print(bad); raise SystemExit(1 if bad else 0)")
        r = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_promoted_names_are_the_same_objects_the_tests_use(self):
        import scripts.exhibition_identity_editorial_approval as approval
        for name in ("mint_final", "verify_batch_merge", "project_manual_real", "ApprovalRejected", "PENDING_DIR"):
            self.assertIs(getattr(proto, name), getattr(approval, name), name)


class EditorialApprovalImmutableTests(unittest.TestCase):
    def setUp(self):
        self.original = {"exhibition_id": str(uuid4()), "title_zh": "x",
                         "editorial_approval": {"batch_id": "github_pr:1", "batch_sha256": "a" * 64}}

    def test_every_attempt_to_touch_it_is_refused_and_the_original_is_not_mutated(self):
        before = deepcopy(self.original)
        for changes in ({"editorial_approval": deepcopy(self.original["editorial_approval"])},  # same value
                        {"editorial_approval": {"batch_id": "github_pr:2"}},                    # forged value
                        {"editorial_approval": None},                                            # strip
                        {"editorial_approval": {}}):                                             # blank
            with self.subTest(changes=changes):
                with self.assertRaisesRegex(ValueError, "editorial_approval is immutable"):
                    update_record(self.original, changes)
        self.assertEqual(self.original, before)

    def test_it_cannot_be_added_to_a_record_that_has_none(self):
        bare = {"exhibition_id": str(uuid4()), "title_zh": "x"}
        with self.assertRaisesRegex(ValueError, "editorial_approval is immutable"):
            update_record(bare, {"editorial_approval": {"forged": True}})

    def test_ordinary_edits_still_work_and_keep_the_stamp(self):
        out = update_record(self.original, {"title_zh": "y"})
        self.assertEqual(out["title_zh"], "y")
        self.assertEqual(out["editorial_approval"], self.original["editorial_approval"])


class _FakeRun:
    def __init__(self, staged=True):
        self.calls, self.staged = [], staged

    def __call__(self, args, check=False):
        self.calls.append(list(args))
        rc = 1 if (args[:3] == ["git", "diff", "--cached"] and self.staged) else 0
        return subprocess.CompletedProcess(args, rc)


class StageRegistryAndPublicationTogetherTests(proto._Guard):
    def test_extra_paths_go_into_the_same_single_git_add(self):
        run = _FakeRun()
        commit_and_push(Path("registry.json"), "m", extra_paths=[Path("manual_exhibitions.json")], run=run)
        self.assertEqual(run.calls[0], ["git", "add", "registry.json", "manual_exhibitions.json"])
        self.assertEqual(sum(c[:2] == ["git", "add"] for c in run.calls), 1)

    def test_default_behaviour_is_unchanged_for_existing_callers(self):
        run = _FakeRun()
        commit_and_push(Path("registry.json"), "m", run=run)
        self.assertEqual(run.calls[0], ["git", "add", "registry.json"])

    def test_real_git_both_files_land_in_one_commit(self):
        w = self.s.work
        proto.atomic_write_json(w / "manual_exhibitions.json", [{"museum": "m1", "title_zh": "changed"}])
        reg = (w / "registry.json").read_text(encoding="utf-8")
        (w / "registry.json").write_text(reg.replace('"既存A"', '"既存A2"'), encoding="utf-8")
        commit_and_push(w / "registry.json", "both", extra_paths=[w / "manual_exhibitions.json"], run=proto.runner(w))
        tip = self.s.remote_commits()[0]
        self.assertEqual(sorted(proto.git(self.s.bare, "show", "--name-only", "--format=", tip).stdout.split()),
                         ["manual_exhibitions.json", "registry.json"])

    def test_negative_control_unstageable_publication_file_commits_and_pushes_nothing(self):
        w = self.s.work
        before_remote = self.s.remote_commits()
        before_head = proto.git(w, "rev-parse", "HEAD").stdout.strip()
        reg = (w / "registry.json").read_text(encoding="utf-8")
        (w / "registry.json").write_text(reg.replace('"既存A"', '"既存A3"'), encoding="utf-8")
        with self.assertRaises(subprocess.CalledProcessError):
            commit_and_push(w / "registry.json", "partial", extra_paths=[w / "does_not_exist.json"], run=proto.runner(w))
        self.assertEqual(proto.git(w, "diff", "--cached", "--name-only").stdout.strip(), "",
                         "git add validates every pathspec first: the registry must not be left half-staged")
        self.assertEqual(proto.git(w, "rev-parse", "HEAD").stdout.strip(), before_head, "no local commit")
        self.assertEqual(self.s.remote_commits(), before_remote, "nothing pushed")


if __name__ == "__main__":
    unittest.main()
