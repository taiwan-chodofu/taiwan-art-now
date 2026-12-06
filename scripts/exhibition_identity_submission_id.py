"""Dependency-free leaf module: submission_id grammar, validation, and
canonicalization (design doc section 2a point 1's "Namespace" bullet).

Extracted out of scripts/exhibition_identity_creation_evidence.py (round 5
review) so that scripts/exhibition_identity_reattachment_scan.py -- itself
a dependency-free leaf imported BY creation_evidence.py -- can perform full
submission_id shape validation too, instead of a second, shallower,
duplicated check. Moving this here (rather than having the scan import
directly from creation_evidence.py) is what avoids the import cycle: this
module imports nothing from either higher-level module, so both
creation_evidence.py and exhibition_identity_reattachment_scan.py can
import FROM here with the dependency graph staying one-way.

creation_evidence.py re-exports every name below unchanged (a plain
`from scripts.exhibition_identity_submission_id import (...)` makes each
name an attribute of that module too), so every existing caller doing
`from scripts.exhibition_identity_creation_evidence import
parse_submission_id` (etc.) keeps working with no change required on their
part."""
import re

# Closed, fixed namespace for submission-ID "kind" prefixes -- see design doc
# section 2a point 1's "Namespace" bullet. Not caller-chosen free text: a new
# source system requires its own explicit addition here, not an ad-hoc string.
SUBMISSION_KIND_ALLOWLIST = frozenset({"github_issue", "review_tool"})

# Canonical shape for a github_issue submission_id's reference: an optional
# leading "#" followed by one or more digits. Canonicalized to the bare
# digits (no "#") so "github_issue:151" and "github_issue:#151" -- two
# different-looking strings a human might type for the exact same real
# issue -- are recognized as identical evidence rather than two submission
# ids that could otherwise straddle the submission_id<->create_request_id
# bijection undetected. A full URL or any other shape is rejected rather
# than silently accepted.
_GITHUB_ISSUE_REFERENCE_PATTERN = re.compile(r"^#?(\d+)$")


class InvalidSubmissionIdError(ValueError):
    """Raised when a submission_id is not a string, is empty/whitespace-only,
    has no "<kind>:<reference>" colon shape, its kind prefix is not in
    SUBMISSION_KIND_ALLOWLIST, or (for kind="github_issue" specifically) its
    reference is not a canonical bare issue number, optionally prefixed with
    "#". Fail closed at request-shape time, before any registry read --
    mirrors build_add_mutate()'s own create_request_id well-formedness check
    (scripts/exhibition_identity_lifecycle.py)."""


def parse_submission_id(submission_id):
    """Validates, splits, and canonicalizes a submission_id into
    (kind, canonical_reference). Raises InvalidSubmissionIdError for
    anything malformed. Splits on the FIRST colon only -- a reference value
    is allowed to contain colons of its own (e.g. a hash-like opaque id);
    only the kind prefix is namespace-controlled. For kind="github_issue"
    specifically, the reference is additionally required to be a bare issue
    number (optionally "#"-prefixed) and is canonicalized to the bare digits
    -- "151" and "#151" both parse to ("github_issue", "151"), so the same
    real-world issue can never present as two different-looking submission
    ids that straddle the submission_id<->create_request_id bijection
    undetected. Other kinds (e.g. "review_tool") have no canonicalization
    applied beyond the generic non-empty check -- their reference shape is
    opaque to this registry."""
    if not isinstance(submission_id, str) or not submission_id.strip():
        raise InvalidSubmissionIdError(
            f"submission_id must be a non-empty, non-whitespace-only string, "
            f"got {submission_id!r}"
        )
    if ":" not in submission_id:
        raise InvalidSubmissionIdError(
            f"submission_id must have the shape \"<kind>:<reference>\", got "
            f"{submission_id!r} (no colon)"
        )
    kind, _, reference = submission_id.partition(":")
    if kind not in SUBMISSION_KIND_ALLOWLIST:
        raise InvalidSubmissionIdError(
            f"submission_id kind {kind!r} is not in the fixed allowlist "
            f"{sorted(SUBMISSION_KIND_ALLOWLIST)!r} -- a new source system "
            "requires its own explicit addition to SUBMISSION_KIND_ALLOWLIST, "
            "not an ad-hoc string"
        )
    reference = reference.strip()
    if not reference:
        raise InvalidSubmissionIdError(
            f"submission_id {submission_id!r} has an empty/whitespace-only "
            "reference after the kind prefix"
        )
    if kind == "github_issue":
        match = _GITHUB_ISSUE_REFERENCE_PATTERN.fullmatch(reference)
        if not match:
            raise InvalidSubmissionIdError(
                f"submission_id {submission_id!r} has kind 'github_issue' but "
                f"its reference {reference!r} is not a canonical bare issue "
                "number (optionally '#'-prefixed) -- a full URL or other shape "
                "is rejected rather than silently accepted, so two different-"
                "looking references can never collide on (or fail to collide "
                "on) the same real issue"
            )
        # Round 3 review: strip leading zeros too -- "007", "#007", and "7"
        # are three different-looking strings for the exact same real GitHub
        # issue number. str(int(...)) is safe here (no size limit, no locale/
        # float surprises) since the regex already proved `digits` is 1+
        # ASCII digit characters only.
        digits = match.group(1)
        reference = str(int(digits))
        if reference == "0":
            raise InvalidSubmissionIdError(
                f"submission_id {submission_id!r} has kind 'github_issue' but "
                f"its reference {digits!r} canonicalizes to issue number 0 -- "
                "GitHub issue numbers are always positive (1-based); 0 is "
                "never a valid real issue and is rejected rather than treated "
                "as if it could legitimately collide with anything"
            )
    return kind, reference


def canonicalize_submission_id(submission_id):
    """Convenience wrapper reconstructing the canonical "<kind>:<reference>"
    string from parse_submission_id()'s validated, canonicalized parts --
    this is the form build_add_mutate_with_evidence() uses for every
    downstream bijection/storage purpose, never the caller's original,
    possibly-non-canonical string."""
    kind, canonical_reference = parse_submission_id(submission_id)
    return f"{kind}:{canonical_reference}"
