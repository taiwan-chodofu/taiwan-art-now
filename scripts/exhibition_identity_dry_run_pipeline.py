"""End-to-end dry run only. Runs bootstrap() -> attempt_with_retry() (which
itself runs transaction() -> commit_and_push()) -> sitemap_candidates()
against a disposable scratch git repository created in a temp directory
and destroyed afterward -- never the real manual_exhibitions.json, never
this project's own repository, never a real remote. Nothing here is a
production write; see docs/exhibition-identity-cutover-gates.md: "Never
reuse dry-run IDs."

This exists because every piece of the identity pipeline (bootstrap,
transaction, commit_and_push, attempt_with_retry, sitemap_candidates) had
been validated in isolation, but nothing had run them all together,
even against a throwaway repository. This closes that gap -- it still
authorizes no bootstrap of the real registry and no production release."""
import json
import subprocess
from pathlib import Path
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity_commit_with_retry import attempt_with_retry
from scripts.exhibition_identity_git_commit import commit_and_push
from scripts.exhibition_identity_lifecycle import add_exhibition, archive_exhibition, edit_exhibition
from scripts.exhibition_identity_migration import sitemap_candidates
from scripts.exhibition_identity_snapshot import load_snapshot, save_snapshot


def _new_scratch_repo(scratch_dir, *, name="remote.git", work_name="work"):
    """Shared plumbing for every scenario below: a throwaway bare remote +
    working clone, seeded with an empty, schema-valid registry.json and
    pushed once so later commits have an upstream to push against. Returns
    (registry_path, run) where run(args) executes git inside the clone."""
    scratch_dir = Path(scratch_dir)
    bare = scratch_dir / name
    work = scratch_dir / work_name
    subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)
    subprocess.run(["git", "clone", str(bare), str(work)], check=True, capture_output=True)
    registry = work / "registry.json"

    def _run(args, check=False):
        return subprocess.run(args, cwd=work, check=check, capture_output=True, text=True)

    save_snapshot(registry, [], initialize=True)
    _run(["git", "add", "registry.json"], check=True)
    _run(["git", "-c", "user.name=dry-run", "-c", "user.email=dry-run@example.invalid",
          "commit", "-m", "seed"], check=True)
    _run(["git", "push", "-u", "origin", "main"], check=True)
    return registry, _run, bare, work


def run_dry_run(records, *, scratch_dir):
    """records: real or synthetic source rows, read-only. scratch_dir: an
    empty, caller-owned temp directory (not this project's repo) where a
    throwaway bare remote + working clone are created and left for the
    caller to inspect or clean up."""
    bootstrapped, rejected = bootstrap(records)
    registry, _run, bare, work = _new_scratch_repo(scratch_dir)

    commit_result = attempt_with_retry(registry, lambda _previous: bootstrapped,
                                        "dry run bootstrap", run=_run)
    final = load_snapshot(registry)
    paths, invalid_paths = sitemap_candidates(final)

    return {
        "source_count": len(records),
        "bootstrapped_count": len(bootstrapped),
        "rejected_indices": rejected,
        "commit_status": commit_result["status"],
        "commit_attempts": commit_result["attempts"],
        "sitemap_path_count": len(paths),
        "sitemap_rejected_ids": invalid_paths,
        "scratch_remote": str(bare),
        "scratch_work": str(work),
        "production_write": False,
    }


def run_dry_run_edit(records, *, scratch_dir):
    """Scenario: edit. Seeds one or more records (same as run_dry_run), then
    edits a mutable field (title_zh) on the first one through
    exhibition_identity_lifecycle.edit_exhibition and commits that change.
    Same throwaway-repo discipline as run_dry_run(); still no production
    write. edit_exhibition only takes the local-file transaction lock --
    it never touches git -- so this still has to call commit_and_push
    itself afterward, exactly as a real caller of edit_exhibition would."""
    bootstrapped, rejected = bootstrap(records)
    registry, _run, bare, work = _new_scratch_repo(scratch_dir)

    seed_result = attempt_with_retry(registry, lambda _previous: bootstrapped,
                                      "dry run seed", run=_run)
    before = load_snapshot(registry)
    target = before[0]
    identity = target["exhibition_id"]
    new_title = (target.get("title_zh") or "") + " (edited)"
    edited = edit_exhibition(registry, identity, {"title_zh": new_title})
    edit_commit = commit_and_push(registry, "dry run edit", run=_run)
    after = load_snapshot(registry)

    return {
        "source_count": len(records),
        "rejected_indices": rejected,
        "seed_commit_status": seed_result["status"],
        "edit_commit_status": edit_commit["status"],
        "exhibition_id": identity,
        "edited_title_zh": edited.get("title_zh"),
        "before_ids": sorted(r["exhibition_id"] for r in before),
        "after_ids": sorted(r["exhibition_id"] for r in after),
        "scratch_remote": str(bare),
        "scratch_work": str(work),
        "production_write": False,
    }


