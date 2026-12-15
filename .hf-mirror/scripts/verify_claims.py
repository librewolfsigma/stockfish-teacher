#!/usr/bin/env python3
"""P6.1 claim verifier: replay EVERY printed Fact and re-derive it.

Reviews the benchmark games + N seeded random games (default 30), then
re-derives every Fact with independent probes from the stored FEN (no
teacher.features reuse) and prints "unverifiable facts: N" (target 0);
exit 1 on any unverifiable claim.  Mate FLAGS are checked for
self-consistency (forced mate for the mover at win% 100).  Replaces the
Phase-2 one-off harness of the same name.
"""
from __future__ import annotations

import argparse
import re
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))  # the P3 checkers live there

import chess  # noqa: E402

from teacher.classify import line_win_percent  # noqa: E402
from teacher.config import (  # noqa: E402
    OUTPOST_MIN_RELATIVE_RANK,
    PIECE_VALUES,
    REVIEW_TIME_S,
)
from teacher.engine import Engine  # noqa: E402
from teacher.explain import review_pgn_all  # noqa: E402

# independent checkers from the P3 cross-checks (different code paths from
# the detectors, already validated over 300 seeded games): the verifier
# reuses them so it re-derives the SAME claim independently, rather than
# re-inventing a weaker approximation of it
from test_tactics_crosscheck import (  # noqa: E402
    checker_discovered,
    checker_fork,
    checker_hanging,
    checker_pins,
    checker_skewers,
)
from test_tactics_crosscheck2 import (  # noqa: E402
    checker_back_rank,
    checker_mate_in_1,
    checker_mate_threat,
    checker_trapped,
)

SEED = 20261206


def _balance(board: chess.Board, color: chess.Color) -> int:
    return sum(PIECE_VALUES[p.piece_type] for p in board.piece_map().values()
               if p.color == color and p.piece_type != chess.KING)


def _attacks(board: chess.Board, from_sq: chess.Square,
             to_sq: chess.Square, piece_type: chess.PieceType) -> bool:
    """Does `piece_type` standing on from_sq attack to_sq on this board?"""
    if piece_type in (chess.KNIGHT, chess.KING):
        return to_sq in board.attacks(from_sq)
    probe = board.copy(stack=False)
    probe.set_piece_at(from_sq, chess.Piece(piece_type, chess.WHITE))
    return to_sq in probe.attacks(from_sq)


def _passed(board: chess.Board, side: chess.Color,
            square: chess.Square) -> bool:
    piece = board.piece_at(square)
    if piece is None or piece.piece_type != chess.PAWN or piece.color != side:
        return False
    file = chess.square_file(square)
    rank = chess.square_rank(square)
    direction = 1 if side == chess.WHITE else -1
    return not any(
        p.piece_type == chess.PAWN and p.color != side
        and abs(chess.square_file(s) - file) <= 1
        and (chess.square_rank(s) - rank) * direction > 0
        for s, p in board.piece_map().items())


_REPLY_PROMO = re.compile(r"=([QRBN])\b")


def _played_move(fact, pre_board: chess.Board,
                 board: chess.Board) -> chess.Move:
    """The played move re-derived from the fact's squares, promotion
    recovered exactly: the piece that LANDED on the to-square (the
    after-board's piece there) is the promotion piece -- any other
    choice reaches a DIFFERENT board (unlike pawn-structure counting,
    where every promotion piece counts the same).  A move that still
    does not replay is returned as-is so the caller's legality check
    reports the truth ("bad")."""
    played = chess.Move(fact.squares[0], fact.squares[1])
    if played in pre_board.legal_moves:
        return played
    if chess.square_rank(fact.squares[1]) in (0, 7):
        landed = board.piece_type_at(fact.squares[1])
        if landed is not None and landed != chess.PAWN:
            candidate = chess.Move(fact.squares[0], fact.squares[1],
                                   promotion=landed)
            if candidate in pre_board.legal_moves:
                return candidate
    return played


