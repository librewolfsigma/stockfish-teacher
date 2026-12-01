"""Tactical facts: hanging pieces, forks, mate in 1, mate threats and
trapped pieces.  (Pins, skewers and discovered attacks live in lines.py.)

Every detector is a pure function of the board and uses python-chess rules
(attackers(), attacks_mask(), generate_legal_moves(), is_checkmate()...).
Static position facts carry empty evidence: they are verified by re-running
the detector on the FEN.  Facts that require walking moves (mate threats
after a pass) carry replayable evidence.
"""
from __future__ import annotations

import chess

from ..config import PIECE_VALUES
from ..types import Fact
from . import lines


def _capture_probe(board: chess.Board, mover: chess.Color) -> chess.Board:
    """Copy of `board` with the turn set to `mover` and en passant cleared
    (an ep square is only legal for the side that created it) — for probing
    whether a specific capture would be legal."""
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


def detect_hanging(board: chess.Board, side: chess.Color) -> list[Fact]:
    """Pieces of `side` that are attacked and undefended, or attacked by a
    lower-value piece.

    Attackers are counted only if the capture is legal: probing on a copy
    with the turn set to the attacker's side makes pinned attackers (and
    non-evasions while that side is in check) generate as illegal.
    """
    facts: list[Fact] = []
    enemy = not side
    probe = _capture_probe(board, enemy)
    for square, piece in sorted(board.piece_map().items()):
        if piece.color != side or piece.piece_type == chess.KING:
            continue
        attackers = [a for a in board.attackers(enemy, square)
                     if _capture_is_legal(probe, a, square)]
        if not attackers:
            continue
        defenders = board.attackers(side, square)
        min_attacker_value = min(PIECE_VALUES[board.piece_at(a).piece_type] for a in attackers)
        if not defenders:
            reason = "undefended"
        elif min_attacker_value < PIECE_VALUES[piece.piece_type]:
            reason = "lower_value_attacker"
        else:
            continue
        facts.append(
            Fact(
                kind="hanging",
                side=side,
                squares=[square],
                pieces=[piece.symbol()],
                data={
                    "square": chess.square_name(square),
                    "piece": chess.piece_name(piece.piece_type),
                    "attacker_squares": [chess.square_name(a) for a in sorted(attackers)],
                    "value": PIECE_VALUES[piece.piece_type],
                    "min_attacker_value": min_attacker_value,
                    "defender_count": len(defenders),
                    "reason": reason,
                },
            )
        )
    return facts


def detect_fork(board: chess.Board, attacker: chess.Color) -> list[Fact]:
    """Pieces of `attacker` that attack two or more valuable or undefended
    enemy pieces at once, with a legal capture of each (a pinned forker
    whose captures are all illegal is not a fork)."""
    facts: list[Fact] = []
    enemy = not attacker
    probe = _capture_probe(board, attacker)
    for square, piece in sorted(board.piece_map().items()):
        if piece.color != attacker or piece.piece_type == chess.KING:
            continue
        targets: list[chess.Square] = []
        for target in chess.SquareSet(board.attacks_mask(square)):
            target_piece = board.piece_at(target)
            if target_piece is None or target_piece.color != enemy:
                continue
            valuable = PIECE_VALUES[target_piece.piece_type] >= PIECE_VALUES[chess.ROOK]
            undefended = not board.attackers(target_piece.color, target)
            if (valuable or undefended or target_piece.piece_type == chess.KING) \
                    and _capture_is_legal(probe, square, target):
                targets.append(target)
        if len(targets) >= 2:
            facts.append(
                Fact(
                    kind="fork",
                    side=attacker,
                    squares=[square, *sorted(targets)],
                    pieces=[piece.symbol()],
                    data={
                        "square": chess.square_name(square),
                        "piece": chess.piece_name(piece.piece_type),
                        "targets": [
                            f"{chess.piece_name(board.piece_at(t).piece_type)} on {chess.square_name(t)}"
                            for t in sorted(targets)
                        ],
                    },
                )
            )
    return facts


