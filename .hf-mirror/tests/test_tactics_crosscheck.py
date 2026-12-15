"""Independent brute-force cross-check of the 5 tactical detectors.

Same rule as tests/test_detector_crosscheck.py (task 7, extended to the
tactical detectors per the fix-round audit): every detector gets a checker
on a DIFFERENT code path -- the checker re-derives legality with plain
python-chess primitives (legal_moves on turn-shifted copies, attackers(),
attacks_mask) and re-derives geometry with its own ray walking.  It shares
NO helper with teacher/features/tactics.py or teacher/features/lines.py
(no _capture_probe, no _capture_is_legal, no _live_defenders, no _ray_step,
no _walk, no _first_piece_beyond).  config.PIECE_VALUES is a shared
constant table, not a code path.

On 300 seeded random games, every position is run through both paths for
both colors.  The fired square/kind sets must agree exactly; per-detector
fire counts are printed, and any disagreement is REPORTED by name, FEN and
both sets (disagreements go to the maintainer -- they are never "fixed" by
bending the checker to match).
"""
from __future__ import annotations

import random

import chess

from teacher.config import PIECE_VALUES
from teacher.features.lines import detect_discovered, detect_pins, detect_skewers
from teacher.features.tactics import detect_fork, detect_hanging

SEED = 20261205
GAMES = 300
MAX_PLIES = 40

# ---------------------------------------------------------------------------
# independent ground-truth helpers (fresh code, no detector imports)


def _probe(board: chess.Board, mover: chess.Color) -> chess.Board:
    """A copy the mover can try captures on (ep cleared: it is only legal
    for the side that created it)."""
    probe = board.copy(stack=False)
    probe.ep_square = None
    probe.turn = mover
    return probe


def _move_ok(probe: chess.Board, from_sq: chess.Square,
             to_sq: chess.Square) -> bool:
    """Would from_sq->to_sq be legal for the probe's side to move?"""
    piece = probe.piece_at(from_sq)
    promo = chess.QUEEN if (
        piece is not None and piece.piece_type == chess.PAWN
        and chess.square_rank(to_sq) in (0, 7)
    ) else None
    return chess.Move(from_sq, to_sq, promotion=promo) in probe.legal_moves


def _dirs(board: chess.Board, frm: chess.Square):
    """(direction, squares) from frm to the board edge -- plain loops."""
    df, dr = chess.square_file(frm), chess.square_rank(frm)
    for ddf, ddr in ((1, 0), (-1, 0), (0, 1), (0, -1),
                     (1, 1), (1, -1), (-1, 1), (-1, -1)):
        squares = []
        f, r = df + ddf, dr + ddr
        while 0 <= f <= 7 and 0 <= r <= 7:
            squares.append(chess.square(f, r))
            f, r = f + ddf, r + ddr
        if squares:
            yield squares


def _toward(board: chess.Board, frm: chess.Square, to: chess.Square):
    """Squares from frm toward to (exclusive), then beyond to (exclusive)
    to the edge; None when frm/to are not on a shared line."""
    df = chess.square_file(to) - chess.square_file(frm)
    dr = chess.square_rank(to) - chess.square_rank(frm)
    if df and dr and abs(df) != abs(dr):
        return None
    ddf = (df > 0) - (df < 0)
    ddr = (dr > 0) - (dr < 0)
    between, beyond = [], []
    f, r = chess.square_file(frm) + ddf, chess.square_rank(frm) + ddr
    while 0 <= f <= 7 and 0 <= r <= 7:
        sq = chess.square(f, r)
        if sq == to:
            f, r = f + ddf, r + ddr
            while 0 <= f <= 7 and 0 <= r <= 7:
                beyond.append(chess.square(f, r))
                f, r = f + ddf, r + ddr
            break
        between.append(sq)
        f, r = f + ddf, r + ddr
    return between, beyond


def _first_occupied(board: chess.Board, squares) -> chess.Square | None:
    for sq in squares:
        if board.piece_at(sq) is not None:
            return sq
    return None


# ---------------------------------------------------------------------------
# the five independent checkers


def checker_hanging(board: chess.Board, side: chess.Color) -> set:
    """Squares of `side` attacked-and-undefended or attacked by a
    lower-value piece, where every attack/defence is a LEGAL move."""
    enemy = not side
    atk_probe = _probe(board, enemy)
    out: set = set()
    for sq, piece in board.piece_map().items():
        if piece.color != side or piece.piece_type == chess.KING:
            continue
        attackers = [a for a in board.attackers(enemy, sq)
                     if _move_ok(atk_probe, a, sq)]
        if not attackers:
            continue
        # a defender must have a legal recapture AFTER some legal capture
        defended = False
        for d in board.attackers(side, sq):
            for a in attackers:
                after = _probe(board, enemy)
                cap = chess.Move(a, sq, promotion=chess.QUEEN) if (
                    board.piece_at(a).piece_type == chess.PAWN
                    and chess.square_rank(sq) in (0, 7)) else chess.Move(a, sq)
                after.push(cap)
                after.turn = side
                if _move_ok(after, d, sq):
                    defended = True
                    break
            if defended:
                break
        cheapest = min(PIECE_VALUES[board.piece_at(a).piece_type]
                       for a in attackers)
        if not defended or cheapest < PIECE_VALUES[piece.piece_type]:
            out.add(sq)
    return out


