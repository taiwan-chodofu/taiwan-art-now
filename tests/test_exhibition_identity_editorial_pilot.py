"""Tests for scripts/exhibition_identity_editorial_pilot.py (pilot tool).

SCRATCH ONLY: every repository is a disposable bare remote + clones under
tempfile.TemporaryDirectory(), built with the reviewed prototype's Scratch /
merge_pr / fake_public_api helpers. Nothing touches the network or GitHub.
The real registry, manual and archive files are only READ (byte-compared).
"""
import ast
import contextlib
import hashlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timezone
from pathlib import Path

from scripts import exhibition_identity_editorial_pilot as pilot
from scripts.exhibition_identity_dry_run_pipeline import _ambiguous_push_once
from scripts.exhibition_identity_lifecycle import LikelyDuplicateRequiresReviewError
from tests import test_exhibition_identity_editorial_approval_verification as proto
from tests.test_exhibition_identity_scratch_pilot import REAL_REGISTRY_PATH

git = proto.git
ROOT = REAL_REGISTRY_PATH.parent
REAL_ARCHIVE_PATH = ROOT / "archive.json"
_REAL_ARCHIVE_BYTES_AT_IMPORT = REAL_ARCHIVE_PATH.read_bytes()
NOON = datetime(2026, 12, 10, 3, 0, tzinfo=timezone.utc)
OWNER = dict(owner="owner-login", repo_name="repo")


def tree_digest(path):
    """sha256 over every file under path INCLUDING .git (refs, index, objects)."""
    h = hashlib.sha256()
    for p in sorted(Path(path).rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(path)).encode() + b"\0" + p.read_bytes())
    return h.hexdigest()


class _PilotBase(proto._Guard):
    merge_pr = proto.OwnerDecisionTests.merge_pr
    archive_job = proto.FinalGapCheckTests.archive_job
    tip = proto.FinalGapCheckTests.tip
    at = proto.FinalGapCheckTests.at
    files_in = proto.FinalGapCheckTests.files_in
    mint_commits = proto.FinalGapCheckTests.mint_commits
    assert_real_invariant_every_commit = proto.FinalGapCheckTests.assert_real_invariant_every_commit
    assert_mint_commits_two_files_archive_untouched_pure_append = \
        proto.FinalGapCheckTests.assert_mint_commits_two_files_archive_untouched_pure_append
    key3 = staticmethod(proto.DuplicateDiffGuardWiringTests.key3)

    def setUp(self):
        super().setUp()
        proto._seed_real_format(self.s.work)

    def tearDown(self):
        super().tearDown()
        self.assertEqual(REAL_ARCHIVE_PATH.read_bytes(), _REAL_ARCHIVE_BYTES_AT_IMPORT)

    def merged(self, pr, items, method="squash", **api):
        path = f"{proto.PENDING_DIR}batch-{pr}.json"
        mc, head = self.merge_pr(pr, [{path: items}], method)
        clone = self.s.clone(f"c{pr}-{os.urandom(3).hex()}")
        return clone, clone / path, proto.fake_public_api(mc=mc, head=head, pr_number=pr, **api), mc

    def checks(self, report):
        return {c["check"]: c["ok"] for c in report["checks"]}

    def assert_zero_action(self, exc, fn):
        mints, reg = self.mint_commits(), git(self.s.bare, "show", "main:registry.json").stdout
        with self.assertRaises(exc) as cm:
            fn()
        self.assertEqual(self.mint_commits(), mints, "no mint commit may be pushed")
        self.assertEqual(git(self.s.bare, "show", "main:registry.json").stdout, reg, "remote registry unchanged")
        return cm.exception


class PreflightTests(_PilotBase):
    def test_ready_preflight_reports_binding_and_is_strictly_read_only(self):
        items = proto.items_for(2, "p500")
        clone, bfile, fetch, mc = self.merged(500, items)
        before = tree_digest(clone)
        report = pilot.preflight(clone, 500, bfile, fetch, now_utc=NOON, **OWNER)
        self.assertEqual(tree_digest(clone), before, "preflight writes nothing, not even under .git")
        self.assertTrue(report["ready"], pilot.render(report))
        b = report["binding"]
        self.assertEqual(b["batch_sha256"], proto.batch_sha256("github_pr:500", items))
        self.assertEqual(b["batch_blob"], git(clone, "rev-parse", f"{mc}:{proto.PENDING_DIR}batch-500.json").stdout.strip())
        self.assertEqual((b["merge_commit"], b["items"]), (mc, 2))
        self.assertEqual(report["would_mint"], {"new_ids": 2, "already_minted": 0})
        self.assertEqual(report["merge_record"]["permission_basis"], "public-api:owner-of-user-repo")
        self.assertFalse([p for p in fetch.calls if "collaborators" in p])
        self.assertEqual((report["duplicates"], report["warnings"]), ([], []))
        self.assertEqual(self.mint_commits(), [])

    def test_fuzzy_candidate_fails_closed_with_or_without_confirmation(self):
        fuzzy = self.key3(proto.ROW_UNRELATED, title_zh="無関係の現行展。")
        for pr, item in ((501, {"key": "01", "payload": fuzzy}),
                         (502, {"key": "01", "payload": fuzzy, "duplicate_review_confirmed": True})):
            clone, bfile, fetch, _ = self.merged(pr, [item])
            report = pilot.preflight(clone, pr, bfile, fetch, now_utc=NOON, **OWNER)
            c = self.checks(report)
            self.assertFalse(report["ready"])
            self.assertFalse(c["no_duplicate_candidates"])
            self.assertEqual(c["duplicate_override_evidence"], pr == 501, "confirmation without sources is refused")
            self.assertIn("DIFFERS           title_zh:", report["duplicates"][0]["text"])
            self.assertEqual(report["duplicates"][0]["file"], "manual_exhibitions.json")

    def test_registry_and_archive_candidates_are_reported_with_diff(self):
        seed = next(iter(self.s.seed_records.values()))
        items = [{"key": "01", "payload": self.key3(seed)}, {"key": "02", "payload": self.key3(proto.ROW_ARCHIVED)}]
        clone, bfile, fetch, _ = self.merged(503, items)
        report = pilot.preflight(clone, 503, bfile, fetch, now_utc=NOON, **OWNER)
        self.assertFalse(report["ready"])
        self.assertEqual(sorted((e["key"], e["file"], e["label"]) for e in report["duplicates"]),
                         [("01", "registry", "exact_match_candidate"), ("02", "archive.json", "exact_match_candidate")])
        self.assertFalse(self.checks(report)["in_memory_mint_dry_run"], "the real mutation also refuses")

    def test_given_batch_file_must_be_the_reviewed_blob(self):
        clone, bfile, fetch, _ = self.merged(504, proto.items_for(1, "p504"))
        with tempfile.TemporaryDirectory() as d:
            for other in (Path(d) / "copy.json", Path(d) / "edited.json"):
                data = bfile.read_bytes() if other.name == "copy.json" else bfile.read_bytes().replace(b"p504", b"p999")
                other.write_bytes(data)
                report = pilot.preflight(clone, 504, other, fetch, now_utc=NOON, **OWNER)
                self.assertFalse(self.checks(report)["given_batch_file_is_the_reviewed_blob"], other.name)
                self.assertFalse(report["ready"])

    def test_rebase_merge_and_stale_batch_fail_closed(self):
        pr = 505
        mc, head = self.merge_pr(pr, [{f"{proto.PENDING_DIR}batch-505a.json": proto.items_for(1, "a")},
                                      {f"{proto.PENDING_DIR}batch-505b.json": proto.items_for(1, "b")}], "rebase")
        clone = self.s.clone("c505")
        report = pilot.preflight(clone, pr, clone / f"{proto.PENDING_DIR}batch-505b.json",
                                 proto.fake_public_api(mc=mc, head=head, pr_number=pr), now_utc=NOON, **OWNER)
        self.assertEqual(self.checks(report)["merge_method"], False)
        self.assertIn("RebaseMergeRejected", next(c["detail"] for c in report["checks"] if c["check"] == "merge_method"))
        self.assertFalse(report["ready"])

        clone, bfile, fetch, _ = self.merged(506, proto.items_for(1, "p506"))
        git(clone, "rm", "-q", f"{proto.PENDING_DIR}batch-506.json")
        git(clone, *proto.GIT_ID, "commit", "-m", "retire 506")
        git(clone, "push")
        report = pilot.preflight(clone, 506, bfile, fetch, now_utc=NOON, **OWNER)
        self.assertFalse(self.checks(report)["merge_binding_on_main"])
        self.assertFalse(report["ready"])

    def test_untrusted_or_unavailable_merge_evidence_fails_closed(self):
        path = f"{proto.PENDING_DIR}batch-507.json"
        mc, head = self.merge_pr(507, [{path: proto.items_for(1, "p507")}], "squash")
        clone = self.s.clone("c507")
        collaborator = {"login": "helper", "id": 2002, "type": "User"}
        for over in ({"merger": collaborator}, {"private": True}, {"verified": False},
                     {"fail_path": "/repos/owner-login/repo/pulls/507"}, {"merged": False}):
            with self.subTest(over=over):
                fetch = proto.fake_public_api(mc=mc, head=head, pr_number=507, **over)
                report = pilot.preflight(clone, 507, clone / path, fetch, now_utc=NOON, **OWNER)
                self.assertFalse(report["ready"])
                self.assertFalse(self.checks(report)["merge_evidence_public_api"])
                self.assertIsNone(report["binding"])

    def test_archive_window_warning_is_reported_but_not_blocking(self):
        clone, bfile, fetch, _ = self.merged(508, proto.items_for(1, "p508"))
        report = pilot.preflight(clone, 508, bfile, fetch, now_utc=datetime(2026, 12, 10, 16, 50, tzinfo=timezone.utc),
                                 **OWNER)
        self.assertTrue(report["ready"])
        self.assertEqual(len(report["warnings"]), 1)
        self.assertIn("archive window", report["warnings"][0])

    def test_malformed_manual_exhibitions_file_fails_closed_not_crashes(self):
        # 3d: duplicate_guard_report()/_rows() reading a malformed manual_exhibitions.json must
        # become a reported, blocking FAILED check -- never an uncaught exception out of preflight(),
        # and never a silent "no duplicates" result that hides the real problem.
        clone, bfile, fetch, _ = self.merged(509, proto.items_for(1, "p509"))
        (clone / "manual_exhibitions.json").write_text("{not valid json", encoding="utf-8")
        report = pilot.preflight(clone, 509, bfile, fetch, now_utc=NOON, **OWNER)
        self.assertFalse(report["ready"])
        checks = self.checks(report)
        self.assertIn(False, (checks.get("duplicate_candidates_scan"), checks.get("duplicate_source_files_readable")))
        rendered = pilot.render(report)  # must not raise either
        self.assertIn("FAIL", rendered)

    def test_render_never_raises_even_on_a_malformed_report(self):
        # 3d: render() is what shows the user WHY something is blocked; it must degrade to a
        # labeled fallback rather than crash and hide the real diagnostic in a traceback.
        broken = {"pr": 1, "ready": False, "checks": "not a list", "binding": None, "duplicates": [],
                  "warnings": []}
        out = pilot.render(broken)
        self.assertIn("render FAILED", out)
        self.assertIn("fail-closed", out)


