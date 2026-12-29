"""Review-only tests for the inert real-layout driver (owner GO 2026-12-13, seven acceptance corrections).
Every repository is a disposable bare remote + fresh clones with SYNTHETIC data; every GitHub answer is an INJECTED
fixture (not production evidence); nothing real is read or written (the _Guard tearDown asserts the real
registry/manual bytes are unchanged) and nothing touches the network."""
import ast
import json
import os
import re
import subprocess
import unittest
from copy import deepcopy
from pathlib import Path
from unittest import mock

from scripts import exhibition_identity_editorial_approval as ap
from scripts import exhibition_identity_real_driver as drv
from tests import test_exhibition_identity_editorial_approval_verification as proto

ROOT = Path(__file__).resolve().parent.parent
_nodes = [n for n in ast.parse((ROOT / "app.py").read_text(encoding="utf-8")).body
          if isinstance(n, ast.FunctionDef) and n.name in {"_normalize_dates", "_stable_key"}]
assert len(_nodes) == 2, "app.py helper(s) renamed or removed"
_scope = {}
exec(compile(ast.Module(body=_nodes, type_ignores=[]), "app.py", "exec"), _scope)
app_stable_key = _scope["_stable_key"]

OWNER = drv.REAL_OWNER_LOGIN
GOOD_PROTECTION = {"required_status_checks": {"strict": True, "contexts": ["identity-full-suite"]},
                   "enforce_admins": {"enabled": True},
                   "allow_force_pushes": {"enabled": False}, "allow_deletions": {"enabled": False},
                   "required_pull_request_reviews": {"bypass_pull_request_allowances": {"users": [], "teams": [], "apps": []}}}
MINT_PR = 300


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


def layered(base, extras):
    """fetch that answers `extras` first (value or Exception to raise), else `base`."""
    def fetch(path):
        if path in extras:
            v = extras[path]
            if isinstance(v, Exception):
                raise v
            return deepcopy(v)
        return base(path)
    return fetch


class _Base(proto._Guard):
    BASE = f"/repos/{OWNER}/repo"

    def setUp(self):
        super().setUp()
        w = self.s.work
        proto.write_like_archive_job(w / "manual_exhibitions.json", {"generated": "g", "exhibitions": [proto.ROW_UNRELATED]})
        proto.write_like_archive_job(w / "archive.json", {"exhibitions": [proto.ROW_ARCHIVED]})
        museums = [{"id": "u1"}, {"id": "a1"}] + [{"id": f"b{p}-m{i}"} for p in range(200, 300) for i in (1, 2)]
        (w / "museums_master.json").write_text(json.dumps({"museums": museums}, ensure_ascii=False), encoding="utf-8")
        proto.git(w, "mv", "registry.json", drv.REAL_REGISTRY)
        proto.git(w, "add", "manual_exhibitions.json", "archive.json", "museums_master.json")
        proto.git(w, *proto.GIT_ID, "commit", "-m", "real-layout seed")
        proto.git(w, "push")
        self.cmds = []
        self.n = 0
        self._homeenv = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull,
                                                   "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                                                   "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"})
        self._homeenv.start()
        self.addCleanup(self._homeenv.stop)

    @property
    def allowed(self):
        return {str(self.s.bare)}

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

    def merged(self, pr, items, method="squash", commits=None):
        path = f"{proto.PENDING_DIR}batch-{pr}.json"
        mc, head = proto.OwnerDecisionTests.merge_pr(self, pr, commits or [{path: items}], method)
        return mc, head

    def api(self, pr, mc, head, **kw):
        kw.setdefault("owner_id", drv.REAL_OWNER_ID)
        owner_id = kw.pop("owner_id")
        return proto.fake_public_api(OWNER, owner_id, mc=mc, head=head, pr_number=pr, **kw)

    def good_extras(self):
        w = split_ruleset_world(self.BASE)
        w[f"{self.BASE}/branches/main/protection"] = ap.PublicApiUnavailable("403")
        w[f"{self.BASE}/rulesets"] = ap.PublicApiUnavailable("403")
        return w

    def build(self, pr=201, items=None, method="squash", api_kw=None, **kw):
        items = items or proto.items_for(1, f"b{pr}")
        mc, head = self.merged(pr, items, method)
        fetch = layered(self.api(pr, mc, head, **(api_kw or {})), self.good_extras())
        wd = self.wd()
        rep = drv.build_mint_branch(self.s.bare, wd, pr, fetch=fetch, repo_name="repo", allowed_urls=self.allowed,
                                    run_wrap=self.rec_wrap(), **kw)
        self.fetch, self.mc, self.head = fetch, mc, head
        return rep, wd, mc

    def build_raises(self, exc, pr, items=None, method="squash", commits=None, api_kw=None, regex=None, **kw):
        mc, head = self.merged(pr, items or proto.items_for(1, f"b{pr}"), method, commits)
        fetch = layered(self.api(pr, mc, head, **(api_kw or {})), self.good_extras())
        wd = self.wd()
        with self.assertRaisesRegex(exc, regex or "") as cm:
            drv.build_mint_branch(self.s.bare, wd, pr, fetch=fetch, repo_name="repo", allowed_urls=kw.pop("allowed_urls", self.allowed),
                                  run_wrap=kw.pop("run_wrap", self.rec_wrap()), **kw)
        return cm.exception, wd

    def assert_never_reset_clean_or_force(self):
        bad = [c for c in self.cmds if c[:2] in (["git", "reset"], ["git", "clean"]) or "-f" in c or "--force" in c]
        self.assertEqual(bad, [])

    def show(self, rev, path, cwd):
        return json.loads(proto.git(cwd, "show", f"{rev}:{path}").stdout)

    def runner(self, wd):
        return lambda args, check=False: subprocess.run(args, cwd=wd, capture_output=True, text=True)