def _live_defender(board: chess.Board, victim_color: chess.Color,
                   sq: chess.Square, attacker_sq: chess.Square) -> bool:
    """Can some defender of sq LEGALLY recapture after the attacker's
    capture lands?  (fresh probe code, no tactics._live_defenders reuse)"""
    for d in board.attackers(victim_color, sq):
        after = _probe(board, not victim_color)  # attacker captures first
        piece = after.piece_at(attacker_sq)
        promo = chess.QUEEN if (
            piece.piece_type == chess.PAWN
            and chess.square_rank(sq) in (0, 7)
        ) else None
        cap = chess.Move(attacker_sq, sq, promotion=promo)
        if cap not in after.legal_moves:
            continue
        after.push(cap)
        after.turn = victim_color
        if _move_ok(after, d, sq):
            return True
    return False


def checker_fork(board: chess.Board, attacker: chess.Color) -> set:
    """Squares of `attacker` pieces that legally hit 2+ enemy pieces that
    are valuable (rook or more) or have no LEGAL recapture, AND whose
    worst defended consequence survives the floor: every capturable
    target's static exchange evaluation must clear FORK_MIN_SEE_CP
    (W1.5, 2026-12-10 -- the same contract detect_fork enforces).  The
    SEE here is an INDEPENDENT implementation: iterative gain-list
    swap-off with stand-pat (closed form over the reversed gain list),
    no code shared with the detector's negamax.  A king counts when the
    forker could legally REACH its square -- probed on a copy with the
    enemy king removed (reaching it is exactly giving check)."""
    from teacher.features.tactics import FORK_MIN_SEE_CP
    enemy = not attacker
    probe = _probe(board, attacker)
    enemy_king = board.king(enemy)
    reach = None
    if enemy_king is not None:
        reach = _probe(board, attacker)
        reach.remove_piece_at(enemy_king)
    out: set = set()
    for sq, piece in board.piece_map().items():
        if piece.color != attacker or piece.piece_type == chess.KING:
            continue
        targets = 0
        capturable: list[chess.Square] = []
        for t in chess.SquareSet(board.attacks_mask(sq)):
            tp = board.piece_at(t)
            if tp is None or tp.color != enemy:
                continue
            if tp.piece_type == chess.KING:
                if reach is not None and _move_ok(reach, sq, t):
                    targets += 1
                continue
            if not _move_ok(probe, sq, t):
                continue
            capturable.append(t)
            interesting = (
                PIECE_VALUES[tp.piece_type] >= PIECE_VALUES[chess.ROOK]
                or not _live_defender(board, enemy, t, sq)
            )
            if interesting:
                targets += 1
        if targets >= 2 and capturable and all(
                _checker_see(board, chess.Move(sq, t)) >= FORK_MIN_SEE_CP
                for t in capturable):
            out.add(sq)
    return out


def _checker_see(board: chess.Board, move: chess.Move) -> int:
    """Independent static exchange evaluation (see checker_fork)."""
    sq = move.to_square
    victim = board.piece_type_at(sq)
    if victim is None:
        return 0
    gains = [PIECE_VALUES[victim]]
    b = board.copy(stack=False)
    b.push(move)
    while True:
        caps = [m for m in b.legal_moves if m.to_square == sq
                and b.piece_type_at(sq) is not None]
        if not caps:
            break
        cap = min(caps, key=lambda m: PIECE_VALUES[b.piece_type_at(
            m.from_square)])
        gains.append(PIECE_VALUES[b.piece_type_at(sq)])
        b.push(cap)
    score = 0
    for g in reversed(gains[1:]):
        score = max(0, g - score)
    return gains[0] - score


def checker_pins(board: chess.Board, pinned_side: chess.Color) -> set:
    """{(kind, square)}: absolute pins via python-chess; relative pins as
    own ray walking + a legal attacker capture."""
    enemy = not pinned_side
    probe = _probe(board, enemy)
    out: set = set()
    for sq, piece in board.piece_map().items():
        if piece.color != pinned_side or piece.piece_type == chess.KING:
            continue
        if board.is_pinned(pinned_side, sq):
            out.add(("pin_absolute", sq))
            continue
        for from_sq in board.attackers(enemy, sq):
            if board.piece_at(from_sq).piece_type not in (
                    chess.BISHOP, chess.ROOK, chess.QUEEN):
                continue
            if not _move_ok(probe, from_sq, sq):
                continue  # a pinned attacker cannot capture: no real pin
            rays = _toward(board, from_sq, sq)
            if rays is None:
                continue
            _, beyond = rays
            behind_sq = _first_occupied(board, beyond)
            if behind_sq is None:
                continue
            behind = board.piece_at(behind_sq)
            if behind.color != pinned_side or behind.piece_type == chess.KING:
                continue
            if PIECE_VALUES[behind.piece_type] > PIECE_VALUES[piece.piece_type]:
                out.add(("pin_relative", sq))
    return out


