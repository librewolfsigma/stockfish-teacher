"""Structure facts (S3): changes a single move makes to material trades,
pawn structure, pins and piece placement.

Every detector here is a pure function of the position, the played move
and (for trade_quality) the engine's ALREADY-COMPUTED reply — no new
engine calls, no free-form chess claims.  Each docstring is the exact
definition; each kind has an independent checker in the cross-check, a
template, verifier support and a registry entry (see
tests/test_fact_registry.py).

Conventions: detect() receives the position AFTER the played move plus
the played move itself; the pre-move position is recovered by popping the
move on a copy.  side is the side that comes out WORSE (or the mover when
it is a neutral description) so is_danger_for works for the reader.
"""
from __future__ import annotations

import chess

from ..config import PIECE_VALUES
from ..types import Fact


def _reconstruct(board: chess.Board, move: chess.Move) -> chess.Board:
    """The pre-move position: copy WITH the move stack, then pop."""
    before = board.copy()
    before.pop()
    return before


def _bishop_pair(board: chess.Board, color: chess.Color) -> int:
    return sum(1 for p in board.piece_map().values()
               if p.color == color and p.piece_type == chess.BISHOP)


def _counts(board: chess.Board, color: chess.Color) -> tuple[int, int, dict]:
    """(doubled extras, isolated count, per-file pawn multiset)."""
    files: dict[int, int] = {}
    for s, p in board.piece_map().items():
        if p.piece_type == chess.PAWN and p.color == color:
            files[chess.square_file(s)] = files.get(chess.square_file(s), 0) + 1
    doubled = sum(n - 1 for n in files.values() if n > 1)
    isolated = sum(
        n for file, n in files.items()
        if not (files.get(file - 1) or files.get(file + 1)))
    return doubled, isolated, files


def trade_quality(board: chess.Board, move: chess.Move,
                  reply: chess.Move | None) -> Fact | None:
    """trade_quality (exact definition): the played move CAPTURED, and the
    reply's first move (the engine's already-computed best reply) is a
    capture BACK on the same square.  The fact records the traded pieces
    (attacker piece vs victim piece) and the bishop-pair state of both
    sides before/after the exchange: a side with two bishops before and
    at most one after has lost the pair.  side is the side that gave up
    the more valuable piece (the mover when the trade is equal) — an
    equal trade is NOT a danger and never renders win/lose."""
    before0 = _reconstruct(board, move)  # the capture must be judged on
    # the PRE-move board: on the after-board the mover's own landed piece
    # occupies the to-square and board.is_capture (which tests the square
    # against the side NOW to move) would read every quiet move as a
    # capture
    if not before0.is_capture(move) or reply is None:
        return None
    victim = chess.Board(board.fen())  # position after the played capture
    recapture_piece = victim.piece_at(reply.from_square)
    if recapture_piece is None:
        return None
    if reply.to_square != move.to_square:
        return None
    if not victim.is_capture(reply):
        return None
    before = _reconstruct(board, move)
    mover = before.turn
    attacker = before.piece_at(move.from_square)
    if attacker is None:
        return None
    victim_piece = before.piece_type_at(move.to_square)
    after2 = victim.copy(stack=False)
    after2.push(reply)
    pair_mover = _bishop_pair(before, mover) == 2 and \
        _bishop_pair(after2, mover) <= 1
    pair_opp = _bishop_pair(before, not mover) == 2 and \
        _bishop_pair(after2, not mover) <= 1
    diff = (PIECE_VALUES[attacker.piece_type]
            - PIECE_VALUES[victim_piece or attacker.piece_type])
    worse = mover if diff > 0 else (not mover if diff < 0 else mover)
    return Fact(
        kind="trade_quality", side=worse,
        squares=[move.from_square, move.to_square, reply.from_square],
        pieces=[attacker.symbol()],
        data={
            "attacker": chess.piece_name(attacker.piece_type),
            "victim": chess.piece_name(
                victim_piece or attacker.piece_type),
            "equal": diff == 0,
            "mover_pair_lost": pair_mover,
            "opp_pair_lost": pair_opp,
            "reply_san": board.san(reply),
        },
    )


