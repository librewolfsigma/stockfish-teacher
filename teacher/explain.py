"""Turn engine data into explanations (grows across milestones 2-4).

review_pgn() walks a game's main line, analyses every position once (through
the cache: the position after move i is the position before move i+1), labels
each move with classify.py, and keeps the engine's best alternative so
milestone 4 can explain *why*.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field

import chess
import chess.pgn

from config import REVIEW_TIME_S
from .cache import AnalysisCache
from .classify import MoveClassification, classify_move
from .engine import Engine
from .types import Analysis, LineEval


def analyse_cached(
    engine: Engine,
    cache: AnalysisCache | None,
    board: chess.Board,
    *,
    time_s: float = REVIEW_TIME_S,
    depth: int | None = None,
    multipv: int = 1,
) -> Analysis:
    """engine.analyse, but first consulting the (FEN, limit, multipv) cache."""
    key = AnalysisCache.key_for(board.fen(), time_s=time_s, depth=depth, multipv=multipv)
    if cache is not None:
        cached = cache.get(key)
        if cached is not None:
            return cached
    analysis = engine.analyse(board, time_s=time_s, depth=depth, multipv=multipv)
    if cache is not None:
        cache.put(key, analysis)
    return analysis


@dataclass
class ReviewEntry:
    """Everything known about one played move (text rendering comes later)."""

    ply: int
    move_number: int
    is_black: bool
    san: str
    color: chess.Color
    fen_before: str
    fen_after: str
    best_line_before: LineEval | None  # engine's line in the position before
    best_line_after: LineEval | None   # engine's line after the played move
    classification: MoveClassification
    facts: list = field(default_factory=list)      # milestone 3/4
    refutation_san: str | None = None              # milestone 4

    def header(self) -> str:
        dots = "..." if self.is_black else "."
        return f"Move {self.move_number}{dots} {self.san} ({self.classification.label})"


def review_pgn(
    pgn_text: str,
    engine: Engine,
    cache: AnalysisCache | None = None,
    time_s: float = REVIEW_TIME_S,
) -> list[ReviewEntry]:
    """Label every move of the first game in `pgn_text`."""
    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None:
        raise ValueError("no game found in PGN text")
    board = game.board()
    cache = cache if cache is not None else AnalysisCache()
    entries: list[ReviewEntry] = []
    for ply, node in enumerate(game.mainline()):
        move = node.move
        fen_before = board.fen()
        before = analyse_cached(engine, cache, board, time_s=time_s)
        san = board.san(move)
        color = board.turn
        move_number = board.fullmove_number
        is_black = color == chess.BLACK
        board.push(move)
        after = analyse_cached(engine, cache, board, time_s=time_s)
        classification = classify_move(move, before.lines[0], after.lines[0], color)
        entries.append(
            ReviewEntry(
                ply=ply,
                move_number=move_number,
                is_black=is_black,
                san=san,
                color=color,
                fen_before=fen_before,
                fen_after=board.fen(),
                best_line_before=before.lines[0],
                best_line_after=after.lines[0],
                classification=classification,
            )
        )
    return entries


def format_report(entries: list[ReviewEntry]) -> str:
    """Plain text report: one header line per move (milestone 2 format)."""
    return "\n".join(entry.header() for entry in entries)
