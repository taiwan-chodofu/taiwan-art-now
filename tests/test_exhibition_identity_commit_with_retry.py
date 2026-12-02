"""attempt_with_retry() is the piece that was missing before #102/#108's
identity-commit modules could ever be wired into a real CI job: on a push
race, re-fetch and re-run the mutation against the fresh state, never
rebase the diff. test_two_writers_race_against_a_real_git_remote proves
this against an actual git remote and two real clones -- not a fake --
because a FakeRun cannot demonstrate "the second writer's own push
genuinely fails, then genuinely succeeds after re-reading the first
writer's real commit." Everything here is scratch temp repos; nothing
touches this project's own repository."""
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path
from scripts.exhibition_identity_commit_with_retry import attempt_with_retry
from scripts.exhibition_identity_snapshot import save_snapshot, load_snapshot


def add_exhibition(title):
    def mutate(previous):
        return previous + [{
            "exhibition_id": str(uuid.uuid4()),
            "museum": "m",
            "title_zh": title,
        }]
    return mutate


class FakeRun:
    def __init__(self, fail_push_times=0):
        self.calls = []
        self.fail_push_times = fail_push_times
        self.push_attempts = 0

    def __call__(self, args, check=False):
        self.calls.append(list(args))
        if args[:2] == ["git", "diff"]:
            return subprocess.CompletedProcess(args, 1)
        verb = next((a for a in args if a in ("add", "fetch", "reset", "commit", "push")), None)
        if verb == "push":
            self.push_attempts += 1
            if self.push_attempts <= self.fail_push_times:
                if check:
                    raise subprocess.CalledProcessError(1, args)
                return subprocess.CompletedProcess(args, 1)
        return subprocess.CompletedProcess(args, 0)


class AttemptWithRetryUnitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "registry.json"
        save_snapshot(self.path, [], initialize=True)

    def test_succeeds_on_first_attempt_without_retrying(self):
        run = FakeRun(fail_push_times=0)
        result = attempt_with_retry(self.path, add_exhibition("A"), "add A", run=run)
        self.assertEqual(result["attempts"], 1)
        self.assertEqual(result["status"], "pushed")
        self.assertNotIn(["git", "fetch"], run.calls)

    def test_retries_once_after_a_push_rejection_then_succeeds(self):
        run = FakeRun(fail_push_times=1)
        mutate_calls = []
        def mutate(previous):
            mutate_calls.append(len(previous))
            return previous + [{"exhibition_id": str(uuid.uuid4()), "museum": "m", "title_zh": "A"}]
        result = attempt_with_retry(self.path, mutate, "add A", run=run)
        self.assertEqual(result["attempts"], 2)
        self.assertIn(["git", "fetch"], run.calls)
        self.assertIn(["git", "reset", "--hard", "@{u}"], run.calls)
        self.assertEqual(len(mutate_calls), 2)  # mutate genuinely re-ran, not just the push retried

    def test_exhausts_max_attempts_and_raises_the_last_error(self):
        run = FakeRun(fail_push_times=99)
        with self.assertRaises(subprocess.CalledProcessError):
            attempt_with_retry(self.path, add_exhibition("A"), "add A", run=run, max_attempts=3)
        self.assertEqual(run.push_attempts, 3)

    def test_rejects_max_attempts_below_one(self):
        with self.assertRaises(ValueError):
            attempt_with_retry(self.path, add_exhibition("A"), "add A", run=FakeRun(), max_attempts=0)


def _git(cwd, args, check=True):
    return subprocess.run(["git"] + args, cwd=cwd, check=check, capture_output=True, text=True)


def _make_run(cwd):
    def _run(args, check=False):
        return subprocess.run(args, cwd=cwd, check=check, capture_output=True, text=True)
    return _run


@unittest.skipUnless(subprocess.run(["git", "--version"], capture_output=True).returncode == 0,
                      "git binary is required for the real-remote integration test")
class RealGitRetryIntegrationTest(unittest.TestCase):
    def test_two_writers_race_against_a_real_git_remote(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            bare = base / "remote.git"
            _git(base, ["init", "--bare", "-b", "main", str(bare)])

            a = base / "a"
            b = base / "b"
            _git(base, ["clone", str(bare), str(a)])
            save_snapshot(a / "registry.json", [], initialize=True)
            _git(a, ["add", "registry.json"])
            _git(a, ["-c", "user.name=t", "-c", "user.email=t@example.com",
                      "commit", "-m", "seed registry"])
            _git(a, ["push", "-u", "origin", "main"])

            _git(base, ["clone", str(bare), str(b)])

            # Writer A commits+pushes first, no contention yet.
            result_a = attempt_with_retry(a / "registry.json", add_exhibition("Exhibition A"),
                                           "add Exhibition A", run=_make_run(a))
            self.assertEqual(result_a["attempts"], 1)

            # Writer B is still based on the pre-A remote state: its first
            # push is a real non-fast-forward rejection, not a simulated
            # one, forcing a genuine retry.
            result_b = attempt_with_retry(b / "registry.json", add_exhibition("Exhibition B"),
                                           "add Exhibition B", run=_make_run(b))
            self.assertEqual(result_b["attempts"], 2)

            # A third, independent clone proves both writers' exhibitions
            # actually landed on the remote -- B's retry did not overwrite
            # A's commit.
            c = base / "c"
            _git(base, ["clone", str(bare), str(c)])
            final = load_snapshot(c / "registry.json")
            titles = {r["title_zh"] for r in final}
            self.assertEqual(titles, {"Exhibition A", "Exhibition B"})


if __name__ == "__main__":
    unittest.main()