def pawn_structure_change(board: chess.Board, move: chess.Move) -> Fact | None:
    """pawn_structure_change (exact definition): for the MOVER, count
    doubled pawns (files with more than one pawn; extras = files-1) and
    isolated pawns (pawns with no friendly pawn on an adjacent file)
    before and after the move; emit a fact ONLY when either count grew.
    data carries the squares/files of the newly damaged pawns.  side is
    the mover: the structure damage is theirs (a danger for the mover)."""
    before = _reconstruct(board, move)
    color = before.turn
    d_before, i_before, files_before = _counts(before, color)
    d_after, i_after, files_after = _counts(board, color)
    if d_after <= d_before and i_after <= i_before:
        return None
    new_isolated = [chess.square_name(s) for s, p in board.piece_map().items()
                    if p.piece_type == chess.PAWN and p.color == color
                    and not (files_after.get(chess.square_file(s) - 1)
                             or files_after.get(chess.square_file(s) + 1))]
    new_doubled = [chess.FILE_NAMES[f] for f, n in files_after.items()
                   if n > 1 and files_before.get(f, 0) < n]
    return Fact(
        kind="pawn_structure_change", side=color,
        squares=[move.from_square, move.to_square],
        data={
            "doubled_before": d_before, "doubled_after": d_after,
            "isolated_before": i_before, "isolated_after": i_after,
            "new_isolated": new_isolated[:2],
            "new_doubled": new_doubled[:2],
        },
    )


def pin_change(board: chess.Board, move: chess.Move) -> Fact | None:
    """pin_change (exact definition): compare ABSOLUTE pins (board.is_pinned)
    before and after the move for both sides.  Emit when (a) an own piece
    that was absolutely pinned is now unpinned (the move lifted the pin) or
    (b) an enemy piece became absolutely pinned by the move.  side: for
    (a) the freed side; for (b) the side now pinning (an opportunity).
    Both lists are in data; the fact is a danger only through
    is_danger_for's per-kind convention."""
    before = _reconstruct(board, move)
    color = before.turn
    freed = []
    for s in list(before.piece_map()):
        piece = board.piece_at(s)
        if piece is None or piece.color != color:
            continue
        if before.is_pinned(color, s) and not board.is_pinned(color, s):
            freed.append(chess.square_name(s))
    newly = []
    enemy = not color
    for s, piece in board.piece_map().items():
        if piece.color != enemy:
            continue
        if not before.is_pinned(enemy, s) and board.is_pinned(enemy, s):
            newly.append(chess.square_name(s))
    if not freed and not newly:
        return None
    side = color  # the mover benefits in both sub-cases (own pin freed,
    # or the move pins an enemy piece -- an opportunity against the enemy)
    return Fact(
        kind="pin_change", side=side,
        squares=[move.from_square, move.to_square],
        data={"freed": freed[:2], "newly_pinned": newly[:2]},
    )


def rook_on_seventh(board: chess.Board, move: chess.Move) -> Fact | None:
    """rook_on_seventh (exact definition): the played move places a rook on
    its relative 7th rank (the opponent's second rank) AND either at least
    one enemy PAWN stands on that rank (attacked by the rook) or the enemy
    king stands on the relative 8th rank.  side is the rook's owner (an
    OPPORTUNITY: is_danger_for reads it as a danger for the opponent)."""
    piece = board.piece_at(move.to_square)
    if piece is None or piece.piece_type != chess.ROOK:
        return None
    color = _reconstruct(board, move).turn
    enemy = not color
    rel = chess.square_rank(move.to_square) if color == chess.WHITE \
        else 7 - chess.square_rank(move.to_square)
    if rel != 6:
        return None
    pawns = sum(
        1 for s, p in board.piece_map().items()
        if p.piece_type == chess.PAWN and p.color == enemy
        and chess.square_rank(s) == chess.square_rank(move.to_square)
        and s in board.attacks(move.to_square))
    king = board.king(enemy)
    king_eighth = king is not None and (
        chess.square_rank(king) == (7 if color == chess.WHITE else 0))
    if pawns < 1 and not king_eighth:
        return None
    return Fact(
        kind="rook_on_seventh", side=color, squares=[move.to_square],
        data={"pawns": pawns, "king_on_eighth": king_eighth},
    )


def doubled_rooks(board: chess.Board, move: chess.Move) -> Fact | None:
    """doubled_rooks (exact definition): after the move, two rooks of the
    MOVER share a file or a rank with no piece of either colour between
    them.  side is the mover (an opportunity for the rooks' owner)."""
    piece = board.piece_at(move.to_square)
    if piece is None or piece.piece_type != chess.ROOK:
        return None
    color = _reconstruct(board, move).turn
    rooks = [s for s, p in board.piece_map().items()
             if p.piece_type == chess.ROOK and p.color == color]
    if len(rooks) < 2:
        return None
    for a in rooks:
        for b in rooks:
            if a >= b:
                continue
            shared = ("file" if chess.square_file(a) == chess.square_file(b)
                      else "rank" if chess.square_rank(a)
                      == chess.square_rank(b) else None)
            if shared is None:
                continue
            between = chess.SquareSet(chess.between(a, b))
            if any(board.piece_at(s) is not None for s in between):
                continue  # something stands between the rooks
            line = (chess.FILE_NAMES[chess.square_file(a)]
                    if shared == "file" else str(chess.square_rank(a) + 1))
            return Fact(
                kind="doubled_rooks", side=color,
                squares=[a, b],
                data={"line_kind": shared, "line": line},
            )
    return None