def _v_counts(board: chess.Board, color: chess.Color) -> tuple[int, int]:
    """(doubled extras, isolated pawns) — independent re-derivation."""
    files: dict[int, int] = {}
    for s, p in board.piece_map().items():
        if p.piece_type == chess.PAWN and p.color == color:
            files[chess.square_file(s)] = files.get(chess.square_file(s), 0) + 1
    doubled = sum(n - 1 for n in files.values() if n > 1)
    isolated = sum(n for f, n in files.items()
                   if not (files.get(f - 1) or files.get(f + 1)))
    return doubled, isolated


def verify(fact, board: chess.Board, pre_board: chess.Board | None = None) -> str:
    """'ok' | 'bad' | 'partial' — re-derive the claim from the fact's own
    position (the board AFTER the played move); pre_board (the entry's
    fen_before position) lets pre-move-dependent facts fully re-derive."""
    enemy = not fact.side
    d = fact.data
    sq0 = fact.squares[0] if fact.squares else None
    if fact.kind == "material_balance":
        return "ok" if d["white_minus_black"] == (_balance(board, chess.WHITE)
                                                  - _balance(board, chess.BLACK)) else "bad"
    if fact.kind == "material_change":
        base = chess.Board(d["replay_fen"])
        start = _balance(base, chess.WHITE) - _balance(base, chess.BLACK)
        replayed = base.copy(stack=False)
        for move in fact.evidence:
            replayed.push(move)
        delta = (_balance(replayed, chess.WHITE)
                 - _balance(replayed, chess.BLACK)) - start
        return "ok" if delta == d["delta_white_minus_black"] else "bad"
    if fact.kind == "hanging":
        return ("ok" if sq0 in checker_hanging(board, fact.side) else "bad")
    if fact.kind == "fork":
        return ("ok" if sq0 in checker_fork(board, fact.side) else "bad")
    if fact.kind == "mate_in_1":
        return ("ok" if fact.evidence[0].uci()
                in checker_mate_in_1(board) else "bad")
    if fact.kind == "mate_threat":
        return ("ok" if fact.evidence[1].uci()
                in checker_mate_threat(board) else "bad")
    if fact.kind == "trapped":
        return ("ok" if sq0 in checker_trapped(board, fact.side) else "bad")
    if fact.kind in ("pin_absolute", "pin_relative"):
        return ("ok" if (fact.kind, sq0) in checker_pins(board, fact.side)
                else "bad")
    if fact.kind == "skewer":
        return ("ok" if sq0 in checker_skewers(board, fact.side) else "bad")
    if fact.kind == "discovered_attack":
        return ("ok" if fact.squares[0]
                in checker_discovered(board, fact.side) else "bad")
    if fact.kind == "back_rank_weakness":
        return ("ok" if frozenset(fact.squares)
                == checker_back_rank(board, fact.side) else "bad")
    if fact.kind == "missing_pawn_shield":
        missing = [chess.parse_square(n) for n in d["missing"]]
        return ("ok" if missing and all(
            board.piece_at(s) is None or board.piece_at(s).piece_type
            != chess.PAWN or board.piece_at(s).color != fact.side
            for s in missing) else "bad")
    if fact.kind == "open_file_near_king":
        file = chess.FILE_NAMES.index(d["file"])
        own = any(p.piece_type == chess.PAWN and p.color == fact.side
                  and chess.square_file(s) == file
                  for s, p in board.piece_map().items())
        return "ok" if not own else "bad"
    if fact.kind == "passed_pawn":
        return "ok" if _passed(board, fact.side, sq0) else "bad"
    if fact.kind == "isolated_pawn":
        piece = board.piece_at(sq0)
        file = chess.square_file(sq0)
        own = {chess.square_file(s) for s, p in board.piece_map().items()
               if p.piece_type == chess.PAWN and p.color == fact.side}
        return ("ok" if piece is not None and piece.piece_type == chess.PAWN
                and not ({file - 1, file + 1} & own) else "bad")
    if fact.kind == "doubled_pawns":
        file = chess.FILE_NAMES.index(d["file"])
        count = sum(1 for s, p in board.piece_map().items()
                    if p.piece_type == chess.PAWN and p.color == fact.side
                    and chess.square_file(s) == file)
        return "ok" if count == d["count"] and count >= 2 else "bad"
    if fact.kind == "castling":
        king = board.king(fact.side)
        targets = ((chess.G1, chess.C1) if fact.side == chess.WHITE
                   else (chess.G8, chess.C8))
        return ("ok" if king in targets
                and not board.has_castling_rights(fact.side) else "bad")
    if fact.kind == "outpost":
        square = chess.parse_square(d["square"])
        piece = board.piece_at(square)
        rank = chess.square_rank(square)
        rel = rank if fact.side == chess.WHITE else 7 - rank
        if piece is None or piece.color != fact.side or not (
                OUTPOST_MIN_RELATIVE_RANK <= rel
                <= OUTPOST_MIN_RELATIVE_RANK + 2
                and board.attackers(fact.side, square) & board.pawns):
            return "bad"
        # Fix-2 criteria, re-derived from the after-position alone: no enemy
        # pawn attacks the square now, and none has a clear file-advance
        # path to its attack square (the path includes the attack square --
        # the pawn must occupy it to attack); the blocked_by evidence in
        # the entry must match the re-derived blocker set
        off = 1 if fact.side == chess.WHITE else -1
        attack_rank = rank + off
        blocked = []
        for sq, p in board.piece_map().items():
            if p.piece_type != chess.PAWN or p.color == fact.side:
                continue
            if abs(chess.square_file(sq) - chess.square_file(square)) != 1:
                continue
            pr = chess.square_rank(sq)
            if pr == attack_rank:
                return "bad"                 # attacks the square now
            if (pr - attack_rank) * off <= 0:
                continue                     # behind: marches away
            lo, hi = sorted((attack_rank, pr - off))
            path = [r for r in range(lo, hi + 1)
                    if board.piece_at(chess.square(chess.square_file(sq), r))]
            if path:
                blocked.extend(chess.square_name(r) for r in path)
            else:
                return "bad"                 # clear path: can advance
        if sorted(d.get("blocked_by", [])) != sorted(blocked):
            return "bad"
        return "ok"
    if fact.kind == "rook_open_file":
        file = chess.FILE_NAMES.index(d["file"])
        own = any(p.piece_type == chess.PAWN and p.color == fact.side
                  and chess.square_file(s) == file
                  for s, p in board.piece_map().items())
        return "ok" if not own else "bad"
    if fact.kind in ("passed_pawn_push", "passed_pawn_push_created"):
        square = chess.parse_square(d["square"])
        rel = (chess.square_rank(square) if fact.side == chess.WHITE
               else 7 - chess.square_rank(square))
        return ("ok" if _passed(board, fact.side, square) and rel >= 5
                else "bad")
    if fact.kind == "promotion":
        square = chess.parse_square(d["square"])
        piece = board.piece_at(square)
        return ("ok" if piece is not None and piece.color == fact.side
                and piece.piece_type == chess.QUEEN
                and chess.square_rank(square) in (0, 7) else "bad")
    if fact.kind in ("pawn_lever_one", "pawn_lever_many"):
        targets = [chess.parse_square(t) for t in d["target_squares"]]
        return ("ok" if targets and all(
            (p := board.piece_at(t)) is not None and p.color == enemy
            and p.piece_type == chess.PAWN for t in targets) else "bad")
    if fact.kind == "development":
        from_sq = chess.parse_square(d["from_square"])
        piece = board.piece_at(sq0)
        home_rank = 0 if piece is not None and piece.color == chess.WHITE else 7
        return ("ok" if piece is not None and piece.color == fact.side
                and chess.square_rank(from_sq) == home_rank else "bad")
    if fact.kind == "mobility_gain":
        if pre_board is None or len(fact.squares) < 2:
            return "partial"
        from_sq, to_sq = fact.squares[0], fact.squares[1]
        piece = board.piece_at(to_sq)
        if piece is None or piece.color != fact.side:
            return "bad"
        if d.get("metric") == "legal":
            # current metric (verdict remediation item 1): LEGAL destination
            # squares for the mover; the after-count needs the turn flipped
            # back to the mover so pins and checks keep constraining it
            def _legal(board_, square):
                p = board_.piece_at(square)
                if p is None or p.color != fact.side:
                    return 0
                if board_.turn != fact.side:
                    board_ = board_.copy(stack=False)
                    board_.turn = fact.side
                return sum(1 for m in board_.legal_moves
                           if m.from_square == square)
            before_count = _legal(pre_board, from_sq)
            after_count = _legal(board, to_sq)
        else:
            # legacy entries (no metric field): the original attack-based
            # metric, kept verbatim so stored history stays verifiable
            before_count = chess.popcount(
                pre_board.attacks_mask(from_sq)
                & ~pre_board.occupied_co[fact.side])
            after_count = chess.popcount(
                board.attacks_mask(to_sq) & ~board.occupied_co[fact.side])
        from teacher.config import MOBILITY_GAIN_MIN
        return ("ok" if before_count == d["before"]
                and after_count == d["after"]
                and after_count - before_count >= MOBILITY_GAIN_MIN else "bad")
    if fact.kind == "king_activity":
        if pre_board is None:
            return "partial"
        king = pre_board.king(fact.side)
        if king is None or chess.parse_square(d["from_square"]) != king:
            return "bad"
        from teacher.config import KING_ACTIVITY_CENTRE_SQUARES
        centre = [chess.parse_square(n) for n in KING_ACTIVITY_CENTRE_SQUARES]
        dist_before = min(chess.square_distance(king, s) for s in centre)
        king_after = board.king(fact.side)
        dist_after = min(chess.square_distance(king_after, s) for s in centre)
        return ("ok" if dist_before == d["before"] and dist_after == d["after"]
                and dist_after < dist_before else "bad")
    if fact.kind == "trade_quality":
        # squares = [attacker_from, capture_square, recapturer_from]; the
        # moves are re-derived from them (the fact carries no SAN text)
        if pre_board is None or len(fact.squares) < 3:
            return "partial"
        played = _played_move(fact, pre_board, board)
        reply = chess.Move(fact.squares[2], fact.squares[1])
        mover = pre_board.turn
        if played not in pre_board.legal_moves \
                or not pre_board.is_capture(played):
            return "bad"
        after_cap = pre_board.copy(stack=False)
        after_cap.push(played)
        if reply not in after_cap.legal_moves \
                and fact.data.get("reply_san"):
            # the REPLY can be a promotion capture (black ...Rhxg8 met by
            # hxg8=Q): the exact promotion piece is in the fact's own
            # reply_san ("hxg8=Q") -- replay it exactly, never guess a
            # promotion piece (a different one reaches a different board)
            m = _REPLY_PROMO.search(fact.data["reply_san"])
            if m:
                reply = chess.Move(
                    fact.squares[2], fact.squares[1],
                    promotion=chess.Piece.from_symbol(m.group(1)).piece_type)
        if reply not in after_cap.legal_moves:
            return "bad"
        after_reply = after_cap.copy(stack=False)
        after_reply.push(reply)
        pair_m = sum(1 for p in pre_board.piece_map().values()
                     if p.color == mover and p.piece_type == chess.BISHOP)
        pair_after = sum(1 for p in after_reply.piece_map().values()
                         if p.color == mover and p.piece_type == chess.BISHOP)
        return ("ok" if d["mover_pair_lost"]
                == (pair_m == 2 and pair_after <= 1) else "bad")
    if fact.kind == "pawn_structure_change":
        if pre_board is None or len(fact.squares) < 2:
            return "partial"
        played = chess.Move(fact.squares[0], fact.squares[1])
        if played not in pre_board.legal_moves \
                and chess.square_rank(fact.squares[1]) in (0, 7):
            # promotion capture (e.g. cxb8=B): every promotion piece is
            # equally legal here; any one of them reaches the same board
            played = chess.Move(fact.squares[0], fact.squares[1],
                                promotion=chess.QUEEN)
        if played not in pre_board.legal_moves:
            return "bad"
        after = pre_board.copy(stack=False)
        after.push(played)
        mover = pre_board.turn
        d_b, i_b = _v_counts(pre_board, mover)
        # the after-board's turn has flipped: count the MOVER's pawns,
        # not the side now to move
        d_a, i_a = _v_counts(after, mover)
        return ("ok" if (d_a > d_b or i_a > i_b)
                and (d["new_doubled"] or d["new_isolated"]) else "bad")
    if fact.kind == "pin_change":
        if pre_board is None or len(fact.squares) < 2:
            return "partial"
        played = _played_move(fact, pre_board, board)
        if played not in pre_board.legal_moves:
            return "bad"
        after = pre_board.copy(stack=False)
        after.push(played)
        newly = [chess.square_name(s) for s, p in after.piece_map().items()
                 if p.color != pre_board.turn
                 and not pre_board.is_pinned(not pre_board.turn, s)
                 and after.is_pinned(not pre_board.turn, s)]
        freed = [chess.square_name(s) for s in pre_board.piece_map()
                 if (p := pre_board.piece_at(s)) and p.color == pre_board.turn
                 and pre_board.is_pinned(pre_board.turn, s)
                 and not after.is_pinned(pre_board.turn, s)]
        return ("ok" if newly == d["newly_pinned"]
                and freed == d["freed"] else "bad")
    if fact.kind == "rook_on_seventh":
        square = fact.squares[0]
        piece = board.piece_at(square)
        rel = (chess.square_rank(square) if fact.side == chess.WHITE
               else 7 - chess.square_rank(square))
        enemy = not fact.side
        pawns = sum(1 for s, p in board.piece_map().items()
                    if p.piece_type == chess.PAWN and p.color == enemy
                    and chess.square_rank(s) == chess.square_rank(square)
                    and s in board.attacks(square))
        king = board.king(enemy)
        king_ok = king is not None and (
            chess.square_rank(king) == (7 if fact.side == chess.WHITE else 0))
        return ("ok" if piece is not None and piece.color == fact.side
                and piece.piece_type == chess.ROOK and rel == 6
                and pawns == d["pawns"] and king_ok == d["king_on_eighth"]
                else "bad")
    if fact.kind == "doubled_rooks":
        rooks = sorted(fact.squares)
        piece = board.piece_at(rooks[0])
        shared = ("file" if chess.square_file(rooks[0])
                  == chess.square_file(rooks[1])
                  else "rank" if chess.square_rank(rooks[0])
                  == chess.square_rank(rooks[1]) else None)
        between = chess.SquareSet(chess.between(rooks[0], rooks[1]))
        blocked = any(board.piece_at(s) for s in between)
        line = (chess.FILE_NAMES[chess.square_file(rooks[0])]
                if shared == "file" else str(chess.square_rank(rooks[0]) + 1))
        return ("ok" if piece is not None and piece.piece_type == chess.ROOK
                and shared == d["line_kind"] and line == d["line"]
                and not blocked else "bad")
    if fact.kind == "long_diagonal_bishop":
        square = fact.squares[0]
        piece = board.piece_at(square)
        f, r = chess.square_file(square), chess.square_rank(square)
        on_diag = f == r or f + r == 7
        along = sum(1 for s in board.attacks(square)
                    if (f == r and chess.square_file(s)
                        == chess.square_rank(s))
                    or (f + r == 7 and chess.square_file(s)
                        + chess.square_rank(s) == 7))
        return ("ok" if piece is not None and piece.piece_type
                == chess.BISHOP and piece.color == fact.side and on_diag
                and along == d["attacked"] and along >= 5 else "bad")
    if fact.kind == "blocked_own_bishop":
        if pre_board is None or len(fact.squares) < 2:
            return "partial"
        pawn_sq, bishop_sq = fact.squares[0], fact.squares[1]
        after_pawn = board.piece_at(pawn_sq)
        bishop = board.piece_at(bishop_sq)
        if (after_pawn is None or after_pawn.piece_type != chess.PAWN
                or after_pawn.color != fact.side or bishop is None
                or bishop.piece_type != chess.BISHOP
                or bishop.color != fact.side):
            return "bad"
        if pawn_sq not in board.attacks(bishop_sq):
            return "bad"
        between = chess.SquareSet(chess.between(bishop_sq, pawn_sq))
        if any(board.piece_at(t) for t in between):
            return "bad"  # not the first blocker
        if pre_board.piece_type_at(pawn_sq) is not None:
            return "bad"  # not a pawn advance to an empty square
        if any(pre_board.piece_at(t) for t in between):
            return "bad"  # the diagonal was already blocked
        return "ok"
    if fact.kind == "edge_retreat":
        if pre_board is None or len(fact.squares) < 2:
            return "partial"
        from_sq, to_sq = fact.squares[0], fact.squares[1]
        mover = pre_board.turn
        piece = pre_board.piece_type_at(from_sq)
        if piece is None or piece in (chess.KING, chess.PAWN):
            return "bad"
        if pre_board.is_capture(chess.Move(from_sq, to_sq)):
            return "bad"
        f_from, f_to = chess.square_file(from_sq), chess.square_file(to_sq)
        if not (2 <= f_from <= 5) or f_to not in (0, 7):
            return "bad"
        if pre_board.is_attacked_by(not mover, from_sq):
            return "bad"
        landed = board.piece_at(to_sq)
        return ("ok" if landed is not None
                and landed.piece_type == piece
                and landed.color == fact.side else "bad")
    if fact.kind == "knight_outpost":
        if pre_board is None or len(fact.squares) < 2:
            return "partial"
        from_sq, to_sq = fact.squares[0], fact.squares[1]
        mover = pre_board.turn
        piece = board.piece_at(to_sq)
        if (piece is None or piece.piece_type != chess.KNIGHT
                or piece.color != fact.side):
            return "bad"
        if pre_board.is_capture(chess.Move(from_sq, to_sq)):
            return "bad"
        rank = chess.square_rank(to_sq)
        if fact.side == chess.WHITE and rank not in (4, 5):
            return "bad"
        if fact.side == chess.BLACK and rank not in (2, 3):
            return "bad"
        shielded = any(p.piece_type == chess.PAWN and p.color == fact.side
                       and to_sq in board.attacks(s)
                       for s, p in board.piece_map().items())
        kicked = any(p.piece_type == chess.PAWN and p.color != fact.side
                     and to_sq in board.attacks(s)
                     for s, p in board.piece_map().items())
        return "ok" if (shielded and not kicked) else "bad"
    if fact.kind == "centralization":
        if pre_board is None or len(fact.squares) < 2:
            return "partial"
        from_sq, to_sq = fact.squares[0], fact.squares[1]
        piece = board.piece_at(to_sq)
        if (piece is None or piece.color != fact.side
                or piece.piece_type in (chess.KING, chess.PAWN)):
            return "bad"
        if to_sq not in (chess.D4, chess.E4, chess.D5, chess.E5):
            return "bad"
        if pre_board.is_capture(chess.Move(from_sq, to_sq)):
            return "bad"
        if (2 <= chess.square_file(from_sq) <= 5
                and 2 <= chess.square_rank(from_sq) <= 5):
            return "bad"  # already in the central block
        if pre_board.piece_type_at(from_sq) != piece.piece_type:
            return "bad"
        return "ok"
    if fact.kind == "rook_to_open_file":
        if pre_board is None or len(fact.squares) < 2:
            return "partial"
        from_sq, to_sq = fact.squares[0], fact.squares[1]
        piece = board.piece_at(to_sq)
        if (piece is None or piece.piece_type != chess.ROOK
                or piece.color != fact.side):
            return "bad"
        if pre_board.is_capture(chess.Move(from_sq, to_sq)):
            return "bad"
        if chess.square_file(from_sq) != chess.square_file(to_sq):
            return "bad"
        if any(p.piece_type == chess.PAWN
               and chess.square_file(s) == chess.square_file(to_sq)
               for s, p in board.piece_map().items()):
            return "bad"
        return "ok"
    return "partial"


