# Exhibition identity: independent backup and restore runbook (DRAFT, proposal only)

Status: documentation only. Nothing in this file has been executed against a real
backup location. No production restore, deploy, merge or credential is involved.
This addresses Sequence item 1 of `docs/exhibition-identity-cutover-gates.md`
("retain independent backup, verify restore"). It does not waive or satisfy that
gate by itself: the gate is satisfied only after the owner performs the steps below
for real and a restore from that real copy is verified.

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

Folder layout (names are examples):

```
exhibition-backup-YYYYMMDD-<first 7 of commit>/
  MANIFEST.json            commit SHA, per-file sha256 and byte size, creation date
  exhibition_identity_registry.json
  manual_exhibitions.json
  archive.json
  museums_master.json
  exhibition_details.json
  (optional) repo-<commit>.bundle     output of: git bundle create ... <commit>
```

Why the optional `git bundle`: it preserves the whole code AND history of that commit
(including the scripts needed to validate the data) in one file, usable offline.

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

1. Pick the commit to protect, normally the current `main` head. Write down its SHA:
   `git ls-remote https://github.com/taiwan-chodofu/taiwan-art-now.git refs/heads/main`
2. Make a fresh clone elsewhere and check out exactly that SHA:
   `git clone https://github.com/taiwan-chodofu/taiwan-art-now.git snap-src`
   `cd snap-src` then `git checkout <SHA>`
3. Create the backup folder (section 2). For each of the five files write the committed
   bytes: `git show <SHA>:<file> > <backup folder>/<file>` (do not copy from a working tree
   that has local edits).
4. Create `MANIFEST.json` with the commit SHA and, for each file, `sha256` and byte
   size (`sha256sum <file>` on Git Bash/WSL, or `Get-FileHash -Algorithm SHA256 <file>`).
5. Optional: `git bundle create <backup folder>/repo-<SHA7>.bundle <SHA>` and add it to
   the manifest.
6. Copy the folder to storage that is NOT the project folder and NOT the same GitHub
   repository (for example a separate disk or an owner-controlled device). Optionally
   make the second copy (section 3). Keep MANIFEST.json also in a different location
   from the data (the existing tooling expects the manifest stored independently).
7. Verify the copy: recompute sha256 of each stored file and compare with MANIFEST.json.
   Any mismatch or missing file means the backup is not valid; redo it.
8. Restore drill, only into a NEW empty folder (never the live project): copy files
   from the backup, re-check sha256, then run the validation in section 6. Record the
   date and result. Repeat after any change of the protected commit.

Estimated storage: about 2.95 MB for the five files uncompressed (measured), roughly
3 MB per snapshot; JSON compresses well but the compressed size was not measured. The
optional git bundle size was not measured (a full-history bundle is larger than the
data files; the exact figure is unknown). Keeping, say, 12 snapshots is therefore
about 36 MB without bundles.

## 5. Hard rules for any real restore

- Never overwrite live data. Restore into a new directory, compare, and have the owner
  review a diff before any file is placed anywhere live.
- Never restore a stale registry over already-issued IDs. Issued IDs are public URLs.
  A restore that drops or changes any `exhibition_id` present in the live registry must
  be refused; `scripts/exhibition_identity_snapshot.py::save_snapshot` already raises
  "Snapshot must preserve existing identities" for this case.
- Restore the five files together from one manifest, never mixing files of different
  commits (registry vs manual/archive association is by `(museum, title_zh)`).
- Do not restore user maps (want/seen) over newer writes (cutover gates, Rollback).
- A restore is a data rollback and needs its own reviewed procedure per the gates doc.

## 6. Validation after restoring into a scratch folder

1. sha256 of every file equals MANIFEST.json (reject on missing or mismatch).
2. Every file parses as JSON.
3. `IdentityRegistry(registry["exhibitions"])` constructs (UUIDv4, no duplicates).
4. Record counts equal the manifest-time counts (155 / 194 / 468 / 209 / 222 at 2e16fcf).
5. Every registry record's `(museum, title_zh)` is found in manual or archive; every
   registry `museum` is in `museums_master`.
6. No registry ID of the live registry is missing from the restored one.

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
  script in the repository; the drill driver in Appendix A was written for this
  rehearsal and is documentation, not a supported tool. Adding a script is a code
  change and is out of scope here.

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