def long_diagonal_bishop(board: chess.Board, move: chess.Move) -> Fact | None:
    """long_diagonal_bishop (exact definition): the played move places a
    bishop on the a1-h8 or a8-h1 long diagonal AND the bishop attacks at
    least 5 squares ALONG that diagonal AND no own pawn stands anywhere on
    the diagonal between the bishop and its ends.  side is the mover (an
    opportunity)."""
    piece = board.piece_at(move.to_square)
    if piece is None or piece.piece_type != chess.BISHOP:
        return None
    color = _reconstruct(board, move).turn
    f = chess.square_file(move.to_square)
    r = chess.square_rank(move.to_square)
    if f == r:
        diag, directions = "a1-h8", ((-1, -1), (1, 1))
    elif f + r == 7:
        diag, directions = "a8-h1", ((-1, 1), (1, -1))
    else:
        return None  # not on a long diagonal
    along = 0
    for df, dr in directions:
        nf, nr = f + df, r + dr
        while 0 <= nf <= 7 and 0 <= nr <= 7:
            s = chess.square(nf, nr)
            if s in board.attacks(move.to_square):
                along += 1
            p = board.piece_at(s)
            if (p is not None and p.piece_type == chess.PAWN
                    and p.color == color):
                return None  # own pawn stands on the diagonal
            nf, nr = nf + df, nr + dr
    if along < 5:
        return None
    return Fact(
        kind="long_diagonal_bishop", side=color, squares=[move.to_square],
        data={"diagonal": diag, "attacked": along},
    )




def blocked_own_bishop(board: chess.Board, move: chess.Move) -> Fact | None:
    """blocked_own_bishop (exact definition): a NON-capturing pawn move
    that places a pawn on a square that lies on an own bishop's diagonal
    with no piece between bishop and pawn (the pawn becomes the bishop's
    first blocker) AND the bishop had an open diagonal there before the
    move.  side is the mover: blocking your own bishop is a harm."""
    piece = board.piece_at(move.to_square)
    if piece is None or piece.piece_type != chess.PAWN:
        return None
    color = _reconstruct(board, move).turn
    before = _reconstruct(board, move)
    if before.piece_type_at(move.to_square) is not None:
        return None  # not a pawn advance to an empty square
    for s, p in board.piece_map().items():
        if p.piece_type != chess.BISHOP or p.color != color:
            continue
        if move.to_square not in board.attacks(s):
            continue  # the bishop does not attack the pawn's square
        # first blocker from the bishop toward the pawn?
        blocked_now = False
        for t in chess.SquareSet(chess.between(s, move.to_square)):
            if board.piece_at(t) is not None:
                blocked_now = False
                break
            blocked_now = True
        if not blocked_now and chess.SquareSet(chess.between(s, move.to_square)):
            continue
        was_open = all(before.piece_at(t) is None
                       for t in chess.SquareSet(chess.between(s, move.to_square)))
        if was_open:
            return Fact(
                kind="blocked_own_bishop", side=color,
                squares=[move.to_square, s],
                data={"pawn": chess.square_name(move.to_square),
                      "bishop": chess.square_name(s)},
            )
    return None


def edge_retreat(board: chess.Board, move: chess.Move) -> Fact | None:
    """edge_retreat (exact definition): a non-capture move of a piece
    (not king, not pawn) from a central file (c..f) to an edge file (a or
    h) where the piece was NOT attacked before the move — a voluntary
    tempo loss to the rim.  side is the mover (a harm for the mover)."""
    color = _reconstruct(board, move).turn
    before = _reconstruct(board, move)
    if before.is_capture(move):  # judged on the PRE-move board (see
        return None              # trade_quality's after-board trap)
    piece = before.piece_type_at(move.from_square)
    if piece is None or piece in (chess.KING, chess.PAWN):
        return None
    f_from = chess.square_file(move.from_square)
    f_to = chess.square_file(move.to_square)
    if not (2 <= f_from <= 5):
        return None
    if f_to not in (0, 7):
        return None
    if before.is_attacked_by(not color, move.from_square):
        return None  # a forced retreat, not a voluntary rim trip
    return Fact(
        kind="edge_retreat", side=color,
        squares=[move.from_square, move.to_square],
        data={"piece": chess.piece_name(piece),
              "from": chess.square_name(move.from_square),
              "to": chess.square_name(move.to_square)},
    )


