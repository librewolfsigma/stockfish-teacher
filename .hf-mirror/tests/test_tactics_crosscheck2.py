"""P3.1: independent brute-force cross-checks for the REMAINING tactical
detectors (mate_in_1, mate_threat, trapped, back_rank_weakness).

Same rule as tests/test_tactics_crosscheck.py: every checker is written on
a DIFFERENT code path from the detector and shares NO helper with
teacher/features (tactics.py / king.py).  Plain python-chess primitives
(legal_moves, push, attackers, piece_map) are the shared ground truth.
The detector is the one that gets fixed on disagreement, never the checker.
"""
from __future__ import annotations

import random

import chess

from teacher.config import PIECE_VALUES
from teacher.features.king import detect_back_rank
from teacher.features.tactics import (
    detect_mate_in_1,
    detect_mate_threat,
    detect_trapped,
)

SEED = 20261206
GAMES = 300
MAX_PLIES = 120


# --- independent mate probe (no detect helper reuse) -------------------------

def _mate_moves_after(board: chess.Board, mover: chess.Color) -> set[str]:
    """UCIs of `mover`'s moves that leave the opponent checkmated.

    Checkmate re-derived from primitives: the opponent king is attacked
    AND the opponent has no legal move (a stalemate fails the in-check
    part)."""
    out: set[str] = set()
    for move in board.legal_moves:
        after = board.copy(stack=False)
        after.push(move)
        king = after.king(not mover)
        if king is None:
            continue
        in_check = after.is_attacked_by(mover, king)
        if in_check and not any(after.legal_moves):
            out.add(move.uci())
    return out


def checker_mate_in_1(board: chess.Board) -> set[str]:
    """Mates the side to move can deliver right now."""
    if board.is_game_over():
        return set()
    return _mate_moves_after(board, board.turn)


def checker_mate_threat(board: chess.Board) -> set[str]:
    """Mates the opponent would have after a pass (null move).

    The null move itself is the shared python-chess primitive for 'pass';
    everything after it is the independent probe above."""
    if board.is_check() or board.is_game_over():
        return set()
    passed = board.copy(stack=False)
    passed.push(chess.Move.null())
    return _mate_moves_after(passed, passed.turn)


def checker_trapped(board: chess.Board, side: chess.Color) -> set[chess.Square]:
    """Attacked pieces of `side` (not king/pawn, not pinned) with no safe
    escape, re-derived with full legal-move generation instead of the
    detector's capture-probe path: after each candidate move the enemy
    side is simply given the move and asked whether any LEGAL move
    captures on the landing square."""
    enemy = not side
    out: set[chess.Square] = set()
    probe = board.copy(stack=False)
    probe.ep_square = None
    probe.turn = side
    in_check = probe.is_check()
    for square, piece in board.piece_map().items():
        if piece.color != side or piece.piece_type in (chess.KING, chess.PAWN):
            continue
        if board.is_pinned(side, square):
            continue
        if not board.attackers(enemy, square):
            continue
        moves = [m for m in probe.legal_moves if m.from_square == square]
        if in_check and not moves:
            continue
        safe = 0
        for move in moves:
            victim = probe.piece_at(move.to_square)
            if victim is not None and (
                    PIECE_VALUES[victim.piece_type]
                    >= PIECE_VALUES[piece.piece_type]):
                safe += 1
                continue
            after = probe.copy(stack=False)
            after.push(move)
            met = any(c.to_square == move.to_square and after.is_capture(c)
                      for c in after.legal_moves)
            if not met:
                safe += 1
        if not moves or safe == 0:
            out.add(square)
    return out


def checker_back_rank(board: chess.Board,
                      side: chess.Color) -> frozenset[chess.Square]:
    """Front squares of a back-rank king with no safe king step while an
    enemy rook/queen stands on the back rank (attackers() path, not
    is_attacked_by)."""
    king = board.king(side)
    if king is None:
        return frozenset()
    rank = 0 if side == chess.WHITE else 7
    if chess.square_rank(king) != rank:
        return frozenset()
    enemy = not side
    heavy = [sq for sq, piece in board.piece_map().items()
             if piece.color == enemy
             and piece.piece_type in (chess.ROOK, chess.QUEEN)
             and chess.square_rank(sq) == rank]
    if not heavy:
        return frozenset()
    probe = board.copy(stack=False)
    probe.ep_square = None
    probe.turn = side
    for move in probe.legal_moves:
        if move.from_square != king:
            continue
        after = probe.copy(stack=False)
        after.push(move)
        if after.attackers(enemy, move.to_square):
            continue
        return frozenset()  # one safe step exists: no weakness
    toward = 1 if side == chess.WHITE else -1
    king_file = chess.square_file(king)
    front = [chess.square(king_file + df, rank + toward)
             for df in (-1, 0, 1) if 0 <= king_file + df <= 7]
    return frozenset(front)


# --- the cross-check itself ---------------------------------------------------

def _positions():
    random.seed(SEED)
    for _ in range(GAMES):
        board = chess.Board()
        for _ply in range(MAX_PLIES):
            yield board
            if board.is_game_over():
                break
            board.push(random.choice(list(board.legal_moves)))


def test_remaining_tactical_detectors_match_independent_checkers() -> None:
    counts = {"mate_in_1": 0, "mate_threat": 0, "trapped": 0,
              "back_rank_weakness": 0}
    disagreements: list[str] = []
    checked = 0
    for board in _positions():
        checked += 1
        pairs = (
            ("mate_in_1", detect_mate_in_1(board),
             checker_mate_in_1(board), lambda f: f.data["uci"]),
            ("mate_threat", detect_mate_threat(board),
             checker_mate_threat(board), lambda f: f.data["uci"]),
            ("trapped", detect_trapped(board, chess.WHITE)
             + detect_trapped(board, chess.BLACK),
             checker_trapped(board, chess.WHITE)
             | checker_trapped(board, chess.BLACK), lambda f: f.squares[0]),
            ("back_rank_weakness", detect_back_rank(board, chess.WHITE)
             + detect_back_rank(board, chess.BLACK),
             {w for w in (checker_back_rank(board, chess.WHITE),
                          checker_back_rank(board, chess.BLACK)) if w},
             lambda f: frozenset(f.squares)),
        )
        for name, facts, expected, key_of in pairs:
            got = {key_of(f) for f in facts}
            counts[name] += len(got)
            if got != expected:
                disagreements.append(
                    f"{name} @ {board.fen()}: detector={sorted(map(str, got))} "
                    f"checker={sorted(map(str, expected))}")
    print(f"\npositions checked: {checked}")
    print(f"fired per detector: {counts}")
    for name, n in counts.items():
        assert n > 0, f"{name} never fired in {checked} seeded positions"
    assert not disagreements, (
        f"{len(disagreements)} disagreements; first 5:\n"
        + "\n".join(disagreements[:5]))
