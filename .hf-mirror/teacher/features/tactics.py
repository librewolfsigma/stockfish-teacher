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
from .lines import _capture_is_legal, _capture_probe

# W1.5 (2026-12-10, confidence floor): a fork claim must survive the
# WORST DEFENDED consequence.  The oracle-audit contract
# (scripts/oracle_audit.py, fork branch) is "capture the best target
# now and the deep eval must not collapse" (swing >= -TOL_FORK);
# the engine-free detector proxy is the static exchange evaluation of
# EVERY capturable target -- the defender has no satisfactory material
# reply only when the WORST one still clears the floor.  Mirrors the
# audit's tolerance (-150cp).  python-chess ships no SEE, so this is
# the standard iterative gain-list swap-off with stand-pat (each side
# may decline the exchange) -- the same algorithm the crosscheck's
# independent checker implements (tests/test_tactics_crosscheck.py).
FORK_MIN_SEE_CP = -150


def _static_exchange(board: chess.Board, move: chess.Move) -> int:
    """Net material value of `move`'s whole exchange sequence for the
    mover (static exchange evaluation): gain list of the cheapest
    legal recaptures, then the closed-form backward pass where every
    side may decline what is left."""
    sq = move.to_square
    victim = board.piece_type_at(sq)
    if victim is None:
        return 0
    gains = [PIECE_VALUES[victim]]
    probe = board.copy(stack=False)
    probe.push(move)
    while True:
        occupant = probe.piece_type_at(sq)
        caps = [cap for cap in probe.legal_moves
                if cap.to_square == sq and occupant is not None]
        if not caps:
            break
        cap = min(caps, key=lambda m: PIECE_VALUES[
            probe.piece_type_at(m.from_square)])
        gains.append(PIECE_VALUES[occupant])
        probe.push(cap)
    score = 0
    for gain in reversed(gains[1:]):
        score = max(0, gain - score)
    return gains[0] - score


def _live_defenders(board: chess.Board, side: chess.Color, square: chess.Square,
                    attackers: list[chess.Square]) -> list[chess.Square]:
    """Defenders of `square` that can LEGALLY recapture after one of the
    (already legality-filtered) captures lands.  The recapture is probed
    on a copy with that capture actually played, so a pinned defender
    (whose recapture would expose its own king) generates as illegal and
    does not count."""
    live: list[chess.Square] = []
    for d in board.attackers(side, square):
        for a in attackers:
            probe = board.copy(stack=False)
            probe.ep_square = None
            probe.turn = not side  # the attacker plays the capture first
            piece = probe.piece_at(a)
            promo = chess.QUEEN if (
                piece.piece_type == chess.PAWN
                and chess.square_rank(square) in (0, 7)
            ) else None
            cap = chess.Move(a, square, promotion=promo)
            if cap not in probe.legal_moves:
                continue  # defensive: attackers are pre-filtered already
            probe.push(cap)
            probe.turn = side
            if _capture_is_legal(probe, d, square):
                live.append(d)
                break
    return live


def detect_hanging(board: chess.Board, side: chess.Color) -> list[Fact]:
    """Pieces of `side` that are attacked and undefended, or attacked by a
    lower-value piece.

    Attackers are counted only if the capture is legal: probing on a copy
    with the turn set to the attacker's side makes pinned attackers (and
    non-evasions while that side is in check) generate as illegal.
    Defenders are counted only if their recapture is legal AFTER the
    capture lands (`_live_defenders`): a pinned defender does not defend.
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
        defenders = _live_defenders(board, side, square, attackers)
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
    whose captures are all illegal is not a fork).

    A king target is attacked, not captured: it counts when the forker
    could legally REACH the king's square -- probed on a copy with the
    enemy king removed, so pin legality is preserved (reaching the king's
    square is exactly giving check; no move can capture a king).
    Undefended means no LEGAL recapture exists once the capture lands
    (`_live_defenders`), so a pinned defender does not defend a target."""
    facts: list[Fact] = []
    enemy = not attacker
    probe = _capture_probe(board, attacker)
    enemy_king = board.king(enemy)
    reach_probe = None
    if enemy_king is not None:
        reach_probe = probe.copy(stack=False)
        reach_probe.remove_piece_at(enemy_king)
    for square, piece in sorted(board.piece_map().items()):
        if piece.color != attacker or piece.piece_type == chess.KING:
            continue
        targets: list[chess.Square] = []
        capturable: list[chess.Square] = []
        for target in chess.SquareSet(board.attacks_mask(square)):
            target_piece = board.piece_at(target)
            if target_piece is None or target_piece.color != enemy:
                continue
            if target_piece.piece_type == chess.KING:
                if reach_probe is not None and _capture_is_legal(reach_probe, square, target):
                    targets.append(target)
                continue
            if not _capture_is_legal(probe, square, target):
                continue
            capturable.append(target)
            valuable = PIECE_VALUES[target_piece.piece_type] >= PIECE_VALUES[chess.ROOK]
            undefended = not _live_defenders(board, enemy, target, [square])
            if valuable or undefended:
                targets.append(target)
        if len(targets) >= 2 and capturable:
            # W1.5: the claim must survive the WORST defended
            # consequence -- the static exchange of EVERY capturable
            # target must clear the floor (a king target is not a
            # capture; gating over all capturable targets is stricter
            # than the oracle's single best-value pick, so it can only
            # suppress a bad fork, never create one)
            worst = min(_static_exchange(board, chess.Move(square, t))
                        for t in capturable)
            if worst < FORK_MIN_SEE_CP:
                continue
            facts.append(
                Fact(
                    kind="fork",
                    side=attacker,
                    squares=[square, *sorted(targets)],
                    pieces=[piece.symbol()],
                    data={
                        "square": chess.square_name(square),
                        "piece": chess.piece_name(piece.piece_type),
                        "worst_capture_see": worst,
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
    escape: every move lands on a square some enemy piece can LEGALLY
    capture on (a pinned attacker's "attack" is not a real meeting),
    unless the move captures at least its own value.

    Escapes are evaluated on the board AFTER the move (each legal move is
    played on a copy and the landing square probed there); the pre-move
    board misses traps where the vacated square opens a new attack line.
    generate_legal_moves() only yields moves for the side to move, so for a
    piece of the side that just moved we probe on a copy with the turn set
    to `side` (en passant cleared: it is only legal for the side that
    created it).  When `side` is in check only evasions are legal: pieces
    with NO legal move are skipped (they merely cannot move while the
    check persists -- not evidence of a trap), while pieces WITH evasions
    are evaluated normally, so a piece whose only evasion lands on a
    covered square is still reported trapped.
    """
    probe = board.copy(stack=False)
    probe.ep_square = None
    probe.turn = side
    in_check = probe.is_check()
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
            # a landing square is "met" only if some enemy piece can
            # LEGALLY capture there (a pinned attacker threatens nothing)
            after_probe = _capture_probe(after, enemy)
            landing_attacked = any(
                _capture_is_legal(after_probe, a, move.to_square)
                for a in after.attackers(enemy, move.to_square)
            )
            if not landing_attacked or winning_capture:
                safe += 1
        if in_check and not moves:
            continue  # cannot move while the check persists: not a trap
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
