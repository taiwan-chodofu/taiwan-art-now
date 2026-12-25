"""Scratch-only implementation of docs/exhibition-identity-idempotency-design-
proposal.md's mechanism 2a (durable creation evidence as the sole create gate)
and mechanism 2b (stripped-ID / resemblance detection, informational only).

FENCED FROM PRODUCTION, same class as scripts/exhibition_identity_lifecycle.py's
own legacy/safe paths: every path in this module is proven only against
disposable scratch bare-git repos in this project's own tests (see
tests/test_exhibition_identity_creation_evidence.py). None of it writes the
real exhibition_identity_registry.json, is reachable from any registered
route, or runs under any production cron/workflow. Promoting any of it to a
real production writer requires its own separate, explicit owner review and
approval -- nothing here pre-authorizes that. No backfill: this module never
retroactively assigns evidence or an exhibition_id to any existing row.

This module deliberately composes mechanism 1's existing, already-reviewed
create path (build_add_mutate()) rather than reimplementing idempotency --
the evidence gate below runs strictly BEFORE delegating to it, and never
duplicates its create_request_id/fingerprint bookkeeping or its orphan scan.

REVIEW ROUND 2 (PR #157 HOLD), addressed in this revision: a GitHub-authenticated
"User" actor type does not, by itself, prove a human directly performed the
approving action -- a connector/app can post an API call attributed to that
same User account (this is exactly how a review-automation connector acting
as the repo owner's own account looks from the API), so actor type alone was
an insufficient trust signal. Fixed by requiring an explicit, declared
`performed_via_app` fact on every approval (never defaulted, never inferred)
checked against a fixed, non-caller-supplied trusted-attribution policy
(_TRUSTED_APP_ATTRIBUTIONS); by binding the approval to an immutable
`event_id` distinct from whatever event created the submission, rather than
trusting two arbitrary, caller-chosen action-kind strings to prove two
distinct real-world events happened; by binding the approval explicitly to
THIS exact submission_id/repo/create_request_id tuple (previously only the
content fingerprint was bound); by requiring an explicit literal `decision`
field and a recognized `policy_id` (reject unknown provenance); by freezing
`fields`/`approval`/`duplicate_resolution` via deep copy before any
validation runs, so a caller cannot mutate them between validation and the
returned closure's later execution; by binding mechanism 2b's human
duplicate_resolution to the exact candidate record ids and a registry
snapshot hash the reviewer actually looked at, invalidating it if either has
moved by the time the closure actually runs; by making the `actually_duplicate`
resolution block minting UNCONDITIONALLY rather than only when fresh
detection still happens to agree (the exact bug the review caught: the
original code skipped that check entirely whenever label was None); by
persisting a durable approval-evidence snapshot onto the minted record
itself, not only submission_id/repo; by extending the whole-registry
integrity scan to validate every existing record's submission_id/repo
well-formedness (not merely bijection-level duplication, which only ever
catches two conflicting VALUES, not one malformed one); and by canonicalizing
github_issue references to bare digits so "151" and "#151" are recognized as
the same real-world evidence rather than two different-looking submission_ids
that could otherwise straddle the bijection guarantee undetected. Mechanism 3
(stripped-ID re-mint) remains entirely separate and unimplemented -- none of
this closes that gap, same as every prior revision of this module.

REVIEW ROUND 3, addressed in this revision: (1) the `approval` dict passed to
build_add_mutate_with_evidence() was, until now, entirely caller-constructed
-- round 2 validated its SHAPE and internal consistency thoroughly, but
nothing independently verified that its identity-provenance claims
(authenticated_actor, authenticated_actor_type, performed_via_app) actually
came from GitHub's own API rather than a caller simply asserting them.
Addressed by adding retrieve_verified_event()/ingest_verified_approval_event()
as the sanctioned trusted-ingestion boundary: a `source` lookup, independent
of the caller's own claims, is the only place those three facts may come
from; a missing/unknown performed_via_app in the verified record fails
closed rather than being treated as None ("do not assume null app proves
human"). build_add_mutate_with_evidence()'s own signature is unchanged, so
existing tests that hand-construct `approval` to exercise one broken field
at a time keep working unmodified. (2) The duplicate_resolution staleness
checks (StaleDuplicateResolutionError) were previously nested entirely
inside `if label is not None:`, so a confirmed_new decision bound to a past
candidate_ids/registry_snapshot_hash was never re-validated at all the
moment live detection stopped finding any resemblance -- the exact "stale
confirmed_new even when current resemblance disappears" gap the review
named. Fixed by running both checks whenever duplicate_resolution is
supplied, regardless of the current label. (3) github_issue reference
canonicalization stripped a leading "#" but not leading zeros -- "007" and
"7" previously canonicalized to two different-looking reference strings for
the exact same real issue. Fixed in parse_submission_id() via
str(int(digits)); canonicalizing to "0" (never a valid positive GitHub issue
number) is itself now rejected. (4) Nothing previously stopped the exact
same creation_event_id or approval.event_id from being reused across two
unrelated create_request_ids/submission_ids -- SelfApprovalActionError only
ever checked an event against the OTHER event in the SAME request, never
against every other request's events in the registry. Fixed by persisting
creation_evidence (creation_event_id, creation_action_kind) onto every
minted record (previously validated but never stored) alongside the
already-persisted approval_evidence, and adding
_scan_for_approval_event_id_reuse()/ApprovalEventReuseError, checked the
same whole-registry, not-scoped-to-the-current-request way as every other
integrity scan in this module. (5) When a confirmed_new duplicate_resolution
was actually consulted, its own candidate_ids/registry_snapshot_hash are now
also persisted onto the minted record as duplicate_resolution_evidence, for
the same "persist the decision, not merely that create proceeded" reason
approval_evidence was already persisted in round 2. Mechanism 3 (stripped-ID
re-mint / pending_review reattachment) remains its own separate,
unimplemented track -- none of the above closes that gap.

REVIEW ROUND 5, addressed in this revision: (1) _scan_for_approval_event_id_reuse()
and scripts.exhibition_identity_reattachment_scan.scan_reattachment_events()
each kept creation-event and approval-event ids in separate, role-specific
dict namespaces that never compared against each other, so the identical
event_id string could be bound as a creation event for one
request/submission AND an approval event for a different one, undetected.
Fixed by unifying both roles into a single `event_bindings`/
`event_to_request` (this module) and `event_bindings`/`event_to_submission`
(the reattachment leaf) namespace in each function, so any reuse under
either role, by either path, collides in the same namespace and raises.
Extended with a new "cross-path submission reuse" check in both directions
(a submission_id already consumed by a create can never also be
reattached, and vice versa), using scan_reattachment_events()'s own
`submission_to_target` map and this module's own
`_scan_for_submission_bijection_violations()` map respectively. (2)-(4),
in scripts.exhibition_identity_reattachment_scan.scan_reattachment_events()
specifically: an explicit null `reattachment_evidence` was silently treated
as if the key were absent; a submission_id was validated only with a bare
":" membership check, accepting colon-only and non-canonical
(un-canonicalized github_issue reference) spellings a legitimate writer
would never persist; and a repeated, byte-for-byte-IDENTICAL
submission_id entry was silently tolerated as if it were not a conflict,
even though a legitimate writer (build_reattach_mutate()) never persists
two entries for the same submission_id. All three fixed by validating the
full persisted shape against the same grammar the writer itself enforces
(moving parse_submission_id()/canonicalize_submission_id() out to the new,
genuinely dependency-free scripts.exhibition_identity_submission_id leaf so
the reattachment-scan leaf can perform this validation without creating an
import cycle), and by treating ANY repeat of a submission_id as a conflict,
not only a repeat with a differing target. (5) A create replay (same
submission_id + create_request_id resubmitted) was accepted purely on the
strength of build_add_mutate()'s own mechanism-1 fingerprint-equality
replay check, with no comparison of THIS gate's own persisted evidence at
all -- unlike build_reattach_mutate()'s existing, symmetric
ReplayEvidenceMismatchError. Fixed by adding
CreateReplayEvidenceMismatchError: a replay's creation_evidence and
approval_evidence must now exactly match what this submission_id already
persisted; duplicate_resolution_evidence is compared only when THIS call
actually resupplies a duplicate_resolution (resupplying a DIFFERENT one is
a mismatch, but OMITTING it on replay remains the established, deliberate
idempotency no-op -- see test_replay_never_re_triggers_detection). (6) A
confirmed_new duplicate_resolution's candidate_ids/registry_snapshot_hash
were bare caller-asserted values with no independent retrieval step behind
them, unlike build_reattach_mutate()'s existing, symmetric
verified_candidate_ids/verified_registry_snapshot_hash requirement for
reattachment approvals. Fixed by adding
retrieve_verified_confirmed_new_decision()/
ingest_verified_confirmed_new_approval_event() as the sanctioned
trusted-ingestion boundary for this content (mirroring
retrieve_verified_event()/ingest_verified_approval_event()'s own pattern
for the three identity-provenance facts), and requiring
approval.verified_duplicate_resolution/verified_candidate_ids/
verified_registry_snapshot_hash to be present and exactly match this
call's own duplicate_resolution whenever one is consulted and reaches the
mint path (staleness checks against the live registry, which run first,
are unaffected).

TRUST BOUNDARY IS STILL SYNTHETIC, NOT PRODUCTION (round 5 review: "do not
endlessly simulate trust ... document caller dict/source as synthetic
only"): every `source` dict accepted by retrieve_verified_event(),
retrieve_verified_confirmed_new_decision(), and (in
scripts.exhibition_identity_mechanism3_reattach)
retrieve_verified_reattachment_decision() is, in this scratch/research
module, a plain caller-constructed Python dict -- there is no real
independent system of record (e.g. GitHub's own Events/Audit Log API)
behind any of them, and no cryptographic non-repudiation is claimed or
implied anywhere in this pipeline. What this layering DOES guarantee is
purely architectural: build_add_mutate_with_evidence() and
build_reattach_mutate() never accept these identity/decision facts as bare
assertions sitting directly on the `approval` dict with no retrieval step
at all -- every one of them must flow through the one designated
ingest_verified_*() function for its category. Wiring any of this up to a
REAL production trust boundary (an actual GitHub App/connector, a real
Events/Audit Log API, genuine non-repudiation) is explicitly OUT OF SCOPE
for this round and is NOT pre-authorized by anything in this module or its
tests -- it requires its own separate, future, explicitly owner-approved
acceptance gate (its own review, its own sign-off, before any such
integration is wired in), exactly like every other "promote to production"
boundary this module's docstring already names above. No such integration
exists anywhere in this codebase today.

REVIEW ROUND 6, addressed in this revision: the owner's independent review
of round 5 fed a fabricated `duplicate_resolution_evidence` directly into
_scan_registry_for_malformed_duplicate_resolution_evidence() -- a
non-existent `candidate_ids` entry and a nonsense `registry_snapshot_hash`
-- and it passed with no exception. The function validated SHAPE only
(resolution is one of two literals, candidate_ids is a non-empty list of
non-empty strings, registry_snapshot_hash is a non-empty string); it never
checked that either claim corresponded to anything that was ever real.
Fixed by recognizing that this registry's own records list is, by
construction, append-only for every record this gate itself mints (see
build_add_mutate() itself, and `minted_fresh = len(new_records) ==
before_count + 1` above) -- so for any record at list position `index`,
`records[:index]` IS an authenticated historical snapshot: the exact
registry state that genuinely existed immediately before that record was
appended, independent of and not deducible from anything the record's own
evidence dict claims. This is exactly the state
build_add_mutate_with_evidence()'s own mutate() closure checked
`duplicate_resolution["registry_snapshot_hash"]` and candidate_ids against
at the moment it verified and minted that record (see the
StaleDuplicateResolutionError handling above) -- the scan now simply
re-derives that same historical reference point from the registry's own
real data, rather than trusting the caller's claim about what it was.
Three distinct, independently-tested failure modes are now raised, never
merely MalformedDuplicateResolutionEvidenceError's shape check:
  - ForgedDuplicateResolutionEvidenceError: the persisted candidate_ids/
    registry_snapshot_hash do not match `records[:index]` for this
    record's own true position, AND do not match any OTHER position in
    the registry either -- this evidence was never genuinely computed
    against any real historical state this registry actually passed
    through. This is the exact round-6 exploit case.
  - StaleDuplicateResolutionEvidenceError: the persisted payload DOES
    match some OTHER position's real historical snapshot, just not this
    record's own -- evidence that was once real somewhere in this
    registry's history but does not authenticate the record it is
    attached to.
  - ConflictingDuplicateResolutionEvidenceError: the exact same
    (candidate_ids, registry_snapshot_hash) payload is persisted on two
    DIFFERENT records -- a single real historical snapshot can only ever
    have authenticated the one record whose append it genuinely preceded;
    the same payload legitimately backing two different records is
    impossible and must never be silently accepted as if it were.
Deliberately NOT a new parameter on any public function and NOT a new
persisted ledger file -- this reuses the registry's own existing ordering
as the historical record, so every pre-existing caller of
build_add_mutate_with_evidence() and
_scan_registry_for_malformed_duplicate_resolution_evidence() keeps working
unmodified; only a record whose persisted evidence does not authenticate
against real history now (correctly) fails where it previously (wrongly)
passed. Known limitation, same honest-scope discipline as every prior
round's own documented limitation: this reasoning depends on this
registry's records list staying append-ordered for every record this gate
mints (true for every writer in this codebase today); a hypothetical
future writer that reorders or rewrites the records list in place after
the fact would invalidate the position-based historical reference this
check relies on -- closing THAT gap is its own separate, future concern,
not something round 6 claims to address."""
import copy
import hashlib
import json

