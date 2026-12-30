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
from unittest import mock

from scripts.exhibition_identity_commit_with_retry import attempt_with_retry
from scripts.exhibition_identity_git_commit import (
    StagingGuardError, assert_worktree_clean, commit_and_push, worktree_changed_paths)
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

    # ---- owner GO 2026-12-13, fix 3: strict clean-worktree preflight (refuse, never discard)
    def _unrelated_tracked(self, clone):
        names = [n for n in proto.git(clone, "ls-files").stdout.split()
                 if n not in ("registry.json", "manual_exhibitions.json") and not n.startswith("submissions/")]
        self.assertTrue(names, "fixture needs a tracked unrelated file")
        return names[0]

    def _assert_refused_untouched(self, clone, pr, mc, needle, snapshot):
        mints = self.mint_commits()
        head = proto.git(clone, "rev-parse", "HEAD").stdout.strip()
        seen = []

        def rec(plain):
            def r(args, check=False):
                seen.append(list(args))
                return plain(args, check=check)
            return r
        with self.assertRaisesRegex(StagingGuardError, needle):
            proto.mint_final(clone, pr, proto.merge_record(pr, mc), run_wrap=rec)
        for path, content in snapshot.items():
            self.assertEqual((clone / path).read_bytes(), content, f"{path} must be preserved byte for byte")
        self.assertEqual(proto.git(clone, "rev-parse", "HEAD").stdout.strip(), head, "no commit")
        self.assertEqual(self.mint_commits(), mints, "nothing pushed")
        self.assertFalse([c for c in seen if c[:2] in (["git", "reset"], ["git", "push"], ["git", "add"])], seen)

    def test_attempt_with_retry_strict_refuses_a_dirty_worktree_before_any_fetch_or_mutation(self):
        seen = []

        def run(args, check=False):
            seen.append(list(args))
            out = " M other.txt\0" if args[:2] == ["git", "status"] else ""
            return subprocess.CompletedProcess(args, 0, stdout=out, stderr="")
        with mock.patch("scripts.exhibition_identity_commit_with_retry.transaction") as tx:
            with self.assertRaisesRegex(StagingGuardError, "other.txt"):
                attempt_with_retry(Path("/repo/registry.json"), lambda r: r, "m", strict_staging=True, run=run)
        tx.assert_not_called()
        self.assertFalse([c for c in seen if c[:2] in (["git", "fetch"], ["git", "reset"], ["git", "add"], ["git", "push"])])

    def test_unstaged_edit_to_unrelated_tracked_file_is_refused_and_preserved(self):
        clone = self.s.clone("w1")  # cloned BEFORE the merge: an unguarded `merge --ff-only` would move HEAD
        mc = self.squash_merge_batch(101, proto.items_for(2, "b101"))
        f = self._unrelated_tracked(clone)
        (clone / f).write_bytes((clone / f).read_bytes() + b"\nMY UNSAVED WORK\n")
        self._assert_refused_untouched(clone, 101, mc, f, {f: (clone / f).read_bytes()})

    def test_untracked_file_is_refused_and_preserved(self):
        clone = self.s.clone("w2")  # cloned BEFORE the merge: an unguarded `merge --ff-only` would move HEAD
        mc = self.squash_merge_batch(102, proto.items_for(2, "b102"))
        (clone / "notes.txt").write_text("precious\n", encoding="utf-8")
        self._assert_refused_untouched(clone, 102, mc, "notes.txt", {"notes.txt": b"precious\n"})

    def test_preexisting_unstaged_edit_to_the_registry_itself_is_refused(self):
        mc = self.squash_merge_batch(103, proto.items_for(2, "b103"))
        clone = self.s.clone("w3")
        reg = clone / "registry.json"
        reg.write_bytes(reg.read_bytes() + b"\n")
        self._assert_refused_untouched(clone, 103, mc, "registry.json", {"registry.json": reg.read_bytes()})

    def test_leftover_transaction_sidecars_do_not_cause_a_false_refusal(self):
        mc = self.squash_merge_batch(104, proto.items_for(2, "b104"))
        clone = self.s.clone("w4")
        proto.mint_final(clone, 104, proto.merge_record(104, mc))
        left = sorted(proto.git(clone, "ls-files", "--others", "--exclude-standard").stdout.split())
        self.assertEqual(left, ["registry.json.backup", "registry.json.lock"], "the real transaction leaves these untracked")
        mc2 = self.squash_merge_batch(106, proto.items_for(2, "b106"))
        proto.mint_final(clone, 106, proto.merge_record(106, mc2))  # must NOT refuse on its own sidecars
        self.assertEqual(self.files_in(self.tip()), ["manual_exhibitions.json", "registry.json"])

    def test_dirty_file_appearing_between_attempts_makes_the_retry_refuse_and_keeps_the_file(self):
        mc = self.squash_merge_batch(105, proto.items_for(2, "b105"))
        clone = self.s.clone("w5")
        state, seen = {"raced": False}, []

        def wrap(plain):
            def r(args, check=False):
                seen.append(list(args))
                if args[:2] == ["git", "push"] and not state["raced"]:
                    state["raced"] = True
                    other = self.s.clone("racer5")
                    (other / "racer.txt").write_text("x\n", encoding="utf-8")
                    proto.git(other, "add", "racer.txt")
                    proto.git(other, *proto.GIT_ID, "commit", "-m", "racing commit")
                    proto.git(other, "push")
                    (clone / "late.txt").write_text("appeared while pushing\n", encoding="utf-8")
                return plain(args, check=check)
            return r
        mints = self.mint_commits()
        with self.assertRaisesRegex(StagingGuardError, "late.txt"):
            proto.mint_final(clone, 105, proto.merge_record(105, mc), run_wrap=wrap)
        self.assertEqual((clone / "late.txt").read_text(encoding="utf-8"), "appeared while pushing\n")
        self.assertFalse([c for c in seen if c[:2] == ["git", "reset"]], "reset --hard must never run")
        self.assertEqual(self.mint_commits(), mints, "the rejected mint never landed")

    def test_worktree_status_failure_fails_closed_and_parser_handles_renames(self):
        bad = lambda args, check=False: subprocess.CompletedProcess(args, 128, stdout="", stderr="fatal")
        with self.assertRaises(StagingGuardError):
            assert_worktree_clean(bad)
        odd = lambda args, check=False: subprocess.CompletedProcess(args, 0, stdout=None)
        with self.assertRaises(StagingGuardError):
            assert_worktree_clean(odd)
        junk = lambda args, check=False: subprocess.CompletedProcess(args, 0, stdout="x\0")
        with self.assertRaises(StagingGuardError):
            worktree_changed_paths(junk)
        ren = lambda args, check=False: subprocess.CompletedProcess(args, 0, stdout="R  new.txt\0old.txt\0?? u.txt\0")
        self.assertEqual(worktree_changed_paths(ren), ["new.txt", "old.txt", "u.txt"])
        clean = lambda args, check=False: subprocess.CompletedProcess(args, 0, stdout="")
        assert_worktree_clean(clean)

    def test_legacy_default_never_runs_git_status(self):
        seen = []

        def run(args, check=False):
            seen.append(list(args))
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")
        with mock.patch("scripts.exhibition_identity_commit_with_retry.transaction", return_value=[]):
            attempt_with_retry(Path("/repo/registry.json"), lambda r: r, "m", run=run)
        self.assertFalse([c for c in seen if c[:2] == ["git", "status"]], "legacy path must not call git status")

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
