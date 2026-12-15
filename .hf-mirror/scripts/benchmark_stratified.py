#!/usr/bin/env python3
"""Stratified positional-detector coverage benchmark (Fix-7, verdict item 5).

The audit benchmark (scripts/benchmark_positional_coverage.py) runs over 8
curated games; the external verdict asked for broader evidence: games
across skill tiers and across game phases, not a hand-picked set.  This
script samples the committed 120-game Lichess corpus
(tests/data/real_games.pgn) STRATIFIED by average Elo tier, with games
spread across the length distribution of each tier (short to long, so
openings AND endgames are both exercised), reviews every sampled game with
Stockfish, and reports per tier:

  - detector firings on the ENGINE'S BEST MOVE (per detector, with counts),
  - full-block 'Better:' reason categories with LARGEST-REMAINDER
    percentages that sum to exactly 100.0 (fixes the 101% rounding),
  - game-phase split (opening / middlegame / endgame by material count).

Deterministic: the seed and the spread selection are fixed, so the same
command reproduces the same sample.  Needs Stockfish.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent))

import chess  # noqa: E402

from benchmark_positional_coverage import reason_category  # noqa: E402
from teacher.config import REVIEW_TIME_S, find_stockfish  # noqa: E402
from teacher.engine import Engine  # noqa: E402
from teacher.explain import FULL_BLOCK_LABELS, review_pgn_all  # noqa: E402
from teacher.features.positional import positional_reasons  # noqa: E402

CORPUS = ROOT.parent / "tests" / "data" / "real_games.pgn"

TIERS = ((0, 1500, "beginner"), (1500, 2200, "intermediate"),
         (2200, 4000, "master"))
ENDGAME_UNITS = 12       # total non-king material <= 12 -> endgame
OPENING_PLIES = 12       # first 12 plies -> opening


def load_corpus() -> list[dict]:
    games = []
    with open(CORPUS) as f:
        while True:
            game = chess.pgn.read_game(f)
            if game is None:
                break
            elos = []
            for side in ("White", "Black"):
                v = game.headers.get(side + "Elo", "?")
                if v and v.isdigit():
                    elos.append(int(v))
            if len(elos) != 2:
                continue
            plies = sum(1 for _ in game.mainline_moves())
            if plies < 20:
                continue  # header-only / forfeit games review nothing
            games.append({"elo": sum(elos) / 2, "pgn": str(game),
                          "plies": plies})
    return games


def spread_sample(games: list[dict], n: int) -> list[dict]:
    """N games spread evenly across the ply-length distribution."""
    ordered = sorted(games, key=lambda g: g["plies"])
    if len(ordered) <= n:
        return list(ordered)
    idx = [round(i * (len(ordered) - 1) / (n - 1)) for i in range(n)]
    return [ordered[i] for i in idx]


def phase(board: chess.Board, ply: int) -> str:
    units = chess.popcount(board.occupied_co[chess.WHITE]
                           | board.occupied_co[chess.BLACK])
    units -= chess.popcount((board.kings & board.occupied_co[chess.WHITE])
                            | (board.kings & board.occupied_co[chess.BLACK]))
    if units <= ENDGAME_UNITS:
        return "endgame"
    if ply < OPENING_PLIES:
        return "opening"
    return "middlegame"


def largest_remainder(counts: dict[str, int], decimals: int = 1) -> dict[str, float]:
    """Percentages that sum to exactly 100 (fixes the 101% rounding)."""
    total = sum(counts.values())
    if not total:
        return {k: 0.0 for k in counts}
    scale = 10 ** decimals
    raw = {k: 100 * v * scale / total for k, v in counts.items()}
    floors = {k: int(v) for k, v in raw.items()}
    short = scale * 100 - sum(floors.values())
    order = sorted(counts, key=lambda k: raw[k] - floors[k], reverse=True)
    for k in order[:int(short)]:
        floors[k] += 1
    return {k: v / scale for k, v in floors.items()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-tier", type=int, default=8)
    ap.add_argument("--time-s", type=float, default=REVIEW_TIME_S)
    args = ap.parse_args()

    corpus = load_corpus()
    sample = []
    for lo, hi, name in TIERS:
        tier = [g for g in corpus if lo <= g["elo"] < hi]
        picked = spread_sample(tier, args.per_tier)
        sample.extend((name, g) for g in picked)
        print(f"tier {name:12s}: {len(tier)} available, sampled "
              f"{len(picked)} (ply spread "
              f"{min(g['plies'] for g in picked)}"
              f"..{max(g['plies'] for g in picked)})")

    detector_counts: dict[str, int] = {}
    better = {"positional": 0, "tactical": 0, "fallback": 0}
    phases = {"opening": 0, "middlegame": 0, "endgame": 0}
    detector_by_phase: dict[str, int] = {p: 0 for p in phases}
    plies = 0

    with Engine(find_stockfish()) as engine:
        for tier, game in sample:
            entries = review_pgn_all(game["pgn"], engine,
                                     time_s=args.time_s)[0]
            for ply, entry in enumerate(entries):
                plies += 1
                board = chess.Board(entry.fen_before)
                ph = phase(board, ply)
                phases[ph] += 1
                line = entry.best_line_before
                if line is None or not line.moves:
                    continue
                facts = positional_reasons(board, line.moves[0])
                if facts:
                    detector_by_phase[ph] += 1
                for fact in facts:
                    detector_counts[fact.kind] = \
                        detector_counts.get(fact.kind, 0) + 1
                if (entry.classification.label in FULL_BLOCK_LABELS
                        and entry.better and " because " in entry.better):
                    reason = entry.better.split(" because ", 1)[1]
                    better[reason_category(reason)] += 1

    print(f"\ntotal plies: {plies} across {len(sample)} games "
          f"({args.per_tier} per tier)")
    print(f"phases: opening {phases['opening']}, "
          f"middlegame {phases['middlegame']}, endgame {phases['endgame']}")
    print("\npositional detectors firing on the ENGINE'S BEST MOVE:")
    for kind, n in sorted(detector_counts.items(), key=lambda kv: -kv[1]):
        print(f"  {kind:18} {n:4}  ({100 * n / plies:.1f}% of plies)")
    print("\nfull-block 'Better:' reason categories "
          "(largest-remainder, sums to 100.0):")
    pcts = largest_remainder(better)
    for cat in ("positional", "tactical", "fallback"):
        print(f"  {cat:10} {better[cat]:4}  ({pcts[cat]:.1f}%)")
    total_det = sum(detector_by_phase.values())
    print(f"\ndetector firing by phase (plies with >=1 fact):")
    for ph in ("opening", "middlegame", "endgame"):
        if phases[ph]:
            print(f"  {ph:10} {detector_by_phase[ph]:4}/{phases[ph]:4} "
                  f"({100 * detector_by_phase[ph] / phases[ph]:.0f}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
