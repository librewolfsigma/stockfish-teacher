"""Unit tests for win% conversion and move labels (no engine needed)."""
from __future__ import annotations

import chess

from teacher.classify import classify_move, cp_to_win_percent, line_win_percent
from teacher.types import LineEval


def line(cp: int | None = None, mate: int | None = None) -> LineEval:
    return LineEval(moves=[chess.Move.from_uci("e2e4")], cp=cp, mate=mate, depth=20)


def test_cp_to_win_percent_matches_lichess_formula() -> None:
    assert cp_to_win_percent(0) == 50.0
    assert 0.0 < cp_to_win_percent(-2000) < 5.0
    assert 95.0 < cp_to_win_percent(2000) < 100.0
    assert cp_to_win_percent(100) > cp_to_win_percent(50) > 50.0  # monotonic


def test_mate_lines_map_to_100_and_0() -> None:
    mate_for_white = line(mate=1)
    mate_for_black = line(mate=-3)
    assert line_win_percent(mate_for_white, chess.WHITE) == 100.0
    assert line_win_percent(mate_for_white, chess.BLACK) == 0.0
    assert line_win_percent(mate_for_black, chess.BLACK) == 100.0
    assert line_win_percent(mate_for_black, chess.WHITE) == 0.0


def classify(before: LineEval, after: LineEval, played_uci: str = "d2d4") -> str:
    played = chess.Move.from_uci(played_uci)
    return classify_move(played, before, after, chess.WHITE).label


def test_move_that_delivers_mate_is_not_missed_mate() -> None:
    """Regression: the move that plays the forced mate leaves a terminal
    after-position with no line, which must not read as "mate missed"."""
    board_after = chess.Board("6k1/5ppp/8/8/8/8/8/4R1K1 w - - 0 1")
    board_after.push_uci("e1e8")  # Re8#
    assert board_after.is_checkmate()
    result = classify_move(chess.Move.from_uci("e1e8"), line(mate=1), line(),
                           chess.WHITE, board_after=board_after)
    assert result.missed_mate is False
    assert result.walked_into_mate is False
    # the mated board carries no engine score; the numbers must not read
    # as a 100 -> 50 collapse for the mating side
    assert result.win_pct_before == 100.0 and result.win_pct_after == 100.0
    assert result.loss == 0.0
    # legacy callers without board_after keep the old (over-eager) flag
    legacy = classify_move(chess.Move.from_uci("e1e8"), line(mate=1), line(),
                           chess.WHITE)
    assert legacy.missed_mate is True


def test_hung_queen_is_a_blunder() -> None:
    """White is slightly better, then drops the queen: win% collapse > 30."""
    label = classify(line(cp=30), line(cp=-900))
    assert label == "blunder"


def test_engine_best_move_is_best() -> None:
    result = classify_move(chess.Move.from_uci("e2e4"), line(cp=20), line(cp=20), chess.WHITE)
    assert result.label == "best"


def test_threshold_bands() -> None:
    # Lichess-aligned bands (config.py quotes the source): inaccuracy >= 5,
    # mistake >= 10, blunder >= 15 win%-points; "good" is our tier below
    # the published inaccuracy line
    assert classify(line(cp=0), line(cp=-50)) == "good"         # ~4.6 win%
    assert classify(line(cp=0), line(cp=-100)) == "inaccuracy"  # ~9.1 win%
    assert classify(line(cp=0), line(cp=-150)) == "mistake"     # ~13.5 win%
    assert classify(line(cp=0), line(cp=-200)) == "blunder"     # ~17.6 win%


def test_near_transposition_counts_as_excellent() -> None:
    # W8 band split: the old "best" noise band (loss 1-3 win%) is
    # chess.com's Excellent; within 1 win% of the best line stays best
    assert classify(line(cp=0), line(cp=-20)) == "excellent"  # ~1.8 win%
    assert classify(line(cp=0), line(cp=-5)) == "best"        # ~0.5 win%


def test_missed_mate_is_flagged() -> None:
    # had a forced mate, now only a +1-pawn advantage: ~41 win% lost
    result = classify_move(chess.Move.from_uci("d2d4"), line(mate=2), line(cp=100), chess.WHITE)
    assert result.missed_mate is True
    assert result.label == "blunder"


def test_walked_into_mate_is_flagged() -> None:
    result = classify_move(chess.Move.from_uci("d2d4"), line(cp=30), line(mate=-1), chess.WHITE)
    assert result.walked_into_mate is True
    assert result.label == "blunder"


def test_win_pct_numbers_are_recorded() -> None:
    result = classify_move(chess.Move.from_uci("d2d4"), line(cp=30), line(cp=-900), chess.WHITE)
    assert result.win_pct_before > result.win_pct_after
    assert result.loss > 30
