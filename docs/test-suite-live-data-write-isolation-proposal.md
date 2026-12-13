# Proposal: close the live-data write hole in the test suite (exhibition_details.json / validation_log.txt)

Status: PARTLY IMPLEMENTED on branch `fix/test-suite-live-write-isolation` (items A, B, C and the test-side part of the ?refresh=1 guard, since superseded by PR #174; see section 6 for exactly what was done vs. what is still only proposed). No workflow (`.github/`) or data file is changed.
Base: main at 2e16fcf435947cd6dea976615bcf3802e2f2031d. Investigated on Windows, Python 3.14, in a disposable clone.

## 1. Symptom

Running the whole suite with the documented-safe invocation

    py -m unittest discover -s tests -t . -p "test_*.py"

(611 tests, ~11-15 s, some unrelated Windows fcntl errors; 9 in the first reproduction, 7 in a later run) leaves the working tree dirty:

- `exhibition_details.json`: `fetched_at` values rewritten to "now" and new entries containing real scraped page text added (+38/-2 lines in one run).
- `validation_log.txt`: a new `--- Validation <YYYY-MM-DD HH:MM> ---` block appended (6 lines in one run, `[SHARED LINK] ...` entries).

`manual_exhibitions.json`, `archive.json` and `cache.json` are NOT touched: `tests/__init__.py` redirects those three. The two files above are outside its protected set.

## 2. Root cause (traced, not guessed)

I added a temporary tracer (local only, never committed) at the first line of `scraper._do_scrape_all` that dumped the Python stack. In the full-suite run it fired twice:

1. `tests/test_live_data_safety_net.py:81` (`test_discover_route_actually_archives_on_the_fixture_even_with_the_ineffective_mock`) -> `app.py:1035 discover()` -> `scraper.fetch_all_exhibitions` (`scraper.py:2653`, branch 3) -> `_do_scrape_all` (`scraper.py:2195`). This one writes nothing real (see section 4).
2. `tests/test_seo_canonical_hreflang.py:180` (`RoutesPassCanonicalAndHreflangTest.test_discover`) -> `app.py:1035 discover()` -> same chain. This is the one that dirties the tree.

Mechanism, step by step:

- `app.py:5` does `from scraper import fetch_all_exhibitions`, so app.py holds its own bound name. `discover()` calls that name (`app.py:1035`; likewise `index` at `app.py:517`).
- The tests do `patch("scraper.fetch_all_exhibitions", return_value=[])` (`test_seo_canonical_hreflang.py:~178`, `test_live_data_safety_net.py:~71`). That replaces the attribute on the `scraper` module only; app.py's already-bound name is untouched. The patch is a silent no-op. This is the same pattern as the #148 incident described in `tests/__init__.py`; the safety-net test even names itself "..._with_the_ineffective_mock".
- The isolated `CACHE_FILE` is empty, so `fetch_all_exhibitions()` takes branch 3 (`scraper.py:2650-2653`, "no cache at all") and runs `_do_scrape_all()` SYNCHRONOUSLY, in the test's own thread.
- `_do_scrape_all` (`scraper.py:2195-2240`) loads the manual data (an isolated copy of the real `manual_exhibitions.json`, which has many entries with detail-page links), then calls:
  - `_enrich_exhibitions(all_exhibitions, max_to_fetch=8)` (`scraper.py:2236`, def at `1960`). For up to 8 entries with a non-trunk link, no description >= 50 chars and no fresh cache entry it does a live HTTP GET (`_extract_exhibition_details` -> `_fetch`, `scraper.py:1790`, `requests.get` at ~254) and then `_save_details_cache` (`scraper.py:1783-1787`), which opens `DETAILS_FILE` (`scraper.py:1767`, a module constant built from `os.path.dirname(__file__)`) for writing. Real file written.
  - `_run_validation(all_exhibitions)` (`scraper.py:2237`, def at `1849`). When it finds any issue (the `[SHARED LINK]` check always finds some in current data) it appends to `os.path.join(os.path.dirname(__file__), 'validation_log.txt')` computed INLINE at `scraper.py:1950-1954` (there is no module constant to patch). Real file appended.
  - `_save_cache` writes to the already-isolated `CACHE_FILE` (fine).

The background-refresh thread is NOT the mechanism. `join_all_spawned_test_threads` / `_TrackingThread` only matter for branch 2 (stale cache present, `scraper.py:2639-2647`). In these runs the isolated cache never exists beforehand, so branch 3 (synchronous) is taken and the write happens inline in the test thread. The tracking/join machinery is irrelevant here, and the thread, if it ran, would write the same two real files, because neither path is isolated.

### Trigger depends on the first un-mocked caller, not on one test

The first test that reaches `fetch_all_exhibitions()` with the suite-wide empty isolated cache and a realistic manual file does the scrape; later tests get a cache hit (`scraper.py:2626`). In the full suite alphabetical order makes that `test_seo_canonical_hreflang.test_discover`. Verified by running single tests in a clean tree (all numbers from my runs):

| Run | scrapes | tree dirtied |
|---|---|---|
| `tests.test_live_data_safety_net` alone | 1 (0.07 s) | no |
| `tests.test_seo_canonical_hreflang` alone | 1 | YES (both files) |
| `...RoutesPassCanonicalAndHreflangTest.test_discover` alone | 1 (3.4 s) | YES |
| `...RoutesPassCanonicalAndHreflangTest.test_index` alone | 1 (3.1 s) | YES (`index` has no fetch mock at all) |
| `...test_archive`, `...test_search` alone | 0 | no |
| both modules together, either order | 2 | YES |
| whole suite | 2 | YES |

So `test_index` is a second, independent trigger, and `test_discover` is only "the one that happens to run first" in the full suite.

Correction of an earlier claim: an earlier version of this document (and the original report) said each test module alone never dirties real data. That was wrong. The per-module bisect used `py -I -m unittest <module>`, which fails with ModuleNotFoundError (isolated mode drops the current directory from sys.path), so those tests never ran and "clean" meant "nothing executed". Re-run with plain `py -m unittest tests.test_seo_canonical_hreflang`, that single module alone dirties both `exhibition_details.json` and `validation_log.txt` (reproduced again on the fix branch's base in a disposable copy; `tests.test_editorial tests.test_venue_index` also dirtied both files). Always use plain `py` (not `-I`) with `-t .` for this repo and check the "Ran N tests" line.

## 3. What the existing isolation does and does not cover

Covered by `tests/__init__.py` (redirected to a per-process temp dir): `scraper.MANUAL_FILE`, `scraper.ARCHIVE_FILE`, `scraper.CACHE_FILE`.

Not covered, and written by a code path reachable from `fetch_all_exhibitions()`:

| Real file | Written at | Why not isolated |
|---|---|---|
| `exhibition_details.json` | `scraper.py:1783-1787` via `DETAILS_FILE` (`scraper.py:1767`); also READ at `1773` and `2031` | module constant never reassigned by `tests/__init__.py` |
| `validation_log.txt` | `scraper.py:1950-1954` (inline path, in `_run_validation`) | no constant exists to reassign |
| `validation_log.txt` | `validate_exhibitions.py:16` (inline path) | same; only reached if a test runs that script (not observed) |

Also noteworthy: (historical, before PR #174) `app.py:510-514`, `/?refresh=1` did `os.remove(<repo>/cache.json)` where the path was built from `app.__file__`, so it was an unisolated real path (cache.json is gitignored, so it never shows in `git status`; no current test passes `refresh=1`). Before the fix tests also had no network guard, so any un-mocked scraper call performed live HTTP.

The docstring claim that "the real files are not reachable from inside such a test run" is therefore true only for the three redirected files.

## 4. Why the safety-net test scrapes but writes nothing

Its fixture manual file has 2 rows without links, so `_enrich_exhibitions` has no targets (no network, no `_save_details_cache`), and `_run_validation` finds no issue (no append). It still runs the full `_do_scrape_all` but is harmless by luck of fixture content, not by isolation.

## 5. CI implication

Read-only review of `.github/workflows`:

- Only `archive-expired.yml` commits/pushes (scheduled daily + manual). It does `git add manual_exhibitions.json archive.json validation_log.txt`. It runs `archive_expired.py` and `validate_exhibitions.py`, NOT the unit tests, so test-suite pollution cannot enter that commit. (`validate_exhibitions.py` legitimately appends to `validation_log.txt` there; that is intended behavior, not this bug.) It does not add `exhibition_details.json`.
- Test workflows do not commit or push. Most run targeted files (`-p test_exhibition_seo.py` etc.). `manual-exhibitions-isolation-tests.yml` (pull_request, path-filtered to scraper.py/app.py/tests) runs the FULL suite, but inside a disposable `git archive` export, so the polluting writes land in a throwaway directory. It checks drift only for `manual_exhibitions.json` and `archive.json`, so it would not notice this bug even in the real checkout. I did not find a workflow that runs `test_seo_canonical_hreflang.py` alone (grep for the file name only hit the isolation workflow's path filter).
- Consequence: in CI this is wasteful (live HTTP, ~3 s) and invisible, but cannot corrupt the repo. The real risk is local: a developer or agent who runs the suite and then `git add -A` / commits would publish test-run-dependent real scrape output (`fetched_at` churn, fresh scraped text) as if it were curated data. `exhibition_details.json` holds hand-curated 3-language descriptions, and `_enrich_exhibitions` can overwrite entries. Not verified in this investigation: whether any scraped entry replaced a curated one (the observed diff added/retimed entries; I did not audit semantics).

## 6. Fix: implemented vs. still proposed

Implemented on `fix/test-suite-live-write-isolation`:

A. DONE - ineffective mocks. `test_index` and `test_discover` in `tests/test_seo_canonical_hreflang.py` now patch `webapp.fetch_all_exhibitions` (the name app.py actually binds). Other routes import `fetch_all_exhibitions` locally inside the view, so `patch("scraper.fetch_all_exhibitions")` is effective for them; only `index()` (`app.py:517`) and `discover()` (`app.py:1035`) use the module-level binding. `test_live_data_safety_net.py` is intentionally unchanged: it keeps the ineffective mock on purpose so the real pipeline runs; its writes are now isolated by B.

B. DONE - `tests/__init__.py` now also redirects `scraper.DETAILS_FILE` (seeded with a one-time copy of the real file), `scraper.VALIDATION_LOG_FILE`, `scraper.DEDUP_LOG_FILE` and `validate_exhibitions.VALIDATION_LOG_FILE` into the per-process temp dir. Production change (minimal): new module constants `VALIDATION_LOG_FILE` / `DEDUP_LOG_FILE` in `scraper.py` and `VALIDATION_LOG_FILE` in `validate_exhibitions.py`, each defined as exactly the same `os.path.join(os.path.dirname(__file__), '<name>')` expression the code used inline, so runtime default paths are identical (asserted by a test that loads scraper.py from source). `dedup_log.txt` (`scraper.py` dedup step, appended when duplicates are removed) was an additional unisolated write and is covered too.

C. DONE - test-time network guard in `tests/__init__.py`: `socket.getaddrinfo`, `socket.socket.connect` and `connect_ex` raise `tests.NetworkAccessBlocked` (an OSError) for any non-loopback host (requests and urllib both go through these). Loopback and AF_UNIX stay allowed. Opt out deliberately with `TEST_ALLOW_NETWORK=1`. The real-pipeline safety-net test still passes because enrichment errors are swallowed; it no longer touches the network.

?refresh=1: DONE (test side only). `tests/__init__.py` wraps `os.remove`/`os.unlink` to raise PermissionError for any path inside the real repo root, so a test can never delete the real `cache.json`. `tests/test_test_isolation_guards.py` originally exercised `/?refresh=1` with `app.__file__` pointed at a temp dir. Update after PR #174: `/?refresh=1` no longer deletes `<app dir>/cache.json` (the param is inert), so that test now asserts a 200 response and that the cache file is retained byte-for-byte; a separate test keeps covering deletion of a same-named temp file.

New tests: `tests/test_test_isolation_guards.py` (path redirection, defaults unchanged, delete guard, inert refresh param, network denial incl. requests/urllib, loopback allowed).

Still only PROPOSED (not done):

D. Extend the CI drift guard: add `exhibition_details.json validation_log.txt` (and `cache.json`) to the `git status --porcelain --` and sha256 lists in `manual-exhibitions-isolation-tests.yml`. Workflow edit (out of scope here), separate review.

E. Make the refresh path injectable in app.py (e.g. a CACHE_FILE-style constant) instead of `os.path.dirname(__file__)`; production change, not done.

Caveat: invocations that bypass `tests/__init__.py` (running a file as a script, or `discover` without `-t .`) are still unprotected, as documented in that file.

### How to verify (before/after)

From a fresh clone of the fix branch, with network available:

    sha256sum exhibition_details.json validation_log.txt manual_exhibitions.json archive.json > /tmp/before.sha
    py -m unittest discover -s tests -t . -p "test_*.py"
    git status --short            # expect: empty (before the fix: M exhibition_details.json, M validation_log.txt)
    sha256sum -c /tmp/before.sha  # expect: all OK
    # repeat with network disabled (unplug / firewall) to confirm no hidden live dependency
    # and run each test_*.py module alone the same way (git checkout -- the two files between runs while on the unfixed code)

Expected "before" on main: both files differ after the run (reproduced 3/3 here). Expected "after": identical hashes, empty `git status`, and (with C) a loud failure if any test re-introduces an un-mocked scrape. Result on the fix branch (disposable copy, plain `py`): full suite ran 619 tests (7 import errors from Windows-only `fcntl` in `test_exhibition_identity_*`, 18 skipped, unrelated); sha256 of all 467 tracked files identical before/after; unfixed base ran 611 tests and dirtied the two files.

### Scope limits of the guards (accurate statement)

- The `os.remove` / `os.unlink` guard only intercepts those two functions. A relative name passed with `dir_fd=` (what `shutil.rmtree` and `tempfile` cleanup do) is resolved against the directory behind that fd, not the process cwd: on Linux the fd is mapped via `/proc/self/fd`, on macOS via `fcntl.F_GETPATH`. (Resolving against the cwd was a bug that made Python 3.12.16 tempfile cleanup fail in CI, where cwd is the repo root; older 3.12.x masked it by retrying with an absolute path.) If the fd cannot be mapped to a path, the guard falls back to refusing only when the target is the same file (same device and inode) as `<repo root>/<name>`; that fallback does not cover real subdirectories. `dir_fd` is not supported for `os.unlink` on Windows, so it does not arise there. The guard does **not** cover any other write or destructive operation: `open()` in write/append mode, `shutil.*`, `os.rename`/`os.replace`, `pathlib` writes, etc. are unguarded. Keeping tracked files clean relies on redirecting the known write paths (section above), not on this guard.
- The socket/network guard is a best-effort tripwire for accidental external access, not a complete sandbox. It patches only `socket.getaddrinfo` and `socket.socket.connect`/`connect_ex`; it does not intercept `sendto`, subprocesses, C extensions that call the OS directly, or traffic forwarded through loopback.
- No new security infrastructure is proposed here; these are known, documented limits.

## 7. History of exhibition_details.json churn (read-only audit)

`git log -- exhibition_details.json` on this base: 159 commits (157 by the repo bot account, 2 by a human author), 104 in 2026-06, 48 in 2026-07, then 1/2/1/3 in 2026-08/09/11/12. Almost all are intentional curation commits (venue/exhibition additions, description fixes). One commit is explicitly a test-pollution artefact: `4f572eb` (2026-11-22) "Update exhibition details cache (triggered during testing)". No other commit message names tests. Whether other mixed commits also carried incidental `fetched_at` churn was not audited per-diff. Nothing was reverted.

## 8. Limitations of this investigation

- One OS/Python (Windows, 3.14); not run on Linux CI. Windows `fcntl` import errors (7 in the full suite here, 9 in the first reproduction) are unrelated and were not examined.
- Live-network results vary, so exact pre-fix diff content differs run to run; the write PATH is deterministic.
- Post-fix verification ran with network available but denied by the guard; a run with the machine actually offline was not done.
- I did not audit whether scraped entries ever overwrote curated entries in `exhibition_details.json`.
