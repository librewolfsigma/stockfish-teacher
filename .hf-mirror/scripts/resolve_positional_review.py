#!/usr/bin/env python3
"""Mark every case in docs/POSITIONAL_REVIEW.md as resolved (Fix-6).

Reads the decisions + notes from tests/reviewed_positional_cases.json,
flips each case's checkbox, appends the resolution line, and rewrites the
header from PENDING HUMAN REVIEW to RESOLVED.  Idempotent: running twice
is harmless (the RESOLVED header short-circuits).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "POSITIONAL_REVIEW.md"
DATA = json.loads(
    (ROOT / "tests" / "reviewed_positional_cases.json").read_text())

text = DOC.read_text()
if text.startswith("# Positional detector cases — RESOLVED"):
    sys.exit("already resolved")

NEW_HEADER = """# Positional detector cases — RESOLVED (Fix-6, 2026-12-07)

Source: `tests/unreviewed_positional_cases.json` (UNREVIEWED provenance,
kept unmodified) -> resolutions in `tests/reviewed_positional_cases.json`
(CI imports it via `tests/test_reviewed_positional_cases.py`).

All 15 cases are individually resolved below (decision + note per case),
under the owner-approved remediation plan for the external verdict
(item 4).  Two expectations were amended to include the co-firing
mobility fact their own reasoning anticipated (cases 6, 10); the outpost
disagreement (case 2) was resolved by the Fix-2 reachability model -- the
old conservative rule was the false-negative side.  Final wording
sign-off remains the maintainer's (see APPROVALS.md).
"""

# replace everything from the title through the intro paragraph (up to the
# first case heading) with the resolved header
m = re.search(r"^## Case 1:", text, re.M)
if not m:
    sys.exit("could not find Case 1 heading")
body = text[m.start():]

lines = body.splitlines(keepends=True)
out = []
case_no = 0
i = 0
while i < len(lines):
    line = lines[i]
    hm = re.match(r"^## Case (\d+):(.*)— \[ \] REVIEWED.*$", line)
    if hm:
        case_no = int(hm.group(1))
        decision = DATA["cases"][case_no - 1]["decision"]
        out.append(f"## Case {case_no}:{hm.group(2)}— [x] {decision}\n")
    elif line.startswith("- author reasoning:") and case_no:
        out.append(line)
        note_case = DATA["cases"][case_no - 1]
        note = " ".join(note_case["note"].split("\n  "))
        out.append(f"- resolution: {note_case['decision']} -- {note}\n")
    else:
        out.append(line)
    i += 1

DOC.write_text(NEW_HEADER + "\n" + "".join(out))
print(f"resolved {case_no} cases in {DOC}")
