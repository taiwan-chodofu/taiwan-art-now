"""Suite-wide write isolation for #148 -- executed automatically, exactly once,
the moment anything imports the `tests` package. This happens for every test
invocation this project uses: `python -m unittest discover -s tests`,
`python -m unittest tests.test_whatever`, pytest, every existing CI workflow's
`-p test_*.py` invocation, and any IDE test runner. Importing a submodule of a
package always imports the package first, so there is no way to run any test
in this directory without this file executing first.

Per-test `unittest.mock.patch.object(scraper, "MANUAL_FILE", ...)` calls (several
already exist, e.g. in test_scraper_manual_file_isolation.py) remain fully
compatible: patch.object saves whatever value it finds at patch time -- which
is already this isolated path by the time any test runs -- and restores that
same isolated value afterward, never the real repo path.

This exists because #148 happened: two tests patched scraper.fetch_all_exhibitions
while hitting routes ("/" and "/discover") that resolve the name through app.py's
own module-level-bound reference instead, making that patch a silent no-op.
Fixing those two tests (see test_seo_canonical_hreflang.py) closes the one known
hole, but per-test path patches are not a suite-wide safety net -- any future
test that makes the same kind of mistake, on any route, would reopen the same
risk. This file is that backstop: no matter what any individual test does or
forgets to mock, the real manual_exhibitions.json / archive.json / cache.json
cannot be reached from inside a test run, because the paths scraper.py writes to
are redirected to a disposable per-process temp directory before any test
module is even imported. This also closes the background-thread path:
fetch_all_exhibitions() only ever spawns its background refresh thread when a
*stale* cache file already exists at CACHE_FILE; since the isolated CACHE_FILE
starts out absent, that branch can never fire during a test run, so no thread
spawned by any test can reach the real files either.
"""
import atexit
import json
import shutil
import tempfile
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
