"""archive_expired.py must never silently lose an exhibition when it is
archived. Found via the exhibition-identity audit (#102/#108): the existing
dedup key -- (museum, title, dates) -- is a legacy alias, not an identity,
and a genuinely different exhibition that happens to collide with an
already-archived entry's key was being silently dropped (removed from
manual_exhibitions.json, never added to archive.json). This test reproduces
that scenario and the fix (an assigned exhibition_id, once present, is
authoritative for the "already archived" check instead of the collision-
prone legacy key)."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import archive_expired


def run_archive(manual_exhibitions, archive_exhibitions):
    with tempfile.TemporaryDirectory() as d:
        manual_path = Path(d) / "manual_exhibitions.json"
        archive_path = Path(d) / "archive.json"
        manual_path.write_text(json.dumps({"exhibitions": manual_exhibitions}), encoding="utf-8")
        archive_path.write_text(json.dumps({"exhibitions": archive_exhibitions}), encoding="utf-8")
        with patch.object(archive_expired, "MANUAL_FILE", manual_path), \
             patch.object(archive_expired, "ARCHIVE_FILE", archive_path), \
             patch.object(archive_expired, "check_possible_extension", lambda ex, today, end: None), \
             patch.object(archive_expired, "send_recheck_notification", lambda *a, **kw: None):
            archive_expired.run()
        final_manual = json.loads(manual_path.read_text(encoding="utf-8"))["exhibitions"]
        final_archive = json.loads(archive_path.read_text(encoding="utf-8"))["exhibitions"]
        return final_manual, final_archive


EXPIRED_DATES = "2020/01/01 - 2020/02/01"


class ArchiveExpiredIdentityPreservationTests(unittest.TestCase):
    def test_legacy_record_without_identity_archives_as_before(self):
        ex = {"museum": "m1", "title_zh": "T", "dates": EXPIRED_DATES, "link": ""}
        final_manual, final_archive = run_archive([ex], [])
        self.assertEqual(final_manual, [])
        self.assertEqual(len(final_archive), 1)
        self.assertEqual(final_archive[0]["status"], "ended")

    def test_identified_record_colliding_with_a_different_archived_key_is_not_lost(self):
        # The exact regression: same (museum, title, dates) as an existing
        # archive entry, but a different exhibition_id -- a genuinely
        # different exhibition, not a re-run of the same one.
        already_archived = {"museum": "m1", "title_zh": "T", "dates": EXPIRED_DATES,
                             "exhibition_id": "old-id", "link": ""}
        colliding_new = {"museum": "m1", "title_zh": "T", "dates": EXPIRED_DATES,
                          "exhibition_id": "new-id", "link": ""}
        final_manual, final_archive = run_archive([colliding_new], [already_archived])
        self.assertEqual(final_manual, [])
        ids_in_archive = {e.get("exhibition_id") for e in final_archive}
        self.assertEqual(ids_in_archive, {"old-id", "new-id"})

    def test_identified_record_already_archived_under_its_own_id_is_not_duplicated(self):
        # A genuine idempotent re-run (the same exhibition, same ID, already
        # archived) must still be skipped -- not duplicated.
        record = {"museum": "m1", "title_zh": "T", "dates": EXPIRED_DATES,
                  "exhibition_id": "same-id", "link": ""}
        final_manual, final_archive = run_archive([dict(record)], [dict(record, status="ended")])
        self.assertEqual(final_manual, [])
        self.assertEqual(len(final_archive), 1)

    def test_legacy_records_still_deduplicate_by_key_without_an_identity(self):
        # Pre-existing behavior for today's real data (no identity assigned
        # yet anywhere) must be unchanged: same key already archived -> skip.
        already_archived = {"museum": "m1", "title_zh": "T", "dates": EXPIRED_DATES, "link": ""}
        same_key_again = {"museum": "m1", "title_zh": "T", "dates": EXPIRED_DATES, "link": ""}
        final_manual, final_archive = run_archive([same_key_again], [already_archived])
        self.assertEqual(final_manual, [])
        self.assertEqual(len(final_archive), 1)


LIVE_DATES = "2099/01/01 - 2099/02/01"


def _ex(title, dates=EXPIRED_DATES, **extra):
    return dict({"museum": "m1", "title_zh": title, "dates": dates, "link": ""}, **extra)


class ArchiveWriteSafetyTests(unittest.TestCase):
    """Synthetic disposable files only; no network (check_possible_extension and
    send_recheck_notification are replaced before run() is ever called)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.manual_path = self.dir / "manual_exhibitions.json"
        self.archive_path = self.dir / "archive.json"
        for target, value in (("MANUAL_FILE", self.manual_path), ("ARCHIVE_FILE", self.archive_path)):
            p = patch.object(archive_expired, target, value)
            p.start()
            self.addCleanup(p.stop)
        for target, value in (("check_possible_extension", lambda ex, today, end: None),
                              ("send_recheck_notification", lambda *a, **kw: None)):
            p = patch.object(archive_expired, target, value)
            p.start()
            self.addCleanup(p.stop)

    def write(self, manual=None, archive=None, archive_raw=None):
        self.manual_path.write_text(json.dumps({"exhibitions": manual or []}), encoding="utf-8")
        if archive_raw is not None:
            self.archive_path.write_bytes(archive_raw)
        elif archive is not None:
            self.archive_path.write_text(json.dumps({"exhibitions": archive}), encoding="utf-8")

    def titles(self, path):
        return [e["title_zh"] for e in json.loads(path.read_text(encoding="utf-8"))["exhibitions"]]

    def snapshot(self):
        return {p.name: p.read_bytes() for p in sorted(self.dir.iterdir()) if p.is_file()}

    def assert_no_temp_files(self):
        self.assertEqual({p.name for p in self.dir.iterdir()} - {"manual_exhibitions.json", "archive.json"}, set())

    # --- normal behaviour -------------------------------------------------
    def test_normal_expiry_keeps_prior_archive_and_remaining_manual_rows(self):
        self.write([_ex("expired"), _ex("live", LIVE_DATES)], [_ex("old", "2019/01/01 - 2019/02/01")])
        archive_expired.run()
        self.assertEqual(self.titles(self.manual_path), ["live"])
        self.assertEqual(self.titles(self.archive_path), ["old", "expired"])
        self.assert_no_temp_files()

    def test_missing_archive_is_initialised_and_created(self):
        self.write([_ex("expired")], None)
        self.assertFalse(self.archive_path.exists())
        archive_expired.run()
        self.assertEqual(self.titles(self.archive_path), ["expired"])
        self.assertEqual(self.titles(self.manual_path), [])

    def test_clean_no_op_preserves_files_byte_for_byte(self):
        self.write([_ex("live", LIVE_DATES)], [_ex("old")])
        before = self.snapshot()
        self.assertFalse(archive_expired.run())
        self.assertEqual(self.snapshot(), before)

    # --- rejection of untrusted archive/manual data -----------------------
    def test_malformed_unreadable_or_wrong_shape_archive_is_rejected_without_any_write(self):
        cases = {
            "truncated json": b"{truncated",
            "empty file": b"",
            "invalid utf-8": b"\xff\xfe{\"exhibitions\": []}",
            "list not object": b"[]",
            "missing key": b'{"x": 1}',
            "exhibitions not a list": b'{"exhibitions": "nope"}',
            "non-object row": b'{"exhibitions": [1]}',
        }
        for name, raw in cases.items():
            with self.subTest(case=name):
                self.write([_ex("expired")], archive_raw=raw)
                before = self.snapshot()
                with self.assertRaises(archive_expired.ArchiveDataError):
                    archive_expired.run()
                self.assertEqual(self.snapshot(), before)

    def test_archive_that_is_a_directory_is_rejected_without_any_write(self):
        self.write([_ex("expired")])
        self.archive_path.mkdir()
        before = self.snapshot()
        with self.assertRaises(archive_expired.ArchiveDataError):
            archive_expired.run()
        self.assertEqual(self.snapshot(), before)
        self.assertTrue(self.archive_path.is_dir())

    def test_malformed_manual_file_is_rejected_without_any_write(self):
        self.manual_path.write_text('{"exhibitions": 5}', encoding="utf-8")
        self.archive_path.write_text(json.dumps({"exhibitions": [_ex("old")]}), encoding="utf-8")
        before = self.snapshot()
        with self.assertRaises(archive_expired.ArchiveDataError):
            archive_expired.run()
        self.assertEqual(self.snapshot(), before)

    # --- fault injection at every write/replace boundary ------------------
    def test_serialization_failure_for_either_file_leaves_both_originals_and_no_temp_files(self):
        real_dump = json.dump
        for fail_on in (1, 2):
            with self.subTest(failing_dump_call=fail_on):
                self.write([_ex("expired")], [_ex("old")])
                before = self.snapshot()
                calls = []

                def flaky_dump(obj, fp, *a, _calls=calls, _n=fail_on, **kw):
                    _calls.append(1)
                    if len(_calls) == _n:
                        raise TypeError("synthetic serialization failure")
                    return real_dump(obj, fp, *a, **kw)

                with patch.object(archive_expired.json, "dump", flaky_dump):
                    with self.assertRaises(TypeError):
                        archive_expired.run()
                self.assertEqual(self.snapshot(), before)

    def test_temp_preparation_failure_for_either_file_leaves_originals(self):
        real = archive_expired._write_json_temp
        for fail_on in (1, 2):
            with self.subTest(failing_prepare_call=fail_on):
                self.write([_ex("expired")], [_ex("old")])
                before = self.snapshot()
                calls = []

                def flaky(path, data, _real=real, _calls=calls, _n=fail_on):
                    _calls.append(path.name)
                    if len(_calls) == _n:
                        raise OSError("synthetic temp preparation failure")
                    return _real(path, data)

                with patch.object(archive_expired, "_write_json_temp", flaky):
                    with self.assertRaises(OSError):
                        archive_expired.run()
                self.assertEqual(self.snapshot(), before)

    def test_first_replace_failure_leaves_originals_and_cleans_temp_files(self):
        self.write([_ex("expired")], [_ex("old")])
        before = self.snapshot()
        with patch.object(archive_expired.os, "replace", side_effect=OSError("synthetic first replace failure")) as rep:
            with self.assertRaises(OSError):
                archive_expired.run()
        self.assertEqual(rep.call_count, 1)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.titles(self.manual_path), ["expired"])

    def test_failure_after_archive_replace_before_manual_replace_keeps_row_in_both_files(self):
        self.write([_ex("expired"), _ex("live", LIVE_DATES)], [_ex("old")])
        real_replace = os.replace
        calls = []

        def second_fails(src, dst):
            calls.append(Path(dst).name)
            if len(calls) == 2:
                raise OSError("synthetic second replace failure")
            return real_replace(src, dst)

        with patch.object(archive_expired.os, "replace", second_fails):
            with self.assertRaises(OSError):
                archive_expired.run()
        self.assertEqual(calls, ["archive.json", "manual_exhibitions.json"])
        # both parseable; the expired row exists in BOTH; no claim that originals are unchanged
        self.assertEqual(self.titles(self.archive_path), ["old", "expired"])
        self.assertEqual(self.titles(self.manual_path), ["expired", "live"])
        self.assert_no_temp_files()

    def test_retry_after_partial_state_succeeds_without_duplicating_archive_rows(self):
        variants = {
            "legacy key": [_ex("expired"), _ex("live", LIVE_DATES)],
            "assigned id": [_ex("expired", exhibition_id="id-1"), _ex("live", LIVE_DATES, exhibition_id="id-2")],
        }
        for name, manual in variants.items():
            with self.subTest(case=name):
                self.write(manual, [_ex("old")])
                real_replace = os.replace
                calls = []

                def second_fails(src, dst, _calls=calls, _real=real_replace):
                    _calls.append(1)
                    if len(_calls) == 2:
                        raise OSError("synthetic")
                    return _real(src, dst)

                with patch.object(archive_expired.os, "replace", second_fails):
                    with self.assertRaises(OSError):
                        archive_expired.run()
                archive_expired.run()  # retry from the partial state
                self.assertEqual(self.titles(self.archive_path), ["old", "expired"])
                self.assertEqual(self.titles(self.manual_path), ["live"])
                self.assert_no_temp_files()
                archive_expired.run()  # and a further run is a clean no-op
                self.assertEqual(self.titles(self.archive_path), ["old", "expired"])

    def test_file_mode_is_preserved_on_posix(self):
        if os.name != "posix":
            self.skipTest("POSIX permission bits only")
        self.write([_ex("expired")], [_ex("old")])
        os.chmod(self.manual_path, 0o644)
        os.chmod(self.archive_path, 0o644)
        archive_expired.run()
        self.assertEqual(self.archive_path.stat().st_mode & 0o777, 0o644)
        self.assertEqual(self.manual_path.stat().st_mode & 0o777, 0o644)


REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "archive-expired.yml"

_SITECUSTOMIZE_FAIL_SECOND_REPLACE = """\
import os
_real = os.replace
_n = [0]
def _replace(src, dst, *a, **kw):
    _n[0] += 1
    if _n[0] == 2:
        raise OSError("synthetic failure on second os.replace")
    return _real(src, dst, *a, **kw)
os.replace = _replace
"""

# Offline stand-in for curl_cffi: returns a page that mentions a later date, so
# check_possible_extension flags the row ("extension-only" outcome).
_STUB_CURL_CFFI_REQUESTS = """\
from datetime import datetime
class _R:
    status_code = 200
    def __init__(self):
        y = datetime.now().year + 1
        self.text = "T extended until %d/06/01" % y
def get(url, **kw):
    return _R()
"""


class ArchiveCliExitCodeTests(unittest.TestCase):
    """Runs the real `python archive_expired.py` entry point in a subprocess on a
    private copy of the script with synthetic files. No network (links are empty
    or hit an offline curl_cffi stub), no credentials (MESSENGER_PAGE_TOKEN is
    removed from the child environment), nothing outside the temp dir is touched."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        (self.dir / "archive_expired.py").write_bytes((REPO_ROOT / "archive_expired.py").read_bytes())
        self.manual = self.dir / "manual_exhibitions.json"
        self.archive = self.dir / "archive.json"

    def write(self, manual, archive=b'{"exhibitions": []}'):
        self.manual.write_bytes(manual if isinstance(manual, bytes) else json.dumps({"exhibitions": manual}).encode())
        self.archive.write_bytes(archive if isinstance(archive, bytes) else json.dumps({"exhibitions": archive}).encode())

    def cli(self, pythonpath=None):
        import subprocess
        import sys
        env = {k: v for k, v in os.environ.items() if k not in ("MESSENGER_PAGE_TOKEN", "PYTHONPATH")}
        if pythonpath:
            env["PYTHONPATH"] = str(pythonpath)
        return subprocess.run([sys.executable, "archive_expired.py"], cwd=self.dir, env=env,
                              capture_output=True, text=True, timeout=120)

    def titles(self, path):
        return [e["title_zh"] for e in json.loads(path.read_text(encoding="utf-8"))["exhibitions"]]

    def snapshot(self):
        return {p.name: p.read_bytes() for p in (self.manual, self.archive)}

    def test_changed_exits_zero(self):
        self.write([_ex("expired"), _ex("live", LIVE_DATES)], [_ex("old")])
        r = self.cli()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.titles(self.manual), ["live"])
        self.assertEqual(self.titles(self.archive), ["old", "expired"])

    def test_clean_no_op_exits_zero_and_leaves_files_untouched(self):
        self.write([_ex("live", LIVE_DATES)], [_ex("old")])
        before = self.snapshot()
        r = self.cli()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_extension_only_exits_zero_and_keeps_row(self):
        stub = self.dir / "stubs"
        (stub / "curl_cffi").mkdir(parents=True)
        (stub / "curl_cffi" / "__init__.py").write_text("", encoding="utf-8")
        (stub / "curl_cffi" / "requests.py").write_text(_STUB_CURL_CFFI_REQUESTS, encoding="utf-8")
        self.write([_ex("T", link="http://stub.invalid/x")], [_ex("old")])
        before = self.snapshot()
        r = self.cli(pythonpath=stub)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("possible date extension", r.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_malformed_archive_or_manual_exits_nonzero_with_files_intact(self):
        for label, manual, archive in (
            ("archive truncated", [_ex("expired")], b"{truncated"),
            ("archive wrong shape", [_ex("expired")], b'{"exhibitions": "nope"}'),
            ("manual truncated", b"{truncated", [_ex("old")]),
            ("manual wrong shape", b'{"exhibitions": "nope"}', [_ex("old")]),
        ):
            with self.subTest(label):
                self.write(manual, archive)
                before = self.snapshot()
                r = self.cli()
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("ArchiveDataError", r.stderr)
                self.assertEqual(self.snapshot(), before)

    def test_failure_after_archive_replace_exits_nonzero_then_retry_converges(self):
        inject = self.dir / "inject"
        inject.mkdir()
        (inject / "sitecustomize.py").write_text(_SITECUSTOMIZE_FAIL_SECOND_REPLACE, encoding="utf-8")
        self.write([_ex("expired"), _ex("live", LIVE_DATES)], [_ex("old")])
        r = self.cli(pythonpath=inject)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("synthetic failure", r.stderr)
        # archive already replaced, manual still old: the row exists in both, never in neither
        self.assertEqual(self.titles(self.archive), ["old", "expired"])
        self.assertEqual(self.titles(self.manual), ["expired", "live"])
        r = self.cli()  # retry without injection
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.titles(self.archive), ["old", "expired"])  # no duplicate
        self.assertEqual(self.titles(self.manual), ["live"])


class ArchiveWorkflowStepTests(unittest.TestCase):
    """Static assertions plus a local bash simulation of the archive step. This is
    NOT live GitHub Actions evidence; it checks the step command's exit semantics
    and that nothing in the workflow bypasses a failed archive step."""

    def setUp(self):
        self.text = WORKFLOW.read_text(encoding="utf-8")

    def run_lines(self):
        return [ln.strip()[len("run: "):] for ln in self.text.splitlines() if ln.strip().startswith("run: ")]

    def test_archive_step_is_not_masked_but_validation_is_unchanged(self):
        runs = self.run_lines()
        self.assertIn("python archive_expired.py", runs)
        self.assertIn("python validate_exhibitions.py || true", runs)
        for cmd in runs:
            if "archive_expired.py" in cmd:
                self.assertNotIn("||", cmd)

    def test_no_step_bypasses_a_failed_archive_step(self):
        for forbidden in ("always()", "continue-on-error", "failure()", "if:"):
            self.assertNotIn(forbidden, self.text)
        # commit/push stays the last step, after archive and validation
        self.assertLess(self.text.index("python archive_expired.py"), self.text.index("python validate_exhibitions.py"))
        self.assertLess(self.text.index("python validate_exhibitions.py"), self.text.index("git push"))

    def test_bash_simulation_of_archive_step_exit_status(self):
        import shutil
        import subprocess
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash not available")
        cmd = next(c for c in self.run_lines() if "archive_expired.py" in c)
        for rc, ok in ((0, True), (1, False)):  # stub `python` as a shell function
            with self.subTest(python_exit=rc):
                r = subprocess.run([bash, "-e", "-c", "python() { return %d; }\n%s" % (rc, cmd)],
                                   capture_output=True, text=True, timeout=30)
                self.assertEqual(r.returncode == 0, ok)


if __name__ == "__main__":
    unittest.main()
