"""Review-only tests for the inert real-layout driver (owner GO 2026-12-13). Every repository is a disposable
bare remote + fresh clones with SYNTHETIC data; nothing real is read or written (the _Guard tearDown asserts
the real registry/manual bytes are unchanged), nothing touches the network."""
import ast
import json
import re
import subprocess
import unittest
from copy import deepcopy
from pathlib import Path

from scripts import exhibition_identity_real_driver as drv
from scripts.exhibition_identity_editorial_approval import UnauthorizedApprover, UnregisteredDuplicateRefused
from tests import test_exhibition_identity_editorial_approval_verification as proto

ROOT = Path(__file__).resolve().parent.parent
_nodes = [n for n in ast.parse((ROOT / "app.py").read_text(encoding="utf-8")).body
          if isinstance(n, ast.FunctionDef) and n.name in {"_normalize_dates", "_stable_key"}]
assert len(_nodes) == 2, "app.py helper(s) renamed or removed"
_scope = {}
exec(compile(ast.Module(body=_nodes, type_ignores=[]), "app.py", "exec"), _scope)
app_stable_key = _scope["_stable_key"]

GOOD_PROTECTION = {"required_status_checks": {"strict": True, "contexts": ["identity-full-suite"]},
                   "allow_force_pushes": {"enabled": False}}


def independent_key(row):
    """Re-derived from the documented format museum__title_zh__YYYYMMDD WITHOUT calling the app's helper."""
    m = re.match(r"\s*(\d{4})\.(\d{2})\.(\d{2})", row.get("dates", ""))
    return row["museum"] + "__" + row["title_zh"] + ("__" + "".join(m.groups()) if m else "")


def ordinal_urls(manual_rows):
    """/exhibition/<museum>/<index within museum, in file order> -> (title_zh, dates). Independent of the app."""
    seen, out = {}, {}
    for r in manual_rows:
        i = seen.get(r["museum"], 0)
        seen[r["museum"]] = i + 1
        out[f"/exhibition/{r['museum']}/{i}"] = (r["title_zh"], r.get("dates"))
    return out


def real_record(pr, mc, **over):
    rec = proto.merge_record(pr, mc, **{"merged_by": "taiwan-chodofu", "permission_basis": drv.REAL_PERMISSION_BASIS, **over})
    return rec


class _Base(proto._Guard):
    squash_merge_batch = proto.BatchTests.squash_merge_batch

    def setUp(self):
        super().setUp()
        w = self.s.work
        proto.write_like_archive_job(w / "manual_exhibitions.json", {"generated": "g", "exhibitions": [proto.ROW_UNRELATED]})
        proto.write_like_archive_job(w / "archive.json", {"exhibitions": [proto.ROW_ARCHIVED]})
        proto.git(w, "mv", "registry.json", drv.REAL_REGISTRY)
        proto.git(w, "add", "manual_exhibitions.json", "archive.json")
        proto.git(w, *proto.GIT_ID, "commit", "-m", "real-layout seed")
        proto.git(w, "push")
        self.cmds = []
        self.n = 0

    def wd(self, name=None):
        self.n += 1
        return Path(self._tmp.name) / (name or f"fresh{self.n}")

    def rec_wrap(self, extra=None):
        def wrap(plain):
            def run(args, check=False):
                self.cmds.append(list(args))
                return extra(plain, args, check) if extra else plain(args, check=check)
            return run
        return wrap

    def main_sha(self):
        return proto.git(self.s.bare, "rev-parse", "main").stdout.strip()

    def bare_branches(self):
        return sorted(proto.git(self.s.bare, "for-each-ref", "--format=%(refname:short)", "refs/heads").stdout.split())

    def build(self, pr=201, items=None, **kw):
        mc = self.squash_merge_batch(pr, items or proto.items_for(1, f"b{pr}"))
        wd = self.wd()
        rep = drv.build_mint_branch(self.s.bare, wd, pr, real_record(pr, mc), run_wrap=self.rec_wrap(), **kw)
        return rep, wd, mc

    def assert_never_reset_clean_or_force(self):
        bad = [c for c in self.cmds if c[:2] in (["git", "reset"], ["git", "clean"]) or "-f" in c or "--force" in c]
        self.assertEqual(bad, [])

    def show(self, rev, path, cwd):
        return json.loads(proto.git(cwd, "show", f"{rev}:{path}").stdout)