def _mating_moves(board: chess.Board) -> list[tuple[chess.Move, str]]:
    """All moves that deliver checkmate in the current position, with SAN."""
    out: list[tuple[chess.Move, str]] = []
    for move in board.legal_moves:
        san = board.san(move)
        board.push(move)
        if board.is_checkmate():
            out.append((move, san))
        board.pop()
    return out


def detect_mate_in_1(board: chess.Board) -> list[Fact]:
    """Mates the side to move can deliver right now."""
    if board.is_game_over():
        return []
    return [
        Fact(kind="mate_in_1", side=board.turn, evidence=[move], data={"san": san, "uci": move.uci()})
        for move, san in _mating_moves(board)
    ]


def detect_mate_threat(board: chess.Board) -> list[Fact]:
    """After a pass (null move), would the opponent have a mate in 1?
    Only checked when the side to move is not already in check."""
    if board.is_check() or board.is_game_over():
        return []
    passed = board.copy()
    passed.push(chess.Move.null())
    return [
        Fact(
            kind="mate_threat",
            side=passed.turn,
            evidence=[chess.Move.null(), move],
            data={"san": san, "uci": move.uci(), "after_pass": True},
        )
        for move, san in _mating_moves(passed)
    ]


def detect_trapped(board: chess.Board, side: chess.Color) -> list[Fact]:
    """Attacked pieces of `side` (not pawns/kings, not pinned) with no safe
    escape: every move leaves the piece attacked on its landing square,
    unless it captures at least its own value.

    Escapes are evaluated on the board AFTER the move (each legal move is
    played on a copy and the landing square probed there); the pre-move
    board misses traps where the vacated square opens a new attack line.
    generate_legal_moves() only yields moves for the side to move, so for a
    piece of the side that just moved we probe on a copy with the turn set
    to `side` (en passant cleared: it is only legal for the side that
    created it).  If `side` is in check every non-king move is illegal and
    the question is meaningless, so nothing is reported.
    """
    probe = board.copy(stack=False)
    probe.ep_square = None
    probe.turn = side
    if probe.is_check():
        return []
    facts: list[Fact] = []
    enemy = not side
    for square, piece in sorted(board.piece_map().items()):
        if piece.color != side or piece.piece_type in (chess.KING, chess.PAWN):
            continue
        if board.is_pinned(side, square):
            continue  # a pinned piece cannot move because of a pin, not a trap
        if not board.attackers(enemy, square):
            continue
        moves = list(probe.generate_legal_moves(chess.BB_SQUARES[square]))
        safe = 0
        for move in moves:
            victim = probe.piece_at(move.to_square)
            winning_capture = victim is not None and PIECE_VALUES[victim.piece_type] >= PIECE_VALUES[piece.piece_type]
            after = probe.copy(stack=False)
            after.push(move)
            if not after.is_attacked_by(enemy, move.to_square) or winning_capture:
                safe += 1
        if not moves or safe == 0:
            facts.append(
                Fact(
                    kind="trapped",
                    side=side,
                    squares=[square],
                    pieces=[piece.symbol()],
                    data={
                        "square": chess.square_name(square),
                        "piece": chess.piece_name(piece.piece_type),
                        "escape_count": len(moves),
                    },
                )
            )
    return facts


def detect(board: chess.Board) -> list[Fact]:
    """Run every tactical detector for both colors (pins, skewers and
    discovered attacks come from lines.py)."""
    facts: list[Fact] = []
    for color in (chess.WHITE, chess.BLACK):
        facts += detect_hanging(board, color)
        facts += detect_fork(board, color)
        facts += detect_trapped(board, color)
    facts += lines.detect(board)
    facts += detect_mate_in_1(board)
    facts += detect_mate_threat(board)
    return facts
