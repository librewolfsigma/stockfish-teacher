"""Line-based tactics: pins (absolute and relative), skewers and discovered
attacks.  All three share the same geometry helpers (ray walking with
python-chess squares), so they live together here.
"""
from __future__ import annotations

import chess

from ..config import PIECE_VALUES
from ..types import Fact

SLIDERS = (chess.BISHOP, chess.ROOK, chess.QUEEN)


def _capture_probe(board: chess.Board, mover: chess.Color) -> chess.Board:
    """Copy of `board` with the turn set to `mover` and en passant cleared
    (an ep square is only legal for the side that created it) — for probing
    whether a specific capture would be legal.  Shared with tactics.py
    (which imports it from here; tactics imports lines, never vice versa)."""
    probe = board.copy(stack=False)
    probe.ep_square = None
    probe.turn = mover
    return probe


def _capture_is_legal(probe: chess.Board, from_sq: chess.Square,
                      to_sq: chess.Square) -> bool:
    """Would moving from `from_sq` to `to_sq` be legal for the side to move
    on `probe`?  A pawn capture on the last rank needs a promotion move."""
    piece = probe.piece_at(from_sq)
    if (piece is not None and piece.piece_type == chess.PAWN
            and chess.square_rank(to_sq) in (0, 7)):
        move = chess.Move(from_sq, to_sq, promotion=chess.QUEEN)
    else:
        move = chess.Move(from_sq, to_sq)
    return move in probe.legal_moves


