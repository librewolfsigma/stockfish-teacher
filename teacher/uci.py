"""S48: the UCI protocol loop — chess GUIs (En Croissant, Arena, Cute
Chess, Banksia) point at `teacher uci` like at any engine.

Synchronous by design: a search runs to completion between commands.
`stop` is therefore honored at move boundaries (the next bestmove still
arrives); "infinite" searches are bounded by SEARCH_CEILING_S so a GUI
that sends `stop` never waits forever.  Unknown commands are ignored
(the UCI spec's robustness rule).  Clock budgets read the side to move's
clock — never the opponent's.
"""
from __future__ import annotations

import io
from typing import TextIO

import chess

from . import __version__
from .engine import Engine

# a synchronous loop must not sit in one search forever: GUIs send
# `stop` for infinite searches and expect a bestmove
SEARCH_CEILING_S = 5.0
# clock budgeting: assume ~20 more moves per side when `go` sends clocks
CLOCK_MOVES = 20


def _clock_budget(tokens: list[str], board: chess.Board) -> float:
    """go wtime/btime/winc/binc: our clock over CLOCK_MOVES + half our inc."""
    vals: dict[str, int] = {}
    for i, tok in enumerate(tokens):
        if tok in ("wtime", "btime", "winc", "binc") and i + 1 < len(tokens):
            try:
                vals[tok] = int(tokens[i + 1])
            except ValueError:
                pass
    ours_time = vals["btime"] if board.turn == chess.BLACK else vals.get("wtime")
    ours_inc = vals["binc"] if board.turn == chess.BLACK else vals.get("winc")
    budget = (ours_time or 0) / CLOCK_MOVES + (ours_inc or 0) / 2
    return max(0.05, budget / 1000)


def _go_args(tokens: list[str], board: chess.Board) -> dict:
    """Translate a `go` line into engine.best_move kwargs."""
    if "depth" in tokens:
        i = tokens.index("depth")
        if i + 1 < len(tokens):
            try:
                return {"depth": max(1, int(tokens[i + 1]))}
            except ValueError:
                pass
    if "movetime" in tokens:
        i = tokens.index("movetime")
        if i + 1 < len(tokens):
            try:
                return {"time_s": max(0.05, int(tokens[i + 1]) / 1000)}
            except ValueError:
                pass
    if any(t in tokens for t in ("wtime", "btime")):
        return {"time_s": _clock_budget(tokens, board)}
    # plain `go` and `go infinite`: the ceiling keeps a synchronous loop
    # responsive; `infinite` is answered within it rather than blocking
    return {"time_s": SEARCH_CEILING_S}


def _position(tokens: list[str], board: chess.Board) -> chess.Board:
    """position startpos|fen <fields> [moves ...] -> the resulting board."""
    if not tokens:
        return chess.Board()
    new: chess.Board
    if tokens[0] == "startpos":
        new = chess.Board()
        rest = tokens[1:]
    elif tokens[0] == "fen":
        try:
            end = tokens.index("moves", 1)
        except ValueError:
            end = len(tokens)
        try:
            new = chess.Board(" ".join(tokens[1:end]))
        except ValueError:
            return board  # a malformed FEN keeps the current position
        rest = tokens[end:]
    else:
        return board
    if "moves" in rest:
        moves = rest[rest.index("moves") + 1:]
        for san_uci in moves:
            try:
                new.push_uci(san_uci)
            except ValueError:
                break  # a GUI never sends illegal moves; tolerate junk
    return new


def run_uci(stdin: TextIO, stdout: TextIO, engine: Engine | None = None) -> int:
    """The full loop. Returns the process exit code (0 unless dead)."""
    own = engine is None
    eng = engine if engine is not None else Engine()
    if own:
        eng.__enter__()
    board = chess.Board()
    try:
        for raw in stdin:
            parts = raw.strip().split()
            if not parts:
                continue
            cmd, tokens = parts[0], parts[1:]
            if cmd == "uci":
                stdout.write(f"id name Stockfish Teacher {__version__}\n")
                stdout.write("id author librewolfsigma (UCI adapter)\n")
                stdout.write("uciok\n")
            elif cmd == "isready":
                stdout.write("readyok\n")
            elif cmd == "ucinewgame":
                board = chess.Board()
            elif cmd == "position":
                board = _position(tokens, board)
            elif cmd == "go":
                try:
                    move = eng.best_move(board, **_go_args(tokens, board))
                except (RuntimeError, ValueError):
                    move = None  # no engine / bad position: answer the null move
                stdout.write(f"bestmove {move.uci() if move else '0000'}\n")
            elif cmd == "quit":
                break
            # `stop`: honored at move boundaries (synchronous loop);
            # everything else: ignored per the UCI robustness rule
            stdout.flush()
    finally:
        if own:
            try:
                eng.__exit__(None, None, None)
            except Exception:
                pass
    return 0