class BuildTests(_Base):
    def test_builds_exact_two_file_append_locally_and_never_touches_main_or_the_remote(self):
        branches0 = self.bare_branches()
        rep, wd, _ = self.build()
        main0 = rep["base"]  # main right after the owner's batch (approval) merge
        self.assertEqual(rep["status"], "built")
        self.assertEqual(rep["branch"], "mint/github_pr-201")
        files = proto.git(wd, "diff", "--name-only", "HEAD^", "HEAD").stdout.split()
        self.assertEqual(sorted(files), ["exhibition_identity_registry.json", "manual_exhibitions.json"])
        old_reg, new_reg = (self.show(r, drv.REAL_REGISTRY, wd)["exhibitions"] for r in ("HEAD^", "HEAD"))
        old_man, new_man = (self.show(r, drv.MANUAL, wd) for r in ("HEAD^", "HEAD"))
        self.assertEqual((len(new_reg) - len(old_reg), len(new_man["exhibitions"]) - len(old_man["exhibitions"])), (1, 1))
        self.assertEqual(new_reg[:-1], old_reg)
        self.assertEqual(new_man["exhibitions"][:-1], old_man["exhibitions"], "appended at the END")
        self.assertEqual(new_man["exhibitions"][-1]["exhibition_id"], new_reg[-1]["exhibition_id"])
        self.assertEqual(self.show("HEAD^", drv.ARCHIVE, wd), self.show("HEAD", drv.ARCHIVE, wd))
        self.assertEqual(self.main_sha(), main0, "main untouched")
        self.assertEqual(self.bare_branches(), branches0, "nothing pushed anywhere")
        self.assertFalse([c for c in self.cmds if c[:2] == ["git", "push"]])
        self.assertEqual(proto.git(wd, "status", "--porcelain").stdout.replace("?? exhibition_identity_registry.json.lock", "")
                         .replace("?? exhibition_identity_registry.json.backup", "").strip(), "", "only transaction sidecars remain")
        self.assert_never_reset_clean_or_force()

    def test_non_empty_target_directory_is_refused_and_left_untouched(self):
        mc = self.squash_merge_batch(202, proto.items_for(1, "b202"))
        wd = self.wd()
        wd.mkdir()
        (wd / "precious.txt").write_text("mine\n", encoding="utf-8")
        with self.assertRaisesRegex(drv.DriverRefused, "not empty"):
            drv.build_mint_branch(self.s.bare, wd, 202, real_record(202, mc))
        self.assertEqual([p.name for p in wd.iterdir()], ["precious.txt"])
        self.assertEqual((wd / "precious.txt").read_text(encoding="utf-8"), "mine\n")
        empty = self.wd()
        empty.mkdir()
        self.assertEqual(drv.build_mint_branch(self.s.bare, empty, 202, real_record(202, mc))["status"], "built")

    def test_scratch_layout_is_refused(self):
        other = Path(self._tmp.name) / "other"
        other.mkdir()
        s2 = proto.Scratch(str(other))
        mc = proto.BatchTests.squash_merge_batch(type("X", (), {"s": s2})(), 203, proto.items_for(1, "b203"))
        with self.assertRaises(drv.WrongLayout):
            drv.build_mint_branch(s2.bare, self.wd(), 203, real_record(203, mc))

    def test_a_repository_carrying_BOTH_layouts_is_refused(self):
        w = self.s.work
        (w / "registry.json").write_text("{}", encoding="utf-8")
        proto.git(w, "add", "registry.json")
        proto.git(w, *proto.GIT_ID, "commit", "-m", "both layouts")
        proto.git(w, "push")
        mc = self.squash_merge_batch(209, proto.items_for(1, "b209"))
        with self.assertRaises(drv.WrongLayout):
            drv.build_mint_branch(self.s.bare, self.wd(), 209, real_record(209, mc))

    def test_wrong_approver_and_non_public_api_evidence_are_refused(self):
        mc = self.squash_merge_batch(204, proto.items_for(1, "b204"))
        for rec in (proto.merge_record(204, mc, permission_basis=drv.REAL_PERMISSION_BASIS),  # scratch approver
                    real_record(204, mc, merged_by="stranger"),
                    {k: v for k, v in real_record(204, mc).items() if k != "permission_basis"},
                    real_record(204, mc, merged_by_permission="read")):
            with self.subTest(rec=rec):
                with self.assertRaises(UnauthorizedApprover):
                    drv.build_mint_branch(self.s.bare, self.wd(), 204, rec)

    def test_more_than_one_item_is_refused(self):
        mc = self.squash_merge_batch(205, proto.items_for(2, "b205"))
        with self.assertRaisesRegex(drv.DriverRefused, "exactly 1"):
            drv.build_mint_branch(self.s.bare, self.wd(), 205, real_record(205, mc))

    def test_replay_after_the_mint_landed_on_main_builds_nothing(self):
        rep, wd, mc = self.build(206)
        proto.git(wd, "push", "origin", "HEAD:main")  # test-only: the owner's merge of the mint PR, in a LOCAL bare remote
        main1 = self.main_sha()
        again = drv.build_mint_branch(self.s.bare, self.wd(), 206, real_record(206, mc))
        self.assertEqual(again["status"], "already_minted")
        self.assertEqual(self.main_sha(), main1)

    def test_duplicate_of_an_existing_unregistered_manual_row_is_refused(self):
        row = proto.ROW_UNRELATED
        item = [{"key": "01", "payload": {"museum": row["museum"], "title_zh": row["title_zh"], "dates": row["dates"]}}]
        mc = self.squash_merge_batch(207, item)
        with self.assertRaises(UnregisteredDuplicateRefused):
            drv.build_mint_branch(self.s.bare, self.wd(), 207, real_record(207, mc))

    def test_local_commit_failure_is_a_known_local_failure_nothing_pushed_nothing_reset(self):
        mc = self.squash_merge_batch(208, proto.items_for(1, "b208"))
        wd = self.wd()

        def hook(plain, args, check):
            if args[:2] == ["git", "-c"] and "commit" in args:
                h = wd / ".git" / "hooks" / "pre-commit"
                h.write_text("#!/bin/sh\necho no >&2\nexit 1\n", encoding="utf-8")
                h.chmod(0o755)
            return plain(args, check=check)
        with self.assertRaises(drv.LocalFailure):
            drv.build_mint_branch(self.s.bare, wd, 208, real_record(208, mc), run_wrap=self.rec_wrap(hook))
        self.assertEqual(sorted(proto.git(wd, "diff", "--cached", "--name-only").stdout.split()),
                         ["exhibition_identity_registry.json", "manual_exhibitions.json"], "state preserved for inspection")
        self.assertEqual(self.bare_branches(), ["main"])
        self.assert_never_reset_clean_or_force()


