#!/usr/bin/env python3
"""Push the stockfish-teacher API to a Hugging Face Docker Space.

The repo's Dockerfile builds Stockfish at the pinned sf_19 ref on HF's
builders and runs the API as a non-root user on $PORT (default 8000);
the Space README gets the metadata HF needs (sdk: docker, app_port:
8000).  The Space repo doubles as the HF mirror of the deployable
code (the git history stays on GitHub; the PAT there is read-only).

Usage: HF_TOKEN from the environment (sourced from .env), then
python3 scripts/push_hf_space.py
"""
from __future__ import annotations

import os
import shutil
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from huggingface_hub import HfApi
from huggingface_hub.utils import RepositoryNotFoundError

ROOT = Path(__file__).resolve().parent.parent
SPACE_NAME = "stockfish-teacher"
APP_PORT = 8000
FRONTMATTER = f"""---
title: stockfish-teacher
emoji: "\U0001F57A"
colorFrom: blue
colorTo: green
sdk: docker
app_port: {APP_PORT}
pinned: false
license: mit
---
"""

FAIL_STAGES = {"BUILD_ERROR", "RUNTIME_ERROR", "STARTUP_ERROR",
               "NO_APP_FILE", "PAUSED", "DELETED"}


def log(msg: str) -> None:
    print(msg, flush=True)


def is_plain_filename(name: str) -> bool:
    """True only for a plain file name in the repo root: no path
    separators, no dot components (CWE-73 traversal shapes all fail --
    including '..', whose pathlib .name is itself)."""
    return name == Path(name).name and name not in {".", "..", ""}


def build_stage() -> Path:
    """The Space repo content: the Dockerfile's build context + the
    metadata README (the repo's own README stays untouched)."""
    stage = ROOT / ".hf-space"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir()
    for name in ("Dockerfile", "pyproject.toml", "MANIFEST.in"):
        if not is_plain_filename(name):
            raise ValueError(f"refusing to stage {name!r}: not a plain "
                             "filename from the repo root")
        shutil.copy2(ROOT / name, stage / name)
    shutil.copytree(ROOT / "teacher", stage / "teacher",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (stage / "README.md").write_text(
        FRONTMATTER + (ROOT / "README.md").read_text(encoding="utf-8"),
        encoding="utf-8")
    return stage


def public_url(user: str) -> str:
    return f"https://{user}-{SPACE_NAME}.hf.space"


def assert_url_allowed(url: str) -> None:
    """SSRF guard (CWE-918): this script only ever fetches its own
    Space's /health -- https, on *.hf.space, nothing else."""
    parts = urllib.parse.urlsplit(url)
    if (parts.scheme != "https" or parts.hostname is None
            or not parts.hostname.endswith(".hf.space")):
        raise ValueError(f"refusing to fetch a non-allow-listed URL: "
                         f"{url!r}")


def main() -> int:
    token = os.environ.get("HF_TOKEN")
    if not token:
        log("FATAL: HF_TOKEN not in the environment (.env)")
        return 2
    api = HfApi(token=token)
    user = api.whoami()["name"]
    repo_id = f"{user}/{SPACE_NAME}"
    log(f"user={user} repo={repo_id}")

    stage = build_stage()
    api.create_repo(repo_id, repo_type="space", space_sdk="docker",
                    private=False, exist_ok=True)
    api.upload_folder(folder_path=str(stage), repo_id=repo_id,
                      repo_type="space",
                      commit_message="v0.8.0 deploy: the audited chess "
                                     "review API (docker space)")
    log("uploaded; waiting for the build (sf_19 compiles from source: "
        "10-20 min is normal)")

    deadline = time.time() + 60 * 60
    last = None
    while time.time() < deadline:
        runtime = api.get_space_runtime(repo_id)
        stage_now = runtime.stage
        if stage_now != last:
            log(f"[{time.strftime('%H:%M:%S')}] stage={stage_now}")
            last = stage_now
        if stage_now == "RUNNING":
            url = public_url(user)
            health_url = f"{url}/health"
            assert_url_allowed(health_url)
            for attempt in range(12):  # the container may still be waking
                try:
                    with urllib.request.urlopen(
                            health_url, timeout=10) as r:
                        body = r.read().decode()[:200]
                        log(f"HEALTH {r.status} {body}")
                        log(f"PUBLIC_URL={url}")
                        return 0
                except Exception as exc:  # noqa: BLE001
                    log(f"health try {attempt}: {exc}")
                    time.sleep(15)
            return 1
        if stage_now in FAIL_STAGES:
            log(f"FAILED at stage={stage_now}; see "
                f"https://huggingface.co/spaces/{repo_id}/logs/build")
            return 1
        time.sleep(45)
    log("TIMED OUT waiting for RUNNING (45 min)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
