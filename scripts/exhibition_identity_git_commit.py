"""Commits an identity snapshot change back to git -- the only persistence
boundary this repo actually has (Render's web service has no disk per
render.yaml; a write only survives past the next deploy/restart once it is
a commit on the tracked branch). Mirrors the existing, already-proven
archive-expired.yml pattern exactly, rather than introducing a new one.
Never pushes anything if nothing is actually staged.
"""
import subprocess
from pathlib import Path


def commit_and_push(path, message, *, run=subprocess.run):
    path = Path(path)
    run(["git", "add", str(path)], check=True)
    staged = run(["git", "diff", "--cached", "--quiet"])
    if staged.returncode == 0:
        return {"status": "no_changes"}
    run(["git",
         "-c", "user.name=github-actions[bot]",
         "-c", "user.email=github-actions[bot]@users.noreply.github.com",
         "commit", "-m", message], check=True)
    run(["git", "push"], check=True)
    return {"status": "pushed"}
