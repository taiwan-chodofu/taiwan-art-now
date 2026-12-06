"""Dependency-free leaf module: scans every record's reattachment_evidence
list (mechanism 3's persisted-evidence shape, see
scripts/exhibition_identity_mechanism3_reattach.py) for malformed entries
and for creation_event_id/approval_event_id/submission_id reuse, across the
WHOLE registry.

Used by BOTH scripts/exhibition_identity_mechanism3_reattach.py
(mechanism 3's own reattach path, checking its own new request against
this scan's maps) AND scripts/exhibition_identity_creation_evidence.py
(mechanism 1/2a's create path, so a NEW create can never silently reuse an
event id a PRIOR reattachment already consumed -- ChatGPT's round-4 review:
"Require ... global uniqueness across create AND reattach paths (including
creation events)"). Deliberately a leaf: imports nothing from either of
those two modules, so neither one importing this module creates an import
cycle (mechanism3_reattach.py already imports one-way from
creation_evidence.py; creation_evidence.py importing this leaf, and
mechanism3_reattach.py also importing this leaf, keeps that a one-way
dependency graph, not a cycle).

Shallow by design: a reattachment_evidence entry's submission_id full
canonical shape (scripts.exhibition_identity_creation_evidence.
parse_submission_id's exact grammar) is already enforced, once, at write
time, by build_reattach_mutate() before any entry is ever persisted -- this
scan only needs to catch a HAND-EDITED/CORRUPT entry (wrong type, missing
key, or a submission_id that does not even look like "<kind>:<reference>"),
not re-run full canonicalization. A record failing even this shallow check
could not have been produced by this module's own writer and is treated as
corrupt, same posture as
scripts.exhibition_identity_creation_evidence._scan_registry_for_malformed_submission_evidence
takes for the create path's own evidence shape."""


class MalformedReattachmentEvidenceError(ValueError):
    """Raised when a record's reattachment_evidence field is present but
    not a list, or any entry on it is not a well-formed evidence dict
    (missing/wrong-typed submission_id, repo, creation_evidence, or
    approval_evidence) -- fails closed rather than silently skipping an
    entry (the prior revision of this scan did exactly that), since a
    corrupt entry silently ignored here could hide a real event-id or
    submission-id collision from every uniqueness check that depends on
    this scan's output."""


class ReattachmentEvidenceConflictError(ValueError):
    """Raised when the registry's OWN existing reattachment_evidence
    entries already conflict with each other -- the same submission_id,
    creation_event_id, or approval_event_id bound, purely by scanning
    current persisted state, to two different targets or two different
    submission_ids. This should be unreachable if every writer goes
    through build_reattach_mutate()'s own checks, but a corrupt/hand-edited
    registry must never be silently resolved by a scan that just keeps the
    last value it happened to see for a repeated key (the prior revision of
    this scan's map-building did exactly that)."""


def scan_reattachment_events(records, *, expected_repo):
    """Returns a dict with five keys -- "creation_event_to_submission",
    "approval_event_to_submission", "creation_event_to_target",
    "approval_event_to_target", "submission_to_target" -- built from every
    record's reattachment_evidence list, NOT scoped to any particular
    caller's own new request. Raises MalformedReattachmentEvidenceError on
    a shape problem in any entry, or ReattachmentEvidenceConflictError if
    the registry's own existing entries already disagree with each other.

    expected_repo must be supplied explicitly by the caller (both of this
    function's two callers already import REGISTRY_REPO from
    scripts.exhibition_identity_creation_evidence and pass it through) --
    this leaf module deliberately does not hardcode or duplicate that
    constant itself."""
    creation_event_to_submission = {}
    approval_event_to_submission = {}
    creation_event_to_target = {}
    approval_event_to_target = {}
    submission_to_target = {}

    for record in records:
        exhibition_id = record.get("exhibition_id")
        entries = record.get("reattachment_evidence")
        if entries is None:
            continue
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
            if not isinstance(submission_id, str) or ":" not in submission_id:
                raise MalformedReattachmentEvidenceError(
                    f"record {exhibition_id!r} has a reattachment_evidence "
                    f"entry with a malformed submission_id: {submission_id!r}"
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

            if submission_id in submission_to_target and submission_to_target[submission_id] != exhibition_id:
                raise ReattachmentEvidenceConflictError(
                    f"submission_id={submission_id!r} is bound, in the "
                    f"registry, to more than one target: "
                    f"{submission_to_target[submission_id]!r} and {exhibition_id!r}"
                )
            submission_to_target[submission_id] = exhibition_id

            if creation_event_id in creation_event_to_submission and creation_event_to_submission[creation_event_id] != submission_id:
                raise ReattachmentEvidenceConflictError(
                    f"creation_event_id={creation_event_id!r} is bound, in "
                    f"the registry, to more than one submission_id: "
                    f"{creation_event_to_submission[creation_event_id]!r} and "
                    f"{submission_id!r}"
                )
            creation_event_to_submission[creation_event_id] = submission_id
            creation_event_to_target[creation_event_id] = exhibition_id

            if approval_event_id in approval_event_to_submission and approval_event_to_submission[approval_event_id] != submission_id:
                raise ReattachmentEvidenceConflictError(
                    f"approval_event_id={approval_event_id!r} is bound, in "
                    f"the registry, to more than one submission_id: "
                    f"{approval_event_to_submission[approval_event_id]!r} and "
                    f"{submission_id!r}"
                )
            approval_event_to_submission[approval_event_id] = submission_id
            approval_event_to_target[approval_event_id] = exhibition_id

    return {
        "creation_event_to_submission": creation_event_to_submission,
        "approval_event_to_submission": approval_event_to_submission,
        "creation_event_to_target": creation_event_to_target,
        "approval_event_to_target": approval_event_to_target,
        "submission_to_target": submission_to_target,
    }