from scripts.exhibition_identity_lifecycle import (
    _fingerprint_fields,
    _scan_for_orphaned_idempotency_fields,
    build_add_mutate,
)
from scripts.exhibition_identity_reattachment_scan import scan_reattachment_events
from scripts.exhibition_identity_submission_id import (
    SUBMISSION_KIND_ALLOWLIST,
    InvalidSubmissionIdError,
    canonicalize_submission_id,
    parse_submission_id,
)

_TRUSTED_ACTOR_TYPES = frozenset({"User"})

# Trusted app-attribution policy, fixed at module level -- NOT a per-call
# argument, deliberately. GitHub reports authenticated_actor_type="User" for
# an API action performed via an installation/OAuth token on that user's
# behalf just as readily as for a human's own direct web-UI click; a
# connector/automation acting "as" the repo owner's own account is
# indistinguishable from a genuine human click by actor type alone. None
# (meaning the approving action's own API record declares no app/connector
# performed it -- a direct authenticated-User action) is the only value this
# gate currently trusts as equivalent to "a human reviewer acted". Trusting
# any specific named app/connector as an acceptable proxy for a human
# reviewer requires its own separate, explicit, owner-reviewed addition here
# -- never a caller-supplied value, which would let any caller simply assert
# its own app is trusted.
_TRUSTED_APP_ATTRIBUTIONS = frozenset({None})

# Fixed, recognized approval-policy identifiers. An approval naming a
# `policy_id` this gate does not recognize is rejected outright -- "reject
# unknown provenance" rather than silently accepting whatever policy name a
# caller happens to supply, which would make the policy check meaningless.
_KNOWN_POLICY_IDS = frozenset({"owner_v1"})

_REQUIRED_APPROVAL_DECISION = "approve"

# Repo-scoping (explicit, not merely assumed because this project happens to
# have only one repo today): a submission_id's "<kind>:<reference>" shape
# (design doc section 2a point 1) is, by itself, ambiguous across repos for
# kind="github_issue" -- issue #151 is not a globally unique identifier, only
# a per-repo one. REGISTRY_REPO is validated as its own explicit, separate
# fact on every piece of evidence (not folded into submission_id's own
# string, which must stay exactly the "<kind>:<reference>" shape the
# already-merged design doc specifies) -- so a reference copied from a
# different repo's issue tracker, or evidence intended for a future second
# repo this registry does not represent, is rejected rather than silently
# accepted as if repo were a don't-care dimension.
REGISTRY_REPO = "taiwan-chodofu/taiwan-art-now"


class SubmissionNotRepoScopedError(ValueError):
    """Raised when a piece of submission evidence's `repo` field is missing
    or does not equal REGISTRY_REPO -- repo-scoping is validated as its own
    explicit fact, independent of submission_id's own "<kind>:<reference>"
    shape, so a reference that happens to look well-formed but was actually
    minted for (or copied from) a different repo's issue tracker is never
    silently accepted as if it belonged to this registry. Also raised by the
    whole-registry integrity scan when an EXISTING record's own repo field
    is malformed or mismatched, not only for the current request's own repo
    argument."""


class UntrustedApprovalSourceError(ValueError):
    """Raised when an approval record fails any of the trusted-approval-
    source checks from design doc section 2a point 1, extended per PR #157's
    review: approved_by/authenticated_actor missing or not a string, the
    authenticated actor is not type "User" (a bot/automated actor can never
    satisfy the human-reviewer requirement), approved_by does not match
    authenticated_actor, authenticated_actor is not a member of the
    caller-supplied reviewer_allowlist, reviewer_allowlist is not itself a
    frozen (immutable) policy object, the approval's own performed_via_app
    fact is absent or not in the fixed _TRUSTED_APP_ATTRIBUTIONS set (an app/
    connector acted on the user's behalf, which this gate does not currently
    trust as equivalent to a direct human action), the approval's event_id
    is missing/non-string, the approval's policy_id is not a recognized,
    fixed policy, the approval's decision is not the required literal
    "approve", or the approval is not explicitly bound (via
    bound_submission_id/bound_repo/bound_create_request_id) to the exact
    submission_id/repo/create_request_id of the request currently being
    evaluated."""


class UnverifiedEventRetrievalError(ValueError):
    """Raised by retrieve_verified_event() / ingest_verified_approval_event()
    (round 3 review: "design trusted ingestion boundary ... with verified
    immutable event retrieval") when the requested event_id has no
    corresponding record in the trusted `source` lookup, `source` itself is
    not a dict, the retrieved record is not a dict, or that record is
    missing any of the fixed set of identity-provenance fields this
    boundary requires (authenticated_actor, authenticated_actor_type, or
    the performed_via_app key itself). Fails closed on every dimension: an
    event_id this boundary cannot independently verify, or a verified
    record that is simply silent about one of these facts, is never treated
    as if it carried a safe-looking default -- in particular, a missing
    performed_via_app key is NEVER treated as None/"no app", which is
    exactly the "unknown attribution must not be assumed to prove a human
    acted" gap round 3's review named."""


class SelfApprovalActionError(ValueError):
    """Raised when the approval cannot be proven to be a distinct event from
    whatever action created the submission. Two checks, both required:
    (1) approval.event_id must differ from the request's creation_event_id
    -- this is the authoritative check, since two different, arbitrary,
    caller-chosen action-kind STRINGS do not themselves prove two distinct
    real-world approval EVENTS occurred (the exact gap PR #157's review
    flagged); (2) as a secondary, defense-in-depth signal, the approval's own
    action_kind must also differ from creation_action_kind. Per the design
    doc's "Owner self-submission review policy" clarification, identity-based
    separation (different accounts) is not required for a single-maintainer
    project, but act-based separation always is: approval must be a
    distinct, deliberate action, separate from whatever action brought the
    submission into existence, even when the same person performs both."""


class SubmissionEvidenceFingerprintMismatchError(ValueError):
    """Raised when the approval's payload_fingerprint does not match
    _fingerprint_fields(fields) for the create request currently being
    evaluated -- the approval was bound to different content than what is
    being created now, so the binding is broken and this must fail closed
    rather than proceed on a stale approval (design doc section 2a point
    1's "bound to the exact payload" requirement)."""


class SubmissionBijectionConflictError(ValueError):
    """Raised when the strict one-to-one mapping between submission_id and
    create_request_id (design doc section 2a point 1's "One-to-one mapping
    to create_request_id") would be violated: this submission_id is already
    bound, anywhere in the registry, to a DIFFERENT create_request_id; or
    this create_request_id is already bound to a DIFFERENT submission_id.
    Also raised by the whole-registry integrity scan when an existing
    record's own submission_id is malformed (fails parse_submission_id()),
    which is a distinct failure mode from a merely-duplicated/conflicting
    value -- a corrupt/hand-edited registry must never be silently resolved
    either way. Never silently picks a side or overwrites the earlier
    binding -- routes to the same fail-closed outcome as ambiguous evidence,
    per design doc section 2a point 6 ("Conflict... must fail closed... a
    human must determine whether this is a genuine attempted reuse")."""


class MalformedCreationEvidenceError(ValueError):
    """Round 5 final-check review: "validate remaining persisted evidence
    fields" -- _scan_for_approval_event_id_reuse() previously extracted
    creation_evidence.creation_event_id / approval_evidence.event_id with
    `.get()` and treated anything other than None (including a malformed,
    non-string, or empty-string value sitting on an otherwise-present
    evidence block) the same as a well-formed id, silently passing it
    through to every uniqueness check downstream. This is the exact
    asymmetry scripts.exhibition_identity_reattachment_scan's own
    scan_reattachment_events() does NOT have for the reattach path (it
    already requires `isinstance(..., str) and truthy` for both event ids,
    raising MalformedReattachmentEvidenceError otherwise) -- the create
    path's whole-registry scan must hold persisted evidence to the same
    shape rigor as the reattach path's, since _reject_existing_cross_path_conflicts()
    now compares the two paths' maps directly against each other and a
    malformed-but-silently-accepted id on one side could otherwise produce
    a false-negative there too."""


class ApprovalEventReuseError(ValueError):
    """Round 3 review ("prevent event reuse across requests"): raised when
    either creation_event_id or approval.event_id for THIS request already
    appears, anywhere in the registry, bound to a DIFFERENT
    create_request_id. Two different-looking submission_ids proving two
    distinct create_request_ids does not, by itself, prove two distinct
    real-world creation/approval EVENTS occurred -- a caller (malicious or
    merely buggy) could otherwise replay the exact same underlying
    GitHub-reported event_id across multiple fabricated submissions, each
    with its own submission_id/create_request_id, and have each one pass
    SelfApprovalActionError's own distinctness check purely because this
    request's OWN creation_event_id/approval.event_id pair differs from each
    other -- without this scan, nothing stops the SAME already-consumed
    event from being presented again for an entirely different, unrelated
    create. This is the same whole-registry, NOT-scoped-to-the-current-
    request discipline as every other integrity scan in this module."""


class DuplicateResolutionRequiredError(ValueError):
    """Raised when mechanism 2b's detection flags a fresh submission as a
    likely duplicate (exact or fuzzy match) and the caller did not supply
    an explicit duplicate_resolution. Per design doc section 2b point 3,
    there is no default/implicit third outcome -- an unrecorded choice must
    remain in the same fail-closed state as missing/ambiguous evidence."""


class ConfirmedDuplicateRequiresReattachError(ValueError):
    """Raised whenever the caller's explicit duplicate_resolution has
    resolution="actually_duplicate" -- the create must NOT proceed. This
    check is UNCONDITIONAL: it does not depend on live detect_resemblance()
    still agreeing that a resemblance exists. This is a deliberate fix for
    PR #157's review finding: the prior revision only ever consulted this
    branch when detection's `label` was not None, so a reviewer's explicit
    "this is a duplicate" decision could be silently bypassed the moment
    live detection no longer found (or never found) the same match --
    whether because the resembling row was concurrently deleted, detection's
    crude heuristic simply missed it, or a caller supplied a stale/forged
    resolution. Raising here is maximally safe regardless of staleness: it
    never mints either way. The design doc (section 2b point 3) requires
    the submission's evidence to instead be used to reattach the EXISTING
    record's exhibition_id to this row (mechanism 3's pending_review
    resolution path), never to mint a second identity for content that
    already has one. This module does not implement that reattachment path
    (mechanism 3 remains proposal-only, unimplemented, per the design doc)
    -- raising here is this module's entire contribution: taking zero
    identity action and surfacing the reattachment requirement to the
    caller, who must route it to a human, exactly as a missing/ambiguous-
    evidence row would be routed today."""