class MintTests(_PilotBase):
    def mint(self, clone, pr, bfile, fetch, **kw):
        kw.setdefault("confirm_disposable", True)
        return pilot.mint(clone, pr, bfile, fetch, now_utc=NOON, **OWNER, **kw)

    def test_mint_two_file_commit_message_ids_preserved_and_replay_is_noop(self):
        seed_ids = set(self.s.seed_records)
        archive_before = git(self.s.bare, "show", "main:archive.json").stdout
        clone, bfile, fetch, mc = self.merged(600, proto.items_for(3, "p600"))
        out = self.mint(clone, 600, bfile, fetch)
        self.assertEqual((out["status"], len(set(out["exhibition_ids"]))), ("pushed", 3))
        tip = self.tip()
        self.assertEqual(self.files_in(tip), ["manual_exhibitions.json", "registry.json"])
        self.assertEqual(git(self.s.bare, "show", "main:archive.json").stdout, archive_before)
        body = git(self.s.bare, "log", "-1", "--format=%B", tip).stdout
        for line in (f"merge_commit_sha: {mc}", "merge_method: squash", f"batch_sha256: {out['binding']['batch_sha256']}"):
            self.assertIn(line, body)
        reg, _ = self.s.remote_state()
        self.assertLessEqual(seed_ids, {r["exhibition_id"] for r in reg}, "existing IDs preserved")
        self.assert_mint_commits_two_files_archive_untouched_pure_append()
        self.assert_real_invariant_every_commit()
        replay = self.mint(self.s.clone("again"), 600, self.s.d / "again" / bfile.relative_to(clone), fetch)
        self.assertEqual((replay["status"], self.tip()), ("no_changes", tip))
        self.assertEqual(sorted(replay["exhibition_ids"]), sorted(out["exhibition_ids"]), "immutable per-item IDs")
        post = pilot.preflight(self.s.clone("post"), 600, self.s.d / "post" / bfile.relative_to(clone), fetch,
                               now_utc=NOON, **OWNER)
        self.assertEqual(post["would_mint"], {"new_ids": 0, "already_minted": 3})

    def test_mint_refuses_anything_not_a_disposable_scratch_repo(self):
        clone, bfile, fetch, _ = self.merged(601, proto.items_for(1, "p601"))
        rel = bfile.relative_to(clone)
        exc = self.assert_zero_action(pilot.PilotRefused, lambda: self.mint(clone, 601, bfile, fetch,
                                                                            confirm_disposable=False))
        self.assertIn("--confirm-disposable-scratch-repo", str(exc))
        exc = self.assert_zero_action(pilot.PilotRefused, lambda: self.mint(ROOT, 601, ROOT / rel, fetch))
        self.assertIn("code checkout", str(exc))
        looks_real = self.s.clone("looks-real")
        (looks_real / ".github").mkdir()
        exc = self.assert_zero_action(pilot.PilotRefused, lambda: self.mint(looks_real, 601, looks_real / rel, fetch))
        self.assertIn("real repository layout", str(exc))
        remote = self.s.clone("github-remote")
        git(remote, "remote", "set-url", "--push", "origin", "https://github.invalid/scratch/never.git")  # unroutable on purpose
        exc = self.assert_zero_action(pilot.PilotRefused, lambda: self.mint(remote, 601, remote / rel, fetch))
        self.assertIn("not a local disposable bare repository", str(exc))
        self.assertTrue(pilot.preflight(remote, 601, remote / rel, fetch, now_utc=NOON, **OWNER)["ready"],
                        "control: the same clone passes preflight, so the refusal above is the guard's")

    def test_mint_refuses_when_remote_itself_resolves_to_real_layout(self):
        # 3f: before this fix, _require_disposable only checked --repo itself for looking like the
        # real repository; a remote path that ALSO looked real (or pointed back at the code
        # checkout) was never checked. Give the bare remote a ".github" dir and confirm it's caught.
        clone, bfile, fetch, _ = self.merged(620, proto.items_for(1, "p620"))
        remotes = [l.split() for l in git(clone, "remote", "-v").stdout.splitlines() if l.strip()]
        bare_path = Path(remotes[0][1])
        (bare_path / ".github").mkdir()
        try:
            exc = self.assert_zero_action(pilot.PilotRefused, lambda: self.mint(clone, 620, bfile, fetch))
            self.assertIn("real repository layout", str(exc))
            self.assertIn("remote", str(exc))
        finally:
            (bare_path / ".github").rmdir()

    def test_require_disposable_resolves_relative_remote_against_checkout_not_cwd(self):
        # correction round 3, item 5: a relative remote URL is relative to the checkout git ran in,
        # NOT to whatever directory this Python process happens to have as its CWD. Resolving against
        # CWD by mistake would make this relative remote -- which genuinely IS the disposable bare
        # repo -- look like it doesn't exist (or, worse, coincidentally resolve to some unrelated
        # directory under the process's actual CWD). All remotes here are disposable scratch
        # directories created by the test fixture; nothing touches a real network remote.
        clone, bfile, fetch, _ = self.merged(650, proto.items_for(1, "p650"))
        fetch_url = [l.split()[1] for l in git(clone, "remote", "-v").stdout.splitlines() if "(fetch)" in l][0]
        rel = os.path.relpath(fetch_url, clone)
        self.assertFalse(Path(rel).is_absolute(), "sanity: the remote really is being set to a relative path")
        git(clone, "remote", "set-url", "origin", rel)
        git(clone, "remote", "set-url", "--push", "origin", rel)
        self.assertNotEqual(Path.cwd().resolve(), Path(clone).resolve(),
                            "sanity: CWD is not the checkout, so a CWD-relative resolve would miss")
        pilot._require_disposable(clone)  # must not raise

    def test_require_disposable_refuses_non_bare_remote_directory(self):
        # correction round 3, item 5: a remote URL that resolves to an existing LOCAL directory
        # which is NOT itself a bare git repository (e.g. a plain, unrelated directory) must be
        # refused, even though it passes the earlier "local path, not a URL-looking string" check
        # and the real-repository-layout-marker check.
        clone, bfile, fetch, _ = self.merged(651, proto.items_for(1, "p651"))
        not_a_repo = self.s.d / "plain-directory-not-a-git-repo"
        not_a_repo.mkdir()
        git(clone, "remote", "set-url", "origin", str(not_a_repo))
        git(clone, "remote", "set-url", "--push", "origin", str(not_a_repo))
        with self.assertRaises(pilot.PilotRefused) as cm:
            pilot._require_disposable(clone)
        self.assertIn("bare git repository", str(cm.exception))

    def test_require_disposable_refuses_insteadof_rewrite_rule(self):
        # correction round 3, item 5: a `url.<base>.insteadOf`/`pushInsteadOf` rewrite rule in the
        # checkout's OWN local git config can silently redirect a push to a completely different URL
        # than the one `git remote -v` reports, no matter how carefully that reported URL is
        # checked. No real/network URL is ever used here -- both sides of the rule are made-up,
        # unroutable strings purely to exercise the presence check.
        clone, bfile, fetch, _ = self.merged(652, proto.items_for(1, "p652"))
        pilot._require_disposable(clone)  # control: passes before any rewrite rule exists
        git(clone, "config", "--local", "url.https://also-not-a-real-remote.invalid/.insteadOf",
            "https://not-a-real-remote.invalid/")
        try:
            with self.assertRaises(pilot.PilotRefused) as cm:
                pilot._require_disposable(clone)
            self.assertIn("insteadOf", str(cm.exception))
        finally:
            git(clone, "config", "--local", "--unset",
                "url.https://also-not-a-real-remote.invalid/.insteadOf")
        pilot._require_disposable(clone)  # control: passes again once the rewrite rule is gone
        git(clone, "config", "--local", "url.https://also-not-a-real-remote.invalid/.pushInsteadOf",
            "https://not-a-real-remote.invalid/")
        try:
            with self.assertRaises(pilot.PilotRefused) as cm:
                pilot._require_disposable(clone)
            self.assertIn("insteadOf", str(cm.exception))
        finally:
            git(clone, "config", "--local", "--unset",
                "url.https://also-not-a-real-remote.invalid/.pushInsteadOf")

    def test_mint_refuses_when_preflight_is_blocked_fuzzy_even_if_confirmed(self):
        item = {"key": "01", "payload": self.key3(proto.ROW_UNRELATED, title_zh="無関係の現行展。"),
                "duplicate_review_confirmed": True}
        clone, bfile, fetch, _ = self.merged(602, [item])
        exc = self.assert_zero_action(pilot.PilotRefused, lambda: self.mint(clone, 602, bfile, fetch))
        self.assertIn("duplicate_override_evidence", str(exc))
        self.assertIn("duplicate_review_sources is missing", str(exc))
        self.assertEqual(proto.git(clone, "status", "--porcelain").stdout, "", "nothing written locally either")

    def test_gap1_batch_retired_on_main_mid_retry_fails_closed(self):
        clone, bfile, fetch, _ = self.merged(603, proto.items_for(1, "p603"))

        def retire():
            r = self.s.clone("retire")
            git(r, "rm", "-q", f"{proto.PENDING_DIR}batch-603.json")
            git(r, *proto.GIT_ID, "commit", "-m", "retire 603")
            git(r, "push")
        self.assert_zero_action(proto.StaleApproval, lambda: self.mint(
            clone, 603, bfile, fetch, run_wrap=proto.before_first_push(retire)))

    def test_archive_job_racing_the_push_is_rebased_on_and_preserved(self):
        clone, bfile, fetch, _ = self.merged(604, proto.items_for(2, "p604"))
        bot = {}

        def race():
            c, push = self.archive_job("bot")
            self.assertEqual(push.returncode, 0)
            bot["sha"] = git(c, "rev-parse", "HEAD").stdout.strip()
        out = self.mint(clone, 604, bfile, fetch, run_wrap=proto.before_first_push(race))
        self.assertEqual((out["status"], out["attempts"], out["bases"][1]), ("pushed", 2, bot["sha"]))
        self.assertEqual(git(self.s.bare, "show", "main:archive.json").stdout,
                         git(self.s.bare, "show", f"{bot['sha']}:archive.json").stdout)
        self.assert_mint_commits_two_files_archive_untouched_pure_append()
        self.assert_real_invariant_every_commit()

    def test_ambiguous_push_that_landed_is_resolved_idempotently_and_verified(self):
        clone, bfile, fetch, _ = self.merged(605, proto.items_for(2, "p605"))
        out = self.mint(clone, 605, bfile, fetch, run_wrap=_ambiguous_push_once)
        self.assertEqual((out["status"], out["attempts"]), ("no_changes", 2))
        self.assertEqual(len(self.mint_commits()), 1, "exactly one mint commit")
        self.assert_real_invariant_every_commit()

    def test_push_outcome_confirmed_absent_after_all_attempts_fails_closed(self):
        # 3e: when the push command itself errors on every attempt AND nothing actually landed,
        # the message must say so is CONFIRMED (not a generic "unresolved"), because this tool
        # independently re-checks origin/main rather than assuming either outcome.
        clone, bfile, fetch, _ = self.merged(606, proto.items_for(1, "p606"))

        def never_push(run):
            def wrapped(args, check=False):
                if args[:2] == ["git", "push"]:
                    raise subprocess.CalledProcessError(1, args, "", "simulated: connection lost")
                return run(args, check=check)
            return wrapped
        exc = self.assert_zero_action(pilot.PilotRefused, lambda: self.mint(
            clone, 606, bfile, fetch, run_wrap=never_push, max_attempts=2))
        self.assertIn("push outcome CONFIRMED: nothing was pushed", str(exc))

    def test_push_outcome_unknown_when_remote_recheck_itself_fails(self):
        # 3e: if the push errors AND the post-failure re-check of origin/main also can't be
        # trusted (here: simulated as a read failure), the result must say UNKNOWN -- never
        # silently treated as "nothing pushed" -- and must not trigger any automatic retry.
        clone, bfile, fetch, _ = self.merged(610, proto.items_for(1, "p610"))

        def never_push(run):
            def wrapped(args, check=False):
                if args[:2] == ["git", "push"]:
                    raise subprocess.CalledProcessError(1, args, "", "simulated: connection lost")
                return run(args, check=check)
            return wrapped
        with mock.patch.object(pilot, "_remote_mint_status", return_value=("unknown", "simulated recheck failure")):
            exc = self.assert_zero_action(pilot.PilotRefused, lambda: self.mint(
                clone, 610, bfile, fetch, run_wrap=never_push, max_attempts=2))
        self.assertIn("push outcome UNKNOWN", str(exc))
        self.assertIn("do NOT retry automatically", str(exc))
        self.assertIn("simulated recheck failure", str(exc))

    def test_push_reported_failed_but_actually_landed_is_reported_as_success(self):
        # 3e: a push command can report an error (e.g. connection dropped after the server
        # accepted it) even though the batch genuinely landed. If an independent re-check of
        # origin/main confirms it is really there, this must be reported as success, not as a
        # failure the caller has to manually sort out.
        clone, bfile, fetch, _ = self.merged(611, proto.items_for(1, "p611"))

        def never_push(run):
            def wrapped(args, check=False):
                if args[:2] == ["git", "push"]:
                    raise subprocess.CalledProcessError(1, args, "", "simulated: connection lost")
                return run(args, check=check)
            return wrapped
        fake_record = [dict(proto.items_for(1, "p611")[0]["payload"], exhibition_id="ex-fake-1")]
        with mock.patch.object(pilot, "_remote_mint_status", return_value=("present", fake_record)):
            out = self.mint(clone, 611, bfile, fetch, run_wrap=never_push, max_attempts=2)
        self.assertEqual((out["status"], out["exhibition_ids"]), ("pushed", ["ex-fake-1"]))

    def test_remote_changed_right_after_push_fails_post_verification(self):
        clone, bfile, fetch, _ = self.merged(609, proto.items_for(1, "p609"))

        def unpublish_after_push(run):
            def wrapped(args, check=False):
                result = run(args, check=check)
                if args[:2] == ["git", "push"] and result.returncode == 0:
                    e = self.s.clone("unpublisher")
                    doc = json.loads((e / "manual_exhibitions.json").read_text(encoding="utf-8"))
                    doc["exhibitions"] = [r for r in doc["exhibitions"] if not r.get("exhibition_id")]
                    proto.write_like_archive_job(e / "manual_exhibitions.json", doc)
                    git(e, *proto.GIT_ID, "commit", "-am", "someone drops the minted row")
                    git(e, "push")
                return result
            return wrapped
        with self.assertRaises(pilot.PilotRefused) as cm:
            self.mint(clone, 609, bfile, fetch, run_wrap=unpublish_after_push)
        self.assertIn("post-push verification", str(cm.exception))

    def test_duplicate_published_mid_race_fails_closed(self):
        payload = {"museum": "n7", "title_zh": "競合中に公開", "dates": "2027.05.01 - 2027.06.01", "link": "https://example.org/fixture", "added_at": "2026-12-01T00:00:00+09:00"}
        clone, bfile, fetch, _ = self.merged(607, [{"key": "01", "payload": payload}])

        def race():
            e = self.s.clone("editor")
            doc = json.loads((e / "manual_exhibitions.json").read_text(encoding="utf-8"))
            doc["exhibitions"].append(dict(payload))
            proto.write_like_archive_job(e / "manual_exhibitions.json", doc)
            git(e, *proto.GIT_ID, "commit", "-am", "A0 publishes the same exhibition")
            git(e, "push")
        self.assert_zero_action(proto.UnregisteredDuplicateRefused, lambda: self.mint(
            clone, 607, bfile, fetch, run_wrap=proto.before_first_push(race)))

    def test_fuzzy_published_mid_race_fails_closed(self):
        payload = {"museum": "n8", "title_zh": "競合中の類似展", "dates": "2027.05.01 - 2027.06.01", "link": "https://example.org/fixture", "added_at": "2026-12-01T00:00:00+09:00"}
        clone, bfile, fetch, _ = self.merged(608, [{"key": "01", "payload": payload}])

        def race():
            e = self.s.clone("editor")
            doc = json.loads((e / "manual_exhibitions.json").read_text(encoding="utf-8"))
            doc["exhibitions"].append(dict(payload, title_zh="競合中の類似展。"))
            proto.write_like_archive_job(e / "manual_exhibitions.json", doc)
            git(e, *proto.GIT_ID, "commit", "-am", "A0 publishes a near-identical exhibition")
            git(e, "push")
        self.assert_zero_action(LikelyDuplicateRequiresReviewError, lambda: self.mint(
            clone, 608, bfile, fetch, run_wrap=proto.before_first_push(race)))


