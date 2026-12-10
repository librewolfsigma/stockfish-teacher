"""Lichess-compatible accuracy score.

Constants quoted verbatim from lila
(modules/analyse/src/main/AccuracyPercent.scala, read 2026-12-04):

    raw = 103.1668100711649 * Math.exp(-0.04354415386753951 * winDiff)
          + -3.166924740191411
    ... raw + 1 // uncertainty bonus (due to imperfect analysis)
    .atMost(100).atLeast(0)

winDiff is the mover's win%-point drop.  Our classify.py already computes
win_pct_before/after on the SAME win% scale (the Lichess sigmoid,
MULTIPLIER -0.00368208), so this score is directly comparable to the
accuracy lichess.org shows for a game -- with one documented difference:
lila pins mates to +/-1000 cp before the conversion while we score a
forced mate as exactly 100%/0%, which only moves the number for
mate-in-one lines.
"""
from __future__ import annotations

import math

from .explain import ReviewEntry
from .tone import tone_line

# AccuracyPercent.scala, verbatim constants
_ACC_A = 103.1668100711649
_ACC_B = -0.04354415386753951
_ACC_C = -3.166924740191411
_BONUS = 1.0  # "uncertainty bonus (due to imperfect analysis)"


def move_accuracy(win_pct_before: float, win_pct_after: float) -> float:
    """Accuracy of ONE move from its win% before/after (Lichess formula)."""
    win_diff = max(0.0, win_pct_before - win_pct_after)
    raw = _ACC_A * math.exp(_ACC_B * win_diff) + _ACC_C
    return min(100.0, max(0.0, raw + _BONUS))


def game_accuracy(entries: list[ReviewEntry]) -> float:
    """Mean move accuracy over one reviewed game."""
    if not entries:
        raise ValueError("no reviewed moves")
    scores = [move_accuracy(e.classification.win_pct_before,
                            e.classification.win_pct_after)
              for e in entries]
    return sum(scores) / len(scores)


def accuracy_report(games: list[list[ReviewEntry]]) -> str:
    """Per-game accuracy + overall mean, one line per game.

    A game with no reviewed moves (header-only PGN entry) carries no
    accuracy signal: it is labelled, never crashed on (audit item 16/31);
    with no scored games at all the report says so instead of dividing
    by zero."""
    scored = [game_accuracy(entries) for entries in games if entries]
    lines = [f"accuracy over {len(games)} game(s), "
             f"{sum(len(e) for e in games)} moves (Lichess formula):"]
    index = 0
    for i, entries in enumerate(games, start=1):
        if entries:
            lines.append(f"  game {i}: {scored[index]:.1f}%")
            index += 1
        else:
            lines.append(f"  game {i}: no reviewed moves (header-only game)")
    if scored:
        overall = sum(scored) / len(scored)
        lines.append(f"  overall: {overall:.1f}%")
        # W9.1: the band comes from THIS module's measured accuracy --
        # one number, one formula, no separate estimate
        lines.append(f"  {tone_line(overall)}")
    else:
        lines.append("  overall: no moves to score")
    return "\n".join(lines)
