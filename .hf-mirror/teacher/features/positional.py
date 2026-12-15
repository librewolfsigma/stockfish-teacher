"""Verified positional reasons for quiet moves.

The "Better:" line used to fall back to "it is the engine's top choice"
whenever the best move is not a mate, capture, save or fork.  This module
adds VERIFIED POSITIONAL reasons: eight detectors, each a pure function of
(board, move) with no engine and no randomness, each returning at most one
Fact whose ``data`` records every number the claim was computed from, so
any claim can be re-derived from the board.

Definitions are the spec's, exactly ("mover" = side making the move;
"relative rank" = rank counted from the mover's own side, 1..8):
 1. development       knight/bishop off its starting square, not staying on
                      the mover's back rank
 2. castling          with the pawn count on the three files centred on the
                      king's new file, counted after the move
 3. pawn_lever        non-capturing pawn move that attacks an enemy pawn
 4. outpost           knight to relative rank 5-7, protected by a pawn,
                      not challengeable by an enemy pawn under the
                      detector's criteria (verdict remediation item 2:
                      criteria are "no enemy pawn attacks the square now"
                      and "no enemy pawn on an adjacent file has a clear
                      file-advance path to an attacking square"; pawn
                      CAPTURES are not modeled -- documented limitation)
 5. rook_open_file    rook to a file it does not already occupy, that is
                      open (no pawns) or semi-open (only enemy pawns)
 6. mobility_gain     piece gains >= MOBILITY_GAIN_MIN legal destination
                      squares from its new square compared with its old one
                      (verdict remediation item 1: LEGAL moves for the
                      mover, not geometric attack squares; the after-count
                      is generated with the turn flipped back to the mover)
 7. passed_pawn_push  pawn to a passed square on relative rank >= 5
 8. king_activity     king moves nearer the centre when no queens are left

The returned list is in the fixed priority order explain.py quotes
(castling first, king_activity last).

The passed-pawn check mirrors pawns.detect_passed (the test lives inline
in that detect function, which returns Facts, so it is mirrored here
rather than refactoring that file).
"""
from __future__ import annotations

import chess

from ..config import (
    KING_ACTIVITY_CENTRE_SQUARES,
    MOBILITY_GAIN_MIN,
    OUTPOST_MIN_RELATIVE_RANK,
    PASSED_PAWN_MIN_RELATIVE_RANK,
)
from ..types import Fact

_DEVELOPMENT_START_SQUARES = {
    chess.WHITE: (chess.B1, chess.G1, chess.C1, chess.F1),
    chess.BLACK: (chess.B8, chess.G8, chess.C8, chess.F8),
}


def _rel_rank(color: chess.Color, square: chess.Square) -> int:
    """Rank counted from the mover's own side: 1 = own back rank, 8 = last."""
    return chess.square_rank(square) + 1 if color == chess.WHITE else 8 - chess.square_rank(square)


def _name(square: chess.Square) -> str:
    return chess.square_name(square)


def _is_passed(board: chess.Board, color: chess.Color, square: chess.Square) -> bool:
    """No enemy pawn ahead of `square` on its own or an adjacent file.

    Same definition as pawns.detect_passed: an enemy pawn on a file within
    one of `square`'s file and strictly ahead in the mover's direction
    blocks the pass.
    """
    direction = 1 if color == chess.WHITE else -1
    file = chess.square_file(square)
    rank = chess.square_rank(square)
    for sq, piece in board.piece_map().items():
        if piece.piece_type != chess.PAWN or piece.color == color:
            continue
        if abs(chess.square_file(sq) - file) <= 1 and (chess.square_rank(sq) - rank) * direction > 0:
            return False
    return True


def _castling(before: chess.Board, after: chess.Board, move: chess.Move,
              color: chess.Color) -> Fact | None:
    if not before.is_castling(move):
        return None
    kingside = chess.square_file(move.to_square) > chess.square_file(move.from_square)
    new_file = chess.square_file(move.to_square)
    shield_rank = 1 if color == chess.WHITE else 6  # relative rank 2
    shield = 0
    for file in (new_file - 1, new_file, new_file + 1):
        if 0 <= file <= 7:
            sq = chess.square(file, shield_rank)
            if after.piece_type_at(sq) == chess.PAWN and after.color_at(sq) == color:
                shield += 1
    return Fact(
        kind="castling", side=color,
        squares=[move.from_square, move.to_square],
        pieces=[before.piece_at(move.from_square).symbol()],
        data={"side": "kingside" if kingside else "queenside", "shield_pawns": shield},
    )