class CliAndFetchTests(_PilotBase):
    def fixture(self, fetch, pr, mc, d):
        paths = ["/repos/owner-login/repo", f"/repos/owner-login/repo/pulls/{pr}",
                 f"/repos/owner-login/repo/issues/{pr}/events", f"/repos/owner-login/repo/commits/{mc}"]
        f = Path(d) / "fixture.json"
        f.write_text(json.dumps({p: fetch(p) for p in paths}), encoding="utf-8")
        return str(f)

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = pilot.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_cli_preflight_exit_codes_and_mint_requires_flag_and_override_is_refused(self):
        clone, bfile, fetch, mc = self.merged(700, proto.items_for(1, "p700"))
        with tempfile.TemporaryDirectory() as d:
            fx = self.fixture(fetch, 700, mc, d)
            base = ["--repo", str(clone), "--pr", "700", "--batch-file", str(bfile), "--owner", "owner-login",
                    "--repo-name", "repo", "--public-api-fixture", fx]
            before = tree_digest(clone)
            code, out, _ = self.run_cli(*base)
            self.assertEqual(tree_digest(clone), before)
            self.assertEqual(code, 0, out)
            self.assertIn("READY", out.splitlines()[0])
            code, out, _ = self.run_cli(*base[:3], "699", *base[4:])
            self.assertEqual(code, 2)
            self.assertIn("BLOCKED", out)
            code, _, err = self.run_cli("mint", *base)
            self.assertEqual(code, 2)
            self.assertIn("--confirm-disposable-scratch-repo", err)
            code, _, err = self.run_cli("mint", *base, "--allow-fuzzy-duplicate-override",
                                        "--confirm-disposable-scratch-repo")
            self.assertEqual(code, 3)
            self.assertEqual(self.mint_commits(), [])
            code, out, _ = self.run_cli("mint", *base, "--confirm-disposable-scratch-repo")
            self.assertEqual(code, 0, out)
            self.assertEqual(len(self.mint_commits()), 1)

    def test_live_fetch_is_unauthenticated_and_refuses_pagination(self):
        seen = []

        class Resp:
            def __init__(self, link):
                self.headers = {"Link": link}

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b"[]"

        def opener(link):
            def _open(req, timeout):
                seen.append(req)
                return Resp(link)
            return _open
        os.environ["GITHUB_TOKEN"] = "must-not-be-used"
        try:
            self.assertEqual(pilot.live_public_fetch("/repos/o/r/issues/1/events", opener=opener("")), [])
        finally:
            del os.environ["GITHUB_TOKEN"]
        req = seen[0]
        self.assertEqual(req.full_url, "https://api.github.com/repos/o/r/issues/1/events?per_page=100")
        self.assertNotIn("authorization", {k.lower() for k in req.headers})
        self.assertEqual(req.get_method(), "GET")
        with self.assertRaises(proto.PublicApiUnavailable):
            pilot.live_public_fetch("/repos/o/r/issues/1/events", opener=opener('<x?page=2>; rel="next"'))


