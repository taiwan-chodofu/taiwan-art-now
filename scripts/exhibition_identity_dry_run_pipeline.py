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
from scripts.exhibition_identity_migration import sitemap_candidates
from scripts.exhibition_identity_snapshot import load_snapshot, save_snapshot


def run_dry_run(records, *, scratch_dir):
    """records: real or synthetic source rows, read-only. scratch_dir: an
    empty, caller-owned temp directory (not this project's repo) where a
    throwaway bare remote + working clone are created and left for the
    caller to inspect or clean up."""
    scratch_dir = Path(scratch_dir)
    bootstrapped, rejected = bootstrap(records)

    bare = scratch_dir / "remote.git"
    work = scratch_dir / "work"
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