class BuildTests(_Base):
    def test_builds_exact_two_file_append_locally_and_never_touches_main_or_the_remote(self):
        branches0 = self.bare_branches()
        rep, wd, _ = self.build()
        main0 = rep["base"]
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
        self.assertEqual(self.bare_branches(), branches0 + ["pr-201"], "nothing pushed (pr-201 is the fixture's PR head)")
        self.assertFalse([c for c in self.cmds if c[:2] == ["git", "push"]])
        self.assertEqual(proto.git(wd, "status", "--porcelain").stdout.replace("?? exhibition_identity_registry.json.lock", "")
                         .replace("?? exhibition_identity_registry.json.backup", "").strip(), "", "only transaction sidecars remain")
        self.assert_never_reset_clean_or_force()

    def test_non_empty_target_directory_is_refused_and_left_untouched(self):
        mc, head = self.merged(202, proto.items_for(1, "b202"))
        fetch = self.api(202, mc, head)
        wd = self.wd()
        wd.mkdir()
        (wd / "precious.txt").write_text("mine\n", encoding="utf-8")
        with self.assertRaisesRegex(drv.DriverRefused, "not empty"):
            drv.build_mint_branch(self.s.bare, wd, 202, fetch=fetch, repo_name="repo", allowed_urls=self.allowed)
        self.assertEqual([p.name for p in wd.iterdir()], ["precious.txt"])
        empty = self.wd()
        empty.mkdir()
        self.assertEqual(drv.build_mint_branch(self.s.bare, empty, 202, fetch=fetch, repo_name="repo", allowed_urls=self.allowed)["status"], "built")

    def test_scratch_layout_is_refused(self):
        other = Path(self._tmp.name) / "other"
        other.mkdir()
        s2 = proto.Scratch(str(other))
        mc, head = proto.OwnerDecisionTests.merge_pr(type("X", (), {"s": s2})(), 203, [{f"{proto.PENDING_DIR}batch-203.json": proto.items_for(1, "b203")}], "squash")
        with self.assertRaises(drv.WrongLayout):
            drv.build_mint_branch(s2.bare, self.wd(), 203, fetch=self.api(203, mc, head), repo_name="repo", allowed_urls={str(s2.bare)})

    def test_a_repository_carrying_BOTH_layouts_is_refused(self):
        w = self.s.work
        (w / "registry.json").write_text("{}", encoding="utf-8")
        proto.git(w, "add", "registry.json")
        proto.git(w, *proto.GIT_ID, "commit", "-m", "both layouts")
        proto.git(w, "push")
        self.build_raises(drv.WrongLayout, 209)

    def test_missing_archive_or_museums_file_is_refused(self):
        for n, name in enumerate(("archive.json", "museums_master.json")):
            with self.subTest(name=name):
                w = self.s.work
                proto.git(w, "pull", "-q")
                proto.git(w, "rm", "-q", name)
                proto.git(w, *proto.GIT_ID, "commit", "-m", f"drop {name}")
                proto.git(w, "push")
                self.build_raises(drv.WrongLayout, 240 + n)
                proto.git(w, "pull", "-q", "--no-rebase", "--no-edit")
                self._restore(w, name)

    @staticmethod
    def _restore(w, name):
        out = proto.git(w, "log", "--format=%H", "-n", "1", "--diff-filter=D", "--", name).stdout.strip()
        proto.git(w, "checkout", "-q", out + "^", "--", name)
        proto.git(w, "add", name)
        proto.git(w, *proto.GIT_ID, "commit", "-q", "-m", f"restore {name}")
        proto.git(w, "push", "-q")

    def test_probe_D_museum_absent_from_museums_master_is_refused(self):
        items = [{"key": "01", "payload": {"museum": "no-such-museum", "title_zh": "迷子の展", "dates": "2027.07.01 - 2027.08.01", "link": "https://example.org/fixture", "added_at": "2026-12-01T00:00:00+09:00"}}]
        exc, _ = self.build_raises(drv.DriverRefused, 250, items=items, regex="museum id")
        self.assertEqual(self.bare_branches(), ["main", "pr-250"])

    def test_wrong_merger_wrong_numeric_id_and_non_public_evidence_are_refused(self):
        mc, head = self.merged(204, proto.items_for(1, "b204"))
        stranger = {"login": "stranger", "id": 5, "type": "User"}
        lookalike_id = proto.fake_public_api(OWNER, 999, mc=mc, head=head, pr_number=204)  # same login, a DIFFERENT account id
        cases = {"stranger merger": self.api(204, mc, head, merger=stranger),
                 "numeric id differs": lookalike_id,
                 "api unavailable": self.api(204, mc, head, fail_path=f"{self.BASE}/issues/204/events"),
                 "private repo": self.api(204, mc, head, private=True)}
        for label, fetch in cases.items():
            with self.subTest(label):
                with self.assertRaises(ap.ApprovalRejected):
                    drv.build_mint_branch(self.s.bare, self.wd(), 204, fetch=fetch, repo_name="repo", allowed_urls=self.allowed)

    def test_the_driver_derives_the_record_itself_so_a_caller_cannot_inject_one(self):
        with self.assertRaises(TypeError):
            drv.build_mint_branch(self.s.bare, self.wd(), 1, {"merged_by": OWNER}, repo_name="repo", allowed_urls=self.allowed)  # no fetch, no record arg

    def test_rebase_merge_and_wrong_head_sha_are_refused(self):
        p = lambda pr: f"{proto.PENDING_DIR}batch-{pr}.json"
        items = proto.items_for(2, "b260")
        self.build_raises(ap.AmbiguousApproval, 260, items=items, method="rebase", commits=[{p(260): items[:1]}, {p(260): items}])
        items = proto.items_for(1, "b261")
        mc, head = self.merged(261, items)
        wrong = proto.git(self.s.bare, "rev-parse", mc + "^").stdout.strip()  # a real commit, but not the PR head
        fetch = layered(self.api(261, mc, wrong), self.good_extras())
        with self.assertRaises(ap.ApprovalRejected):
            drv.build_mint_branch(self.s.bare, self.wd(), 261, fetch=fetch, repo_name="repo", allowed_urls=self.allowed)

    def test_more_than_one_item_is_refused(self):
        self.build_raises(drv.DriverRefused, 205, items=proto.items_for(2, "b205"), regex="exactly 1")

    def test_duplicate_of_an_existing_unregistered_manual_row_is_refused(self):
        row = proto.ROW_UNRELATED
        item = [{"key": "01", "payload": {"museum": row["museum"], "title_zh": row["title_zh"], "dates": row["dates"], "link": "https://example.org/fixture", "added_at": "2026-12-01T00:00:00+09:00"}}]
        self.build_raises(ap.UnregisteredDuplicateRefused, 207, items=item)

    def test_local_commit_failure_is_a_known_local_failure_nothing_pushed_nothing_reset(self):
        wdbox = {}

        def hook(plain, args, check):
            if args[:2] == ["git", "-c"] and "commit" in args:
                h = Path(args and wdbox["wd"]) / ".git" / "hooks" / "pre-commit"
                h.write_text("#!/bin/sh\necho no >&2\nexit 1\n", encoding="utf-8")
                h.chmod(0o755)
            return plain(args, check=check)
        wd = self.wd()
        wdbox["wd"] = wd
        mc, head = self.merged(208, proto.items_for(1, "b208"))
        fetch = layered(self.api(208, mc, head), self.good_extras())
        with self.assertRaises(drv.LocalFailure):
            drv.build_mint_branch(self.s.bare, wd, 208, fetch=fetch, repo_name="repo", allowed_urls=self.allowed, run_wrap=self.rec_wrap(hook))
        self.assertEqual(sorted(proto.git(wd, "diff", "--cached", "--name-only").stdout.split()),
                         ["exhibition_identity_registry.json", "manual_exhibitions.json"], "state preserved for inspection")
        self.assertEqual(self.bare_branches(), ["main", "pr-208"])
        self.assert_never_reset_clean_or_force()


