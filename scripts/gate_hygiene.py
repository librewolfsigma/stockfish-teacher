#!/usr/bin/env python3
"""CI-hygiene gate (P0.1): stray artifacts and mechanical commits.

Fails when
  (a) a TRACKED path starts with download/ or tmp/ -- sandbox output is
      never part of the product (it was committed by mistake before); or
  (b) a commit subject in the pushed range is a bare UUID
      (^[0-9a-f]{8}-[0-9a-f]{4}-...) -- auto-generated commit titles are
      banned; every commit must describe its change.

The pushed range starts at HYGIENE_BASE: CI passes the pre-push SHA for
push events (github.event.before) or the PR base SHA; a local run
defaults to HEAD~1.  A base of all-zero (first push to a new branch)
skips the history check, and a base git cannot resolve falls back to
HEAD~1 with a warning (so a force-push can never brick the gate).

Subjects that were already in history when this gate landed are
grandfathered in scripts/.hygiene_grandfathered: history must not be
rewritten (project rule), so the only honest fix for an old UUID commit
is to record it and enforce the rule on every NEW commit.
"""
from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys

UUID_SUBJECT = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-", re.IGNORECASE)
BANNED_PREFIXES = ("download/", "tmp/")
GRANDFATHERED_FILE = pathlib.Path(__file__).resolve().parent / ".hygiene_grandfathered"


def _grandfathered() -> set[str]:
    if not GRANDFATHERED_FILE.exists():
        return set()
    out: set[str] = set()
    for line in GRANDFATHERED_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.add(line)
    return out


def _subjects(base: str) -> list[str]:
    try:
        proc = subprocess.run(["git", "log", f"{base}..HEAD", "--format=%s"],
                              capture_output=True, text=True, check=True)
        return proc.stdout.splitlines()
    except subprocess.CalledProcessError as exc:
        if base != "HEAD~1":
            print(f"hygiene gate: cannot resolve base {base!r} "
                  f"({exc.stderr.strip()}); falling back to HEAD~1")
            return _subjects("HEAD~1")
        return []


def main() -> int:
    bad: list[str] = []
    tracked = subprocess.run(["git", "ls-files"], capture_output=True,
                             text=True, check=True).stdout.splitlines()
    for path in tracked:
        if path.startswith(BANNED_PREFIXES):
            bad.append(f"tracked stray artifact: {path}")

    base = os.environ.get("HYGIENE_BASE") or "HEAD~1"
    if base.strip("0"):  # all-zero SHA = first push to a branch: no range
        grandfathered = _grandfathered()
        for subject in _subjects(base):
            if UUID_SUBJECT.match(subject) and subject not in grandfathered:
                bad.append(f"bare-UUID commit subject in pushed range: {subject!r}")

    if bad:
        print("hygiene gate: FAIL")
        for item in bad:
            print(f"  - {item}")
        return 1
    print(f"hygiene gate: OK ({len(tracked)} tracked files, no download//tmp/ "
          f"artifacts, no new bare-UUID subjects since {base})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
