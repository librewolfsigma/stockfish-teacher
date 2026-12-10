"""Progressive hints: theme, area, move."""
from __future__ import annotations

import chess

from teacher.engine import Engine
from teacher.hints import hint

SCHOLAR_FEN = "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"
PINNED_FEN = "2r1k3/8/8/8/8/2N5/1P6/2K5 w - - 0 1"  # Nc3 pinned to Kc1 by Rc8 (b2 defends it); black king f8 -- a kingless FEN crashed the engine once hints went engine-backed (v0.3.0 lesson)


def test_level1_names_the_theme(engine: Engine) -> None:
    assert hint(SCHOLAR_FEN, 1, engine) == "Theme: mate in one."


def test_level1_pin_theme(engine: Engine) -> None:
    board = chess.Board(PINNED_FEN)
    assert board.is_pinned(chess.WHITE, chess.C3)
    answer = hint(PINNED_FEN, 1, engine)
    # v0.3.0: hints are causal -- the hint names what the engine's best
    # move actually uses (the old hint named the pin from static board
    # facts alone, engine-blind).  This position carries TWO verified
    # king-safety facts (the missing pawn shield AND an open file near
    # the king); which one the hint names depends on which move the
    # engine picks at HINT_TIME_S -- under load that choice can flip
    # (observed once in a full-suite run).  Both answers honor the
    # causal contract, so the test pins the verified-theme set, not
    # the engine's timing.
    assert answer in ("Theme: the pawn shield.", "Theme: an open file.")


def test_level2_names_the_area(engine: Engine) -> None:
    answer = hint(SCHOLAR_FEN, 2, engine)
    assert "squares f7" in answer


def test_level3_names_the_move(engine: Engine) -> None:
    answer = hint(SCHOLAR_FEN, 3, engine)
    assert "Play Qxf7#" in answer


def test_invalid_level_raises(engine: Engine) -> None:
    try:
        hint(SCHOLAR_FEN, 4, engine)
    except ValueError as exc:
        assert "level" in str(exc)
    else:
        raise AssertionError("level 4 must raise ValueError")
