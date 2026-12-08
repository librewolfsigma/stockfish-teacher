"""Move-quality labels from win-percentage swings.

The win% formula is the Lichess accuracy formula:
    win% = 50 + 50 * (2 / (1 + exp(-0.00368208 * cp)) - 1)
(https://lichess.org/page/accuracy).  We compare the win% the mover had on
the engine's best line BEFORE the move with the win% that remains AFTER the
played move; the drop decides the label.  Mate scores are handled explicitly:
a forced mate is 100% for the mating side and 0% for the mated side.

Thresholds (teacher/config.py) were aligned with Lichess's published
judgement cutoffs -- lichess-org/lila modules/tree/src/main/Advice.scala:
    winningChanceJudgements = List(
        .3 -> Advice.Judgement.Blunder,
        .2 -> Advice.Judgement.Mistake,
        .1 -> Advice.Judgement.Inaccuracy)
on the [-1, 1] winning-chances scale; win% = (1 + chances) / 2, so those
are 5 / 10 / 15 win%-points on this file's 0-100 scale:
inaccuracy >= 5, mistake >= 10, blunder >= 15.  The two tiers below the
published inaccuracy line ("best", "good") are this project's teaching
vocabulary; the "best" boundary at 3 win% is the one remaining arbitrary
value and is documented as such in config.py.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import chess

from .config import WIN_PCT_THRESHOLDS
from .types import LineEval


def cp_to_win_percent(cp: float) -> float:
    """Centipawns (from one side's POV) -> win probability in percent."""
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def line_win_percent(line: LineEval, color: chess.Color) -> float:
    """Win% of `color` along this engine line (cp/mate/wdl stored White-POV).

    The engine's own WDL estimate wins when present: it knows the
    practical draw rate in fortress and opposite-colored-bishop endings
    where the cp sigmoid overstates winning chances.  Falls back to the
    Lichess sigmoid on cp (and to exact 100/0 on mate) for lines without
    wdl (old cache entries, engines without UCI_ShowWDL)."""
    if line.wdl is not None:
        wins, draws, losses = line.wdl
        total = wins + draws + losses
        white_pct = (wins + draws / 2) / (total / 100) if total else 50.0
        return white_pct if color == chess.WHITE else 100.0 - white_pct
    if line.mate is not None:
        mover_mates = (line.mate > 0) == (color == chess.WHITE)
        return 100.0 if mover_mates else 0.0
    if line.cp is None:
        return 50.0
    cp = line.cp if color == chess.WHITE else -line.cp
    return cp_to_win_percent(cp)


@dataclass
class MoveClassification:
    """The label plus the numbers behind it, for templates to quote."""

    label: str  # best | good | inaccuracy | mistake | blunder
    win_pct_before: float
    win_pct_after: float
    loss: float
    missed_mate: bool = False     # mover had a forced mate and let it slip
    walked_into_mate: bool = False  # after the move the opponent mates


def classify_move(
    played: chess.Move,
    best_line_before: LineEval,
    best_line_after: LineEval,
    color: chess.Color,
    board_after: chess.Board | None = None,
) -> MoveClassification:
    """Label `played` from the win% drop it causes for `color`."""
    before = line_win_percent(best_line_before, color)
    # the played move may itself have delivered mate — the terminal
    # after-position has no line left, which must not read as "mate missed"
    # or as a 50% neutral eval (a mated board carries no score)
    delivered_mate = board_after is not None and board_after.is_checkmate()
    if delivered_mate:
        after = 100.0
    else:
        after = line_win_percent(best_line_after, color)
    loss = max(0.0, before - after)

    mover_is_white = color == chess.WHITE
    had_mate = best_line_before.mate is not None and (
        (best_line_before.mate > 0) == mover_is_white
    )
    still_mates = best_line_after.mate is not None and (
        (best_line_after.mate > 0) == mover_is_white
    )
    gets_mated = best_line_after.mate is not None and (
        (best_line_after.mate > 0) != mover_is_white
    )

    engine_best = best_line_before.moves[0] if best_line_before.moves else None
    t = WIN_PCT_THRESHOLDS
    if engine_best is not None and played == engine_best:
        label = "best"
    elif loss < t["best"]:
        label = "best"  # within noise of the best line (e.g. a transposition)
    elif loss < t["good"]:
        label = "good"
    elif loss < t["inaccuracy"]:
        label = "inaccuracy"
    elif loss < t["mistake"]:
        label = "mistake"
    else:
        label = "blunder"

    # WDL saturation guard (v0.4.0): in positions the engine rates as
    # effectively decided, a mate fact can hide inside a 0.1% numeric
    # drop.  When the mover ALLOWED a forced mate (or let their own
    # slip) and the numbers alone would call the move best/good, the
    # verified mate fact floors the label into the block band — unless
    # the mover was ALREADY being mated before the move, where "best"
    # really was the best of forced losers.  A real numeric blunder
    # keeps its bigger label either way.
    already_being_mated = best_line_before.mate is not None and (
        (best_line_before.mate > 0) != mover_is_white
    )
    missed = had_mate and not (still_mates or delivered_mate)
    if gets_mated and not already_being_mated and label in ("best", "good"):
        label = "inaccuracy" if loss < t["inaccuracy"] else label
    if missed and label in ("best", "good"):
        label = "inaccuracy" if loss < t["inaccuracy"] else label

    return MoveClassification(
        label=label,
        win_pct_before=round(before, 1),
        win_pct_after=round(after, 1),
        loss=round(loss, 1),
        missed_mate=missed,
        walked_into_mate=gets_mated,
    )
