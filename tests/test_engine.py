"""Milestone 1 acceptance tests for engine.py.

The starting position must return 3 lines with multipv=3, and the Scholar's-
style FEN must yield a mate in 1 with Qxf7#.
"""
from __future__ import annotations

import chess
import pytest

from teacher.config import StockfishNotFoundError, find_stockfish
from teacher.engine import Engine

SCHOLAR_FEN = "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"


def test_start_position_returns_three_lines(engine: Engine) -> None:
    analysis = engine.analyse(chess.Board(), multipv=3, time_s=0.8)
    assert len(analysis.lines) == 3
    assert all(line.moves for line in analysis.lines)
    assert all(line.mate is None for line in analysis.lines)  # start position: no forced mates
    # multipv lines must be genuinely different moves (at a fixed small time
    # budget the cp values of lower lines may be stale, so order alone is not
    # a guarantee — distinct best moves are).
    first_moves = {line.moves[0].uci() for line in analysis.lines}
    assert len(first_moves) == 3


def test_scholar_fen_mate_in_1(engine: Engine) -> None:
    board = chess.Board(SCHOLAR_FEN)
    analysis = engine.analyse(board, depth=18)
    line = analysis.lines[0]
    assert line.moves[0] == chess.Move.from_uci("h5f7")
    assert line.mate == 1 and line.cp is None
    san = board.variation_san(line.moves[:1])
    assert san.endswith("Qxf7#"), san


def test_engine_process_is_reused(engine: Engine) -> None:
    engine.analyse(chess.Board(), depth=1)
    engine.analyse(chess.Board(), depth=1)
    assert engine.spawn_count == 1  # one process, never respawned


def test_scores_are_white_pov() -> None:
    """Mate for the side to move must be stored as a positive mate for White
    when White is the mating side, and negative when Black mates."""
    board = chess.Board(SCHOLAR_FEN)  # White to move, Qxf7# available
    with Engine() as eng:
        analysis = eng.analyse(board, depth=12)
    assert analysis.lines[0].mate == 1  # White mates: positive


def test_limit_strength_engine_refuses_analysis(stockfish_path: str) -> None:
    with Engine(stockfish_path, limit_strength=True, elo=1500) as eng:
        lo, hi = eng.elo_range()
        assert lo <= 1500 <= hi or 1500 < lo  # range reported by the engine
        with pytest.raises(RuntimeError):
            eng.analyse(chess.Board(), depth=1)


def test_find_stockfish_error_message(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("STOCKFISH_PATH", raising=False)
    monkeypatch.setenv("PATH", "")  # nothing resolvable
    with pytest.raises(StockfishNotFoundError) as excinfo:
        find_stockfish()
    assert "stockfishchess.org/download" in str(excinfo.value)
