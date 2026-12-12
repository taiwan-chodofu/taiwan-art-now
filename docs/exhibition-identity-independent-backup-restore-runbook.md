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

Revision 2 (follow-up after review): (1) expected counts are no longer hardcoded in the
tool; they come from an independently reviewed record keyed by full commit SHA (section
6A, Appendix B); (2) association/ambiguity measurement, restored-only ID reporting and
slugs/link comparison are now implemented in the tool, and what is still NOT implemented is
listed explicitly (section 6C); (3) manifest, tar and data copies are cross-checked against
each other and the allowlist counts were re-checked in a clone; (4) every owner command now
runs from one stated working folder; (5) the offline smoke test REQUIRES network denial at
two layers and counts attempts; only the in-process layer exists in the script and has ever
been exercised, the OS-level layer has never been run (section 9). Honest finding: at the
measured commit the app itself attempts outbound requests on first page build (4 hosts
reported on 2026-12-12; 3 hosts measured on 2026-12-13, section 9), so a strictly clean
offline pass is NOT achieved by the unmodified app.

Revision 3 (review corrections, 2026-12-13): `verify` now counts restored-only IDs as a
hand-review item (exit 3, as the exit-code convention already said), validates the CURRENT
registry (unique UUIDv4, fail closed) before building an id->row dict, and the historical
statements about network isolation and about what was run at 1c82a88 are reconciled to what
was actually measured (sections 6A-bis, 6B, 6C, 9, 10).

## 1. What is being protected (current figures measured at main 1c82a88)

SHA-specific figures. Every number in this runbook belongs to ONE commit and is only valid
for that commit. Commands in sections 4 and 6 are written with `<SHA>` placeholders, never a
fixed commit; a snapshot, a reviewed record and a manifest are each tied to one full 40-hex
SHA, and nothing carries over to another commit automatically.

Commits referred to (full SHAs):

| Role | Commit |
|---|---|
| Historical snapshot (first measurement, drill, code tar size) | `2e16fcf435947cd6dea976615bcf3802e2f2031d` |
| Historical snapshot ("Auto-archive expired exhibitions") | `ec64b6703f8ffa45b51cc49fde366bbc05899f79` |
| Latest main when this section was updated (2026-12-12) | `1c82a881a7fd5c7ecd23a430206d7f0f9e015c41` |

Historical: between 2e16fcf and ec64b67 only `validation_log.txt` changed (a file outside
the backup set); all five data files and the 198 allowlisted code files were byte-identical,
so the figures measured at 2e16fcf equal those at ec64b67. That statement is about those two
commits only. `main` has since moved to 1c82a88, which adds one exhibition (a `kmfa` row) and
therefore changes `manual_exhibitions.json` and `exhibition_details.json` (one new manual row
and one new details key); registry, archive and museums are byte-identical to ec64b67 and the
allowlisted code file count is still 198. All figures below were re-measured at 1c82a88 with
the Appendix B `count` command and `git cat-file -s`. Where a figure still carries a different
SHA in the text, it is a historical measurement and is labelled as such.

Five public, git-tracked files at the repository root (counts and sizes at 1c82a88):

| File | Bytes | Shape | Writers / readers (code) |
|---|---|---|---|
| `exhibition_identity_registry.json` | 416,646 | `{schema_version:1, exhibitions:[155]}`, each with UUIDv4 `exhibition_id` + `slugs` | Writer `sync_exhibition_identity_registry.py` is RETIRED (`WRITER_RETIRED = True`); `scripts/exhibition_identity_lifecycle.py`, `scripts/exhibition_identity_snapshot.py` (`save_snapshot`), `scripts/exhibition_identity.py` (`IdentityRegistry` validation) |
| `manual_exhibitions.json` | 487,172 | `{generated, exhibitions:[195]}` | `archive_expired.py` (read+write), `scraper.py` (read), `app.py`, `detect_new_exhibitions.py`, `send_weekly_digest.py`, `check_duplicates.py`, `check_shared_links.py`, identity dry-run scripts |
| `archive.json` | 1,295,954 | `{exhibitions:[468]}` | `archive_expired.py` (read+write), `app.py`, `scraper.py`, `check_duplicates.py`, identity eligibility/lifecycle scripts |
| `museums_master.json` | 190,755 | `{regions, categories, museums:[209]}` | `app.py`, `scraper.py`, `detect_new_exhibitions.py`, `validate_data.py`, `verify_official.py`, `send_weekly_digest.py` |
| `exhibition_details.json` | 567,446 | dict keyed by exhibition link URL (223 keys) | `scraper.py` (read+write), `app.py`, `check_shared_links.py` |

Total about 2.96 MB (2,957,973 bytes) uncompressed at 1c82a88 (416,646 + 487,172 + 1,295,954 +
190,755 + 567,446; the earlier total at 2e16fcf and ec64b67 was 2,952,261 bytes).

### What must stay consistent between them (measured at 1c82a88 unless a SHA is named)

- Registry IDs are unique valid UUIDv4 (enforced by `IdentityRegistry`).
- The registry is associated with `manual_exhibitions.json` / `archive.json` NOT by
  an `exhibition_id` field (0 of 195 manual and 0 of 468 archive rows carry one at
  1c82a88) but by the pair `(museum, title_zh)`: 155 of 155 registry records
  match a manual or archive row on that pair. A backup must therefore capture
  registry, manual and archive from the SAME commit, or those matches can break.
