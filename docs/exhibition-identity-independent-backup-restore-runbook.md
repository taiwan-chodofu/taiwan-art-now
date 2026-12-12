# Exhibition identity: independent backup and restore runbook (DRAFT, proposal only)

Status: documentation only. Nothing in this file has been executed against a real
backup location. No production restore, deploy, merge or credential is involved.
This addresses Sequence item 1 of `docs/exhibition-identity-cutover-gates.md`
("retain independent backup, verify restore"). It does not waive or satisfy that
gate by itself: the gate is satisfied only after the owner performs the steps below
for real and a restore from that real copy is verified.

Revision (corrections after review): the offline CODE snapshot is now REQUIRED (data
alone cannot bring the site back); extraction is byte-safe on Windows; the manifest
enforces an exact file set and exact counts; "scratch stale-ID rejection" is separated
from "comparison against authoritative current IDs"; pair ambiguity is measured; an
offline site smoke-test plan is added (sections 2, 4, 6, 9, Appendix B).

## 1. What is being protected (verified against main 2e16fcf)

Five public, git-tracked files at the repository root (sizes at 2e16fcf):

| File | Bytes | Shape | Writers / readers (code) |
|---|---|---|---|
| `exhibition_identity_registry.json` | 416,646 | `{schema_version:1, exhibitions:[155]}`, each with UUIDv4 `exhibition_id` + `slugs` | Writer `sync_exhibition_identity_registry.py` is RETIRED (`WRITER_RETIRED = True`); `scripts/exhibition_identity_lifecycle.py`, `scripts/exhibition_identity_snapshot.py` (`save_snapshot`), `scripts/exhibition_identity.py` (`IdentityRegistry` validation) |
| `manual_exhibitions.json` | 485,555 | `{generated, exhibitions:[194]}` | `archive_expired.py` (read+write), `scraper.py` (read), `app.py`, `detect_new_exhibitions.py`, `send_weekly_digest.py`, `check_duplicates.py`, `check_shared_links.py`, identity dry-run scripts |
| `archive.json` | 1,295,954 | `{exhibitions:[468]}` | `archive_expired.py` (read+write), `app.py`, `scraper.py`, `check_duplicates.py`, identity eligibility/lifecycle scripts |
| `museums_master.json` | 190,755 | `{regions, categories, museums:[209]}` | `app.py`, `scraper.py`, `detect_new_exhibitions.py`, `validate_data.py`, `verify_official.py`, `send_weekly_digest.py` |
| `exhibition_details.json` | 563,351 | dict keyed by exhibition link URL (222 keys) | `scraper.py` (read+write), `app.py`, `check_shared_links.py` |

Total about 2.95 MB (2,952,261 bytes) uncompressed.

### What must stay consistent between them (measured at 2e16fcf)

- Registry IDs are unique valid UUIDv4 (enforced by `IdentityRegistry`).
- The registry is associated with `manual_exhibitions.json` / `archive.json` NOT by
  an `exhibition_id` field (0 of 194 manual and 0 of 468 archive rows carry one at
  this commit) but by the pair `(museum, title_zh)`: 155 of 155 registry records
  match a manual or archive row on that pair. A backup must therefore capture
  registry, manual and archive from the SAME commit, or those matches can break.
- Pair ambiguity (measured at 2e16fcf; a pair is `(museum, title_zh)`):
  registry 155 records / 155 distinct pairs (0 duplicates); manual 194 rows / 194
  distinct pairs (0 duplicates); archive 468 rows / 467 distinct pairs (1 duplicated
  pair: `99dac` + 維度游移II-張可昕創作個展, two rows with the same link and different
  dates/English title; that pair is NOT in the registry). Registry pairs found in
  manual: 132; in archive: 24; in neither: 0; in BOTH manual and archive: 1
  (`soulangh` + 沿線定位, so 132 + 24 - 1 = 155). So 1 of 155 registry records matches
  more than one non-registry row. 506 of the 662 manual+archive rows (194 + 468) have no
  registry record at all (not an error claim; only 155 records exist). One archive
  row (`museum` = `alien`) has an empty `title_zh`, so it cannot form a usable pair.
  Existence of a matching pair is NOT proof of identity: two different exhibitions can
  share museum and title, the same exhibition can be retitled, and the pair match was
  only checked for presence, never for same dates/link/artists. Treat the pair check as a
  consistency smoke signal, never as proof that a restored row is "the" exhibition that
  an issued ID refers to; the authoritative statement is the issued ID list (section 6B).
- Every registry `museum` exists as an `id` in `museums_master.json` (155 of 155).
  (Observation, not a defect claim: 2 archive museum values are not in the master.)
