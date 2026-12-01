"""Pawn-structure facts: passed, isolated and doubled pawns.

Definitions follow common teaching usage (see the Lichess puzzle themes page
for the vocabulary): a pawn is passed when no enemy pawn stands on the same
or an adjacent file ahead of it; isolated when no friendly pawn stands on an
adjacent file; doubled when a friendly pawn shares its file.
"""
from __future__ import annotations

import chess

from ..types import Fact


def _pawns_of(board: chess.Board, color: chess.Color) -> list[chess.Square]:
    return sorted(
        sq for sq, piece in board.piece_map().items()
        if piece.piece_type == chess.PAWN and piece.color == color
    )


def detect_passed(board: chess.Board, side: chess.Color) -> list[Fact]:
    facts: list[Fact] = []
    enemy = not side
    enemy_pawns = _pawns_of(board, enemy)
    direction = 1 if side == chess.WHITE else -1
    for square in _pawns_of(board, side):
        file = chess.square_file(square)
        rank = chess.square_rank(square)
        blocked = any(
            abs(chess.square_file(p) - file) <= 1
            and (chess.square_rank(p) - rank) * direction > 0
            for p in enemy_pawns
        )
        if not blocked:
            facts.append(
                Fact(
                    kind="passed_pawn",
                    side=side,
                    squares=[square],
                    pieces=["P" if side == chess.WHITE else "p"],
                    data={"square": chess.square_name(square)},
                )
            )
    return facts


def detect_isolated(board: chess.Board, side: chess.Color) -> list[Fact]:
    facts: list[Fact] = []
    own_files = {chess.square_file(sq) for sq in _pawns_of(board, side)}
    for square in _pawns_of(board, side):
        file = chess.square_file(square)
        neighbors = {file - 1, file + 1} & own_files
        if not neighbors:
            facts.append(
                Fact(
                    kind="isolated_pawn",
                    side=side,
                    squares=[square],
                    pieces=["P" if side == chess.WHITE else "p"],
                    data={"square": chess.square_name(square)},
                )
            )
    return facts


def detect_doubled(board: chess.Board, side: chess.Color) -> list[Fact]:
    facts: list[Fact] = []
    by_file: dict[int, list[chess.Square]] = {}
    for square in _pawns_of(board, side):
        by_file.setdefault(chess.square_file(square), []).append(square)
    for file, squares in by_file.items():
        if len(squares) >= 2:
            facts.append(
                Fact(
                    kind="doubled_pawns",
                    side=side,
                    squares=sorted(squares),
                    pieces=["P" if side == chess.WHITE else "p"] * len(squares),
                    data={
                        "file": chess.FILE_NAMES[file],
                        "count": len(squares),
                        "squares": [chess.square_name(sq) for sq in sorted(squares)],
                    },
                )
            )
    return facts


def detect(board: chess.Board) -> list[Fact]:
    """Run every pawn-structure detector for both colors."""
    facts: list[Fact] = []
    for color in (chess.WHITE, chess.BLACK):
        facts += detect_passed(board, color)
        facts += detect_isolated(board, color)
        facts += detect_doubled(board, color)
    return facts