class StaleDuplicateResolutionError(ValueError):
    """Raised when an explicit duplicate_resolution with
    resolution="confirmed_new" was bound, by whoever made that decision, to
    a set of candidate record ids and/or a registry snapshot hash that no
    longer matches what detect_resemblance() finds against the actual
    records snapshot this mutation is about to write, inside transaction()'s
    exclusive lock. The registry (or the live resemblance set) moved between
    when a human looked and decided and when this mutation actually runs --
    the decision no longer provably covers the state it is about to
    authorize, so this fails closed exactly like a missing/ambiguous
    decision would, rather than trusting a decision made against stale
    state. (This check does not apply to resolution="actually_duplicate",
    which blocks minting unconditionally regardless of staleness -- see
    ConfirmedDuplicateRequiresReattachError.)"""


class MalformedDuplicateResolutionEvidenceError(ValueError):
    """Registry-wide shape-integrity check for duplicate_resolution_evidence,
    same gap-closing discipline as MalformedCreationEvidenceError (round 5)
    and _scan_registry_for_malformed_submission_evidence(): until now,
    duplicate_resolution_evidence was shape-validated only on THIS call's
    own about-to-be-written value (via _validate_duplicate_resolution_shape(),
    request-shape only, never consulting the registry), and only ever
    consumed elsewhere via an exact dict-equality replay comparison
    (CreateReplayEvidenceMismatchError) that happens to also catch a
    shape mismatch but only for a record sharing THIS call's own
    submission_id -- a hand-edited or corrupted duplicate_resolution_evidence
    on any OTHER existing record was never independently caught by any
    whole-registry scan, unlike creation_evidence/approval_evidence (covered
    by _scan_for_approval_event_id_reuse()) and reattachment evidence
    (covered by scripts.exhibition_identity_reattachment_scan.scan_reattachment_events()).
    This was explicitly tracked as a deliberately-deferred gap across two
    prior review rounds (kept out to keep those rounds' own fixes targeted
    rather than open-ended) -- see
    _scan_registry_for_malformed_duplicate_resolution_evidence()."""


class ForgedDuplicateResolutionEvidenceError(ValueError):
    """Round 6 review: raised by
    _scan_registry_for_malformed_duplicate_resolution_evidence() when a
    record's duplicate_resolution_evidence is well-formed (passes
    MalformedDuplicateResolutionEvidenceError's shape check) but its
    candidate_ids/registry_snapshot_hash do not authenticate against
    records[:index] for this record's own true list position, AND do not
    match ANY other position in the registry either -- this is evidence
    that was never genuinely computed against any real historical state
    this registry actually passed through, i.e. fabricated. This is the
    exact failure mode the owner's round-6 adversarial test exposed: a
    non-existent candidate_ids entry and a nonsense registry_snapshot_hash
    previously passed shape validation undetected."""


class StaleDuplicateResolutionEvidenceError(ValueError):
    """Round 6 review: raised when a record's persisted
    duplicate_resolution_evidence payload (candidate_ids +
    registry_snapshot_hash together) DOES authenticate against some real
    historical registry snapshot (records[:j] for some index j), but NOT
    against records[:index] for this record's own true position (index).
    The payload is genuine -- it corresponds to a real moment this
    registry's history actually passed through -- but it does not
    authenticate the specific record it is attached to. Distinct from
    ForgedDuplicateResolutionEvidenceError (which never matches anything,
    anywhere)."""


class ConflictingDuplicateResolutionEvidenceError(ValueError):
    """Round 6 review: raised when the exact same (candidate_ids,
    registry_snapshot_hash) payload is persisted as duplicate_resolution_evidence
    on two DIFFERENT records' exhibition_id. A single real historical
    registry snapshot can only ever have genuinely preceded and
    authenticated the one record whose append it actually came before --
    the identical payload legitimately backing two different records is
    impossible, and a corrupt/hand-edited/copy-pasted registry must never
    be silently trusted just because each individual record's evidence
    happens to pass the per-record shape and historical-match checks in
    isolation."""


# Round 7 (owner-directed adversarial follow-up to round 6, see
# tests/test_exhibition_identity_evidence_tamper_round7.py for the five
# executed attacks behind each claim below): round 6's fix authenticates
# duplicate_resolution_evidence against records[:index] -- but that is
# only ever the prior-state SLICE OF WHATEVER LIST THIS FUNCTION IS HANDED
# AT CALL TIME. It has no memory across calls and no external reference
# point. Two distinct, concretely-tested limitations follow from that:
#
# 1. APPEND-ORDER DEPENDENCY. The entire authentication scheme assumes the
#    registry only ever grows by appending at the end, in the order mints
#    actually happened, and that nothing already-persisted is ever
#    reordered, edited in place, or removed. When that assumption holds
#    (the only way this codebase's own write path, build_add_mutate_with_
#    evidence(), ever touches the registry), the fix works exactly as
#    round 6 intended. When it doesn't -- i.e. the registry's underlying
#    JSON file is edited by something OTHER than this module's own write
#    path -- round 7 found:
#      - Reorder alone, tamper-content alone: genuine evidence is
#        misclassified ForgedDuplicateResolutionEvidenceError. Safe
#        (nothing bad is accepted) but mislabeled (it is not actually a
#        forgery).
#      - Tamper content AND recompute the dependent hash to match:
#        SUCCEEDS SILENTLY. Nothing in this module can tell a genuinely
#        historical state from a self-consistently-rewritten one, because
#        _registry_snapshot_hash() is a pure function of whatever bytes
#        it is given -- it has no opinion on whether those bytes are the
#        TRUE past.
#      - Truncating the one record that would have exposed a conflict
#        (ConflictingDuplicateResolutionEvidenceError) between two
#        records sharing one payload: SUCCEEDS SILENTLY. Removing the
#        genuine owner of a payload both shifts the thief into a new
#        list position AND removes the only other copy the conflict
#        check could have compared against -- the stolen payload can
#        become genuinely, retroactively authentic for its new position.
#      - Restore-from-backup after a mint was later reverted: not even
#        classifiable as an attack by this function, because a restored-
#        then-continued registry's final content is byte-for-byte
#        identical to one that never branched at all. There is no data
#        left anywhere for a content-only scan to notice a branch was
#        ever taken.
#
# 2. CALLER-SOURCE TRUST (pre-existing since round 5/6, unchanged by this
#    module): even granting perfect append-order discipline, nothing in
#    this scan -- or anywhere else in this module -- verifies that the
#    `source` dict handed to retrieve_verified_event() actually came from
#    a real GitHub Events API call. A fully self-consistent but entirely
#    FABRICATED history (every evidence dict correctly authenticating
#    against every other fabricated record, none of it ever touched by
#    this module's real mint path) passes this scan with zero exceptions.
#    This is a DIFFERENT boundary than append-order dependency above: #1
#    is about the registry's own historical integrity; #2 is about
#    whether the registry's CONTENTS were ever genuine in the first
#    place. Closing #1 (e.g. via independent signed checkpoints, see
#    docs/discovery/signed-checkpoint-provenance-design-round7.md -- a
#    design proposal only, not implemented) would not by itself close #2.
#
# Both limitations are scoped to what this module can do with ONLY the
# registry's own JSON content as input; closing either requires an
# external, independently-controlled reference point this module's own
# write path (and anyone who can write to it) cannot also control.


class CreateReplayEvidenceMismatchError(ValueError):
    """Raised when a submission_id that is already bound to this exact
    create_request_id (a mechanism-2a-level replay) is presented again, but
    the evidence this call would persist does not EXACTLY match what was
    persisted the first time (any difference in creation_evidence,
    approval_evidence, or duplicate_resolution_evidence -- including one
    being present now where it was absent before, or vice versa). Round 5
    review: "Create replay still lacks exact persisted evidence comparison
    unlike reattach" -- mirrors
    scripts.exhibition_identity_mechanism3_reattach.ReplayEvidenceMismatchError's
    identical discipline for the create path, which previously only relied
    on build_add_mutate()'s OWN mechanism-1-level fingerprint-equality
    replay check and never compared this gate's own evidence at all. A true
    replay is the same real-world event re-observed; if anything about the
    evidence actually differs, this is not a replay -- it is either a
    second, distinct event wrongly reusing an already-consumed submission_id
    (which the event-id/approval-event uniqueness checks above do not catch
    when the events themselves happen to also be reused verbatim), or a
    caller/transport bug silently mutating evidence between calls. Either
    way this must fail closed rather than silently keep whichever version
    happened to land first."""


class CrossPathRegistryConflictError(ValueError):
    """Round 5 final-check review: "reject already-persisted cross-path
    event/submission conflicts globally" -- every cross-path check added in
    earlier rounds (ApprovalEventReuseError's reattach-vs-create branches,
    SubmissionBijectionConflictError's reattach-vs-create branch, and their
    mirrors in build_reattach_mutate()) only ever compares THIS call's own
    creation_event_id/approval.event_id/submission_id against the other
    path's maps. None of them notice a cross-path conflict that already
    exists purely between two PRE-EXISTING records -- one create, one
    reattach -- that this call's own ids never touch. No legitimate writer
    can produce that state (every writer already runs the reactive checks
    above against both paths' maps before persisting), but a corrupt or
    hand-edited registry must never be silently trusted just because the
    current call's own values happen not to collide with it. Raised by
    _reject_existing_cross_path_conflicts(), which both mutate() closures
    call unconditionally -- on every call, regardless of what this call's
    own ids are -- right after computing all four maps."""


def _reject_existing_cross_path_conflicts(
    *, create_event_to_request, create_submission_to_request,
    reattach_event_to_submission, reattach_submission_to_target,
):
    """Whole-registry scan with NO dependency on the current call's own
    ids: compares the create path's own maps against the reattach path's
    own maps and raises CrossPathRegistryConflictError if the registry's
    EXISTING data already has any event_id or submission_id bound by both
    paths at once. Called unconditionally by both
    build_add_mutate_with_evidence()'s and build_reattach_mutate()'s
    mutate() closures, in addition to (not instead of) each closure's own
    reactive checks of its own new ids against the other path's maps."""
    shared_events = create_event_to_request.keys() & reattach_event_to_submission.keys()
    if shared_events:
        event_id = sorted(shared_events)[0]
        raise CrossPathRegistryConflictError(
            f"event_id={event_id!r} is already bound, in the registry, as "
            f"creation/approval evidence for create_request_id="
            f"{create_event_to_request[event_id]!r} AND as reattachment "
            f"evidence for submission_id={reattach_event_to_submission[event_id]!r} "
            "-- this conflict already exists in the persisted registry, "
            "independent of the current request's own ids"
        )
    shared_submissions = create_submission_to_request.keys() & reattach_submission_to_target.keys()
    if shared_submissions:
        submission_id = sorted(shared_submissions)[0]
        raise CrossPathRegistryConflictError(
            f"submission_id={submission_id!r} is already bound, in the "
            f"registry, to create_request_id="
            f"{create_submission_to_request[submission_id]!r} AND to a "
            f"reattachment onto {reattach_submission_to_target[submission_id]!r} "
            "-- this conflict already exists in the persisted registry, "
            "independent of the current request's own ids"
        )


