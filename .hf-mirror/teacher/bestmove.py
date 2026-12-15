"""One-shot question: the engine's best move for a single FEN.

The cheap "check one position" command: no PGN, no review, no files.
Prints the move, the eval from White's point of view (standard UCI
convention, cp as pawns, mate as mate N) and the reached depth.
"""
from __future__ import annotations

import chess

from .engine import Engine

DEFAULT_DEPTH = 14


def bestmove_text(engine: Engine, fen: str, depth: int = DEFAULT_DEPTH) -> str:
    board = chess.Board(fen)
    if board.is_game_over():
        outcome = ("checkmate" if board.is_checkmate()
                   else "stalemate" if board.is_stalemate()
                   else "game over")
        side = "White" if board.turn == chess.WHITE else "Black"
        return f"{side} to move: the game is over ({outcome}), no best move"
    analysis = engine.analyse(board, depth=depth)
    if not analysis.lines or not analysis.lines[0].moves:
        # a terminal or engine-degenerate position: say so instead of
        # raising IndexError on an empty PV
        side = "White" if board.turn == chess.WHITE else "Black"
        return f"{side} to move: the engine returned no line"
    line = analysis.lines[0]
    best_san = board.san(line.moves[0])
    if line.mate is not None:
        eval_text = f"mate {line.mate:+d}"
    else:
        eval_text = f"{line.cp / 100:+.2f}"
    side = "White" if board.turn == chess.WHITE else "Black"
    return (f"{side} to move: best {best_san} "
            f"(eval {eval_text} from White's view, depth {line.depth})")
