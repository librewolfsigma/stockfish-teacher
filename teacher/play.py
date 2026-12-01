"""Opponent mode: play against a SEPARATE, strength-limited engine instance.

The opponent engine is configured with UCI_LimitStrength=true and UCI_Elo
within the range the engine itself reports.  Per the project rules this
instance is never used for analysis — teacher.engine.Engine refuses analyse()
calls on it.
"""
from __future__ import annotations

import sys
from collections.abc import Callable

import chess
import chess.pgn

from config import PLAY_TIME_S
from .engine import Engine

DEFAULT_ELO = 1500


def play_game(
    elo: int = DEFAULT_ELO,
    player_color: chess.Color = chess.WHITE,
    player_move: Callable[[chess.Board], chess.Move | None] | None = None,
    path: str | None = None,
    max_plies: int = 300,
) -> chess.pgn.Game:
    """Play one game. `player_move(board)` returns the human's legal move
    (or None to resign).  Without a callback, moves are read from stdin."""
    if player_move is None:
        player_move = _interactive_move
    with Engine(path, limit_strength=True, elo=elo) as opponent:
        board = chess.Board()
        game = chess.pgn.Game()
        game.headers["White"] = "Player" if player_color == chess.WHITE else f"Stockfish (Elo {elo})"
        game.headers["Black"] = f"Stockfish (Elo {elo})" if player_color == chess.WHITE else "Player"
        node: chess.pgn.GameNode = game
        while not board.is_game_over() and board.ply() < max_plies:
            if board.turn == player_color:
                move = player_move(board)
                if move is None:
                    break  # player resigned
            else:
                move = opponent.best_move(board, time_s=PLAY_TIME_S)
                if move is None:
                    break  # engine gave up (should not happen)
            node = node.add_variation(move)
            board.push(move)
        game.headers["Result"] = board.result(claim_draw=False)
        return game


def _interactive_move(board: chess.Board) -> chess.Move | None:
    """Read a move from stdin (SAN or UCI); None on quit/resign."""
    while True:
        raw = input("your move (SAN, UCI, or 'quit'): ").strip()
        if raw.lower() in {"quit", "resign"}:
            return None
        try:
            return board.parse_san(raw)
        except ValueError:
            pass
        try:
            move = chess.Move.from_uci(raw)
            if move in board.legal_moves:
                return move
        except chess.InvalidMoveError:
            pass
        print("illegal move, try again")


def print_board(board: chess.Board) -> None:
    """ASCII board with coordinates, for the interactive loop."""
    print(board.unicode(borders=True, empty_square="·"))


def play_interactive(elo: int = DEFAULT_ELO, player_color: chess.Color = chess.WHITE,
                     path: str | None = None) -> None:
    """Human vs weakened Stockfish in the terminal, PGN printed at the end."""
    print(f"Playing as {'White' if player_color else 'Black'} against "
          f"Stockfish at Elo {elo}. Enter moves in SAN (e.g. e4) or UCI.")
    game = play_game(elo=elo, player_color=player_color, path=path)
    print(game)
    sys.stdout.flush()
