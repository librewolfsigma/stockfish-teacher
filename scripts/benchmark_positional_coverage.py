"""Positional-detector coverage report over the benchmark games (audit
recommendation: 'expand their benchmark coverage before adding many more
detectors').  For every ply of every benchmark game: run the eight pure
positional detectors on the before-board against the ENGINE'S BEST MOVE,
and classify each full-block 'Better:' reason as positional / tactical /
fallback.  Pure detectors need no engine of their own; the review pass
needs Stockfish.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import chess

import benchmark_review
from teacher.config import REVIEW_TIME_S, find_stockfish
from teacher.engine import Engine
from teacher.explain import FULL_BLOCK_LABELS, review_pgn_all
from teacher.features.positional import positional_reasons

POSITIONAL_PREFIXES = (
    "it castles", "it puts the knight on", "it puts the rook on the",
    "it advances your passed pawn", "it creates a passed pawn",
    "it attacks the pawn", "it develops the", "it improves the",
    "it brings the king",
)
FALLBACK = "it is the engine's top choice"


def reason_category(reason: str) -> str:
    if reason.startswith(FALLBACK):
        return "fallback"
    if reason.startswith(POSITIONAL_PREFIXES):
        return "positional"
    return "tactical"


def main() -> int:
    detector_counts: dict[str, int] = {}
    plies = 0
    better_categories = {"positional": 0, "tactical": 0, "fallback": 0}
    with Engine(find_stockfish()) as engine:
        for spec in benchmark_review.GAMES:
            entries = review_pgn_all(spec["moves"], engine, time_s=REVIEW_TIME_S)[0]
            for entry in entries:
                plies += 1
                board = chess.Board(entry.fen_before)
                line = entry.best_line_before
                if line is None or not line.moves:
                    continue
                reasons = positional_reasons(board, line.moves[0])
                for fact in reasons:
                    detector_counts[fact.kind] = detector_counts.get(fact.kind, 0) + 1
                if (entry.classification.label in FULL_BLOCK_LABELS
                        and entry.better and " because " in entry.better):
                    reason = entry.better.split(" because ", 1)[1]
                    better_categories[reason_category(reason)] += 1
    print(f"plies scanned: {plies} across {len(benchmark_review.GAMES)} games")
    print("\npositional detectors firing on the ENGINE'S BEST MOVE:")
    for kind, n in sorted(detector_counts.items(), key=lambda kv: -kv[1]):
        print(f"  {kind:18} {n:3}  ({100 * n / plies:.0f}% of plies)")
    print("\nfull-block 'Better:' reason categories:")
    total = sum(better_categories.values())
    for cat, n in better_categories.items():
        print(f"  {cat:10} {n:3}  ({100 * n / total:.0f}%)" if total else f"  {cat} 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