class DestinationTests(_Base):
    def test_clone_source_that_is_not_the_canonical_repository_is_refused_before_cloning(self):
        wd = self.wd()
        mc, head = self.merged(270, proto.items_for(1, "b270"))
        with self.assertRaises(drv.WrongDestination):
            drv.build_mint_branch(self.s.bare, wd, 270, fetch=self.api(270, mc, head), repo_name="repo", allowed_urls={"https://github.com/someone/else"})
        self.assertFalse(wd.exists(), "nothing was cloned")

    def test_a_global_insteadOf_or_pushInsteadOf_rewrite_is_refused(self):
        for n, key in enumerate(("insteadOf", "pushInsteadOf")):
            with self.subTest(key=key):
                cfg = Path(self._tmp.name) / f"gitconfig{n}"
                cfg.write_text(f'[url "/somewhere/else/"]\n\t{key} = {self.s.bare}\n', encoding="utf-8")
                mc, head = self.merged(271 + n, proto.items_for(1, f"b{271 + n}"))
                with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(cfg)}):
                    wd = self.wd()
                    with self.assertRaisesRegex(drv.WrongDestination, "is configured"):
                        drv.build_mint_branch(self.s.bare, wd, 271 + n, fetch=self.api(271 + n, mc, head), repo_name="repo", allowed_urls=self.allowed)

    def test_a_push_url_that_differs_from_the_fetch_url_is_refused(self):
        state = {}

        def hook(plain, args, check):
            if args[:3] == ["git", "config", "--get-regexp"] and "done" not in state and Path(self.last_wd, ".git").exists():
                state["done"] = True
                plain(["git", "remote", "set-url", "--push", "origin", "/elsewhere/other.git"], check=False)
            return plain(args, check=check)
        mc, head = self.merged(273, proto.items_for(1, "b273"))
        self.last_wd = self.wd()
        with self.assertRaisesRegex(drv.WrongDestination, "push URL"):
            drv.build_mint_branch(self.s.bare, self.last_wd, 273, fetch=self.api(273, mc, head), repo_name="repo",
                                  allowed_urls=self.allowed, run_wrap=self.rec_wrap(hook))

    def test_publish_rechecks_the_destination(self):
        rep, wd, _ = self.build(274)
        proto.git(wd, "remote", "set-url", "--push", "origin", "/elsewhere/other.git")
        with self.assertRaises(drv.WrongDestination):
            drv.publish(rep, fetch=self.fetch, allow_publish=True)
        self.assertEqual(self.bare_branches(), ["main", "pr-274"])


class VerifyExactAppendTests(unittest.TestCase):
    def setUp(self):
        a = "11111111-1111-4111-8111-111111111111"
        self.old_reg = [{"exhibition_id": a, "museum": "m", "title_zh": "a", "dates": "d"}]
        nid = "22222222-2222-4222-8222-222222222222"
        self.new_reg = self.old_reg + [{"exhibition_id": nid, "museum": "n", "title_zh": "t", "dates": "d2", "link": "https://example.org/fixture", "added_at": "2026-12-01T00:00:00+09:00",
                                        "create_request_id": "editorial:github_pr:1/01", "editorial_approval": {"x": 1}}]
        self.old_man = {"generated": "g", "exhibitions": [{"museum": "m", "title_zh": "a", "dates": "d", "exhibition_id": a}]}
        self.new_man = deepcopy(self.old_man)
        self.new_man["exhibitions"].append({"museum": "n", "title_zh": "t", "dates": "d2", "link": "https://example.org/fixture", "added_at": "2026-12-01T00:00:00+09:00", "exhibition_id": nid})
        self.arc = {"exhibitions": []}
        self.env = {"schema": 1}

    def check(self, reg=None, man=None, arc=None, env_new=None):
        drv.verify_exact_append(self.old_reg, reg or self.new_reg, self.old_man, man or self.new_man, self.arc,
                                arc if arc is not None else self.arc, self.env, env_new if env_new is not None else self.env)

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

    def test_probe_C_registry_envelope_change_is_refused(self):
        self.bad("registry envelope", env_new={"schema": 2})
        self.bad("registry envelope", env_new={"schema": 1, "extra": True})


class ReplayPureTests(unittest.TestCase):
    def setUp(self):
        self.approval = {"batch_id": "github_pr:5", "merge_commit": "m", "merged_by": OWNER, "batch_sha256": "s"}
        self.items = [{"key": "01", "payload": {"museum": "m1", "title_zh": "t", "dates": "d", "link": "https://example.org/fixture", "added_at": "2026-12-01T00:00:00+09:00"}}]
        rec = {"exhibition_id": "11111111-1111-4111-8111-111111111111", "museum": "m1", "title_zh": "t", "dates": "d", "link": "https://example.org/fixture", "added_at": "2026-12-01T00:00:00+09:00",
               "create_request_id": "editorial:github_pr:5/01",
               "editorial_approval": dict(self.approval, submission_id="github_pr:5/01"),
               "source": ap.item_source("github_pr:5", self.items[0])}
        self.reg = [rec]
        self.rows = [{"museum": "m1", "title_zh": "t", "dates": "d", "exhibition_id": rec["exhibition_id"]}]

    def check(self, reg=None, rows=None):
        with mock.patch.object(ap, "scan_registry_integrity", return_value=None):
            drv.verify_replay(self.items, self.approval, reg or self.reg, rows if rows is not None else self.rows, [])

    def test_exact_match_passes_and_each_deviation_is_a_mismatch(self):
        self.check()
        cases = []
        r = deepcopy(self.reg); r[0]["editorial_approval"]["batch_sha256"] = "other"; cases.append(r)
        r = deepcopy(self.reg); r[0]["title_zh"] = "tampered"; cases.append(r)
        r = deepcopy(self.reg); r[0]["source"] = {"x": 1}; cases.append(r)
        r = deepcopy(self.reg); r.append(dict(r[0], exhibition_id="22222222-2222-4222-8222-222222222222")); cases.append(r)
        r = deepcopy(self.reg); r[0]["create_request_id"] = "editorial:github_pr:5/02"; cases.append(r)
        r = deepcopy(self.reg); r.append(dict(r[0], exhibition_id="33333333-3333-4333-8333-333333333333", create_request_id="editorial:github_pr:5/99")); cases.append(r)
        for reg in cases:
            with self.subTest(reg=reg):
                with self.assertRaises(drv.ReplayMismatch):
                    self.check(reg=reg)
        with self.assertRaises(drv.ReplayMismatch):
            self.check(rows=[])  # not published in manual/archive