- Pair ambiguity (measured at 1c82a88; the same values were measured at 2e16fcf and ec64b67
  except that manual had 194 rows then; a pair is `(museum, title_zh)`):
  registry 155 records / 155 distinct pairs (0 duplicates); manual 195 rows / 195
  distinct pairs (0 duplicates); archive 468 rows / 467 distinct pairs (1 duplicated
  pair: `99dac` + 維度游移Ⅱ-張可昱創作個展 (note the Roman numeral Ⅱ, U+2161, and 昱, U+6631; an earlier
draft of this runbook mis-typed the title), two rows with the same link and different
  dates/English title; that pair is NOT in the registry). Registry pairs found in
  manual: 132; in archive: 24; in neither: 0; in BOTH manual and archive: 1
  (`soulangh` + 沿線定位, so 132 + 24 - 1 = 155). So 1 of 155 registry records matches
  more than one non-registry row. 507 of the 663 manual+archive rows (195 + 468) have no
  registry record at all (at ec64b67 and 2e16fcf: 506 of 662) (not an error claim; only 155 records exist). One archive
  row (`museum` = `alien`) has an empty `title_zh`, so it cannot form a usable pair.
  Existence of a matching pair is NOT proof of identity: two different exhibitions can
  share museum and title, the same exhibition can be retitled, and the pair match was
  only checked for presence, never for same dates/link/artists. Treat the pair check as a
  consistency smoke signal, never as proof that a restored row is "the" exhibition that
  an issued ID refers to; the authoritative statement is the issued ID list (section 6B).
- Every registry `museum` exists as an `id` in `museums_master.json` (155 of 155).
  (Observation, not a defect claim: 2 archive museum values are not in the master.)
- `exhibition_details.json` is keyed by link; 165 of 195 manual links have no entry
  at 1c82a88 (165 of 194 at ec64b67; the new kmfa row has a details entry), so a missing key there is normal and not a corruption signal.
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
MANIFEST-<7>.json                     stored OUTSIDE the folder (see section 4, step 7)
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
total; 198 selected; the count is also 198 at ec64b67 and at 1c82a88, measured by the tool's
`count` command; the per-rule breakdown below was derived at 2e16fcf and not re-derived at
1c82a88):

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
stores in the manifest. Re-checked in a clone by applying the tool's own `allowed()` rule to
`git ls-tree -r` of 2e16fcf (466 tracked files): 43 root `*.py`, 37 `scripts/*.py`, 21
`*_manual.json`, 20 `templates/`, 65 `static/`, 2 `editorial/`, and 10 other root files (the 8
data JSON in the table plus `requirements.txt` and `render.yaml`) = 198; ec64b67 also gives
198. The tool additionally refuses to run if the count differs from the reviewed record
(section 6A); re-run it rather than trusting this table.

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

All commands run from ONE working folder, called WORK below (for example
`C:\exhibition-backup-work`, outside the live project folder). Create it, `cd` into it, and
do not change directory during steps 1 to 7 (the Python commands use `-I` and relative
names that exist in WORK). Python 3 (`py` on Windows) is required. Nothing needs a login.
The commands below were run in exactly this layout (WORK containing `snap-src`,
`backup_tool.py`, `smoke.py`, `expected-counts.json`) against a local clone.

1. Pick the commit to protect, normally the current `main` head, and write down its full
   40-character SHA: `git ls-remote https://github.com/taiwan-chodofu/taiwan-art-now.git refs/heads/main`
2. From WORK, clone and check out exactly that SHA (no `cd` needed):
   `git clone https://github.com/taiwan-chodofu/taiwan-art-now.git snap-src`
   `git -C snap-src checkout <SHA>`
3. Save Appendix B as `WORK\backup_tool.py` and Appendix C as `WORK\smoke.py` (never inside
   `snap-src`; do not run Python from inside a downloaded repo).
4. Get the independently reviewed expected-counts record for that SHA (section 6A). If the
   SHA is not in `expected-counts.json` yet, the tool refuses to run (fail closed). To add
   it: run `py -I backup_tool.py count snap-src <SHA>`, which only PRINTS a candidate; a
   second person (or the owner on a second occasion, from a source other than this tool,
   for example the numbers in the reviewed PR or a separate spreadsheet count) compares it
   and only then pastes the entry into `expected-counts.json`.
5. Make the backup (data + REQUIRED code tar + manifest), all from WORK:
   `py -I backup_tool.py make snap-src <SHA> exhibition-backup-YYYYMMDD-<SHA7> expected-counts.json`
   The manifest `MANIFEST-<SHA7>.json` is written next to (not inside) that folder, in WORK.
   The tool refuses to write anything if counts, association/ambiguity numbers or the code
   file count differ from the reviewed record.
6. Verify at once, still from WORK:
   `py -I backup_tool.py verify exhibition-backup-YYYYMMDD-<SHA7> MANIFEST-<SHA7>.json expected-counts.json`
   It must print `VERIFY OK` and exit 0. Any missing file, extra file, checksum, count,
   association or code-file difference is a failure (exit 1): redo the backup. Do not use
   PowerShell `>` or `Out-File` for any of this.
