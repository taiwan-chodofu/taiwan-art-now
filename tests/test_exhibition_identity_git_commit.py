import subprocess
import unittest
from pathlib import Path
from scripts.exhibition_identity_git_commit import commit_and_push


class FakeRun:
    """Records every invocation; never touches a real git repository."""
    def __init__(self, diff_returncode=1, fail_on=None):
        self.calls = []
        self.diff_returncode = diff_returncode
        self.fail_on = fail_on or set()

    def __call__(self, args, check=False):
        self.calls.append(list(args))
        if args[:2] == ["git", "diff"]:
            return subprocess.CompletedProcess(args, self.diff_returncode)
        verb = next((a for a in args if a in ("add", "commit", "push")), None)
        if verb in self.fail_on:
            result = subprocess.CompletedProcess(args, 1)
            if check:
                raise subprocess.CalledProcessError(1, args)
            return result
        return subprocess.CompletedProcess(args, 0)


def _verb(args):
    """The actual git subcommand, skipping -c NAME=VALUE pairs and other flags."""
    skip_next = False
    for a in args[1:]:
        if skip_next:
            skip_next = False
            continue
        if a == "-c":
            skip_next = True
            continue
        if not a.startswith("-"):
            return a
    return None


class ExhibitionIdentityGitCommitTests(unittest.TestCase):
    def test_no_changes_commits_and_pushes_nothing(self):
        run = FakeRun(diff_returncode=0)
        result = commit_and_push(Path("registry.json"), "msg", run=run)
        self.assertEqual(result, {"status": "no_changes"})
        self.assertEqual([_verb(c) for c in run.calls], ["add", "diff"])

    def test_changes_present_commits_and_pushes_in_order(self):
        run = FakeRun(diff_returncode=1)
        result = commit_and_push(Path("registry.json"), "Add exhibition X", run=run)
        self.assertEqual(result, {"status": "pushed"})
        self.assertEqual([_verb(c) for c in run.calls], ["add", "diff", "commit", "push"])
        commit_call = next(c for c in run.calls if _verb(c) == "commit")
        self.assertIn("-m", commit_call)
        self.assertEqual(commit_call[commit_call.index("-m") + 1], "Add exhibition X")
        self.assertIn("user.name=github-actions[bot]", commit_call)

    def test_git_add_failure_never_reaches_commit_or_push(self):
        run = FakeRun(fail_on={"add"})
        with self.assertRaises(subprocess.CalledProcessError):
            commit_and_push(Path("registry.json"), "msg", run=run)
        self.assertEqual([_verb(c) for c in run.calls], ["add"])

    def test_git_commit_failure_never_reaches_push(self):
        run = FakeRun(diff_returncode=1, fail_on={"commit"})
        with self.assertRaises(subprocess.CalledProcessError):
            commit_and_push(Path("registry.json"), "msg", run=run)
        self.assertEqual([_verb(c) for c in run.calls], ["add", "diff", "commit"])

    def test_git_push_failure_propagates_rather_than_claiming_success(self):
        # E.g. a non-fast-forward rejection because another job committed in
        # between this job's checkout and its own push -- must fail loud,
        # never silently report "pushed" when it was not.
        run = FakeRun(diff_returncode=1, fail_on={"push"})
        with self.assertRaises(subprocess.CalledProcessError):
            commit_and_push(Path("registry.json"), "msg", run=run)
        self.assertEqual([_verb(c) for c in run.calls], ["add", "diff", "commit", "push"])


if __name__ == "__main__":
    unittest.main()
