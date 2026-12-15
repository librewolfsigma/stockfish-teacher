"""Horizon experiment behind the adaptive-analysis recommendation: does
more search time vindicate the Immortal Game's famous 18.Bd6!?  Probes the
position after 17...Qxb2 (before 18.Bd6) at the review time, the adaptive
time (3x), the documented 3s, and 9s, with multipv=2 so BOTH candidates
(Bd6 and the quiet Rae1) show their evaluations.  Prints evidence; does
not change product defaults.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import chess

import benchmark_review
from teacher.engine import Engine
from teacher.explain import analyse_cached

PGN = benchmark_review.IMMORTAL
MOVES = PGN.split()  # walk tokens, stop before 18.Bd6


def position_before_18th() -> chess.Board:
    board = chess.Board()
    for token in MOVES:
        if token in ("1-0", "0-1", "1/2-1/2", ""):
            continue
        if token.startswith("18."):
            break
        if "." in token and token[0].isdigit():
            # "1.e4" -> "e4"; "12...Qg6" -> "Qg6"
            token = token.split(".", 1)[1].lstrip(".")
        if token:
            board.push_san(token)
    return board


def main() -> int:
    board = position_before_18th()
    print("position before 18.Bd6:", board.fen())
    with Engine(__import__("teacher.config", fromlist=["find_stockfish"]).find_stockfish()) as engine:
        for time_s in (0.4, 1.2, 3.0, 9.0):
            analysis = analyse_cached(engine, None, board, time_s=time_s, multipv=3)
            print(f"\n-- time {time_s}s, top 3 (SAN as python-chess renders it):")
            for line in analysis.lines:
                san = board.san(line.moves[0])
                mark = "  <-- the famous move" if san == "Bd6" else ""
                print(f"   {san:8} cp={line.cp}{mark}")
    print("\n(deterministic caveat: multithreaded sf at fixed wall time is "
          "not bit-reproducible; magnitudes are stable)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
