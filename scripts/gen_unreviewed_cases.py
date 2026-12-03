"""Generate tests/unreviewed_positional_cases.json (TASK 10, UNREVIEWED).

15 proposed quiet-move cases: 10 positive + 5 negative controls.  Every FEN
is built or validated with python-chess (the generator replays SAN and
asserts legality); the EXPECTED kinds are the author's chess reasoning, ONE
sentence per case.  The detector's actual output is recorded separately as
"detector_says" so the reviewer can see agreements and mismatches at a
glance -- mismatches are reported to the maintainer, never silently folded
into the expectations.

The JSON is marked UNREVIEWED and nothing in the test suite imports it; it
is excluded from CI until the maintainer approves the expectations.
Run:  python3 scripts/gen_unreviewed_cases.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from teacher.features.positional import positional_reasons

# (fen, move, expected_kinds, reasoning) -- expectations are hand reasoning,
# NOT derived from the detectors.
CASES = [
    ("r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R w KQkq - 6 5",
     "O-O", ["castling"],
     "King goes e1-g1 with the rook h1-f1; the fact records the pawn shield."),
    ("rnbq1rk1/ppp2ppp/3b1n2/3p4/3P4/2NBPN2/PPP2PPP/R2Q1RK1 w - - 0 7",
     "Nf3-e5", ["outpost"],
     "Knight lands on e5 (relative rank 5), protected by the d4 pawn, and "
     "no enemy pawn can ever attack e5 (black's e/f pawns are gone, the "
     "d5 pawn marches away from it)."),
    ("4r1kr/ppp2ppp/8/8/8/8/8/2K4R w - - 0 1",
     "Rhe1", ["rook_open_file"],
     "Rook enters the e-file it does not occupy; the file has no pawns "
     "at all (open)."),
    ("8/5k2/8/3P4/8/8/4K3/8 w - - 0 1",
     "d5-d6", ["passed_pawn_push"],
     "d6 is a passed square (no black pawn on d/e/c files ahead) and "
     "relative rank 6 >= 5."),
    ("rnbqkbnr/ppp1pppp/3p4/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 3",
     "e4-e5", ["pawn_lever"],
     "The non-capturing e5 push attacks the black pawn on d6 (and the "
     "empty f6)."),
    ("rnbqkb1r/pppp1ppp/5n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
     "Nb1-c3", ["development"],
     "Knight leaves its starting b1 square and does not stay on the back "
     "rank (mobility gain may co-fire)."),
    ("r1bqkbnr/pppp1ppp/2n5/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 4 4",
     "Bf1-c4", ["development", "mobility_gain"],
     "Bishop develops from f1 to the active c4 diagonal and gains well "
     "over 3 available squares."),
    ("8/4k3/8/8/8/4K3/8/6R1 w - - 0 1",
     "Ke3-e4", ["king_activity"],
     "No queens on the board and the king steps nearer the d4/e4/d5/e5 "
     "centre (distance 1 -> 0)."),
    ("r3k2r/pppq1ppp/2npbn2/2b1p3/2B1P3/2NPBN2/PPPQ1PPP/R3K2R w KQkq - 6 8",
     "O-O-O", ["castling"],
     "Queenside castling: king e1-c1, rook a1-d1, shield counted after."),
    ("3r2k1/ppp2ppp/8/8/8/8/PPP2PPP/R3R1K1 w - - 0 1",
     "Ra1-d1", ["rook_open_file"],
     "Rook changes to the d-file, which has no own pawn and no enemy pawn "
     "(open; a mobility gain may co-fire)."),
    # negative controls: the detector must stay silent
    ("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
     "a2-a3", [],
     "A start-position pawn push attacks nothing, is not passed, develops "
     "nothing."),
    ("8/4k3/8/8/8/8/4K2q/8 w - - 0 1",
     "Ke2-e3", [],
     "A queen is still on the board, so king_activity must not fire even "
     "though the king steps towards the centre."),
    ("8/4k3/8/8/8/4K3/8/6R1 w - - 0 1",
     "Ke3-d3", [],
     "The king moves but its distance to the centre squares does not "
     "decrease (1 -> 1), so king_activity stays silent."),
    ("rnbqkb1r/pppp1ppp/5n2/4p3/4P3/2N2N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
     "Nc3-b5", [],
     "The knight already left its starting square, so development must "
     "not fire again; b5 is unprotected, so no outpost either."),
    ("3r2k1/ppp2ppp/8/8/8/8/PPP2PPP/3R2K1 w - - 0 1",
     "Rd1-d2", [],
     "The rook stays on the same file, so rook_open_file must not fire."),
]


def main() -> int:
    payload = {
        "status": "UNREVIEWED -- expectations are the author's chess "
                  "reasoning, NOT maintainer-approved; nothing in CI "
                  "imports this file until reviewed",
        "proposed_by": "GLM (task 10)",
        "detector_under_test": "teacher.features.positional.positional_reasons",
        "cases": [],
    }
    problems = []
    for fen, san, expected, reasoning in CASES:
        board = chess.Board(fen)
        if not board.is_valid():
            problems.append(f"{fen}: invalid position")
            continue
        try:
            move = board.parse_san(san)
        except ValueError as exc:
            problems.append(f"{san!r} on {fen}: illegal ({exc})")
            continue
        detector_says = [f.kind for f in positional_reasons(board, move)]
        payload["cases"].append({
            "fen": fen,
            "move": san,
            "uci": move.uci(),
            "expected_kinds": expected,
            "reasoning": reasoning,
            "detector_says": detector_says,
            "agrees": set(detector_says) == set(expected),
        })
    if problems:
        for problem in problems:
            print("PROBLEM:", problem)
        return 1
    out = Path(__file__).resolve().parent.parent / "tests" / "unreviewed_positional_cases.json"
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    mismatches = [c for c in payload["cases"] if not c["agrees"]]
    print(f"wrote {out} with {len(payload['cases'])} cases "
          f"({len(mismatches)} expectation/detector mismatches)")
    for case in mismatches:
        print(f"  MISMATCH {case['move']} on {case['fen']}: "
              f"expected {case['expected_kinds']}, detector says {case['detector_says']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
