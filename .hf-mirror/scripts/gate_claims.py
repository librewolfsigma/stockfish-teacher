#!/usr/bin/env python3
"""Claims gate: new PROGRESS.md entries claiming GREEN/fixed/verified must
cite evidence -- a CI run URL or pasted output (fenced block or a backticked
pytest line).

"New" means lines ADDED to PROGRESS.md in HEAD~1..worktree (git diff), so
old honest prose is never re-judged and the gate only bites when a claim is
actually being written.  For each added claim line, the section of the
current PROGRESS.md that contains it must cite evidence; uncited claims
fail the gate.
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys

CLAIM = re.compile(r"\b(green|fixed|verified)\b", re.IGNORECASE)
CITED = re.compile(
    r"actions/runs/\d+"            # a CI run URL
    r"|```"                        # a fenced output block
    r"|`[^`]*\bpassed\b[^`]*`"     # a backticked pytest line
    r"|`[^`]*\bfailed\b[^`]*`"
    r"|`[^`]*\bskipped\b[^`]*`"
)
HEADING = re.compile(r"^## ")
ROOT = pathlib.Path(__file__).resolve().parent.parent


def _sections(text: str) -> list[list[str]]:
    """PROGRESS.md split into per-heading line lists (leading chunk first)."""
    sections: list[list[str]] = [[]]
    for line in text.splitlines():
        if HEADING.match(line):
            sections.append([line])
        else:
            sections[-1].append(line)
    return sections


def main() -> int:
    diff = subprocess.run(
        ["git", "diff", "HEAD~1", "--", "PROGRESS.md"],
        capture_output=True, text=True, cwd=ROOT,
    )
    if diff.returncode != 0:
        print("claims gate: OK (no HEAD~1 to diff; nothing to judge)")
        return 0
    added = [line[1:] for line in diff.stdout.splitlines()
             if line.startswith("+") and not line.startswith("+++")]
    claims = [line for line in added if CLAIM.search(line)]
    if not claims:
        print("claims gate: OK (no new GREEN/fixed/verified claims)")
        return 0
    sections = _sections((ROOT / "PROGRESS.md").read_text(encoding="utf-8"))
    bad: list[str] = []
    for claim in claims:
        hit = next((s for s in sections if claim in s), None)
        if hit is None:
            bad.append(f"claim line not in current PROGRESS.md: {claim.strip()}")
            continue
        if not any(CITED.search(line) for line in hit):
            bad.append(f"uncited claim: {claim.strip()}")
    if bad:
        print("CLAIMS GATE FAILED -- new claims without a run URL or pasted "
              "output:")
        for entry in bad:
            print(f"  {entry}")
        return 1
    print(f"claims gate: OK ({len(claims)} new claim line(s), all cited)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
