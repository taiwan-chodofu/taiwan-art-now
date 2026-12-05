"""Scoped implementation of durable create idempotency + explicit create
provenance on top of the EXISTING lifecycle writer (scripts/
exhibition_identity_lifecycle.py's build_add_mutate()/add_exhibition()) --
not a third mechanism. Scope and gate per ChatGPT's review of PR #138
commit 7056bbc (GO to merge) and the follow-up proposal it approved, see
docs/ai-handoff/CURRENT.md and
docs/exhibition-identity-idempotency-design-proposal.md.

Everything here runs against disposable bare-git scratch repositories
created under tempfile.TemporaryDirectory() and destroyed afterward, or
against bare in-memory record lists with no git/transaction() involved at
all for the pure-mutate-closure tests -- never the real
exhibition_identity_registry.json, never manual_exhibitions.json, never a
real remote, never app.py's routes. No production write, no route
registration, no flag activation, no old-cron change, no backfill.

STILL SCRATCH-ONLY, STILL NOT A PRODUCTION DECISION: this closes two of
the design proposal's three mechanisms (durable idempotency keys; a
cut-down form of "authorization for genuinely new records" via the
authorize_create flag) using the existing writer's own storage (the
mapping lives as two extra fields directly on the record, written in the
exact same save_snapshot() call as the record itself -- not a separate
sidecar file, not a separate commit). It deliberately does NOT implement
mechanism 3 (fail-closed handling for a record that already exists but
lost its exhibition_id) and does NOT implement full external-provenance
metadata (which process/job/workflow run initiated a request) -- both
remain open, documented gaps; see
test_stripped_id_gap_is_unchanged_by_idempotency_layer below and
docs/exhibition-identity-idempotency-design-proposal.md section 2/3.

HOLD-fix (ChatGPT review of commit c1270e6): authorize_create defaulted to
True and an omitted/None create_request_id skipped authorization
entirely -- opt-in safety, not explicit authorization. Fixed: the safe
path now requires a valid non-empty-string create_request_id
(InvalidCreateRequestError otherwise) and defaults authorize_create to
False; the pre-idempotency no-key behavior moved to an explicitly
separate pair of functions, add_exhibition_legacy()/
build_add_mutate_legacy(), not reachable by omitting this path's kwargs.
Also added: create_request_id/create_request_fingerprint immutability
through edit/archive (update_record() now rejects any changes payload
touching either field); a whole-registry orphan-field scan that catches
a record with exactly one of the two fields even when unrelated to the
key being resolved; and fresh-remote verification for the ambiguous-push
scenario (scripts/exhibition_identity_dry_run_pipeline.py's
run_dry_run_create_idempotent_retry() now clones the bare remote again
after attempt_with_retry() returns, rather than trusting its own working
clone).

Second, focused HOLD-fix (ChatGPT review of commit 0c92a77): two bugs
survived the first fix. (1) authorize_create was checked with bare
truthiness (`if not authorize_create`), so the STRING 'false' -- truthy in
Python -- would have been treated as authorized. Fixed: authorize_create
is now strictly type-checked to the literal bool True/False; anything else
raises InvalidCreateRequestError. (2) The orphan scan compared two
VALIDITY booleans, which conflated "field absent" with "field present but
malformed" (both produced False), so two present-but-invalid fields could
look identical to two legitimately-absent fields and escape detection
entirely. Fixed: the scan now checks presence (`is not None`) separately
from well-formedness (a non-whitespace-only string key; a 64-char
lowercase SHA256 hex fingerprint), and also now detects a create_request_id
shared by any two records anywhere in the registry, not only against the
current request's own key. See SecondHoldFixTests below, and
docs/exhibition-identity-idempotency-design-proposal.md's matching
"Second HOLD-fix correction" section. This fix does not add any new
detection capability beyond these two named defects -- "both fields
removed together" remains exactly as undetectable as before, by design
(see KnownGapsUnchangedByThisLayerTests)."""
import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.exhibition_identity_commit_with_retry import attempt_with_retry
from scripts.exhibition_identity_dry_run_pipeline import (
    run_dry_run_create_idempotent_retry,
    run_dry_run_same_request_concurrent_creation,
)
from scripts.exhibition_identity_lifecycle import (
    CorruptIdempotencyRecordError,
    CreateNotAuthorizedError,
    IdempotencyConflictError,
    InvalidCreateRequestError,
    add_exhibition,
    add_exhibition_legacy,
    build_add_mutate,
    build_add_mutate_legacy,
)
from scripts.exhibition_identity_snapshot import load_snapshot, save_snapshot
from scripts.exhibition_public_url import public_path
from tests.test_exhibition_identity_scratch_pilot import (
    REAL_REGISTRY_PATH,
    _REAL_REGISTRY_BYTES_AT_IMPORT,
)

_GIT_AVAILABLE = subprocess.run(["git", "--version"], capture_output=True).returncode == 0


class _RealRegistryUntouchedMixin(unittest.TestCase):
    """Same safety net as ScratchPilotTestCase in
    test_exhibition_identity_scratch_pilot.py, repeated here (not
    subclassed from there) so this file has no import-order coupling to
    that module's test collection -- only to its plain helper/constants."""

    def tearDown(self):
        self.assertEqual(
            REAL_REGISTRY_PATH.read_bytes(),
            _REAL_REGISTRY_BYTES_AT_IMPORT,
            "production exhibition_identity_registry.json was modified by a scratch-only test",
        )