def validate_trusted_approval(approval, *, reviewer_allowlist, fields,
                               submission_id, repo, create_request_id):
    """Validates an approval record dict against design doc section 2a
    point 1's trusted-approval-source and authenticated-reviewer
    requirements, extended per PR #157's review. `approval` is expected to
    carry:
      - approved_by: str, the identity the approval record claims performed
        the approval (the self-reported field).
      - authenticated_actor: str, the identity the system's OWN API
        reported as having actually performed the specific approving
        action -- never a free-text field anyone could fill in.
      - authenticated_actor_type: str, "User" or "Bot" -- whatever the same
        authenticated-actor record reports for that identity's type. A
        "Bot" actor can never satisfy this check.
      - performed_via_app: an explicit, declared fact (never defaulted) --
        None if the approving action's own API record attributes it
        directly to the authenticated User with no app/connector/
        installation-token layer in between, or a description of whichever
        app performed it on that user's behalf. Must be a member of the
        fixed _TRUSTED_APP_ATTRIBUTIONS set (currently only {None}) -- actor
        type "User" alone does not prove a human directly clicked anything,
        since a connector acting as that same account also reports as
        "User". The key itself must be present -- an approval that simply
        omits performed_via_app is rejected, not treated as if it were None.
      - event_id: str, an immutable identifier of this specific approval
        event, distinct from whatever event created the submission (checked
        in build_add_mutate_with_evidence(), not here, since that check also
        needs creation_event_id).
      - policy_id: str, must be one of the fixed _KNOWN_POLICY_IDS -- an
        unrecognized policy name is rejected outright ("reject unknown
        provenance") rather than silently accepted.
      - decision: str, must equal the literal _REQUIRED_APPROVAL_DECISION
        ("approve") -- an explicit decision marker, not merely implied by
        the evidence record's existence.
      - bound_submission_id / bound_repo / bound_create_request_id: must
        equal, respectively, the submission_id/repo/create_request_id of
        THIS exact request being evaluated. Previously only the content
        fingerprint was bound to the approval; an approval that is valid for
        one submission_id/repo/create_request_id tuple must never be reused,
        even with a matching fingerprint, for a different tuple.
      - payload_fingerprint: str, claimed to be _fingerprint_fields(fields)
        for the exact content being approved.
    reviewer_allowlist must itself be a frozenset -- a caller-supplied
    mutable set/list is rejected as "not a trusted, frozen policy object",
    distinct from checking its CONTENTS.
    Raises UntrustedApprovalSourceError or
    SubmissionEvidenceFingerprintMismatchError; returns None on success."""
    if not isinstance(reviewer_allowlist, frozenset):
        raise UntrustedApprovalSourceError(
            f"reviewer_allowlist must be a frozenset (an explicit, immutable "
            f"policy object), got {type(reviewer_allowlist).__name__} -- a "
            "caller-supplied mutable set/list is not a trusted policy"
        )
    approved_by = approval.get("approved_by")
    authenticated_actor = approval.get("authenticated_actor")
    actor_type = approval.get("authenticated_actor_type")
    fingerprint = approval.get("payload_fingerprint")

    if not isinstance(approved_by, str) or not approved_by.strip():
        raise UntrustedApprovalSourceError(
            f"approval.approved_by must be a non-empty string, got {approved_by!r}"
        )
    if not isinstance(authenticated_actor, str) or not authenticated_actor.strip():
        raise UntrustedApprovalSourceError(
            f"approval.authenticated_actor must be a non-empty string, got "
            f"{authenticated_actor!r}"
        )
    if actor_type not in _TRUSTED_ACTOR_TYPES:
        raise UntrustedApprovalSourceError(
            f"approval.authenticated_actor_type must be one of "
            f"{sorted(_TRUSTED_ACTOR_TYPES)!r} -- a bot/automated actor can never "
            f"satisfy the human-reviewer requirement, got {actor_type!r}"
        )
    if approved_by != authenticated_actor:
        raise UntrustedApprovalSourceError(
            f"approval.approved_by={approved_by!r} does not match "
            f"approval.authenticated_actor={authenticated_actor!r} -- a "
            "self-reported approver field the system's own authenticated-actor "
            "record for the approving action does not corroborate is never trusted"
        )
    if authenticated_actor not in reviewer_allowlist:
        raise UntrustedApprovalSourceError(
            f"authenticated_actor={authenticated_actor!r} is not in the "
            f"caller-supplied reviewer_allowlist -- only an explicitly "
            "designated reviewer may approve a create"
        )
    if "performed_via_app" not in approval:
        raise UntrustedApprovalSourceError(
            "approval.performed_via_app must be explicitly declared (even if "
            "None) -- an approval that omits this fact entirely is rejected, "
            "never silently treated as if the action were performed directly"
        )
    performed_via_app = approval.get("performed_via_app")
    try:
        is_trusted_app_attribution = performed_via_app in _TRUSTED_APP_ATTRIBUTIONS
    except TypeError:
        # An unhashable value (e.g. a dict naming a connector/app) can never
        # be a member of this frozenset -- it is untrusted, not an error in
        # this check itself.
        is_trusted_app_attribution = False
    if not is_trusted_app_attribution:
        raise UntrustedApprovalSourceError(
            f"approval.performed_via_app={performed_via_app!r} "
            f"is not in the fixed, trusted set {sorted(filter(None, _TRUSTED_APP_ATTRIBUTIONS)) or [None]!r} "
            "-- an action performed via an app/connector on the authenticated "
            "user's behalf is not currently trusted as equivalent to a direct "
            "human action, regardless of what authenticated_actor_type reports"
        )
    event_id = approval.get("event_id")
    if not isinstance(event_id, str) or not event_id.strip():
        raise UntrustedApprovalSourceError(
            f"approval.event_id must be a non-empty string identifying this "
            f"specific approval event, got {event_id!r}"
        )
    policy_id = approval.get("policy_id")
    if policy_id not in _KNOWN_POLICY_IDS:
        raise UntrustedApprovalSourceError(
            f"approval.policy_id={policy_id!r} is not a recognized policy -- "
            f"known policies are {sorted(_KNOWN_POLICY_IDS)!r}; an unrecognized "
            "policy name is rejected rather than silently accepted"
        )
    decision = approval.get("decision")
    if decision != _REQUIRED_APPROVAL_DECISION:
        raise UntrustedApprovalSourceError(
            f"approval.decision must be the literal {_REQUIRED_APPROVAL_DECISION!r}, "
            f"got {decision!r} -- approval is never implied merely by an "
            "evidence record's existence"
        )
    bound_submission_id = approval.get("bound_submission_id")
    try:
        canonical_bound_submission_id = canonicalize_submission_id(bound_submission_id)
    except InvalidSubmissionIdError:
        canonical_bound_submission_id = bound_submission_id
    if canonical_bound_submission_id != submission_id:
        raise UntrustedApprovalSourceError(
            f"approval.bound_submission_id={bound_submission_id!r} "
            f"does not match this request's submission_id={submission_id!r} -- "
            "an approval valid for one submission is never reused for another, "
            "even with a matching content fingerprint (canonicalized before "
            "comparison, so '#'-prefixed and bare-digit spellings of the same "
            "github_issue reference bind identically)"
        )
    if approval.get("bound_repo") != repo:
        raise UntrustedApprovalSourceError(
            f"approval.bound_repo={approval.get('bound_repo')!r} does not match "
            f"this request's repo={repo!r}"
        )
    if approval.get("bound_create_request_id") != create_request_id:
        raise UntrustedApprovalSourceError(
            f"approval.bound_create_request_id={approval.get('bound_create_request_id')!r} "
            f"does not match this request's create_request_id={create_request_id!r}"
        )
    expected_fingerprint = _fingerprint_fields(fields)
    if fingerprint != expected_fingerprint:
        raise SubmissionEvidenceFingerprintMismatchError(
            f"approval.payload_fingerprint={fingerprint!r} does not match the "
            f"content currently being created -- the approval is bound to "
            "different content than this request; the binding is broken and "
            "this must fail closed, not proceed on a stale approval"
        )


def retrieve_verified_event(event_id, *, source):
    """Round 3 review ("design trusted ingestion boundary ... with verified
    immutable event retrieval"): the single, designated retrieval step for
    the three identity-provenance facts this gate actually needs to trust
    -- authenticated_actor, authenticated_actor_type, performed_via_app.

    `source` stands in, in this scratch/research module, for whatever real
    independent system of record would answer "what did the API actually
    report for this specific event_id" in a production integration (e.g.
    GitHub's own Events/Audit Log API, fetched by this gate's own calling
    code, never accepted as the connector's/caller's own bare assertion
    about itself). It is required to be a plain dict keyed by event_id --
    deliberately not a caller-suppliable "trust me" flag -- so the boundary
    between "a caller's own claim about an event" (never trusted for these
    three facts) and "what an independent lookup reports for that event_id"
    (the only thing this gate trusts for them) stays explicit and
    inspectable in tests.

    Fails closed on every dimension, never defaulting a missing fact to a
    safe-looking value:
      - `source` itself not a dict, or event_id absent from it entirely ->
        UnverifiedEventRetrievalError. An event this boundary cannot
        independently verify is never treated as if verification had
        implicitly succeeded.
      - the retrieved record missing/blank authenticated_actor or
        authenticated_actor_type -> UnverifiedEventRetrievalError.
      - the retrieved record missing the performed_via_app KEY itself (not
        merely holding a falsy value) -> UnverifiedEventRetrievalError.
        This is the specific case round 3's review named ("do not assume
        null app proves human"): an independent retrieval that is simply
        silent about app/connector attribution is exactly "unknown
        attribution", and must fail closed the same as a flatly missing
        actor identity would -- it must NEVER be treated as if it had
        reported performed_via_app=None (which would otherwise read as "a
        verified direct human action").

    Returns only the three verified facts -- never any workflow-level claim
    (decision, policy_id, bindings, etc.), which this boundary has no way to
    verify and does not attempt to; see ingest_verified_approval_event()
    below for how those are combined with the calling workflow's own
    responsibility for the rest."""
    if not isinstance(source, dict):
        raise UnverifiedEventRetrievalError(
            f"source must be a mapping of event_id -> verified event record, "
            f"got {type(source).__name__} -- the retrieval boundary itself "
            "must be an explicit, inspectable lookup, never e.g. a bare "
            "truthy/falsy flag standing in for 'trust this'"
        )
    if event_id not in source:
        raise UnverifiedEventRetrievalError(
            f"event_id={event_id!r} has no corresponding record in the "
            "trusted retrieval source -- an event this boundary cannot "
            "independently verify is never treated as if verification had "
            "implicitly succeeded"
        )
    record = source[event_id]
    if not isinstance(record, dict):
        raise UnverifiedEventRetrievalError(
            f"the retrieved record for event_id={event_id!r} must be a dict, "
            f"got {type(record).__name__}"
        )
    for required_key in ("authenticated_actor", "authenticated_actor_type"):
        value = record.get(required_key)
        if not isinstance(value, str) or not value.strip():
            raise UnverifiedEventRetrievalError(
                f"the verified record for event_id={event_id!r} has no "
                f"usable {required_key!r} -- got {value!r}"
            )
    if "performed_via_app" not in record:
        raise UnverifiedEventRetrievalError(
            f"the verified record for event_id={event_id!r} does not "
            "explicitly report performed_via_app (even as None) -- an "
            "unknown/missing attribution is never assumed to mean 'no app, "
            "i.e. a direct human action'; it fails closed exactly like a "
            "missing actor identity would"
        )
    return {
        "authenticated_actor": record["authenticated_actor"],
        "authenticated_actor_type": record["authenticated_actor_type"],
        "performed_via_app": record["performed_via_app"],
    }


def ingest_verified_approval_event(
    event_id, *, source, approved_by, approval_action_kind, decision, policy_id,
    bound_submission_id, bound_repo, bound_create_request_id, fields,
):
    """The sanctioned, single trusted-ingestion entry point (round 3
    review). Assembles a full `approval` dict -- suitable for
    build_add_mutate_with_evidence()'s `approval=` parameter -- by combining:

      (a) the three identity-provenance facts retrieve_verified_event()
          above independently verifies against `source`
          (authenticated_actor, authenticated_actor_type,
          performed_via_app). There is deliberately no
          authenticated_actor=/authenticated_actor_type=/
          performed_via_app= keyword on this function at all -- the ONLY
          way those three facts can enter the returned dict is via the
          verified retrieval, never a direct caller assertion.

      (b) the workflow-level facts `source` has no way to know and this
          boundary does not attempt to independently verify -- approved_by,
          approval_action_kind, decision, policy_id, the three bound_*
          bindings -- which remain the calling workflow's own
          responsibility, exactly as build_add_mutate_with_evidence()'s own
          docstring already describes for the `approval` dict it accepts.
          payload_fingerprint is computed here from `fields` directly
          (never accepted as a bare caller claim), so it cannot be any
          value other than the exact fingerprint of what is actually being
          submitted.

    Hand-constructing an `approval` dict directly remains possible --
    build_add_mutate_with_evidence()'s own signature is unchanged by this
    function's addition, and every pre-existing test in this module's test
    file still does exactly that, deliberately, to exercise one broken
    field at a time. But any real integration wiring this module up to an
    actual GitHub App/connector MUST go through this function (or an
    equivalent that itself calls retrieve_verified_event()) for the
    identity-provenance fields -- never construct authenticated_actor/
    authenticated_actor_type/performed_via_app directly from a caller-
    reported claim with no independent retrieval step behind it. That
    caller-supplied-dict-with-no-retrieval-step gap is exactly what round
    3's review named ("caller-supplied approval dict ... does not
    establish provenance")."""
    verified = retrieve_verified_event(event_id, source=source)
    if not isinstance(approved_by, str) or not approved_by.strip():
        raise UnverifiedEventRetrievalError(
            f"approved_by must be a non-empty string, got {approved_by!r}"
        )
    return {
        "approved_by": approved_by,
        "authenticated_actor": verified["authenticated_actor"],
        "authenticated_actor_type": verified["authenticated_actor_type"],
        "performed_via_app": verified["performed_via_app"],
        "approval_action_kind": approval_action_kind,
        "event_id": event_id,
        "decision": decision,
        "policy_id": policy_id,
        "payload_fingerprint": _fingerprint_fields(fields),
        "bound_submission_id": bound_submission_id,
        "bound_repo": bound_repo,
        "bound_create_request_id": bound_create_request_id,
    }


