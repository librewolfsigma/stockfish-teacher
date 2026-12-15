"""Phase 2 evidence (2c): the exact "Better:" sentence the tool produces
for owner cases A..I, and the engine-choice fallback census over the six
benchmark games.  Read-only: imports teacher and scripts.benchmark_review
without modifying anything.  Prints evidence; does NOT grade it.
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


def better_sentences() -> None:
    print("## Better: sentence the tool produces (owner cases A..I)\n")
    print("| id | move | sentence |")
    print("| --- | --- | --- |")
    for cid in sorted(CASES):
        fen, uci = CASES[cid]
        board = chess.Board(fen)
        move = chess.Move.from_uci(uci)
        reason = _best_move_reason(board, move, board.turn,
                                   collect_facts(board), STUB_LINE)
        san = board.san(move)
        print(f"| {cid} | {san} | Better: {san} because {reason} |")


def fallback_census() -> None:
    print("\n## Engine-choice fallback census over the six benchmark games\n")
    grand_fb = grand_blocks = grand_nonbest = 0
    with Engine(find_stockfish()) as engine:
        for spec in benchmark_review.GAMES:
            entries = review_pgn_all(spec["moves"], engine, time_s=REVIEW_TIME_S)[0]
            blocks = [e for e in entries
                      if e.classification.label in FULL_BLOCK_LABELS and e.better]
            fallbacks = [e for e in blocks if "it is the engine's top choice" in e.better]
            nonbest = [e for e in entries if e.classification.label != "best"]
            grand_fb += len(fallbacks)
            grand_blocks += len(blocks)
            grand_nonbest += len(nonbest)
            print(f"### {spec['name']}: fallback {len(fallbacks)}/{len(blocks)} "
                  f"full-block moves ({len(nonbest)} non-best plies total)")
            for entry in fallbacks:
                print(f"  {entry.header()}")
                print(f"  {entry.better}")
    print(f"\nTOTAL: fallback Better lines {grand_fb}/{grand_blocks} full-block moves "
          f"(all games: {grand_nonbest} non-best plies)")


if __name__ == "__main__":
    better_sentences()
    fallback_census()
