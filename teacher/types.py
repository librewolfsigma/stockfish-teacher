"""Shared data structures and a replay helper for verifying claims.

Every explanation in this project is built from Facts.  A Fact carries an
"evidence" move sequence: replaying those moves from the fact's position
re-proves the claim, so nothing is ever printed that the code cannot
demonstrate on a real board.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import chess


@dataclass
class LineEval:
    """One engine line (principal variation) with its evaluation.

    cp / mate are stored from WHITE's point of view so that cached values
    and comparisons never depend on which side was to move during analysis.
    mate > 0 means White delivers mate in that many plies-to-mate.
    """

    moves: list[chess.Move]
    cp: int | None
    mate: int | None
    depth: int


@dataclass
class Analysis:
    """All engine lines for one position, best line first."""

    fen: str
    lines: list[LineEval] = field(default_factory=list)

    def best(self) -> LineEval | None:
        return self.lines[0] if self.lines else None


@dataclass
class Fact:
    """A single verified claim about a position.

    kind      : machine-readable type, e.g. "hanging", "fork", "mate_threat"
    side      : the color the fact is ABOUT (who owns the pieces at risk)
    squares   : board squares involved
    pieces    : piece symbols involved (FEN-style letters, e.g. "Q")
    evidence  : move sequence that proves the fact when replayed from the
                position it was detected in (empty for static position facts,
                which are verified by re-running the detector on the FEN)
    data      : template slots and raw numbers for explain.py
    """

    kind: str
    side: chess.Color
    squares: list[chess.Square] = field(default_factory=list)
    pieces: list[str] = field(default_factory=list)
    evidence: list[chess.Move] = field(default_factory=list)
    data: dict = field(default_factory=dict)


def replay(fen: str, moves: list[chess.Move]) -> chess.Board:
    """Replay `moves` from `fen` and return the resulting board.

    Null moves (used to probe "what if I pass?") are allowed.  Every real
    move must be legal; a ValueError is raised otherwise, so any Fact whose
    evidence cannot be replayed fails loudly instead of being printed.
    """
    board = chess.Board(fen)
    for move in moves:
        if move == chess.Move.null():
            board.push(move)
            continue
        if move not in board.legal_moves:
            raise ValueError(f"evidence contains illegal move {move.uci()} in position {board.fen()}")
        board.push(move)
    return board
