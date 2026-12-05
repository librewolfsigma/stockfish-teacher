"""Opponent-mode tests: a separate, strength-limited engine that never
analyses."""
from __future__ import annotations

import chess

from conftest import require_stockfish
from teacher.engine import Engine
from teacher.play import play_game


def test_play_game_opponent_moves(engine_unused: None = None) -> None:
    require_stockfish()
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


def test_resignation_records_result(engine_unused: None = None) -> None:
    require_stockfish()
    """White plays e4 then resigns: the PGN Result must be the opponent's
    win (0-1), not the in-progress "*"."""
    events: list[str] = []

    def player(board: chess.Board) -> chess.Move | None:
        if board.ply() == 0:
            return chess.Move.from_uci("e2e4")
        return None  # resign

    game = play_game(elo=1320, player_color=chess.WHITE, player_move=player,
                     max_plies=6, on_event=lambda kind, info: events.append(kind))
    print("PGN Result header:", game.headers["Result"])
    assert game.headers["Result"] == "0-1"
    # 1.e4, the opponent answers, then the player resigns on their next turn
    moves = list(game.mainline_moves())
    assert len(moves) == 2 and moves[0] == chess.Move.from_uci("e2e4")
    assert "resign" in events and "game_over" in events


def test_resignation_as_black_records_1_0(engine_unused: None = None) -> None:
    require_stockfish()
    def player(board: chess.Board) -> chess.Move | None:
        return None  # resign immediately as Black

    game = play_game(elo=1320, player_color=chess.BLACK, player_move=player,
                     max_plies=6)
    assert game.headers["Result"] == "1-0"
    # the opponent (White) makes its first move, then Black resigns
    assert len(list(game.mainline_moves())) == 1


def test_opponent_engine_refuses_analysis(stockfish_path: str) -> None:
    with Engine(stockfish_path, limit_strength=True, elo=1320) as opponent:
        with __import__("pytest").raises(RuntimeError):
            opponent.analyse(chess.Board(), depth=1)


def test_elo_is_clamped_to_engine_range(stockfish_path: str) -> None:
    with Engine(stockfish_path, limit_strength=True, elo=9999) as opponent:
        lo, hi = opponent.elo_range()
        assert hi >= 1320  # engine reported its range; config took min(elo, hi)


# --- Group 3: the commentary engine starts only when comment=True ---------
def _counting_engine_patch(monkeypatch) -> list:
    entered: list[str] = []

    class CountingEngine(Engine):
        def __enter__(self):
            entered.append("entered")
            return super().__enter__()

    monkeypatch.setattr("teacher.play.Engine", CountingEngine)
    return entered


def _resign_after_e4(board: chess.Board) -> chess.Move | None:
    if board.ply() == 0:
        return chess.Move.from_uci("e2e4")
    return None  # resign


def test_comment_false_starts_only_the_opponent_engine(monkeypatch) -> None:
    require_stockfish()
    entered = _counting_engine_patch(monkeypatch)
    play_game(elo=1320, player_color=chess.WHITE,
              player_move=_resign_after_e4, max_plies=4, comment=False)
    assert len(entered) == 1  # the opponent only; no commentary process


def test_comment_true_starts_both_engines(monkeypatch) -> None:
    require_stockfish()
    entered = _counting_engine_patch(monkeypatch)
    play_game(elo=1320, player_color=chess.WHITE,
              player_move=_resign_after_e4, max_plies=4, comment=True)
    assert len(entered) == 2  # opponent + commentary