class ReplayTests(_Base):
    def landed(self, pr):
        rep, wd, mc = self.build(pr)
        proto.git(wd, "push", "origin", "HEAD:main")  # test-only: the owner's merge of the mint PR, in a LOCAL bare remote
        return rep, wd

    def rebuild(self, pr):
        return drv.build_mint_branch(self.s.bare, self.wd(), pr, fetch=self.fetch, repo_name="repo", allowed_urls=self.allowed)

    def test_replay_after_the_mint_landed_on_main_builds_nothing(self):
        self.landed(206)
        main1 = self.main_sha()
        self.assertEqual(self.rebuild(206)["status"], "already_minted")
        self.assertEqual(self.main_sha(), main1)

    def test_probe_B_bogus_same_prefix_record_is_not_already_minted(self):
        rep, wd = self.landed(280)
        for n, tamper in enumerate(("stamp", "payload", "unpublished")):
            with self.subTest(tamper=tamper):
                w = self.s.work
                proto.git(w, "pull", "-q")
                reg = json.loads((w / drv.REAL_REGISTRY).read_text(encoding="utf-8"))
                man = json.loads((w / drv.MANUAL).read_text(encoding="utf-8"))
                if tamper == "stamp":
                    reg["exhibitions"][-1]["editorial_approval"]["batch_sha256"] = "forged"
                elif tamper == "payload":
                    reg["exhibitions"][-1]["title_zh"] = "改ざん"
                    man["exhibitions"][-1]["title_zh"] = "改ざん"
                else:
                    man["exhibitions"].pop()
                (w / drv.REAL_REGISTRY).write_text(json.dumps(reg, ensure_ascii=False), encoding="utf-8")
                proto.write_like_archive_job(w / drv.MANUAL, man)
                proto.git(w, "add", "-u")
                proto.git(w, *proto.GIT_ID, "commit", "-m", f"tamper {tamper}")
                proto.git(w, "push")
                with self.assertRaises(drv.ReplayMismatch):
                    self.rebuild(280)
                proto.git(w, "revert", "--no-edit", "HEAD")
                proto.git(w, "push")


class PublishTests(_Base):
    def pub(self, rep, fetch=None, extra=None, **kw):
        return drv.publish(rep, fetch=fetch or self.fetch, allow_publish=True, run_wrap=self.rec_wrap(extra), **kw)

    def pushes(self):
        return [c for c in self.cmds if c[:2] == ["git", "push"]]

    def test_requires_explicit_allow_and_refuses_main_and_unbuilt(self):
        rep, wd, _ = self.build()
        with self.assertRaisesRegex(drv.DriverRefused, "allow_publish"):
            drv.publish(rep, fetch=self.fetch)
        with self.assertRaisesRegex(drv.DriverRefused, "never main"):
            self.pub(dict(rep, branch="main"))
        with self.assertRaises(drv.DriverRefused):
            self.pub({"status": "already_minted"})
        self.assertEqual(self.pushes(), [])

    def test_ruleset_evidence_is_mandatory_and_classic_never_substitutes(self):
        rep, wd, _ = self.build()
        B = self.BASE
        eff, lst = f"{B}/rules/branches/main?per_page=100", f"{B}/rulesets?per_page=100&includes_parents=true"
        unavailable = ap.PublicApiUnavailable("403 not authorised")
        pr_only = [r for r in split_ruleset_world(B)[eff] if r["type"] != "pull_request"]
        variants = {
            "effective rules unreadable": {eff: unavailable},
            "ruleset list unreadable": {lst: unavailable},
            "current two-rule configuration": {eff: [r for r in split_ruleset_world(B)[eff] if r["type"] in ("deletion", "non_fast_forward")]},
            "pull_request rule missing": {eff: pr_only},
            "ruleset list empty": {lst: []},
            "effective rules malformed": {eff: {"message": "x"}},
        }
        for label, extras in variants.items():
            for classic_label, classic in (("classic passes", {f"{B}/branches/main/protection": GOOD_PROTECTION, f"{B}/rulesets": []}),
                                           ("classic unreadable", {})):
                with self.subTest(f"{label} / {classic_label}"):
                    with self.assertRaises(drv.ProtectionUnverified):
                        self.pub(rep, fetch=layered(self.fetch, {**classic, **extras}))
        self.assertEqual(self.pushes(), [])
        self.assertEqual(self.bare_branches(), ["main", "pr-201"])

    def test_weak_or_absent_classic_protection_cannot_weaken_proven_rulesets(self):
        rep, wd, _ = self.build()
        B = self.BASE
        for label, prot in (("absent", None), ("enforce_admins off", dict(GOOD_PROTECTION, enforce_admins={"enabled": False})),
                            ("unreadable", ap.PublicApiUnavailable("403"))):
            with self.subTest(label):
                out = self.pub(rep, fetch=layered(self.fetch, {f"{B}/branches/main/protection": prot}))
                self.assertIn(out["status"], ("pushed", "already_published"))

    def test_disabled_ruleset_with_bypass_actors_does_not_block(self):
        rep, wd, _ = self.build()
        B = self.BASE
        lst = f"{B}/rulesets?per_page=100&includes_parents=true"
        listing = split_ruleset_world(B)[lst] + [{"id": 7, "enforcement": "disabled"}]
        out = self.pub(rep, fetch=layered(self.fetch, {lst: listing, f"{B}/rulesets/7": {"id": 7, "enforcement": "disabled", "bypass_actors": [{"actor_id": 5}]}}))
        self.assertEqual(out["status"], "pushed")

    def test_happy_path_pushes_one_branch_once_never_main(self):
        rep, wd, _ = self.build()
        main0 = rep["base"]
        out = self.pub(rep)
        self.assertEqual(out["status"], "pushed")
        self.assertIn("Update branch", out["pr_body"])
        self.assertEqual(len(self.pushes()), 1)
        self.assertEqual(self.bare_branches(), ["main", "mint/github_pr-201", "pr-201"])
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
                    doc["exhibitions"].append({"museum": "z9", "title_zh": "昨夜の移動", "dates": "2026.01.01 - 2026.02.01", "link": "https://example.org/fixture", "added_at": "2026-12-01T00:00:00+09:00"})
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

    def test_approval_evidence_is_rederived_at_publish_not_trusted_from_the_report(self):
        rep, wd, mc = self.build()
        stranger = {"login": "stranger", "id": 5, "type": "User"}
        cases = {"stranger": self.api(201, mc, self.head, merger=stranger),
                 "numeric id": proto.fake_public_api(OWNER, 999, mc=mc, head=self.head, pr_number=201)}
        for label, base in cases.items():
            with self.subTest(label):
                with self.assertRaises(ap.ApprovalRejected):
                    self.pub(rep, fetch=layered(base, self.good_extras()))
        # a report that CLAIMS a different approval/record does not change what the fresh evidence says
        rep2 = dict(rep, binding=dict(rep["binding"], merged_by="stranger"))
        with self.assertRaises(drv.StaleBase):
            self.pub(rep2)
        self.assertEqual(self.pushes(), [])

    def _amend(self, wd, mutate):
        mutate(wd)
        proto.git(wd, "add", "-u")
        if (wd / "sneaky.txt").exists():
            proto.git(wd, "add", "sneaky.txt")
        proto.git(wd, *proto.GIT_ID, "commit", "-q", "--amend", "--no-edit")
        return proto.git(wd, "rev-parse", "HEAD").stdout.strip()

    @staticmethod
    def _load(wd, name):
        return json.loads((wd / name).read_text(encoding="utf-8"))

    def test_tampered_local_commits_are_caught_at_publish_even_if_recorded_as_the_head(self):
        def extra_file(wd):
            (wd / "sneaky.txt").write_text("x\n", encoding="utf-8")

        def extra_row(wd):
            doc = self._load(wd, drv.MANUAL)
            doc["exhibitions"].append({"museum": "z", "title_zh": "smuggled", "dates": "2027.01.01 - 2027.02.01", "link": "https://example.org/fixture", "added_at": "2026-12-01T00:00:00+09:00"})
            proto.write_like_archive_job(wd / drv.MANUAL, doc)

        def probe_A_consistent_title_tamper(wd):
            reg, man = self._load(wd, drv.REAL_REGISTRY), self._load(wd, drv.MANUAL)
            reg["exhibitions"][-1]["title_zh"] = "別の展"
            man["exhibitions"][-1]["title_zh"] = "別の展"
            (wd / drv.REAL_REGISTRY).write_text(json.dumps(reg, ensure_ascii=False), encoding="utf-8")
            proto.write_like_archive_job(wd / drv.MANUAL, man)

        def extra_row_key(wd):
            man = self._load(wd, drv.MANUAL)
            man["exhibitions"][-1]["description"] = "smuggled text"
            proto.write_like_archive_job(wd / drv.MANUAL, man)

        def stamp_tamper(wd):
            reg = self._load(wd, drv.REAL_REGISTRY)
            reg["exhibitions"][-1]["editorial_approval"]["batch_sha256"] = "forged"
            (wd / drv.REAL_REGISTRY).write_text(json.dumps(reg, ensure_ascii=False), encoding="utf-8")

        def probe_C_envelope_tamper(wd):
            reg = self._load(wd, drv.REAL_REGISTRY)
            reg["schema_version"] = "tampered"
            (wd / drv.REAL_REGISTRY).write_text(json.dumps(reg, ensure_ascii=False), encoding="utf-8")

        for n, tamper in enumerate((extra_file, extra_row, probe_A_consistent_title_tamper, extra_row_key, stamp_tamper, probe_C_envelope_tamper)):
            with self.subTest(tamper=tamper.__name__):
                rep, wd, _ = self.build(230 + n)
                if tamper is probe_C_envelope_tamper:
                    self.assertIn("schema_version", self._load(wd, drv.REAL_REGISTRY), "fixture registry has an envelope key to tamper with")
                new_head = self._amend(wd, tamper)
                with self.assertRaises(drv.DiffViolation):
                    self.pub(dict(rep, commit=new_head))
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


