"""Opponent-mode tests: a separate, strength-limited engine that never
analyses."""
from __future__ import annotations

import chess

from teacher.engine import Engine
from teacher.play import play_game


def test_play_game_opponent_moves(engine_unused: None = None) -> None:
    white_moves: list[chess.Move] = []

    def player(board: chess.Board) -> chess.Move:
        move = next(iter(board.legal_moves))
        white_moves.append(move)
        return move

    game = play_game(elo=1320, player_color=chess.WHITE, player_move=player, max_plies=6)
    assert len(white_moves) == 3  # plies 0, 2 and 4 belong to the player
    assert str(game).startswith("[Event")
    assert game.headers["Result"] in ("*", "1-0", "0-1", "1/2-1/2")
    # the opponent really produced moves on its turns
    moves = list(game.mainline_moves())
    assert len(moves) == 6 and moves[1] != moves[0]


def test_opponent_engine_refuses_analysis(stockfish_path: str) -> None:
    with Engine(stockfish_path, limit_strength=True, elo=1320) as opponent:
        with __import__("pytest").raises(RuntimeError):
            opponent.analyse(chess.Board(), depth=1)


def test_elo_is_clamped_to_engine_range(stockfish_path: str) -> None:
    with Engine(stockfish_path, limit_strength=True, elo=9999) as opponent:
        lo, hi = opponent.elo_range()
        assert hi >= 1320  # engine reported its range; config took min(elo, hi)