class NotWiredTests(unittest.TestCase):
    def test_not_referenced_by_any_production_entrypoint_or_workflow(self):
        targets = sorted((ROOT / ".github" / "workflows").glob("*.yml")) + [
            ROOT / "app.py", ROOT / "sync_exhibition_identity_registry.py"]
        for t in targets:
            self.assertNotIn("editorial_pilot", t.read_text(encoding="utf-8"), t.name)

    def test_writer_retired_untouched_and_never_referenced_by_the_tool(self):
        src = (ROOT / "sync_exhibition_identity_registry.py").read_text(encoding="utf-8")
        self.assertIn("\nWRITER_RETIRED = True\n", src)
        tree = ast.parse(Path(pilot.__file__).read_text(encoding="utf-8"))
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
                {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        imported = {a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names} | \
                   {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertNotIn("WRITER_RETIRED", names)
        self.assertFalse([m for m in imported if m and "sync_exhibition_identity_registry" in m])

    def test_fuzzy_override_only_under_the_official_source_evidence_policy(self):
        self.assertIs(pilot.FUZZY_DUPLICATE_OVERRIDE_ENABLED, True)
        self.assertEqual(pilot.FUZZY_DUPLICATE_OVERRIDE_POLICY, "official-source-evidence-required")
        self.assertEqual(pilot.SOURCE_ROLES, ("official", "reference"))


# ---------------------------------------------------------------- owner decision 2026-12-11 (doc section 17)
MUSEUMS_FIXTURE = {"museums": [
    {"id": "u1", "url": "https://www.facebook.com/u1space"},
    {"id": "u2", "url": None},
    {"id": "a1", "url": "https://a1-gallery.example.tw/"},
    {"id": "agg", "url": "https://artemperor.tw/tidbits/1"},
    {"id": "pp", "url": "https://www.facebook.com/profile.php?id=123"},
    {"id": "fbroot", "url": "https://www.facebook.com/"},
    {"id": "ig1", "url": "https://www.instagram.com/ig1space/"},
    {"id": "fbp", "url": "https://www.facebook.com/p/Some-Venue-100070045041049/"},
    {"id": "rv", "url": "https://www.facebook.com/RealVenue"},
]}
FB_OFFICIAL = {"url": "https://www.facebook.com/u1space/posts/999", "role": "official"}
REFERENCE = {"url": "https://artemperor.tw/tidbits/555", "role": "reference"}


def fuzzy_item(museum_row=proto.ROW_UNRELATED, **extra):
    title = museum_row["title_zh"] + "。"
    return dict({"key": "01", "payload": proto.DuplicateDiffGuardWiringTests.key3(museum_row, title_zh=title)}, **extra)


class OverrideEvidenceUnitTests(unittest.TestCase):
    def setUp(self):
        self.urls = {m["id"]: m["url"] for m in MUSEUMS_FIXTURE["museums"]}

    def ok(self, item):
        return pilot.validate_override_evidence(item, self.urls)

    def refused(self, item, needle, urls="default"):
        with self.assertRaises(pilot.OverrideEvidenceRefused) as cm:
            pilot.validate_override_evidence(item, self.urls if urls == "default" else urls)
        self.assertIn(needle, str(cm.exception))

    def test_accepts_confirmed_item_with_anchored_official_and_optional_references(self):
        for sources in ([FB_OFFICIAL], [FB_OFFICIAL, REFERENCE],
                        [{"url": "https://facebook.com/u1space", "role": "official", "note": "FB page, 12/11"}]):
            out = self.ok(fuzzy_item(duplicate_review_confirmed=True, duplicate_review_sources=sources))
            self.assertEqual(out["registered_official_url"], "https://www.facebook.com/u1space")

    def test_refuses_missing_partial_or_malformed_evidence(self):
        c = dict(duplicate_review_confirmed=True)
        self.refused(fuzzy_item(**c), "missing or empty")
        self.refused(fuzzy_item(**c, duplicate_review_sources=[]), "missing or empty")
        self.refused(fuzzy_item(**c, duplicate_review_sources={"url": FB_OFFICIAL["url"]}), "missing or empty")
        self.refused(fuzzy_item(**c, duplicate_review_sources=[REFERENCE]), "no role 'official'")
        self.refused(fuzzy_item(duplicate_review_sources=[FB_OFFICIAL]), "exactly true")
        self.refused(fuzzy_item(duplicate_review_confirmed="yes", duplicate_review_sources=[FB_OFFICIAL]), "exactly true")
        for bad in ({"url": FB_OFFICIAL["url"], "role": "primary"}, {"url": FB_OFFICIAL["url"]},
                    {"url": "ftp://x/y", "role": "official"}, {"url": " https://www.facebook.com/u1space", "role": "official"},
                    {"url": FB_OFFICIAL["url"], "role": "official", "extra": 1}, "https://www.facebook.com/u1space"):
            self.refused(fuzzy_item(**c, duplicate_review_sources=[bad]), "must be")
        self.refused(fuzzy_item(**c, duplicate_review_sources=[FB_OFFICIAL, dict(FB_OFFICIAL)]), "twice")

    def test_official_url_must_be_on_the_registered_venue_url(self):
        c = dict(duplicate_review_confirmed=True)
        # (m.facebook.com / case variants / the same-handle IG profile are now accepted by the
        # owner's follow-up decisions -- see OwnerFollowUpDecisionTests; these stay refused.)
        for url in ("https://www.facebook.com/someoneelse", "https://www.facebook.com/u1space-fake",
                    "https://m.facebook.com/u1space-fake", "https://mbasic.facebook.com/u1space",
                    "https://www.instagram.com/u1space-fake", "https://threads.net/@u1space",
                    "https://www.facebook.com/U1space2", "https://evil.example/www.facebook.com/u1space"):
            self.refused(fuzzy_item(**c, duplicate_review_sources=[{"url": url, "role": "official"}]),
                         "is on the venue's registered", )
        self.refused(fuzzy_item(**c, duplicate_review_sources=[
            FB_OFFICIAL, {"url": "https://www.instagram.com/u1space_tw", "role": "official"}]), "mark them 'reference'")

    def test_venue_without_registered_url_or_without_museums_master_fails_closed(self):
        c = dict(duplicate_review_confirmed=True, duplicate_review_sources=[FB_OFFICIAL])
        self.refused(fuzzy_item(proto.ROW_ENDING, **c), "official URL not found in museums_master.json")
        self.refused(fuzzy_item(dict(proto.ROW_UNRELATED, museum="no-such-venue"), **c), "official URL not found")
        self.refused(fuzzy_item(**c), "museums_master.json not available", urls=None)

    def test_matching_rule_edges(self):
        m = pilot.official_url_matches
        self.assertTrue(m("https://a1-gallery.example.tw/exhibitions/2027", "https://a1-gallery.example.tw/"))
        self.assertTrue(m("http://www.a1-gallery.example.tw", "https://a1-gallery.example.tw/"))
        self.assertFalse(m("https://artemperor.tw/tidbits/1", "https://artemperor.tw/tidbits/1"), "aggregator")
        self.assertFalse(m("https://www.facebook.com/anything", "https://www.facebook.com/"), "platform root")
        self.assertTrue(m("https://www.facebook.com/profile.php?id=123", "https://www.facebook.com/profile.php?id=123"))
        self.assertFalse(m("https://www.facebook.com/profile.php?id=124", "https://www.facebook.com/profile.php?id=123"))
        self.assertFalse(m("https://www.facebook.com/profile.php", "https://www.facebook.com/profile.php?id=123"))
        self.assertFalse(m("https://user:pw@www.facebook.com/u1space", "https://www.facebook.com/u1space"))
        self.assertFalse(m("https://www.facebook.com/u1space", None))

    def test_split_url_hardening_malformed_input_never_raises(self):
        # 3c: nothing here may raise; all of it fails closed to None / False.
        s = pilot._split_url
        for bad in ("http://[::1", "http://example.com:abc/x", "not a url at all", "", "   ", 12345, None,
                    " https://www.facebook.com/u1space", "https://www.facebook.com/u1space ",
                    "ht!tp://[zzzz]/@#$%^&*()"):
            self.assertIsNone(s(bad), bad)
        # an unusual but well-formed URL (very long host) must not raise either, and is not malformed
        self.assertIsNotNone(s("https://" + "x" * 5000 + ".example.tw/"))
        m = pilot.official_url_matches
        for bad in ("http://[::1/x", "http://example.com:abc/x", None, 42, ""):
            self.assertFalse(m(bad, "https://a1-gallery.example.tw/"), bad)
            self.assertFalse(m("https://a1-gallery.example.tw/x", bad), bad)

    def test_split_url_hardening_non_default_port_fails_closed(self):
        # 3c: a non-default port must never be silently dropped/ignored -- it is treated as not
        # matching anything, rather than letting 'host:8080/handle' pass as 'host/handle'.
        m = pilot.official_url_matches
        self.assertIsNone(pilot._split_url("https://a1-gallery.example.tw:8080/"))
        self.assertIsNotNone(pilot._split_url("http://a1-gallery.example.tw:80/"), "explicit default port still ok")
        self.assertIsNotNone(pilot._split_url("https://a1-gallery.example.tw:443/"), "explicit default port still ok")
        self.assertFalse(m("https://a1-gallery.example.tw:8080/exhibitions/2027", "https://a1-gallery.example.tw/"))
        self.assertFalse(m("https://a1-gallery.example.tw/exhibitions/2027", "https://a1-gallery.example.tw:8080/"))
        # explicit default ports (443 for https, 80 for http) are equivalent to no port at all
        self.assertTrue(m("https://a1-gallery.example.tw:443/exhibitions/2027", "https://a1-gallery.example.tw/"))

    def test_split_url_hardening_default_port_is_scheme_specific(self):
        # correction round 3, item 6: port 443 is default-and-droppable ONLY on https://, and port 80
        # ONLY on http:// -- treating either port number as universally "default" regardless of
        # scheme would wrongly accept 'http://host:443/' as equivalent to 'http://host/' (it is not:
        # that is an explicit, non-default port on http), and likewise 'https://host:80/'.
        m = pilot.official_url_matches
        self.assertIsNone(pilot._split_url("http://a1-gallery.example.tw:443/"), "443 is not http's default port")
        self.assertIsNone(pilot._split_url("https://a1-gallery.example.tw:80/"), "80 is not https's default port")
        self.assertFalse(m("http://a1-gallery.example.tw:443/exhibitions/2027", "http://a1-gallery.example.tw/"))
        self.assertFalse(m("https://a1-gallery.example.tw:80/exhibitions/2027", "https://a1-gallery.example.tw/"))

    def test_split_url_hardening_dot_segment_traversal_resolved(self):
        # 3c: a literal '..'/'.' segment must be resolved before the '/'-boundary prefix check, so
        # '/u1space/../other-page' is NOT mistaken for a sub-path of the registered '/u1space'.
        m = pilot.official_url_matches
        self.assertFalse(m("https://www.facebook.com/u1space/../other-page", "https://www.facebook.com/u1space"),
                         "dot-segment traversal must resolve to a different path, not match")
        self.assertTrue(m("https://www.facebook.com/u1space/./posts/1", "https://www.facebook.com/u1space"),
                        "a harmless './' segment still resolves and matches")
        self.assertTrue(m("https://www.facebook.com/u1space/sub/../posts/1", "https://www.facebook.com/u1space"),
                        "a traversal that nets out back under the registered path still matches")
        # repeated slashes are still NOT collapsed (18.4, unchanged)
        self.assertEqual(pilot._split_url("https://a1-gallery.example.tw/a//b")[1], "/a//b")

    def test_split_url_hardening_ambiguous_percent_encoded_dot_segment_fails_closed(self):
        # correction round 3, item 6: the PRIOR claim here was that a percent-encoded traversal
        # segment (e.g. '%2e%2e') is "just an inert literal path segment" because it is compared as
        # written, never decoded. That claim was wrong: '/u1space/%2e%2e' literally starts with
        # '/u1space/', so the OLD "compare as written" reasoning accepted it as a sub-path of the
        # registered '/u1space' page -- but '%2e%2e' decodes to exactly '..', which RFC 3986
        # dot-segment resolution (the same resolution applied to the literal '..' case above) turns
        # into '/u1space/..' -> '/'. That is facebook.com's ROOT, not u1space's page at all: the old
        # code would have let a URL that doesn't really point at the venue's own page pass as
        # "official" evidence for it. The new code refuses to guess which reading is right and fails
        # closed to None instead of silently treating it as an ordinary segment.
        m = pilot.official_url_matches
        self.assertIsNone(pilot._split_url("https://www.facebook.com/u1space/%2e%2e"),
                          "a segment that decodes to exactly '..' is ambiguous -- fail closed, not inert")
        self.assertIsNone(pilot._split_url("https://www.facebook.com/u1space/%2E%2E/"), "case-insensitive % escapes")
        self.assertIsNone(pilot._split_url("https://www.facebook.com/u1space/.%2e"), "mixed literal+encoded '..'")
        self.assertIsNone(pilot._split_url("https://www.facebook.com/%2e/u1space"), "encoded '.' segment too")
        self.assertFalse(m("https://www.facebook.com/u1space/%2e%2e", "https://www.facebook.com/u1space"),
                         "the old reasoning would have wrongly matched this as a sub-path of u1space")
        # a segment that merely CONTAINS an encoded dot-segment alongside other, non-dot-segment
        # content (here an encoded '/' as well) is a different ambiguity -- encoded path-segment
        # boundaries, not encoded dot-segment meaning -- and is deliberately out of scope for this
        # fix (18.4 policy: compared as written, unchanged).
        self.assertTrue(m("https://www.facebook.com/u1space/%2e%2e%2fother-page", "https://www.facebook.com/u1space"))
        # an ordinary percent-escape that does NOT decode to '.'/'..' is unaffected
        self.assertTrue(m("https://www.facebook.com/u1space/%41", "https://www.facebook.com/u1space"))

    def test_kill_switch_restores_refuse_everything(self):
        item = fuzzy_item(duplicate_review_confirmed=True, duplicate_review_sources=[FB_OFFICIAL])
        self.ok(item)
        with mock.patch.object(pilot, "FUZZY_DUPLICATE_OVERRIDE_ENABLED", False):
            self.refused(item, "disabled")

    def test_mint_gate_refuses_exact_registry_match_even_with_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            mm = Path(d) / "museums_master.json"
            mm.write_text(json.dumps(MUSEUMS_FIXTURE), encoding="utf-8")
            item = fuzzy_item(duplicate_review_confirmed=True, duplicate_review_sources=[FB_OFFICIAL])
            gate = pilot.make_override_gate(mm)
            gate([item], [])
            with self.assertRaises(pilot.OverrideEvidenceRefused):
                gate([item], [dict(item["payload"], exhibition_id="ex-1")])
            mm.unlink()
            with self.assertRaises(pilot.OverrideEvidenceRefused):
                gate([item], [])


class OverrideEvidenceScratchTests(_PilotBase):
    def setUp(self):
        super().setUp()
        self.write_museums(MUSEUMS_FIXTURE, "museums_master fixture (scratch)")

    def write_museums(self, doc, msg, clone=None):
        w = clone or self.s.work
        if clone is None:
            git(w, "pull", "-q")
        (w / "museums_master.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        git(w, "add", "museums_master.json")
        git(w, *proto.GIT_ID, "commit", "-m", msg)
        git(w, "push")

    def mint(self, clone, pr, bfile, fetch, **kw):
        return pilot.mint(clone, pr, bfile, fetch, now_utc=NOON, confirm_disposable=True, **OWNER, **kw)

    def test_accepted_evidence_preflight_shows_official_url_and_sources_then_mints(self):
        item = fuzzy_item(duplicate_review_confirmed=True, duplicate_review_sources=[FB_OFFICIAL, REFERENCE])
        clone, bfile, fetch, _ = self.merged(800, [item])
        before = tree_digest(clone)
        report = pilot.preflight(clone, 800, bfile, fetch, now_utc=NOON, **OWNER)
        self.assertEqual(tree_digest(clone), before, "still read-only")
        self.assertTrue(report["ready"], pilot.render(report))
        dup = report["duplicates"][0]
        self.assertEqual((dup["label"], dup["override_accepted"]), ("fuzzy_match_candidate", True))
        text = pilot.render(report)
        for needle in ("DIFFERS           title_zh:",
                       "venue official URL (museums_master.json, museum=u1): https://www.facebook.com/u1space",
                       "[official] https://www.facebook.com/u1space/posts/999",
                       "[reference] https://artemperor.tw/tidbits/555", "NOT fetched or checked by this tool",
                       "override evidence: ACCEPTED"):
            self.assertIn(needle, text)
        self.assertEqual(report["override_review"][0]["official"], [FB_OFFICIAL["url"]])
        self.assertEqual(report["would_mint"], {"new_ids": 1, "already_minted": 0})
        out = self.mint(clone, 800, bfile, fetch)
        self.assertEqual(out["status"], "pushed")
        self.assertEqual(self.files_in(self.tip()), ["manual_exhibitions.json", "registry.json"])
        self.assert_real_invariant_every_commit()

    def test_every_insufficient_evidence_variant_blocks_preflight_and_mint(self):
        c = dict(duplicate_review_confirmed=True)
        variants = {
            801: fuzzy_item(**c),
            802: fuzzy_item(**c, duplicate_review_sources=[]),
            803: fuzzy_item(**c, duplicate_review_sources=[REFERENCE, dict(REFERENCE, url="https://other.example/x")]),
            804: fuzzy_item(**c, duplicate_review_sources=[{"url": "https://www.facebook.com/impostor", "role": "official"}]),
            805: fuzzy_item(duplicate_review_sources=[FB_OFFICIAL]),
            806: fuzzy_item(proto.ROW_ENDING, **c, duplicate_review_sources=[FB_OFFICIAL]),
        }
        for pr, item in variants.items():
            clone, bfile, fetch, _ = self.merged(pr, [item])
            report = pilot.preflight(clone, pr, bfile, fetch, now_utc=NOON, **OWNER)
            c_ = self.checks(report)
            self.assertFalse(report["ready"], pr)
            self.assertFalse(c_["duplicate_override_evidence"], pr)
            self.assertFalse(c_["no_duplicate_candidates"], pr)
            self.assertIn("override evidence: REFUSED", pilot.render(report), pr)
            self.assert_zero_action(pilot.PilotRefused, lambda: self.mint(clone, pr, bfile, fetch))
        self.assertIn("official URL not found in museums_master.json for this venue (u2)", pilot.render(report))

    def test_exact_candidate_is_never_overridable_even_with_valid_evidence(self):
        item = {"key": "01", "payload": self.key3(proto.ROW_ARCHIVED), "duplicate_review_confirmed": True,
                "duplicate_review_sources": [{"url": "https://a1-gallery.example.tw/news", "role": "official"}]}
        clone, bfile, fetch, _ = self.merged(810, [item])
        report = pilot.preflight(clone, 810, bfile, fetch, now_utc=NOON, **OWNER)
        self.assertTrue(self.checks(report)["duplicate_override_evidence"], "the evidence itself is fine")
        self.assertFalse(self.checks(report)["no_duplicate_candidates"])
        self.assertFalse(report["ready"])
        self.assert_zero_action(pilot.PilotRefused, lambda: self.mint(clone, 810, bfile, fetch))

    def test_no_evidence_report_prompts_for_sources_and_degrades_without_museums_master(self):
        clone, bfile, fetch, _ = self.merged(811, [fuzzy_item()])
        text = pilot.render(pilot.preflight(clone, 811, bfile, fetch, now_utc=NOON, **OWNER))
        self.assertIn("venue official URL (museums_master.json, museum=u1)", text)
        self.assertIn("NONE SUBMITTED", text)
        (clone / "museums_master.json").unlink()  # throwaway clone only
        report = pilot.preflight(clone, 811, bfile, fetch, now_utc=NOON, **OWNER)
        self.assertIn("museums_master.json not available in this checkout", pilot.render(report))
        item = fuzzy_item(duplicate_review_confirmed=True, duplicate_review_sources=[FB_OFFICIAL])
        clone, bfile, fetch, _ = self.merged(812, [item])
        (clone / "museums_master.json").unlink()
        report = pilot.preflight(clone, 812, bfile, fetch, now_utc=NOON, **OWNER)
        self.assertFalse(report["ready"])
        self.assertIn("museums_master.json not available", pilot.render(report))

    def test_registered_official_url_changed_mid_race_is_rechecked_per_attempt(self):
        item = fuzzy_item(duplicate_review_confirmed=True, duplicate_review_sources=[FB_OFFICIAL])
        clone, bfile, fetch, _ = self.merged(813, [item])
        self.assertTrue(pilot.preflight(clone, 813, bfile, fetch, now_utc=NOON, **OWNER)["ready"])
        moved = {"museums": [dict(m, url="https://www.instagram.com/u1space") if m["id"] == "u1" else m
                             for m in MUSEUMS_FIXTURE["museums"]]}

        def race():
            self.write_museums(moved, "venue url changed", clone=self.s.clone("editor"))
        exc = self.assert_zero_action(pilot.OverrideEvidenceRefused, lambda: self.mint(
            clone, 813, bfile, fetch, run_wrap=proto.before_first_push(race)))
        self.assertIn("instagram.com/u1space", str(exc))


# ---------------------------------------------------------------- owner follow-up decisions 1-3 (doc section 18)
EX_URL = "https://u2-space.example.tw/exhibitions/2026-fall"
ROW_ENDING_WITH_EX_URL = dict(proto.ROW_ENDING, exhibition_url=EX_URL)


def official(url):
    return {"url": url, "role": "official"}


def confirmed(row=proto.ROW_UNRELATED, *urls):
    return fuzzy_item(row, duplicate_review_confirmed=True, duplicate_review_sources=[official(u) for u in urls])


class OwnerFollowUpDecisionTests(unittest.TestCase):
    def setUp(self):
        self.urls = {m["id"]: m["url"] for m in MUSEUMS_FIXTURE["museums"]}

    def ok(self, item, candidate=None):
        return pilot.validate_override_evidence(item, self.urls, candidate)

    def refused(self, item, candidate=None, needle="override is refused"):
        with self.assertRaises(pilot.OverrideEvidenceRefused) as cm:
            pilot.validate_override_evidence(item, self.urls, candidate)
        self.assertIn(needle, str(cm.exception))

    def test_decision1_mobile_host_and_case_folded_but_handle_still_exact(self):
        m = pilot.official_url_matches
        reg = "https://www.facebook.com/RealVenue"
        for ok_url in ("https://m.facebook.com/RealVenue", "https://m.facebook.com/realvenue",
                       "https://facebook.com/REALVENUE/", "http://m.facebook.com/realvenue/posts/1",
                       "https://www.facebook.com/RealVenue/photos/a.1"):
            self.assertTrue(m(ok_url, reg), ok_url)
        for bad in ("https://m.facebook.com/RealVenueFanPage", "https://m.facebook.com/realvenue2",
                    "https://m.facebook.com/RealVenu", "https://m.facebook.com/real.venue",
                    "https://m.facebook.com/Real_Venue", "https://mbasic.facebook.com/RealVenue",
                    "https://web.facebook.com/RealVenue", "https://touch.facebook.com/RealVenue",
                    "https://m.m.facebook.com/RealVenue", "https://m.facebook.com.evil.example/RealVenue",
                    "https://facebook.com.evil.example/RealVenue", "https://mfacebook.com/RealVenue",
                    "https://l.facebook.com/l.php?u=https://www.facebook.com/RealVenue",
                    "https://m.facebook.com/", "https://m.instagram.com/RealVenue"):
            self.assertFalse(m(bad, reg), bad)
        self.assertTrue(m("https://m.instagram.com/PondingSpace", "https://www.instagram.com/pondingspace/"))
        self.assertFalse(m("https://m.instagram.com/pondingspace2", "https://www.instagram.com/pondingspace/"))
        # the query (profile.php?id=) is still compared exactly; only the host is normalized
        self.assertTrue(m("https://m.facebook.com/profile.php?id=123", "https://www.facebook.com/profile.php?id=123"))
        self.assertFalse(m("https://m.facebook.com/profile.php?id=1234", "https://www.facebook.com/profile.php?id=123"))
        # NOT a generic loosening: other hosts keep case-sensitive paths and get no 'm.' folding
        self.assertFalse(m("https://a1-gallery.example.tw/News", "https://a1-gallery.example.tw/news"))
        self.assertFalse(m("https://m.a1-gallery.example.tw/", "https://a1-gallery.example.tw/"))
        self.assertTrue(m("https://A1-GALLERY.example.tw/news", "https://a1-gallery.example.tw/news"), "host case only")
        # wired through the evidence check
        self.ok(confirmed(dict(proto.ROW_UNRELATED, museum="rv"), "https://m.facebook.com/realvenue"))
        for bad in ("https://m.facebook.com/RealVenueFanPage", "https://m.facebook.com/realvenue2"):
            self.refused(confirmed(dict(proto.ROW_UNRELATED, museum="rv"), bad))

    def test_decision2_same_handle_instagram_counts_only_when_registered_url_is_a_facebook_page(self):
        h = pilot.facebook_handle
        self.assertEqual(h("https://www.facebook.com/u1space"), "u1space")
        self.assertEqual(h("https://m.facebook.com/RealVenue/"), "realvenue")
        for none in ("https://www.facebook.com/profile.php?id=123", "https://www.facebook.com/",
                     "https://www.facebook.com/p/Some-Venue-100070045041049/", "https://www.facebook.com/u1space/posts/1",
                     "https://www.instagram.com/ig1space/", "https://a1-gallery.example.tw/", None,
                     "https://www.facebook.com/story.php?story_fbid=1&id=2", "https://www.facebook.com/pages"):
            self.assertIsNone(h(none), none)
        for ok_url in ("https://www.instagram.com/u1space", "https://instagram.com/U1Space/",
                       "https://m.instagram.com/u1space"):
            out = self.ok(confirmed(proto.ROW_UNRELATED, ok_url))
            self.assertEqual(out["official"], [ok_url])
        self.ok(confirmed(proto.ROW_UNRELATED, FB_OFFICIAL["url"], "https://www.instagram.com/u1space"))
        self.ok(confirmed(dict(proto.ROW_UNRELATED, museum="rv"), "https://www.instagram.com/realvenue"))
        # a different IG handle -- however similar -- is not linked; nor is an IG post / query / root
        for bad in ("https://www.instagram.com/u1space_official", "https://www.instagram.com/u1space.tw",
                    "https://www.instagram.com/u1spac", "https://www.instagram.com/u1space2",
                    "https://www.instagram.com/u1space/p/ABC123", "https://www.instagram.com/u1space/reels",
                    "https://www.instagram.com/u1space?igsh=abc", "https://www.instagram.com/",
                    "https://www.instagram.com/p/u1space", "https://mbasic.instagram.com/u1space",
                    "https://threads.net/@u1space"):
            self.refused(confirmed(proto.ROW_UNRELATED, bad))
        self.refused(confirmed(proto.ROW_UNRELATED, FB_OFFICIAL["url"], "https://www.instagram.com/u1space_tw"),
                     needle="mark them 'reference'")
        # the exception only fires when the REGISTERED anchor is a facebook.com/<handle> page
        self.refused(confirmed(dict(proto.ROW_UNRELATED, museum="a1"), "https://www.instagram.com/a1-gallery"))
        self.refused(confirmed(dict(proto.ROW_UNRELATED, museum="ig1"), "https://www.facebook.com/ig1space"))
        self.refused(confirmed(dict(proto.ROW_UNRELATED, museum="pp"), "https://www.instagram.com/profile.php"))
        self.refused(confirmed(dict(proto.ROW_UNRELATED, museum="fbp"), "https://www.instagram.com/p"))
        self.refused(confirmed(dict(proto.ROW_UNRELATED, museum="fbroot"), "https://www.instagram.com/"))
        # ...and never from a candidate row's exhibition_url, even if that is a facebook page. (A
        # candidate-row anchor is disabled by default in this version -- see official_anchors() and
        # item 3's dedicated tests below -- so BOTH of these are refused now, not just the IG one.)
        fb_ex = dict(proto.ROW_ENDING, exhibition_url="https://www.facebook.com/u2venue")
        self.refused(confirmed(proto.ROW_ENDING, "https://www.facebook.com/u2venue"), fb_ex,
                     needle="has no exhibition_url or link")
        self.refused(confirmed(proto.ROW_ENDING, "https://www.instagram.com/u2venue"), fb_ex,
                     needle="has no exhibition_url or link")

    def test_decision3_candidate_exhibition_url_anchor_is_disabled_by_default(self):
        # correction round 3, item 3: design doc 18.3 is still an OPEN question the owner has not
        # resolved, so this anchor must have ZERO effect on matching by default -- a candidate row's
        # exhibition_url matching the submitted URL exactly must NOT be accepted.
        item = confirmed(proto.ROW_ENDING, EX_URL)  # u2: no url in museums_master.json
        self.refused(item, ROW_ENDING_WITH_EX_URL, needle="has no exhibition_url or link")
        self.assertEqual(pilot.official_anchors("u2", None, ROW_ENDING_WITH_EX_URL), [],
                         "disabled by default: no candidate-row anchor is ever offered")
        v = pilot.validate_against_candidates
        with self.assertRaises(pilot.OverrideEvidenceRefused):
            v(item, self.urls, [ROW_ENDING_WITH_EX_URL])

    def test_decision3_candidate_exhibition_url_anchor_still_works_when_explicitly_enabled(self):
        # The capability is a feature flag, not a deletion: flipping CANDIDATE_ROW_ANCHORS_ENABLED
        # on (as these tests do deliberately, never as a side effect of ordinary use) exercises the
        # exact same behavior design doc 18.3 describes, still pending the owner's decision.
        item = confirmed(proto.ROW_ENDING, EX_URL)  # u2: no url in museums_master.json
        with mock.patch.object(pilot, "CANDIDATE_ROW_ANCHORS_ENABLED", True):
            out = self.ok(item, ROW_ENDING_WITH_EX_URL)
            self.assertEqual((out["registered_official_url"], out["candidate_exhibition_url"]), (None, EX_URL))
            self.ok(confirmed(proto.ROW_ENDING, EX_URL + "/press"), ROW_ENDING_WITH_EX_URL)
            self.ok(confirmed(proto.ROW_ENDING, EX_URL.replace("https://", "https://www.")), ROW_ENDING_WITH_EX_URL)
            self.refused(item, None, needle="has no exhibition_url")
            self.refused(item, proto.ROW_ENDING, needle="has no exhibition_url")
            self.refused(item, dict(ROW_ENDING_WITH_EX_URL, museum="u1"), needle="has no exhibition_url")
            for bad in (EX_URL + "-2", EX_URL.upper().replace("HTTPS://", "https://"),
                        "https://u2-space.example.tw/exhibitions", "https://m.u2-space.example.tw/exhibitions/2026-fall"):
                self.refused(confirmed(proto.ROW_ENDING, bad), ROW_ENDING_WITH_EX_URL)
            self.refused(confirmed(proto.ROW_ENDING, "https://artemperor.tw/tidbits/9"),
                         dict(proto.ROW_ENDING, exhibition_url="https://artemperor.tw/tidbits/9"))
            # union with museums_master.json for a venue that has both
            u1_row = dict(proto.ROW_UNRELATED, exhibition_url="https://u1-site.example.tw/show")
            self.ok(confirmed(proto.ROW_UNRELATED, "https://u1-site.example.tw/show", FB_OFFICIAL["url"]), u1_row)
            self.refused(confirmed(proto.ROW_UNRELATED, "https://u1-site.example.tw/show"), proto.ROW_UNRELATED)
            # every candidate is checked with ITS OWN anchor: one anchored + one not -> refused
            v = pilot.validate_against_candidates
            v(item, self.urls, [ROW_ENDING_WITH_EX_URL])
            with self.assertRaises(pilot.OverrideEvidenceRefused):
                v(item, self.urls, [ROW_ENDING_WITH_EX_URL, proto.ROW_ENDING])
            with self.assertRaises(pilot.OverrideEvidenceRefused):
                v(item, self.urls, [proto.ROW_ENDING, ROW_ENDING_WITH_EX_URL])
            with self.assertRaises(pilot.OverrideEvidenceRefused):
                v(item, self.urls, [])
            # museums_master.json absent, or venue not listed in it: still refused even with the row anchor
            with self.assertRaises(pilot.OverrideEvidenceRefused):
                pilot.validate_override_evidence(item, None, ROW_ENDING_WITH_EX_URL)
            self.refused(confirmed(dict(proto.ROW_ENDING, museum="nope"), EX_URL),
                         dict(ROW_ENDING_WITH_EX_URL, museum="nope"), needle="venue not listed")

    def test_decision3b_candidate_link_anchor_counts_when_its_host_matches_the_registered_url(self):
        # Owner decision 2026-12-12 resolves open question (b) only: a candidate row's own `link`
        # field is now always evaluated (no flag gate), but counts as an anchor only when its host
        # matches the venue's own registered museums_master.json url -- via the SAME
        # official_url_matches() primitive already used for the settled museums_master_url anchor,
        # not new comparison logic.
        matching_link = "https://www.facebook.com/u1space/news/fall-show"
        row_with_matching_link = dict(proto.ROW_UNRELATED, link=matching_link)  # u1 has a registered url
        anchors = pilot.official_anchors("u1", self.urls, row_with_matching_link)
        self.assertEqual([(kind, url) for kind, _, url in anchors],
                         [("museums_master_url", "https://www.facebook.com/u1space"),
                          ("candidate_link", matching_link)])
        kind, label, url = anchors[1]
        self.assertIn("owner decision 2026-12-12", label)
        self.assertIn("host matches", label)
        self.ok(confirmed(proto.ROW_UNRELATED, matching_link), row_with_matching_link)

    def test_decision3b_candidate_link_anchor_does_not_count_when_its_host_does_not_match(self):
        # a `link` pointing at a third-party/aggregator host, or a different handle on the same
        # platform, never counts as an anchor -- even though it is present on the candidate row.
        aggregator_link = "https://artemperor.tw/tidbits/9"
        row_with_aggregator_link = dict(proto.ROW_UNRELATED, link=aggregator_link)
        self.assertEqual(pilot.official_anchors("u1", self.urls, row_with_aggregator_link),
                         [("museums_master_url", "museums_master.json url", "https://www.facebook.com/u1space")],
                         "a non-matching link must not be offered as an anchor")
        self.refused(confirmed(proto.ROW_UNRELATED, aggregator_link), row_with_aggregator_link,
                     needle="is on the venue's registered")
        other_handle_link = "https://www.facebook.com/someoneelse"
        row_with_other_handle_link = dict(proto.ROW_UNRELATED, link=other_handle_link)
        self.assertEqual(pilot.official_anchors("u1", self.urls, row_with_other_handle_link),
                         [("museums_master_url", "museums_master.json url", "https://www.facebook.com/u1space")],
                         "a different handle on the same platform must not be offered as an anchor")
        self.refused(confirmed(proto.ROW_UNRELATED, other_handle_link), row_with_other_handle_link,
                     needle="is on the venue's registered")

    def test_decision3b_candidate_link_anchor_never_fires_without_a_registered_venue_url(self):
        # u2 has `"url": None` in museums_master.json -- there is nothing to host-match `link`
        # against, so it can never anchor anything for that venue, regardless of its value. Not an
        # error: the anchor (and, here, every anchor) simply does not fire.
        link_url = "https://u2-space.example.tw/news/fall-show"
        row_with_link = dict(proto.ROW_ENDING, link=link_url)
        self.assertEqual(pilot.official_anchors("u2", self.urls, row_with_link), [],
                         "u2 has no registered url: link can never be an anchor")
        self.assertEqual(pilot.official_anchors("u2", None, row_with_link), [],
                         "no official_urls available at all: link can never be an anchor either")
        self.refused(confirmed(proto.ROW_ENDING, link_url), row_with_link, needle="has no exhibition_url or link")

    def test_decision3_candidate_exhibition_url_anchor_remains_separately_gated_by_the_flag(self):
        # Regression check: resolving `link` (3b) does not touch the still-open `exhibition_url`
        # anchor (option (c), design doc 18.3) -- it stays disabled by default and gated only by
        # CANDIDATE_ROW_ANCHORS_ENABLED, exactly as before.
        item = confirmed(proto.ROW_ENDING, EX_URL)  # u2: no url in museums_master.json
        self.refused(item, ROW_ENDING_WITH_EX_URL, needle="has no exhibition_url or link")
        self.assertEqual(pilot.official_anchors("u2", self.urls, ROW_ENDING_WITH_EX_URL), [],
                         "disabled by default: no candidate-row exhibition_url anchor is ever offered")
        with mock.patch.object(pilot, "CANDIDATE_ROW_ANCHORS_ENABLED", True):
            out = self.ok(item, ROW_ENDING_WITH_EX_URL)
            self.assertEqual(out["candidate_exhibition_url"], EX_URL)

    def test_decision3_mint_gate_refuses_by_default_but_uses_only_the_compared_rows_own_exhibition_url_when_enabled(self):
        other_row = {"museum": "u2", "title_zh": "別の展示", "dates": "2027.04.01 - 2027.05.01",
                     "status": "upcoming", "exhibition_url": EX_URL, "link": "https://example.org/fixture", "added_at": "2026-12-01T00:00:00+09:00"}
        item = confirmed(proto.ROW_ENDING, EX_URL)
        with tempfile.TemporaryDirectory() as d:
            mm, manual = Path(d) / "museums_master.json", Path(d) / "manual_exhibitions.json"
            mm.write_text(json.dumps(MUSEUMS_FIXTURE), encoding="utf-8")
            gate = pilot.make_override_gate(mm, manual, Path(d) / "absent-archive.json")
            manual.write_text(json.dumps({"exhibitions": [ROW_ENDING_WITH_EX_URL, other_row]}), encoding="utf-8")
            # disabled by default: even a matching candidate-row exhibition_url does not help
            with self.assertRaises(pilot.OverrideEvidenceRefused) as cm:
                gate([item], [])
            self.assertIn("has no exhibition_url", str(cm.exception))
            with mock.patch.object(pilot, "CANDIDATE_ROW_ANCHORS_ENABLED", True):
                manual.write_text(json.dumps({"exhibitions": [proto.ROW_ENDING, other_row]}), encoding="utf-8")
                with self.assertRaises(pilot.OverrideEvidenceRefused) as cm:
                    gate([item], [])
                self.assertIn("has no exhibition_url", str(cm.exception))
                manual.write_text(json.dumps({"exhibitions": [ROW_ENDING_WITH_EX_URL, other_row]}), encoding="utf-8")
                gate([item], [])
                manual.write_text(json.dumps({"exhibitions": [ROW_ENDING_WITH_EX_URL, dict(proto.ROW_ENDING, title_zh=
                                              proto.ROW_ENDING["title_zh"] + "！")]}), encoding="utf-8")
                with self.assertRaises(pilot.OverrideEvidenceRefused):
                    gate([item], [])  # a second fuzzy candidate without its own anchor


class OwnerFollowUpDecisionScratchTests(_PilotBase):
    """End to end in disposable scratch repos."""
    write_museums = OverrideEvidenceScratchTests.write_museums
    mint = OverrideEvidenceScratchTests.mint

    def setUp(self):
        super().setUp()
        self.write_museums(MUSEUMS_FIXTURE, "museums_master fixture (scratch)")

    def set_manual(self, rows, msg, clone=None):
        w = clone or self.s.work
        if clone is None:
            git(w, "pull", "-q")
        proto.write_like_archive_job(w / "manual_exhibitions.json",
                                     {"generated": "2026-12-01T00:00:00+08:00", "exhibitions": rows})
        git(w, "add", "manual_exhibitions.json")
        git(w, *proto.GIT_ID, "commit", "-m", msg)
        git(w, "push")

    def test_same_handle_instagram_and_mobile_case_variant_preflight_ready_and_mint(self):
        item = confirmed(proto.ROW_UNRELATED, "https://m.facebook.com/U1Space/posts/1", "https://www.instagram.com/u1space/")
        clone, bfile, fetch, _ = self.merged(820, [item])
        report = pilot.preflight(clone, 820, bfile, fetch, now_utc=NOON, **OWNER)
        self.assertTrue(report["ready"], pilot.render(report))
        # 3b: wording now makes explicit this is plausibility evidence, not verified ownership
        self.assertIn("also treated as PLAUSIBLE official evidence (not independently verified): "
                      "https://www.instagram.com/u1space", pilot.render(report))
        self.assertEqual(self.mint(clone, 820, bfile, fetch)["status"], "pushed")
        bad = confirmed(proto.ROW_UNRELATED, "https://www.instagram.com/u1space_fans")
        clone, bfile, fetch, _ = self.merged(821, [bad])
        self.assertFalse(pilot.preflight(clone, 821, bfile, fetch, now_utc=NOON, **OWNER)["ready"])
        self.assert_zero_action(pilot.PilotRefused, lambda: self.mint(clone, 821, bfile, fetch))

    def test_candidate_exhibition_url_anchor_preflight_and_mint(self):
        # correction round 3, item 3: disabled by default, end to end -- a matching candidate-row
        # exhibition_url must NOT make preflight ready or mint succeed.
        self.set_manual([proto.ROW_UNRELATED, ROW_ENDING_WITH_EX_URL], "candidate row gains exhibition_url")
        item = confirmed(proto.ROW_ENDING, EX_URL)
        clone, bfile, fetch, _ = self.merged(822, [item])
        report = pilot.preflight(clone, 822, bfile, fetch, now_utc=NOON, **OWNER)
        self.assertFalse(report["ready"], pilot.render(report))
        self.assertNotIn("candidate row exhibition_url", pilot.render(report))
        self.assert_zero_action(pilot.PilotRefused, lambda: self.mint(clone, 822, bfile, fetch))
        # the capability is a feature flag, not a deletion: explicitly re-enabling it (never done by
        # ordinary use) still works end to end, proving the code was disabled, not removed.
        with mock.patch.object(pilot, "CANDIDATE_ROW_ANCHORS_ENABLED", True):
            clone2, bfile2, fetch2, _ = self.merged(825, [item])
            report2 = pilot.preflight(clone2, 825, bfile2, fetch2, now_utc=NOON, **OWNER)
            self.assertTrue(report2["ready"], pilot.render(report2))
            # 3a: wording makes explicit this anchor is open question (c), not a settled interpretation
            self.assertIn(f"candidate row exhibition_url (open question (c), UNRESOLVED; this field does not "
                          f"exist in current real data): {EX_URL}", pilot.render(report2))
            self.assertEqual(self.mint(clone2, 825, bfile2, fetch2)["status"], "pushed")
            self.assert_real_invariant_every_commit()

    def test_exhibition_url_of_a_different_row_is_not_an_anchor(self):
        # meaningful only with the (disabled-by-default) anchor turned on -- otherwise this would
        # pass vacuously for the wrong reason (no candidate anchor fires regardless of which row).
        other = {"museum": "u2", "title_zh": "別の展示", "dates": "2027.04.01 - 2027.05.01", "status": "upcoming",
                 "exhibition_url": EX_URL, "link": "https://example.org/fixture", "added_at": "2026-12-01T00:00:00+09:00"}
        self.set_manual([proto.ROW_UNRELATED, proto.ROW_ENDING, other], "another u2 row carries the url")
        with mock.patch.object(pilot, "CANDIDATE_ROW_ANCHORS_ENABLED", True):
            clone, bfile, fetch, _ = self.merged(823, [confirmed(proto.ROW_ENDING, EX_URL)])
            report = pilot.preflight(clone, 823, bfile, fetch, now_utc=NOON, **OWNER)
            self.assertFalse(report["ready"])
            self.assertFalse(self.checks(report)["duplicate_override_evidence"])
            self.assertNotIn("candidate row exhibition_url", pilot.render(report))
            self.assert_zero_action(pilot.PilotRefused, lambda: self.mint(clone, 823, bfile, fetch))

    def test_candidate_exhibition_url_removed_mid_race_is_rechecked_per_attempt(self):
        # meaningful only with the (disabled-by-default) anchor turned on -- the race being tested is
        # the per-attempt re-validation of an anchor that initially works, which requires it to work
        # at all first.
        self.set_manual([proto.ROW_UNRELATED, ROW_ENDING_WITH_EX_URL], "candidate row gains exhibition_url")
        with mock.patch.object(pilot, "CANDIDATE_ROW_ANCHORS_ENABLED", True):
            clone, bfile, fetch, _ = self.merged(824, [confirmed(proto.ROW_ENDING, EX_URL)])
            self.assertTrue(pilot.preflight(clone, 824, bfile, fetch, now_utc=NOON, **OWNER)["ready"])

            def race():
                self.set_manual([proto.ROW_UNRELATED, proto.ROW_ENDING], "exhibition_url removed",
                                clone=self.s.clone("editor"))
            exc = self.assert_zero_action(pilot.OverrideEvidenceRefused, lambda: self.mint(
                clone, 824, bfile, fetch, run_wrap=proto.before_first_push(race)))
            self.assertIn("has no exhibition_url", str(exc))


if __name__ == "__main__":
    unittest.main()