class FinalVerificationTests(_Base):
    def published(self, pr):
        rep, wd, _ = self.build(pr)
        drv.publish(rep, fetch=self.fetch, allow_publish=True)
        return dict(rep, mint_pr=MINT_PR), wd

    def pr_view(self, rep, **over):
        pr = {"state": "open", "merged": False, "head": {"sha": rep["commit"]}, "base": {"ref": "main", "sha": rep["base"]},
              "mergeable_state": "clean"}
        pr.update(over)
        return layered(self.fetch, {f"{self.BASE}/pulls/{MINT_PR}": pr})

    def test_pr_head_and_base_must_be_exactly_the_verified_ones(self):
        rep, wd = self.published(290)
        drv.verify_mint_pr(rep, fetch=self.pr_view(rep))  # passes
        bad = {"head differs (Update branch / force push)": {"head": {"sha": "f" * 40}},
               "base differs": {"base": {"ref": "main", "sha": "e" * 40}},
               "base is not main": {"base": {"ref": "dev", "sha": rep["base"]}},
               "behind": {"mergeable_state": "behind"},
               "conflicting": {"mergeable_state": "dirty"},
               "state unknown": {"mergeable_state": "unknown"}}
        for label, over in bad.items():
            with self.subTest(label):
                with self.assertRaises(drv.StaleBase):
                    drv.verify_mint_pr(rep, fetch=self.pr_view(rep, **over))
        with self.assertRaises(drv.DriverRefused):
            drv.verify_mint_pr(rep, fetch=self.pr_view(rep, state="closed"))
        with self.assertRaises(drv.StaleBase):
            drv.verify_mint_pr(rep, fetch=layered(self.fetch, {f"{self.BASE}/pulls/{MINT_PR}": ap.PublicApiUnavailable("404")}))

    def test_pr_check_fails_closed_when_ruleset_protection_is_lost(self):
        rep, wd = self.published(291)
        B = self.BASE
        gone = [r for r in split_ruleset_world(B)[f"{B}/rules/branches/main?per_page=100"] if r["type"] != "required_status_checks"]
        weak = layered(self.pr_view(rep), {f"{B}/rules/branches/main?per_page=100": gone,
                                           f"{B}/branches/main/protection": GOOD_PROTECTION, f"{B}/rulesets": []})
        with self.assertRaises(drv.ProtectionUnverified):
            drv.verify_mint_pr(rep, fetch=weak)

    def _owner_squash_merge(self):
        sub = self.s.submitter
        proto.git(sub, "fetch")
        proto.git(sub, "checkout", "-B", "main", "origin/main")
        proto.git(sub, "merge", "--squash", "origin/mint/github_pr-292")
        proto.git(sub, *proto.GIT_ID, "commit", "-m", "Squash merge mint")
        proto.git(sub, "push", "origin", "main")
        return proto.git(sub, "rev-parse", "HEAD").stdout.strip()

    def merged_view(self, mc, merger_id=drv.REAL_OWNER_ID):
        return layered(self.fetch, {f"{self.BASE}/pulls/{MINT_PR}": {"merged": True, "merge_commit_sha": mc, "merged_by": {"login": OWNER, "id": merger_id}}})

    def test_merged_tree_must_equal_the_verified_tree(self):
        rep, wd = self.published(292)
        mc = self._owner_squash_merge()
        self.assertEqual(drv.verify_merged_result(rep, self.runner(wd), fetch=self.merged_view(mc)), mc)

    def test_tree_differs_with_correct_parent_and_parent_differs_with_equal_tree_are_each_refused(self):
        rep, wd = self.published(294)
        sub = self.s.submitter
        proto.git(sub, "fetch")
        proto.git(sub, "checkout", "-B", "main", "origin/main")
        proto.git(sub, "merge", "--squash", "origin/mint/github_pr-294")
        (sub / "rode-along.txt").write_text("extra\n", encoding="utf-8")
        proto.git(sub, "add", "rode-along.txt")
        proto.git(sub, *proto.GIT_ID, "commit", "-m", "squash with a rider")
        proto.git(sub, "push", "origin", "main")
        mc = proto.git(sub, "rev-parse", "HEAD").stdout.strip()
        with self.assertRaisesRegex(drv.StaleBase, "tree"):
            drv.verify_merged_result(rep, self.runner(wd), fetch=self.merged_view(mc))
        rep2, wd2 = self.published(295)
        proto.git(sub, "fetch")
        proto.git(sub, "checkout", "-B", "main", "origin/main")
        proto.git(sub, *proto.GIT_ID, "commit", "--allow-empty", "-m", "empty concurrent commit")
        proto.git(sub, "merge", "--squash", "origin/mint/github_pr-295")
        proto.git(sub, *proto.GIT_ID, "commit", "-m", "squash after an empty commit")
        proto.git(sub, "push", "origin", "main")
        mc2 = proto.git(sub, "rev-parse", "HEAD").stdout.strip()
        with self.assertRaisesRegex(drv.StaleBase, "parent"):
            drv.verify_merged_result(rep2, self.runner(wd2), fetch=self.merged_view(mc2))

    def test_a_concurrent_change_or_foreign_merger_makes_the_merged_result_unverified(self):
        rep, wd = self.published(293)
        sub = self.s.submitter
        proto.git(sub, "fetch")
        proto.git(sub, "checkout", "-B", "main", "origin/main")
        (sub / "concurrent.txt").write_text("landed in between\n", encoding="utf-8")
        proto.git(sub, "add", "concurrent.txt")
        proto.git(sub, *proto.GIT_ID, "commit", "-m", "concurrent")
        proto.git(sub, "push", "origin", "main")
        proto.git(sub, "merge", "--squash", "origin/mint/github_pr-293")
        proto.git(sub, *proto.GIT_ID, "commit", "-m", "Squash merge mint on a moved main")
        proto.git(sub, "push", "origin", "main")
        mc = proto.git(sub, "rev-parse", "HEAD").stdout.strip()
        with self.assertRaises(drv.StaleBase):
            drv.verify_merged_result(rep, self.runner(wd), fetch=self.merged_view(mc))
        with self.assertRaises(drv.DriverRefused):
            drv.verify_merged_result(rep, self.runner(wd), fetch=self.merged_view(mc, merger_id=5))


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
        saved = {independent_key(r): True for r in before}
        keys_after = {independent_key(r) for r in after}
        self.assertEqual(len(keys_after), len(after), "no key collision after the append")
        self.assertTrue(set(saved) <= keys_after, "no saved want/seen entry is orphaned")
        self.assertEqual([independent_key(r) for r in after + before], [app_stable_key(r["museum"], r) for r in after + before],
                         "independent derivation == the app's own _stable_key")
        shifted = deepcopy(after); shifted.insert(0, {"museum": before[0]["museum"], "title_zh": "front", "dates": "2027.01.01 - 2027.02.01", "link": "https://example.org/fixture", "added_at": "2026-12-01T00:00:00+09:00"})
        self.assertNotEqual({k: v for k, v in ordinal_urls(shifted).items() if k in u0}, u0)
        removed = deepcopy(after); removed.pop(0)
        self.assertFalse(set(saved) <= {independent_key(r) for r in removed})