def _seeded_games(count: int) -> list[str]:
    """N seeded random-play legal games as PGN text (deterministic)."""
    random.seed(SEED)
    games = []
    for index in range(count):
        board = chess.Board()
        sans: list[str] = []
        while not board.is_game_over() and len(sans) < 100:
            san = board.san(random.choice(list(board.legal_moves)))
            sans.append(san)
            board.push_san(san)
        if len(sans) < 10:
            continue
        parts: list[str] = []
        for i, san in enumerate(sans):
            if i % 2 == 0:
                parts.append(f"{i // 2 + 1}.")
            parts.append(san)
        games.append(f'[Event "seeded-{index}"]\n[Result "*"]\n\n'
                     f"{' '.join(parts)} *\n")
    return games


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=30,
                        help="seeded random games to review (CI uses fewer)")
    args = parser.parse_args()

    import benchmark_review

    specs = list(benchmark_review.GAMES) + [
        {"name": f"seeded-{i}", "moves": text}
        for i, text in enumerate(_seeded_games(args.games))]
    verified: dict[str, int] = {}
    bad: list[str] = []
    partial: list[str] = []
    total_facts = 0
    flag_checks = 0

    with Engine() as engine:
        print(f"engine identity: {engine.identity()}, review time "
              f"{REVIEW_TIME_S}s, games: {len(specs)}")
        for spec in specs:
            entries = review_pgn_all(spec["moves"], engine,
                                     time_s=REVIEW_TIME_S)[0]
            for entry in entries:
                board = chess.Board(entry.fen_after)
                for fact in entry.facts:
                    total_facts += 1
                    verdict = verify(fact, board,
                                     pre_board=chess.Board(entry.fen_before))
                    if verdict == "ok":
                        verified[fact.kind] = verified.get(fact.kind, 0) + 1
                    elif verdict == "bad":
                        bad.append(f"{spec['name']}: {entry.san} "
                                   f"{fact.kind} @ {entry.fen_after}")
                    else:
                        partial.append(fact.kind)
                if entry.classification.missed_mate:
                    flag_checks += 1
                    line = entry.best_line_before
                    mover = entry.color
                    ok = (line is not None and line.mate is not None
                          and (line.mate > 0) == (mover == chess.WHITE)
                          and line_win_percent(line, mover) == 100.0)
                    if not ok:
                        bad.append(f"{spec['name']}: {entry.san} "
                                   f"missed_mate flag inconsistent")

    print(f"\nfacts checked: {total_facts} "
          f"(mate flags self-consistency: {flag_checks})")
    for kind in sorted(verified):
        print(f"  {kind}: {verified[kind]} verified")
    print(f"partial (pre-move number not stored): {len(partial)}")
    if bad:
        print("\nUNVERIFIABLE / WRONG (first 10):")
        for line in bad[:10]:
            print(f"  - {line}")
    print(f"\nunverifiable facts: {len(bad)} (target 0)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
