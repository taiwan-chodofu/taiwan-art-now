"""Dependency-free leaf module: scans every record's reattachment_evidence
list (mechanism 3's persisted-evidence shape, see
scripts/exhibition_identity_mechanism3_reattach.py) for malformed entries
and for creation_event_id/approval_event_id/submission_id reuse, across the
WHOLE registry.

Used by BOTH scripts/exhibition_identity_mechanism3_reattach.py
(mechanism 3's own reattach path, checking its own new request against
this scan's maps) AND scripts/exhibition_identity_creation_evidence.py
(mechanism 1/2a's create path, so a NEW create can never silently reuse an
event id a PRIOR reattachment already consumed -- round 4 review: "Require
... global uniqueness across create AND reattach paths (including creation
events)"). Deliberately a leaf: imports nothing from either of those two
higher-level modules (only from the also-dependency-free
scripts.exhibition_identity_submission_id), so neither one importing this
module creates an import cycle (mechanism3_reattach.py already imports
one-way from creation_evidence.py; creation_evidence.py importing this
leaf, and mechanism3_reattach.py also importing this leaf, keeps that a
one-way dependency graph, not a cycle).

ROUND 5 REVIEW (relayed, independently re-verified against the actual code
before fixing -- all four confirmed real, not hypothetical), addressed in
this revision:
- "Role-specific maps still permit creation event reused as approval event
  or vice versa" -- the round-4 revision kept creation_event_id and
  approval_event_id in entirely separate dict namespaces, so the identical
  event_id string could be bound as a creation event for one submission AND
  an approval event for a different submission without either map ever
  comparing against the other. Fixed by building a single, unified
  `event_bindings` map covering BOTH roles -- an event_id now collides with
  itself (ReattachmentEvidenceConflictError) the moment it is reused under
  EITHER role, anywhere in the registry, regardless of which role it was
  first seen under.
- "Scan currently treats explicit null reattachment_evidence as absent" --
  `record.get("reattachment_evidence")` returning None cannot distinguish
  an absent key from a key explicitly present with value None; the prior
  revision's `if entries is None: continue` silently treated both the
  same. Fixed by checking key presence first (`"reattachment_evidence" in
  record`) -- an explicit null is now a malformed-shape error, not a
  silent no-op.
- "accepts colon-only/noncanonical submission IDs" -- the prior revision's
  `":" not in submission_id` check accepted a bare ":" (empty kind AND
  empty reference) and any non-canonical spelling (wrong kind, un-
  canonicalized github_issue reference). Fixed by running the exact same
  parse_submission_id() grammar build_reattach_mutate() itself enforces at
  write time -- this scan is no longer "shallower" than the writer it
  checks.
- "duplicate same-submission entries" -- the prior revision's conflict
  check only fired when a repeated submission_id's target DIFFERED from
  what was already recorded, silently tolerating the SAME submission_id
  appearing twice with a matching target. A legitimate writer
  (build_reattach_mutate()) never produces two persisted entries for one
  submission_id -- a replay is a no-op, never a second append -- so ANY
  repeat, consistent or not, is now corrupt/hand-edited data and raises."""
from scripts.exhibition_identity_submission_id import (
    InvalidSubmissionIdError,
    parse_submission_id,
)


class MalformedReattachmentEvidenceError(ValueError):
    """Raised when a record's reattachment_evidence field is explicitly
    present (even if its value is None -- an explicit null is never
    silently treated as if the key were simply absent) but not a list, or
    any entry on it is not a well-formed evidence dict (missing/wrong-typed
    submission_id, repo, creation_evidence, or approval_evidence, or a
    submission_id that does not pass parse_submission_id()'s own full
    canonical grammar) -- fails closed rather than silently skipping an
    entry (the original revision of this scan did exactly that), since a
    corrupt entry silently ignored here could hide a real event-id or
    submission-id collision from every uniqueness check that depends on
    this scan's output."""


class ReattachmentEvidenceConflictError(ValueError):
    """Raised when the registry's OWN existing reattachment_evidence
    entries already conflict with each other: the same submission_id
    appearing more than once (even with a matching target -- a legitimate
    writer never produces two persisted entries for one submission_id), or
    the same event_id bound, in EITHER role (creation or approval), to more
    than one submission/target, or reused across roles (an id that served
    as one entry's creation_event_id and a different entry's
    approval_evidence.event_id). This should be unreachable if every writer
    goes through build_reattach_mutate()'s own checks, but a corrupt/hand-
    edited registry must never be silently resolved by a scan that just
    keeps the last value it happened to see for a repeated key (the
    original revision of this scan's map-building did exactly that)."""