SEVEN = ["audit", "browser", "seo", "venue-python", "holiday-tests", "venue-browser (chromium)", "venue-browser (webkit)"]
RS_ID = 4242
EXISTING_RS_ID = 29259398


def good_ruleset_world(base):
    """Fixture (NOT live evidence) of the temporary pilot ruleset the driver is willing to accept."""
    checks = [{"context": c, "integration_id": 15368} for c in SEVEN]
    rules = [{"type": "deletion"}, {"type": "non_fast_forward"},
             {"type": "pull_request", "parameters": {"allowed_merge_methods": ["merge"]}},
             {"type": "required_status_checks", "parameters": {"strict_required_status_checks_policy": True,
                                                              "required_status_checks": checks}}]
    eff = [dict(r, ruleset_id=RS_ID, ruleset_source_type="Repository", ruleset_source=base) for r in rules]
    detail = {"id": RS_ID, "enforcement": "active", "bypass_actors": [], "current_user_can_bypass": "never", "rules": rules}
    return {f"{base}/rules/branches/main?per_page=100": eff,
            f"{base}/rulesets?per_page=100&includes_parents=true": [{"id": RS_ID, "name": "pilot", "enforcement": "active"}],
            f"{base}/rulesets/{RS_ID}": detail}


def split_ruleset_world(base):
    """The planned production layout (fixture, NOT live evidence): the existing ruleset 29259398 keeps deletion and
    non_fast_forward; the temporary window ruleset carries ONLY pull_request (merge only) + the seven strict checks."""
    w = good_ruleset_world(base)
    eff_k, lst_k, det_k = f"{base}/rules/branches/main?per_page=100", f"{base}/rulesets?per_page=100&includes_parents=true", f"{base}/rulesets/{RS_ID}"
    window = [r for r in w[eff_k] if r["type"] in ("pull_request", "required_status_checks")]
    existing = [{"type": t, "ruleset_id": EXISTING_RS_ID, "ruleset_source_type": "Repository", "ruleset_source": base} for t in ("deletion", "non_fast_forward")]
    w[eff_k] = existing + window
    w[lst_k] = [{"id": EXISTING_RS_ID, "name": "main", "enforcement": "active"}, {"id": RS_ID, "name": "pilot-window-main", "enforcement": "active"}]
    w[det_k] = dict(w[det_k], rules=[{"type": r["type"], "parameters": r["parameters"]} for r in window])
    w[f"{base}/rulesets/{EXISTING_RS_ID}"] = {"id": EXISTING_RS_ID, "enforcement": "active", "bypass_actors": [], "current_user_can_bypass": "never",
                                              "rules": [{"type": "deletion"}, {"type": "non_fast_forward"}]}
    return w


