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

Reuse, not rebuild: the primitives are imported from
scripts/exhibition_identity_editorial_approval.py (the prototype logic promoted
VERBATIM out of tests/test_exhibition_identity_editorial_approval_verification.py,
which now imports it back) and scripts/exhibition_identity_lifecycle.py. This
module no longer imports anything from tests/.

Fuzzy-duplicate override (owner decision 2026-12-11, option B, design doc
section 17): a FUZZY candidate may proceed only if the reviewed batch item
carries `duplicate_review_confirmed: true` AND `duplicate_review_sources`, an
ordered list of {url, role} entries with at least one role "official" entry
whose URL is on the venue's own registered url in museums_master.json. Exact
candidates are always refused. Follow-up owner decisions (doc section 18):
facebook/instagram mobile hosts and handle case are normalized (the handle
itself must still match exactly); an instagram.com/<handle> profile counts as
official when the registered url is facebook.com/<same handle>. ALL of this
is a plausibility check only (URL shape + anchoring, never fetched) -- it
never confirms that the same person/org actually controls both accounts or
page, and the actual duplicate-override judgment is the human reviewer's,
made before the batch item was submitted.

Design doc 18.3 raised a further question about whether a candidate row's
own URL should be an extra anchor, and if so which field: (a) the
venue-level `exhibition_url` field in museums_master.json (distinct from its
`url` field; sparsely populated), (b) the row's own `link` field (weaker
evidence in general: many `link` values are third-party/aggregator URLs, not
the venue's own page), or (c) a new row-level `exhibition_url` field that
does not exist anywhere in the current real data.

Owner decision 2026-12-12 resolves option (b) only: a candidate row's own
`link` field is now a genuine, always-evaluated anchor -- but it counts only
when its host matches the venue's own registered museums_master.json `url`,
checked by reusing official_url_matches() (the same primitive that already
anchors the settled museums_master_url anchor, 17.3), not new host-comparison
logic. When the venue has no registered url, or `link`'s host does not match
it, `link` simply never anchors anything for that candidate -- that is not an
error, the anchor just does not fire. This is no longer gated by
CANDIDATE_ROW_ANCHORS_ENABLED: that question is settled, not open.

Options (a) and (c) remain OPEN and are NOT resolved by this tool: (a) is not
wired in at all, and (c), a new row-level `exhibition_url` field, is
supported as a separate, clearly-labeled, UNRESOLVED candidate-level anchor
(see official_anchors()) purely so the capability exists to exercise and
review; whether it should be enabled, and whether (a) should be wired in
instead/as well, is tracked as an open item for the owner. That anchor alone
remains DISABLED (CANDIDATE_ROW_ANCHORS_ENABLED = False): it has zero effect
on matching until the owner resolves 18.3 for it. The code remains in place,
reviewable and covered by tests (which flip the flag on deliberately to
exercise it), so this is a feature flag, not a deletion. The override lives
only in the reviewed batch file; --allow-fuzzy-duplicate-override is still
refused.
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
from scripts import exhibition_identity_editorial_approval as proto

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
# Design doc 18.3, option (c) ONLY (open question, not yet resolved by the owner -- see
# official_anchors() and the module docstring): the candidate-ROW-level `exhibition_url` anchor is
# disabled by default so it has ZERO effect on matching until the owner picks an interpretation (or
# decides against it). The code implementing it stays in place, reviewable and testable (tests flip
# this flag on deliberately); it just never fires on its own. Option (b), the row's own `link` field,
# is a SEPARATE anchor settled by owner decision 2026-12-12: it is gated instead by a host match
# against the venue's registered museums_master.json url (see official_anchors()), not by this flag.
CANDIDATE_ROW_ANCHORS_ENABLED = False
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