def _ray_step(frm: chess.Square, to: chess.Square) -> tuple[int, int] | None:
    """Unit step (df, dr) from `frm` toward `to` along a straight line."""
    df = chess.square_file(to) - chess.square_file(frm)
    dr = chess.square_rank(to) - chess.square_rank(frm)
    if df != 0 and dr != 0 and abs(df) != abs(dr):
        return None  # not on a shared file, rank or diagonal
    return (df // abs(df) if df else 0, dr // abs(dr) if dr else 0)


def _walk(board: chess.Board, start: chess.Square, step: tuple[int, int]):
    """Yield squares beyond `start` along `step` until the board edge."""
    file = chess.square_file(start) + step[0]
    rank = chess.square_rank(start) + step[1]
    while 0 <= file <= 7 and 0 <= rank <= 7:
        yield chess.square(file, rank)
        file += step[0]
        rank += step[1]


def _first_piece_beyond(board: chess.Board, start: chess.Square, step: tuple[int, int]):
    """(square, piece) of the first piece beyond `start` along `step`."""
    for square in _walk(board, start, step):
        piece = board.piece_at(square)
        if piece is not None:
            return square, piece
    return None


def detect_pins(board: chess.Board, pinned_side: chess.Color) -> list[Fact]:
    """Absolute pins (against the king, via python-chess) and relative pins
    (a friendlier piece stands behind on the same ray, worth more than the
    pinned piece).

    Relative pins are reported only when the attacker's capture of the
    pinned piece is LEGAL (a pinned attacker threatens nothing).  Absolute
    pins are pure geometry and stand even when the pinner is itself
    pinned: the pinned piece cannot legally move regardless.
    """
    facts: list[Fact] = []
    enemy = not pinned_side
    probe = _capture_probe(board, enemy)
    for square, piece in sorted(board.piece_map().items()):
        if piece.color != pinned_side or piece.piece_type == chess.KING:
            continue
        if board.is_pinned(pinned_side, square):
            # the pinner is the slider whose ray, continued beyond the
            # pinned piece, hits the pinned side's king — not just any
            # slider that happens to attack the square
            king_sq = board.king(pinned_side)
            pinner = None
            for a in board.attackers(enemy, square):
                if board.piece_at(a).piece_type not in SLIDERS:
                    continue
                step = _ray_step(a, square)
                if step is None or king_sq is None:
                    continue
                beyond = _first_piece_beyond(board, square, step)
                if beyond is not None and beyond[0] == king_sq:
                    pinner = a
                    break
            facts.append(
                Fact(
                    kind="pin_absolute",
                    side=pinned_side,
                    squares=[square],
                    pieces=[piece.symbol()],
                    data={
                        "pinned": f"{chess.piece_name(piece.piece_type)} on {chess.square_name(square)}",
                        "pinner": chess.square_name(pinner) if pinner is not None else None,
                    },
                )
            )
            continue
        for attacker_sq in board.attackers(enemy, square):
            if board.piece_at(attacker_sq).piece_type not in SLIDERS:
                continue
            if not _capture_is_legal(probe, attacker_sq, square):
                continue  # a pinned attacker can never capture: no real pin
            step = _ray_step(attacker_sq, square)
            if step is None:
                continue
            behind = _first_piece_beyond(board, square, step)
            if behind is None:
                continue
            behind_sq, behind_piece = behind
            if behind_piece.color != pinned_side or behind_piece.piece_type == chess.KING:
                continue
            if PIECE_VALUES[behind_piece.piece_type] > PIECE_VALUES[piece.piece_type]:
                facts.append(
                    Fact(
                        kind="pin_relative",
                        side=pinned_side,
                        squares=[square, behind_sq],
                        pieces=[piece.symbol()],
                        data={
                            "pinned": f"{chess.piece_name(piece.piece_type)} on {chess.square_name(square)}",
                            "pinner": chess.square_name(attacker_sq),
                            "shield": f"{chess.piece_name(behind_piece.piece_type)} on {chess.square_name(behind_sq)}",
                        },
                    )
                )
    return facts


def detect_skewers(board: chess.Board, victim_side: chess.Color) -> list[Fact]:
    """Enemy sliders attacking a piece of `victim_side` with a second piece of
    `victim_side` behind it on the same ray (front piece at least as valuable
    as the back piece).  A slider whose capture of the front piece would be
    illegal (typically because it is pinned) threatens nothing and is not
    reported."""
    facts: list[Fact] = []
    enemy = not victim_side
    probe = _capture_probe(board, enemy)
    for attacker_sq, attacker_piece in sorted(board.piece_map().items()):
        if attacker_piece.color != enemy or attacker_piece.piece_type not in SLIDERS:
            continue
        for target in chess.SquareSet(board.attacks_mask(attacker_sq)):
            front = board.piece_at(target)
            if front is None or front.color != victim_side:
                continue
            if not _capture_is_legal(probe, attacker_sq, target):
                continue  # pinned (or paralyzed) attacker: no real threat
            step = _ray_step(attacker_sq, target)
            if step is None:
                continue
            behind = _first_piece_beyond(board, target, step)
            if behind is None or behind[1].color != victim_side:
                continue
            if PIECE_VALUES[front.piece_type] < PIECE_VALUES[behind[1].piece_type]:
                continue  # that geometry is a relative pin, not a skewer
            facts.append(
                Fact(
                    kind="skewer",
                    side=victim_side,
                    squares=[target, behind[0]],
                    pieces=[front.symbol()],
                    data={
                        "attacker": chess.square_name(attacker_sq),
                        "front": f"{chess.piece_name(front.piece_type)} on {chess.square_name(target)}",
                        "back": f"{chess.piece_name(behind[1].piece_type)} on {chess.square_name(behind[0])}",
                    },
                )
            )
    return facts


def detect_discovered(board: chess.Board, attacker: chess.Color) -> list[Fact]:
    """Own sliders whose line to an enemy piece is blocked by exactly one own
    piece: moving that piece away unleashes the slider.

    Rooks get orthogonal rays, bishops diagonal rays, queens both.  Only
    discoveries that matter are reported: the target is the enemy king, or
    worth more than the slider, or undefended.
    """
    facts: list[Fact] = []
    enemy = not attacker
    for slider_sq, slider in sorted(board.piece_map().items()):
        if slider.color != attacker or slider.piece_type not in SLIDERS:
            continue
        for target in chess.SquareSet(chess.BB_ALL):
            target_piece = board.piece_at(target)
            if target_piece is None or target_piece.color != enemy or target == slider_sq:
                continue
            step = _ray_step(slider_sq, target)
            if step is None:
                continue
            straight = step[0] == 0 or step[1] == 0
            if slider.piece_type == chess.ROOK and not straight:
                continue
            if slider.piece_type == chess.BISHOP and straight:
                continue
            if not (
                target_piece.piece_type == chess.KING
                or PIECE_VALUES[target_piece.piece_type] > PIECE_VALUES[slider.piece_type]
                or not board.attackers(enemy, target)
            ):
                continue
            blockers: list[chess.Square] = []
            for square in _walk(board, slider_sq, step):
                if square == target:
                    break
                if board.piece_at(square) is not None:
                    blockers.append(square)
            if len(blockers) == 1 and board.piece_at(blockers[0]).color == attacker:
                if board.is_pinned(attacker, blockers[0]):
                    continue  # the masker can never legally move: no discovery
                facts.append(
                    Fact(
                        kind="discovered_attack",
                        side=attacker,
                        squares=[slider_sq, blockers[0], target],
                        pieces=[target_piece.symbol()],
                        data={
                            "slider": f"{chess.piece_name(slider.piece_type)} on {chess.square_name(slider_sq)}",
                            "masker": chess.square_name(blockers[0]),
                            "target": f"{chess.piece_name(target_piece.piece_type)} on {chess.square_name(target)}",
                            "target_is_king": target_piece.piece_type == chess.KING,
                        },
                    )
                )
    return facts


def detect(board: chess.Board) -> list[Fact]:
    """Run every line-based detector for both colors."""
    facts: list[Fact] = []
    for color in (chess.WHITE, chess.BLACK):
        facts += detect_pins(board, color)
        facts += detect_skewers(board, color)
        facts += detect_discovered(board, color)
    return facts
