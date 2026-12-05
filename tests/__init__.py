"""Suite-wide write isolation for #148 -- executed automatically, exactly once,
the moment anything imports the `tests` PACKAGE (as `tests.test_whatever`).

PROVEN invocation modes (empirically verified against a disposable copy of
this repo, see docs/ai-handoff/CURRENT.md for the probe and its output):
  - `python -m unittest tests.test_whatever` -- imports `tests` as a package,
    this file always runs first. Safe.
  - `python -m unittest discover -s tests -t . [-p test_*.py] [-v]` -- WITH
    `-t .` (top-level-dir = repo root, the parent of tests/) explicitly given.
    This makes discover() import test modules as `tests.test_whatever`,
    which runs this file first. Safe. Every CI workflow in
    .github/workflows/ was updated to pass `-t .` for exactly this reason.

PROVEN UNSAFE, do not use: `python -m unittest discover -s tests [-p ...] [-v]`
WITHOUT an explicit `-t`. When `-t`/`--top-level-directory` is omitted,
unittest's discover() defaults top_level_dir to start_dir itself (`tests`),
which makes it add `tests/` directly to sys.path and import test modules as
bare top-level names (e.g. `test_whatever`, not `tests.test_whatever`) --
this NEVER imports the `tests` package and this file NEVER runs. Every
existing CI workflow originally used exactly this unsafe form; all were
fixed (added `-t .`) in the same change that added this probe. If a new
workflow or a developer's local invocation is ever added without `-t .`,
this isolation silently does not apply to it -- there is no runtime
assertion that catches that mistake, only this documented contract.

This does NOT claim universal/unconditional isolation for every conceivable
invocation style (e.g. running a test file as a standalone script,
`python tests/test_whatever.py`, also bypasses this, since that imports the
file as `__main__`, never as `tests.test_whatever`). It claims isolation
only for the two modes proven above, and this project's CI/local docs should
only ever recommend one of those two.

Per-test `unittest.mock.patch.object(scraper, "MANUAL_FILE", ...)` calls (several
already exist, e.g. in test_scraper_manual_file_isolation.py) remain fully
compatible under either proven-safe mode: patch.object saves whatever value
it finds at patch time -- which is already this isolated path by the time
any test runs -- and restores that same isolated value afterward, never the
real repo path.

This exists because #148 happened: two tests patched scraper.fetch_all_exhibitions
while hitting routes ("/" and "/discover") that resolve the name through app.py's
own module-level-bound reference instead, making that patch a silent no-op.
Fixing those two tests (see test_seo_canonical_hreflang.py) closes the one known
hole, but per-test path patches are not a suite-wide safety net -- any future
test that makes the same kind of mistake, on any route, would reopen the same
risk. This file is that backstop, under the two proven-safe invocation modes
above: the real manual_exhibitions.json / archive.json / cache.json are not
reachable from inside such a test run regardless of what an individual test
does or forgets to mock, because the paths scraper.py writes to are
redirected to a disposable per-process temp directory before any test module
is even imported.

Background threads: fetch_all_exhibitions() spawns a background refresh
thread via `threading.Thread(target=_bg_refresh, daemon=True)` only when a
*stale* cache file already exists at CACHE_FILE. Today, no test populates
the isolated CACHE_FILE, so that branch cannot fire -- but "nothing
currently does this" is a statement about current tests, not a structural
guarantee for future ones.

An earlier version of this file tried to close that gap by making
`threading.Thread` run its target synchronously, in-line, inside `.start()`.
That is WRONG and was never shipped past local testing: `fetch_all_exhibitions()`
calls `t.start()` while still holding `_bg_lock`, and `_bg_refresh()`'s own
`finally` block re-acquires that same non-reentrant lock -- forcing `.start()`
to run the target inline self-deadlocks on that lock every time, since the
outer `with _bg_lock:` block can only release it once `.start()` returns,
which it never does inline. The real, async version only works because
`t.start()` returns near-instantly (starting a thread does not wait for it
to finish), so the outer lock is released long before the real OS thread
gets scheduled and tries to acquire it.

The fix that does not fight that locking design: `threading.Thread` as seen
from inside scraper.py (replaced below via a narrow shim on scraper's own
bound `threading` name, same mechanism, not touching the real global
`threading` module) is still a REAL thread, with real async start -- but
every instance is recorded in `_SPAWNED_TEST_THREADS` the moment `.start()`
is called. A test that deliberately exercises the stale-cache path (there is
exactly one such test today, in test_scraper_manual_file_isolation.py) must
call `join_all_spawned_test_threads()` (defined below) after the call that
may have spawned one, before asserting on shared state or letting its own
`tempfile.TemporaryDirectory()` fixture get cleaned up -- this is the
"explicitly join" half of "explicitly prevent or join workers". This is
opt-in per test, not automatic: a future test that populates a stale cache
and forgets to join will not get an error from this file, only from timing
flakiness in its own assertions. The tracking registry plus an atexit join
(below) bounds the risk to "a future test's own missing join call", not to
cross-test corruption of the shared isolation paths: whatever MANUAL_FILE/
ARCHIVE_FILE/CACHE_FILE a thread was spawned to act on were already redirected
to this process's isolation dir by the time any thread exists, so even an
unjoined thread cannot reach the real repo files -- it can only race some
other test's narrower temp-dir fixture, which is why joining still matters
for correctness, just not for this file's core isolation guarantee.
"""
import atexit
import json
import shutil
import tempfile
import threading as _real_threading
from pathlib import Path

