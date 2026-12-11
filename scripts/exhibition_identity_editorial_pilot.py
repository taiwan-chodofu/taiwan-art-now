"""Editorial-approval PILOT tool: manually invoked, default-deny, NOT production.

Design: docs/exhibition-identity-simplified-editorial-approval.md (section 16).
Nothing in .github/workflows/, app.py or sync_exhibition_identity_registry.py
references this module, and it never reads or writes WRITER_RETIRED.

Two modes:

  preflight (default; READ-ONLY): for one merged batch PR, reports the exact
    payload binding (batch file blob + batch_sha256, all computed here, never
    hand-typed), the owner-account merge evidence from GitHub's
    UNAUTHENTICATED public API (no token), the merge-method classification,
    the field-by-field duplicate diffs against registry + manual + archive
    rows, an in-memory dry run of the exact mint mutation, and every
    fail-closed condition found. It writes nothing: no data file, no git ref
    (it does not even `git fetch`; fetch yourself first).

  mint (DISPOSABLE SCRATCH REPOSITORIES ONLY): re-runs the preflight, then
    calls the already-reviewed prototype mint_owner() UNCHANGED (per-attempt
    revalidation of the approved batch blob = GAP1 fix, per-attempt
    unregistered-row duplicate guard, archive-aware projection, two-file
    registry+manual commit, merge record copied into the commit message,
    rebase merges rejected), then re-reads the remote to confirm the result.
    mint_owner() writes the scratch layout (`registry.json`) and enforces the
    scratch approver policy, and _require_disposable() refuses any checkout
    that looks like the real repository or has a non-local remote, so this
    mode cannot be pointed at the real data files without a separate,
    reviewed promotion step.

Reuse, not rebuild: the primitives are imported from the reviewed scratch
prototype module (tests/test_exhibition_identity_editorial_approval_verification.py)
and scripts/exhibition_identity_lifecycle.py. That a tool imports a test
module is a deliberate pilot-stage property, recorded as an open item.

Fuzzy-duplicate override (owner decision 2026-12-11, option B, design doc
section 17): a FUZZY candidate may proceed only if the reviewed batch item
carries `duplicate_review_confirmed: true` AND `duplicate_review_sources`, an
ordered list of {url, role} entries with at least one role "official" entry
whose URL is on the venue's own registered url in museums_master.json. Exact
candidates are always refused. Follow-up owner decisions (doc section 18):
facebook/instagram mobile hosts and handle case are normalized (the handle
itself must still match exactly); an instagram.com/<handle> profile counts as
official when the registered url is facebook.com/<same handle>; and the
compared candidate row's own `exhibition_url`, if present, is an extra anchor
for that candidate only. This tool checks the presence, shape and
official-URL anchoring of that evidence only; it never fetches the URLs and
cannot tell whether the cross-referencing was thorough or what the live pages
say. The override lives only in the reviewed batch file;
--allow-fuzzy-duplicate-override is still refused.
"""
import argparse
import json
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import warnings
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_identity_lifecycle import _detect_likely_duplicate
from scripts.exhibition_identity_snapshot import load_snapshot
from tests import test_exhibition_identity_editorial_approval_verification as proto

# Owner decision 2026-12-11 (option B): enabled ONLY with structured, officially
# anchored source evidence (validate_override_evidence). Setting this to False
# restores the previous behavior: every override request is refused.
FUZZY_DUPLICATE_OVERRIDE_ENABLED = True
FUZZY_DUPLICATE_OVERRIDE_POLICY = "official-source-evidence-required"
SOURCE_ROLES = ("official", "reference")
SOURCE_ENTRY_KEYS = frozenset({"url", "role", "note"})
# Hosts whose registered url is NOT the venue's own page (third-party listing):
# an "official" claim can never be anchored there, so the override is refused.
NOT_OFFICIAL_HOSTS = frozenset({"artemperor.tw"})
# Shared platforms: the registered url must name a specific page (non-root path).
SHARED_PLATFORM_HOSTS = frozenset({"facebook.com", "instagram.com", "threads.net", "x.com", "twitter.com",
                                   "line.me", "youtube.com"})