def outpost(board: chess.Board, move: chess.Move) -> Fact | None:
    """outpost (exact definition): a NON-capturing KNIGHT move that lands
    on a square in the enemy half (from the mover's side: ranks 5-6 for
    White, ranks 3-4 for Black) where the square is attacked by at least
    one own pawn and by NO enemy pawn (an enemy pawn can never kick the
    knight away).  side is the mover: a permanent home for the piece."""
    before = _reconstruct(board, move)
    color = before.turn
    if before.is_capture(move):
        return None
    piece = board.piece_at(move.to_square)
    if (piece is None or piece.piece_type != chess.KNIGHT
            or piece.color != color):
        return None
    rank = chess.square_rank(move.to_square)
    if color == chess.WHITE and rank not in (4, 5):
        return None
    if color == chess.BLACK and rank not in (2, 3):
        return None
    shielded = any(p.piece_type == chess.PAWN and p.color == color
                   and move.to_square in board.attacks(s)
                   for s, p in board.piece_map().items())
    if not shielded:
        return None
    kicked = any(p.piece_type == chess.PAWN and p.color != color
                 and move.to_square in board.attacks(s)
                 for s, p in board.piece_map().items())
    if kicked:
        return None
    return Fact(
        kind="knight_outpost", side=color,
        squares=[move.from_square, move.to_square],
        data={"piece": "knight",
              "from": chess.square_name(move.from_square),
              "to": chess.square_name(move.to_square)},
    )


_BIG_CENTER = (chess.D4, chess.E4, chess.D5, chess.E5)


def centralization(board: chess.Board, move: chess.Move) -> Fact | None:
    """centralization (exact definition): a NON-capturing move of a piece
    (not king, not pawn) from a square OUTSIDE the central 4x4 block
    (files c..f, ranks 3..6) to one of the four big-centre squares
    (d4, e4, d5, e5).  side is the mover: the piece reaches the centre."""
    before = _reconstruct(board, move)
    color = before.turn
    if before.is_capture(move):
        return None
    piece = board.piece_at(move.to_square)
    if (piece is None or piece.color != color
            or piece.piece_type in (chess.KING, chess.PAWN)):
        return None
    if move.to_square not in _BIG_CENTER:
        return None
    f_from = chess.square_file(move.from_square)
    r_from = chess.square_rank(move.from_square)
    if 2 <= f_from <= 5 and 2 <= r_from <= 5:
        return None  # already in the central block
    if before.piece_type_at(move.from_square) != piece.piece_type:
        return None
    return Fact(
        kind="centralization", side=color,
        squares=[move.from_square, move.to_square],
        data={"piece": chess.piece_name(piece.piece_type),
              "from": chess.square_name(move.from_square),
              "to": chess.square_name(move.to_square)},
    )


def rook_to_open_file(board: chess.Board, move: chess.Move) -> Fact | None:
    """rook_to_open_file (exact definition): a NON-capturing ROOK move
    along its own file (same file, different rank) to an empty square on
    a file that holds NO pawns of either colour after the move (a fully
    open file).  side is the mover: the rook owns the open file."""
    before = _reconstruct(board, move)
    color = before.turn
    if before.is_capture(move):
        return None
    piece = board.piece_at(move.to_square)
    if (piece is None or piece.piece_type != chess.ROOK
            or piece.color != color):
        return None
    if chess.square_file(move.from_square) != chess.square_file(move.to_square):
        return None
    for s, p in board.piece_map().items():
        if (p.piece_type == chess.PAWN
                and chess.square_file(s) == chess.square_file(move.to_square)):
            return None  # the file is not open
    return Fact(
        kind="rook_to_open_file", side=color,
        squares=[move.from_square, move.to_square],
        data={"from": chess.square_name(move.from_square),
              "to": chess.square_name(move.to_square),
              "file": chess.FILE_NAMES[chess.square_file(move.to_square)]},
    )


def detect(board: chess.Board, move: chess.Move,
           reply: chess.Move | None = None) -> list[Fact]:
    """All structure facts for the played move (deterministic order)."""
    out: list[Fact] = []
    for fn in (trade_quality, pawn_structure_change, pin_change,
               rook_on_seventh, doubled_rooks, long_diagonal_bishop,
               blocked_own_bishop, edge_retreat, outpost, centralization,
               rook_to_open_file):
        fact = fn(board, move) if fn is not trade_quality \
            else fn(board, move, reply)
        if fact is not None:
            out.append(fact)
    return out
