"""Eval-instability guard: borderline labels get a deeper re-check.

A shallow 0.4 s review search can land on either side of a label boundary
(the win%-point cutoffs in teacher.config.WIN_PCT_THRESHOLDS).  When a move
is labelled mistake or blunder and its loss sits within GUARD_RADIUS of such
a boundary, the position is re-analysed at DEEP_TIME_S and the deeper
classification is used; if the deep search agrees with the shallow one, the
shallow label is kept (they are the same label).

Threshold VALUES are never changed here -- the guard only re-checks
borderline labels with more compute.  Positions far from any boundary never
escalate, so the cost stays bounded.
"""
from __future__ import annotations

import chess

from .cache import AnalysisCache
from .classify import MoveClassification, classify_move
from .config import DEEP_TIME_S, WIN_PCT_THRESHOLDS

# the labels whose boundary placement is unstable at shallow depth
GUARD_LABELS = ("mistake", "blunder")
# boundaries between labels: inaccuracy->mistake and mistake->blunder
# (read from config so a future threshold change follows automatically;
# no value is changed here)
BOUNDARIES = (WIN_PCT_THRESHOLDS["inaccuracy"], WIN_PCT_THRESHOLDS["mistake"])
# Radius 10 was chosen when the boundaries sat 10 win%-points apart at
# 20/30; at the Lichess-aligned boundaries (10/15, 5 points apart) a
# radius of 10 would cover the whole ladder and re-check everything.
GUARD_RADIUS = 2.0  # win%-points around a boundary that trigger a re-check


def near_boundary(loss: float) -> bool:
    """True when `loss` sits within GUARD_RADIUS of any guarded boundary."""
    return any(abs(loss - boundary) < GUARD_RADIUS for boundary in BOUNDARIES)


def _cached_deep(engine, cache: AnalysisCache, board: chess.Board):
    """engine.analyse at DEEP_TIME_S, consulting the shared cache first."""
    key = AnalysisCache.key_for(board.fen(), time_s=DEEP_TIME_S, multipv=1,
                                engine=engine.identity())
    cached = cache.get(key)
    if cached is not None:
        return cached
    analysis = engine.analyse(board, time_s=DEEP_TIME_S, multipv=1)
    cache.put(key, analysis)
    return analysis


def escalate_if_needed(
    board_before: chess.Board,
    board_after: chess.Board,
    played: chess.Move,
    color: chess.Color,
    engine,
    cache: AnalysisCache,
    shallow: MoveClassification,
) -> tuple[MoveClassification, object, object, bool]:
    """Re-check a borderline mistake/blunder label at DEEP_TIME_S.

    Returns (classification, deep_before, deep_after, escalated).  The deep
    analyses are returned too, so the caller can quote deep numbers
    consistently instead of mixing a deep label with shallow lines.
    escalated=False means the shallow label was far enough from every
    boundary to stand as-is.  The deeper search is the authority: its label
    is returned whether it is softer or harsher; agreement means the shallow
    label stands unchanged.
    """
    if shallow.label not in GUARD_LABELS or not near_boundary(shallow.loss):
        return shallow, None, None, False
    deep_before = _cached_deep(engine, cache, board_before)
    deep_after = _cached_deep(engine, cache, board_after)
    deep = classify_move(played, deep_before.lines[0], deep_after.lines[0],
                         color, board_after=board_after)
    return deep, deep_before, deep_after, True