# Owner decision 1 (doc 18.1): ONLY these recognized social hosts get their
# mobile prefix folded, and ONLY on them is the path compared case-insensitively
# (FB/IG handles are case-insensitive). Any other host, and any other prefix
# (mbasic., web., touch., l., lm., ...), is compared as before.
SOCIAL_HOST_ALIASES = {"m.facebook.com": "facebook.com", "m.instagram.com": "instagram.com"}
CASE_INSENSITIVE_PATH_HOSTS = frozenset({"facebook.com", "instagram.com"})
# Owner decision 2 (doc 18.2): first path segments on facebook.com that are NOT
# a page handle, so a registered url starting with one never yields a handle.
FB_NON_HANDLE_SEGMENTS = frozenset({
    "profile.php", "pages", "p", "pg", "people", "groups", "events", "watch", "reel", "reels", "stories",
    "story.php", "photo.php", "photo", "photos", "videos", "permalink.php", "share", "sharer", "sharer.php",
    "media", "hashtag", "login", "home.php", "marketplace", "gaming", "help", "plugins"})
CODE_ROOT = Path(__file__).resolve().parent.parent
REAL_LAYOUT_MARKERS = ("exhibition_identity_registry.json", "sync_exhibition_identity_registry.py", ".github")
API_ROOT = "https://api.github.com"


class PilotRefused(proto.ApprovalRejected):
    """The pilot tool refuses to act (scope / safety guard, not an approval verdict)."""


class OverrideEvidenceRefused(PilotRefused):
    """A duplicate override was requested without acceptable source evidence."""


