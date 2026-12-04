"""Claims-verification harness (audit task: 'don't blindly trust').

Re-derives the Phase 2 evidence LIVE and byte-compares it against the
values recorded in turn 2's report / PROGRESS.md, then prints the live
5...d6 "You missed" block.  Exits 0 only when every checked claim holds.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import chess

import benchmark_review
from teacher.config import REVIEW_TIME_S, find_stockfish
from teacher.engine import Engine
from teacher.explain import FULL_BLOCK_LABELS, _best_move_reason, review_pgn_all
from teacher.features import collect_facts
from teacher.types import LineEval

STUB_LINE = LineEval(moves=[], cp=0, mate=None, depth=20)

# recorded in PROGRESS.md / the Phase 2 report (turn 2)
RECORDED_TABLE = {
    "A": "Better: Bb5 because it develops the bishop from f1",
    "B": "Better: O-O because it castles kingside, tucking the king behind 3 pawns",
    "C": "Better: d4 because it attacks the bishop on c5, which is undefended",
    "D": ("Better: Nd5 because it puts the knight on d5, a square protected "
          "by a pawn that no enemy pawn can attack (an outpost)"),
    "E": ("Better: Rd1 because it puts the rook on the open d-file and it "
          "improves the rook: from 3 to 10 available squares"),
    "G": "Better: d6 because it advances your passed pawn to d6",
    "H": ("Better: Kf3 because it brings the king closer to the centre "
          "(from 2 to 1 squares away)"),
    "I": "Better: Nc4 because it improves the knight: from 3 to 7 available squares",
}
CASES = {
    "A": ("r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3", "f1b5"),
    "B": ("r1bqk1nr/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4", "e1g1"),
    "C": ("r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2P2N2/PP1P1PPP/RNBQK2R w KQkq - 1 5", "d2d4"),
    "D": ("4k3/pp3ppp/8/8/4P3/2N5/PPP2PPP/4K3 w - - 0 1", "c3d5"),
    "E": ("4k3/pp3ppp/8/8/8/8/PP3PPP/R3K3 w - - 0 1", "a1d1"),
    "G": ("8/5k2/8/3P4/8/8/4K3/8 w - - 0 1", "d5d6"),
    "H": ("8/5pk1/6p1/8/8/6P1/5PK1/8 w - - 0 1", "g2f3"),
    "I": ("4k3/pp3ppp/8/8/8/N7/PPP2PPP/4K3 w - - 0 1", "a3c4"),
}
RECORDED_CENSUS = {"Opera": 1, "Blackburne": 1, "Immortal": 1}
RECORDED_TOTAL = (3, 14)

fails = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global fails
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail and not ok else ""))
    if not ok:
        fails += 1


print("== audit 4: A..I Better sentences vs recorded ==")
for cid, expected in RECORDED_TABLE.items():
    fen, uci = CASES[cid]
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    reason = _best_move_reason(board, move, board.turn, collect_facts(board), STUB_LINE)
    live = f"Better: {board.san(move)} because {reason}"
    check(f"case {cid}", live == expected, f"live={live!r} recorded={expected!r}")

print("== audit 4b: fallback census vs recorded (3/14) ==")
with Engine(find_stockfish()) as engine:
    total_fb = total_blocks = 0
    for spec in benchmark_review.GAMES:
        entries = review_pgn_all(spec["moves"], engine, time_s=REVIEW_TIME_S)[0]
        blocks = [e for e in entries
                  if e.classification.label in FULL_BLOCK_LABELS and e.better]
        fb = [e for e in blocks if "it is the engine's top choice" in e.better]
        total_fb += len(fb)
        total_blocks += len(blocks)
        for key, recorded in RECORDED_CENSUS.items():
            if spec["name"].startswith(key):
                check(f"census {key} {recorded}/{len(blocks)}", len(fb) == recorded,
                      f"live={len(fb)}")
    check("census TOTAL 3/14", (total_fb, total_blocks) == RECORDED_TOTAL,
          f"live={total_fb}/{total_blocks}")

    print("== audit 5: live 5...d6 You-missed block ==")
    entries = review_pgn_all("1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. a3 Nf6 5. h3 d6",
                             engine, time_s=REVIEW_TIME_S)[0]
    d6 = entries[9]
    print(d6.render())
    check("5...d6 first sentence starts 'You missed that'",
          d6.what_happened and d6.what_happened[0].startswith("You missed that"))
    check("5...d6 mentions e4", "e4" in (d6.what_happened or [""])[0])
    check("5...d6 cap 2 facts", len(d6.what_happened) <= 2)
    check("5...d6 Better starts 'Better: Nxe4'",
          bool(d6.better) and d6.better.startswith("Better: Nxe4 because"))

print(f"\n{'ALL CLAIMS VERIFIED' if fails == 0 else str(fails) + ' CLAIM(S) FAILED'}")
sys.exit(0 if fails == 0 else 1)
