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
from scripts.exhibition_identity_git_commit import StagingGuardError, commit_and_push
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


class _ScriptedRun:
    """Injected `run`: records calls; `diff --cached --name-only` can be made to fail or lie."""
    def __init__(self, names=(), fail_diff=False, staged_after_add=None, quiet_rc=1):
        self.calls, self.names, self.fail_diff, self.after, self.quiet_rc = [], list(names), fail_diff, staged_after_add, quiet_rc

    def __call__(self, args, check=False):
        self.calls.append(list(args))
        if args[:4] == ["git", "diff", "--cached", "--name-only"]:
            if self.fail_diff:
                return subprocess.CompletedProcess(args, 128, stdout="", stderr="fatal")
            added = any(c[:2] == ["git", "add"] for c in self.calls)
            names = self.after if (added and self.after is not None) else self.names
            return subprocess.CompletedProcess(args, 0, stdout="".join(n + "\0" for n in names), stderr="")
        if args[:3] == ["git", "rev-parse", "--show-toplevel"]:
            return subprocess.CompletedProcess(args, 0, stdout="/repo\n", stderr="")
        return subprocess.CompletedProcess(args, self.quiet_rc if args[:3] == ["git", "diff", "--cached"] else 0, stdout="", stderr="")

    def mutating(self):
        return [c for c in self.calls if c[:2] in (["git", "add"], ["git", "commit"], ["git", "push"], ["git", "reset"])
                or c[:3] == ["git", "-c", "user.name=github-actions[bot]"]]