class VerifyExactAppendTests(unittest.TestCase):
    def setUp(self):
        a = "11111111-1111-4111-8111-111111111111"
        self.old_reg = [{"exhibition_id": a, "museum": "m", "title_zh": "a", "dates": "d"}]
        nid = "22222222-2222-4222-8222-222222222222"
        self.new_reg = self.old_reg + [{"exhibition_id": nid, "museum": "n", "title_zh": "t", "dates": "d2",
                                        "create_request_id": "editorial:github_pr:1/01", "editorial_approval": {"x": 1}}]
        self.old_man = {"generated": "g", "exhibitions": [{"museum": "m", "title_zh": "a", "dates": "d", "exhibition_id": a}]}
        self.new_man = deepcopy(self.old_man)
        self.new_man["exhibitions"].append({"museum": "n", "title_zh": "t", "dates": "d2", "exhibition_id": nid})
        self.arc = {"exhibitions": []}

    def check(self, reg=None, man=None, arc=None):
        drv.verify_exact_append(self.old_reg, reg or self.new_reg, self.old_man, man or self.new_man, self.arc, arc if arc is not None else self.arc)

    def bad(self, needle, **kw):
        with self.assertRaisesRegex(drv.DiffViolation, needle):
            self.check(**kw)

    def test_exact_append_passes(self):
        self.check()

    def test_each_deviation_is_refused(self):
        r = deepcopy(self.new_reg); r[0]["title_zh"] = "changed"; self.bad("existing registry record", reg=r)
        r = deepcopy(self.new_reg); r.append(deepcopy(r[-1])); self.bad("expected exactly 1", reg=r)
        r = deepcopy(self.new_reg); r[-1]["exhibition_id"] = r[0]["exhibition_id"]; self.bad("duplicate exhibition_id", reg=r)
        r = deepcopy(self.new_reg); del r[-1]["editorial_approval"]; self.bad("not an editorial", reg=r)
        m = deepcopy(self.new_man); m["exhibitions"].insert(0, m["exhibitions"].pop()); self.bad("existing row", man=m)
        m = deepcopy(self.new_man); m["exhibitions"][0]["title_zh"] = "x"; self.bad("existing row", man=m)
        m = deepcopy(self.new_man); m["generated"] = "other"; self.bad("top-level key", man=m)
        m = deepcopy(self.new_man); m["exhibitions"][-1]["exhibition_id"] = "x"; self.bad("exhibition_id", man=m)
        m = deepcopy(self.new_man); m["exhibitions"].append({"museum": "z"}); self.bad("expected exactly 1", man=m)
        self.bad("archive.json changed", arc={"exhibitions": [{"x": 1}]})
        with self.assertRaises(drv.DiffViolation):
            drv.verify_exact_append(self.old_reg, self.old_reg, self.old_man, self.new_man, self.arc, self.arc)