7. Copy the folder to storage that is NOT the project folder and NOT the same GitHub
   repository (separate disk or an owner-controlled device); optionally a second copy
   (section 3). Keep the MANIFEST and `expected-counts.json` in a different place from the
   data (the manifest alone is not the review record).
8. Authoritative current registry: also save the current issued-ID list (the registry of
   the live head, or the owner's own record of issued IDs) as `current-registry.json` in
   WORK. Without it a restore can only be checked for self-consistency (section 6A), not
   for being the current one (section 6B).
9. Restore drill, only into new empty folders (never the live project), from WORK:
   `py -I backup_tool.py verify <copy of the backup folder> MANIFEST-<SHA7>.json expected-counts.json current-registry.json`
   (exit 3 means data OK but slugs/link differences or restored-only IDs need hand review, section 6B), then
   `py -I smoke.py <copy>\code-<SHA7>.tar WORK\smoke-out` (Appendix C, section 9). Record
   date, SHA, results. Repeat after any change of the protected commit.

Estimated storage: the data files total 2,957,973 bytes at 1c82a88 (2,952,261 at 2e16fcf);
the measured code tar at 2e16fcf is 16,465,920 bytes (not re-measured at 1c82a88) (about 16 MB: fonts and images dominate), so about 19 MB per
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
   UUIDv4 `exhibition_id` values (`IdentityRegistry` in the repo does the same check). The
   same check is applied to `current-registry.json` before it is compared (section 6B).
5. Counts equal EXACTLY the reviewed record for that commit (below), the manifest, and
   the recount of the restored files (three-way equality; no tolerance).
6. Association/ambiguity numbers (section 1: duplicate pairs, registry pairs found in
   manual/archive/neither/both, rows without a registry record, rows with empty
   `title_zh`, rows already carrying `exhibition_id`, registry museums not in the master,
   manual links without a details entry) equal the reviewed record exactly. The known
   ambiguity (1 archive duplicate pair, 1 registry pair in both manual and archive, 1 row
   without `title_zh`) is PRINTED by `verify` (not fixed). Any difference, in either
   direction, fails.

#### Expected-counts record (independent review, fail closed)

The expected numbers live in a separate file `expected-counts.json`, never in the tool, so
a new snapshot never requires editing code. It maps the FULL 40-hex commit SHA to
`{"counts":{...}, "assoc":{...}, "code_file_count":N}`. Rules: (a) `make` and `verify`
exit 1 if the commit has no entry (fail closed); (b) the entry is compared by exact
equality, never with a tolerance; (c) an entry is added only after review: the tool's
`count` command prints a candidate and a second source confirms it (section 4 step 4);
(d) the file is stored away from the data and the manifest, so one corrupted or swapped
location cannot make all three agree.

The table below is ILLUSTRATIVE and keyed by SHA. It is not a standing record that can be
reused: every data commit that is to be backed up needs its OWN independently reviewed entry
in `expected-counts.json`, and an entry for one SHA says nothing about any other SHA (a
single changed exhibition changes the counts, as 1c82a88 versus ec64b67 shows).

Status of each row:

- 2e16fcf and ec64b67: measured by recounting from git blobs in a clone; the numbers also
  match counts re-read from the JSON files with a separate script, but that cross-check was
  done by one person (see section 10), which is weaker than the review rule above.
- 1c82a88 is a CANDIDATE with single-source provenance: tool output (`count`) plus one
  reviewer's cross-check. It is NOT an independently reviewed record and must not be pasted
  into a real `expected-counts.json` as if it were. In addition, another party independently
  parsed the 1c82a88 files for the five counts only (registry, manual, archive, museums,
  details); that party did NOT check the association metrics and did NOT check the code
  allowlist, so those parts of the 1c82a88 candidate have no second source at all.

Remaining independent-verification requirements before a 1c82a88 entry (or any entry) may be
treated as reviewed: (1) a second person or a second occasion re-derives the five counts
from a source other than this tool; (2) the association metrics (duplicate pairs, registry
pairs in manual/archive/neither/both, rows without registry, empty `title_zh`, rows carrying
`exhibition_id`, registry museums not in master, manual links without details) are
independently recomputed, not only copied from tool output; (3) the 198-file code allowlist
count is independently checked against `git ls-tree` with the allowlist rules read from the
runbook, not from the tool's own `allowed()`; (4) the reviewer confirms the full 40-hex SHA is
the one that is actually backed up; (5) the reviewed entry is stored away from the data and
the manifest (rule (d) above).

| Commit SHA | registry | manual | archive | museums | details | code files | assoc (see section 1) |
|---|---|---|---|---|---|---|---|
| `2e16fcf435947cd6dea976615bcf3802e2f2031d` | 155 | 194 | 468 | 209 | 222 | 198 | dup pairs 0/0/1; reg in manual 132, archive 24, neither 0, both 1; 506 rows w/o registry; 1 empty title; 0 rows with ID; 0 museums missing; 165 manual links w/o details |
| `ec64b6703f8ffa45b51cc49fde366bbc05899f79` | 155 | 194 | 468 | 209 | 222 | 198 | identical to the row above |
| `1c82a881a7fd5c7ecd23a430206d7f0f9e015c41` (CANDIDATE, not reviewed) | 155 | 195 | 468 | 209 | 223 | 198 | dup pairs 0/0/1; reg in manual 132, archive 24, neither 0, both 1; 507 rows w/o registry (of 663); 1 empty title; 0 rows with ID; 0 museums missing; 165 of 195 manual links w/o details |

For any later commit the owner adds a new entry on purpose, with review, before the
snapshot; it is never edited at restore time.

#### 6A-bis. Cross-checks between manifest, data copy and code tar (implemented)

The manifest stores sha256 of each data file, the tar sha256 and the sha256 of every code
file. `verify` also requires that the tar's copy of each of the five data files equals the
standalone data copy byte for byte, that the tar member list equals the manifest list
exactly, and that the number of code files equals the reviewed record (198).

What a pinned SHA plus hashes do and do not prove (no signing involved). Counts alone
(155/195/468/209/223 and 198 code files) cannot prove that a snapshot is the intended
commit: many different file sets have the same counts. The manifest therefore also pins the
full 40-hex commit SHA, the sha256 of each data file and of each of the 198 code files, and the
sha256 of the tar. Anyone with the public repository can recompute the file list and every
hash from git objects (`git ls-tree -r`, `git cat-file blob`) without trusting the tool, and
git's own content addressing ties those blobs to the SHA. Done on 2026-12-13 with an
independent re-implementation of the allowlist (separate regular expressions, not the
tool's `allowed()`) at 2e16fcf, ec64b67 and 1c82a88: 466 tracked files each, 198 selected
each, all mode 100644 blobs; name list and per-file sha256 identical to what `make` stores
in the manifest (and identical to the manifests from the earlier scratch runs). Between
2e16fcf and ec64b67 no allowlisted file differs; between ec64b67 and 1c82a88 exactly two
differ (`manual_exhibitions.json`, `exhibition_details.json`). The tar produced by `make`
had the same sha256 (`943fafcb...`) in two separate runs at 1c82a88, so the tar bytes are
reproducible on that machine with that git; this is not promised across git versions, so the
tar hash is an integrity check of the stored file, not a way to rebuild it. What none of this
proves: who produced the backup (a deliberate substitution with a matching manifest is
possible; sha256 is not a signature, section 2), that the SHA is the commit the owner
means (that is the owner's decision, checked against the current registry in 6B), or that
the files were never altered between commit and copy by someone who also rewrote the
manifest. Recording the SHA and the tar sha256 somewhere separate from the backup folder
(for example the owner's own notes) lets a later reader detect accidental or unannounced
changes without adding any signing or infrastructure.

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
- IDs present only in the restored registry are not an automatic failure but must be
  listed for the owner, and the restore is not cleared until the owner reviews them (they
  may be an older state having extra rows, or a different lineage).
- `current-registry.json` itself must have unique UUIDv4 `exhibition_id` values; it is
  validated before it is turned into an id->row dict (a dict would silently collapse
  duplicate ids and could hide a difference).

Appendix B `verify ... current-registry.json` implements all three: it fails (exit 1) on
lost IDs or changed `(museum, title_zh)`, and on a duplicate, missing or non-UUIDv4
`exhibition_id` in the current list; it lists IDs present only in the restored registry (count
plus the first 20); and it compares `slugs` and `link` per shared ID. If there is any
restored-only ID or any slugs/link difference it prints them and exits 3 (`VERIFY OK (data)
BUT REVIEW REQUIRED`): the restore is NOT cleared until the owner reviews each item by hand.
Tested against synthetic variants of the registry in a clone: an extra issued ID (exit 1,
`1 issued IDs missing`), a changed title (exit 1, `1 changed pair`), a changed `slugs`
(exit 3, 1 ID listed), and the identical list (exit 0, 0 and 0). A current list with one
ID fewer (1 restored-only ID) printed the ID but exited 0 in the earlier version of the tool,
contradicting the rule above; this was corrected in revision 3 and now exits 3. Revision 3
synthetic negative tests (run 2026-12-13 against the real 1c82a88 and ec64b67 backups made
in scratch, current list derived from the real registry): one ID removed from the current
list = exit 3 (before the fix: exit 0); a current list with a duplicated row = exit 1
`current registry: 1 duplicate exhibition_id value(s)`; the same duplicate placed so that a
dict would have kept the unchanged row and hidden a slugs/link difference = exit 1 (before
the fix: exit 0, difference hidden); a non-UUID id = exit 1; a row without `exhibition_id` =
exit 1 with a clear message; identical list = exit 0. At the time of writing, the public
`sitemap.xml` of 2e16fcf contains 0 UUID-style exhibition URLs (1,108 `<loc>` entries, none
with an ID), so there is no public issued-ID list to compare against there; the owner's own
record is the source.

### 6C. Implemented versus NOT implemented

| Item | Status |
|---|---|
| Exact file set, sha256, byte size, tar member set, tar data copy equals data copy | Implemented (`verify`) |
| Expected counts from independently reviewed record keyed by SHA, fail closed | Implemented |
| Pair association/ambiguity numbers (section 1) compared exactly to the reviewed record | Implemented; known ambiguous pairs are printed, not auto-resolved |
| Restored-only ID reporting | Implemented as a hand-review gate (exit 3; needs `current-registry.json`) |
| `current-registry.json` validity (unique UUIDv4 ids, fail closed before comparison) | Implemented (revision 3) |
| `slugs` / `link` comparison per shared ID | Implemented as a hand-review gate (exit 3); NOT an automatic pass/fail, and it says nothing about WHY they differ |
| Slug review beyond equality (collision across registry rows, slug format, slug vs link validity) | NOT implemented; owner or reviewer must do it by hand; `scripts/exhibition_identity.py` `IdentityRegistry` is not invoked by the tool, only the UUIDv4/uniqueness rule is re-implemented |
| Proof that a pair match means "same exhibition" (dates, artists, link per matched row) | NOT implemented; pair match is presence only |
| Offline package installation / Python 3.11 | NOT implemented, not tested |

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
  code); Appendix B supersedes it for manifest handling. Appendix A is kept only as a record of the
  2026-12-12 synthetic drill (section 8); do not use it for a real backup.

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

Network denial (required, two layers; the smoke test must not be run on a connected machine
without both):

1. OS layer (owner action, outside Python): before the run, disconnect the machine from
   all networks (turn off Wi-Fi and unplug Ethernet, or enable airplane mode), or
   put an outbound block-all firewall rule on the Python executable for the duration of the
   run and remove it afterwards. Prove it before starting by running
   `py -I -c "import socket; socket.create_connection(('1.1.1.1', 53), 3)"` from WORK: it must
   fail (timeout or "network unreachable"); if it connects, STOP and fix the isolation.
   This runbook does not perform or require this step in the drill below; it is an owner
   step and was not executed here (this task's environment has no such isolation).
2. In-process layer (implemented in Appendix C): before importing the app, `smoke.py` replaces
   `socket.socket.connect`, `connect_ex`, `socket.create_connection`, `getaddrinfo` and
   `gethostbyname` with a function that records the host and raises `OSError`. It self-tests the
   guard first (an attempt to a reserved TEST-NET address must be blocked and counted, no
   packet is sent), clears that count, runs all requests, and prints
   `outbound connection attempts (all blocked): N [hosts]`. This layer only sees Python
   sockets in the test process; a subprocess or native extension would bypass it, which is why
   layer 1 is also required.

Exit codes: 0 = statuses as expected AND zero attempts (a full pass); 1 = a status differs;
2 = statuses are as expected but the app TRIED to reach the network (every attempt was
blocked, hosts printed). Only 0 proves the code snapshot serves offline without trying
the network. Nothing weakens this: exit 2 is reported as "not clean", not as a pass.

Run (Flask test client, no listening socket, no network exposure), from WORK:
`py -I smoke.py <code-<7>.tar> <NEW empty folder>` (Appendix C).

What was actually measured (do not read more into it). Only the in-process layer (layer 2
above) has ever been exercised; the OS-level layer (layer 1) has never been run by anyone, and
the runs below were made on connected machines, which departs from the rule above
and is why a packet sent outside Python's sockets would not have been seen. 2026-12-12
(earlier agent report, CC2GPT-0010 and the previous revision of this runbook): at ec64b67 all
23 statuses as expected, exit code 2, 4 blocked attempts (`artemperor.tw`,
`taipei.yuanru.gallery`, `www.instagram.com`, `www.moca.taipei`); the same report states
the same result at 1c82a88 (23 statuses, exit 2, 4 hosts). For 1c82a88 that is REPORTED, not
independently confirmed from a retained log: the scratch folders of that run were found
(backup folder with `code-1c82a88.tar`, manifest, a smoke output folder with `cache.json` and
`validation_log.txt`) but no run log. 2026-12-13 (re-run by this review with the unchanged
Appendix C text, extracting the tar from backups made by the patched Appendix B in scratch, in-process
guard only): at BOTH ec64b67 and 1c82a88 all 23 statuses as expected and exit code 2 with 3
blocked attempts (`artemperor.tw`, `taipei.yuanru.gallery`, `www.instagram.com`). The 4th host
(`www.moca.taipei`) is no longer attempted. Probable cause, not verified by a test: an
exhibition at `moca` with `dates` ending 2026.12.13 is dropped as expired on 2026-12-13, so
its detail page is no longer fetched; this makes the attempt count date-dependent. Cause of
the attempts themselves (from log lines `Detail extraction failed for <url>` in
`scraper.py`): on the first request the app builds its exhibition cache and fetches detail
pages for exhibitions that have no entry in `exhibition_details.json`; the failure is caught
and the page is still served. So this runbook's claim is limited to: the snapshot serves the
pages with network blocked, but the unmodified app is NOT network-silent. Making it silent
needs an app change (for example a prebuilt `cache.json` or an offline switch), which is out
of scope for a docs change. The "Validation found 4 issues" line is unrelated:
`validation_log.txt` shows `[SHARED LINK]` data warnings.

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

Byte sizes depend on the data date and on the commit (date-dependent; the table is from
2e16fcf; at ec64b67 on 2026-12-12 `/` was 741,213, `/sitemap.xml` 148,647, `/discover`
308,333, `/artists` 136,920, `/search?q=art` 37,790; at 1c82a88 and ec64b67 on 2026-12-13 `/`
718,968, `/archive` 179,966, `/sitemap.xml` 144,789, `/discover` 296,568, `/artists`
133,730, `/search?q=art` 36,751, `/essays/001/exhibition` 255, `/nearby/tfam` 24,878; the other
rows equal the table), so compare status codes strictly and sizes only roughly (same order of magnitude, not 0). A 500 on
`/essays/001` means `editorial/` is missing; a 500 or import error on `/` means code or
data is missing; any 404 on a path that is 200 above is a failure. This test does not
prove push, Messenger, subscriber, or database features work, and it was not run against
a real owner backup, and it was not run with the OS-level isolation.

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

Follow-up revision 2 (2026-12-12, scratch folders under `.claude/workspace`, local clone of
the branch, only git used; no other network): counts and pair numbers re-measured at 2e16fcf
and ec64b67 (identical); allowlist re-applied to `git ls-tree` (198 at both); `make`/`verify`
run from one working folder exactly as in section 4 with `expected-counts.json`; negative
tests each rejected with exit 1: SHA missing from the record, a count altered in the record
(for `verify` and for `make`, which wrote nothing), extra file, missing file, one flipped
byte, manifest with a falsified association number; registry-versus-current variants as in
section 6B; smoke test as in section 9 (exit 2, 4 blocked attempts).

Update of 2026-12-12 for main 1c82a88 (docs only; scratch clone, no network beyond cloning
the public repo; no backup or restore run by the author of that update; an agent report of the same day, CC2GPT-0010, additionally states a `make`+`verify` round trip (exit 0) and a smoke run at 1c82a88, for which scratch artifacts exist but no run log was kept, see the 2026-12-13 re-run below): the Appendix B `count` command was run at
1c82a88 and at ec64b67, and file sizes were read with `git cat-file -s`. Figures at ec64b67
were reproduced exactly as before (194 manual, 506 rows without registry); figures at 1c82a88
are those in section 1 (registry 155, manual 195, archive 468, museums 209, details 223, code
files 198, 507 rows without registry of 663, 165 of 195 manual links without details; sizes
manual 487,172 and details 567,446 bytes, five-file total 2,957,973). Every figure supplied
in the request for this update was re-measured and matched; none differed. The embedded
script text in the appendices was not changed in that update and was not re-tested beyond
running `count` from the extracted Appendix B text (the Appendix B text was changed in revision 3 and
re-tested as stated below).

Review re-run (2026-12-13, scratch folders only under `.claude/workspace/rb-review`, local
clone, no push, no real backup or data write): Appendix B and C were extracted from this
file and run with `py -I`. `make` and `verify` were run at 2e16fcf (`make` only), ec64b67
and 1c82a88 (exit 0 on the clean round trip, with and without a current-registry list equal to
the registry); the tar hash at 1c82a88 and the manifests equal the earlier scratch
manifests; the smoke test was run at ec64b67 and 1c82a88 (section 9). Negative tests: extra
file, missing file, one flipped byte, SHA absent from the record: each exit 1; revision 3 tests
in section 6B. The expected-counts record used for these runs was generated by the tool's own
`count` (single source), so those runs show the code path works and the figures are stable,
not that the record is independently reviewed.

Not verified: a real backup or restore has NOT been performed or passed by anyone (nothing
in this runbook claims otherwise); a real backup location; Python 3.11; offline package
installation; the fcntl-dependent tests under WSL; any restore of private data or database;
the OS-level network isolation of section 9 (never run); the independent second-source
review of `expected-counts.json` (the 2e16fcf and ec64b67 entries were cross-checked by
one person with two scripts; the 1c82a88 entry is only a single-source candidate, see section
6A; its allowlist names and hashes were recomputed independently on 2026-12-13, section
6A-bis, but its association metrics have no independent second source).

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
"""count:  py -I backup_tool.py count <clone> <sha>                      (prints a CANDIDATE record; never writes)
   make:   py -I backup_tool.py make <clone> <sha> <backup_dir> <expected.json>
   verify: py -I backup_tool.py verify <backup_dir> <manifest.json> <expected.json> [<current_registry.json>]
   expected.json = independently reviewed record keyed by full 40-hex commit SHA (see runbook section 6A).
   Exit codes: 0 ok, 1 failure (fail closed), 3 data ok but hand REVIEW REQUIRED (slugs/link differ, or restored-only IDs exist)."""
import hashlib, json, subprocess, sys, tarfile, uuid
from collections import Counter
from pathlib import Path
DATA = ["exhibition_identity_registry.json","manual_exhibitions.json","archive.json","museums_master.json","exhibition_details.json"]
CODE_TOP = {"museums_master.json","manual_exhibitions.json","archive.json","exhibition_details.json","exhibition_identity_registry.json",
            "artist_activities.json","taishin_award.json","excluded_exhibitions.json","requirements.txt","render.yaml"}
def allowed(p):
    if "/" not in p: return p.endswith(".py") or p in CODE_TOP or p.endswith("_manual.json")
    top = p.split("/")[0]
    return top in ("templates","static","editorial") or (top=="scripts" and p.count("/")==1 and p.endswith(".py"))
sha256 = lambda b: hashlib.sha256(b).hexdigest()
def git(clone, *a): return subprocess.check_output(["git","-C",str(clone),*a])   # bytes, no shell, no re-encoding
pair = lambda r: (r.get("museum"), r.get("title_zh"))
def measure(read):
    """Everything the record pins, recomputed from file bytes. Pair = (museum, title_zh); presence only, NOT identity proof."""
    j = lambda f: json.loads(read(f).decode("utf-8"))
    reg, man, arc = j(DATA[0])["exhibitions"], j(DATA[1])["exhibitions"], j(DATA[2])["exhibitions"]
    mm, det = j(DATA[3])["museums"], j(DATA[4])
    dup = lambda rows: sorted(p for p, n in Counter(map(pair, rows)).items() if n > 1)
    rk, mk, ak = {pair(r) for r in reg}, {pair(r) for r in man}, {pair(r) for r in arc}
    ids = {m.get("id") for m in mm}
    counts = {"registry":len(reg),"manual":len(man),"archive":len(arc),"museums":len(mm),"details":len(det)}
    assoc = {"registry_dup_pairs":len(dup(reg)),"manual_dup_pairs":len(dup(man)),"archive_dup_pairs":len(dup(arc)),
             "registry_pair_in_manual":len(rk&mk),"registry_pair_in_archive":len(rk&ak),"registry_pair_in_neither":len(rk-mk-ak),
             "registry_pair_in_both":len(rk&mk&ak),"manual_archive_rows_without_registry":sum(1 for r in man+arc if pair(r) not in rk),
             "rows_with_empty_title_zh":sum(1 for r in man+arc if not r.get("title_zh")),
             "rows_carrying_exhibition_id":sum(1 for r in man+arc if r.get("exhibition_id")),
             "registry_museum_not_in_master":sum(1 for r in reg if r.get("museum") not in ids),
             "manual_links_without_details":sum(1 for r in man if r.get("link") not in det)}
    return counts, assoc, {"archive_dup":dup(arc),"manual_dup":dup(man),"registry_dup":dup(reg)}
def expected_for(expected_path, sha):
    rec = json.loads(Path(expected_path).read_bytes().decode("utf-8")).get(sha)
    if rec is None: raise ValueError(f"no reviewed expected-counts record for commit {sha} (fail closed; add one after review)")
    if set(rec) != {"counts","assoc","code_file_count"}: raise ValueError("expected record has wrong keys")
    return rec
def code_names(clone, sha):
    return sorted(x for x in git(clone,"ls-tree","-r","-z","--name-only",sha).decode("utf-8").split("\0") if x and allowed(x))
def check_registry(reg, label="registry"):
    """Fail closed BEFORE any id->row dict is built (a dict would silently collapse duplicate ids)."""
    ids = [r.get("exhibition_id") if isinstance(r, dict) else None for r in reg]
    if not all(isinstance(i, str) for i in ids): raise ValueError(f"{label}: a row has no string exhibition_id")
    dup = sorted(i for i, n in Counter(ids).items() if n > 1)
    if dup: raise ValueError(f"{label}: {len(dup)} duplicate exhibition_id value(s), e.g. {dup[:3]}; refusing to compare")
    for i in ids:
        try: ok = uuid.UUID(i).version == 4
        except ValueError: ok = False
        if not ok: raise ValueError(f"{label}: exhibition_id is not a UUIDv4: {i!r}")
def count(clone, sha):
    sha = git(clone,"rev-parse","--verify",sha+"^{commit}").decode().strip()
    c, a, amb = measure(lambda f: git(clone,"show",f"{sha}:{f}"))
    print(json.dumps({sha:{"counts":c,"assoc":a,"code_file_count":len(code_names(clone,sha))}}, indent=1)); print("ambiguous pairs:", ascii(amb))
def make(clone, sha, out, expected):
    sha = git(clone,"rev-parse","--verify",sha+"^{commit}").decode().strip()
    rec = expected_for(expected, sha)                                   # fail closed BEFORE writing anything
    blobs = {f: git(clone,"show",f"{sha}:{f}") for f in DATA}
    c, a, _ = measure(lambda f: blobs[f]); names = code_names(clone, sha)
    if c != rec["counts"] or a != rec["assoc"] or len(names) != rec["code_file_count"]:
        raise ValueError(f"commit {sha} differs from reviewed record: {c} {a} {len(names)}")
    out = Path(out).resolve(); out.mkdir(parents=True, exist_ok=False)
    files = {}
    for f, b in blobs.items(): (out/f).write_bytes(b); files[f] = {"sha256":sha256(b),"bytes":len(b)}
    tarp = out/f"code-{sha[:7]}.tar"
    subprocess.run(["git","-C",str(clone),"archive","--format=tar","--output="+str(tarp),sha,"--",*names],check=True)
    man = {"commit":sha,"data_files":files,"counts":c,"assoc":a,"code_tar":{"name":tarp.name,"sha256":sha256(tarp.read_bytes())},
           "code_files":{n:sha256(git(clone,"show",f"{sha}:{n}")) for n in names}}
    (out.parent/f"MANIFEST-{sha[:7]}.json").write_text(json.dumps(man,indent=1),encoding="utf-8")
    print("made", out, len(names), "code files")
def verify(bk, manp, expected, cur=None):
    bk = Path(bk); man = json.loads(Path(manp).read_bytes().decode("utf-8")); err = []
    rec = expected_for(expected, man["commit"])                         # independent of the manifest and of the backup
    if set(man["data_files"]) != set(DATA): err.append("manifest data set != required set")
    present = {p.name for p in bk.iterdir()}; want = set(man["data_files"]) | {man["code_tar"]["name"]}
    err += [f"missing {n}" for n in sorted(want-present)] + [f"extra {n}" for n in sorted(present-want)]
    if err: raise ValueError("; ".join(err))
    for f, m in man["data_files"].items():
        b = (bk/f).read_bytes()
        if sha256(b) != m["sha256"] or len(b) != m["bytes"]: err.append(f"checksum {f}")
    if err: raise ValueError("; ".join(err))
    c, a, amb = measure(lambda f: (bk/f).read_bytes())
    if not (c == man["counts"] == rec["counts"]): err.append(f"counts {c}")
    if not (a == man["assoc"] == rec["assoc"]): err.append(f"association/ambiguity {a}")
    tp = bk/man["code_tar"]["name"]
    if sha256(tp.read_bytes()) != man["code_tar"]["sha256"]: err.append("code tar checksum")
    else:
        with tarfile.open(tp) as t: mem = {m.name:sha256(t.extractfile(m).read()) for m in t.getmembers() if m.isfile()}
        if set(mem) != set(man["code_files"]): err.append(f"code set differs: missing {sorted(set(man['code_files'])-set(mem))[:5]} extra {sorted(set(mem)-set(man['code_files']))[:5]}")
        elif mem != man["code_files"]: err.append("code file checksum")
        if len(man["code_files"]) != rec["code_file_count"]: err.append("code file count != reviewed record")
        for f in DATA:   # the code tar's copy of each data file must equal the standalone data copy
            if mem.get(f) != man["data_files"][f]["sha256"]: err.append(f"tar copy of {f} != data copy")
        for need in ("app.py","editorial/001.txt","editorial/001-second.txt","requirements.txt"):
            if need not in mem: err.append(f"required code file absent {need}")
    if err: raise ValueError("; ".join(err))
    reg = json.loads((bk/DATA[0]).read_bytes().decode("utf-8"))["exhibitions"]; check_registry(reg, "restored registry")
    print("known ambiguous pairs (reported, not fixed):", ascii(amb)); review = 0
    if cur:   # authoritative CURRENT registry obtained independently of the backup
        cur_rows = json.loads(Path(cur).read_bytes().decode("utf-8"))["exhibitions"]; check_registry(cur_rows, "current registry")
        now = {r["exhibition_id"]:r for r in cur_rows}
        got = {r["exhibition_id"]:r for r in reg}
        lost = sorted(set(now)-set(got)); moved = sorted(i for i in now if i in got and pair(now[i]) != pair(got[i]))
        if lost or moved: raise ValueError(f"vs current: {len(lost)} issued IDs missing, {len(moved)} changed pair")
        only = sorted(set(got)-set(now)); print(f"restored-only IDs (owner must review): {len(only)}", only[:20])
        diff = sorted(i for i in now if now[i].get("slugs") != got[i].get("slugs") or now[i].get("link") != got[i].get("link"))
        print(f"slugs/link differences (owner must review by hand): {len(diff)}", diff[:20]); review = len(diff) + len(only)
    return c, review
if __name__ == "__main__":
    a = sys.argv
    try:
        if a[1] == "count": count(a[2], a[3])
        elif a[1] == "make": make(a[2], a[3], a[4], a[5])
        else:
            c, review = verify(a[2], a[3], a[4], a[5] if len(a) > 5 else None)
            print("VERIFY OK" if not review else "VERIFY OK (data) BUT REVIEW REQUIRED", c); sys.exit(3 if review else 0)
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as e: print("FAIL:", ascii(str(e))); sys.exit(1)
```

## Appendix C: offline smoke test script (documentation only)

```python
# usage: py -I smoke.py <code-tar> <NEW empty folder>
# exit 0 = statuses OK and ZERO outbound attempts; 1 = status failure; 2 = statuses OK but the app TRIED to reach the network (all blocked)
# Layer 1 (this guard) only sees Python sockets in this process; layer 2 (OS-level disconnect, runbook section 9) is mandatory too.
import sys, tarfile, os, socket
from pathlib import Path
ATT = []
def _deny(*a, **k): ATT.append(str(a[0]) if a else '?'); raise OSError("network denied by smoke guard")
for n in ("connect","connect_ex"): setattr(socket.socket, n, _deny)
for n in ("create_connection","getaddrinfo","gethostbyname"): setattr(socket, n, _deny)
try: socket.create_connection(("203.0.113.1", 9), 1)   # self-test: reserved TEST-NET address, must be blocked in-process
except OSError: pass
assert len(ATT) == 1, "guard self-test failed"; ATT.clear()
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
print("outbound connection attempts (all blocked):", len(ATT), sorted(set(ATT)))
sys.exit(1 if bad else (2 if ATT else 0))
```
