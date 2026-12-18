#!/usr/bin/env python3
"""v0.9.0 publish — run ONLY after the FULL-suite release gate is
green (the gate log must end with exit=0 and 0 failed).

Tags v0.9.0, pushes main + the tag to GitHub, creates the GitHub
release from RELEASE_NOTES_v0.9.0.md, and pushes the HF mirror.

Credentials come from the environment and never touch the repo:
GH_PAT (GitHub) and .env's HF_TOKEN (loaded by push_hf_mirror).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

R = Path("/home/z/my-project")
REPO = "librewolfsigma/stockfish-teacher"


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    print("$", " ".join(cmd[:4]), "...")
    return subprocess.run(cmd, cwd=R, check=True, **kw)


def main() -> int:
    pat = os.environ.get("GH_PAT")
    if not pat:
        print("FATAL: GH_PAT not in the environment")
        return 1

    # 1) the tag on the gated commit
    run(["git", "tag", "-a", "v0.9.0", "-m",
         "v0.9.0 — the taxonomy round: the full chess.com Game Review "
         "vocabulary, measured badge rates (60-game confidence run), "
         "the openings-table parse fix"])

    # 2) push main + tag through a token remote that is removed
    #    immediately after (the remove tolerates a not-yet-existing
    #    remote so the script is resumable)
    url = f"https://x-access-token:{pat}@github.com/{REPO}.git"
    subprocess.run(["git", "remote", "remove", "gh"], cwd=R,
                   capture_output=True)
    run(["git", "remote", "add", "gh", url])
    try:
        run(["git", "push", "gh", "main"])
        run(["git", "push", "gh", "v0.9.0"])
    finally:
        run(["git", "remote", "remove", "gh"])
        print("token remote removed")

    # 3) the GitHub release, body = the release notes file
    notes = (R / "RELEASE_NOTES_v0.9.0.md").read_text()
    payload = {
        "tag_name": "v0.9.0",
        "name": "v0.9.0 — the taxonomy round",
        "body": notes,
    }
    req = subprocess.run(
        ["curl", "-s", "-X", "POST",
         f"https://api.github.com/repos/{REPO}/releases",
         "-H", f"Authorization: token {pat}",
         "-H", "Accept: application/vnd.github+json",
         "-d", json.dumps(payload)],
        capture_output=True, text=True, check=True)
    info = json.loads(req.stdout)
    print("release:", info.get("html_url", info))

    # 4) the HF mirror
    run(["/home/z/.venv/bin/python3", "scripts/push_hf_mirror.py"])
    print("v0.9.0 published")
    return 0


if __name__ == "__main__":
    sys.exit(main())