class PublishTests(_Base):
    def pub(self, rep, protection=GOOD_PROTECTION, extra=None, **kw):
        return drv.publish(rep, protection=protection, allow_publish=True, run_wrap=self.rec_wrap(extra), **kw)

    def pushes(self):
        return [c for c in self.cmds if c[:2] == ["git", "push"]]

    def test_requires_explicit_allow_and_refuses_main_and_unbuilt(self):
        rep, wd, _ = self.build()
        with self.assertRaisesRegex(drv.DriverRefused, "allow_publish"):
            drv.publish(rep, protection=GOOD_PROTECTION)
        with self.assertRaisesRegex(drv.DriverRefused, "never main"):
            self.pub(dict(rep, branch="main"))
        with self.assertRaises(drv.DriverRefused):
            self.pub({"status": "already_minted"})
        self.assertEqual(self.pushes(), [])

    def test_protection_that_cannot_guarantee_up_to_date_fails_closed(self):
        rep, wd, _ = self.build()
        bad = (None, {}, {"required_status_checks": None}, {"required_status_checks": {"strict": False, "contexts": ["x"]}},
               {"required_status_checks": {"strict": True, "contexts": []}},
               dict(GOOD_PROTECTION, allow_force_pushes={"enabled": True}))
        for p in bad:
            with self.subTest(p=p):
                with self.assertRaises(drv.ProtectionUnverified):
                    self.pub(rep, protection=p)
        self.assertEqual(self.pushes(), [])
        self.assertEqual(self.bare_branches(), ["main"])

    def test_happy_path_pushes_one_branch_once_never_main(self):
        rep, wd, _ = self.build()
        main0 = rep["base"]
        out = self.pub(rep)
        self.assertEqual(out["status"], "pushed")
        self.assertIn("up to date", out["pr_body"])
        self.assertEqual(len(self.pushes()), 1)
        self.assertEqual(self.bare_branches(), ["main", "mint/github_pr-201"])
        self.assertEqual(self.main_sha(), main0)
        self.assertEqual(proto.git(self.s.bare, "rev-parse", "mint/github_pr-201").stdout.strip(), rep["commit"])
        self.assertEqual(self.pub(rep)["status"], "already_published")
        self.assertEqual(len(self.pushes()), 1, "a second call never pushes again")
        self.assert_never_reset_clean_or_force()

    def test_stale_base_and_concurrent_archive_change_cannot_silently_publish(self):
        for n, change in enumerate(("mint", "archive")):
            with self.subTest(change=change):
                rep, wd, _ = self.build(210 + n)
                w = self.s.work
                proto.git(w, "pull", "-q")
                if change == "archive":
                    doc = json.loads((w / "archive.json").read_text(encoding="utf-8"))
                    doc["exhibitions"].append({"museum": "z9", "title_zh": "昨夜の移動", "dates": "2026.01.01 - 2026.02.01"})
                    proto.write_like_archive_job(w / "archive.json", doc)
                else:
                    (w / "other.txt").write_text("another writer\n", encoding="utf-8")
                proto.git(w, "add", "-A")
                proto.git(w, *proto.GIT_ID, "commit", "-m", f"concurrent {change}")
                proto.git(w, "push")
                before = self.bare_branches()
                with self.assertRaises(drv.StaleBase):
                    self.pub(rep)
                self.assertEqual(self.bare_branches(), before, "nothing pushed")
        self.assertEqual(self.pushes(), [])

    def test_revoked_or_replaced_approval_blob_is_caught_at_publish(self):
        rep, wd, _ = self.build()
        rep2 = dict(rep, record=dict(rep["record"], merged_by="stranger"))
        with self.assertRaises(UnauthorizedApprover):
            self.pub(rep2)
        self.assertEqual(self.pushes(), [])

    def _amend(self, rep, wd, mutate):
        mutate(wd)
        proto.git(wd, "add", "-u")  # tracked files only: the transaction sidecars must not be what trips the check
        if (wd / "sneaky.txt").exists():
            proto.git(wd, "add", "sneaky.txt")
        proto.git(wd, *proto.GIT_ID, "commit", "-q", "--amend", "--no-edit")
        return dict(rep, commit=proto.git(wd, "rev-parse", "HEAD").stdout.strip())

    def test_a_tampered_local_commit_is_caught_at_publish_even_if_it_is_the_recorded_head(self):
        def extra_file(wd):
            (wd / "sneaky.txt").write_text("x\n", encoding="utf-8")

        def extra_row(wd):
            doc = json.loads((wd / drv.MANUAL).read_text(encoding="utf-8"))
            doc["exhibitions"].append({"museum": "z", "title_zh": "smuggled", "dates": "2027.01.01 - 2027.02.01"})
            proto.write_like_archive_job(wd / drv.MANUAL, doc)
        for n, tamper in enumerate((extra_file, extra_row)):
            with self.subTest(tamper=tamper.__name__):
                rep, wd, _ = self.build(230 + n)
                with self.assertRaises(drv.DiffViolation):
                    self.pub(self._amend(rep, wd, tamper))
        self.assertEqual(self.pushes(), [])

    def _porcelain_rejected(self, plain, args, check):
        if args[:2] == ["git", "push"]:
            return subprocess.CompletedProcess(args, 1, stdout="To x\n!\tHEAD:refs/heads/mint/github_pr-201\t[rejected] (fetch first)\n", stderr="")
        return plain(args, check=check)

    def test_known_rejection_is_not_retried(self):
        rep, wd, _ = self.build()
        with self.assertRaises(drv.PushRejected):
            self.pub(rep, extra=self._porcelain_rejected)
        self.assertEqual(len(self.pushes()), 1)

    def test_preexisting_remote_branch_at_another_commit_is_refused_without_pushing(self):
        rep, wd, _ = self.build()
        w = self.s.work
        proto.git(w, "pull", "-q")
        proto.git(w, "checkout", "-q", "-b", "tmp")
        (w / "x.txt").write_text("x\n", encoding="utf-8"); proto.git(w, "add", "x.txt")
        proto.git(w, *proto.GIT_ID, "commit", "-m", "other")
        proto.git(w, "push", "origin", "tmp:mint/github_pr-201")
        proto.git(w, "checkout", "-q", "main")
        with self.assertRaises(drv.PushRejected):
            self.pub(rep)
        self.assertEqual(self.pushes(), [])

    def test_ambiguous_push_error_that_actually_landed_is_reported_landed_and_never_repeated(self):
        rep, wd, _ = self.build()

        def landed_then_error(plain, args, check):
            if args[:2] == ["git", "push"]:
                plain(args, check=False)
                return subprocess.CompletedProcess(args, 128, stdout="", stderr="connection reset")
            return plain(args, check=check)
        out = self.pub(rep, extra=landed_then_error)
        self.assertEqual(out["status"], "landed_despite_error")
        self.assertEqual(len(self.pushes()), 1)

    def test_ambiguous_push_error_with_nothing_on_remote_is_unknown_not_retried(self):
        rep, wd, _ = self.build()

        def lost(plain, args, check):
            if args[:2] == ["git", "push"]:
                return subprocess.CompletedProcess(args, 128, stdout="", stderr="timeout")
            return plain(args, check=check)
        with self.assertRaisesRegex(drv.PushOutcomeUnknown, "absent"):
            self.pub(rep, extra=lost)
        self.assertEqual(len(self.pushes()), 1)

    def test_ambiguous_push_error_and_unreadable_remote_is_unknown(self):
        rep, wd, _ = self.build()
        state = {"pushed": False}

        def blind(plain, args, check):
            if args[:2] == ["git", "push"]:
                state["pushed"] = True
                return subprocess.CompletedProcess(args, 128, stdout="", stderr="network down")
            if state["pushed"] and args[:2] == ["git", "ls-remote"]:
                return subprocess.CompletedProcess(args, 128, stdout="", stderr="network down")
            return plain(args, check=check)
        with self.assertRaisesRegex(drv.PushOutcomeUnknown, "UNKNOWN"):
            self.pub(rep, extra=blind)
        self.assertEqual(len(self.pushes()), 1)