def retrieve_verified_confirmed_new_decision(event_id, *, source):
    """Create-path analogue of
    scripts.exhibition_identity_mechanism3_reattach.retrieve_verified_reattachment_decision(),
    extended per round 5's review ("bind confirmed_new decision/candidates/
    snapshot to approval content") with the three additional content facts
    a confirmed_new duplicate_resolution needs bound to independently
    verified event content rather than a bare caller assertion:
    approved_duplicate_resolution, approved_candidate_ids,
    approved_registry_snapshot_hash. Reuses retrieve_verified_event() itself
    for the three identity-provenance facts (never re-implements that
    check), then reads the same `source[event_id]` record for these three
    additional, independently-verified WORKFLOW-CONTENT facts -- what a
    reviewer's own action actually recorded as having been decided, not
    merely what today's caller claims it decided. Fails closed exactly like
    retrieve_verified_event(): any missing/wrong-shaped required key raises
    UnverifiedEventRetrievalError, never defaults.

    Still a scratch/research boundary, same honest limitation
    retrieve_verified_event()'s own docstring already states: `source` is a
    plain dict a determined caller could hand-fabricate at the Python
    level -- this does not claim cryptographic non-repudiation. What it
    DOES guarantee architecturally is that build_add_mutate_with_evidence()
    never accepts a confirmed_new duplicate_resolution's
    candidate_ids/registry_snapshot_hash as bare, self-asserted claims
    sitting directly on the approval dict -- they must be cross-checked
    against this function's returned content, and
    ingest_verified_confirmed_new_approval_event() below is the only
    function that can correctly populate it."""
    verified_identity = retrieve_verified_event(event_id, source=source)
    record = source[event_id]
    resolution = record.get("approved_duplicate_resolution")
    if resolution != "confirmed_new":
        raise UnverifiedEventRetrievalError(
            f"the verified record for event_id={event_id!r} has no usable "
            f"approved_duplicate_resolution of 'confirmed_new' -- got "
            f"{resolution!r}"
        )
    candidate_ids = record.get("approved_candidate_ids")
    if not isinstance(candidate_ids, frozenset) or not candidate_ids:
        raise UnverifiedEventRetrievalError(
            f"the verified record for event_id={event_id!r} has no usable "
            f"approved_candidate_ids (must be a non-empty frozenset) -- got "
            f"{candidate_ids!r}"
        )
    snapshot_hash = record.get("approved_registry_snapshot_hash")
    if not isinstance(snapshot_hash, str) or not snapshot_hash.strip():
        raise UnverifiedEventRetrievalError(
            f"the verified record for event_id={event_id!r} has no usable "
            f"approved_registry_snapshot_hash -- got {snapshot_hash!r}"
        )
    return {
        "authenticated_actor": verified_identity["authenticated_actor"],
        "authenticated_actor_type": verified_identity["authenticated_actor_type"],
        "performed_via_app": verified_identity["performed_via_app"],
        "approved_duplicate_resolution": resolution,
        "approved_candidate_ids": candidate_ids,
        "approved_registry_snapshot_hash": snapshot_hash,
    }


def ingest_verified_confirmed_new_approval_event(
    event_id, *, source, approved_by, approval_action_kind, decision, policy_id,
    bound_submission_id, bound_repo, bound_create_request_id, fields,
):
    """Create-path analogue of
    scripts.exhibition_identity_mechanism3_reattach.ingest_verified_reattachment_approval_event(),
    for a confirmed_new duplicate_resolution specifically. Identical in
    shape to ingest_verified_approval_event() above (decision remains a
    caller-supplied workflow fact here, same as that function -- it is the
    CREATE's own approval decision, separate from and not to be confused
    with the duplicate-resolution decision), but additionally populates
    verified_duplicate_resolution/verified_candidate_ids/
    verified_registry_snapshot_hash from
    retrieve_verified_confirmed_new_decision() above. The ONLY way those
    three values can enter the returned approval dict is via that verified
    retrieval, never a direct caller assertion; build_add_mutate_with_evidence()
    then cross-checks its OWN duplicate_resolution parameter's
    resolution/candidate_ids/registry_snapshot_hash against this dict's
    verified_* fields."""
    verified = retrieve_verified_confirmed_new_decision(event_id, source=source)
    if not isinstance(approved_by, str) or not approved_by.strip():
        raise UnverifiedEventRetrievalError(
            f"approved_by must be a non-empty string, got {approved_by!r}"
        )
    return {
        "approved_by": approved_by,
        "authenticated_actor": verified["authenticated_actor"],
        "authenticated_actor_type": verified["authenticated_actor_type"],
        "performed_via_app": verified["performed_via_app"],
        "approval_action_kind": approval_action_kind,
        "event_id": event_id,
        "decision": decision,
        "policy_id": policy_id,
        "payload_fingerprint": _fingerprint_fields(fields),
        "bound_submission_id": bound_submission_id,
        "bound_repo": bound_repo,
        "bound_create_request_id": bound_create_request_id,
        "verified_duplicate_resolution": verified["approved_duplicate_resolution"],
        "verified_candidate_ids": verified["approved_candidate_ids"],
        "verified_registry_snapshot_hash": verified["approved_registry_snapshot_hash"],
    }


def _scan_for_submission_bijection_violations(records):
    """Whole-registry scan building the two directions of the submission_id
    <-> create_request_id bijection (design doc section 2a point 1). Returns
    (submission_to_request, request_to_submission) dicts built from every
    record that carries a submission_id -- NOT scoped to the current
    request's own keys, same discipline as
    _scan_for_orphaned_idempotency_fields() in
    scripts/exhibition_identity_lifecycle.py: a conflicting binding living
    under an unrelated key would never be found by a key-scoped lookup
    alone. Raises SubmissionBijectionConflictError immediately if the
    registry itself already contains two different records that violate the
    bijection (e.g. hand-edited data) -- this should be unreachable if every
    writer goes through build_add_mutate_with_evidence()'s own checks below,
    but a corrupt/hand-edited registry must never be silently resolved."""
    submission_to_request = {}
    request_to_submission = {}
    for record in records:
        submission_id = record.get("submission_id")
        if submission_id is None:
            continue
        create_request_id = record.get("create_request_id")
        if create_request_id is None:
            raise SubmissionBijectionConflictError(
                f"record {record.get('exhibition_id')!r} has a submission_id "
                f"{submission_id!r} with no create_request_id -- the evidence "
                "gate only ever writes both together"
            )
        if submission_id in submission_to_request and submission_to_request[submission_id] != create_request_id:
            raise SubmissionBijectionConflictError(
                f"submission_id={submission_id!r} is bound to more than one "
                f"create_request_id in the registry: "
                f"{submission_to_request[submission_id]!r} and {create_request_id!r}"
            )
        if create_request_id in request_to_submission and request_to_submission[create_request_id] != submission_id:
            raise SubmissionBijectionConflictError(
                f"create_request_id={create_request_id!r} is bound to more than "
                f"one submission_id in the registry: "
                f"{request_to_submission[create_request_id]!r} and {submission_id!r}"
            )
        submission_to_request[submission_id] = create_request_id
        request_to_submission[create_request_id] = submission_id
    return submission_to_request, request_to_submission


def _scan_for_approval_event_id_reuse(records):
    """Whole-registry scan (round 3 review: "prevent event reuse across
    requests"), same NOT-scoped-to-the-current-request discipline as
    _scan_for_submission_bijection_violations().

    ROUND 5 REVIEW, addressed here: "role-specific maps still permit
    creation event reused as approval event or vice versa ... reject
    existing cross-map conflicts" -- the round-3/4 revision kept
    creation_event_to_request and approval_event_to_request in entirely
    separate dict namespaces, built purely additively with no comparison
    between them, so the identical event_id string could be bound as a
    creation event for one record AND an approval event for a different
    record without either map ever noticing. Fixed by building a single
    unified event_bindings map covering BOTH roles together and raising
    ApprovalEventReuseError the moment an event_id is reused under either
    role, by any other record, anywhere in the registry -- this function no
    longer merely reports maps for the caller to check unilaterally; it also
    now validates the EXISTING registry's own internal consistency, mirroring
    scripts.exhibition_identity_reattachment_scan.scan_reattachment_events()'s
    identical fix for the reattachment path's own evidence.

    Returns a dict with two keys:
      - "event_bindings": event_id -> {"role": "creation"|"approval",
        "request_id": create_request_id}.
      - "event_to_request": event_id -> create_request_id, a flattened view
        for callers that only need "is this id already bound to some
        request, regardless of role"."""
    event_bindings = {}
    for record in records:
        create_request_id = record.get("create_request_id")
        if create_request_id is None:
            continue
        creation_evidence = record.get("creation_evidence")
        if creation_evidence is not None and not isinstance(creation_evidence, dict):
            raise MalformedCreationEvidenceError(
                f"record with create_request_id={create_request_id!r} has a "
                f"non-dict creation_evidence field: {creation_evidence!r}"
            )
        approval_evidence = record.get("approval_evidence")
        if approval_evidence is not None and not isinstance(approval_evidence, dict):
            raise MalformedCreationEvidenceError(
                f"record with create_request_id={create_request_id!r} has a "
                f"non-dict approval_evidence field: {approval_evidence!r}"
            )
        creation_event_id = (
            creation_evidence.get("creation_event_id")
            if isinstance(creation_evidence, dict) else None
        )
        if creation_event_id is not None and (
            not isinstance(creation_event_id, str) or not creation_event_id
        ):
            raise MalformedCreationEvidenceError(
                f"record with create_request_id={create_request_id!r} has a "
                f"malformed creation_evidence.creation_event_id: {creation_event_id!r}"
            )
        approval_event_id = (
            approval_evidence.get("event_id")
            if isinstance(approval_evidence, dict) else None
        )
        if approval_event_id is not None and (
            not isinstance(approval_event_id, str) or not approval_event_id
        ):
            raise MalformedCreationEvidenceError(
                f"record with create_request_id={create_request_id!r} has a "
                f"malformed approval_evidence.event_id: {approval_event_id!r}"
            )
        for event_id, role in ((creation_event_id, "creation"), (approval_event_id, "approval")):
            if event_id is None:
                continue
            if event_id in event_bindings:
                existing = event_bindings[event_id]
                if existing["request_id"] != create_request_id or existing["role"] != role:
                    raise ApprovalEventReuseError(
                        f"event_id={event_id!r} is already bound as "
                        f"{existing['role']} evidence for create_request_id="
                        f"{existing['request_id']!r} -- cannot also bind it "
                        f"as {role} evidence for create_request_id="
                        f"{create_request_id!r}; the same real-world event "
                        "can never serve two different roles or two "
                        "different requests, anywhere in the registry"
                    )
                continue
            event_bindings[event_id] = {"role": role, "request_id": create_request_id}
    return {
        "event_bindings": event_bindings,
        "event_to_request": {eid: b["request_id"] for eid, b in event_bindings.items()},
    }


