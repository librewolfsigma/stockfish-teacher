"""King-safety facts: back-rank weakness, missing pawn shield, and open
files near the king.

All three detectors scan the real board with python-chess primitives (king(),
piece_map(), attackers()).
"""
from __future__ import annotations

import chess

from ..types import Fact


def _enemy_heavy_on_rank(board: chess.Board, rank: int, enemy: chess.Color) -> list[chess.Square]:
    return sorted(
        sq for sq, piece in board.piece_map().items()
        if piece.color == enemy and piece.piece_type in (chess.ROOK, chess.QUEEN)
        and chess.square_rank(sq) == rank
    )


def _has_safe_king_move(board: chess.Board, side: chess.Color) -> bool:
    """Does the king have one legal step that lands on an unattacked
    square?  Each candidate move is played on a copy first.

    The king's legal moves belong to `side`, NOT to board.turn: detect()
    runs this detector for BOTH colors, so the moves are generated on a
    copy with the turn set to `side` (en passant cleared: it belongs to
    the side that created it)."""
    king = board.king(side)
    enemy = not side
    probe = board.copy(stack=False)
    probe.ep_square = None
    probe.turn = side
    for move in probe.legal_moves:
        if move.from_square != king:
            continue
        after = probe.copy(stack=False)
        after.push(move)
        if not after.is_attacked_by(enemy, move.to_square):
            return True
    return False


def detect_back_rank(board: chess.Board, side: chess.Color) -> list[Fact]:
    """King on its back rank with NO legal move to a safe square, while an
    enemy rook or queen is already on the back rank."""
    king = board.king(side)
    if king is None:
        return []
    back_rank = 0 if side == chess.WHITE else 7
    if chess.square_rank(king) != back_rank:
        return []
    enemy = not side
    heavy = _enemy_heavy_on_rank(board, back_rank, enemy)
    if not heavy:
        return []
    if _has_safe_king_move(board, side):
        return []  # a legal king step exists: there IS an escape
    king_file = chess.square_file(king)
    toward_enemy = 1 if side == chess.WHITE else -1
    front: list[chess.Square] = []
    for df in (-1, 0, 1):
        file = king_file + df
        if 0 <= file <= 7:
            front.append(chess.square(file, back_rank + toward_enemy))
    return [
        Fact(
            kind="back_rank_weakness",
            side=side,
            squares=front,
            data={
                "escape_squares": [chess.square_name(sq) for sq in front],
                "enemy_heavy": [chess.square_name(sq) for sq in heavy],
            },
        )
    ]


def detect_pawn_shield(board: chess.Board, side: chess.Color) -> list[Fact]:
    """King still on its first two ranks with pawn-shield squares missing
    (empty or occupied by something that is not its own pawn)."""
    king = board.king(side)
    if king is None:
        return []
    rank = chess.square_rank(king)
    if side == chess.WHITE and rank > 1:
        return []
    if side == chess.BLACK and rank < 6:
        return []
    toward_enemy = 1 if side == chess.WHITE else -1
    king_file = chess.square_file(king)
    shield: list[chess.Square] = []
    for df in (-1, 0, 1):
        file = king_file + df
        if 0 <= file <= 7:
            shield.append(chess.square(file, rank + toward_enemy))
    missing = [
        sq for sq in shield
        if (p := board.piece_at(sq)) is None or p.color != side or p.piece_type != chess.PAWN
    ]
    if missing:
        return [
            Fact(
                kind="missing_pawn_shield",
                side=side,
                squares=missing,
                data={
                    "missing": [chess.square_name(sq) for sq in missing],
                    "shield": [chess.square_name(sq) for sq in shield],
                },
            )
        ]
    return []


def detect_open_files(board: chess.Board, side: chess.Color) -> list[Fact]:
    """Files next to the king with none of our own pawns on them, where an
    enemy rook or queen is already posted."""
    king = board.king(side)
    if king is None:
        return []
    enemy = not side
    king_file = chess.square_file(king)
    facts: list[Fact] = []
    for file in {max(0, king_file - 1), king_file, min(7, king_file + 1)}:
        own_pawns = enemy_pawns = 0
        heavy: list[chess.Square] = []
        for sq, piece in board.piece_map().items():
            if chess.square_file(sq) != file:
                continue
            if piece.piece_type == chess.PAWN:
                if piece.color == side:
                    own_pawns += 1
                else:
                    enemy_pawns += 1
            elif piece.color == enemy and piece.piece_type in (chess.ROOK, chess.QUEEN):
                heavy.append(sq)
        if own_pawns or not heavy:
            continue
        facts.append(
            Fact(
                kind="open_file_near_king",
                side=side,
                squares=sorted(heavy),
                data={
                    "file": chess.FILE_NAMES[file],
                    "open": enemy_pawns == 0,
                    "heavy": [chess.square_name(sq) for sq in sorted(heavy)],
                },
            )
        )
    return facts


def detect(board: chess.Board) -> list[Fact]:
    """Run every king-safety detector for both colors."""
    facts: list[Fact] = []
    for color in (chess.WHITE, chess.BLACK):
        facts += detect_back_rank(board, color)
        facts += detect_pawn_shield(board, color)
        facts += detect_open_files(board, color)
    return facts
