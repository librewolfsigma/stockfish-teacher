#!/usr/bin/env python3
"""S1.4: generate docs/POSITIONAL_REVIEW.md from
tests/unreviewed_positional_cases.json — every case is listed verbatim with
its reasoning, marked PENDING HUMAN REVIEW.  Nothing here is added to the
suite: the file stays out of CI until a maintainer signs each case off."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "tests" / "unreviewed_positional_cases.json"
OUT = ROOT / "docs" / "POSITIONAL_REVIEW.md"


def main() -> int:
    data = json.loads(SRC.read_text(encoding="utf-8"))
    lines = [
        "# Positional detector cases — PENDING HUMAN REVIEW",
        "",
        f"Source: `{SRC.relative_to(ROOT)}` ({data.get('status', 'UNREVIEWED')})",
        "",
        f"Proposed by: {data.get('proposed_by', 'unknown')}.",
        "",
        "**These 15 cases are NOT in the test suite.**  The expectations",
        "below are the author's chess reasoning, not maintainer-approved",
        "facts.  A maintainer must sign each case off (edit the checkbox",
        "and delete it from the JSON's `status` only after signing) before",
        "any of this reaches CI.  `agrees` records what the detector said",
        "when the case was written; a `False` needs a human decision: fix",
        "the detector, or fix the expectation.",
        "",
    ]
    for i, case in enumerate(data.get("cases", []), start=1):
        lines.append(f"## Case {i}: {case.get('move', '?')} "
                     f"— [ ] REVIEWED (leave unchecked until signed)")
        lines.append("")
        lines.append(f"- FEN: `{case.get('fen', '?')}`")
        lines.append(f"- move: {case.get('move', '?')} "
                     f"({case.get('uci', '?')})")
        lines.append(f"- expected kinds: {case.get('expected_kinds', [])}")
        lines.append(f"- detector says: {case.get('detector_says', [])}")
        lines.append(f"- detector agrees: {case.get('agrees', False)}")
        lines.append(f"- author reasoning: {case.get('reasoning', '')}")
        lines.append("")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT} ({len(data.get('cases', []))} cases)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