def checker_skewers(board: chess.Board, victim_side: chess.Color) -> set:
    """Front squares of enemy sliders legally hitting a victim piece with a
    victim piece behind on the same ray, front at least as valuable."""
    enemy = not victim_side
    probe = _probe(board, enemy)
    out: set = set()
    for from_sq, ap in board.piece_map().items():
        if ap.color != enemy or ap.piece_type not in (
                chess.BISHOP, chess.ROOK, chess.QUEEN):
            continue
        for t in chess.SquareSet(board.attacks_mask(from_sq)):
            front = board.piece_at(t)
            if front is None or front.color != victim_side:
                continue
            if not _move_ok(probe, from_sq, t):
                continue  # a pinned slider threatens nothing
            rays = _toward(board, from_sq, t)
            if rays is None:
                continue
            _, beyond = rays
            back_sq = _first_occupied(board, beyond)
            if back_sq is None:
                continue
            back = board.piece_at(back_sq)
            if back.color != victim_side:
                continue
            if PIECE_VALUES[front.piece_type] >= PIECE_VALUES[back.piece_type]:
                out.add(t)
    return out


def checker_discovered(board: chess.Board, attacker: chess.Color) -> set:
    """Slider squares with exactly one own masker between them and an
    enemy target worth uncovering, where the masker is not pinned."""
    enemy = not attacker
    out: set = set()
    for slider_sq, slider in board.piece_map().items():
        if slider.color != attacker or slider.piece_type not in (
                chess.BISHOP, chess.ROOK, chess.QUEEN):
            continue
        for dirs in _dirs(board, slider_sq):
            blocker_sq = _first_occupied(board, dirs)
            if blocker_sq is None:
                continue
            # first occupied square on this ray must be the own masker,
            # then the target further out along the SAME ray
            if board.piece_at(blocker_sq).color != attacker:
                continue
            rest = dirs[dirs.index(blocker_sq) + 1:]
            target_sq = _first_occupied(board, rest)
            if target_sq is None:
                continue
            tp = board.piece_at(target_sq)
            if tp.color != enemy:
                continue
            straight = chess.square_file(blocker_sq) == chess.square_file(slider_sq) \
                or chess.square_rank(blocker_sq) == chess.square_rank(slider_sq)
            if slider.piece_type == chess.ROOK and not straight:
                continue
            if slider.piece_type == chess.BISHOP and straight:
                continue
            worth_it = (
                tp.piece_type == chess.KING
                or PIECE_VALUES[tp.piece_type] > PIECE_VALUES[slider.piece_type]
                or not board.attackers(enemy, target_sq)
            )
            if not worth_it:
                continue
            if board.is_pinned(attacker, blocker_sq):
                continue  # the masker can never legally move
            out.add(slider_sq)
    return out


# ---------------------------------------------------------------------------
# the cross-check itself


def _positions():
    random.seed(SEED)
    for _ in range(GAMES):
        board = chess.Board()
        for _ply in range(MAX_PLIES):
            yield board
            if board.is_game_over():
                break
            board.push(random.choice(list(board.legal_moves)))


def test_tactical_detectors_match_independent_checkers() -> None:
    counts = {"hanging": 0, "fork": 0, "pins": 0,
              "skewer": 0, "discovered_attack": 0}
    disagreements: list[str] = []
    checked = 0
    for board in _positions():
        fen = board.fen()
        for color in (chess.WHITE, chess.BLACK):
            pairs = (
                ("hanging", detect_hanging(board, color),
                 checker_hanging(board, color), lambda f: f.squares[0]),
                ("fork", detect_fork(board, color),
                 checker_fork(board, color), lambda f: f.squares[0]),
                ("pins", detect_pins(board, color),
                 checker_pins(board, color),
                 lambda f: (f.kind, f.squares[0])),
                ("skewer", detect_skewers(board, color),
                 checker_skewers(board, color), lambda f: f.squares[0]),
                ("discovered_attack", detect_discovered(board, color),
                 checker_discovered(board, color), lambda f: f.squares[0]),
            )
            for name, facts, expected, key_of in pairs:
                got = {key_of(f) for f in facts}
                counts[name] += len(got)
                checked += 1
                if got != expected:
                    disagreements.append(
                        f"{name} ({'WHITE' if color else 'BLACK'}) {fen}\n"
                        f"  detector: {sorted(got, key=str)}\n"
                        f"  checker:  {sorted(expected, key=str)}")
    print(f"positions cross-checked: {checked} detector runs "
          f"(seed {SEED}, {GAMES} games)")
    print("fires:", counts)
    for d in disagreements[:10]:
        print("DISAGREEMENT", d)
    if len(disagreements) > 10:
        print(f"... {len(disagreements) - 10} more disagreements")
    assert not disagreements, \
        f"{len(disagreements)} detector/checker disagreements (see output)"
