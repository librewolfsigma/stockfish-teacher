"""Tactical facts: hanging pieces, forks, pins, skewers, discovered attacks,
mate in 1, mate threats and trapped pieces.

Every detector is a pure function of the board and uses python-chess rules
(attackers(), attacks_mask(), is_pinned(), generate_legal_moves(),
is_checkmate()...).  Static position facts carry empty evidence: they are
verified by re-running the detector on the FEN.  Facts that require walking
moves (mate threats after a pass) carry replayable evidence.
"""
from __future__ import annotations

import chess

from config import PIECE_VALUES
from ..types import Fact

SLIDERS = (chess.BISHOP, chess.ROOK, chess.QUEEN)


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


def detect_hanging(board: chess.Board, side: chess.Color) -> list[Fact]:
    """Pieces of `side` that are attacked and undefended, or attacked by a
    lower-value piece."""
    facts: list[Fact] = []
    enemy = not side
    for square, piece in sorted(board.piece_map().items()):
        if piece.color != side or piece.piece_type == chess.KING:
            continue
        attackers = board.attackers(enemy, square)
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
    enemy pieces at once."""
    facts: list[Fact] = []
    enemy = not attacker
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
            if valuable or undefended or target_piece.piece_type == chess.KING:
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


def detect_pins(board: chess.Board, pinned_side: chess.Color) -> list[Fact]:
    """Absolute pins (against the king, via python-chess) and relative pins
    (a friendlier piece stands behind on the same ray, worth more than the
    pinned piece)."""
    facts: list[Fact] = []
    enemy = not pinned_side
    for square, piece in sorted(board.piece_map().items()):
        if piece.color != pinned_side or piece.piece_type == chess.KING:
            continue
        if board.is_pinned(pinned_side, square):
            pinner = next(
                (a for a in board.attackers(enemy, square)
                 if board.piece_at(a).piece_type in SLIDERS),
                None,
            )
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
    as the back piece)."""
    facts: list[Fact] = []
    enemy = not victim_side
    for attacker_sq, attacker_piece in sorted(board.piece_map().items()):
        if attacker_piece.color != enemy or attacker_piece.piece_type not in SLIDERS:
            continue
        for target in chess.SquareSet(board.attacks_mask(attacker_sq)):
            front = board.piece_at(target)
            if front is None or front.color != victim_side:
                continue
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
    piece: moving that piece away unleashes the slider."""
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
            blockers: list[chess.Square] = []
            for square in _walk(board, slider_sq, step):
                if square == target:
                    break
                if board.piece_at(square) is not None:
                    blockers.append(square)
            if len(blockers) == 1 and board.piece_at(blockers[0]).color == attacker:
                facts.append(
                    Fact(
                        kind="discovered_attack",
                        side=attacker,
                        squares=[slider_sq, blockers[0], target],
                        pieces=[target_piece.symbol()],
                        data={
                            "slider": chess.square_name(slider_sq),
                            "masker": chess.square_name(blockers[0]),
                            "target": f"{chess.piece_name(target_piece.piece_type)} on {chess.square_name(target)}",
                            "target_is_king": target_piece.piece_type == chess.KING,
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
    """Attacked pieces of `side` (not pawns/kings) with no safe escape: every
    move lands on an attacked square, unless it captures at least its own
    value."""
    facts: list[Fact] = []
    enemy = not side
    for square, piece in sorted(board.piece_map().items()):
        if piece.color != side or piece.piece_type in (chess.KING, chess.PAWN):
            continue
        if board.is_pinned(side, square):
            continue  # a pinned piece cannot move because of a pin, not a trap
        if not board.attackers(enemy, square):
            continue
        moves = list(board.generate_legal_moves(chess.BB_SQUARES[square]))
        safe = 0
        for move in moves:
            victim = board.piece_at(move.to_square)
            winning_capture = victim is not None and PIECE_VALUES[victim.piece_type] >= PIECE_VALUES[piece.piece_type]
            if not board.is_attacked_by(enemy, move.to_square) or winning_capture:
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
    """Run every tactical detector for both colors."""
    facts: list[Fact] = []
    for color in (chess.WHITE, chess.BLACK):
        facts += detect_hanging(board, color)
        facts += detect_fork(board, color)
        facts += detect_pins(board, color)
        facts += detect_skewers(board, color)
        facts += detect_discovered(board, color)
        facts += detect_trapped(board, color)
    facts += detect_mate_in_1(board)
    facts += detect_mate_threat(board)
    return facts
