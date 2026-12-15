#!/usr/bin/env python3
"""Build tests/reviewed_positional_cases.json (Fix-6, verdict item 4).

Loads the UNREVIEWED provenance file, re-runs the CURRENT detectors on all
15 cases, embeds the per-case adjudication (decision + note), and FAILS if
any case does not reproduce exactly -- so the reviewed file can never
drift from what the detectors actually say.  The unreviewed file is left
unmodified as the historical record.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from teacher.features.positional import positional_reasons  # noqa: E402

SRC = ROOT / "tests" / "unreviewed_positional_cases.json"
DST = ROOT / "tests" / "reviewed_positional_cases.json"

# per-case adjudication (Fix-6): decision + the reviewer's note.  Cases 6
# and 10 amend the expected kinds to include the co-firing mobility fact
# their own reasoning sentence anticipated; case 2 is resolved by Fix-2's
# reachability model (the old conservative rule was the false-negative
# side; the reasoning itself was sound).
NOTES = {
    1: ("APPROVED", "kind agreement; the shield_pawns count is re-derivable "
        "from the FEN (3 own pawns on f2/g2/h2 around the king's g1)."),
    2: ("APPROVED", "resolved by Fix-2: the old conservative rule rejected "
        "the outpost because the d5 pawn stands beyond the square, but the "
        "pawn marches AWAY (it attacks c4/e4, never e5), and the f7 pawn's "
        "path to its attack square f6 is blocked by the f6 knight.  Under "
        "the refined criteria the expectation's reasoning is sound -- the "
        "external verdict's 'incorrect reasoning' assessment described the "
        "old detector's behaviour and is superseded by the refined model."),
    3: ("APPROVED", "kind agreement; the e-file has no pawns of either "
        "colour (open) and the rook enters from h1."),
    4: ("APPROVED", "kind agreement; d6 is passed and relative rank 6."),
    5: ("APPROVED", "kind agreement; the e5 push attacks the d6 pawn."),
    6: ("APPROVED (amended)", "the expectation listed only development, but "
        "the case's own reasoning says 'mobility gain may co-fire' -- it "
        "does, verifiably: the knight's legal destinations go 2 (a3, c3) "
        "-> 5 (b1, a4, b5, d5).  The amended expectation includes it."),
    7: ("APPROVED", "kind agreement (development + mobility_gain co-fire "
        "as expected)."),
    8: ("APPROVED", "kind agreement; queenless position, king approaches "
        "the centre squares."),
    9: ("APPROVED", "kind agreement; queenside castling with the shield "
        "count on the c-file neighbourhood."),
    10: ("APPROVED (amended)", "same pattern as case 6: the reasoning "
         "anticipates a co-firing mobility fact, which the detector "
         "produces verifiably (legal 3 -> 10 on the open d-file).  The "
         "amended expectation includes it."),
    11: ("APPROVED", "negative control: the detector stays silent as "
         "expected."),
    12: ("APPROVED", "negative control: the detector stays silent as "
         "expected."),
    13: ("APPROVED", "negative control: the detector stays silent as "
         "expected."),
    14: ("APPROVED", "negative control: the detector stays silent as "
         "expected."),
    15: ("APPROVED", "negative control: the detector stays silent as "
         "expected."),
}

# cases whose expected_kinds are amended by the adjudication (co-firing
# mobility fact sanctioned by the case's own reasoning)
AMENDED_KINDS = {6: ["development", "mobility_gain"],
                 10: ["rook_open_file", "mobility_gain"]}

src = json.loads(SRC.read_text())
out_cases = []
for idx, case in enumerate(src["cases"], 1):
    board = chess.Board(case["fen"])
    move = chess.Move.from_uci(case["uci"])
    facts = positional_reasons(board, move)
    kinds = [f.kind for f in facts]
    decision, note = NOTES[idx]
    expected_kinds = AMENDED_KINDS.get(idx, case["expected_kinds"])
    if kinds != expected_kinds:
        sys.exit(f"case {idx} does not reproduce: detector {kinds} != "
                 f"expected {expected_kinds}")
    out_cases.append({
        "fen": case["fen"],
        "move": case["move"],
        "uci": case["uci"],
        "expected_kinds": expected_kinds,
        "expected_facts": {f.kind: f.data for f in facts},
        "decision": decision,
        "note": note,
        "original_expected_kinds": case["expected_kinds"],
        "original_reasoning": case["reasoning"],
    })

out = {
    "status": ("REVIEWED -- each of the 15 cases individually resolved "
               "2026-12-07 (Fix-6, external verdict item 4, owner-approved "
               "remediation plan); CI imports this file via "
               "tests/test_reviewed_positional_cases.py; final wording "
               "sign-off remains the maintainer's"),
    "provenance": ("tests/unreviewed_positional_cases.json (kept unmodified "
                   "as the historical record; its 'agrees' flags record the "
                   "OLD detectors' output, superseded by Fix-1/Fix-2)"),
    "cases": out_cases,
}
DST.write_text(json.dumps(out, indent=2) + "\n")
print(f"wrote {DST} with {len(out_cases)} reviewed cases, all reproducing")
