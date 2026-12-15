"""Independent brute-force cross-check of the positional detectors.

Rule (task 7): every detector gets a checker on a DIFFERENT code path -- the
checker copies the board, iterates squares with plain loops and re-derives
the geometry itself.  It shares NO helper with
teacher/features/positional.py (no _rel_rank, no _is_passed, no bitboard
masks, no attackers_mask).  python-chess primitives (is_castling,
piece_map, legal_moves, is_capture) are the single shared ground truth,
the same primitives the detectors themselves must rely on.

WHAT the agreement over ~355k move checks proves: the independent
re-implementations and the production detectors behave consistently over
a large randomized sample, and no detector drifts from its documented
definition.  WHAT it does NOT prove (external verdict, 2026-12-07):
 - that the definitions are strategically CORRECT chess (both sides could
   share the same wrong definition);
 - that the explanations are USEFUL to a player;
 - that a detected feature is the reason a move is objectively best
   (co-firing facts are correlated, not causal);
 - that every chess edge case is covered (the random corpus is broad, not
   adversarial).
Those need targeted tests, the reviewed case file
(tests/reviewed_positional_cases.json) and human review -- see
docs/KNOWN_LIMITS.md.

On 300 seeded random games, EVERY legal move of every position is run
through both paths.  The fired KIND SETS must agree exactly; per-detector
fire counts are printed, and any disagreement is REPORTED by name and
position (disagreements go to the maintainer -- they are never "fixed" by
bending the checker to match).
"""
from __future__ import annotations

import random

import chess

from teacher.config import (
    KING_ACTIVITY_CENTRE_SQUARES,
    MOBILITY_GAIN_MIN,
    OUTPOST_MIN_RELATIVE_RANK,
    PASSED_PAWN_MIN_RELATIVE_RANK,
)
from teacher.features.positional import positional_reasons

SEED = 20261204
GAMES = 300
MAX_PLIES = 40

KINDS = ("promotion", "castling", "outpost", "rook_open_file",
         "passed_pawn_push", "pawn_lever", "development", "mobility_gain",
         "king_activity")


def _after(board: chess.Board, move: chess.Move) -> chess.Board:
    after = board.copy(stack=False)
    after.push(move)
    return after


def _rel(color: chess.Color, square: chess.Square) -> int:
    rank = chess.square_rank(square)
    return rank + 1 if color == chess.WHITE else 8 - rank


def checker_promotion(board: chess.Board, move: chess.Move) -> bool:
    # the promotion fact fires iff the move IS a promotion; the pawn-push
    # fact must stay quiet for promotions (a8=Q is not a "push")
    return move.promotion is not None


def checker_castling(board: chess.Board, move: chess.Move) -> bool:
    # the detector's shield_pawns number is recorded data, not the firing
    # condition: the castling fact fires iff the move IS castling
    return board.is_castling(move)


def checker_outpost(board: chess.Board, move: chess.Move) -> bool:
    if board.piece_type_at(move.from_square) != chess.KNIGHT:
        return False
    color = board.turn
    after = _after(board, move)
    target = move.to_square
    tf, tr = chess.square_file(target), chess.square_rank(target)
    if not OUTPOST_MIN_RELATIVE_RANK <= _rel(color, target) <= OUTPOST_MIN_RELATIVE_RANK + 2:
        return False
    protected = False
    for sq, piece in after.piece_map().items():
        if piece.piece_type == chess.PAWN and piece.color == color:
            if (abs(chess.square_file(sq) - tf) == 1
                    and chess.square_rank(sq) + (1 if color == chess.WHITE else -1) == tr):
                protected = True
    if not protected:
        return False
    for sq, piece in after.piece_map().items():
        if piece.piece_type == chess.PAWN and piece.color != color:
            pf, pr = chess.square_file(sq), chess.square_rank(sq)
            if abs(pf - tf) != 1:
                continue
            # the enemy pawn attacks `target` from one rank toward its own
            # side (Fix-2 criteria); it reaches that square only along its
            # own file, and any piece on the path -- INCLUDING the attack
            # square, which the pawn must occupy to attack -- blocks it
            off = 1 if color == chess.WHITE else -1
            attack_rank = tr + off
            if pr == attack_rank:
                return False
            if (pr - attack_rank) * off <= 0:
                continue          # behind the square: it marches away
            lo, hi = sorted((attack_rank, pr - off))
            if all(after.piece_at(chess.square(pf, r)) is None
                   for r in range(lo, hi + 1)):
                return False
    return True


def checker_rook_open_file(board: chess.Board, move: chess.Move) -> bool:
    if board.piece_type_at(move.from_square) != chess.ROOK:
        return False
    color = board.turn
    if chess.square_file(move.from_square) == chess.square_file(move.to_square):
        return False
    after = _after(board, move)
    tf = chess.square_file(move.to_square)
    own = enemy = 0
    for r in range(8):
        piece = after.piece_at(chess.square(tf, r))
        if piece is not None and piece.piece_type == chess.PAWN:
            if piece.color == color:
                own += 1
            else:
                enemy += 1
    return own == 0  # open (enemy == 0) or semi-open (enemy > 0) both fire


