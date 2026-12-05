"""B3 evidence: label distribution under the OLD vs NEW thresholds.

The SAME engine evals (depth 12, seeded random-play games) are labelled
twice -- first with the frozen pre-alignment ladder, then with the
Lichess-aligned ladder now in config.py -- so any difference comes from
the thresholds alone, never from the engine.  Prints the before/after
distribution and the relabel matrix; output is pasted into PROGRESS.md.
"""
from __future__ import annotations

import random
import sys
from collections import Counter

import chess

sys.path.insert(0, ".")  # repo root; run from the repo root

from teacher import classify as clf  # noqa: E402
from teacher.classify import classify_move  # noqa: E402
from teacher.config import WIN_PCT_THRESHOLDS  # noqa: E402
from teacher.engine import Engine  # noqa: E402
from teacher.types import Analysis, LineEval  # noqa: E402

SEED = 20261205
GAMES = 12
MAX_PLIES = 80
DEPTH = 12

# frozen pre-alignment ladder (config.py before round 1 item B3)
OLD_THRESHOLDS = {"best": 5.0, "good": 10.0, "inaccuracy": 20.0, "mistake": 30.0}


def seeded_game(rng: random.Random) -> list[chess.Move]:
    """One seeded random-play game (legal moves only, no engine)."""
    board = chess.Board()
    moves: list[chess.Move] = []
    while not board.is_game_over() and len(moves) < MAX_PLIES:
        moves.append(rng.choice(list(board.legal_moves)))
        board.push(moves[-1])
    return moves


def main() -> None:
    rng = random.Random(SEED)
    games = [seeded_game(rng) for _ in range(GAMES)]
    total_moves = sum(len(g) for g in games)

    evals: dict[str, Analysis] = {}
    labels_old: Counter = Counter()
    labels_new: Counter = Counter()
    relabels: Counter = Counter()
    losses: list[float] = []

    with Engine() as engine:
        print(f"engine identity : {engine.identity()}")
        print(f"search limit    : depth {DEPTH}")
        print(f"seed / games    : {SEED} / {GAMES} random-play games, "
              f"{total_moves} played moves")

        def analyse(board: chess.Board) -> Analysis:
            cached = evals.get(board.fen())
            if cached is None:
                cached = engine.analyse(board, depth=DEPTH, multipv=1)
                evals[board.fen()] = cached
            return cached

        for moves in games:
            board = chess.Board()
            line_before = analyse(board)
            for played in moves:
                after_board = board.copy()
                after_board.push(played)
                line_after = analyse(after_board)
                mover = board.turn

                clf.WIN_PCT_THRESHOLDS = OLD_THRESHOLDS
                old = classify_move(played, line_before.lines[0],
                                    line_after.lines[0], mover)
                clf.WIN_PCT_THRESHOLDS = WIN_PCT_THRESHOLDS
                new = classify_move(played, line_before.lines[0],
                                    line_after.lines[0], mover)

                labels_old[old.label] += 1
                labels_new[new.label] += 1
                if old.label != new.label:
                    relabels[f"{old.label} -> {new.label}"] += 1
                losses.append(new.loss)
                board = after_board
                line_before = line_after

    def table(counter: Counter) -> str:
        order = ["best", "good", "inaccuracy", "mistake", "blunder"]
        n = sum(counter.values())
        return "  ".join(f"{k}:{counter.get(k, 0)} ({100 * counter.get(k, 0) / n:.1f}%)"
                         for k in order)

    print(f"positions analysed (unique FENs): {len(evals)}")
    print(f"median loss  : {sorted(losses)[len(losses) // 2]:.1f} win%-points")
    print(f"BEFORE (5/10/20/30): {table(labels_old)}")
    print(f"AFTER  (3/5/10/15) : {table(labels_new)}")
    print("relabels (old -> new):")
    for change, count in relabels.most_common():
        print(f"  {change:24s} {count}")
    weak_old = sum(v for k, v in labels_old.items() if k in ("inaccuracy", "mistake", "blunder"))
    weak_new = sum(v for k, v in labels_new.items() if k in ("inaccuracy", "mistake", "blunder"))
    print(f"weak moves total  : before {weak_old} -> after {weak_new} "
          f"({100 * weak_old / total_moves:.1f}% -> {100 * weak_new / total_moves:.1f}%)")


if __name__ == "__main__":
    main()
