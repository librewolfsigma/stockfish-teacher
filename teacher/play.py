"""Opponent mode: play against a strength-limited Stockfish or a Maia lc0
network, with per-move comments from the full-strength Stockfish engine.

- "stockfish": separate Engine instance with UCI_LimitStrength + UCI_Elo.
- "maia": separate lc0 process with maia weights, playing via `go nodes 1`
  (the Maia project's documented usage) — the move a human at that rating
  would make; no strength capping needed.
- Comments (win% labels + one verified fact) are ALWAYS computed by a
  separate full-strength Stockfish instance, never by the opponent process.
"""
from __future__ import annotations

import sys
from collections.abc import Callable
from contextlib import ExitStack

import chess
import chess.pgn

from .config import PLAY_TIME_S, REVIEW_TIME_S
from .cache import AnalysisCache
from .engine import Engine
from .explain import analyse_cached, classify_move
from .features import DANGER_KINDS, collect_facts, is_danger_for, sort_facts
from .maia import DEFAULT_MAIA_ELO, MaiaEngine
from .templates import render_fact

DEFAULT_ELO = 1500
EventCallback = Callable[[str, dict], None]


def make_opponent(
    kind: str = "stockfish",
    elo: int = DEFAULT_ELO,
    path: str | None = None,
    maia_weights: str | None = None,
) -> Engine | MaiaEngine:
    """Build an unstarted opponent engine ('stockfish' or 'maia')."""
    if kind == "stockfish":
        return Engine(path, limit_strength=True, elo=elo)
    if kind == "maia":
        return MaiaEngine(elo=elo, lc0_path=path, weights_path=maia_weights)
    raise ValueError(f"unknown opponent kind: {kind!r} (use 'stockfish' or 'maia')")


def comment_on_move(
    board: chess.Board,
    move: chess.Move,
    color: chess.Color,
    engine: Engine,
    cache: AnalysisCache | None = None,
    time_s: float = REVIEW_TIME_S,
) -> str:
    """One line about a move, for the HUMAN watching: the quality label plus
    the most instructive verified fact (opponent's chances or the player's
    dangers), rendered from the player's perspective."""
    player = not color
    before = analyse_cached(engine, cache, board, time_s=time_s)
    san = board.san(move)
    best_line = before.lines[0]
    played_from = board.copy()
    played_from.push(move)
    after = analyse_cached(engine, cache, played_from, time_s=time_s)
    classification = classify_move(move, best_line, after.lines[0], color,
                                   board_after=played_from)
    facts = collect_facts(played_from)
    relevant = [
        f for f in facts
        if (f.side == color)  # opponent's chances (hanging opponent pieces, their forks...)
        or is_danger_for(f, player)  # the player's dangers, per-kind side rules
    ]
    ordered = sort_facts(relevant)
    parts = [f"{san} ({classification.label})"]
    if ordered:
        parts.append(render_fact(ordered[0], player))
    if classification.walked_into_mate and after.lines[0].mate is not None:
        parts.append(f"You get mated in {abs(after.lines[0].mate)}.")
    return " ".join(parts)


def play_game(
    player_color: chess.Color = chess.WHITE,
    player_move: Callable[[chess.Board], chess.Move | None] | None = None,
    max_plies: int = 300,
    opponent: str = "stockfish",
    elo: int = DEFAULT_ELO,
    path: str | None = None,
    maia_weights: str | None = None,
    comment: bool = True,
    on_event: EventCallback | None = None,
) -> chess.pgn.Game:
    """Play one game. `player_move(board)` returns the human's legal move
    (or None to resign).  Events go to `on_event(kind, info)` when given."""
    if player_move is None:
        player_move = _interactive_move
    opponent_name = (
        f"Maia-{elo} (lc0)" if opponent == "maia" else f"Stockfish (Elo {elo})"
    )
    with ExitStack() as stack:
        opp = stack.enter_context(make_opponent(opponent, elo, path, maia_weights))
        # the commentary engine is a second Stockfish process: only pay
        # for it when comments were asked for (comment=False, e.g. bulk
        # self-play, must not spawn it at all)
        commenter = (stack.enter_context(Engine()) if comment else None)
        cache = AnalysisCache()
        board = chess.Board()
        game = chess.pgn.Game()
        game.headers["White"] = "Player" if player_color == chess.WHITE else opponent_name
        game.headers["Black"] = opponent_name if player_color == chess.WHITE else "Player"
        node: chess.pgn.GameNode = game
        resignation: str | None = None
        while not board.is_game_over() and board.ply() < max_plies:
            if board.turn == player_color:
                move = player_move(board)
                if move is None:
                    if on_event:
                        on_event("resign", {"board": board.copy()})
                    # a resignation is a loss for the player: record it in
                    # the PGN instead of leaving the Result header as "*"
                    resignation = "0-1" if player_color == chess.WHITE else "1-0"
                    break  # player resigned
                san = board.san(move)
                node = node.add_variation(move)
                board.push(move)
                if on_event:
                    on_event("player_move", {"board": board.copy(), "san": san})
            else:
                if isinstance(opp, MaiaEngine):
                    move = opp.best_move(board)
                else:
                    move = opp.best_move(board, time_s=PLAY_TIME_S)
                if move is None:
                    break
                san = board.san(move)
                comment_text = (
                    comment_on_move(board, move, board.turn, commenter, cache)
                    if comment else None
                )
                node = node.add_variation(move)
                board.push(move)
                if on_event:
                    on_event("opponent_move", {
                        "board": board.copy(), "san": san, "comment": comment_text,
                        "opponent": opponent_name,
                    })
        game.headers["Result"] = resignation or board.result(claim_draw=False)
        if on_event:
            on_event("game_over", {"board": board.copy(), "result": game.headers["Result"]})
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


def play_interactive(
    opponent: str = "stockfish",
    elo: int = DEFAULT_ELO,
    player_color: chess.Color = chess.WHITE,
    path: str | None = None,
    maia_weights: str | None = None,
    comment: bool = True,
    stats_path: str | None = None,
) -> None:
    """Human vs the chosen opponent in the terminal, PGN printed at the end."""
    opponent_label = f"Maia-{elo} (lc0, nodes 1)" if opponent == "maia" else f"Stockfish at Elo {elo}"
    print(f"Playing as {'White' if player_color else 'Black'} against {opponent_label}. "
          "Enter moves in SAN (e.g. e4) or UCI.")

    def show(kind: str, info: dict) -> None:
        if kind in {"player_move", "opponent_move"}:
            print(info["board"].unicode(borders=True, empty_square="·"))
            if kind == "opponent_move" and info.get("comment"):
                print(f"{info['opponent']}: {info['comment']}")
        elif kind == "game_over":
            print(f"Game over: {info['result']}")

    game = play_game(
        player_color=player_color, opponent=opponent, elo=elo, path=path,
        maia_weights=maia_weights, comment=comment, on_event=show,
    )
    print(game)
    sys.stdout.flush()
    if stats_path is not None:
        from .playstats import load_stats, record_result, save_stats, stats_text
        stats = record_result(
            load_stats(stats_path), game.headers["Result"], player_color,
            {"maia": "Maia"}.get(opponent, "Stockfish"), elo)
        save_stats(stats, stats_path)
        print(f"recorded {game.headers['Result']} in {stats_path}")
        print(stats_text(stats))
