#!/usr/bin/env python3
"""Mirror the repo (git-tracked files only) to a Hugging Face repo.

The GitHub PAT is read-only, so HF is the push fallback the user
named.  Only tracked files go up (the hygiene gate keeps those
clean); .env / venvs / build artifacts never leave the sandbox.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parent.parent
STAGE = ROOT / ".hf-mirror"
REPO_NAME = "stockfish-teacher"


def main() -> int:
    token = os.environ.get("HF_TOKEN")
    if not token:
        print("FATAL: HF_TOKEN not in the environment")
        return 2
    user = HfApi(token=token).whoami()["name"]
    repo_id = f"{user}/{REPO_NAME}"

    tracked = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True,
        check=True).stdout.splitlines()
    print(f"tracked files: {len(tracked)}")

    if STAGE.exists():
        shutil.rmtree(STAGE)
    for rel in tracked:
        src = ROOT / rel
        dst = STAGE / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    # the mirror gets its own readme header (HF renders it; the repo's
    # README stays first in the body so the content is unchanged)
    (STAGE / "README.md").write_text(
        "---\ntitle: stockfish-teacher\n"
        "emoji: \"\\U0001F57A\"\n"
        "colorFrom: blue\ncolorTo: green\npinned: false\n"
        "---\n\n" + (ROOT / "README.md").read_text(encoding="utf-8"),
        encoding="utf-8")

    api = HfApi(token=token)
    api.create_repo(repo_id, repo_type="model", private=False,
                    exist_ok=True)
    api.upload_folder(folder_path=str(STAGE), repo_id=repo_id,
                      repo_type="model",
                      commit_message="mirror of the git repo "
                                     "(v0.8.1 + W7 probe-legality, HEAD 32a2229)")
    print(f"MIRROR=https://huggingface.co/{repo_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
