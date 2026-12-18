"""Threshold-calibration benchmark: are the fast review labels stable
against a deeper search?  For every full-block (inaccuracy/mistake/blunder)
move in the benchmark games, re-analyse the before/after positions at
CALIBRATION_GOLD_TIME_S and re-classify.  Prints the fast-vs-gold
confusion matrix and every disagreement, so the placeholder thresholds can
be judged on evidence.  Does NOT change any threshold.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import chess

import benchmark_review
from teacher.classify import classify_move
from teacher.config import REVIEW_TIME_S, find_stockfish
from teacher.engine import Engine
from teacher.explain import FULL_BLOCK_LABELS, review_pgn_all

GOLD_TIME_S = 3.0

# W8: every badge the tool can emit is re-checked against gold time --
# the benchmark's purpose (item 22) is "every labelled move", and the
# taxonomy added excellent/book/forced/miss/tricky/brilliant/great
LABELS = ("best", "excellent", "good", "inaccuracy", "mistake",
          "blunder", "brilliant", "great", "book", "forced", "miss",
          "tricky")


def _played_move(fen_before: str, fen_after: str) -> chess.Move:
    board = chess.Board(fen_before)
    for move in board.legal_moves:
        probe = board.copy(stack=False)
        probe.push(move)
        if probe.fen() == fen_after:
            return move
    raise ValueError(f"no move from {fen_before} leads to {fen_after}")


def main() -> int:
    confusion: dict[tuple[str, str], int] = {}
    disagreements: list[str] = []
    total = 0
    with Engine(find_stockfish()) as engine:
        for spec in benchmark_review.GAMES:
            # the FAST pass runs with the instability guard OFF (audit item
            # 22): an escalation would inject DEEP_TIME_S re-checks into the
            # very numbers this benchmark compares against gold time
            entries = review_pgn_all(spec["moves"], engine, time_s=REVIEW_TIME_S,
                                     guard_on=False)[0]
            for entry in entries:
                # EVERY labelled move is re-checked against gold time —
                # best/good too, not only full-block (item 22): a best label
                # that the deep search contradicts is exactly the drift this
                # benchmark exists to find
                if entry.classification.label not in LABELS:
                    continue
                total += 1
                move = _played_move(entry.fen_before, entry.fen_after)
                board_before = chess.Board(entry.fen_before)
                board_after = chess.Board(entry.fen_after)
                before_deep = engine.analyse(board_before, time_s=GOLD_TIME_S)
                after_deep = engine.analyse(board_after, time_s=GOLD_TIME_S)
                gold = classify_move(move, before_deep.lines[0], after_deep.lines[0],
                                     entry.color, board_after=board_after)
                fast = entry.classification.label
                confusion[(fast, gold.label)] = confusion.get((fast, gold.label), 0) + 1
                if fast != gold.label:
                    disagreements.append(
                        f"{spec['name']}: {entry.san} fast={fast} "
                        f"(loss {entry.classification.loss:.1f}) -> "
                        f"gold={gold.label} (loss {gold.loss:.1f})")
    print(f"full-block moves checked: {total}")
    print("\nconfusion matrix (fast -> gold):")
    for (fast, gold), n in sorted(confusion.items()):
        print(f"  {fast:10} -> {gold:10}  {n}")
    print(f"\nlabel agreement: {total - len(disagreements)}/{total}")
    print("\ndisagreements:")
    for line in disagreements:
        print(f"  - {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
