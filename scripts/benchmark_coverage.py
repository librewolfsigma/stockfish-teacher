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
AFTER (compare), as a nightly job (engine noise: not a PR gate).

W8.2: with --state FILE, each game's aggregates are keyed by the hash
of its movetext + review time + engine identity; unchanged games are
SKIPPED (their stats and fallbacks are reused from the state file) and
the table states reviewed vs skipped counts honestly.  A missing or
corrupt state file reviews everything (fail open); another engine
build re-reviews everything (the identity is part of the key)."""
from __future__ import annotations

import argparse
import hashlib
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
        except (AttributeError, TypeError):
            # a predicate that cannot evaluate this shape falls through
            # to the next bucket BY DESIGN (the fallthrough IS the
            # handling): the retreat test's b.king() is None on a
            # king-less carrier and square_distance then does None
            # arithmetic (TypeError); the other predicates only gap on
            # missing pieces (AttributeError).  Anything else would be
            # a real bug and must propagate, not be swallowed.
            continue
    return CLUSTERS[-1][0]


def _game_hash(movetext: str, time_s: float, engine_name: str) -> str:
    """The identity of one game's review: its moves, the review time and
    the engine build.  Any change re-reviews the game."""
    material = f"{movetext}|{time_s}|{engine_name}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _load_state(path: str) -> dict:
    """The per-game state; missing or corrupt means review everything
    (fail open -- a broken schedule never hides real review work)."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_state(path: str, state: dict) -> None:
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as handle:
        json.dump(state, handle, indent=1)
    Path(tmp_path).replace(path)



def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=0,
                        help="review only the first N games (0 = all)")
    parser.add_argument("--time-s", type=float, default=0.2,
                        help="review time per position (documented in the "
                             "table header)")
    parser.add_argument("--dump", default=str(ROOT / "fallbacks.json"),
                        help="where to dump the fallback moves for S2.3")
    parser.add_argument("--state", default=None, metavar="FILE",
                        help="per-game review state (W8.2): unchanged games "
                             "are skipped and their stats reused; absent = "
                             "review everything (the pre-W8.2 behavior)")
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

    state = _load_state(args.state) if args.state else None
    reviewed_games = skipped_games = moves_from_cache = 0
    used_keys: set[str] = set()   # the pruned state tracks THIS corpus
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
            movetext = " ".join(movetext_parts)
            pgn = (f'[Event "cov-{gi}"]\n[Result "*"]\n\n'
                   + movetext + " *\n")
            key = _game_hash(movetext, args.time_s, engine.identity())
            if state is not None and key in state:
                used_keys.add(key)
                # W8.2: this game is unchanged since its last review --
                # reuse the stored aggregates, run no engine work
                cached = state[key]
                skipped_games += 1
                moves_seen += cached["moves"]
                moves_from_cache += cached["moves"]
                for label, count in cached["labels"].items():
                    labels[label] = labels.get(label, 0) + count
                weak_total += cached["weak_total"]
                weak_with_cause += cached["weak_with_cause"]
                escalations += cached["escalations"]
                fallback_blocks += cached["fallback_blocks"]
                fallbacks.extend(cached["fallbacks"])
                continue
            reviewed_games += 1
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
            if state is not None:
                used_keys.add(key)
                # W8.2: store this game's aggregates under its identity
                game_fallbacks = [f for f in fallbacks
                                  if f["fen"] in
                                  {e.fen_before for e in entries}]
                state[key] = {
                    "moves": len(entries),
                    "labels": {label: sum(1 for e in entries
                                          if e.classification.label == label)
                               for label in set(
                                   e.classification.label for e in entries)},
                    "weak_total": sum(1 for e in entries
                                      if e.classification.label in WEAK),
                    "weak_with_cause": sum(
                        1 for e in entries
                        if e.classification.label in WEAK
                        and any(f.kind in DANGER_KINDS
                                and is_danger_for(f, e.color)
                                for f in e.facts)),
                    "escalations": sum(1 for e in entries if e.escalated),
                    "fallback_blocks": sum(
                        1 for e in entries
                        if e.classification.label in WEAK and e.better
                        and FALLBACK_MARK in e.better),
                    "fallbacks": game_fallbacks,
                }

    minutes = (time.time() - wall) / 60
    table = [
        "| metric | value |",
        "|---|---|",
        f"| games reviewed | {reviewed_games} |",
        f"| games skipped (unchanged, stats reused) | {skipped_games} |",
        f"| moves reviewed this run | {moves_seen - moves_from_cache} |",
        f"| moves total (incl. reused from cache) | {moves_seen} |",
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

    if state is not None and args.state:
        _save_state(args.state, {k: state[k] for k in used_keys
                                 if k in state})
    Path(args.dump).write_text(
        json.dumps(fallbacks, indent=1), encoding="utf-8")
    print(f"\nfallback moves dumped: {len(fallbacks)} -> {args.dump}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