def _outpost(before: chess.Board, after: chess.Board, move: chess.Move,
             color: chess.Color) -> Fact | None:
    if before.piece_type_at(move.from_square) != chess.KNIGHT:
        return None
    square = move.to_square
    rel_rank = _rel_rank(color, square)
    if not OUTPOST_MIN_RELATIVE_RANK <= rel_rank <= OUTPOST_MIN_RELATIVE_RANK + 2:
        return None
    # protected by one of the mover's pawns after the move
    if not (after.attackers_mask(color, square) & after.pawns):
        return None
    # not challengeable by an enemy pawn, under the detector's criteria
    # (verdict remediation item 2 -- the old rule rejected the outpost
    # whenever ANY enemy pawn stood on an adjacent file beyond the square,
    # even one blocked by pieces and unable to advance; the refined rule
    # models the pawn's file-advance path instead.  Pawn captures are NOT
    # modeled -- a capture could re-route a pawn toward the square; that
    # residual risk is a documented limitation, docs/KNOWN_LIMITS.md.)
    file = chess.square_file(square)
    rank = chess.square_rank(square)
    # offset from the outpost rank to the square an enemy pawn attacks it
    # from: one rank toward the ENEMY's own side (above for a white mover,
    # below for a black mover -- a pawn attacks diagonally forward)
    direction = 1 if color == chess.WHITE else -1
    attack_rank = rank + direction                 # pawn attacks `square`
    #                                                   from (adj. file, this)
    blocked_by: list[str] = []
    for sq, piece in after.piece_map().items():
        if piece.piece_type != chess.PAWN or piece.color == color:
            continue
        if abs(chess.square_file(sq) - file) != 1:
            continue
        pawn_rank = chess.square_rank(sq)
        delta = pawn_rank - attack_rank            # signed distance from the
        if delta == 0:                             # attack rank
            return None                            # attacks now
        if delta * direction <= 0:
            # the pawn stands on the mover's side of the square: it advances
            # AWAY from `square` and can never attack it
            continue
        # the pawn must advance |delta| ranks down its own file to REACH the
        # attack rank, and it attacks `square` only by standing on that
        # square -- so the path includes the attack square itself: a piece
        # parked there blocks the pawn exactly like any square before it
        path = [chess.square(chess.square_file(sq), pawn_rank - direction * s)
                for s in range(1, abs(delta) + 1)]
        occupied = [s for s in path if after.piece_at(s) is not None]
        if occupied:
            blocked_by.extend(_name(s) for s in sorted(occupied))
        else:
            return None                            # can advance
    return Fact(
        kind="outpost", side=color, squares=[square],
        pieces=[before.piece_at(move.from_square).symbol()],
        data={"square": _name(square),
              # evidence for the reachability model: squares occupied on
              # enemy advance paths (empty list = every relevant pawn
              # attacks now or has a clear path, or there are none)
              "blocked_by": blocked_by},
    )


def _rook_open_file(before: chess.Board, after: chess.Board, move: chess.Move,
                    color: chess.Color) -> Fact | None:
    if before.piece_type_at(move.from_square) != chess.ROOK:
        return None
    from_file = chess.square_file(move.from_square)
    to_file = chess.square_file(move.to_square)
    if from_file == to_file:
        return None
    file_pawns = after.pawns & chess.BB_FILES[to_file]
    own = sum(1 for sq in chess.scan_forward(file_pawns) if after.color_at(sq) == color)
    if own:
        return None  # a file with an own pawn reports nothing
    enemy = chess.popcount(file_pawns) - own
    state = "open" if enemy == 0 else "semi_open"
    return Fact(
        kind="rook_open_file", side=color, squares=[move.to_square],
        pieces=[before.piece_at(move.from_square).symbol()],
        data={"file": chess.FILE_NAMES[to_file], "state": state},
    )


def _passed_pawn_push(before: chess.Board, after: chess.Board, move: chess.Move,
                      color: chess.Color) -> Fact | None:
    if before.piece_type_at(move.from_square) != chess.PAWN:
        return None
    if move.promotion is not None:
        return None  # a promotion is its own fact, never a "push"
    if not _is_passed(after, color, move.to_square):
        return None
    if _rel_rank(color, move.to_square) < PASSED_PAWN_MIN_RELATIVE_RANK:
        return None
    return Fact(
        kind="passed_pawn_push", side=color, squares=[move.to_square],
        pieces=[before.piece_at(move.from_square).symbol()],
        data={"square": _name(move.to_square),
              "was_passed": _is_passed(before, color, move.from_square)},
    )


def _pawn_lever(before: chess.Board, after: chess.Board, move: chess.Move,
                color: chess.Color) -> Fact | None:
    if before.piece_type_at(move.from_square) != chess.PAWN:
        return None
    if before.is_capture(move):
        return None
    targets = sorted(chess.scan_forward(
        chess.BB_PAWN_ATTACKS[color][move.to_square]
        & after.pawns & after.occupied_co[not color]
    ))
    if not targets:
        return None
    return Fact(
        kind="pawn_lever", side=color, squares=[move.to_square, *targets],
        pieces=[before.piece_at(move.from_square).symbol()],
        data={"target_squares": [_name(t) for t in targets]},
    )


