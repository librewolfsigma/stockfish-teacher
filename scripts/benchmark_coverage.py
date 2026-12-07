#!/usr/bin/env python3
"""S2.2 coverage benchmark over the REAL-GAME corpus.

Reviews tests/data/real_games.pgn (or --games N first games) through the
full product path and prints a markdown table:
  games, moves reviewed, label counts, the "Better:" GENERIC-FALLBACK
  rate (weak-move blocks whose Better reason is the engine-top-choice
  fallback, not a verified cause), the fraction of weak moves carrying
  >= 1 verified cause, average seconds per game, and unstable-eval
  escalations.  Falls back to benchmark + seeded synthetic games when the
  corpus is absent.  Report only: no thresholds, no gate.
Also dumps fallback weak moves (FEN + SAN + classification) to a JSON for
the S2.3 clustering step.  Run BEFORE the S3 detectors (baseline) and
AFTER (compare), as a nightly job (engine noise: not a PR gate)."""
from __future__ import annotations

import argparse
import io
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import chess.pgn  # noqa: E402

from teacher.config import REVIEW_TIME_S  # noqa: E402
from teacher.engine import Engine  # noqa: E402
from teacher.explain import review_pgn_all  # noqa: E402
from teacher.features import DANGER_KINDS, is_danger_for  # noqa: E402

CORPUS = ROOT / "tests" / "data" / "real_games.pgn"
FALLBACK_MARK = "engine's top choice"
BETTER_SPLIT = " because "
WEAK = ("inaccuracy", "mistake", "blunder")
CLUSTERS = [
    ("quiet_pawn_move", lambda b, m: b.piece_type_at(m.from_square)
     == chess.PAWN and not b.is_capture(m)),
    ("retreat", lambda b, m: chess.square_distance(
        m.to_square, b.king(not b.turn)) >
     chess.square_distance(m.from_square, b.king(not b.turn))),
    ("trade_capture", lambda b, m: b.is_capture(m)),
    ("rook_lift", lambda b, m: b.piece_type_at(m.from_square) == chess.ROOK
     and abs(chess.square_file(m.to_square)
             - chess.square_file(m.from_square)) > 0),
    ("king_move", lambda b, m: b.piece_type_at(m.from_square) == chess.KING),
    ("repositioning", lambda b, m: True),  # bucket of last resort
]


def _cluster(board: chess.Board, move: chess.Move) -> str:
    for name, test in CLUSTERS[:-1]:
        try:
            if test(board, move):
                return name
        except Exception:
            continue
    return CLUSTERS[-1][0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=0,
                        help="review only the first N games (0 = all)")
    parser.add_argument("--time-s", type=float, default=0.2,
                        help="review time per position (documented in the "
                             "table header)")
    parser.add_argument("--dump", default=str(ROOT / "fallbacks.json"),
                        help="where to dump the fallback moves for S2.3")
    args = parser.parse_args()

    if CORPUS.exists():
        pgn_text = CORPUS.read_text(encoding="utf-8")
        source = f"real corpus ({CORPUS.name})"
    else:  # documented fallback: benchmark + seeded games
        import benchmark_review
        pgn_text = "\n\n".join(spec["moves"] for spec in
                               benchmark_review.GAMES)
        source = "FALLBACK: benchmark games (no real corpus)"

    games = []
    stream = io.StringIO(pgn_text)
    while True:
        game = chess.pgn.read_game(stream)
        if game is None:
            break
        node = chess.pgn.Game()
        node.headers = game.headers
        moves = []
        for mv in game.mainline_moves():
            moves.append(mv)
        if moves:
            games.append(moves)
    if args.games:
        games = games[:args.games]

    fallbacks: list[dict] = []
    labels = {k: 0 for k in ("best", "good", "inaccuracy", "mistake",
                             "blunder")}
    weak_total = weak_with_cause = escalations = 0
    fallback_blocks = 0
    moves_seen = 0
    wall = time.time()
    per_game: list[float] = []

    with Engine() as engine:
        board_for_replay = chess.Board()
        print(f"source: {source}; review time {args.time_s}s/game-position")
        for gi, moves in enumerate(games):
            board = chess.Board()
            movetext_parts = []
            for i, mv in enumerate(moves):
                if i % 2 == 0:
                    movetext_parts.append(f"{i // 2 + 1}.")
                movetext_parts.append(board.san(mv))
                board.push(mv)
            pgn = (f'[Event "cov-{gi}"]\n[Result "*"]\n\n'
                   + " ".join(movetext_parts) + " *\n")
            t0 = time.time()
            entries = review_pgn_all(pgn, engine, time_s=args.time_s)[0]
            per_game.append(time.time() - t0)
            for entry in entries:
                moves_seen += 1
                label = entry.classification.label
                labels[label] = labels.get(label, 0) + 1
                if entry.escalated:
                    escalations += 1
                if label in WEAK:
                    weak_total += 1
                    causes = [f for f in entry.facts
                              if f.kind in DANGER_KINDS
                              and is_danger_for(f, entry.color)]
                    if causes:
                        weak_with_cause += 1
                    if entry.better and FALLBACK_MARK in entry.better:
                        fallback_blocks += 1
                        b = chess.Board(entry.fen_before)
                        # the fallback explains the ENGINE's move: parse
                        # it out of the rendered Better line ("Better:
                        # {best_san} -- ..."), not the played move
                        head = entry.better.split(BETTER_SPLIT, 1)[0]
                        best_san = head.removeprefix("Better: ").strip() \
                            .rstrip("!?+#")
                        try:
                            mv = b.parse_san(best_san)
                        except ValueError:
                            mv = b.parse_san(entry.san)
                        fallbacks.append({
                            "fen": entry.fen_before,
                            "san": best_san,
                            "played": entry.san,
                            "label": label,
                            "cluster": _cluster(b, mv),
                        })

    minutes = (time.time() - wall) / 60
    table = [
        "| metric | value |",
        "|---|---|",
        f"| games reviewed | {len(games)} |",
        f"| moves reviewed | {moves_seen} |",
        f"| best / good | {labels['best']} / {labels['good']} |",
        f"| inaccuracy | {labels['inaccuracy']} |",
        f"| mistake | {labels['mistake']} |",
        f"| blunder | {labels['blunder']} |",
        f"| weak moves | {weak_total} |",
        f"| weak moves with >=1 verified cause | {weak_with_cause} "
        f"({100.0 * weak_with_cause / weak_total:.0f}% of weak)"
        if weak_total else "| weak moves with >=1 verified cause | 0 |",
        f"| Better generic-fallback rate | "
        f"{100.0 * fallback_blocks / weak_total:.1f}% of weak moves"
        if weak_total else "| Better generic-fallback rate | n/a |",
        f"| avg seconds per game | {sum(per_game) / len(per_game):.1f}s "
        f"(at {args.time_s}s/position)" if per_game
        else "| avg seconds per game | n/a |",
        f"| unstable-eval escalations | {escalations} |",
        f"| wall time | {minutes:.1f} min |",
    ]
    print("\n".join(table))

    Path(args.dump).write_text(
        json.dumps(fallbacks, indent=1), encoding="utf-8")
    print(f"\nfallback moves dumped: {len(fallbacks)} -> {args.dump}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
