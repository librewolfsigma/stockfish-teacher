"""Bestmove one-shot command tests (engine-backed)."""
from __future__ import annotations

import chess
from conftest import make_engine

SCHOLAR_MATE_FEN = ("r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/"
                    "RNB1K1NR w KQkq - 4 4")  # 4.Qxf7# is mate in one


def test_bestmove_finds_the_mate() -> None:
    from teacher.bestmove import bestmove_text
    from teacher.engine import Engine
    with make_engine() as engine:
        text = bestmove_text(engine, SCHOLAR_MATE_FEN, depth=10)
    assert "White to move" in text
    assert "best Qxf7#" in text
    assert "mate +1" in text


def test_bestmove_quiet_position_has_an_eval() -> None:
    from teacher.bestmove import bestmove_text
    from teacher.engine import Engine
    start = chess.STARTING_FEN
    with make_engine() as engine:
        text = bestmove_text(engine, start, depth=8)
    assert "White to move: best" in text
    assert "eval " in text  # a signed cp score
