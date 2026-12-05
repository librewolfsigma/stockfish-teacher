#!/usr/bin/env python3
"""CI-hygiene gate: every `runs-on:` label must be in the approved list.

This rule kept regressing (macos-13 was retired by GitHub and the job sat
"queued" forever).  Approved: the three maintained GitHub-hosted labels.
"""
from __future__ import annotations

import pathlib
import re
import sys

APPROVED = {"ubuntu-latest", "macos-latest", "windows-latest"}
RUNS_ON = re.compile(r"^\s*runs-on:\s*(\S+)")


def main() -> int:
    bad: list[str] = []
    for wf in sorted(pathlib.Path(".github/workflows").glob("*.yml")):
        for lineno, line in enumerate(wf.read_text().splitlines(), 1):
            match = RUNS_ON.match(line)
            if match and match.group(1) not in APPROVED:
                bad.append(f"{wf}:{lineno}: runs-on '{match.group(1)}' "
                           f"not in approved list {sorted(APPROVED)}")
    if bad:
        print("RUNNER-LABEL GATE FAILED -- unapproved runs-on labels:")
        for entry in bad:
            print(f"  {entry}")
        return 1
    workflows = len(list(pathlib.Path(".github/workflows").glob("*.yml")))
    print(f"runner-label gate: OK (all runs-on labels approved, "
          f"{workflows} workflow file(s) checked)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
