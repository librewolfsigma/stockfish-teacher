#!/usr/bin/env python3
"""Push the static demo page to a free HF static Space (sdk: static).

Docker Spaces need PRO (the 402 this session hit); static Spaces are
free — the page carries a REAL review produced by the audited
pipeline and links to the API's own deploy path.
"""
from __future__ import annotations

import os
import sys
import time
import urllib.request
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parent.parent
PAGE_DIR = ROOT / ".hf-space-demo"
NAME = "stockfish-teacher-demo"
FRONTMATTER = """---
title: stockfish-teacher demo
emoji: "\U0001F57A"
colorFrom: blue
colorTo: green
sdk: static
pinned: false
license: mit
---
"""


def log(m: str) -> None:
    print(m, flush=True)


def main() -> int:
    token = os.environ.get("HF_TOKEN")
    if not token:
        log("FATAL: HF_TOKEN not set")
        return 2
    api = HfApi(token=token)
    user = api.whoami()["name"]
    repo_id = f"{user}/{NAME}"
    log(f"repo={repo_id}")
    api.create_repo(repo_id, repo_type="space", space_sdk="static",
                    private=False, exist_ok=True)
    readme = PAGE_DIR / "README.md"
    readme.write_text(FRONTMATTER, encoding="utf-8")
    api.upload_folder(folder_path=str(PAGE_DIR), repo_id=repo_id,
                      repo_type="space",
                      commit_message="static demo: a real v0.8.0 "
                                     "review + the audited rates")
    log("uploaded; waiting for RUNNING")
    deadline = time.time() + 15 * 60
    while time.time() < deadline:
        stage = api.get_space_runtime(repo_id).stage
        log(f"stage={stage}")
        if stage == "RUNNING":
            url = f"https://{user}-{NAME}.hf.space"
            with urllib.request.urlopen(url, timeout=15) as r:
                body = r.read().decode()
                log(f"GET {url} -> {r.status}, "
                    f"has-title={'stockfish-teacher' in body}")
            log(f"PUBLIC_URL={url}")
            return 0
        if stage in {"BUILD_ERROR", "RUNTIME_ERROR", "NO_APP_FILE"}:
            log(f"FAILED stage={stage}")
            return 1
        time.sleep(30)
    log("TIMED OUT")
    return 1


if __name__ == "__main__":
    sys.exit(main())