class UrlAndWantSeenPreservationTests(_Base):
    """Dynamic baseline (whatever the data currently holds), keys re-derived independently of the app."""

    def test_existing_urls_and_want_seen_keys_survive_the_append_and_controls_catch_shifts(self):
        rep, wd, _ = self.build(220, proto.items_for(1, "b220"))
        before = self.show("HEAD^", drv.MANUAL, wd)["exhibitions"]
        after = self.show("HEAD", drv.MANUAL, wd)["exhibitions"]
        u0, u1 = ordinal_urls(before), ordinal_urls(after)
        self.assertGreater(len(u0), 0)
        self.assertEqual({k: v for k, v in u1.items() if k in u0}, u0, "every baseline URL is unchanged")
        self.assertEqual(len(u1) - len(u0), 1, "exactly one URL added")
        # independent want/seen fixture: saved state built from the BASELINE rows by the independent derivation
        saved = {independent_key(r): True for r in before}
        keys_after = {independent_key(r) for r in after}
        self.assertEqual(len(keys_after), len(after), "no key collision after the append")
        self.assertTrue(set(saved) <= keys_after, "no saved want/seen entry is orphaned")
        self.assertEqual([independent_key(r) for r in after + before], [app_stable_key(r["museum"], r) for r in after + before],
                         "independent derivation == the app's own _stable_key")
        # negative controls: a front insert and a removal MUST be detected by the same checks
        shifted = deepcopy(after); shifted.insert(0, {"museum": before[0]["museum"], "title_zh": "front", "dates": "2027.01.01 - 2027.02.01"})
        self.assertNotEqual({k: v for k, v in ordinal_urls(shifted).items() if k in u0}, u0)
        removed = deepcopy(after); removed.pop(0)
        self.assertFalse(set(saved) <= {independent_key(r) for r in removed})


if __name__ == "__main__":
    unittest.main()