def scan_reattachment_events(records, *, expected_repo):
    """Returns a dict with three keys:
      - "submission_to_target": submission_id -> exhibition_id, one entry
        per submission_id (a repeat is itself a conflict -- see
        ReattachmentEvidenceConflictError -- so this map is never built
        from more than one occurrence per key).
      - "event_bindings": event_id -> {"role": "creation"|"approval",
        "submission_id": ..., "target": exhibition_id}, a SINGLE unified
        namespace covering both creation_event_id and approval_event_id
        values together -- the same event_id can never appear twice here
        under any combination of role/submission/target.
      - "event_to_submission": event_id -> submission_id, a flattened view
        of event_bindings for callers that only need "is this id already
        bound to some submission, regardless of role" (every one of this
        leaf's two callers wants exactly this for their own cross-path
        checks).
    Built from every record's reattachment_evidence list, NOT scoped to any
    particular caller's own new request. Raises
    MalformedReattachmentEvidenceError on a shape problem in any entry, or
    ReattachmentEvidenceConflictError if the registry's own existing
    entries already disagree with each other.

    expected_repo must be supplied explicitly by the caller (both of this
    function's two callers already import REGISTRY_REPO from
    scripts.exhibition_identity_creation_evidence and pass it through) --
    this leaf module deliberately does not hardcode or duplicate that
    constant itself."""
    submission_to_target = {}
    event_bindings = {}

    for record in records:
        exhibition_id = record.get("exhibition_id")
        if "reattachment_evidence" not in record:
            continue
        entries = record["reattachment_evidence"]
        if not isinstance(entries, list):
            raise MalformedReattachmentEvidenceError(
                f"record {exhibition_id!r} has a non-list "
                f"reattachment_evidence field: {entries!r}"
            )
        for entry in entries:
            if not isinstance(entry, dict):
                raise MalformedReattachmentEvidenceError(
                    f"record {exhibition_id!r} has a reattachment_evidence "
                    f"entry that is not a dict: {entry!r}"
                )
            submission_id = entry.get("submission_id")
            if not isinstance(submission_id, str):
                raise MalformedReattachmentEvidenceError(
                    f"record {exhibition_id!r} has a reattachment_evidence "
                    f"entry with a malformed submission_id: {submission_id!r}"
                )
            try:
                parsed_kind, parsed_reference = parse_submission_id(submission_id)
                canonical_submission_id = f"{parsed_kind}:{parsed_reference}"
            except InvalidSubmissionIdError as exc:
                raise MalformedReattachmentEvidenceError(
                    f"record {exhibition_id!r} has a reattachment_evidence "
                    f"entry with a malformed submission_id: {submission_id!r} "
                    f"({exc})"
                ) from exc
            if canonical_submission_id != submission_id:
                raise MalformedReattachmentEvidenceError(
                    f"record {exhibition_id!r} has a reattachment_evidence "
                    f"entry with a non-canonical submission_id: "
                    f"{submission_id!r} (canonical form is "
                    f"{canonical_submission_id!r}) -- persisted evidence must "
                    "already be in canonical form; a writer presenting a "
                    "differently-spelled equivalent is corrupt/hand-edited, "
                    "not merely informal"
                )
            if entry.get("repo") != expected_repo:
                raise MalformedReattachmentEvidenceError(
                    f"record {exhibition_id!r} has a reattachment_evidence "
                    f"entry for submission_id={submission_id!r} with "
                    f"repo={entry.get('repo')!r}, not {expected_repo!r}"
                )
            creation_evidence = entry.get("creation_evidence")
            creation_event_id = (
                creation_evidence.get("creation_event_id")
                if isinstance(creation_evidence, dict) else None
            )
            if not isinstance(creation_event_id, str) or not creation_event_id:
                raise MalformedReattachmentEvidenceError(
                    f"record {exhibition_id!r} has a reattachment_evidence "
                    f"entry for submission_id={submission_id!r} with a "
                    f"malformed creation_evidence block: {creation_evidence!r}"
                )
            approval_evidence = entry.get("approval_evidence")
            approval_event_id = (
                approval_evidence.get("event_id")
                if isinstance(approval_evidence, dict) else None
            )
            if not isinstance(approval_event_id, str) or not approval_event_id:
                raise MalformedReattachmentEvidenceError(
                    f"record {exhibition_id!r} has a reattachment_evidence "
                    f"entry for submission_id={submission_id!r} with a "
                    f"malformed approval_evidence block: {approval_evidence!r}"
                )

            if submission_id in submission_to_target:
                raise ReattachmentEvidenceConflictError(
                    f"submission_id={submission_id!r} appears in more than "
                    "one reattachment_evidence entry (already bound to "
                    f"{submission_to_target[submission_id]!r}, now also seen "
                    f"for {exhibition_id!r}) -- a legitimate writer never "
                    "persists two entries for the same submission_id, so any "
                    "repeat, even with a matching target, is corrupt/hand-"
                    "edited data"
                )
            submission_to_target[submission_id] = exhibition_id

            for event_id, role in ((creation_event_id, "creation"), (approval_event_id, "approval")):
                if event_id in event_bindings:
                    existing = event_bindings[event_id]
                    raise ReattachmentEvidenceConflictError(
                        f"event_id={event_id!r} is already bound as "
                        f"{existing['role']} evidence for submission_id="
                        f"{existing['submission_id']!r} (target="
                        f"{existing['target']!r}) -- cannot also bind it as "
                        f"{role} evidence for submission_id={submission_id!r} "
                        f"(target={exhibition_id!r}); the same real-world "
                        "event can never serve two different roles or two "
                        "different submissions, anywhere in the registry"
                    )
                event_bindings[event_id] = {
                    "role": role, "submission_id": submission_id, "target": exhibition_id,
                }

    return {
        "submission_to_target": submission_to_target,
        "event_bindings": event_bindings,
        "event_to_submission": {eid: b["submission_id"] for eid, b in event_bindings.items()},
    }
