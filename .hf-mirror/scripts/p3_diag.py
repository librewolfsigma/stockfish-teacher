"""P3.1 diagnostic: find and print the first few detector/checker
disagreements per detector, with enough position detail to fix the
detector (never the checker)."""
from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))

import chess  # noqa: E402

from test_tactics_crosscheck2 import (  # noqa: E402
    checker_back_rank,
    checker_mate_in_1,
    checker_mate_threat,
    checker_trapped,
)
from teacher.features.king import detect_back_rank  # noqa: E402
from teacher.features.tactics import (  # noqa: E402
    detect_mate_in_1,
    detect_mate_threat,
    detect_trapped,
)

LIMIT_PER = 3
MAX_POSITIONS = 20000


def main() -> None:
    random.seed(20261206)
    shown = {"mate_in_1": 0, "mate_threat": 0, "trapped": 0,
             "back_rank_weakness": 0}
    positions = 0
    board = chess.Board()
    while positions < MAX_POSITIONS:
        if board.is_game_over():
            board = chess.Board()
            continue
        positions += 1
        if shown["mate_in_1"] < LIMIT_PER:
            det = {f.data["uci"] for f in detect_mate_in_1(board)}
            chk = checker_mate_in_1(board)
            if det != chk:
                print(f"mate_in_1 @ {board.fen()}\n  detector={sorted(det)}"
                      f"\n  checker ={sorted(chk)}")
                shown["mate_in_1"] += 1
        if shown["mate_threat"] < LIMIT_PER and not board.is_check():
            det = {f.data["uci"] for f in detect_mate_threat(board)}
            chk = checker_mate_threat(board)
            if det != chk:
                print(f"mate_threat @ {board.fen()}\n  detector={sorted(det)}"
                      f"\n  checker ={sorted(chk)}")
                shown["mate_threat"] += 1
        for side in (chess.WHITE, chess.BLACK):
            if shown["trapped"] < LIMIT_PER:
                det = {f.squares[0] for f in detect_trapped(board, side)}
                chk = checker_trapped(board, side)
                if det != chk:
                    piece = board.piece_at((det ^ chk).pop()) if (det ^ chk) else "?"
                    print(f"trapped({side}) @ {board.fen()}"
                          f"\n  detector={sorted(map(str, det))}"
                          f"\n  checker ={sorted(map(str, chk))}"
                          f"\n  disputed piece: {piece}")
                    shown["trapped"] += 1
            if shown["back_rank_weakness"] < LIMIT_PER:
                det = {frozenset(f.squares) for f in detect_back_rank(board, side)}
                chk = checker_back_rank(board, side)
                if det != chk:
                    print(f"back_rank({side}) @ {board.fen()}"
                          f"\n  detector={sorted(map(str, det))}"
                          f"\n  checker ={sorted(map(str, chk))}")
                    shown["back_rank_weakness"] += 1
        if all(v >= LIMIT_PER for v in shown.values()):
            break
        board.push(random.choice(list(board.legal_moves)))
    print(f"\nscanned {positions} positions; shown={shown}")


if __name__ == "__main__":
    main()