class PureMutateClosureTests(_RealRegistryUntouchedMixin):
    """No git, no transaction() -- build_add_mutate()'s closure is called
    directly against plain in-memory record lists. Exercises the five
    design decisions that don't need a real git retry to demonstrate:
    idempotent replay, same-key/different-payload conflict, missing/
    corrupt mapping fail-closed, authorization for a genuinely-new key,
    and that the no-key path is completely unaffected."""

    def test_no_create_request_id_mints_exactly_as_before_on_the_legacy_path(self):
        """Everyday manual exhibition entry: the EXPLICITLY SEPARATE legacy
        path (build_add_mutate_legacy()/add_exhibition_legacy()) behaves
        exactly as the original no-idempotency code always did -- no
        idempotency bookkeeping on the record, no new failure mode. This
        is a different function from build_add_mutate() now (see the HOLD
        fix: the safe path no longer has an implicit no-key fallback)."""
        captured = {}
        mutate = build_add_mutate_legacy({"museum": "m1", "title_zh": "展覽一"}, captured)
        records = mutate([])
        self.assertEqual(len(records), 1)
        self.assertNotIn("create_request_id", records[0])
        self.assertNotIn("create_request_fingerprint", records[0])
        self.assertEqual(captured["record"]["exhibition_id"], records[0]["exhibition_id"])

    def test_safe_path_rejects_omitted_create_request_id_default_deny(self):
        """HOLD fix: the safe path (build_add_mutate()) must not silently
        behave like the legacy path when create_request_id is omitted --
        that was "opt-in safety, not explicit authorization" per the
        review. Omitting it now raises, it does not mint."""
        with self.assertRaises(InvalidCreateRequestError):
            build_add_mutate({"museum": "m1", "title_zh": "展覽一"})

    def test_safe_path_rejects_none_create_request_id(self):
        with self.assertRaises(InvalidCreateRequestError):
            build_add_mutate({"museum": "m1", "title_zh": "展覽一"}, create_request_id=None)

    def test_safe_path_rejects_empty_string_create_request_id(self):
        with self.assertRaises(InvalidCreateRequestError):
            build_add_mutate({"museum": "m1", "title_zh": "展覽一"}, create_request_id="")

    def test_safe_path_rejects_non_string_create_request_id_int(self):
        with self.assertRaises(InvalidCreateRequestError):
            build_add_mutate({"museum": "m1", "title_zh": "展覽一"}, create_request_id=12345)

    def test_safe_path_rejects_non_string_create_request_id_list(self):
        with self.assertRaises(InvalidCreateRequestError):
            build_add_mutate({"museum": "m1", "title_zh": "展覽一"}, create_request_id=["req-1"])

    def test_authorize_create_omitted_now_defaults_to_false_and_is_rejected(self):
        """HOLD fix: authorize_create used to default to True (opt-in
        safety). It now defaults to False -- omitting it on a genuinely
        new key must raise, not mint."""
        mutate = build_add_mutate({"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-omitted-auth")
        with self.assertRaises(CreateNotAuthorizedError):
            mutate([])

    def test_authorize_create_explicit_false_with_valid_key_is_rejected(self):
        mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-explicit-false", authorize_create=False,
        )
        with self.assertRaises(CreateNotAuthorizedError):
            mutate([])

    def test_no_key_and_authorize_create_false_is_rejected_for_invalid_key_not_silently_ignored(self):
        """The exact combination the HOLD review called out by name: under
        the old code, create_request_id=None made the entire idempotency
        block (including the authorize_create check) a no-op, so "no key +
        authorize_create=False" silently minted anyway. It must now be
        denied -- and denied for being an invalid key (InvalidCreateRequestError),
        not treated as "nothing to authorize, so there's nothing to deny"."""
        with self.assertRaises(InvalidCreateRequestError):
            build_add_mutate({"museum": "m1", "title_zh": "展覽一"}, create_request_id=None, authorize_create=False)

    def test_unresolved_key_with_authorize_create_true_mints_and_stamps_record(self):
        fields = {"museum": "m1", "title_zh": "展覽一"}
        captured = {}
        mutate = build_add_mutate(fields, captured, create_request_id="req-1", authorize_create=True)
        records = mutate([])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["create_request_id"], "req-1")
        self.assertIsInstance(records[0]["create_request_fingerprint"], str)
        self.assertTrue(records[0]["create_request_fingerprint"])

    def test_unresolved_key_with_authorize_create_false_raises_not_minting(self):
        """Design decision 6: authorization for genuinely new records. An
        unresolved create_request_id must never, by itself, authorize a
        mint -- the caller must explicitly assert authorize_create=True."""
        fields = {"museum": "m1", "title_zh": "展覽一"}
        mutate = build_add_mutate(fields, create_request_id="req-never-seen", authorize_create=False)
        with self.assertRaises(CreateNotAuthorizedError):
            mutate([])

    def test_same_key_same_payload_is_idempotent_replay_no_duplicate(self):
        """Design decision 4 (pure-closure half): a retried create with the
        same key and same payload resolves to the existing record; no
        second record is minted."""
        fields = {"museum": "m1", "title_zh": "展覽一"}
        first_mutate = build_add_mutate(fields, create_request_id="req-1", authorize_create=True)
        records = first_mutate([])
        original_id = records[0]["exhibition_id"]

        # The retry deliberately omits authorize_create (uses the new
        # default False): a replay that resolves to an EXISTING record
        # must succeed regardless, since nothing new is being minted --
        # authorize_create only gates the "no match found" mint branch.
        captured_retry = {}
        retry_mutate = build_add_mutate(dict(fields), captured_retry, create_request_id="req-1")
        replayed = retry_mutate(records)

        self.assertEqual(replayed, records, "idempotent replay must not mutate the record list at all")
        self.assertEqual(captured_retry["record"]["exhibition_id"], original_id)

    def test_same_key_different_payload_raises_conflict_not_silent_either_way(self):
        """Design decision 3: same-key/different-payload conflict. Must be
        detectable and explicit -- not a silent return of the old record,
        not a silent new mint."""
        first_mutate = build_add_mutate({"museum": "m1", "title_zh": "展覽A"}, create_request_id="req-1", authorize_create=True)
        records = first_mutate([])

        # No authorize_create here either: a same-key/different-payload
        # conflict must be detected and raised regardless of the second
        # caller's authorize_create value -- it is a conflict, not a mint
        # decision.
        conflicting_mutate = build_add_mutate({"museum": "m1", "title_zh": "展覽B（不同內容）"}, create_request_id="req-1")
        with self.assertRaises(IdempotencyConflictError):
            conflicting_mutate(records)
        # The attempted conflicting mutate must not have been applied as a
        # side effect either -- mutate() only returns a new list, it never
        # mutates its input, so re-checking the original `records` here is
        # really asserting mutate() raised before constructing any result.
        self.assertEqual(len(records), 1)

    def test_missing_fingerprint_on_matching_record_fails_closed(self):
        """Design decision 5: missing/corrupt mapping fail-closed. A record
        that carries this create_request_id but no valid fingerprint field
        must not be silently treated as "no prior request" (which would
        mint a duplicate) nor as "an automatic match" (which would risk
        resolving to the wrong record for the wrong reason)."""
        corrupt_prior = {
            "exhibition_id": "11111111-1111-4111-8111-111111111111",
            "museum": "m1", "title_zh": "展覽一", "slugs": {"zh": "zhan-lan-yi"},
            "create_request_id": "req-1",
            # create_request_fingerprint deliberately absent.
        }
        mutate = build_add_mutate({"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-1")
        with self.assertRaises(CorruptIdempotencyRecordError):
            mutate([corrupt_prior])

    def test_non_string_fingerprint_on_matching_record_fails_closed(self):
        corrupt_prior = {
            "exhibition_id": "11111111-1111-4111-8111-111111111111",
            "museum": "m1", "title_zh": "展覽一", "slugs": {"zh": "zhan-lan-yi"},
            "create_request_id": "req-1",
            "create_request_fingerprint": 12345,
        }
        mutate = build_add_mutate({"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-1")
        with self.assertRaises(CorruptIdempotencyRecordError):
            mutate([corrupt_prior])

    def test_duplicate_create_request_id_on_existing_records_fails_closed(self):
        """A hand-corrupted or buggy registry with two records already
        sharing one create_request_id must never be resolved by silently
        picking either one."""
        # THIRD HOLD fix: these previously used the placeholder fingerprint
        # "x", which is not a well-formed 64-char SHA256 hex digest -- so
        # the malformed-fingerprint check (now ordered before the
        # duplicate-key check in the scan) fired first, and this test was
        # silently exercising the wrong assertion path. A real, well-formed
        # fingerprint is used here so the test actually exercises
        # duplicate-key detection specifically.
        valid_fingerprint = "d579ebd415d336df50520724afc415938e4006e876283bff31a8697df454422f"
        dupe_a = {
            "exhibition_id": "11111111-1111-4111-8111-111111111111",
            "museum": "m1", "title_zh": "展覽一", "slugs": {"zh": "a"},
            "create_request_id": "req-1", "create_request_fingerprint": valid_fingerprint,
        }
        dupe_b = {
            "exhibition_id": "22222222-2222-4222-8222-222222222222",
            "museum": "m1", "title_zh": "展覽二", "slugs": {"zh": "b"},
            "create_request_id": "req-1", "create_request_fingerprint": valid_fingerprint,
        }
        mutate = build_add_mutate({"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-1")
        with self.assertRaises(CorruptIdempotencyRecordError):
            mutate([dupe_a, dupe_b])

    def test_orphan_fingerprint_without_key_fails_closed_even_for_an_unrelated_lookup(self):
        """HOLD fix: an "orphan fingerprint" (create_request_fingerprint
        present, create_request_id missing/None) on some OTHER record must
        be caught by the whole-registry scan even when the current
        create_request_id being resolved is a completely different key --
        a match-scoped check alone would never see this record at all,
        since it never matches create_request_id=="req-current"."""
        orphan_fingerprint_record = {
            "exhibition_id": "33333333-3333-4333-8333-333333333333",
            "museum": "m1", "title_zh": "展覽三", "slugs": {"zh": "c"},
            "create_request_fingerprint": "orphaned-fingerprint-with-no-key",
            # create_request_id deliberately absent.
        }
        mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-current", authorize_create=True,
        )
        with self.assertRaises(CorruptIdempotencyRecordError):
            mutate([orphan_fingerprint_record])

    def test_orphan_key_without_fingerprint_fails_closed_even_for_an_unrelated_lookup(self):
        """Mirror case: create_request_id present and valid, but
        create_request_fingerprint missing entirely (not merely invalid),
        on a record unrelated to the key currently being resolved."""
        orphan_key_record = {
            "exhibition_id": "44444444-4444-4444-8444-444444444444",
            "museum": "m1", "title_zh": "展覽四", "slugs": {"zh": "d"},
            "create_request_id": "req-some-other-key",
            # create_request_fingerprint deliberately absent.
        }
        mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-current", authorize_create=True,
        )
        with self.assertRaises(CorruptIdempotencyRecordError):
            mutate([orphan_key_record])

    def test_add_exhibition_wrapper_exposes_the_same_kwargs(self):
        """add_exhibition() (the simple, non-retry-stack entry point) must
        offer the identical create_request_id/authorize_create contract,
        since it is a thin wrapper around build_add_mutate() -- not a
        second implementation."""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "registry.json"
            save_snapshot(path, [], initialize=True)
            first = add_exhibition(
                path, {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-1", authorize_create=True,
            )
            # Second call deliberately omits authorize_create (defaults
            # False): replaying an already-resolved key must succeed
            # regardless, since it mints nothing new.
            second = add_exhibition(path, {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-1")
            self.assertEqual(first["exhibition_id"], second["exhibition_id"])
            after = load_snapshot(path)
            self.assertEqual(len(after), 1, "second call must not have minted a duplicate")


@unittest.skipUnless(_GIT_AVAILABLE, "git binary is required")
class RetryStackIdempotencyTests(_RealRegistryUntouchedMixin):
    """The two proposed acceptance tests the HOLD-fix review explicitly
    called out as missing from the original scope, both driven through the
    real attempt_with_retry() git stack against disposable scratch
    repositories -- not just the pure-closure tests above."""

    def test_retry_after_ambiguous_push_outcome_resolves_to_one_record(self):
        """Proposed acceptance test 1. The first attempt_with_retry() push
        genuinely lands on the remote but is reported to the client as
        failed; the retry must resolve to the already-landed record
        instead of minting a duplicate."""
        with tempfile.TemporaryDirectory() as d:
            report = run_dry_run_create_idempotent_retry(
                {"museum": "m1", "title_zh": "曖昧推送"}, create_request_id="req-ambiguous-1", scratch_dir=d,
            )
        self.assertGreater(
            report["attempts"], 1,
            "the ambiguous-push injection should have forced attempt_with_retry() to retry",
        )
        self.assertEqual(report["final_count"], 1, "exactly one record, no duplicate from the ambiguous retry")
        self.assertEqual(len(set(report["final_ids"])), 1)

    def test_same_request_concurrent_creation_collapses_to_one_record(self):
        """Proposed acceptance test 2. Two independent clones submit the
        literal same create request (same create_request_id, same fields)
        at the same time; both must resolve to the same single
        exhibition_id, and the registry must contain exactly one record
        for it -- stricter than run_dry_run_concurrent_race(), which only
        proves two DIFFERENT mutations both land."""
        with tempfile.TemporaryDirectory() as d:
            report = run_dry_run_same_request_concurrent_creation(
                {"museum": "m1", "title_zh": "同一請求並行"}, create_request_id="req-same-1", scratch_dir=d,
            )
        self.assertEqual(report["attempts_first"], 1, "first caller should land on its first attempt")
        self.assertGreater(
            report["attempts_second"], 1,
            "second caller's push should have been rejected at least once by first's landed commit, "
            "forcing a real retry that then discovers the idempotent match",
        )
        self.assertEqual(
            report["exhibition_id_first"], report["exhibition_id_second"],
            "both callers of the literal same create request must resolve to the SAME exhibition_id",
        )
        self.assertEqual(report["final_count"], 1, "exactly one record in the registry for this create_request_id")

    def test_idempotency_mapping_survives_a_push_rejection_retry_for_a_different_key(self):
        """Durable retention (design decision 4) also means: an EXISTING
        idempotency mapping for one key must not be disturbed by an
        unrelated create (different key) retrying past a push rejection.
        Seeds one idempotent record (key A), then creates a second,
        unrelated record (key B) through the same remote and confirms both
        mappings -- and both exhibition_ids -- are intact afterward."""
        with tempfile.TemporaryDirectory() as d:
            scratch_dir = Path(d)
            from scripts.exhibition_identity_dry_run_pipeline import _new_scratch_repo
            registry, _run, bare, work = _new_scratch_repo(scratch_dir)
            captured_a = {}
            attempt_with_retry(
                registry,
                build_add_mutate({"museum": "m1", "title_zh": "A"}, captured_a, create_request_id="req-A", authorize_create=True),
                "create A", run=_run,
            )
            captured_b = {}
            attempt_with_retry(
                registry,
                build_add_mutate({"museum": "m1", "title_zh": "B"}, captured_b, create_request_id="req-B", authorize_create=True),
                "create B", run=_run,
            )
            final = load_snapshot(registry)
        self.assertEqual(len(final), 2)
        by_request_id = {r["create_request_id"]: r["exhibition_id"] for r in final}
        self.assertEqual(by_request_id["req-A"], captured_a["record"]["exhibition_id"])
        self.assertEqual(by_request_id["req-B"], captured_b["record"]["exhibition_id"])


@unittest.skipUnless(_GIT_AVAILABLE, "git binary is required")
class PreservationOfExistingBehaviorTests(_RealRegistryUntouchedMixin):
    """Design constraint "keep everyday manual exhibition entry simple" +
    general regression coverage: records and call sites untouched by any
    idempotent-create logic must behave exactly as PR #138 already proved,
    and the existing no-key create path must still match PR #138's
    Scenario1CreateBaselineTest exactly."""

    def test_add_exhibition_legacy_without_create_request_id_matches_pre_existing_behavior(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "registry.json"
            save_snapshot(path, [], initialize=True)
            first = add_exhibition_legacy(path, {"museum": "m1", "title_zh": "展覽一"})
            second = add_exhibition_legacy(path, {"museum": "m1", "title_zh": "展覽一"})
        # add_exhibition_legacy(): the pre-existing, unprotected behavior
        # (PR #138's KNOWN_GAP #1), completely unaffected by this file's
        # additions. add_exhibition() itself no longer has a no-key mode
        # at all (HOLD fix) -- this explicitly-separate legacy entry point
        # is what preserves the old behavior.
        self.assertNotEqual(first["exhibition_id"], second["exhibition_id"])

    def test_edit_and_archive_unaffected_by_idempotency_fields(self):
        """A record created with create_request_id set must still be
        editable/archivable exactly as any other record -- the extra
        create_request_id/create_request_fingerprint fields on it must not
        interfere with build_change_mutate()'s identity lookup or the
        slug-mutation-rejection invariant."""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "registry.json"
            save_snapshot(path, [], initialize=True)
            created = add_exhibition(
                path, {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-1", authorize_create=True,
            )
            identity = created["exhibition_id"]
            url_before = public_path(created, "zh")

            from scripts.exhibition_identity_lifecycle import edit_exhibition, archive_exhibition
            edited = edit_exhibition(path, identity, {"title_zh": "展覽一（已編輯）"})
            self.assertEqual(edited["exhibition_id"], identity)
            self.assertEqual(public_path(edited, "zh"), url_before)
            self.assertEqual(edited["create_request_id"], "req-1", "edit must not strip provenance fields")
            self.assertEqual(
                edited["create_request_fingerprint"], created["create_request_fingerprint"],
                "edit must not alter the stored fingerprint either",
            )

            archived = archive_exhibition(path, identity)
            self.assertEqual(archived["identity_lifecycle"], "archived")
            self.assertEqual(archived["exhibition_id"], identity)
            self.assertEqual(archived["create_request_id"], "req-1")
            self.assertEqual(archived["create_request_fingerprint"], created["create_request_fingerprint"])

    def test_edit_cannot_strip_create_request_id_via_changes_payload(self):
        """HOLD fix: "ensure request key/fingerprint cannot be edited or
        stripped by ordinary lifecycle updates" -- an edit payload that
        explicitly tries to touch create_request_id must be rejected, the
        same way exhibition_id and slugs already are, not silently
        applied."""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "registry.json"
            save_snapshot(path, [], initialize=True)
            created = add_exhibition(
                path, {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-1", authorize_create=True,
            )
            identity = created["exhibition_id"]

            from scripts.exhibition_identity_lifecycle import edit_exhibition
            with self.assertRaises(ValueError):
                edit_exhibition(path, identity, {"create_request_id": "req-stripped-or-replaced"})
            with self.assertRaises(ValueError):
                edit_exhibition(path, identity, {"create_request_fingerprint": "tampered"})
            # Even a no-op "change" to the exact same value must be
            # rejected -- these fields must never appear in a `changes`
            # payload at all, by design.
            with self.assertRaises(ValueError):
                edit_exhibition(path, identity, {"create_request_id": created["create_request_id"]})

    def test_archive_cannot_strip_create_request_id_via_changes_payload(self):
        """build_change_mutate()/update_record() is the single shared
        implementation archive_exhibition() funnels through too -- confirm
        the same protection applies there (archive_exhibition() itself
        only ever passes {"identity_lifecycle": "archived"}, so this test
        exercises update_record() directly, the way a hypothetical future
        caller of build_change_mutate() might try to combine archive with
        an idempotency-field change in one call)."""
        from scripts.exhibition_identity_editor import update_record
        original = {
            "exhibition_id": "55555555-5555-4555-8555-555555555555",
            "museum": "m1", "title_zh": "展覽五", "slugs": {"zh": "e"},
            "create_request_id": "req-1", "create_request_fingerprint": "fp-1",
        }
        with self.assertRaises(ValueError):
            update_record(original, {"identity_lifecycle": "archived", "create_request_id": "req-2"})


class SecondHoldFixTests(_RealRegistryUntouchedMixin):
    """Focused regression tests for the two named defects in ChatGPT's
    second HOLD review of commit 0c92a77: strict-boolean authorize_create
    validation, and the orphan scan's presence-vs-validity distinction
    (including the SHA256 format check, whitespace-only key rejection, and
    global duplicate-key detection it required). See this module's
    docstring and docs/exhibition-identity-idempotency-design-proposal.md
    for the full description of both bugs."""

    # -- Defect 1: authorize_create truthiness -------------------------

    def test_authorize_create_string_false_is_rejected_not_silently_authorized(self):
        """The exact failure mode named by the review: under the old
        `if not authorize_create` check, the STRING 'false' is truthy in
        Python, so this would have minted a new record. It must now raise
        InvalidCreateRequestError instead -- never mint, and never be
        treated as a valid explicit deny either. The strict-type check
        raises eagerly at build_add_mutate() call time, same as the
        create_request_id checks, not lazily inside mutate()."""
        with self.assertRaises(InvalidCreateRequestError):
            build_add_mutate(
                {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-str-false", authorize_create="false",
            )

    def test_authorize_create_string_true_is_rejected_not_silently_authorized(self):
        """The mirror case: a truthy-but-non-bool 'true' must also be
        rejected, not silently treated as authorization, even though it
        happens to point the "right" way -- only the literal bool True is
        ever accepted."""
        with self.assertRaises(InvalidCreateRequestError):
            build_add_mutate(
                {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-str-true", authorize_create="true",
            )

    def test_authorize_create_integer_one_is_rejected(self):
        with self.assertRaises(InvalidCreateRequestError):
            build_add_mutate(
                {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-int-1", authorize_create=1,
            )

    def test_authorize_create_integer_zero_is_rejected(self):
        with self.assertRaises(InvalidCreateRequestError):
            build_add_mutate(
                {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-int-0", authorize_create=0,
            )

    def test_authorize_create_explicit_none_is_rejected(self):
        """None is distinct from "omitted" only in that it is passed
        explicitly, but it is equally non-bool and must be rejected the
        same way -- the default value itself is the bool False, not
        None."""
        with self.assertRaises(InvalidCreateRequestError):
            build_add_mutate(
                {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-none-auth", authorize_create=None,
            )

    def test_authorize_create_literal_true_still_mints_after_the_strict_check(self):
        """Confirm the strict-bool fix did not also break the legitimate
        case: the literal boolean True must still authorize a mint exactly
        as before."""
        mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-literal-true", authorize_create=True,
        )
        records = mutate([])
        self.assertEqual(len(records), 1)

    # -- Defect 2: orphan scan presence vs validity ---------------------

    def test_create_request_id_whitespace_only_argument_is_rejected(self):
        """Tightened well-formedness: a create_request_id argument that is
        non-empty but entirely whitespace must be rejected exactly like an
        empty string, not accepted because `bool("   ")` happens to be
        True."""
        with self.assertRaises(InvalidCreateRequestError):
            build_add_mutate({"museum": "m1", "title_zh": "展覽一"}, create_request_id="   ")

    def test_both_fields_present_but_invalid_types_no_longer_escapes_detection(self):
        """The exact bug named by the review: under the old
        _is_valid_fingerprint(key) != _is_valid_fingerprint(fingerprint)
        check, a record where BOTH fields are present but the wrong type
        (e.g. an int) produced False == False -- indistinguishable from
        "both legitimately absent" -- and silently passed the scan. This
        record is unrelated to the key currently being resolved, so only
        the whole-registry scan (not the match-scoped check) could ever
        catch it."""
        both_present_but_invalid = {
            "exhibition_id": "66666666-6666-4666-8666-666666666666",
            "museum": "m1", "title_zh": "展覽六", "slugs": {"zh": "f"},
            "create_request_id": 999,
            "create_request_fingerprint": 888,
        }
        mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-current", authorize_create=True,
        )
        with self.assertRaises(CorruptIdempotencyRecordError):
            mutate([both_present_but_invalid])

    def test_whitespace_only_key_stored_on_a_record_is_corrupt(self):
        """A record whose stored create_request_id is present but
        whitespace-only (paired with an otherwise well-formed fingerprint)
        must be caught as malformed, not treated as "present and valid"
        the way a bare `bool(value)` check would have."""
        valid_fingerprint = hashlib.sha256(b"whatever").hexdigest()
        whitespace_key_record = {
            "exhibition_id": "77777777-7777-4777-8777-777777777777",
            "museum": "m1", "title_zh": "展覽七", "slugs": {"zh": "g"},
            "create_request_id": "   ",
            "create_request_fingerprint": valid_fingerprint,
        }
        mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-current", authorize_create=True,
        )
        with self.assertRaises(CorruptIdempotencyRecordError):
            mutate([whitespace_key_record])

    def test_malformed_fingerprint_wrong_length_is_corrupt(self):
        malformed_record = {
            "exhibition_id": "88888888-8888-4888-8888-888888888888",
            "museum": "m1", "title_zh": "展覽八", "slugs": {"zh": "h"},
            "create_request_id": "req-malformed-fp",
            "create_request_fingerprint": "abc123",  # not 64 hex chars
        }
        mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-current", authorize_create=True,
        )
        with self.assertRaises(CorruptIdempotencyRecordError):
            mutate([malformed_record])

    def test_malformed_fingerprint_uppercase_is_corrupt(self):
        """A SHA256 hexdigest is always lowercase; an uppercase string of
        the right length is still not the shape _fingerprint_fields()
        actually produces and must be rejected, not accepted as
        "close enough"."""
        uppercase_fingerprint = hashlib.sha256(b"whatever").hexdigest().upper()
        malformed_record = {
            "exhibition_id": "99999999-9999-4999-8999-999999999999",
            "museum": "m1", "title_zh": "展覽九", "slugs": {"zh": "i"},
            "create_request_id": "req-malformed-fp-case",
            "create_request_fingerprint": uppercase_fingerprint,
        }
        mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-current", authorize_create=True,
        )
        with self.assertRaises(CorruptIdempotencyRecordError):
            mutate([malformed_record])

    def test_duplicate_well_formed_keys_on_unrelated_records_detected_globally(self):
        """"Detect duplicate keys globally": two records, both with
        well-formed key+fingerprint pairs, sharing one create_request_id
        that is NOT the key the current request happens to be resolving --
        the match-scoped len(matches) > 1 check inside mutate() would never
        see this (it only filters for the CURRENT request's key), so only
        the whole-registry scan's own seen_keys tracking can catch it."""
        shared_key = "req-shared-by-two-unrelated-records"
        fingerprint_a = hashlib.sha256(b"payload-a").hexdigest()
        fingerprint_b = hashlib.sha256(b"payload-b").hexdigest()
        dupe_a = {
            "exhibition_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "museum": "m1", "title_zh": "展覽A", "slugs": {"zh": "ja"},
            "create_request_id": shared_key, "create_request_fingerprint": fingerprint_a,
        }
        dupe_b = {
            "exhibition_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
            "museum": "m2", "title_zh": "展覽B", "slugs": {"zh": "jb"},
            "create_request_id": shared_key, "create_request_fingerprint": fingerprint_b,
        }
        mutate = build_add_mutate(
            {"museum": "m3", "title_zh": "展覽C"}, create_request_id="req-completely-different", authorize_create=True,
        )
        with self.assertRaises(CorruptIdempotencyRecordError):
            mutate([dupe_a, dupe_b])

    def test_both_fields_absent_is_still_fine_baseline(self):
        """Sanity check that the presence/validity split did not make the
        legitimate "no idempotency metadata at all" case (e.g. a record
        from the legacy path) start raising -- only an actual mismatch or
        malformation should."""
        legacy_shaped_record = {
            "exhibition_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
            "museum": "m1", "title_zh": "展覽十", "slugs": {"zh": "k"},
        }
        mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-current", authorize_create=True,
        )
        records = mutate([legacy_shaped_record])
        self.assertEqual(len(records), 2, "no corruption raised; the new record mints normally")


class KnownGapsUnchangedByThisLayerTests(_RealRegistryUntouchedMixin):
    """Explicit, labeled confirmation that this scoped implementation does
    NOT close the stripped-exhibition_id gap (design proposal mechanism 3,
    explicitly out of scope for this increment) and does not claim to.
    These are the same characterization-test discipline as PR #138's
    AdditionalGapAndSafetyTests -- documenting current behavior, not
    endorsing it."""

    def test_stripped_id_gap_is_unchanged_by_idempotency_layer_KNOWN_GAP(self):
        """A record created with create_request_id="req-1" that later has
        its exhibition_id stripped (e.g. a source-data bug) and is
        resubmitted WITHOUT the original create_request_id (the realistic
        failure mode: a transform that drops exhibition_id typically does
        not know or preserve the original request's idempotency key
        either) is still silently re-minted as a new record with a new
        identity -- exactly as PR #138's
        test_accidental_id_removal_is_silently_reminted_KNOWN_GAP already
        documented. This idempotency layer only ever activates when a
        caller explicitly supplies create_request_id; it has no mechanism
        for detecting "this content used to have an ID" on its own, by
        design (see docs/exhibition-identity-idempotency-design-proposal.md
        mechanism 3, which is explicitly a separate, unimplemented,
        future increment)."""
        original_mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-1", authorize_create=True,
        )
        records = original_mutate([])
        original_record = records[0]

        stripped_fields = dict(original_record)
        del stripped_fields["exhibition_id"]
        del stripped_fields["create_request_id"]
        del stripped_fields["create_request_fingerprint"]

        # Resubmitted via the LEGACY path, not build_add_mutate() with a
        # key: this is the realistic failure mode -- a transform that
        # drops exhibition_id typically has no idea the original record
        # ever had a create_request_id either, so it would call the
        # ordinary/legacy create path, which (correctly, by its own
        # design) has no mechanism for detecting "this content used to
        # have an ID."
        resubmit_mutate = build_add_mutate_legacy(stripped_fields)
        records_after = resubmit_mutate(records)

        self.assertEqual(len(records_after), 2, "GAP CONFIRMED: still silently re-minted as a second record")
        ids = {r["exhibition_id"] for r in records_after}
        self.assertEqual(len(ids), 2, "the two records still have two distinct, unrelated identities")


class ThirdHoldFixTests(_RealRegistryUntouchedMixin):
    """Focused regression tests for the two named defects in ChatGPT's
    third HOLD review of commit 9682327: the orphan scan's presence check
    conflated "field absent" with "field explicitly set to null", and the
    fingerprint format regex's bare `.match()` accepted a trailing
    newline. See exhibition_identity_lifecycle.py's "THIRD HOLD fix"
    docstring notes on _scan_for_orphaned_idempotency_fields() and
    _is_well_formed_fingerprint() for the full description of both bugs.
    Also fixes the pre-existing duplicate-key test fixtures that used the
    placeholder fingerprint "x" (not well-formed), which was silently
    exercising the malformed-fingerprint check instead of duplicate-key
    detection -- see test_duplicate_create_request_id_on_existing_records_fails_closed
    above, now using a real SHA256 hex digest."""

    _VALID_FINGERPRINT = "d579ebd415d336df50520724afc415938e4006e876283bff31a8697df454422f"

    # -- Defect 1: explicit-null field treated as absent ---------------

    def test_explicit_null_create_request_id_is_present_not_absent(self):
        """A record where create_request_id's KEY IS IN THE DICT with
        value None (as opposed to the key being missing entirely) must be
        treated as PRESENT-but-malformed, not as a legitimate "no
        idempotency metadata yet" record. Under the old `.get(key) is not
        None` presence check this was indistinguishable from true
        absence and silently passed the scan; it must now raise."""
        explicit_null_record = {
            "exhibition_id": "44444444-4444-4444-8444-444444444444",
            "museum": "m1", "title_zh": "展覽四", "slugs": {"zh": "d"},
            "create_request_id": None,
            "create_request_fingerprint": self._VALID_FINGERPRINT,
        }
        mutate = build_add_mutate({"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-unrelated")
        with self.assertRaises(CorruptIdempotencyRecordError):
            mutate([explicit_null_record])

    def test_explicit_null_create_request_fingerprint_is_present_not_absent(self):
        """Mirror case: create_request_fingerprint's key present with an
        explicit null value, create_request_id a well-formed string --
        under the old check this record's fingerprint "looked absent"
        exactly like create_request_id "looked present", so the two
        didn't obviously collide, but create_request_id being well-formed
        while fingerprint fails well-formedness must still raise."""
        explicit_null_record = {
            "exhibition_id": "55555555-5555-4555-8555-555555555555",
            "museum": "m1", "title_zh": "展覽五", "slugs": {"zh": "e"},
            "create_request_id": "req-explicit-null-fp",
            "create_request_fingerprint": None,
        }
        mutate = build_add_mutate({"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-unrelated")
        with self.assertRaises(CorruptIdempotencyRecordError):
            mutate([explicit_null_record])

    def test_both_fields_explicitly_null_is_still_treated_as_present_and_corrupt(self):
        """Both keys present in the dict, both values explicitly None.
        Presence (key-in-dict) is True for both, so this does NOT hit the
        "exactly one present" orphan branch -- it falls through to the
        well-formedness checks, which correctly reject None for both
        fields. This is intentionally different from the legitimate
        "both keys simply absent" case covered elsewhere, and must not be
        confused with it."""
        explicit_null_record = {
            "exhibition_id": "66666666-6666-4666-8666-666666666666",
            "museum": "m1", "title_zh": "展覽六", "slugs": {"zh": "f"},
            "create_request_id": None,
            "create_request_fingerprint": None,
        }
        mutate = build_add_mutate({"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-unrelated")
        with self.assertRaises(CorruptIdempotencyRecordError):
            mutate([explicit_null_record])

    def test_both_fields_truly_absent_from_dict_is_still_the_legitimate_no_metadata_case(self):
        """Control case proving the membership-based fix did not also
        break the legitimate path: a record where both keys are simply
        NOT IN the dict at all (the ordinary shape for any record minted
        before idempotency metadata existed) must still pass the scan
        with no error, exactly as before this fix."""
        legacy_record = {
            "exhibition_id": "77777777-7777-4777-8777-777777777777",
            "museum": "m1", "title_zh": "展覽七", "slugs": {"zh": "g"},
        }
        mutate = build_add_mutate(
            {"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-new", authorize_create=True,
        )
        records_after = mutate([legacy_record])
        self.assertEqual(len(records_after), 2)

    # -- Defect 2: fingerprint regex accepts a trailing newline ---------

    def test_fingerprint_with_trailing_newline_is_rejected(self):
        """64 valid hex characters followed by a single trailing newline
        must be rejected as malformed. Under the old `.match()` call
        (bare $ anchor, no re.MULTILINE), Python's $ matches immediately
        before a trailing \\n as well as at the true end of string, so
        this value incorrectly passed before the fullmatch() fix."""
        hex64 = "a" * 64
        corrupt_prior = {
            "exhibition_id": "88888888-8888-4888-8888-888888888888",
            "museum": "m1", "title_zh": "展覽八", "slugs": {"zh": "h"},
            "create_request_id": "req-newline-fp",
            "create_request_fingerprint": hex64 + "\n",
        }
        mutate = build_add_mutate({"museum": "m1", "title_zh": "展覽一"}, create_request_id="req-newline-fp")
        with self.assertRaises(CorruptIdempotencyRecordError):
            mutate([corrupt_prior])

    def test_fingerprint_without_trailing_newline_still_passes(self):
        """Control case: the same 64 valid hex characters WITHOUT the
        trailing newline must still be accepted as well-formed and
        resolve as an idempotent replay (not raise), proving the
        fullmatch() fix didn't become overly strict."""
        hex64 = "a" * 64
        prior = {
            "exhibition_id": "99999999-9999-4999-8999-999999999999",
            "museum": "m1", "title_zh": "展覽九", "slugs": {"zh": "i"},
            "create_request_id": "req-clean-fp",
            "create_request_fingerprint": hex64,
        }
        fields = {"museum": "m1", "title_zh": "展覽九"}
        # Force the matched record's stored fingerprint to actually equal
        # fingerprint(fields) so this exercises the "well-formed and
        # matches -> idempotent replay" branch, not a conflict error.
        from scripts.exhibition_identity_lifecycle import _fingerprint_fields
        prior["create_request_fingerprint"] = _fingerprint_fields(fields)
        self.assertTrue(len(prior["create_request_fingerprint"]) == 64 and "\n" not in prior["create_request_fingerprint"])
        mutate = build_add_mutate(fields, create_request_id="req-clean-fp")
        records_after = mutate([prior])
        self.assertEqual(records_after, [prior], "idempotent replay must mint nothing and leave records unchanged")


if __name__ == "__main__":
    unittest.main()