import scraper

_ISOLATION_DIR = Path(tempfile.mkdtemp(prefix="taiwan_art_test_isolation_"))
atexit.register(shutil.rmtree, _ISOLATION_DIR, ignore_errors=True)

_REAL_ROOT = Path(scraper.__file__).resolve().parent
_ISOLATED_MANUAL_FILE = _ISOLATION_DIR / "manual_exhibitions.json"
_ISOLATED_ARCHIVE_FILE = _ISOLATION_DIR / "archive.json"
_ISOLATED_CACHE_FILE = _ISOLATION_DIR / "cache.json"

# Seed the isolated manual file with a snapshot of the real one, taken once,
# here, so existing tests that rely on realistic fixture content (several
# already read manual_exhibitions.json directly, e.g.
# test_exhibition_identity_full_preview.py) keep working. This is a one-time
# copy, not a live path -- nothing written back through scraper.MANUAL_FILE
# during a test run ever reaches this snapshot's source file.
_real_manual = _REAL_ROOT / "manual_exhibitions.json"
if _real_manual.exists():
    shutil.copyfile(_real_manual, _ISOLATED_MANUAL_FILE)
else:
    _ISOLATED_MANUAL_FILE.write_text(json.dumps({"exhibitions": []}), encoding="utf-8")

scraper.MANUAL_FILE = _ISOLATED_MANUAL_FILE
scraper.ARCHIVE_FILE = _ISOLATED_ARCHIVE_FILE
scraper.CACHE_FILE = _ISOLATED_CACHE_FILE


_SPAWNED_TEST_THREADS = []


class _TrackingThread(_real_threading.Thread):
    """Identical to the real threading.Thread -- same async start, same
    locking semantics -- except every instance records itself in
    _SPAWNED_TEST_THREADS at .start() time, so a test can deterministically
    join it afterward instead of leaving it to finish on its own schedule."""

    def start(self):
        _SPAWNED_TEST_THREADS.append(self)
        super().start()


class _ThreadingShim:
    """Forwards everything except Thread to the real threading module, so
    scraper.py's existing `threading.Lock()` usage etc. is unaffected -- only
    `threading.Thread(...)` is replaced."""

    Thread = _TrackingThread

    def __getattr__(self, name):
        return getattr(_real_threading, name)


scraper.threading = _ThreadingShim()


def join_all_spawned_test_threads(timeout=5):
    """Call after any code path that might have spawned a _TrackingThread
    (e.g. fetch_all_exhibitions() hitting the stale-cache branch) and before
    asserting on shared state or letting a tempfile fixture get cleaned up.
    Drains _SPAWNED_TEST_THREADS, joining each with `timeout` seconds."""
    while _SPAWNED_TEST_THREADS:
        t = _SPAWNED_TEST_THREADS.pop()
        t.join(timeout=timeout)


atexit.register(join_all_spawned_test_threads)