def _scan_registry_for_malformed_submission_evidence(records):
    """Whole-registry integrity scan, same NOT-scoped-to-the-current-request
    discipline as _scan_for_submission_bijection_violations() and
    _scan_for_orphaned_idempotency_fields(): every record that carries a
    non-None submission_id must have a WELL-FORMED one (passes
    parse_submission_id() unchanged) and a repo field exactly equal to
    REGISTRY_REPO. This is a DIFFERENT failure mode from the bijection scan
    above, which only ever catches two conflicting VALUES -- it has no way
    to notice a single record whose own submission_id is malformed (e.g.
    hand-edited to a shape parse_submission_id() would reject) or whose repo
    field is null, missing, or belongs to a different repo. A corrupt or
    hand-edited registry entry must never be silently treated as a valid
    binding by any downstream check that only ever compares values to each
    other without first checking either value is well-formed on its own."""
    for record in records:
        submission_id = record.get("submission_id")
        if submission_id is None:
            continue
        try:
            parse_submission_id(submission_id)
        except InvalidSubmissionIdError as exc:
            raise SubmissionBijectionConflictError(
                f"record {record.get('exhibition_id')!r} has a malformed "
                f"submission_id {submission_id!r}: {exc}"
            ) from exc
        repo = record.get("repo")
        if repo != REGISTRY_REPO:
            raise SubmissionNotRepoScopedError(
                f"record {record.get('exhibition_id')!r} has submission_id "
                f"{submission_id!r} but repo={repo!r}, which does not match "
                f"this registry's own scope ({REGISTRY_REPO!r})"
            )


def _scan_registry_for_malformed_duplicate_resolution_evidence(records):
    """Whole-registry integrity scan for duplicate_resolution_evidence,
    closing the gap documented on MalformedDuplicateResolutionEvidenceError
    AND the round-6 gap documented on ForgedDuplicateResolutionEvidenceError/
    StaleDuplicateResolutionEvidenceError/ConflictingDuplicateResolutionEvidenceError.
    Every EXISTING persisted record (not just the record this call is about
    to write) that carries a non-None duplicate_resolution_evidence must:

    1. Have a well-formed SHAPE -- a dict with:
       - resolution: "confirmed_new" or "actually_duplicate".
       - candidate_ids: a non-empty list (the persisted form is always
         sorted(frozenset_or_tuple), per build_add_mutate_with_evidence()'s
         own captured["record"]["duplicate_resolution_evidence"] assignment)
         of non-empty string exhibition ids.
       - registry_snapshot_hash: a non-empty string.
       (MalformedDuplicateResolutionEvidenceError -- unchanged from the
       prior round.)

    2. AUTHENTICATE against this registry's own real history (round 6):
       candidate_ids/registry_snapshot_hash together must match
       `records[:index]` -- the exact registry state that genuinely
       existed immediately before THIS record's own list position, which
       is exactly what build_add_mutate_with_evidence()'s mutate() closure
       itself checked at mint time. Three distinct outcomes, each its own
       error so a caller/test can tell them apart:
       - matches records[:index] exactly (membership: every candidate_id
         is an exhibition_id found in records[:index]; digest: the hash
         equals _registry_snapshot_hash(records[:index]) exactly) -> OK.
       - matches NO position at all in the registry -> forged
         (ForgedDuplicateResolutionEvidenceError) -- the exact round-6
         exploit case (a fabricated candidate_ids entry and a nonsense
         registry_snapshot_hash that previously passed shape validation
         undetected).
       - matches some OTHER position j != index exactly -> stale
         (StaleDuplicateResolutionEvidenceError) -- genuine historical
         evidence, just not for this record.

    3. Never be the exact same (candidate_ids, registry_snapshot_hash)
       payload as a DIFFERENT record's own evidence
       (ConflictingDuplicateResolutionEvidenceError) -- checked
       independently of and before the per-record historical-match
       classification above, since two records sharing one payload is a
       conflict regardless of which (if either) of them it actually
       authenticates.

    Same NOT-scoped-to-the-current-request discipline as every other scan
    in this module -- a hand-edited or corrupted duplicate_resolution_evidence
    sitting on an unrelated record must never be silently treated as valid
    just because nothing in THIS call's own write path happens to read it."""
    seen_payload_owners = {}
    for index, record in enumerate(records):
        duplicate_resolution_evidence = record.get("duplicate_resolution_evidence")
        if duplicate_resolution_evidence is None:
            continue
        exhibition_id = record.get("exhibition_id")
        if not isinstance(duplicate_resolution_evidence, dict):
            raise MalformedDuplicateResolutionEvidenceError(
                f"record {exhibition_id!r} has a non-dict "
                f"duplicate_resolution_evidence field: {duplicate_resolution_evidence!r}"
            )
        resolution = duplicate_resolution_evidence.get("resolution")
        if resolution not in ("confirmed_new", "actually_duplicate"):
            raise MalformedDuplicateResolutionEvidenceError(
                f"record {exhibition_id!r} has a malformed "
                "duplicate_resolution_evidence.resolution: must be "
                f"'confirmed_new' or 'actually_duplicate', got {resolution!r}"
            )
        candidate_ids = duplicate_resolution_evidence.get("candidate_ids")
        if (
            not isinstance(candidate_ids, list)
            or not candidate_ids
            or not all(isinstance(cid, str) and cid for cid in candidate_ids)
        ):
            raise MalformedDuplicateResolutionEvidenceError(
                f"record {exhibition_id!r} has a malformed "
                "duplicate_resolution_evidence.candidate_ids: must be a "
                f"non-empty list of non-empty strings, got {candidate_ids!r}"
            )
        snapshot_hash = duplicate_resolution_evidence.get("registry_snapshot_hash")
        if not isinstance(snapshot_hash, str) or not snapshot_hash.strip():
            raise MalformedDuplicateResolutionEvidenceError(
                f"record {exhibition_id!r} has a malformed "
                "duplicate_resolution_evidence.registry_snapshot_hash: must "
                f"be a non-empty string, got {snapshot_hash!r}"
            )

        # Round 6: historical authentication. Shape alone (above) is
        # exactly what the owner's adversarial test proved insufficient --
        # a fabricated candidate_ids/registry_snapshot_hash passed shape
        # validation with no exception. Everything below cross-checks the
        # claim against this registry's own real, independently-derived
        # data, never against anything the evidence dict itself asserts.
        payload_key = (frozenset(candidate_ids), snapshot_hash)
        prior_owner = seen_payload_owners.get(payload_key)
        if prior_owner is not None and prior_owner != exhibition_id:
            raise ConflictingDuplicateResolutionEvidenceError(
                f"record {exhibition_id!r} and record {prior_owner!r} both "
                f"persist the identical duplicate_resolution_evidence "
                f"payload (candidate_ids={sorted(candidate_ids)!r}, "
                f"registry_snapshot_hash={snapshot_hash!r}) -- a single real "
                "historical registry snapshot can only ever have genuinely "
                "preceded and authenticated one record's append, never two"
            )
        seen_payload_owners[payload_key] = exhibition_id

        prior_records = records[:index]
        prior_exhibition_ids = {r.get("exhibition_id") for r in prior_records}
        authenticates_own_position = (
            all(cid in prior_exhibition_ids for cid in candidate_ids)
            and snapshot_hash == _registry_snapshot_hash(prior_records)
        )
        if authenticates_own_position:
            continue

        authenticates_elsewhere = False
        for other_index in range(len(records)):
            if other_index == index:
                continue
            other_prior_records = records[:other_index]
            other_prior_ids = {r.get("exhibition_id") for r in other_prior_records}
            if (
                all(cid in other_prior_ids for cid in candidate_ids)
                and snapshot_hash == _registry_snapshot_hash(other_prior_records)
            ):
                authenticates_elsewhere = True
                break

        if authenticates_elsewhere:
            raise StaleDuplicateResolutionEvidenceError(
                f"record {exhibition_id!r}'s duplicate_resolution_evidence "
                f"(candidate_ids={sorted(candidate_ids)!r}, "
                f"registry_snapshot_hash={snapshot_hash!r}) does not match "
                "this registry's real historical state immediately before "
                "this record's own position, but DOES match the registry's "
                "real historical state at a different position -- this is "
                "genuine evidence of a real past moment, just not for the "
                "record it is attached to"
            )
        raise ForgedDuplicateResolutionEvidenceError(
            f"record {exhibition_id!r}'s duplicate_resolution_evidence "
            f"(candidate_ids={sorted(candidate_ids)!r}, "
            f"registry_snapshot_hash={snapshot_hash!r}) does not authenticate "
            "against this registry's real historical state at ANY position "
            "-- every candidate_id must be an exhibition_id that genuinely "
            "existed before this record, and registry_snapshot_hash must "
            "equal the real digest of that exact prior state; this evidence "
            "was never actually computed against any real state this "
            "registry passed through"
        )


