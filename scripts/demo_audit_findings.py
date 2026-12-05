"""Demonstrate the audit findings against whatever teacher/ is checked out.

Run with the fixes stashed to see the OLD (buggy) answers; run again with
the fixes restored to see the corrected answers.  Each printout states the
position and the expected verdict.
"""
import chess

from teacher.features.king import detect_back_rank
from teacher.features.tactics import detect_fork, detect_trapped
from teacher.templates import render_fact
from teacher.types import Fact

# finding 1: black king e8, escape Ke7 exists, WHITE to move:
# a false back_rank_weakness is the bug
board = chess.Board("Q3k3/3p1p2/8/8/8/8/8/4K3 w - - 0 1")
facts = detect_back_rank(board, chess.BLACK)
print("back-rank (black, white to move, Ke7 escape):",
      [f.kind for f in facts], "expected: []")

# finding 2a: royal fork Nf6 hits Qd7 + Ke8
board = chess.Board("4k3/3q4/5N2/8/8/8/8/4K3 w - - 0 1")
facts = detect_fork(board, chess.WHITE)
print("royal fork Nf6 (Qd7 + Ke8):",
      [f.squares for f in facts], "expected: [[f6, d7, e8]]")

# finding 2b: Nc6 defended only by the pinned rook d6
board = chess.Board("3k4/5q2/2nr4/4N3/8/8/8/K2R4 w - - 0 1")
facts = detect_fork(board, chess.WHITE)
print("fork N e5 (Nc6 undefended-by-pin + Qf7):",
      [f.squares for f in facts], "expected: [[e5, c6, f7]]")

# finding 4: white in check; knight c3's only evasion Ne2 is met by rook
board = chess.Board("1r2r3/8/8/8/1p6/2N5/8/1N2K3 w - - 0 1")
facts = detect_trapped(board, chess.WHITE)
print("trapped Nc3 while in check:",
      [f.squares for f in facts], "expected: [[c3]]")

# finding 6: equal trade must never say win/lose
fact = Fact(kind="material_change", side=chess.BLACK, pieces=["Q", "q"],
            data={"delta_white_minus_black": 0, "captured": ["Q", "q"],
                  "quiet": True, "plies": 2, "equal": True})
text = render_fact(fact, chess.WHITE)
print("equal-trade sentence:", text)