class RulesetProtectionTests(unittest.TestCase):
    """The ruleset alternative to classic branch protection. Every case is an injected fixture, not live evidence."""
    B = f"/repos/{OWNER}/repo"

    def world(self, classic=None):
        w = good_ruleset_world(self.B)
        w[f"{self.B}/branches/main/protection"] = classic if classic is not None else ap.PublicApiUnavailable("403")
        w[f"{self.B}/rulesets"] = ap.PublicApiUnavailable("403")
        return w

    def fetcher(self, w, log=None):
        def fetch(path):
            if log is not None:
                log.append(path)
            if path not in w:
                raise ap.PublicApiUnavailable("404 " + path)
            v = w[path]
            if isinstance(v, Exception):
                raise v
            return deepcopy(v)
        return fetch

    def check(self, w):
        return drv.require_up_to_date_protection(self.fetcher(w), OWNER, "repo")

    def mutate(self, fn):
        w = self.world()
        fn(w)
        return w

    def detail(self, w):
        return w[f"{self.B}/rulesets/{RS_ID}"]

    def eff(self, w):
        return w[f"{self.B}/rules/branches/main?per_page=100"]

    def rule(self, w, typ):
        return [r for r in self.eff(w) if r["type"] == typ][0]

    def test_good_ruleset_evidence_passes_when_classic_is_403(self):
        out = self.check(self.world())
        self.assertEqual(out["mode"], "ruleset")
        self.assertEqual(sorted(out["checks"]), sorted(SEVEN))

    def test_classic_pass_never_substitutes_for_missing_invalid_or_unreadable_ruleset_evidence(self):
        eff, lst, det = (f"{self.B}/rules/branches/main?per_page=100", f"{self.B}/rulesets?per_page=100&includes_parents=true", f"{self.B}/rulesets/{RS_ID}")
        def two_rule(w):
            w[eff] = [r for r in w[eff] if r["type"] in ("deletion", "non_fast_forward")]
        cases = {"ruleset evidence absent": lambda w: [w.pop(k) for k in (eff, lst, det)],
                 "effective rules unreadable": lambda w: w.__setitem__(eff, ap.PublicApiUnavailable("403")),
                 "ruleset list unreadable": lambda w: w.__setitem__(lst, ap.PublicApiUnavailable("500")),
                 "detail unreadable": lambda w: w.__setitem__(det, ap.PublicApiUnavailable("404")),
                 "effective malformed": lambda w: w.__setitem__(eff, "oops"),
                 "list malformed": lambda w: w.__setitem__(lst, {"x": 1}),
                 "current two-rule configuration": two_rule,
                 "required checks rule missing": lambda w: w.__setitem__(eff, [r for r in w[eff] if r["type"] != "required_status_checks"]),
                 "non-strict": lambda w: self.rule(w, "required_status_checks")["parameters"].__setitem__("strict_required_status_checks_policy", False),
                 "squash allowed": lambda w: self.rule(w, "pull_request")["parameters"].__setitem__("allowed_merge_methods", ["squash", "merge"]),
                 "bypass actor": lambda w: self.detail(w).__setitem__("bypass_actors", [{"actor_id": 1}])}
        for label, fn in cases.items():
            with self.subTest(label):
                w = self.world(classic=GOOD_PROTECTION)
                w[f"{self.B}/rulesets"] = []
                fn(w)
                with self.assertRaises(drv.ProtectionUnverified):
                    self.check(w)

    def test_classic_state_cannot_change_a_valid_ruleset_result(self):
        for label, classic in (("passes", GOOD_PROTECTION), ("403", None), ("weak", dict(GOOD_PROTECTION, enforce_admins={"enabled": False})),
                               ("malformed", ["x"])):
            with self.subTest(label):
                w = self.world(classic=classic)
                out = self.check(w)
                self.assertEqual(out["mode"], "ruleset")
                self.assertEqual(sorted(out["checks"]), sorted(SEVEN))

    def test_planned_split_rulesets_pass(self):
        w = split_ruleset_world(self.B)
        w[f"{self.B}/branches/main/protection"] = ap.PublicApiUnavailable("403")
        w[f"{self.B}/rulesets"] = ap.PublicApiUnavailable("403")
        out = self.check(w)
        self.assertEqual(out["mode"], "ruleset")
        self.assertEqual(out["rulesets"], sorted([EXISTING_RS_ID, RS_ID]))

    def test_split_layout_refuses_duplicate_deletion_or_non_fast_forward(self):
        for typ in ("deletion", "non_fast_forward"):
            with self.subTest(typ):
                w = split_ruleset_world(self.B)
                w[f"{self.B}/rules/branches/main?per_page=100"].append({"type": typ, "ruleset_id": RS_ID})
                with self.assertRaises(drv.ProtectionUnverified):
                    self.check(w)

    def test_split_layout_refuses_when_one_half_is_missing_disabled_or_bypassable(self):
        B = self.B
        def drop_existing(w):
            w[f"{B}/rules/branches/main?per_page=100"] = [r for r in w[f"{B}/rules/branches/main?per_page=100"] if r["ruleset_id"] != EXISTING_RS_ID]
        def existing_disabled(w):
            w[f"{B}/rulesets?per_page=100&includes_parents=true"][0]["enforcement"] = "disabled"
        def existing_bypass(w):
            w[f"{B}/rulesets/{EXISTING_RS_ID}"]["bypass_actors"] = [{"actor_id": 5}]
        def window_disabled(w):
            w[f"{B}/rulesets?per_page=100&includes_parents=true"][1]["enforcement"] = "disabled"
        def existing_can_bypass(w):
            w[f"{B}/rulesets/{EXISTING_RS_ID}"]["current_user_can_bypass"] = "always"
        for fn in (drop_existing, existing_disabled, existing_bypass, window_disabled, existing_can_bypass):
            with self.subTest(fn.__name__):
                w = split_ruleset_world(B)
                fn(w)
                with self.assertRaises(drv.ProtectionUnverified):
                    self.check(w)

    def test_evidence_is_refetched_on_every_call(self):
        log = []
        f = self.fetcher(self.world(), log)
        drv.require_up_to_date_protection(f, OWNER, "repo")
        n = len(log)
        drv.require_up_to_date_protection(f, OWNER, "repo")
        self.assertEqual(len(log), 2 * n)

    def test_current_two_rule_configuration_is_refused(self):
        def f(w):
            self.eff(w)[:] = [r for r in self.eff(w) if r["type"] in ("deletion", "non_fast_forward")]
            self.detail(w)["rules"] = [{"type": "deletion"}, {"type": "non_fast_forward"}]
        with self.assertRaises(drv.ProtectionUnverified):
            self.check(self.mutate(f))

    def test_stale_or_disabled_rulesets_are_refused(self):
        def disabled_listing(w):
            w[f"{self.B}/rulesets?per_page=100&includes_parents=true"][0]["enforcement"] = "disabled"
        def evaluate_listing(w):
            w[f"{self.B}/rulesets?per_page=100&includes_parents=true"][0]["enforcement"] = "evaluate"
        def disabled_detail(w):
            self.detail(w)["enforcement"] = "disabled"
        def rule_from_unlisted_ruleset(w):
            self.eff(w)[2]["ruleset_id"] = 999
        def no_rulesets(w):
            w[f"{self.B}/rulesets?per_page=100&includes_parents=true"] = []
        for fn in (disabled_listing, evaluate_listing, disabled_detail, rule_from_unlisted_ruleset, no_rulesets):
            with self.subTest(fn.__name__):
                with self.assertRaises(drv.ProtectionUnverified):
                    self.check(self.mutate(fn))

    def test_bypass_is_refused(self):
        def setd(k, v):
            return lambda w: self.detail(w).__setitem__(k, v)
        def dropd(k):
            return lambda w: self.detail(w).pop(k)
        cases = {"actor listed": setd("bypass_actors", [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}]),
                 "bypass_actors missing": dropd("bypass_actors"), "bypass_actors null": setd("bypass_actors", None),
                 "bypass_actors dict": setd("bypass_actors", {}),
                 "always": setd("current_user_can_bypass", "always"), "pull_requests_only": setd("current_user_can_bypass", "pull_requests_only"),
                 "exempt": setd("current_user_can_bypass", "exempt"), "missing": dropd("current_user_can_bypass")}
        for label, fn in cases.items():
            with self.subTest(label):
                with self.assertRaises(drv.ProtectionUnverified):
                    self.check(self.mutate(fn))

    def test_second_active_ruleset_with_bypass_is_refused(self):
        def f(w):
            w[f"{self.B}/rulesets?per_page=100&includes_parents=true"].append({"id": 7, "enforcement": "active"})
            w[f"{self.B}/rulesets/7"] = {"id": 7, "enforcement": "active", "bypass_actors": [{"actor_id": 1}], "current_user_can_bypass": "never", "rules": []}
        with self.assertRaises(drv.ProtectionUnverified):
            self.check(self.mutate(f))

    def test_check_source_must_be_github_actions(self):
        def src(v):
            def f(w):
                self.rule(w, "required_status_checks")["parameters"]["required_status_checks"][0]["integration_id"] = v
            return f
        def drop(w):
            del self.rule(w, "required_status_checks")["parameters"]["required_status_checks"][0]["integration_id"]
        cases = {"wrong app": src(1234), "none (any source)": src(None), "bool": src(True), "string": src("15368"), "missing": drop}
        for label, fn in cases.items():
            with self.subTest(label):
                with self.assertRaises(drv.ProtectionUnverified):
                    self.check(self.mutate(fn))

    def test_required_contexts_must_be_exactly_the_seven(self):
        def setc(fn):
            def f(w):
                lst = self.rule(w, "required_status_checks")["parameters"]["required_status_checks"]
                fn(lst)
            return f
        cases = {"six of seven": setc(lambda l: l.pop()), "extra identity-full-suite": setc(lambda l: l.append({"context": "identity-full-suite", "integration_id": 15368})),
                 "duplicate": setc(lambda l: l.__setitem__(1, dict(l[0]))), "renamed": setc(lambda l: l[0].update(context="audit2")),
                 "empty": setc(lambda l: l.clear()), "no context key": setc(lambda l: l[0].pop("context"))}
        for label, fn in cases.items():
            with self.subTest(label):
                with self.assertRaises(drv.ProtectionUnverified):
                    self.check(self.mutate(fn))

    def test_non_strict_is_refused(self):
        for label, v in {"false": False, "string true": "true", "one": 1, "none": None}.items():
            with self.subTest(label):
                def f(w, v=v):
                    self.rule(w, "required_status_checks")["parameters"]["strict_required_status_checks_policy"] = v
                with self.assertRaises(drv.ProtectionUnverified):
                    self.check(self.mutate(f))
        def gone(w):
            del self.rule(w, "required_status_checks")["parameters"]["strict_required_status_checks_policy"]
        with self.assertRaises(drv.ProtectionUnverified):
            self.check(self.mutate(gone))

    def test_rule_structure_is_enforced(self):
        def rm(typ):
            return lambda w: self.eff(w).__setitem__(slice(None), [r for r in self.eff(w) if r["type"] != typ])
        def dup(typ):
            return lambda w: self.eff(w).append(deepcopy(self.rule(w, typ)))
        def methods(v):
            return lambda w: self.rule(w, "pull_request")["parameters"].__setitem__("allowed_merge_methods", v)
        cases = {"no pull_request": rm("pull_request"), "no deletion": rm("deletion"), "no non_fast_forward": rm("non_fast_forward"),
                 "no required_status_checks": rm("required_status_checks"),
                 "duplicate pull_request": dup("pull_request"), "duplicate checks": dup("required_status_checks"),
                 "duplicate deletion": dup("deletion"),
                 "squash and merge allowed": methods(["squash", "merge"]), "squash only": methods(["squash"]), "methods empty": methods([]),
                 "methods missing": lambda w: self.rule(w, "pull_request")["parameters"].pop("allowed_merge_methods")}
        for label, fn in cases.items():
            with self.subTest(label):
                with self.assertRaises(drv.ProtectionUnverified):
                    self.check(self.mutate(fn))

    def test_unreadable_malformed_or_truncated_evidence_fails_closed(self):
        eff, lst, det = (f"{self.B}/rules/branches/main?per_page=100", f"{self.B}/rulesets?per_page=100&includes_parents=true", f"{self.B}/rulesets/{RS_ID}")
        cases = {"effective unreadable": {eff: ap.PublicApiUnavailable("403")}, "list unreadable": {lst: ap.PublicApiUnavailable("500")},
                 "detail unreadable": {det: ap.PublicApiUnavailable("404")},
                 "effective not a list": {eff: {"message": "x"}}, "list not a list": {lst: "oops"}, "detail not a dict": {det: []},
                 "effective items not dicts": {eff: ["deletion"]}, "list items not dicts": {lst: [5]},
                 "list entry without id": {lst: [{"enforcement": "active"}]},
                 "effective page full (possibly truncated)": {eff: [{"type": "deletion", "ruleset_id": RS_ID}] * 100},
                 "list page full (possibly truncated)": {lst: [{"id": RS_ID + i, "enforcement": "active"} for i in range(100)]},
                 "effective empty": {eff: []}}
        w0 = good_ruleset_world(self.B)
        pad_eff = w0[eff] + [{"type": "creation", "ruleset_id": RS_ID}] * (100 - len(w0[eff]))
        pad_lst = w0[lst] + [{"id": 9000 + i, "enforcement": "disabled"} for i in range(99)]
        cases["otherwise-good effective rules padded to a full page"] = {eff: pad_eff}
        cases["otherwise-good ruleset list padded to a full page"] = {lst: pad_lst}
        bad_eff = deepcopy(w0[eff]); bad_eff[0]["type"] = 5
        cases["effective rule with non-string type"] = {eff: bad_eff}
        for label, v in (("checks not a list", "x"), ("checks items not objects", ["audit"] * 7)):
            e = deepcopy(w0[eff])
            [r for r in e if r["type"] == "required_status_checks"][0]["parameters"]["required_status_checks"] = v
            cases[label] = {eff: e}
        for label, over in cases.items():
            with self.subTest(label):
                w = self.world()
                w.update(over)
                with self.assertRaises(drv.ProtectionUnverified):
                    self.check(w)