- `exhibition_details.json` is keyed by link; 165 of 194 manual links have no entry
  at this commit, so a missing key there is normal and not a corruption signal.
- `archive_expired.py` preserves existing `exhibition_id` values when moving rows
  (see `tests/test_archive_expired_identity_preservation.py`).

## 2. Proposed backup: one exact-commit snapshot kept outside the working tree

Principle: copy the tracked file bytes of ONE commit (not the working tree, which may
contain uncommitted or CRLF-converted bytes), record the commit SHA, and record an
ordinary sha256 per file. sha256 is only an integrity check against accidental
corruption. It is not a signature and gives no protection against a deliberate
substitution. No signing, no new infrastructure.

Folder layout (names are examples). Every file below is REQUIRED; a missing or extra
file makes the backup invalid:

```
exhibition-backup-YYYYMMDD-<first 7 of commit>/
  exhibition_identity_registry.json   data (exact bytes of the commit)
  manual_exhibitions.json             data
  archive.json                        data
  museums_master.json                 data
  exhibition_details.json             data
  code-<7>.tar                        REQUIRED offline code snapshot (see below)
MANIFEST-<7>.json                     stored OUTSIDE the folder (see section 4, step 6)
```

### Required offline code snapshot (allowlist, not a full-history bundle)

The five data files cannot bring the site back by themselves: `app.py`, templates,
static assets and `editorial/` are needed to serve pages. If GitHub is unavailable the
data copy alone is not an offline recovery. Therefore a code snapshot of the SAME commit
is REQUIRED: `git archive` of an exact allowlist of tracked paths. A full-history
`git bundle` is NOT part of the required set (it carries all history, including any
sensitive or removed content, and its contents are not reviewed); make one only after a
separate review.

Allowlist (verified against the real tracked tree at 2e16fcf, 466 tracked files in
total; 198 selected):

| Rule | Real paths at 2e16fcf | Count |
|---|---|---|
| root `*.py` | `app.py`, `scraper.py`, `archive_expired.py`, `private_*.py`, `subscriber_*.py`, `versioned_subscriber_*.py`, `webhook_security.py`, ... | 43 |
| `scripts/*.py` (top level only; app imports `scripts.exhibition_link_policy`) | `scripts/exhibition_identity*.py`, `scripts/exhibition_link_policy.py`, ... | 37 |
| root data JSON | `museums_master.json`, `manual_exhibitions.json`, `archive.json`, `exhibition_details.json`, `exhibition_identity_registry.json`, `artist_activities.json`, `taishin_award.json`, `excluded_exhibitions.json` | 8 |
| root `*_manual.json` (read by `scraper.py`) | `absolute_manual.json` ... `tnam_manual.json` | 21 |
| `requirements.txt`, `render.yaml` | same names | 2 |
| `templates/` | `index.html`, `archive.html`, `essay.html`, `exhibition_detail_page.html`, ... | 20 |
| `static/` | `static/js/*.js` (52), `static/fonts/*.otf` (2), `sw.js`, `manifest.json`, `essay.css`, `essay.js`, icons, `og-image.png` ... | 65 |
| `editorial/` | `editorial/001.txt`, `editorial/001-second.txt` (the `/essays/001` pages return HTTP 500 without them: verified by removing the folder in a scratch copy) | 2 |

The per-rule counts sum to 198 (43+37+8+21+2+20+65+2), equal to the file list the tool
stores in the manifest; re-run the tool rather than trusting this table.

Deliberately NOT in the allowlist: `tests/`, `docs/`, `.github/`, `*.bat`, `README` and
other markdown, `subscribers.json`, `push_subscribers.json` (empty stubs at 2e16fcf:
`{"users": {}}` and `{"subscriptions": {}}`; the app recreates what it needs, and they are
runtime/private state by name), `sns_check_state.json`, `validation_log.txt`, `.env*`.
Re-check this list at every new commit; a new top-level directory the app starts using
will not be captured until the allowlist is updated (the smoke test in section 9 is what
catches that).

### Byte-safe extraction on Windows (required)

Do NOT write backup files with shell redirection (`git show x > file`) from PowerShell
or `cmd`: Windows PowerShell 5.1 pipes native output through its text encoder. Measured
here with `git show 2e16fcf:manual_exhibitions.json > ps.json` in Windows PowerShell
5.1: 780,704 bytes, sha256 `EF7E53F0...` instead of the correct 485,555 bytes /
`DCE4DC38...` (re-encoded to UTF-16 with a BOM). Git Bash `>` happened to be identical
but depends on shell and `core.autocrlf` settings, so do not rely on it. Use one of:

