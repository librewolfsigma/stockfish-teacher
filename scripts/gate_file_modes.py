#!/usr/bin/env python3
"""Repo-hygiene gate: only scripts/*.sh and scripts/*.py may be mode 100755.

This rule kept regressing (the audit found 108 executable files, including
README.md, LICENSE and every workflow).  The gate fails when `git ls-tree
-r HEAD` (or the tree-ish given as argv[1]) marks anything outside scripts/
as 100755.
"""
from __future__ import annotations

import subprocess
import sys

ALLOWED_PREFIX = "scripts/"


def main(argv: list[str]) -> int:
    tree = argv[1] if len(argv) > 1 else "HEAD"
    listing = subprocess.run(
        ["git", "ls-tree", "-r", tree],
        capture_output=True, text=True, check=True,
    ).stdout
    bad: list[str] = []
    total_exec = 0
    for line in listing.splitlines():
        if not line.startswith("100755 "):
            continue
        path = line.split("\t", 1)[1]
        total_exec += 1
        if not path.startswith(ALLOWED_PREFIX):
            bad.append(path)
    if bad:
        print("MODE GATE FAILED -- executable files outside scripts/:")
        for path in bad:
            print(f"  100755  {path}")
        print(f"({len(bad)} offending file(s) in tree {tree})")
        return 1
    print(f"mode gate: OK ({total_exec} executable files, all under scripts/)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