class RulesetProtectionIntegrationTests(_Base):
    """publish() and verify_mint_pr() accept ruleset-only evidence and still refuse the two-rule configuration."""

    def pub(self, rep, fetch):
        return drv.publish(rep, fetch=fetch, allow_publish=True, run_wrap=self.rec_wrap())

    def pushes(self):
        return [c for c in self.cmds if c[:2] == ["git", "push"]]

    def ruleset_only(self, base_fetch):
        w = good_ruleset_world(self.BASE)
        w[f"{self.BASE}/branches/main/protection"] = ap.PublicApiUnavailable("403")
        w[f"{self.BASE}/rulesets"] = ap.PublicApiUnavailable("403")
        return layered(base_fetch, w)

    def test_publish_and_verify_with_ruleset_only_evidence(self):
        rep, wd, _ = self.build(261)
        f = self.ruleset_only(self.fetch)
        self.pub(rep, fetch=f)
        self.assertTrue(self.pushes())
        rep2 = dict(rep, mint_pr=MINT_PR)
        view = layered(f, {f"{self.BASE}/pulls/{MINT_PR}": {"state": "open", "merged": False, "head": {"sha": rep["commit"]},
                                                           "base": {"ref": "main", "sha": rep["base"]}, "mergeable_state": "clean"}})
        drv.verify_mint_pr(rep2, fetch=view)

    def test_publish_refuses_the_current_two_rule_configuration(self):
        rep, wd, _ = self.build(262)
        w = good_ruleset_world(self.BASE)
        two = [r for r in w[f"{self.BASE}/rules/branches/main?per_page=100"] if r["type"] in ("deletion", "non_fast_forward")]
        w[f"{self.BASE}/rules/branches/main?per_page=100"] = two
        w[f"{self.BASE}/branches/main/protection"] = ap.PublicApiUnavailable("403")
        w[f"{self.BASE}/rulesets"] = ap.PublicApiUnavailable("403")
        with self.assertRaises(drv.ProtectionUnverified):
            self.pub(rep, fetch=layered(self.fetch, w))
        self.assertEqual(self.pushes(), [])


if __name__ == "__main__":
    unittest.main()