def checker_passed_push(board: chess.Board, move: chess.Move) -> bool:
    if board.piece_type_at(move.from_square) != chess.PAWN:
        return False
    if move.promotion is not None:
        return False  # promotions are the promotion fact's job
    color = board.turn
    after = _after(board, move)
    target = move.to_square
    tf, tr = chess.square_file(target), chess.square_rank(target)
    direction = 1 if color == chess.WHITE else -1
    for sq, piece in after.piece_map().items():
        if piece.piece_type != chess.PAWN or piece.color == color:
            continue
        if abs(chess.square_file(sq) - tf) <= 1 and (chess.square_rank(sq) - tr) * direction > 0:
            return False
    return _rel(color, target) >= PASSED_PAWN_MIN_RELATIVE_RANK


def checker_pawn_lever(board: chess.Board, move: chess.Move) -> bool:
    if board.piece_type_at(move.from_square) != chess.PAWN:
        return False
    if board.is_capture(move):
        return False
    color = board.turn
    after = _after(board, move)
    tf, tr = chess.square_file(move.to_square), chess.square_rank(move.to_square)
    dr = 1 if color == chess.WHITE else -1
    for df in (-1, 1):
        f, r = tf + df, tr + dr
        if 0 <= f <= 7 and 0 <= r <= 7:
            piece = after.piece_at(chess.square(f, r))
            if piece is not None and piece.piece_type == chess.PAWN and piece.color != color:
                return True
    return False


def checker_development(board: chess.Board, move: chess.Move) -> bool:
    if board.piece_type_at(move.from_square) not in (chess.KNIGHT, chess.BISHOP):
        return False
    color = board.turn
    back = 0 if color == chess.WHITE else 7
    if chess.square_rank(move.from_square) != back:
        return False
    if chess.square_file(move.from_square) not in (1, 2, 5, 6):
        return False
    return _rel(color, move.to_square) != 1


def checker_mobility_gain(board: chess.Board, move: chess.Move) -> bool:
    if board.piece_type_at(move.from_square) not in (
            chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        return False
    color = board.turn

    def legal_from(board_: chess.Board, square: chess.Square) -> int:
        # legal destinations of the piece on `square`, for the mover --
        # when the mover is not on turn (the after-position), the turn is
        # flipped back first: pins and checks keep constraining the count
        # (verdict remediation item 1: LEGAL moves, not attack squares)
        if board_.turn != color:
            flipped = board_.copy(stack=False)
            flipped.turn = color
            board_ = flipped
        return sum(1 for m in board_.legal_moves if m.from_square == square)

    before_count = legal_from(board, move.from_square)
    after_count = legal_from(_after(board, move), move.to_square)
    return after_count - before_count >= MOBILITY_GAIN_MIN


def checker_king_activity(board: chess.Board, move: chess.Move) -> bool:
    if board.piece_type_at(move.from_square) != chess.KING:
        return False
    for piece in board.piece_map().values():
        if piece.piece_type == chess.QUEEN:
            return False
    color = board.turn
    centre = [chess.parse_square(name) for name in KING_ACTIVITY_CENTRE_SQUARES]

    def dist(board_: chess.Board) -> int:
        king = board_.king(color)
        kr, kf = chess.square_rank(king), chess.square_file(king)
        return min(max(abs(chess.square_rank(sq) - kr), abs(chess.square_file(sq) - kf))
                   for sq in centre)

    return dist(_after(board, move)) < dist(board)


CHECKERS = {
    "promotion": checker_promotion,
    "castling": checker_castling,
    "outpost": checker_outpost,
    "rook_open_file": checker_rook_open_file,
    "passed_pawn_push": checker_passed_push,
    "pawn_lever": checker_pawn_lever,
    "development": checker_development,
    "mobility_gain": checker_mobility_gain,
    "king_activity": checker_king_activity,
}


def test_positional_detectors_match_independent_checkers() -> None:
    rng = random.Random(SEED)
    fires = {kind: 0 for kind in KINDS}
    moves_checked = 0
    disagreements: list[str] = []
    for _ in range(GAMES):
        board = chess.Board()
        for _ply in range(MAX_PLIES):
            if board.is_game_over():
                break
            for move in list(board.legal_moves):
                moves_checked += 1
                detected = {f.kind for f in positional_reasons(board, move)}
                for kind, checker in CHECKERS.items():
                    if checker(board, move):
                        fires[kind] += 1
                    if checker(board, move) != (kind in detected):
                        disagreements.append(
                            f"{kind}: fen={board.fen()} uci={move.uci()} "
                            f"detected={sorted(detected)}")
                if disagreements:
                    break
            if disagreements:
                break
            board.push(rng.choice(list(board.legal_moves)))
        if disagreements:
            break
    print(f"\ncross-check: {GAMES} games, {moves_checked} move checks, "
          f"fires per detector: "
          + ", ".join(f"{k}={v}" for k, v in fires.items()))
    assert not disagreements, (
        f"{len(disagreements)} detector/checker disagreements (reported, not "
        f"fixed): {disagreements[:5]}")