class PushOutcomeUnknown(PilotRefused):
    """The result of a push attempt could not be confirmed either way from an independent re-read
    of origin/main. This is deliberately NOT the same as "nothing was pushed": a caller that
    collapses this into a generic "refused, nothing pushed" message would be claiming certainty
    this tool does not have. Raised only by mint()'s push-outcome handling and _verify_remote()."""


# ------------------------------------------------------------ override evidence (doc section 17)
def load_official_urls(path):
    """{museum id: registered url or None} from museums_master.json, or None if
    the file is absent/unreadable (every override then fails closed). Read-only."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        return {m["id"]: (m.get("url") or None) for m in doc["museums"]}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _remove_dot_segments(path):
    """RFC 3986 5.2.4 dot-segment removal, applied to the raw (not percent-
    decoded) path. Resolves literal '.' and '..' segments -- e.g.
    '/u1space/../other' becomes '/other', so it is no longer mistaken for a
    sub-path of '/u1space' by the '/'-boundary prefix check in
    official_url_matches(). Deliberately does NOT collapse repeated slashes
    ('//'); that stays unmatched-as-written, per 18.4. Percent-encoded and
    raw-Unicode forms (e.g. '%2e%2e%2f') are ALSO not decoded here -- but,
    unlike repeated slashes, this function is not the place that decides what
    to do with them: a percent-encoded segment that genuinely decodes to '.'
    or '..' is caught upstream in _split_url(), which fails closed to None
    for it rather than letting it reach here and be compared as an ordinary
    literal segment. This function only ever sees paths _split_url() judged
    unambiguous."""
    out, rest = [], path
    while rest:
        if rest.startswith("../"):
            rest = rest[3:]
        elif rest.startswith("./"):
            rest = rest[2:]
        elif rest == ".." or rest == ".":
            rest = ""
        elif rest.startswith("/./"):
            rest = "/" + rest[3:]
        elif rest == "/.":
            rest = "/"
        elif rest.startswith("/../"):
            rest = "/" + rest[4:]
            if out:
                out.pop()
        elif rest == "/..":
            rest = "/"
            if out:
                out.pop()
        elif rest.startswith("/"):
            seg, sep, tail = rest[1:].partition("/")
            out.append("/" + seg)
            rest = ("/" + tail) if sep else ""
        else:
            seg, sep, tail = rest.partition("/")
            out.append(seg)
            rest = ("/" + tail) if sep else ""
    return "".join(out)


_DEFAULT_PORT = {"http": 80, "https": 443}


def _ambiguous_percent_encoded_dot_segment(path):
    """True if any '/'-separated segment of the RAW (not overall-decoded)
    path, once THAT segment alone is percent-decoded, is exactly '.' or '..'
    (e.g. '%2e%2e', '%2E', '.%2e', '..%2f' -> segment '..'). Such a segment is
    genuinely ambiguous: this module deliberately never decodes the path for
    matching (18.4), but a segment that WOULD be a dot-segment if decoded
    cannot be confidently treated as "just an ordinary literal sub-path
    segment" either -- that was this module's prior claim, and it was wrong:
    a venue path that happens to equal one of these encoded forms does not
    mean the segment is safe to compare as written. Rather than guess, the
    caller (_split_url) fails closed to None for it. Only inspects '.'/'..'
    meaning, not encoded slashes or any other character -- out of scope
    here, since this module already compares everything else as written."""
    for seg in path.split("/"):
        if not seg or seg in (".", "..") or "%" not in seg:
            continue  # empty, a literal (unencoded) dot-segment, or nothing encoded to resolve
        try:
            decoded = urllib.parse.unquote(seg, errors="strict")
        except (UnicodeDecodeError, ValueError):
            continue  # malformed percent-escape; not a dot-segment either way
        if decoded in (".", ".."):
            return True
    return False


def _split_url(url):
    """(normalized host, path without trailing '/', query) or None for anything
    malformed (bad input, unparsable IPv6/port, embedded credentials, a non-
    default port, or a path containing an ambiguous percent-encoded dot-
    segment -- see _ambiguous_percent_encoded_dot_segment()). The host is
    lowercased and a leading 'www.' dropped; 'm.facebook.com' /
    'm.instagram.com' become 'facebook.com' / 'instagram.com' (owner decision
    1, those two platforms only), and on those two platforms the path is
    lowercased. Literal '.'/'..' path segments are resolved (see
    _remove_dot_segments) before comparison. A URL carrying an explicit,
    non-default port for ITS OWN scheme (anything but 80 on http://, anything
    but 443 on https://) fails closed to None -- venues and their social
    pages are never expected to run on a nonstandard port, and silently
    ignoring the port would let 'https://host:8080/handle' be mistaken for
    'https://host/handle' (3c hardening); port 443 is not "default" on
    http://, nor is port 80 "default" on https://, so each is checked against
    ITS OWN scheme's default, never the other's. This never raises, even on
    badly malformed input."""
    if not isinstance(url, str) or url != url.strip() or not url:
        return None
    try:
        parts = urllib.parse.urlsplit(url)
        host = (parts.hostname or "").lower()
        port = parts.port
    except (ValueError, UnicodeError):
        return None
    if parts.scheme not in ("http", "https") or not host or parts.username or parts.password:
        return None
    if port is not None and port != _DEFAULT_PORT[parts.scheme]:
        return None
    if _ambiguous_percent_encoded_dot_segment(parts.path):
        return None
    host = host[4:] if host.startswith("www.") else host
    host = SOCIAL_HOST_ALIASES.get(host, host)
    path = _remove_dot_segments(parts.path).rstrip("/")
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
    """[(kind, label, url)] that an 'official' source may sit on, for ONE
    comparison. Two SETTLED anchors: the venue's museums_master.json url
    (17.3), and -- owner decision 2026-12-12, resolving design doc 18.3's
    open question (b) -- the candidate row's own `link` field, counted ONLY
    when its host matches the venue's registered museums_master.json url
    (checked by reusing official_url_matches(), not new comparison logic);
    when the venue has no registered url, or `link`'s host does not match
    it, `link` simply never anchors anything for that candidate -- that is
    not an error, the anchor just does not fire. One further, still
    UNRESOLVED candidate-row-level anchor remains (design doc 18.3, open
    question (c) -- the owner has not yet decided whether to enable it, see
    the module docstring): the candidate row's own `exhibition_url` field
    (this field does not exist anywhere in the current real data). Every
    candidate-row anchor is for the ONE candidate it came from -- never any
    other row's. 'kind' is a stable key for callers; 'label' is the
    human-facing description.

    `exhibition_url` stays DISABLED BY DEFAULT (CANDIDATE_ROW_ANCHORS_ENABLED
    = False): until the owner resolves 18.3 for it, that anchor never fires.
    The code implementing it stays in place (reviewable, and exercised by
    tests that deliberately flip the flag on) purely so the capability exists
    to review; it has zero effect on real matching while the flag is False.
    The `link` anchor above is NOT gated by this flag any more -- it is
    settled, and is evaluated unconditionally subject only to the host-match
    rule described above."""
    anchors = []
    registered = official_urls.get(museum) if official_urls else None
    if registered:
        anchors.append(("museums_master_url", "museums_master.json url", registered))
    if isinstance(candidate, dict) and candidate.get("museum") == museum:
        link = candidate.get("link")
        if isinstance(link, str) and link and registered and official_url_matches(link, registered):
            anchors.append(("candidate_link",
                            "candidate row link (official: host matches the venue's own registered "
                            "museums_master.json url -- owner decision 2026-12-12, resolving open "
                            "question (b))",
                            link))
        if (CANDIDATE_ROW_ANCHORS_ENABLED and isinstance(candidate.get("exhibition_url"), str)
                and candidate["exhibition_url"]):
            anchors.append(("candidate_exhibition_url",
                            "candidate row exhibition_url (open question (c), UNRESOLVED; this field does "
                            "not exist in current real data)",
                            candidate["exhibition_url"]))
    return anchors


def _is_anchored(url, museum, official_urls, anchors):
    return (any(official_url_matches(url, a_url) for _, _, a_url in anchors)
            or instagram_matches_registered_facebook(url, (official_urls or {}).get(museum)))


def validate_override_evidence(item, official_urls, candidate=None):
    """Returns a summary if `item` may override a FUZZY duplicate candidate;
    raises OverrideEvidenceRefused otherwise. Checks only presence, shape and
    official-URL anchoring of the evidence -- never the content behind it.
    `candidate` is the one manual/archive row or registry record this item is
    being compared with (None when there is no candidate); its own `link`
    field is an additional, settled anchor (owner decision 2026-12-12 --
    counted only when its host matches the venue's registered url) and its
    `exhibition_url` field is a further, still UNRESOLVED candidate anchor
    (design doc 18.3 open question (c)); both are for that comparison only
    (see official_anchors())."""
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
                                      f"{museum!r}, and the compared candidate row has no exhibition_url or "
                                      "link; the override is refused")
    official = [e["url"] for e in sources if e["role"] == "official"]
    if not official:
        raise OverrideEvidenceRefused(f"item {key}: no role 'official' entry in duplicate_review_sources; "
                                      "reference sites alone cannot support an override")
    anchored = [u for u in official if _is_anchored(u, museum, official_urls, anchors)]
    shown = [a_url for _, _, a_url in anchors]
    if not anchored:
        raise OverrideEvidenceRefused(f"item {key}: no 'official' URL {official} is on the venue's registered "
                                      f"official URL(s) {shown} (museums_master.json url / this candidate row's "
                                      "link, host-matched -- settled / or exhibition_url -- see "
                                      "official_anchors(), still unresolved); the override is refused")
    if len(anchored) != len(official):
        raise OverrideEvidenceRefused(f"item {key}: 'official' URLs {sorted(set(official) - set(anchored))} are "
                                      f"not on the registered official URL(s) {shown}; mark them 'reference'")
    by_kind = {kind: a_url for kind, _, a_url in anchors}
    return {"key": key, "museum": museum, "registered_official_url": registered,
            "candidate_link": by_kind.get("candidate_link"),
            "candidate_exhibition_url": by_kind.get("candidate_exhibition_url"), "official": official,
            "reference": [e["url"] for e in sources if e["role"] == "reference"]}


def override_items(items):
    return [i for i in items if "duplicate_review_confirmed" in i or "duplicate_review_sources" in i]


def validate_against_candidates(item, official_urls, candidates):
    """The evidence must hold separately for EVERY fuzzy candidate row the
    item is compared with, each with only its own `link` (settled, host-match
    anchor -- owner decision 2026-12-12) and `exhibition_url` (design doc
    18.3 open question (c), still unresolved) as the extra anchors. No
    candidate -> museums_master only."""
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
    link/exhibition_url anchors, if any), every submitted source with its
    role, and the tool's verdict on the evidence's SHAPE for THIS candidate.
    That verdict is a plausibility check only -- URL structure and anchoring,
    never fetched, never confirms the same account/page actually controls
    both URLs or that its content supports treating the rows as duplicates.
    The duplicate-override judgment itself is the human editorial reviewer's,
    made before this batch item was ever submitted; this function only
    reports whether the evidence they recorded has an acceptable shape."""
    museum = (item.get("payload") or {}).get("museum")
    if official_urls is None:
        lines = ["  venue official URL: museums_master.json not available in this checkout"]
    elif official_urls.get(museum):
        lines = [f"  venue official URL (museums_master.json, museum={museum}): {official_urls[museum]}"]
    else:
        lines = [f"  venue official URL: official URL not found in museums_master.json for this venue ({museum})"]
    for _, label, url in official_anchors(museum, None, candidate):
        lines.append(f"  {label}: {url}")
    if official_urls and facebook_handle(official_urls.get(museum)):
        lines.append(f"  also treated as PLAUSIBLE official evidence (not independently verified): "
                     f"https://www.instagram.com/{facebook_handle(official_urls[museum])} (same handle as the "
                     "registered facebook page; owner decision 2 -- same handle is a plausibility signal, not "
                     "proof the same person/org controls both accounts)")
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
            lines.append("  override evidence: ACCEPTED as PLAUSIBLE (URL shape + anchoring only -- NOT fetched, "
                         "NOT proof of common ownership or matching content; relies on the human reviewer's own "
                         "editorial judgment already recorded in duplicate_review_confirmed before this item was "
                         "submitted)")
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
    """[] if the file doesn't exist; its "exhibitions" list if it does. Fails
    closed with a clear, specific diagnostic (naming the file and the actual
    read/parse error) rather than letting a raw JSONDecodeError/KeyError
    propagate uncaught, and rather than silently treating a present-but-
    unreadable file as if it had zero rows (3d hardening: a silent [] here
    would hide a real duplicate candidate instead of surfacing the problem)."""
    p = Path(path)
    if not p.exists():
        return []
    try:
        return json.loads(p.read_text(encoding="utf-8"))["exhibitions"]
    except (OSError, UnicodeError, ValueError, KeyError, TypeError) as e:
        raise RuntimeError(f"{p}: unreadable or malformed exhibitions file ({type(e).__name__}: {e})") from e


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

    def compute_binding():  # 3d: no bare IndexError if the merge commit added nothing under PENDING_DIR
        added = [p for p in _git(repo, "diff", "--name-only", "--diff-filter=A", f"{mc}^", mc, "--",
                                 proto.PENDING_DIR).stdout.splitlines() if p]
        if not added:
            raise proto.PayloadMismatch(f"merge commit {mc} added no file under {proto.PENDING_DIR}; cannot "
                                        "determine which file is the reviewed batch")
        path = added[0]
        blob = _git(repo, "rev-parse", f"{mc}:{path}").stdout.strip()
        if not blob:
            raise proto.PayloadMismatch(f"could not resolve a blob for {path} at {mc}")
        return {"batch_id": approval["batch_id"], "merge_commit": mc, "batch_path": path,
                "batch_blob": blob, "batch_sha256": approval["batch_sha256"], "items": len(items),
                "origin_main": _git(repo, "rev-parse", "origin/main").stdout.strip()}
    binding = check("batch_binding_computed", compute_binding)
    report["binding"] = binding
    if binding is None:
        return _finish(report)
    path, blob = binding["batch_path"], binding["batch_blob"]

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

    def scan_duplicates():  # 3d: a failure here must block, not crash preflight() or pass silently
        return (proto.duplicate_guard_report(items, manual, archive)
                + _registry_duplicates(items, records or [], approval["batch_id"]))
    duplicates = check("duplicate_candidates_scan", scan_duplicates)
    if duplicates is None:
        return _finish(report)
    report["duplicates"] = duplicates

    def load_file_rows():  # 3d: _rows() now fails closed with a clear diagnostic instead of a bare traceback
        return {"manual_exhibitions.json": _rows(manual), "archive.json": _rows(archive), "registry": records or []}
    file_rows = check("duplicate_source_files_readable", load_file_rows)
    if file_rows is None:
        return _finish(report)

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
    """Human-facing rendering of a preflight report. 3d: this itself must not
    raise -- it is used to show the user WHY something is blocked, so a crash
    here would replace a useful diagnostic with a more confusing one. Falls
    back to a raw-report dump, explicitly marked fail-closed, on any error."""
    try:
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
    except Exception as e:
        return (f"EDITORIAL PILOT PREFLIGHT render FAILED while formatting the report ({type(e).__name__}: {e}); "
                f"treat this as BLOCKED/fail-closed, not READY. Raw report for manual inspection: {report!r}")


# ------------------------------------------------------------ mint (scratch only)
def _real_layout_markers_found(path):
    """Reasons `path` looks like the real repository (or contains/is
    contained by it), or [] if none apply. Shared (3f) between the check on
    the primary mint target and the check on any REMOTE it pushes to, so a
    remote path can't escape real-repository-layout detection just because
    only the primary --repo argument was ever checked before."""
    reasons = []
    if path == CODE_ROOT:
        reasons.append("is the code checkout root")
    if CODE_ROOT.is_relative_to(path):
        reasons.append("contains the code checkout")
    if path.is_relative_to(CODE_ROOT):
        reasons.append("is inside the code checkout")
    reasons += [m for m in REAL_LAYOUT_MARKERS if (path / m).exists()]
    return reasons


def _require_disposable(repo):
    repo = Path(repo).resolve()
    reasons = _real_layout_markers_found(repo)
    if reasons:
        raise PilotRefused(f"mint target is the code checkout itself, or looks like the real repository layout "
                           f"({reasons}); scratch repos only")
    if not (repo / "registry.json").exists():
        raise PilotRefused("mint target has no scratch registry.json")
    # 5: an `insteadOf`/`pushInsteadOf` rewrite rule in THIS checkout's own local git config can
    # silently redirect a push to a completely different URL than whatever `git remote -v` reports
    # below, no matter how carefully that reported URL is checked -- refuse outright rather than try
    # to simulate every possible rewrite. Deliberately scoped to --local (this checkout's own
    # .git/config), not the user's ambient global/system config, which is not part of what this
    # scratch repo itself is declared to do.
    rewrites = _git(repo, "config", "--local", "--get-regexp", r"^url\..*\.(push)?insteadof$").stdout.strip()
    if rewrites:
        raise PilotRefused(f"mint target's local git config defines url.*.insteadOf/pushInsteadOf rewrite "
                           f"rule(s) ({rewrites!r}) that could silently redirect a push to a different URL "
                           "than the remote(s) checked below; scratch repos must have none")
    remotes = [l.split() for l in _git(repo, "remote", "-v").stdout.splitlines() if l.strip()]
    if not remotes:
        raise PilotRefused("mint target has no remote; nothing to mint against")
    for _, url, *_ in remotes:
        # 3f: reject anything that isn't an existing local directory path outright (no "://", no "@",
        # no "github" anywhere in the string -- catches both real remotes and anything trying to look
        # like one). `remotes` already contains BOTH the fetch and the push line for each remote (git
        # allows them to differ; `git remote -v` prints both separately), so both are checked here.
        if "://" in url or "@" in url or "github" in url.lower():
            raise PilotRefused(f"remote {url!r} is not a local disposable bare repository")
        # 5: a relative remote path is relative to the checkout git ran in (this `repo`), NOT to
        # whatever directory this process happens to have as its CWD -- resolve against `repo`
        # first, or a genuinely-fine relative remote could wrongly look like it doesn't exist (or,
        # worse, coincidentally resolve to some unrelated real directory under the process's CWD).
        remote_path = Path(url)
        if not remote_path.is_absolute():
            remote_path = repo / remote_path
        remote_path = remote_path.resolve()
        if not remote_path.is_dir():
            raise PilotRefused(f"remote {url!r} is not a local disposable bare repository")
        # 5: confirm the path actually IS a bare git repository -- not merely some directory (empty,
        # unrelated, or a non-bare checkout) that happens to sit there and would otherwise slip past
        # every check here just because its layout doesn't trip the real-layout markers below.
        is_bare = _git(remote_path, "rev-parse", "--is-bare-repository")
        if is_bare.returncode != 0 or is_bare.stdout.strip() != "true":
            raise PilotRefused(f"remote {url!r} does not resolve to a bare git repository; scratch repos only")
        reasons = _real_layout_markers_found(remote_path)
        if reasons:
            raise PilotRefused(f"remote {url!r} resolves to the code checkout itself, or to something that looks "
                               f"like the real repository layout ({reasons}); scratch repos only")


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
        # 3e: the push command itself failed/errored on every attempt, but that is NOT the same as
        # knowing whether it actually landed (a connection can drop after the server accepts the push
        # but before the client sees success). Read-only re-check origin/main -- never retry the push --
        # and report one of three DISTINCT, honestly-worded outcomes rather than assuming "nothing
        # pushed" by default.
        status, detail = _remote_mint_status(repo, report["binding"])
        batch_id = report["binding"]["batch_id"]
        if status == "absent":
            raise PilotRefused(f"push outcome CONFIRMED: nothing was pushed (origin/main shows no trace of this "
                               f"batch after re-fetching) after {max_attempts} attempts ({e}). Fail closed; safe "
                               "to retry later, the mint is idempotent.") from e
        if status == "inconsistent":
            raise RemoteRegistryInconsistent([f"origin/main registry violates the editorial invariant after a push "
                                              f"error ({e}): {detail}"]) from e
        if status == "present":
            # It actually landed despite the reported error -- this is success, not a failure to report.
            return {"status": "pushed", "attempts": max_attempts, "bases": None,
                    "exhibition_ids": [r["exhibition_id"] for r in detail], "binding": report["binding"]}
        raise PushOutcomeUnknown(
            f"push outcome UNKNOWN after {max_attempts} attempts ({e}): could not confirm from "
            f"origin/main whether this batch landed or not ({detail}). This is NOT the same as "
            "'nothing was pushed' -- do not assume either outcome, and do NOT retry "
            f"automatically. Next action: a human must manually check origin/main for batch_id={batch_id!r} "
            "and the push/network logs directly before deciding what to do next.") from e
    _verify_remote(repo, report["binding"], recs)
    return {"status": result["status"], "attempts": result["attempts"], "bases": result["bases"],
            "exhibition_ids": [r["exhibition_id"] for r in recs], "binding": report["binding"]}


class RemoteRegistryInconsistent(proto.EditorialConsistencyError):
    """origin/main was read successfully and its registry violates the editorial invariant. Distinct from
    PushOutcomeUnknown (which means we could NOT tell): here we can tell, and it is bad. Do not retry; a
    human must look at origin/main's registry.json."""


def _remote_mint_status(repo, binding):
    """Read-only, re-fetches and inspects origin/main for this batch_id.
    Returns (status, detail) where status is one of FOUR DISTINCT states
    (3e + the 6.1 scan) -- never raises, never pushes, never retries anything:

      "inconsistent" -- the registry WAS read, and it violates the editorial invariant (stamp <=>
                   `editorial:` id, well-formed stamps; see scan_editorial_consistency). A definite
                   finding about data we hold; deliberately NOT folded into "unknown".

      "absent"  -- confirmed: origin/main has no registry record for this
                   batch_id at all. Only returned after a clean, fully-
                   successful scan of the fetched registry records -- never
                   as a fallback for "we couldn't tell"; anything short of a
                   clean scan is "unknown" instead (see below).
      "present" -- confirmed: exactly the expected, consistent records are
                   there. detail is the list of registry records found.
      "unknown" -- the fetch/read itself failed, OR the fetched records
                   could not be validated (malformed/unexpected shape while
                   checking them), OR what IS there is partial or
                   inconsistent (can't tell safely). detail is a human-
                   readable reason. Callers must surface "unknown" as
                   unknown, not silently treat it as either "absent" or
                   "present"."""
    try:
        proto.git(repo, "fetch")
        reg = json.loads(proto.git(repo, "show", "origin/main:registry.json").stdout)["exhibitions"]
        manual = json.loads(proto.git(repo, "show", "origin/main:manual_exhibitions.json").stdout)["exhibitions"]
        shown = _git(repo, "show", "origin/main:archive.json")
        archived = json.loads(shown.stdout)["exhibitions"] if shown.returncode == 0 else []
    except Exception as e:  # fetch/read/parse failure itself is "unknown", never mistaken for "absent"
        return "unknown", f"could not re-read origin/main ({type(e).__name__}: {e})"
    try:
        # A clean fetch does not guarantee the records inside it have the expected shape (a
        # malformed/unexpected registry record, e.g. missing "editorial_approval", must not be
        # allowed to propagate out of this read-only, never-raises function -- and must not be
        # silently mistaken for "absent" either, since the batch_id WAS found, just not validated).
        try:
            proto.scan_registry_integrity(reg)  # editorial invariant + unique valid ids + unique create_request_id, BEFORE any per-batch reading
        except proto.EditorialConsistencyError as e:
            # We READ the registry fine and it is WRONG: a definite finding, not "could not tell".
            return "inconsistent", str(e)
        prefix = f"editorial:{binding['batch_id']}/"
        mine = [r for r in reg if str(r.get("create_request_id", "")).startswith(prefix)]
        if not mine:
            return "absent", "no registry record for this batch_id found on origin/main"
        published = [r.get("exhibition_id") for r in manual + archived]
        consistent = (len(mine) == binding["items"]
                      and all(r["editorial_approval"]["batch_sha256"] == binding["batch_sha256"] for r in mine)
                      and all(published.count(r["exhibition_id"]) == 1 for r in mine))
    except Exception as e:  # malformed/unexpected record shape while validating -- "unknown", not "absent"
        return "unknown", f"could not validate the fetched origin/main records ({type(e).__name__}: {e})"
    if consistent:
        return "present", mine
    return "unknown", (f"found {len(mine)}/{binding['items']} registry record(s) for this batch_id, but not "
                       "fully consistent with the expected binding or publication state")


def _verify_remote(repo, binding, recs):
    """After a push the mint() retry loop itself reported as successful,
    independently re-read origin/main (read-only) and require the EXACT
    expected result -- "present" and nothing else. Neither "unknown" nor
    "absent" here may be reported as "nothing was pushed": the retry loop
    already reported success, so an independent re-check that can't cleanly
    confirm it is an UNKNOWN outcome -- possibly a real problem, possibly a
    stale/racy read -- never a confirmed "nothing landed". A reported
    success is not trusted on the reporter's say-so alone, but a failure to
    re-confirm it is not trusted as a confirmed failure either."""
    status, detail = _remote_mint_status(repo, binding)
    ids = {r["exhibition_id"] for r in recs}
    if status == "present" and {r["exhibition_id"] for r in detail} == ids:
        return
    if status == "inconsistent":
        raise RemoteRegistryInconsistent([f"post-push verification found origin/main's registry inconsistent for "
                                          f"batch_id={binding['batch_id']!r}: {detail}"])
    raise PushOutcomeUnknown(
        f"post-push verification of origin/main did NOT confirm success (status={status}: {detail}) for "
        f"batch_id={binding['batch_id']!r}, even though the push attempt reported success. This does NOT mean "
        "nothing was pushed -- investigate before anything else by manually checking origin/main for "
        f"batch_id={binding['batch_id']!r}; do not assume either outcome, and do not retry automatically")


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
    except RemoteRegistryInconsistent as e:
        print(f"REGISTRY INCONSISTENT on origin/main (a definite finding, NOT an unknown outcome; do not retry): "
              f"{type(e).__name__}: {e}", file=sys.stderr)
        return 2
    except PushOutcomeUnknown as e:
        # Must be caught BEFORE the general ApprovalRejected handler below: this is specifically the
        # case where the push outcome could NOT be confirmed either way, so claiming "nothing pushed"
        # (the other handler's framing) would assert certainty this tool does not have.
        print(f"PUSH OUTCOME UNKNOWN (do NOT assume nothing was pushed): {type(e).__name__}: {e}", file=sys.stderr)
        return 2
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
