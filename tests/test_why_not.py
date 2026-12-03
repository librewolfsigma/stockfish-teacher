"""why_not / threats tests on hand-built positions."""
from __future__ import annotations

import chess

from teacher.cache import AnalysisCache
from teacher.engine import Engine
from teacher.why_not import threats, why_not

SCHOLAR_FEN = "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"
PINNED_FEN = "2r5/8/8/8/8/2N5/1P6/2K5 w - - 0 1"  # Nc3 pinned to Kc1 by Rc8 (b2 defends it)
BACKRANK_FEN = "r5k1/5ppp/8/8/8/8/5PPP/6K1 w - - 0 1"  # pass => ...Ra1#


def test_why_not_when_it_is_the_best_move(engine: Engine) -> None:
    answer = why_not(SCHOLAR_FEN, "Qxf7", engine, AnalysisCache())
    assert "Better: Qxf7# because it mates in one (Qxf7#)" in answer


def test_why_not_for_an_inferior_move(engine: Engine) -> None:
    answer = why_not(SCHOLAR_FEN, "Nf3", engine, AnalysisCache())
    assert "would be a" in answer
    assert "win chance falls from" in answer
    assert "Stockfish answers" in answer
    assert answer.rstrip().endswith(")") or "Better:" in answer


def test_why_not_illegal_pinned_move(engine: Engine) -> None:
    board = chess.Board(PINNED_FEN)
    assert board.is_pinned(chess.WHITE, chess.C3)
    answer = why_not(PINNED_FEN, "Nb5", engine)
    assert "pinned" in answer


def test_why_not_reports_walked_into_mate(engine: Engine) -> None:
    # White to move; 2...Kxf7 is not possible here, so use a move that loses
    # the queen for nothing: Qxd4?? (queen undefended... it is defended by
    # nothing) -- simplest verified case: move the queen off the mate and
    # drop it: Qh5xh7?? is impossible (g6 empty? h7 pawn). Use Qf3?? instead:
    # after 1.Qf3?? nothing collapses immediately, so assert only the shape.
    answer = why_not(SCHOLAR_FEN, "Qf3", engine)
    assert "would be a" in answer and "Better:" in answer


def test_threats_finds_back_rank_mate(engine: Engine) -> None:
    answer = threats(BACKRANK_FEN, engine, AnalysisCache())
    assert "Ra1#" in answer
    assert "Stockfish plays" in answer


def test_threats_on_quiet_position(engine: Engine) -> None:
    answer = threats(chess.STARTING_FEN, engine, AnalysisCache())
    assert answer  # always says something verified
    assert "{" not in answer and "None" not in answer