def _development(before: chess.Board, after: chess.Board, move: chess.Move,
                 color: chess.Color) -> Fact | None:
    piece = before.piece_type_at(move.from_square)
    if piece not in (chess.KNIGHT, chess.BISHOP):
        return None
    if move.from_square not in _DEVELOPMENT_START_SQUARES[color]:
        return None
    if _rel_rank(color, move.to_square) == 1:
        return None
    return Fact(
        kind="development", side=color,
        squares=[move.from_square, move.to_square],
        pieces=[before.piece_at(move.from_square).symbol()],
        data={"piece": chess.piece_name(piece),
              "from_square": _name(move.from_square),
              "to_square": _name(move.to_square)},
    )


def _legal_destinations(board: chess.Board, square: chess.Square,
                        color: chess.Color) -> int:
    """Legal destinations of the piece standing on `square` for `color`.

    When `color` is not the side to move (the after-position), the turn is
    flipped back to `color` first: the count is the mobility the piece
    would have on the mover's next turn, pins and checks included.  This
    mirrors scripts/verify_claims.py and the crosscheck checker -- the two
    independent re-derivations of the same definition.
    """
    if board.piece_at(square) is None or board.piece_at(square).color != color:
        return 0
    if board.turn != color:
        board = board.copy(stack=False)
        board.turn = color
    return sum(1 for m in board.legal_moves if m.from_square == square)


def _mobility_gain(before: chess.Board, after: chess.Board, move: chess.Move,
                   color: chess.Color) -> Fact | None:
    piece = before.piece_type_at(move.from_square)
    if piece not in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        return None
    before_count = _legal_destinations(before, move.from_square, color)
    after_count = _legal_destinations(after, move.to_square, color)
    if after_count - before_count < MOBILITY_GAIN_MIN:
        return None
    return Fact(
        kind="mobility_gain", side=color,
        squares=[move.from_square, move.to_square],
        pieces=[before.piece_at(move.from_square).symbol()],
        data={"piece": chess.piece_name(piece),
              "before": before_count, "after": after_count,
              # provenance: the counts are LEGAL destinations, so a stored
              # entry is re-derived under this rule (entries without the
              # field predate the change and keep the attacked-squares rule)
              "metric": "legal"},
    )


def _king_activity(before: chess.Board, after: chess.Board, move: chess.Move,
                   color: chess.Color) -> Fact | None:
    if before.piece_type_at(move.from_square) != chess.KING:
        return None
    if before.queens:  # any queen of either colour disables this detector
        return None
    centre = [chess.parse_square(name) for name in KING_ACTIVITY_CENTRE_SQUARES]
    dist_before = min(chess.square_distance(before.king(color), sq) for sq in centre)
    dist_after = min(chess.square_distance(after.king(color), sq) for sq in centre)
    if dist_after >= dist_before:
        return None
    return Fact(
        kind="king_activity", side=color, squares=[move.to_square],
        pieces=[before.piece_at(move.from_square).symbol()],
        data={"before": dist_before, "after": dist_after,
              # the pre-move origin: stored so the claim verifier can fully
              # re-derive both distances from the entry's two FENs
              "from_square": _name(move.from_square)},
    )


def _promotion(before: chess.Board, after: chess.Board, move: chess.Move,
               color: chess.Color) -> Fact | None:
    if move.promotion is None:
        return None
    return Fact(
        kind="promotion", side=color, squares=[move.to_square],
        pieces=[before.piece_at(move.from_square).symbol()],
        data={"square": _name(move.to_square),
              "piece": chess.piece_name(move.promotion).lower()},
    )


# Fixed priority order, also the order reasons are quoted in: promotion,
# castling, outpost, rook_open_file, passed_pawn_push, pawn_lever,
# development, mobility_gain, king_activity.
_DETECTORS = (
    _promotion,
    _castling,
    _outpost,
    _rook_open_file,
    _passed_pawn_push,
    _pawn_lever,
    _development,
    _mobility_gain,
    _king_activity,
)


def positional_reasons(board_before: chess.Board, move: chess.Move) -> list[Fact]:
    """Every verified positional claim about this move, in priority order.

    Pure function of (board, move): ``board_before`` is copied and pushed,
    never mutated.  No engine, no randomness.
    """
    board_after = board_before.copy(stack=False)
    board_after.push(move)
    color = board_before.turn
    facts: list[Fact] = []
    for detector in _DETECTORS:
        fact = detector(board_before, board_after, move, color)
        if fact is not None:
            facts.append(fact)
    return facts