- `git archive --format=tar --output=<ABSOLUTE path> <SHA> -- <exact paths>` (git writes
  the file itself; the path must be absolute when `git -C` is used, otherwise git
  resolves it relative to the repo and fails);
- Python `subprocess.check_output(["git","show",f"{SHA}:{path}"])` returning bytes,
  then `Path.write_bytes(...)` (no `text=True`, no `shell=True`, no `print`).

Always pass exact paths (a list built from `git ls-tree -r -z --name-only <SHA>`
filtered by the rules above), because `git archive` and `git ls-tree` do not accept the
same pathspec magic (`:(glob)` is rejected by both here), and an exact list lets the
manifest enforce the set. Extract with `tarfile.extractall(dst, filter="data")` into a
new empty folder. The tool in Appendix B does all of this.

### Explicit exclusions

- Secrets of any kind, `.env*`, tokens, git credentials, `~/.git-credentials`.
- Private user data: subscriber/messenger/push snapshots, favourites ("want") and
  visited ("seen") state, tombstones, GA exports, `private_inbox*` data. These are
  covered by a separate, encrypted procedure (see
  `docs/security/EXHIBITION_BACKUP_AND_STALE_TAB_CUTOVER_DRAFT.md`) and must never be
  put in this public-data backup.
- Databases (any PostgreSQL / Render DB dump).
- Untracked files, `validation_log.txt`, caches, `.github/` secrets or settings.

## 3. Optional second offline copy (describe only)

If the owner wishes, a second copy of the same folder may be kept on one existing
owner-controlled device (for example an existing personal PC or external disk the owner
already uses). This runbook does not access, mount, upload to or require any device,
cloud drive or service; it is the owner's decision and action. The second copy should
carry the same MANIFEST so the two can be compared with sha256.

## 4. Owner steps (numbered, plain)

Run in a normal terminal, in a throwaway folder, not inside the live project folder.
Python 3 (`py` on Windows) is required. Nothing here needs a login.

1. Pick the commit to protect, normally the current `main` head. Write down its SHA:
   `git ls-remote https://github.com/taiwan-chodofu/taiwan-art-now.git refs/heads/main`
2. Fresh clone elsewhere, check out exactly that SHA:
   `git clone https://github.com/taiwan-chodofu/taiwan-art-now.git snap-src`
   `cd snap-src` then `git checkout <SHA>`
3. Save Appendix B as `backup_tool.py` OUTSIDE `snap-src` (do not run Python from inside
   a downloaded repo). Create the backup (data + REQUIRED code tar + manifest):
   `py -I backup_tool.py make snap-src <SHA> exhibition-backup-YYYYMMDD-<SHA7>`
   The manifest `MANIFEST-<SHA7>.json` is written next to (not inside) that folder.
   The tool refuses to write if the record counts differ from the expected ones.
4. Verify at once: `py -I backup_tool.py verify exhibition-backup-YYYYMMDD-<SHA7> MANIFEST-<SHA7>.json`
   It must print `VERIFY OK`. Any missing file, extra file, checksum or count difference
   is a failure: redo the backup. Do not use PowerShell `>` or `Out-File` for any of this.
5. Copy the folder to storage that is NOT the project folder and NOT the same GitHub
   repository (separate disk or an owner-controlled device); optionally a second copy
   (section 3). Keep the MANIFEST in a different place from the data.