class StrictStagingGuardTests(proto._Guard):
    squash_merge_batch = proto.BatchTests.squash_merge_batch
    tip = proto.FinalGapCheckTests.tip
    mint_commits = proto.FinalGapCheckTests.mint_commits

    # ---- unit level (injected run)
    def test_prestaged_unrelated_file_is_refused_before_add_commit_or_push(self):
        run = _ScriptedRun(names=["unrelated.txt"])
        with self.assertRaisesRegex(StagingGuardError, "unrelated.txt"):
            commit_and_push(Path("/repo/registry.json"), "m", extra_paths=[Path("/repo/manual_exhibitions.json")],
                            strict_staging=True, run=run)
        self.assertEqual(run.mutating(), [], "nothing may be added/committed/pushed")

    def test_staged_set_outside_the_exact_allowed_paths_is_refused_before_commit(self):
        run = _ScriptedRun(names=[], staged_after_add=["registry.json", "manual_exhibitions.json", "sneaky.py"])
        with self.assertRaisesRegex(StagingGuardError, "sneaky.py"):
            commit_and_push(Path("/repo/registry.json"), "m", extra_paths=[Path("/repo/manual_exhibitions.json")],
                            strict_staging=True, run=run)
        self.assertFalse([c for c in run.calls if "commit" in c or c[:2] == ["git", "push"]])

    def test_exactly_the_allowed_paths_staged_is_accepted(self):
        run = _ScriptedRun(names=[], staged_after_add=["registry.json", "manual_exhibitions.json"])
        out = commit_and_push(Path("/repo/registry.json"), "m", extra_paths=[Path("/repo/manual_exhibitions.json")],
                              strict_staging=True, run=run)
        self.assertEqual(out["status"], "pushed")

    def test_git_diff_cached_error_fails_closed_preflight_and_postadd(self):
        run = _ScriptedRun(fail_diff=True)
        with self.assertRaises(StagingGuardError):
            commit_and_push(Path("/repo/registry.json"), "m", strict_staging=True, run=run)
        self.assertEqual(run.mutating(), [])
        # error appears only AFTER `git add` (post-add verification)
        calls = {"n": 0}
        base = _ScriptedRun(names=[])

        def flaky(args, check=False):
            if args[:4] == ["git", "diff", "--cached", "--name-only"]:
                calls["n"] += 1
                if calls["n"] == 2:
                    return subprocess.CompletedProcess(args, 128, stdout="", stderr="fatal")
            return base(args, check=check)
        with self.assertRaises(StagingGuardError):
            commit_and_push(Path("/repo/registry.json"), "m", strict_staging=True, run=flaky)
        self.assertFalse([c for c in base.calls if c[:2] == ["git", "push"] or "commit" in c])

    def test_non_string_output_from_run_fails_closed(self):
        def odd(args, check=False):
            return subprocess.CompletedProcess(args, 0, stdout=None)
        with self.assertRaises(StagingGuardError):
            commit_and_push(Path("/repo/registry.json"), "m", strict_staging=True, run=odd)

    def test_legacy_default_never_inspects_the_index_by_name(self):
        run = _ScriptedRun(names=["unrelated.txt"])
        commit_and_push(Path("/repo/registry.json"), "m", run=run)
        self.assertFalse([c for c in run.calls if "--name-only" in c], "default behaviour unchanged")

    # ---- real git, through the pilot's mint_final
    def test_pilot_refuses_prestaged_file_before_mutation_reset_or_commit_and_preserves_it(self):
        mc = self.squash_merge_batch(95, proto.items_for(2, "b95"))
        clone = self.s.clone("a")
        (clone / "unrelated.txt").write_text("keep me\n", encoding="utf-8")
        proto.git(clone, "add", "unrelated.txt")
        reg_before = (clone / "registry.json").read_bytes()
        man_before = (clone / "manual_exhibitions.json").read_bytes()
        head_before = proto.git(clone, "rev-parse", "HEAD").stdout.strip()
        mints, remote_reg = self.mint_commits(), proto.git(self.s.bare, "show", "main:registry.json").stdout
        with self.assertRaisesRegex(StagingGuardError, "unrelated.txt"):
            proto.mint_final(clone, 95, proto.merge_record(95, mc))
        self.assertEqual(proto.git(clone, "diff", "--cached", "--name-only").stdout.split(), ["unrelated.txt"],
                         "the pre-staged file is preserved, still staged")
        self.assertEqual((clone / "unrelated.txt").read_text(encoding="utf-8"), "keep me\n")
        self.assertEqual((clone / "registry.json").read_bytes(), reg_before, "registry not mutated")
        self.assertEqual((clone / "manual_exhibitions.json").read_bytes(), man_before, "publication not mutated")
        self.assertEqual(proto.git(clone, "rev-parse", "HEAD").stdout.strip(), head_before, "no local commit")
        self.assertEqual(self.mint_commits(), mints, "no mint commit pushed")
        self.assertEqual(proto.git(self.s.bare, "show", "main:registry.json").stdout, remote_reg)

    def test_pilot_mint_still_works_on_a_clean_index_and_commits_exactly_two_files(self):
        mc = self.squash_merge_batch(96, proto.items_for(2, "b96"))
        proto.mint_final(self.s.clone("b"), 96, proto.merge_record(96, mc))
        self.assertEqual(self.files_in(self.tip()), ["manual_exhibitions.json", "registry.json"])

    def test_final_quiet_check_error_fails_closed_in_strict_mode_and_nothing_is_committed(self):
        for rc in (2, 128):
            with self.subTest(rc=rc):
                run = _ScriptedRun(names=[], staged_after_add=["registry.json"], quiet_rc=rc)
                with self.assertRaisesRegex(StagingGuardError, f"rc={rc}"):
                    commit_and_push(Path("/repo/registry.json"), "m", strict_staging=True, run=run)
                self.assertFalse([c for c in run.calls if c[:2] == ["git", "push"] or "commit" in c])

    def test_legacy_default_still_reads_the_same_error_as_has_changes_unchanged(self):
        run = _ScriptedRun(quiet_rc=128)
        out = commit_and_push(Path("/repo/registry.json"), "m", run=run)
        self.assertEqual(out["status"], "pushed", "legacy callers keep their old behaviour; only strict mode fails closed")

    def _install_failing_commit_hook(self, clone):
        hook = Path(clone) / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\necho refusing >&2\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)

    def test_git_commit_failure_with_own_paths_staged_is_a_refusal_not_a_retry(self):
        mc = self.squash_merge_batch(97, proto.items_for(2, "b97"))
        clone = self.s.clone("c")
        self._install_failing_commit_hook(clone)
        seen = []

        def recording_wrap(plain):
            def recording(args, check=False):
                seen.append(list(args))
                return plain(args, check=check)
            return recording
        mints = self.mint_commits()
        head_before = proto.git(clone, "rev-parse", "HEAD").stdout.strip()
        with self.assertRaises(StagingGuardError) as cm:
            proto.mint_final(clone, 97, proto.merge_record(97, mc), run_wrap=recording_wrap)
        self.assertIn("git commit failed", str(cm.exception))
        self.assertEqual(sorted(proto.git(clone, "diff", "--cached", "--name-only").stdout.split()),
                         ["manual_exhibitions.json", "registry.json"], "own staged paths are left exactly as they were")
        self.assertFalse([c for c in seen if c[:2] == ["git", "reset"] or c[:2] == ["git", "push"]], "no reset, no push")
        self.assertEqual(proto.git(clone, "rev-parse", "HEAD").stdout.strip(), head_before, "no commit")
        self.assertEqual(self.mint_commits(), mints)
        self.assertEqual(sum(c[:2] == ["git", "fetch"] for c in seen), 0, "not treated as a push race: no retry fetch")

    def test_rejected_push_is_the_only_retry_case_index_clean_local_commit_present(self):
        # the push-race retry itself is exercised end-to-end by FinalGapCheckTests (attempts == 2, rebased on the
        # racing commit); here: the guard must not turn that retry into a refusal.
        mc = self.squash_merge_batch(98, proto.items_for(2, "b98"))
        clone = self.s.clone("d")
        state = {"raced": False}

        def race_wrap(plain):
            def race_once(args, check=False):
                if args[:2] == ["git", "push"] and not state["raced"]:
                    state["raced"] = True
                    other = self.s.clone("racer")
                    (other / "racer.txt").write_text("x\n", encoding="utf-8")
                    proto.git(other, "add", "racer.txt")
                    proto.git(other, *proto.GIT_ID, "commit", "-m", "racing commit")
                    proto.git(other, "push")
                return plain(args, check=check)
            return race_once
        _, res = proto.mint_final(clone, 98, proto.merge_record(98, mc), run_wrap=race_wrap)
        self.assertEqual(res["attempts"], 2, "push rejected once -> exactly one retry, then success")
        self.assertEqual(self.files_in(self.tip()), ["manual_exhibitions.json", "registry.json"])

    files_in = proto.FinalGapCheckTests.files_in

    def setUp(self):  # same real-format seed FinalGapCheckTests uses (its setUp cannot be borrowed: zero-arg super())
        super().setUp()
        w = self.s.work
        proto.write_like_archive_job(w / "manual_exhibitions.json", {"generated": "2026-12-01T00:00:00+08:00",
                                     "exhibitions": [proto.ROW_UNRELATED, proto.ROW_ENDING]})
        proto.write_like_archive_job(w / "archive.json", {"exhibitions": [proto.ROW_ARCHIVED]})
        proto.git(w, "add", "manual_exhibitions.json", "archive.json")
        proto.git(w, *proto.GIT_ID, "commit", "-m", "real-format seed")
        proto.git(w, "push")


if __name__ == "__main__":
    unittest.main()