def run_dry_run_archive(records, *, scratch_dir):
    """Scenario: archive. Seeds records, then archives the first one through
    exhibition_identity_lifecycle.archive_exhibition. Same throwaway-repo
    discipline as run_dry_run(); still no production write."""
    bootstrapped, rejected = bootstrap(records)
    registry, _run, bare, work = _new_scratch_repo(scratch_dir)

    seed_result = attempt_with_retry(registry, lambda _previous: bootstrapped,
                                      "dry run seed", run=_run)
    before = load_snapshot(registry)
    target = before[0]
    identity = target["exhibition_id"]
    archived = archive_exhibition(registry, identity)
    archive_commit = commit_and_push(registry, "dry run archive", run=_run)
    after = load_snapshot(registry)

    return {
        "source_count": len(records),
        "rejected_indices": rejected,
        "seed_commit_status": seed_result["status"],
        "archive_commit_status": archive_commit["status"],
        "exhibition_id": identity,
        "identity_lifecycle": archived.get("identity_lifecycle"),
        "before_ids": sorted(r["exhibition_id"] for r in before),
        "after_ids": sorted(r["exhibition_id"] for r in after),
        "scratch_remote": str(bare),
        "scratch_work": str(work),
        "production_write": False,
    }


def run_dry_run_concurrent_race(fields_a, fields_b, *, scratch_dir):
    """Scenario: concurrent race. Two independent clones of the same
    scratch remote each add one exhibition through attempt_with_retry().
    Writer B runs to completion first and pushes; writer A's clone is
    already stale by the time it tries to push, so its first push is
    rejected and attempt_with_retry() must re-fetch, reset to the new
    remote tip, and re-run its mutation from scratch -- exercising the
    actual cross-host retry path (not just the happy path). Nothing here
    is a production write; both writers only ever touch their own clone
    of the scratch bare remote."""
    scratch_dir = Path(scratch_dir)
    bare = scratch_dir / "remote.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)

    def _clone(name):
        work = scratch_dir / name
        subprocess.run(["git", "clone", str(bare), str(work)], check=True, capture_output=True)
        registry = work / "registry.json"

        def _run(args, check=False):
            return subprocess.run(args, cwd=work, check=check, capture_output=True, text=True)
        return registry, _run, work

    registry_seed, run_seed, work_seed = _clone("work_seed")
    save_snapshot(registry_seed, [], initialize=True)
    run_seed(["git", "add", "registry.json"], check=True)
    run_seed(["git", "-c", "user.name=dry-run", "-c", "user.email=dry-run@example.invalid",
              "commit", "-m", "seed"], check=True)
    run_seed(["git", "push", "-u", "origin", "main"], check=True)

    # Both writers clone AFTER the seed exists, but BEFORE either one's
    # own mutation lands -- this is what makes writer A's first push a
    # genuine non-fast-forward rejection rather than a contrived error.
    registry_a, run_a, work_a = _clone("work_a")
    registry_b, run_b, work_b = _clone("work_b")

    def _mutate_add(fields):
        def mutate(records):
            new, rejected = bootstrap([fields])
            if rejected or len(new) != 1:
                raise ValueError("Invalid new exhibition")
            record = new[0]
            record["identity_lifecycle"] = "active"
            return records + [record]
        return mutate

    result_b = attempt_with_retry(registry_b, _mutate_add(fields_b), "add B", run=run_b)
    # Writer A still has the pre-B remote state cached locally; its first
    # attempt will build on stale `previous` and its push will be rejected.
    result_a = attempt_with_retry(registry_a, _mutate_add(fields_a), "add A", run=run_a)

    run_a(["git", "fetch"], check=True)
    run_a(["git", "reset", "--hard", "@{u}"], check=True)
    final = load_snapshot(registry_a)

    return {
        "attempts_b": result_b["attempts"],
        "attempts_a": result_a["attempts"],
        "titles_present": sorted(r.get("title_zh") for r in final),
        "final_ids": sorted(r["exhibition_id"] for r in final),
        "final_count": len(final),
        "scratch_remote": str(bare),
        "production_write": False,
    }


def main():
    import argparse
    import tempfile
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Exhibition dataset to read (never written to).")
    args = parser.parse_args()
    data = json.loads(args.source.read_text(encoding="utf-8"))
    records = data if isinstance(data, list) else data["exhibitions"]
    with tempfile.TemporaryDirectory() as d:
        report = run_dry_run(records, scratch_dir=d)
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