def _registry_snapshot_hash(records):
    """Deterministic content fingerprint of an entire records snapshot, used
    only to detect that the registry has moved between when a human reviewed
    mechanism 2b's detection output and decided on a duplicate_resolution,
    and when that resolution is actually consulted inside transaction()'s
    lock -- never used as an identity key itself, same discipline as
    _fingerprint_fields() in scripts/exhibition_identity_lifecycle.py, whose
    exact json.dumps()/hashlib.sha256() pattern this mirrors."""
    canonical = json.dumps(records, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _canonical_title(ex):
    return ex.get("title_zh") or ex.get("title_en") or ""


def _title_similarity(a, b):
    """Conservative, dependency-free similarity in [0, 1]: the Jaccard
    index of each title's character set. Deliberately crude -- this is a
    proposed scratch characterization of design doc section 2b point 1's
    "fuzzy content match", not a production NLP component; a real
    implementation would need its own separate review of whatever
    similarity measure it actually picks."""
    set_a, set_b = set(a), set(b)
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


_FUZZY_TITLE_SIMILARITY_THRESHOLD = 0.6


def _legacy_key(ex):
    return (ex.get("museum"), _canonical_title(ex), ex.get("dates"))


def detect_resemblance(fields, records):
    """Pure function: (candidate_row, registry_records) -> (label,
    candidate_ids). label is one of "exact_match_candidate",
    "fuzzy_match_candidate", or None. candidate_ids is a frozenset of the
    exhibition_id of every registry record that contributed to the match
    (empty frozenset when label is None) -- returning WHICH records matched,
    not merely that something did, is what lets a human duplicate_resolution
    be bound to the exact candidates reviewed (see
    build_add_mutate_with_evidence()'s StaleDuplicateResolutionError
    handling), per PR #157's review. Never reads or writes
    exhibition_identity_registry.json or manual_exhibitions.json directly --
    `records` is passed in by the caller, exactly like every other pure
    mutate-closure helper in this project (mirrors
    test_stable_key_orphaning_scratch.py's pattern per design doc section
    2b point 5). Never consumed automatically by anything -- this is
    informational only, surfaced to a human reviewer; see design doc
    section 2b points 2-4 and
    build_add_mutate_with_evidence()'s own docstring for how it is actually
    used (never itself a create gate)."""
    key = _legacy_key(fields)
    exact_ids = frozenset(
        record.get("exhibition_id") for record in records if _legacy_key(record) == key
    )
    if exact_ids:
        return "exact_match_candidate", exact_ids
    candidate_museum = fields.get("museum")
    candidate_title = _canonical_title(fields)
    fuzzy_ids = set()
    for record in records:
        if record.get("museum") != candidate_museum:
            continue
        record_title = _canonical_title(record)
        if _title_similarity(candidate_title, record_title) >= _FUZZY_TITLE_SIMILARITY_THRESHOLD:
            fuzzy_ids.add(record.get("exhibition_id"))
    if fuzzy_ids:
        return "fuzzy_match_candidate", frozenset(fuzzy_ids)
    return None, frozenset()


def _validate_duplicate_resolution_shape(duplicate_resolution):
    """Request-shape validation for duplicate_resolution, run before any
    registry read, same phase as every other check in
    build_add_mutate_with_evidence(). duplicate_resolution must be None, or
    a dict with:
      - resolution: "confirmed_new" or "actually_duplicate".
      - candidate_ids: a non-empty frozenset or tuple -- the exact candidate
        record ids the reviewer evaluated when making this decision.
      - registry_snapshot_hash: a non-empty string -- the registry state the
        reviewer was looking at when making this decision.
    Binding the decision to the exact candidates AND a snapshot hash (not
    merely "a resolution value") is what lets build_add_mutate_with_evidence()
    detect, inside the lock, that the registry or the live resemblance set
    has moved since the human decided, and fail closed rather than trust a
    decision made against state that no longer exists (PR #157's review)."""
    if duplicate_resolution is None:
        return
    if not isinstance(duplicate_resolution, dict):
        raise ValueError(
            f"duplicate_resolution must be None or a dict with "
            f"resolution/candidate_ids/registry_snapshot_hash, got "
            f"{type(duplicate_resolution).__name__}"
        )
    resolution = duplicate_resolution.get("resolution")
    if resolution not in ("confirmed_new", "actually_duplicate"):
        raise ValueError(
            f"duplicate_resolution['resolution'] must be 'confirmed_new' or "
            f"'actually_duplicate', got {resolution!r}"
        )
    candidate_ids = duplicate_resolution.get("candidate_ids")
    if not isinstance(candidate_ids, (frozenset, tuple)) or not candidate_ids:
        raise ValueError(
            "duplicate_resolution['candidate_ids'] must be a non-empty "
            "frozenset or tuple of the exact candidate record ids the "
            f"reviewer evaluated, got {candidate_ids!r}"
        )
    snapshot_hash = duplicate_resolution.get("registry_snapshot_hash")
    if not isinstance(snapshot_hash, str) or not snapshot_hash.strip():
        raise ValueError(
            "duplicate_resolution['registry_snapshot_hash'] must be a "
            f"non-empty string, got {snapshot_hash!r}"
        )


def build_add_mutate_with_evidence(
    fields,
    *,
    create_request_id,
    creation_event_id,
    submission_id,
    approval,
    creation_action_kind,
    reviewer_allowlist,
    repo=REGISTRY_REPO,
    duplicate_resolution=None,
    captured=None,
):
    """Returns a transaction()-compatible mutate(records)->records closure
    gating mechanism 1's existing safe create path
    (scripts.exhibition_identity_lifecycle.build_add_mutate) behind design
    doc mechanism 2a (durable creation evidence) and mechanism 2b (stripped-
    ID / resemblance detection, informational only). This is this module's
    entire contribution; it introduces no parallel create path of its own.

    fields, approval, and duplicate_resolution are deep-copied immediately,
    before any validation runs -- per PR #157's review ("freeze fields
    before validation and closure to prevent post-validation mutation"), so
    a caller cannot mutate any of them, in place, between when this function
    validates them and when the returned closure actually runs (e.g. under
    attempt_with_retry()'s re-fetch-and-rerun loop). Every reference to
    these values anywhere below -- including inside the returned closure --
    is to the frozen copy, never the caller's original object.

    creation_event_id must be a non-empty string: an immutable identifier of
    whatever event actually created this submission, distinct from
    approval.event_id -- see SelfApprovalActionError.

    Request-shape validation (submission_id well-formedness, approval trust,
    payload-fingerprint binding, act-based creator/approver separation,
    duplicate_resolution shape) runs BEFORE any registry read, at
    build_add_mutate_with_evidence() call time -- mirrors build_add_mutate()'s
    own create_request_id/authorize_create well-formedness checks.
    Registry-state validation (the two whole-registry integrity scans,
    detection, duplicate resolution staleness) runs inside the returned
    mutate() closure, under transaction()'s exclusive lock, so it sees a
    consistent snapshot and composes correctly with concurrent retries via
    attempt_with_retry() exactly the way mechanism 1's own closures do.

    submission_id is canonicalized (see canonicalize_submission_id()) before
    any further use -- every downstream bijection/storage reference is to
    the canonical form, not the caller's original string.

    duplicate_resolution must be None or the dict shape
    _validate_duplicate_resolution_shape() describes. It is only consulted
    when this is not a replay of an already-bound submission_id (a replay
    never re-asks the reviewer a question already answered for this exact
    submission). A resolution of "actually_duplicate" blocks minting
    UNCONDITIONALLY, regardless of what detect_resemblance() currently
    finds -- see ConfirmedDuplicateRequiresReattachError. A resolution of
    "confirmed_new" is only honored if its bound candidate_ids and
    registry_snapshot_hash exactly match what detect_resemblance() and
    _registry_snapshot_hash() find against the actual records snapshot
    being written -- see StaleDuplicateResolutionError.

    repo (defaults to REGISTRY_REPO, this registry's own fixed scope) must
    equal REGISTRY_REPO exactly or SubmissionNotRepoScopedError is raised.
    Stamped onto the minted record alongside submission_id. A durable
    approval-evidence snapshot (event_id, authenticated_actor,
    authenticated_actor_type, performed_via_app, approval_action_kind,
    decision, policy_id, payload_fingerprint) is also stamped onto the
    minted record, under "approval_evidence" -- persisting the evidence
    itself (or an immutable reference to it), not merely the fact that
    evidence existed at validation time, per PR #157's review.

    KNOWN GAP, explicitly unchanged by this layer: a create_request_id that
    already exists in the registry WITHOUT a bound submission_id (e.g. a
    record minted by mechanism 1's build_add_mutate() directly, before this
    evidence gate existed, or by a caller that bypasses this module) is
    treated the same way build_add_mutate()'s own fingerprint-matching
    replay would resolve it -- but this module has no submission evidence
    to validate in that case and does not attempt to retroactively attach
    any. See
    tests/test_exhibition_identity_creation_evidence.py's
    KnownGapsUnchangedByThisLayerTests for a characterization test; closing
    this (deciding whether a legacy mechanism-1-only record should ever be
    allowed to acquire evidence after the fact) is its own separate,
    explicit, future owner-reviewed decision -- not something this
    increment resolves, same discipline as every prior gap note in this
    pipeline."""
    if captured is None:
        captured = {}

    # Freeze first, before any validation -- PR #157's review.
    fields = copy.deepcopy(fields)
    approval = copy.deepcopy(approval)
    duplicate_resolution = copy.deepcopy(duplicate_resolution)

    # Request-shape checks: before any registry read, same discipline
    # build_add_mutate() already uses for its own well-formedness checks.
    submission_id = canonicalize_submission_id(submission_id)
    if repo != REGISTRY_REPO:
        raise SubmissionNotRepoScopedError(
            f"repo={repo!r} does not match this registry's own scope "
            f"({REGISTRY_REPO!r}) -- a reference belonging to a different "
            "repo's issue tracker is never accepted as evidence for this one"
        )
    if not isinstance(creation_action_kind, str) or not creation_action_kind.strip():
        raise InvalidSubmissionIdError(
            f"creation_action_kind must be a non-empty string, got "
            f"{creation_action_kind!r}"
        )
    if not isinstance(creation_event_id, str) or not creation_event_id.strip():
        raise InvalidSubmissionIdError(
            f"creation_event_id must be a non-empty string identifying the "
            f"event that created this submission, got {creation_event_id!r}"
        )
    approval_action_kind = approval.get("approval_action_kind")
    if not isinstance(approval_action_kind, str) or not approval_action_kind.strip():
        raise UntrustedApprovalSourceError(
            f"approval.approval_action_kind must be a non-empty string, got "
            f"{approval_action_kind!r}"
        )
    if approval_action_kind == creation_action_kind:
        raise SelfApprovalActionError(
            f"approval.approval_action_kind={approval_action_kind!r} is identical "
            f"to creation_action_kind={creation_action_kind!r} -- approval must be "
            "a distinct, deliberate action, separate in kind from whatever action "
            "created the submission, even when the same person performs both"
        )
    approval_event_id = approval.get("event_id")
    if not isinstance(approval_event_id, str) or not approval_event_id.strip():
        raise UntrustedApprovalSourceError(
            f"approval.event_id must be a non-empty string, got {approval_event_id!r}"
        )
    if approval_event_id == creation_event_id:
        raise SelfApprovalActionError(
            f"approval.event_id={approval_event_id!r} is identical to "
            f"creation_event_id={creation_event_id!r} -- two different, "
            "arbitrary action-kind strings do not themselves prove two "
            "distinct real-world events occurred; the approval must carry "
            "its own distinct, immutable event identity"
        )
    _validate_duplicate_resolution_shape(duplicate_resolution)
    validate_trusted_approval(
        approval, reviewer_allowlist=reviewer_allowlist, fields=fields,
        submission_id=submission_id, repo=repo, create_request_id=create_request_id,
    )

    def mutate(records):
        if captured is not None:
            # attempt_with_retry() may call this closure more than once
            # against successive, more-current `records` snapshots after a
            # push rejection. A prior call may have optimistically populated
            # `captured["record"]` before this call's own attempt is thrown
            # away; clearing first ensures that if THIS call raises (e.g. a
            # genuine SubmissionBijectionConflictError on the refetched
            # state) before reaching the mint/replay branch below, the
            # caller never observes a stale "record" value that was never
            # actually persisted.
            captured.clear()
        _scan_for_orphaned_idempotency_fields(records)
        _scan_registry_for_malformed_submission_evidence(records)
        _scan_registry_for_malformed_duplicate_resolution_evidence(records)
        submission_to_request, request_to_submission = _scan_for_submission_bijection_violations(records)
        approval_event_scan = _scan_for_approval_event_id_reuse(records)
        event_to_request = approval_event_scan["event_to_request"]

        bound_request_for_this_creation_event = event_to_request.get(creation_event_id)
        if bound_request_for_this_creation_event is not None and bound_request_for_this_creation_event != create_request_id:
            raise ApprovalEventReuseError(
                f"creation_event_id={creation_event_id!r} is already bound, in "
                f"the registry, to create_request_id={bound_request_for_this_creation_event!r} "
                f"-- cannot also use it for create_request_id={create_request_id!r}; "
                "the same real-world event can never be the creating event for "
                "two different submissions"
            )
        bound_request_for_this_approval_event = event_to_request.get(approval["event_id"])
        if bound_request_for_this_approval_event is not None and bound_request_for_this_approval_event != create_request_id:
            raise ApprovalEventReuseError(
                f"approval.event_id={approval['event_id']!r} is already bound, in "
                f"the registry, to create_request_id={bound_request_for_this_approval_event!r} "
                f"-- cannot also use it to approve create_request_id={create_request_id!r}; "
                "the same real-world approval event can never authorize two "
                "different submissions"
            )

        # Cross-path reuse check (round-4 review: "global uniqueness across
        # create AND reattach paths, including creation events"): a create
        # must never silently reuse a creation_event_id/approval.event_id a
        # PRIOR reattachment (scripts.exhibition_identity_mechanism3_reattach)
        # already consumed. The reverse direction (a reattachment must not
        # reuse a create's events) is enforced symmetrically inside
        # build_reattach_mutate() via this same leaf scan.
        reattach_events = scan_reattachment_events(records, expected_repo=repo)
        event_to_submission = reattach_events["event_to_submission"]

        # Global cross-path conflict check (round 5 final check: "reject
        # already-persisted cross-path event/submission conflicts
        # globally") -- runs unconditionally, independent of this call's
        # own ids, catching a conflict that already exists purely between
        # two pre-existing records. See _reject_existing_cross_path_conflicts()'s
        # own docstring and CrossPathRegistryConflictError's for why this is
        # a distinct check from the reactive ones immediately below.
        _reject_existing_cross_path_conflicts(
            create_event_to_request=event_to_request,
            create_submission_to_request=submission_to_request,
            reattach_event_to_submission=event_to_submission,
            reattach_submission_to_target=reattach_events["submission_to_target"],
        )

        if creation_event_id in event_to_submission:
            raise ApprovalEventReuseError(
                f"creation_event_id={creation_event_id!r} is already bound, in "
                "the registry, to a reattachment onto "
                f"{reattach_events['submission_to_target'][event_to_submission[creation_event_id]]!r} "
                f"-- cannot also use it for create_request_id={create_request_id!r}; "
                "the same real-world event can never authorize two different "
                "mutations, whether a create or a reattach"
            )
        if approval["event_id"] in event_to_submission:
            raise ApprovalEventReuseError(
                f"approval.event_id={approval['event_id']!r} is already bound, in "
                "the registry, to a reattachment onto "
                f"{reattach_events['submission_to_target'][event_to_submission[approval['event_id']]]!r} "
                f"-- cannot also use it to approve create_request_id={create_request_id!r}; "
                "the same real-world approval event can never authorize two "
                "different mutations, whether a create or a reattach"
            )

        # Cross-path submission reuse check (round 5 review: "...and
        # cross-path submission reuse"): a submission_id already consumed by
        # a PRIOR reattachment must never also be usable to mint a brand-new
        # create -- the same real-world submission (e.g. the same GitHub
        # issue) can only ever justify one kind of mutation, not both. The
        # reverse direction (a reattachment must not reuse a create's own
        # submission_id) is enforced symmetrically inside
        # build_reattach_mutate() via this same leaf scan's
        # "submission_to_target" map.
        if submission_id in reattach_events["submission_to_target"]:
            raise SubmissionBijectionConflictError(
                f"submission_id={submission_id!r} is already bound, in the "
                "registry, to a reattachment onto "
                f"{reattach_events['submission_to_target'][submission_id]!r} "
                f"-- cannot also use it to mint create_request_id="
                f"{create_request_id!r}; the same real-world submission can "
                "never justify both a create and a reattach"
            )

        bound_submission_for_this_request = request_to_submission.get(create_request_id)
        if bound_submission_for_this_request is not None and bound_submission_for_this_request != submission_id:
            raise SubmissionBijectionConflictError(
                f"create_request_id={create_request_id!r} is already bound to "
                f"submission_id={bound_submission_for_this_request!r} -- cannot "
                f"rebind it to {submission_id!r}"
            )
        bound_request_for_this_submission = submission_to_request.get(submission_id)
        if bound_request_for_this_submission is not None and bound_request_for_this_submission != create_request_id:
            raise SubmissionBijectionConflictError(
                f"submission_id={submission_id!r} is already bound to "
                f"create_request_id={bound_request_for_this_submission!r} -- "
                f"cannot also bind it to {create_request_id!r}"
            )

        is_replay = bound_request_for_this_submission == create_request_id and bound_request_for_this_submission is not None

        if is_replay:
            # Round 5 review: "Create replay still lacks exact persisted
            # evidence comparison unlike reattach" -- a true replay must be
            # byte-for-byte identical to what this submission_id already
            # persisted, mirroring build_reattach_mutate()'s identical
            # discipline for its own replay case.
            existing_record = next(
                (r for r in records if r.get("submission_id") == submission_id), None,
            )
            expected_creation_evidence = {
                "creation_event_id": creation_event_id,
                "creation_action_kind": creation_action_kind,
            }
            expected_approval_evidence = {
                "event_id": approval["event_id"],
                "authenticated_actor": approval["authenticated_actor"],
                "authenticated_actor_type": approval["authenticated_actor_type"],
                "performed_via_app": approval["performed_via_app"],
                "approval_action_kind": approval["approval_action_kind"],
                "decision": approval["decision"],
                "policy_id": approval["policy_id"],
                "payload_fingerprint": approval["payload_fingerprint"],
            }
            # duplicate_resolution is only compared when THIS call actually
            # supplies one -- round 3's established idempotency contract
            # (test_replay_never_re_triggers_detection) deliberately lets a
            # replay omit duplicate_resolution entirely without re-asking
            # the reviewer a question already answered for this exact
            # submission; omitting it on replay is a no-op, not a mismatch.
            # Resupplying one on replay, however, must still match exactly
            # what was persisted the first time -- a resupplied-but-
            # different decision is exactly the kind of silent evidence
            # mutation this check exists to catch.
            mismatch = (
                existing_record is None
                or existing_record.get("repo") != repo
                or existing_record.get("creation_evidence") != expected_creation_evidence
                or existing_record.get("approval_evidence") != expected_approval_evidence
            )
            if not mismatch and duplicate_resolution is not None:
                expected_duplicate_resolution_evidence = {
                    "resolution": duplicate_resolution["resolution"],
                    "candidate_ids": sorted(duplicate_resolution["candidate_ids"]),
                    "registry_snapshot_hash": duplicate_resolution["registry_snapshot_hash"],
                }
                mismatch = existing_record.get("duplicate_resolution_evidence") != expected_duplicate_resolution_evidence
            if mismatch:
                raise CreateReplayEvidenceMismatchError(
                    f"submission_id={submission_id!r} is already bound to "
                    f"create_request_id={create_request_id!r}, but this call's "
                    "evidence does not exactly match what was persisted the "
                    "first time -- a true replay must be byte-for-byte "
                    f"identical. Stored record: {existing_record!r}. This "
                    f"call's expected creation_evidence={expected_creation_evidence!r}, "
                    f"approval_evidence={expected_approval_evidence!r}"
                )

        if not is_replay:
            label, candidate_ids = detect_resemblance(fields, records)

            if duplicate_resolution is not None and duplicate_resolution["resolution"] == "actually_duplicate":
                # Unconditional: never gated behind `label is not None`. A
                # reviewer's explicit "this is a duplicate" decision must
                # never be silently overridden by live detection no longer
                # agreeing -- raising here never mints either way, so this
                # is maximally safe regardless of staleness. PR #157's
                # review: this is the fix for the exact bug where the prior
                # revision only checked this branch inside `if label is not
                # None`, letting a stale/missed detection silently let a
                # mint through despite an explicit human duplicate call.
                raise ConfirmedDuplicateRequiresReattachError(
                    "reviewer confirmed this is a duplicate -- route to "
                    "mechanism 3's pending_review reattachment path instead "
                    "of minting a new record"
                )

            if label is not None and duplicate_resolution is None:
                raise DuplicateResolutionRequiredError(
                    f"detection flagged this submission as {label!r}; an "
                    "explicit reviewer choice (confirmed_new/actually_duplicate) "
                    "is required before create may proceed"
                )

            if duplicate_resolution is not None:
                # duplicate_resolution["resolution"] == "confirmed_new" here
                # (actually_duplicate already raised, unconditionally, above,
                # regardless of label). Round 3 review: these staleness
                # checks must run whenever a confirmed_new resolution was
                # supplied, NOT only when label happens to still be non-None
                # right now. A reviewer's decision was bound to a specific
                # candidate_ids set and registry_snapshot_hash at the moment
                # they looked; if live detection against the CURRENT records
                # snapshot no longer finds that same candidate set -- even
                # because it now finds NOTHING AT ALL (label is None, so
                # candidate_ids is the empty frozenset) -- that is still the
                # registry having moved since the human decided, and must
                # fail closed exactly like any other staleness, not be
                # silently treated as "no resemblance now, so the old
                # decision's own bindings no longer matter". Previously this
                # whole block was nested inside `if label is not None:`,
                # which skipped both checks entirely the moment resemblance
                # disappeared, letting a stale/forged confirmed_new decision
                # (bound to a past candidate set and snapshot that no longer
                # exist) silently authorize a mint.
                if duplicate_resolution["candidate_ids"] != candidate_ids:
                    raise StaleDuplicateResolutionError(
                        f"duplicate_resolution was bound to candidate_ids="
                        f"{duplicate_resolution['candidate_ids']!r}, but detection "
                        f"against the actual records snapshot being written now "
                        f"finds candidate_ids={candidate_ids!r} -- the resemblance "
                        "set has moved since the reviewer decided (including to "
                        "no resemblance at all); a fresh review against current "
                        "state is required"
                    )
                if duplicate_resolution["registry_snapshot_hash"] != _registry_snapshot_hash(records):
                    raise StaleDuplicateResolutionError(
                        "duplicate_resolution's registry_snapshot_hash does not "
                        "match the actual records snapshot being written now -- "
                        "the registry has moved since the reviewer decided; a "
                        "fresh review against current state is required"
                    )

                # Round 5 review: "bind confirmed_new decision/candidates/
                # snapshot to approval content" -- duplicate_resolution is
                # a bare caller-asserted dict with no independent retrieval
                # step behind it (unlike build_reattach_mutate()'s identical
                # verified_candidate_ids/verified_registry_snapshot_hash
                # requirement, round 4's review). The approval must instead
                # carry verified_duplicate_resolution/verified_candidate_ids/
                # verified_registry_snapshot_hash that exactly match THIS
                # call's own duplicate_resolution -- these can only
                # correctly originate from
                # ingest_verified_confirmed_new_approval_event(), never a
                # bare assertion sitting directly on the approval dict with
                # no independent retrieval behind it. (duplicate_resolution
                # here is always "confirmed_new" -- "actually_duplicate"
                # already raised, unconditionally, above.)
                if approval.get("verified_duplicate_resolution") != duplicate_resolution["resolution"]:
                    raise UntrustedApprovalSourceError(
                        f"approval.verified_duplicate_resolution="
                        f"{approval.get('verified_duplicate_resolution')!r} does "
                        f"not match this request's duplicate_resolution['resolution']="
                        f"{duplicate_resolution['resolution']!r} -- the approved "
                        "duplicate-resolution decision must come from "
                        "independently verified event content (see "
                        "ingest_verified_confirmed_new_approval_event()), not "
                        "merely be asserted consistently by the caller"
                    )
                if approval.get("verified_candidate_ids") != duplicate_resolution["candidate_ids"]:
                    raise UntrustedApprovalSourceError(
                        f"approval.verified_candidate_ids="
                        f"{approval.get('verified_candidate_ids')!r} does not "
                        f"match this request's duplicate_resolution['candidate_ids']="
                        f"{duplicate_resolution['candidate_ids']!r} -- the approved "
                        "candidate set must come from independently verified "
                        "event content, not merely be asserted consistently by "
                        "the caller"
                    )
                if approval.get("verified_registry_snapshot_hash") != duplicate_resolution["registry_snapshot_hash"]:
                    raise UntrustedApprovalSourceError(
                        f"approval.verified_registry_snapshot_hash="
                        f"{approval.get('verified_registry_snapshot_hash')!r} does "
                        "not match this request's "
                        f"duplicate_resolution['registry_snapshot_hash']="
                        f"{duplicate_resolution['registry_snapshot_hash']!r} -- the "
                        "approved registry state must come from independently "
                        "verified event content, not merely be asserted "
                        "consistently by the caller"
                    )

        before_count = len(records)
        inner_mutate = build_add_mutate(
            fields, captured, create_request_id=create_request_id, authorize_create=True,
        )
        new_records = inner_mutate(records)
        minted_fresh = len(new_records) == before_count + 1
        if minted_fresh:
            captured["record"]["submission_id"] = submission_id
            captured["record"]["repo"] = repo
            captured["record"]["approval_evidence"] = {
                "event_id": approval["event_id"],
                "authenticated_actor": approval["authenticated_actor"],
                "authenticated_actor_type": approval["authenticated_actor_type"],
                "performed_via_app": approval["performed_via_app"],
                "approval_action_kind": approval["approval_action_kind"],
                "decision": approval["decision"],
                "policy_id": approval["policy_id"],
                "payload_fingerprint": approval["payload_fingerprint"],
            }
            # Round 3 review: persist creation evidence too, not only
            # approval evidence -- previously creation_event_id/
            # creation_action_kind were validated (SelfApprovalActionError)
            # but never durably stamped onto the record, so a later audit of
            # the registry alone could not reconstruct what creating event
            # this gate had actually checked against. Also feeds
            # _scan_for_approval_event_id_reuse() above on future calls.
            captured["record"]["creation_evidence"] = {
                "creation_event_id": creation_event_id,
                "creation_action_kind": creation_action_kind,
            }
            if duplicate_resolution is not None:
                # Only present when mechanism 2b's detection actually
                # required a reviewer decision for THIS create (i.e. a
                # confirmed_new resolution was consulted and passed
                # validation above) -- round 3 review: "persist duplicate
                # decision/candidate IDs/snapshot in immutable evidence",
                # so a later audit can see exactly what a reviewer looked at
                # and decided, not merely that create proceeded.
                captured["record"]["duplicate_resolution_evidence"] = {
                    "resolution": duplicate_resolution["resolution"],
                    "candidate_ids": sorted(duplicate_resolution["candidate_ids"]),
                    "registry_snapshot_hash": duplicate_resolution["registry_snapshot_hash"],
                }
        elif not is_replay:
            # build_add_mutate() itself resolved this as a mechanism-1-level
            # replay (matching create_request_id + fingerprint) even though
            # no submission_id was bound for this create_request_id in the
            # registry yet -- a legacy mechanism-1-only record. See this
            # function's own "KNOWN GAP" docstring section above.
            raise SubmissionBijectionConflictError(
                f"create_request_id={create_request_id!r} already resolves to an "
                "existing record with no bound submission_id (a legacy "
                "mechanism-1-only create) -- this evidence gate does not "
                "retroactively attach evidence to a pre-existing record"
            )
        return new_records

    return mutate