6. Authoritative current registry: also save the current issued-ID list (the registry of
   the live head, or the owner's own record of issued IDs) as `current-registry.json`
   next to the manifest. Without it a restore can only be checked for self-consistency
   (section 6A), not for being the current one (section 6B).
7. Restore drill, only into a NEW empty folder (never the live project):
   `py -I backup_tool.py verify <copy> <manifest> current-registry.json`, then extract the
   code tar into a second new folder and run the smoke test (section 9). Record date,
   SHA, result. Repeat after any change of the protected commit.

Estimated storage: the data files total 2,952,261 bytes; the measured code tar at
2e16fcf is 16,465,920 bytes (about 16 MB: fonts and images dominate), so about 19 MB per
snapshot uncompressed; compressed size not measured. Twelve snapshots is about 230 MB.
No full-history bundle is included (its size was not measured and it is not required).

## 5. Hard rules for any real restore

- Never overwrite live data. Restore into a new directory, compare, and have the owner
  review a diff before any file is placed anywhere live.
- Never restore a stale registry over already-issued IDs. Issued IDs are public URLs.
  A restore that drops or changes any `exhibition_id` present in the live registry must
  be refused; `scripts/exhibition_identity_snapshot.py::save_snapshot` already raises
  "Snapshot must preserve existing identities" for this case.
- A scratch-folder rejection of a stale registry proves only that the check works; it
  does not prove the restored registry is the authoritative current one (section 6B).
  Do not place a restored registry anywhere live until 6B passes against a registry or ID
  list obtained independently of the backup.
- Restore the five files together from one manifest, never mixing files of different
  commits (registry vs manual/archive association is by `(museum, title_zh)`).
- Do not restore user maps (want/seen) over newer writes (cutover gates, Rollback).
- A restore is a data rollback and needs its own reviewed procedure per the gates doc.

## 6. Validation after restoring into a scratch folder

Two different questions; passing A never implies B.

### 6A. Is the copy intact and self-consistent? (offline, needs only the backup)

1. The folder contains EXACTLY the five data files plus the code tar: a missing OR extra
   file fails (the tool compares directory listing to the manifest).
2. sha256 and byte size of every data file and of the code tar equal the manifest.
3. The tar's member list equals the manifest's code file list exactly (no missing, no
   extra) and each member's sha256 matches; `app.py`, `requirements.txt`,
   `editorial/001.txt`, `editorial/001-second.txt` are present.
4. Every file parses as JSON; `exhibition_identity_registry.json` has unique valid
   UUIDv4 `exhibition_id` values (`IdentityRegistry` in the repo does the same check).
5. Counts equal EXACTLY the expected values: registry 155, manual 194, archive 468,
   museums 209, details 222 (re-verified from the tree at 2e16fcf: 155 / 194 / 468 / 209
   / 222). These numbers belong to commit 2e16fcf; for any later commit the owner must
   re-count from that commit and change the expected values on purpose, in the manifest
   step, not silently at restore time.
6. Pair checks (section 1): report, do not "fix", the known ambiguity (1 archive
   duplicate pair, 1 registry pair present in both manual and archive, 1 archive row
   without `title_zh`). A new or larger ambiguity count than the manifest-time count is a
   reason to stop and review.

### 6B. Is it the authoritative CURRENT registry? (needs an independent source)

The scratch stale-ID rejection in section 8 (`save_snapshot` refusing to drop an issued
ID) only shows the guard code works on a registry the drill itself built. It says
nothing about whether the backup registry is current. To establish that, compare the
restored registry with an authoritative current list obtained independently of the
backup: the registry at the live head commit, and/or the owner's record of IDs already
issued (public URLs). Required result:

- every `exhibition_id` in the current list exists in the restored registry (0 lost);
- for each such ID the `(museum, title_zh)` is unchanged (0 changed); because pair
  equality is not proof of identity, also compare `slugs` and `link` and review any
  difference by hand before use;
- IDs present only in the restored registry are not fatal but must be listed for the
  owner (they may be an older state having extra rows, or a different lineage).

Appendix B `verify ... current-registry.json` implements the first two checks (lost IDs
and changed pairs); `slugs`/`link` comparison and the manual review are left to the
owner. At the time of writing, the public `sitemap.xml` of 2e16fcf contains 0
UUID-style exhibition URLs (1,108 `<loc>` entries, none with an ID), so there is no
public issued-ID list to compare against there; the owner's own record is the source.

## 7. Existing tooling reuse and its limits

- `scripts/exhibition_identity_snapshot.py`: validates registry schema and refuses to
  drop issued IDs. Used in the drill.
- `scripts/corrupt_backup_byte.py`: flips one byte of a file; used to demonstrate
  corruption rejection.
- `scripts/verify_exhibition_state_backup.py`, `rehearse_private_backup_restore.py`,
  `verify_private_backup.py`: these cover the PRIVATE versioned want/seen state and the
  messenger/push subscriber snapshots, NOT the five public files. They were not used
  on the five files. They remain relevant for the separate private-data backup.
- The sha256/manifest/restore verification for the five files has no dedicated
  script in the repository; the drill driver in Appendix A and the tool in Appendix B
  were written for this rehearsal and are documentation, not supported tools. Adding a
  script is a code change and is out of scope here. Appendix A's `restore_verify`
  predates the exact-set requirement (it did not detect extra files and did not cover
  code); Appendix B supersedes it for manifest handling.

## 8. Synthetic drill performed 2026-12-12 (results)

Environment: Windows, Python 3.14 (`py`), fresh shallow clone of main at
2e16fcf435947cd6dea976615bcf3802e2f2031d on a new branch. Drill input was the five
public tracked files copied (via `git show <SHA>:<file>`) into a temporary directory;
no live path, network call, database or credential was used. The temp directory was
deleted by the driver at the end.

Existing unit tests, each run individually (not the whole suite):

```
py -m unittest tests.test_exhibition_identity_snapshot          Ran 6 tests ... OK
py -m unittest tests.test_exhibition_state_backup               Ran 4 tests ... OK
py -m unittest tests.test_private_backup_restore_rehearsal      Ran 5 tests ... OK
py -m unittest tests.test_private_backup_verification           Ran 5 tests ... OK
py -m unittest tests.test_corrupt_backup_byte                   Ran 2 tests ... OK
```

Total 22 tests, 0 failures. Note: `py -I -m unittest tests.<module>` fails with
`ModuleNotFoundError: No module named 'tests'` because `-I` drops the current directory
from the import path; plain `py -m unittest` from the repo root was used instead. The
fcntl-dependent identity tests were not separately run under WSL.

Drill driver output (Appendix A script, `py drill.py <clone>`):

```
commit 2e16fcf435947cd6dea976615bcf3802e2f2031d total bytes 2952261
RESTORE OK: {'registry': 155, 'manual': 194, 'archive': 468, 'museums': 209, 'details': 222, 'registry_assoc_ok': True}
clone working-tree files identical to backup: True
MISSING rejected: FileNotFoundError missing archive.json
CORRUPT rejected: ValueError checksum mismatch manual_exhibitions.json
re-restore OK: {... same counts ...}
STALE registry (issued ID dropped) rejected: ValueError Snapshot must preserve existing identities
full registry re-save OK
temp dir removed
```

The corruption was produced with the existing `scripts/corrupt_backup_byte.py`
(one byte flipped in the middle of the backup copy of `manual_exhibitions.json`).

sha256 of the five files in the drill clone, equal to the `main` blobs:

```
af5194783d4bc0758a84ff39435b3e919559839b83c226c56b114c05479a832c  exhibition_identity_registry.json
dce4dc38e83a346074311b58b8d47e52542e92f9ca1de9d13ed47779283bd9d5  manual_exhibitions.json
a322e7a11216c8afa046277500fac70d604c663fbc4f49d05874a2b52e6face8  archive.json
b78c9d28daa2965cd04d07b8bd61f3af4bda144cd0f632ca59ff6c778f89b792  museums_master.json
ba39120be27d823757de2f97dc231aec59141d66ab2af45164285506af3d0cc7  exhibition_details.json
```

### What this drill is NOT

A synthetic or disposable drill is NOT proof of an actual production backup or
restore. It shows only that the procedure and checks work on a temp copy of public
data. It does not show that any real backup exists, that a real second location is
reachable or readable, that the owner can follow the steps, that the private
want/seen data or any database can be restored, or that GitHub history is
independent of GitHub (it is not). Gate 1 remains OPEN until the owner makes a real
copy, a restore from that real copy is verified, and the result is recorded.

### Limitations and not demonstrated

- No real backup was created; no external device or location was accessed.
- Using git-tracked public data means the drill is a copy of data that is already on
  GitHub; it checks the method, not independence.
- sha256 detects accidental corruption only, not tampering.
- Windows line endings: use `git show` blobs, not working-tree copies, or hashes may
  differ under `core.autocrlf`.
- Private data (want/seen, subscribers, DB) restore was not exercised.
- WSL/Linux run of fcntl-dependent identity tests was not performed.

## 9. Offline site smoke-test plan (run on the restored CODE snapshot)

Goal: show that the extracted code tar plus its data can serve the public site, without
GitHub or network access to the live site. Do it in a new empty folder, never in the live
project; the app writes `cache.json` and `validation_log.txt` next to itself.

Prerequisites (not captured by the snapshot): Python (3.14.3 was used here; Render uses
3.11.0 per `render.yaml`; 3.11 was NOT tested) and the packages from `requirements.txt`
installed. Offline, that needs a wheel cache the owner prepared in advance; this runbook
does not create one (unverified offline). No `DATABASE_URL` is needed for these pages.

Run (Flask test client, no listening socket, no network exposure):
`py -I smoke.py <code-<7>.tar> <NEW empty folder>` (Appendix C).

Expected results, observed on the code tar of 2e16fcf (HTTP status / response bytes):

| Path | Status | Bytes (observed) |
|---|---|---|
| `/health` | 200 | 2 |
| `/` and `/?lang=zh` | 200 | 741,323 |
| `/archive` | 200 | 175,620 |
| `/essays` | 200 | 2,494 |
| `/essays/001`, `/essays/001/second` | 200 | 14,482 / 63,000 |
| `/essays/001/exhibition` | 302 (redirect, expected) | 247 |
| `/privacy` | 200 | 1,711 |
| `/robots.txt`, `/sitemap.xml` | 200 | 80 / 149,986 |
| `/discover`, `/featured`, `/artists`, `/search?q=art` | 200 | 311,452 / 50,611 / 138,734 / 38,216 |
| `/venue/tfam`, `/exhibition/tfam/0`, `/nearby/tfam` | 200 | 2,810 / 29,737 / 24,901 |
| `/static/manifest.json`, `/static/sw.js`, `/static/og-image.png`, `/static/fonts/NotoSansTC-Regular.otf` | 200 | 480 / 2,880 / 22,527 / 5,683,368 |
| `/nope-404` | 404 | 207 |

Byte sizes depend on the data date (some pages show dates), so compare status codes
strictly and sizes only roughly (same order of magnitude, not 0). A 500 on
`/essays/001` means `editorial/` is missing; a 500 or import error on `/` means code or
data is missing; any 404 on a path that is 200 above is a failure. The log line
"Validation found 4 issues. See validation_log.txt" appeared in the observed run and is
not a failure by itself (written by `scraper.py`; not investigated). This test does not
prove push, Messenger, subscriber, or database features work, and it was not run against
a real owner backup.

## 10. Verification performed for this revision (2026-12-12)

All in scratch folders under `.claude/workspace/bk-fix`; no network call beyond cloning
the public repo; nothing was written to the repo clone except this file.

- Counts re-read from `git show 2e16fcf:<file>`: 155 / 194 / 468 / 209 / 222; 0 of 194
  manual and 0 of 468 archive rows have `exhibition_id`; registry has 155 unique IDs.
- Pair ambiguity numbers in section 1 computed from the same blobs.
- Appendix B: `make` produced 5 data files + `code-2e16fcf.tar` (198 files, 16,465,920
  bytes; tar member list equal to the stored list); `verify` printed `VERIFY OK`.
  Negative tests, each rejected: extra file (`extra stray.txt`), missing file (`missing
  archive.json`), one flipped byte via `scripts/corrupt_backup_byte.py` (`checksum
  manual_exhibitions.json`). Against a synthetic "current" registry: one extra issued ID
  rejected (`1 issued IDs missing, 0 changed`); one changed title rejected (`0 missing, 1
  changed`); the true registry accepted.
- Smoke test (Appendix C) on the code tar from that backup: results as in section 9.
- Windows PowerShell 5.1 redirect corruption measured as stated in section 2.

Not verified: a real backup location; Python 3.11; offline package installation; the
fcntl-dependent tests under WSL; behaviour of any later commit than 2e16fcf; any
restore of private data or database.

## Appendix A: drill driver (documentation only, not a supported tool)

```python
import hashlib, json, shutil, subprocess, sys, tempfile
from pathlib import Path
CLONE = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(CLONE))
from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_identity_snapshot import save_snapshot
FILES = ["exhibition_identity_registry.json","manual_exhibitions.json","archive.json","museums_master.json","exhibition_details.json"]
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
sha_ = subprocess.check_output(["git","-C",str(CLONE),"rev-parse","main"] if False else ["git","-C",str(CLONE),"rev-parse","HEAD"],text=True).strip()
work = Path(tempfile.mkdtemp(prefix="bkdrill_"))
bk, rs = work/"backup", work/"restore"; bk.mkdir(); rs.mkdir()
# 1 backup: exact-commit blobs (git show, not working tree)
for f in FILES:
    (bk/f).write_bytes(subprocess.check_output(["git","-C",str(CLONE),"show",f"{sha_}:{f}"]))
man = {"commit": sha_, "files": {f:{"sha256":sha(bk/f),"bytes":(bk/f).stat().st_size} for f in FILES}}
(work/"MANIFEST.json").write_text(json.dumps(man,indent=2),encoding="utf-8")
print("commit",sha_,"total bytes",sum(v["bytes"] for v in man["files"].values()))
def restore_verify(src, dst, manifest):
    shutil.rmtree(dst, ignore_errors=True); dst.mkdir()
    for f,m in manifest["files"].items():
        p = src/f
        if not p.exists(): raise FileNotFoundError(f"missing {f}")
        if sha(p)!=m["sha256"]: raise ValueError(f"checksum mismatch {f}")
        shutil.copy2(p, dst/f); json.loads((dst/f).read_text(encoding="utf-8"))
        if sha(dst/f)!=m["sha256"]: raise ValueError(f"post-copy mismatch {f}")
    L=lambda f:json.loads((dst/f).read_text(encoding="utf-8"))
    reg=L("exhibition_identity_registry.json")["exhibitions"]; IdentityRegistry(reg)
    man_=L("manual_exhibitions.json")["exhibitions"]; arc=L("archive.json")["exhibitions"]; mm=L("museums_master.json")["museums"]; det=L("exhibition_details.json")
    k=lambda r:(r.get("museum"),r.get("title_zh")); keys={k(x) for x in man_}|{k(x) for x in arc}
    unmatched=[r["exhibition_id"] for r in reg if k(r) not in keys]
    ids={m.get("id") for m in mm}; badm=[r["museum"] for r in reg if r["museum"] not in ids]
    if unmatched or badm: raise ValueError(f"association failure {len(unmatched)} {len(badm)}")
    return {"registry":len(reg),"manual":len(man_),"archive":len(arc),"museums":len(mm),"details":len(det),"registry_assoc_ok":True}
print("RESTORE OK:", restore_verify(bk, rs, man))
# live untouched check
for f in FILES: assert sha(CLONE/f)==man["files"][f]["sha256"]
print("clone working-tree files identical to backup: True")
# missing
(bk/"archive.json").rename(work/"archive.json.moved")
try: restore_verify(bk, work/"r2", man); print("MISSING: NOT REJECTED (FAIL)")
except Exception as e: print("MISSING rejected:",type(e).__name__,e)
(work/"archive.json.moved").rename(bk/"archive.json")
# corrupt via existing tool
subprocess.check_call([sys.executable,str(CLONE/"scripts/corrupt_backup_byte.py"),str(bk/"manual_exhibitions.json")])
try: restore_verify(bk, work/"r3", man); print("CORRUPT: NOT REJECTED (FAIL)")
except Exception as e: print("CORRUPT rejected:",type(e).__name__,e)
# restore good bytes again
(bk/"manual_exhibitions.json").write_bytes(subprocess.check_output(["git","-C",str(CLONE),"show",f"{sha_}:manual_exhibitions.json"]))
print("re-restore OK:", restore_verify(bk, rs, man))
# stale registry guard: snapshot with an issued ID removed must be refused
reg=json.loads((rs/"exhibition_identity_registry.json").read_text(encoding="utf-8"))["exhibitions"]
snap=work/"snap.json"; save_snapshot(snap, reg, initialize=True)
try: save_snapshot(snap, reg[:-1]); print("STALE: NOT REJECTED (FAIL)")
except Exception as e: print("STALE registry (issued ID dropped) rejected:",type(e).__name__,e)
save_snapshot(snap, reg); print("full registry re-save OK")
shutil.rmtree(work); print("temp dir removed")
```

## Appendix B: backup and verify tool (documentation only, not a supported tool)

```python
"""make:   py backup_tool.py make <clone> <sha> <backup_dir>
   verify: py backup_tool.py verify <backup_dir> <manifest.json> [<current_registry.json>]"""
import hashlib, json, subprocess, sys, tarfile, uuid
from pathlib import Path
DATA = ["exhibition_identity_registry.json","manual_exhibitions.json","archive.json","museums_master.json","exhibition_details.json"]
EXPECT = {"registry":155,"manual":194,"archive":468,"museums":209,"details":222}   # verified at 2e16fcf; update per commit
CODE_TOP = {"museums_master.json","manual_exhibitions.json","archive.json","exhibition_details.json","exhibition_identity_registry.json",
            "artist_activities.json","taishin_award.json","excluded_exhibitions.json","requirements.txt","render.yaml"}
def allowed(p):
    if "/" not in p: return p.endswith(".py") or p in CODE_TOP or p.endswith("_manual.json")
    top = p.split("/")[0]
    return top in ("templates","static","editorial") or (top=="scripts" and p.count("/")==1 and p.endswith(".py"))
sha256 = lambda b: hashlib.sha256(b).hexdigest()
def git(clone, *a): return subprocess.check_output(["git","-C",str(clone),*a])   # bytes, no shell, no re-encoding
def counts(read):
    j = lambda f: json.loads(read(f).decode("utf-8"))
    return {"registry":len(j(DATA[0])["exhibitions"]),"manual":len(j(DATA[1])["exhibitions"]),"archive":len(j(DATA[2])["exhibitions"]),
            "museums":len(j(DATA[3])["museums"]),"details":len(j(DATA[4]))}
def make(clone, sha, out):
    out = Path(out).resolve(); out.mkdir(parents=True, exist_ok=False)
    sha = git(clone,"rev-parse","--verify",sha+"^{commit}").decode().strip()
    files = {}
    for f in DATA:
        b = git(clone,"show",f"{sha}:{f}"); (out/f).write_bytes(b); files[f] = {"sha256":sha256(b),"bytes":len(b)}
    names = sorted(x for x in git(clone,"ls-tree","-r","-z","--name-only",sha).decode("utf-8").split("\0") if x and allowed(x))
    tarp = out/f"code-{sha[:7]}.tar"
    subprocess.run(["git","-C",str(clone),"archive","--format=tar","--output="+str(tarp),sha,"--",*names],check=True)
    code = {n:sha256(git(clone,"show",f"{sha}:{n}")) for n in names}
    man = {"commit":sha,"data_files":files,"counts":counts(lambda f:(out/f).read_bytes()),
           "code_tar":{"name":tarp.name,"sha256":sha256(tarp.read_bytes())},"code_files":code}
    assert man["counts"]==EXPECT, ("counts differ from EXPECT", man["counts"])
    (out.parent/f"MANIFEST-{sha[:7]}.json").write_text(json.dumps(man,indent=1),encoding="utf-8")
    print("made", out, len(code), "code files")
def verify(bk, manp, cur=None):
    bk = Path(bk); man = json.loads(Path(manp).read_text(encoding="utf-8")); err = []
    if set(man["data_files"]) != set(DATA): err.append("manifest data set != required set")
    present = {p.name for p in bk.iterdir()}
    want = set(man["data_files"]) | {man["code_tar"]["name"]}
    err += [f"missing {n}" for n in sorted(want-present)] + [f"extra {n}" for n in sorted(present-want)]
    if err: raise ValueError("; ".join(err))
    for f,m in man["data_files"].items():
        b = (bk/f).read_bytes()
        if sha256(b)!=m["sha256"] or len(b)!=m["bytes"]: err.append(f"checksum {f}")
    if err: raise ValueError("; ".join(err))
    c = counts(lambda f:(bk/f).read_bytes())
    if c!=man["counts"] or c!=EXPECT: err.append(f"counts {c}")
    tp = bk/man["code_tar"]["name"]
    if sha256(tp.read_bytes())!=man["code_tar"]["sha256"]: err.append("code tar checksum")
    else:
        with tarfile.open(tp) as t:
            mem = {m.name:sha256(t.extractfile(m).read()) for m in t.getmembers() if m.isfile()}
        if set(mem)!=set(man["code_files"]): err.append(f"code set differs: missing {sorted(set(man['code_files'])-set(mem))[:5]} extra {sorted(set(mem)-set(man['code_files']))[:5]}")
        elif mem!=man["code_files"]: err.append("code file checksum")
        for need in ("app.py","editorial/001.txt","editorial/001-second.txt","requirements.txt"):
            if need not in mem: err.append(f"required code file absent {need}")
    if err: raise ValueError("; ".join(err))
    reg = json.loads((bk/DATA[0]).read_bytes())["exhibitions"]
    ids = [r["exhibition_id"] for r in reg]
    assert len(set(ids))==len(ids) and all(uuid.UUID(i).version==4 for i in ids)
    if cur:   # authoritative CURRENT registry: every issued ID must exist with the same pair
        now = {r["exhibition_id"]:(r["museum"],r["title_zh"]) for r in json.loads(Path(cur).read_bytes())["exhibitions"]}
        got = {r["exhibition_id"]:(r["museum"],r["title_zh"]) for r in reg}
        lost = sorted(set(now)-set(got)); moved = sorted(i for i in now if i in got and now[i]!=got[i])
        if lost or moved: raise ValueError(f"vs current: {len(lost)} issued IDs missing, {len(moved)} changed")
    return c
if __name__=="__main__":
    a = sys.argv
    if a[1]=="make": make(a[2],a[3],a[4])
    else: print("VERIFY OK", verify(a[2],a[3],a[4] if len(a)>4 else None))
```

## Appendix C: offline smoke test script (documentation only)

```python
# usage: py -I smoke.py <code-tar> <NEW empty folder>   (exits non-zero on any unexpected status)
import sys, tarfile, os
from pathlib import Path
tar, dst = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
dst.mkdir(parents=True, exist_ok=False)
with tarfile.open(tar) as t:
    t.extractall(dst, filter="data")        # filter="data" rejects absolute paths / path escapes
os.chdir(dst); sys.path.insert(0, str(dst))
os.environ.pop("DATABASE_URL", None)
import app as A
c = A.app.test_client()
EXPECT = {"/health":200,"/":200,"/?lang=zh":200,"/archive":200,"/essays":200,"/essays/001":200,
 "/essays/001/second":200,"/essays/001/exhibition":302,"/privacy":200,"/robots.txt":200,"/sitemap.xml":200,
 "/discover":200,"/featured":200,"/artists":200,"/search?q=art":200,"/venue/tfam":200,
 "/exhibition/tfam/0":200,"/nearby/tfam":200,"/static/manifest.json":200,"/static/sw.js":200,
 "/static/og-image.png":200,"/static/fonts/NotoSansTC-Regular.otf":200,"/nope-404":404}
bad = 0
for p, want in EXPECT.items():
    r = c.get(p); ok = r.status_code == want and len(r.data) > 0
    bad += not ok; print("OK  " if ok else "FAIL", r.status_code, len(r.data), p)
sys.exit(1 if bad else 0)
```