# ------------------------------------------------------------ override evidence (doc section 17)
def load_official_urls(path):
    """{museum id: registered url or None} from museums_master.json, or None if
    the file is absent/unreadable (every override then fails closed). Read-only."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        return {m["id"]: (m.get("url") or None) for m in doc["museums"]}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _split_url(url):
    """(normalized host, path without trailing '/', query) or None. The host is
    lowercased and a leading 'www.' dropped; 'm.facebook.com' / 'm.instagram.com'
    become 'facebook.com' / 'instagram.com' (owner decision 1, those two
    platforms only), and on those two platforms the path is lowercased."""
    if not isinstance(url, str) or url != url.strip() or not url:
        return None
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not host or parts.username or parts.password:
        return None
    host = host[4:] if host.startswith("www.") else host
    host = SOCIAL_HOST_ALIASES.get(host, host)
    path = parts.path.rstrip("/")
    if host in CASE_INSENSITIVE_PATH_HOSTS:
        path = path.lower()
    return host, path, parts.query


def official_url_matches(submitted, registered):
    """Strict, offline, fail-closed plausibility check (no fetching, no redirect
    following). Same host after _split_url's normalization (a leading 'www.'
    anywhere; 'm.' ONLY on facebook.com/instagram.com), and the submitted path
    equals the registered path or is below it at a '/' boundary. The path is
    case-sensitive except on facebook.com/instagram.com, where both sides are
    lowercased first; the handle must still be IDENTICAL after that (no
    similarity, substring or prefix match). If the registered url has a query
    string (facebook profile.php?id=...), the query must be identical.
    A registered url on NOT_OFFICIAL_HOSTS, or a root path on a shared platform,
    never anchors anything."""
    s, r = _split_url(submitted), _split_url(registered)
    if s is None or r is None:
        return False
    (s_host, s_path, s_query), (r_host, r_path, r_query) = s, r
    if r_host in NOT_OFFICIAL_HOSTS or (r_host in SHARED_PLATFORM_HOSTS and not r_path):
        return False
    if s_host != r_host:
        return False
    if r_query and s_query != r_query:
        return False
    return s_path == r_path or s_path.startswith(r_path + "/")


def facebook_handle(registered):
    """The lowercased page handle of a registered url of exactly the form
    facebook.com/<handle> (www./m. allowed, trailing '/' allowed, no query, one
    path segment that is not a reserved facebook path), else None."""
    r = _split_url(registered)
    if r is None or r[0] != "facebook.com" or r[2]:
        return None
    segs = r[1].split("/")[1:]
    if len(segs) != 1 or not segs[0] or segs[0] in FB_NON_HANDLE_SEGMENTS or segs[0].endswith(".php"):
        return None
    return segs[0]


def instagram_matches_registered_facebook(submitted, registered):
    """Owner decision 2 (doc 18.2), deliberately narrow: an UNREGISTERED
    Instagram URL counts as official only if the venue's museums_master.json
    url is a facebook.com/<handle> page AND the submitted URL is exactly the
    profile instagram.com/<the same handle> (www./m., case and a trailing '/'
    normalized; no query string, no deeper path such as /p/<post>). A
    different IG handle, however similar, is not linked and stays reference."""
    handle, s = facebook_handle(registered), _split_url(submitted)
    if handle is None or s is None:
        return False
    host, path, query = s
    return host == "instagram.com" and not query and path == "/" + handle


def official_anchors(museum, official_urls, candidate=None):
    """[(label, url)] that an 'official' source may sit on, for ONE comparison:
    the venue's museums_master.json url, plus (owner decision 3, doc 18.3) the
    compared candidate row's OWN `exhibition_url` -- never any other row's."""
    anchors = []
    if official_urls and official_urls.get(museum):
        anchors.append(("museums_master.json url", official_urls[museum]))
    if (isinstance(candidate, dict) and candidate.get("museum") == museum
            and isinstance(candidate.get("exhibition_url"), str) and candidate["exhibition_url"]):
        anchors.append(("candidate row exhibition_url", candidate["exhibition_url"]))
    return anchors


def _is_anchored(url, museum, official_urls, anchors):
    return (any(official_url_matches(url, a) for _, a in anchors)
            or instagram_matches_registered_facebook(url, (official_urls or {}).get(museum)))


def validate_override_evidence(item, official_urls, candidate=None):
    """Returns a summary if `item` may override a FUZZY duplicate candidate;
    raises OverrideEvidenceRefused otherwise. Checks only presence, shape and
    official-URL anchoring of the evidence -- never the content behind it.
    `candidate` is the one manual/archive row or registry record this item is
    being compared with (None when there is no candidate); its own
    `exhibition_url` is an additional anchor for that comparison only."""
    key = item.get("key")
    if not FUZZY_DUPLICATE_OVERRIDE_ENABLED:
        raise OverrideEvidenceRefused(f"item {key}: fuzzy-duplicate override is disabled in this tool")
    if item.get("duplicate_review_confirmed") is not True:
        raise OverrideEvidenceRefused(f"item {key}: duplicate_review_confirmed must be exactly true "
                                      "(duplicate_review_sources without it is ambiguous)")
    sources = item.get("duplicate_review_sources")
    if not isinstance(sources, list) or not sources:
        raise OverrideEvidenceRefused(f"item {key}: duplicate_review_sources is missing or empty; the owner "
                                      "requires the compared sources (official first) to be listed")
    seen = set()
    for n, e in enumerate(sources):
        if (not isinstance(e, dict) or not {"url", "role"} <= set(e) or set(e) - SOURCE_ENTRY_KEYS
                or e["role"] not in SOURCE_ROLES or _split_url(e["url"]) is None
                or ("note" in e and not isinstance(e["note"], str))):
            raise OverrideEvidenceRefused(f"item {key}: duplicate_review_sources[{n}] must be "
                                          "{url: http(s) URL, role: official|reference[, note: str]}")
        if e["url"] in seen:
            raise OverrideEvidenceRefused(f"item {key}: duplicate_review_sources lists {e['url']} twice")
        seen.add(e["url"])
    museum = (item.get("payload") or {}).get("museum")
    if official_urls is None:
        raise OverrideEvidenceRefused(f"item {key}: museums_master.json not available; the official source "
                                      "cannot be anchored, so the override is refused")
    if museum not in official_urls:
        raise OverrideEvidenceRefused(f"item {key}: official URL not found in museums_master.json for venue "
                                      f"{museum!r} (venue not listed); the override is refused")
    registered = official_urls.get(museum)
    anchors = official_anchors(museum, official_urls, candidate)
    if not anchors:
        raise OverrideEvidenceRefused(f"item {key}: official URL not found in museums_master.json for venue "
                                      f"{museum!r}, and the compared candidate row has no exhibition_url; the "
                                      "override is refused")
    official = [e["url"] for e in sources if e["role"] == "official"]
    if not official:
        raise OverrideEvidenceRefused(f"item {key}: no role 'official' entry in duplicate_review_sources; "
                                      "reference sites alone cannot support an override")
    anchored = [u for u in official if _is_anchored(u, museum, official_urls, anchors)]
    shown = [a for _, a in anchors]
    if not anchored:
        raise OverrideEvidenceRefused(f"item {key}: no 'official' URL {official} is on the venue's registered "
                                      f"official URL(s) {shown} (museums_master.json url / this candidate row's "
                                      "exhibition_url); the override is refused")
    if len(anchored) != len(official):
        raise OverrideEvidenceRefused(f"item {key}: 'official' URLs {sorted(set(official) - set(anchored))} are "
                                      f"not on the registered official URL(s) {shown}; mark them 'reference'")
    return {"key": key, "museum": museum, "registered_official_url": registered,
            "candidate_exhibition_url": dict(anchors).get("candidate row exhibition_url"), "official": official,
            "reference": [e["url"] for e in sources if e["role"] == "reference"]}


def override_items(items):
    return [i for i in items if "duplicate_review_confirmed" in i or "duplicate_review_sources" in i]


def validate_against_candidates(item, official_urls, candidates):
    """Owner decision 3: the evidence must hold separately for EVERY fuzzy
    candidate row the item is compared with, each with only its own
    exhibition_url as the extra anchor. No candidate -> museums_master only."""
    if not candidates:
        return validate_override_evidence(item, official_urls)
    out = [validate_override_evidence(item, official_urls, c) for c in candidates]
    return dict(out[0], per_candidate=out) if len(out) > 1 else out[0]


def _unregistered_rows(*paths):
    rows = []
    for p in paths:
        if p is not None and Path(p).exists():
            rows += [r for r in json.loads(Path(p).read_text(encoding="utf-8"))["exhibitions"] if not r.get("exhibition_id")]
    return rows


def make_override_gate(museums_path, manual_path=None, archive_path=None):
    """Per-attempt mint gate (passed to mint_owner as item_gate): re-reads
    museums_master.json (and the unregistered manual/archive rows) from the
    base the attempt writes on, re-validates every override item's evidence
    against each of its fuzzy candidates on that base, and refuses an EXACT
    registry match even when confirmed (build_add_mutate alone would accept that)."""
    def gate(items, records):
        official_urls = load_official_urls(museums_path)
        legacy = _unregistered_rows(manual_path, archive_path)
        for item in override_items(items):
            for rec in records:
                if _detect_likely_duplicate(item["payload"], [rec]) == "exact_match_candidate":
                    raise OverrideEvidenceRefused(f"item {item['key']} exactly matches registry record "
                                                  f"{rec.get('exhibition_id')}; exact duplicates are never overridable")
            fuzzy = [c for c in list(records) + legacy
                     if _detect_likely_duplicate(item["payload"], [c]) == "fuzzy_match_candidate"]
            validate_against_candidates(item, official_urls, fuzzy)
    return gate


def render_review_evidence(item, official_urls, candidate=None):
    """The lines a human sees with a duplicate candidate before being asked to
    judge: the venue's registered official URL (and the candidate row's own
    exhibition_url, if any), every submitted source with its role, and the
    tool's verdict on the evidence's shape for THIS candidate."""
    museum = (item.get("payload") or {}).get("museum")
    if official_urls is None:
        lines = ["  venue official URL: museums_master.json not available in this checkout"]
    elif official_urls.get(museum):
        lines = [f"  venue official URL (museums_master.json, museum={museum}): {official_urls[museum]}"]
    else:
        lines = [f"  venue official URL: official URL not found in museums_master.json for this venue ({museum})"]
    cand_url = dict(official_anchors(museum, None, candidate)).get("candidate row exhibition_url")
    if cand_url:
        lines.append(f"  candidate row exhibition_url (an anchor for this candidate only): {cand_url}")
    if official_urls and facebook_handle(official_urls.get(museum)):
        lines.append(f"  also accepted as official: https://www.instagram.com/{facebook_handle(official_urls[museum])} "
                     "(same handle as the registered facebook page; owner decision 2)")
    sources = item.get("duplicate_review_sources")
    if isinstance(sources, list) and sources:
        lines.append("  sources compared by the reviewer (as submitted, in order; NOT fetched or checked by this tool):")
        for e in sources:
            if isinstance(e, dict):
                note = f"  -- {e['note']}" if isinstance(e.get("note"), str) else ""
                lines.append(f"    [{e.get('role')}] {e.get('url')}{note}")
            else:
                lines.append(f"    [malformed entry] {e!r}")
    else:
        lines.append("  sources compared by the reviewer: NONE SUBMITTED. Before asking the owner to judge, compare "
                     "several sites and list them as duplicate_review_sources [{url, role}], with at least one "
                     "role 'official' entry on the venue's own official SNS/website above (it is the primary "
                     "source; other sites are reference only).")
    if "duplicate_review_confirmed" in item or "duplicate_review_sources" in item:
        try:
            validate_override_evidence(item, official_urls, candidate)
            lines.append("  override evidence: ACCEPTED (shape + official-URL anchoring only)")
        except OverrideEvidenceRefused as e:
            lines.append(f"  override evidence: REFUSED -- {e}")
    return "\n".join(lines)


# ------------------------------------------------------------ merge evidence
def live_public_fetch(path, *, opener=urllib.request.urlopen):
    """Unauthenticated GET. No token is read from anywhere and no Authorization
    header is ever sent. Pagination beyond one page fails closed."""
    url = API_ROOT + path + ("?per_page=100" if path.endswith("/events") else "")
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                               "User-Agent": "editorial-pilot-readonly"})
    try:
        with opener(req, timeout=20) as resp:
            if 'rel="next"' in (resp.headers.get("Link") or ""):
                raise proto.PublicApiUnavailable(f"GET {path}: more than one page; refusing to guess")
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        raise proto.PublicApiUnavailable(f"GET {path}: {e}") from e


def fixture_fetch(fixture_path):
    """fetch() backed by a JSON file {api_path: response}; for disposable tests."""
    responses = json.loads(Path(fixture_path).read_text(encoding="utf-8"))

    def fetch(path):
        if path not in responses:
            raise proto.PublicApiUnavailable(f"GET {path}: 404 (not in fixture)")
        return deepcopy(responses[path])
    return fetch


# ------------------------------------------------------------ helpers
def _git(repo, *args):
    return proto.git(repo, *args, check=False)


def _rows(path):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8"))["exhibitions"] if p.exists() else []


def _registry_path(repo, registry):
    if registry:
        return Path(repo) / registry
    real = Path(repo) / "exhibition_identity_registry.json"
    return real if real.exists() else Path(repo) / "registry.json"


def _registry_duplicates(items, records, batch_id):
    """Records this same batch already minted are an idempotent replay
    (reported by the dry run as already_minted), not duplicate candidates."""
    out, own = [], f"editorial:{batch_id}/"
    for item in items:
        for idx, rec in enumerate(records):
            if str(rec.get("create_request_id", "")).startswith(own):
                continue
            label = _detect_likely_duplicate(item["payload"], [rec])
            if label:
                diff = proto.describe_duplicate_diff(item["payload"], rec)
                header = f"item {item['key']} vs registry record #{idx} ({rec.get('exhibition_id')}): {label}"
                out.append({"key": item["key"], "label": label, "file": "registry", "index": idx,
                            "diff": diff, "text": proto.render_duplicate_diff(diff, header=header)})
    return out


# ------------------------------------------------------------ preflight
def preflight(repo, pr_number, batch_file, fetch, *, owner, repo_name, registry=None, now_utc=None):
    """Read-only. Returns a report dict; report["ready"] is True only if every
    blocking check passed. Never raises for an approval/data problem; those
    become failed checks."""
    repo = Path(repo)
    checks = []
    report = {"pr": pr_number, "repo": str(repo), "checks": checks, "duplicates": [],
              "binding": None, "merge_record": None, "would_mint": None, "warnings": []}

    def check(name, fn, *, blocking=True):
        try:
            detail = fn()
            checks.append({"check": name, "ok": True, "blocking": blocking, "detail": detail})
            return detail
        except Exception as e:  # every failure is reported, then treated as fail-closed
            checks.append({"check": name, "ok": False, "blocking": blocking,
                           "detail": f"{type(e).__name__}: {e}"})
            return None

    record = check("merge_evidence_public_api", lambda: proto.merge_record_from_public_api(fetch, owner, repo_name, pr_number))
    report["merge_record"] = record
    if record is None:
        return _finish(report)
    policy = {"approvers": frozenset({owner}), "write_permissions": proto.POLICY["write_permissions"]}
    verified = check("merge_binding_on_main", lambda: proto.verify_batch_merge(repo, record, pr_number, policy=policy))
    check("merge_method", lambda: proto.classify_merge_method(repo, record))
    if verified is None:
        return _finish(report)
    items, approval = verified
    mc = approval["merge_commit"]
    added = [p for p in _git(repo, "diff", "--name-only", "--diff-filter=A", f"{mc}^", mc, "--",
                             proto.PENDING_DIR).stdout.splitlines() if p]
    path = added[0]
    blob = _git(repo, "rev-parse", f"{mc}:{path}").stdout.strip()
    report["binding"] = {"batch_id": approval["batch_id"], "merge_commit": mc, "batch_path": path,
                         "batch_blob": blob, "batch_sha256": approval["batch_sha256"], "items": len(items),
                         "origin_main": _git(repo, "rev-parse", "origin/main").stdout.strip()}

    def local_file_matches():
        local = Path(batch_file).resolve()
        rel = local.relative_to(repo.resolve()).as_posix() if local.is_relative_to(repo.resolve()) else None
        local_blob = _git(repo, "hash-object", "--no-filters", str(local)).stdout.strip()
        if rel != path or local_blob != blob:
            raise proto.PayloadMismatch(f"given batch file {batch_file} (path={rel}, blob={local_blob}) is not the "
                                        f"merged, reviewed batch file ({path}, blob={blob})")
        return {"path": rel, "blob": local_blob}
    check("given_batch_file_is_the_reviewed_blob", local_file_matches)

    official_urls = load_official_urls(repo / "museums_master.json")
    accepted = {}

    manual, archive = repo / "manual_exhibitions.json", repo / "archive.json"
    reg_path = _registry_path(repo, registry)
    loaded = {}
    check("registry_readable", lambda: f"{len(loaded.setdefault('r', load_snapshot(reg_path)))} records in {reg_path.name}")
    records = loaded.get("r")
    report["duplicates"] = (proto.duplicate_guard_report(items, manual, archive)
                            + _registry_duplicates(items, records or [], approval["batch_id"]))
    file_rows = {"manual_exhibitions.json": _rows(manual), "archive.json": _rows(archive), "registry": records or []}

    def row_of(e):  # the exact row/record this duplicate entry compared against
        return file_rows[e["file"]][e["index"]]

    def override_evidence():  # decision 3: validated once PER fuzzy candidate, with that row's own anchor only
        for item in override_items(items):
            fuzzy = [row_of(e) for e in report["duplicates"]
                     if e["key"] == item["key"] and e["label"] == "fuzzy_match_candidate"]
            accepted[item["key"]] = validate_against_candidates(item, official_urls, fuzzy)
        return list(accepted.values()) or "no item requests a duplicate override"
    check("duplicate_override_evidence", override_evidence)
    report["override_review"] = list(accepted.values())
    by_key = {i["key"]: i for i in items}
    for e in report["duplicates"]:
        e["override_accepted"] = e["label"] == "fuzzy_match_candidate" and e["key"] in accepted
        e["text"] += "\n" + render_review_evidence(by_key[e["key"]], official_urls, row_of(e))
    check("no_duplicate_candidates", lambda: _no_candidates(report["duplicates"]))
    check("unregistered_row_guard", lambda: proto.guard_against_unregistered_rows(items, manual, archive) or "pass")

    def dry_run():  # the exact mint mutation, in memory, with the projection disabled
        captured = {}
        stripped = [i if i["key"] in accepted else {k: v for k, v in i.items() if k != "duplicate_review_confirmed"}
                    for i in items]
        out = proto.build_batch_mint_mutate(stripped, approval, manual, captured,
                                            project=lambda mp, recs: None)(deepcopy(records))
        IdentityRegistry(out)
        new = [r for r in captured["records"] if r["exhibition_id"] not in {x["exhibition_id"] for x in records}]
        return {"new_ids": len(new), "already_minted": len(captured["records"]) - len(new)}
    if records is not None:
        report["would_mint"] = check("in_memory_mint_dry_run", dry_run)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        msg = proto.archive_window_warning(now_utc or datetime.now(timezone.utc))
    if msg:
        report["warnings"].append(msg)
    return _finish(report)


def _no_candidates(entries):
    """Exact candidates always block. A fuzzy candidate blocks unless its item's
    override evidence was accepted (it is still listed, with its diff)."""
    blocking = [e for e in entries if not e.get("override_accepted")]
    if blocking:
        raise proto.LikelyDuplicateRequiresReviewError(
            f"{len(blocking)} duplicate candidate(s) without an accepted override; exact matches are never "
            "overridable, fuzzy ones need duplicate_review_confirmed + officially anchored duplicate_review_sources")
    overridden = [f"{e['key']} vs {e['file']} #{e['index']}" for e in entries]
    return f"fuzzy candidates overridden with accepted evidence: {overridden}" if overridden else "none"


def _finish(report):
    report["ready"] = all(c["ok"] for c in report["checks"] if c["blocking"]) and bool(report["checks"])
    return report


def render(report):
    lines = [f"EDITORIAL PILOT PREFLIGHT (read-only) -- PR #{report['pr']} -- "
             f"{'READY' if report['ready'] else 'BLOCKED (fail closed)'}"]
    for c in report["checks"]:
        lines.append(f"  [{'ok' if c['ok'] else 'FAIL'}] {c['check']}: {c['detail']}")
    if report["binding"]:
        lines.append("binding: " + json.dumps(report["binding"], ensure_ascii=False))
    for e in report["duplicates"]:
        lines.append(e["text"])
    lines += [f"WARNING (non-blocking): {w}" for w in report["warnings"]]
    return "\n".join(lines)


# ------------------------------------------------------------ mint (scratch only)
def _require_disposable(repo):
    repo = Path(repo).resolve()
    if repo == CODE_ROOT or CODE_ROOT.is_relative_to(repo):
        raise PilotRefused("mint target is the code checkout itself")
    present = [m for m in REAL_LAYOUT_MARKERS if (repo / m).exists()]
    if present:
        raise PilotRefused(f"mint target looks like the real repository layout ({present}); scratch repos only")
    if not (repo / "registry.json").exists():
        raise PilotRefused("mint target has no scratch registry.json")
    remotes = [l.split() for l in _git(repo, "remote", "-v").stdout.splitlines() if l.strip()]
    if not remotes:
        raise PilotRefused("mint target has no remote; nothing to mint against")
    for _, url, *_ in remotes:
        if "://" in url or "@" in url or "github" in url.lower() or not Path(url).is_dir():
            raise PilotRefused(f"remote {url!r} is not a local disposable bare repository")


def mint(repo, pr_number, batch_file, fetch, *, owner, repo_name, confirm_disposable=False,
         now_utc=None, run_wrap=None, max_attempts=3):
    if confirm_disposable is not True:
        raise PilotRefused("mint requires the explicit --confirm-disposable-scratch-repo flag")
    _require_disposable(repo)
    repo = Path(repo)
    report = preflight(repo, pr_number, batch_file, fetch, owner=owner, repo_name=repo_name,
                       registry="registry.json", now_utc=now_utc)
    if not report["ready"]:
        raise PilotRefused("preflight is not READY; nothing written\n" + render(report))
    try:
        recs, result = proto.mint_owner(repo, pr_number, report["merge_record"], now_utc=now_utc,
                                        run_wrap=run_wrap, max_attempts=max_attempts,
                                        item_gate=make_override_gate(repo / "museums_master.json",
                                                                     repo / "manual_exhibitions.json",
                                                                     repo / "archive.json"))
    except subprocess.CalledProcessError as e:
        raise PilotRefused(f"push outcome unresolved after {max_attempts} attempts ({e}); fail closed. The mint "
                           "is idempotent: re-run preflight, which reports already-minted items.") from e
    _verify_remote(repo, report["binding"], recs)
    return {"status": result["status"], "attempts": result["attempts"], "bases": result["bases"],
            "exhibition_ids": [r["exhibition_id"] for r in recs], "binding": report["binding"]}


def _verify_remote(repo, binding, recs):
    """After the push, re-read origin/main and require the exact result."""
    proto.git(repo, "fetch")
    reg = json.loads(proto.git(repo, "show", "origin/main:registry.json").stdout)["exhibitions"]
    manual = json.loads(proto.git(repo, "show", "origin/main:manual_exhibitions.json").stdout)["exhibitions"]
    shown = _git(repo, "show", "origin/main:archive.json")
    archived = json.loads(shown.stdout)["exhibitions"] if shown.returncode == 0 else []
    prefix = f"editorial:{binding['batch_id']}/"
    mine = [r for r in reg if str(r.get("create_request_id", "")).startswith(prefix)]
    published = [r.get("exhibition_id") for r in manual + archived]
    ids = {r["exhibition_id"] for r in recs}
    if ({r["exhibition_id"] for r in mine} != ids or len(mine) != binding["items"]
            or any(r["editorial_approval"]["batch_sha256"] != binding["batch_sha256"] for r in mine)
            or any(published.count(i) != 1 for i in ids)):
        raise PilotRefused("post-push verification of origin/main failed; investigate before anything else")


# ------------------------------------------------------------ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("mode", nargs="?", default="preflight", choices=("preflight", "mint"))
    ap.add_argument("--repo", required=True, help="git checkout to inspect (fetch it yourself first)")
    ap.add_argument("--pr", type=int, required=True)
    ap.add_argument("--batch-file", required=True, help="the pending batch file inside --repo")
    ap.add_argument("--owner", default="taiwan-chodofu")
    ap.add_argument("--repo-name", default="taiwan-art-now")
    ev = ap.add_mutually_exclusive_group(required=True)
    ev.add_argument("--live-public-api", action="store_true", help="unauthenticated GETs to api.github.com")
    ev.add_argument("--public-api-fixture", help="JSON {api_path: response} (disposable tests)")
    ap.add_argument("--registry", help="registry file name inside --repo (preflight only)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--confirm-disposable-scratch-repo", action="store_true")
    ap.add_argument("--allow-fuzzy-duplicate-override", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.allow_fuzzy_duplicate_override:
        print("REFUSED: an override is never a CLI flag; it must be in the reviewed batch item as "
              "duplicate_review_confirmed + duplicate_review_sources (design doc section 17).", file=sys.stderr)
        return 3
    fetch = live_public_fetch if a.live_public_api else fixture_fetch(a.public_api_fixture)
    common = dict(owner=a.owner, repo_name=a.repo_name)
    if a.mode == "preflight":
        report = preflight(a.repo, a.pr, a.batch_file, fetch, registry=a.registry, **common)
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str) if a.json else render(report))
        return 0 if report["ready"] else 2
    try:
        out = mint(a.repo, a.pr, a.batch_file, fetch, confirm_disposable=a.confirm_disposable_scratch_repo, **common)
    except proto.ApprovalRejected as e:
        print(f"REFUSED (nothing pushed unless stated): {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    except ValueError as e:  # lifecycle errors (duplicates, conflicts) raised inside the mint mutation
        print(f"REFUSED (fail closed): {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
