"""Move-quality labels from win-percentage swings.

The win% formula is the Lichess accuracy formula:
    win% = 50 + 50 * (2 / (1 + exp(-0.00368208 * cp)) - 1)
(https://lichess.org/page/accuracy).  We compare the win% the mover had on
the engine's best line BEFORE the move with the win% that remains AFTER the
played move; the drop decides the label.  Mate scores are handled explicitly:
a forced mate is 100% for the mating side and 0% for the mated side.

Thresholds (teacher/config.py) were aligned with Lichess's published
judgement cutoffs -- lichess-org/lila modules/tree/src/main/Advice.scala:
    winningChanceJudgements = List(
        .3 -> Advice.Judgement.Blunder,
        .2 -> Advice.Judgement.Mistake,
        .1 -> Advice.Judgement.Inaccuracy)
on the [-1, 1] winning-chances scale; win% = (1 + chances) / 2, so those
are 5 / 10 / 15 win%-points on this file's 0-100 scale:
inaccuracy >= 5, mistake >= 10, blunder >= 15.  The two tiers below the
published inaccuracy line ("best", "good") are this project's teaching
vocabulary; the "best" boundary at 3 win% is the one remaining arbitrary
value and is documented as such in config.py.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import chess

from .config import (
    BRILLIANT_MIN_DEFICIT_CP,
    BRILLIANT_OFFER_MIN_CP,
    FORCED_ALTERNATIVE_WIN_PCT,
    FORCED_PLAYED_FLOOR,
    GREAT_MARGIN_WIN_PCT,
    MISS_AFTER_CEILING,
    MISS_AFTER_FLOOR,
    MISS_WIN_FLOOR,
    PIECE_VALUES,
    TRICKY_MIN_LOSS,
    TRICKY_REPLY_GAP,
    WIN_PCT_THRESHOLDS,
)
from .types import LineEval


def cp_to_win_percent(cp: float) -> float:
    """Centipawns (from one side's POV) -> win probability in percent."""
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def line_win_percent(line: LineEval, color: chess.Color) -> float:
    """Win% of `color` along this engine line (cp/mate/wdl stored White-POV).

    The engine's own WDL estimate wins when present: it knows the
    practical draw rate in fortress and opposite-colored-bishop endings
    where the cp sigmoid overstates winning chances.  Falls back to the
    Lichess sigmoid on cp (and to exact 100/0 on mate) for lines without
    wdl (old cache entries, engines without UCI_ShowWDL)."""
    if line.wdl is not None:
        wins, draws, losses = line.wdl
        total = wins + draws + losses
        white_pct = (wins + draws / 2) / (total / 100) if total else 50.0
        return white_pct if color == chess.WHITE else 100.0 - white_pct
    if line.mate is not None:
        mover_mates = (line.mate > 0) == (color == chess.WHITE)
        return 100.0 if mover_mates else 0.0
    if line.cp is None:
        return 50.0
    cp = line.cp if color == chess.WHITE else -line.cp
    return cp_to_win_percent(cp)


@dataclass
class MoveClassification:
    """The label plus the numbers behind it, for templates to quote."""

    label: str  # best | excellent | good | inaccuracy | mistake | blunder,
    #             or an overlay: brilliant | great | book | forced |
    #             miss | tricky (apply_context_overlays re-badges)
    win_pct_before: float
    win_pct_after: float
    loss: float
    missed_mate: bool = False     # mover had a forced mate and let it slip
    walked_into_mate: bool = False  # after the move the opponent mates
    band: str = ""  # the backbone band BEFORE any overlay ("" = unknown)


def classify_move(
    played: chess.Move,
    best_line_before: LineEval,
    best_line_after: LineEval,
    color: chess.Color,
    board_after: chess.Board | None = None,
) -> MoveClassification:
    """Label `played` from the win% drop it causes for `color`."""
    before = line_win_percent(best_line_before, color)
    # the played move may itself have delivered mate — the terminal
    # after-position has no line left, which must not read as "mate missed"
    # or as a 50% neutral eval (a mated board carries no score)
    delivered_mate = board_after is not None and board_after.is_checkmate()
    if delivered_mate:
        after = 100.0
    else:
        after = line_win_percent(best_line_after, color)
    loss = max(0.0, before - after)

    mover_is_white = color == chess.WHITE
    had_mate = best_line_before.mate is not None and (
        (best_line_before.mate > 0) == mover_is_white
    )
    still_mates = best_line_after.mate is not None and (
        (best_line_after.mate > 0) == mover_is_white
    )
    gets_mated = best_line_after.mate is not None and (
        (best_line_after.mate > 0) != mover_is_white
    )

    engine_best = best_line_before.moves[0] if best_line_before.moves else None
    t = WIN_PCT_THRESHOLDS
    if engine_best is not None and played == engine_best:
        label = "best"
    elif loss < t["best"]:
        label = "best"  # within noise of the best line (e.g. a transposition)
    elif loss < t["excellent"]:
        label = "excellent"  # near-best (chess.com's Excellent, W8)
    elif loss < t["good"]:
        label = "good"
    elif loss < t["inaccuracy"]:
        label = "inaccuracy"
    elif loss < t["mistake"]:
        label = "mistake"
    else:
        label = "blunder"

    # WDL saturation guard (v0.4.0): in positions the engine rates as
    # effectively decided, a mate fact can hide inside a 0.1% numeric
    # drop.  When the mover ALLOWED a forced mate (or let their own
    # slip) and the numbers alone would call the move best/good, the
    # verified mate fact floors the label into the block band — unless
    # the mover was ALREADY being mated before the move, where "best"
    # really was the best of forced losers.  A real numeric blunder
    # keeps its bigger label either way.
    already_being_mated = best_line_before.mate is not None and (
        (best_line_before.mate > 0) != mover_is_white
    )
    missed = had_mate and not (still_mates or delivered_mate)
    if gets_mated and not already_being_mated and label in ("best", "good"):
        label = "inaccuracy" if loss < t["inaccuracy"] else label
    if missed and label in ("best", "good"):
        label = "inaccuracy" if loss < t["inaccuracy"] else label

    return MoveClassification(
        label=label,
        win_pct_before=round(before, 1),
        win_pct_after=round(after, 1),
        loss=round(loss, 1),
        missed_mate=missed,
        walked_into_mate=gets_mated,
        band=label,  # classify_move never overlays; band == label here
    )


# --------------------------------------------------------------------------
# W8: the chess.com Game Review taxonomy overlays.
#
# chess.com's public definitions are prose, not numbers; the exact
# thresholds behind their badges are proprietary.  The rules below
# mirror the published definitions with THIS project's documented
# vocabulary (config.py W8 constants), and every one of them is
# engine-derived: the band backbone stays the win% drop; the overlays
# only re-badge a move the context earns.
# --------------------------------------------------------------------------


def _see_value(piece_type: int) -> int:
    """SEE material value; the king is worth more than everything so
    an illegal king capture (a recapture would follow) is never the
    chosen branch of the fold."""
    if piece_type == chess.KING:
        return 100_000
    return PIECE_VALUES[piece_type]


def _see_square(board: chess.Board, square: int, by: chess.Color) -> int:
    """Static exchange evaluation of the capture sequence on
    `square`, initiated by `by`, in centipawns (negative = `by` loses
    material by capturing here).

    The classic swap algorithm: the stand list holds the initiator's
    net material if the exchanges stop after capture k; the backward
    fold lets each side stop when continuing is worse for them.
    X-rays are seen (attackers are recomputed on the working board as
    pieces leave their lines).  Documented approximation: en passant
    and promotions are ignored -- the brilliant check needs the order
    of magnitude of what the opponent could win by force, not an
    exchange-table grade."""
    work = board.copy(stack=False)
    victim = work.piece_at(square)
    if victim is None or victim.color == by:
        return 0
    stand = [PIECE_VALUES[victim.piece_type]]
    work.remove_piece_at(square)
    to_move = by
    while True:
        attackers = list(work.attackers(to_move, square))
        if not attackers:
            break
        cheapest = min(attackers,
                       key=lambda s: _see_value(work.piece_type_at(s)))
        piece = work.remove_piece_at(cheapest)
        work.set_piece_at(square, piece)
        delta = -_see_value(piece.piece_type) if to_move == by \
            else _see_value(piece.piece_type)
        stand.append(stand[-1] + delta)
        to_move = not to_move
    value = stand[-1]
    for k in range(len(stand) - 2, -1, -1):
        # the capturer of step k+1 (even step = the initiator) chooses
        # between stopping at stand[k] and continuing into `value`
        next_is_initiator = (k + 1) % 2 == 0
        value = (max(stand[k], value) if next_is_initiator
                 else min(stand[k], value))
    return value


def see_gain_for(board: chess.Board, color: chess.Color) -> int:
    """The best single-square exchange gain available to `color` on
    this board (cp), 0 when nothing is capturable at a profit.

    Geometry only -- the side to move is irrelevant, which is what
    the brilliant check needs: the profit the OPPONENT could extract
    if it were their turn is the material this position offers them."""
    best = 0
    for sq in chess.SQUARES:
        piece = board.piece_at(sq)
        if piece is None or piece.color == color:
            continue
        if not board.attackers(color, sq):
            continue
        best = max(best, _see_square(board, sq, color))
    return best


def _material_balance(board: chess.Board, color: chess.Color) -> int:
    """The mover-side static material count (config PIECE_VALUES, cp)."""
    return sum(PIECE_VALUES[p.piece_type]
               for p in board.piece_map().values() if p.color == color)


def persistent_deficit(board_before: chess.Board, board_after: chess.Board,
                       best_line_after: LineEval | None,
                       color: chess.Color, max_plies: int = 4) -> int:
    """The mover's NET material swing (cp, >= 0) after the opponent's
    best reply sequence has played out.

    The played move alone can LOOK like a sacrifice (the moved piece
    lands where it can be taken); the chess.com sense requires the
    sacrifice to STICK: walk the engine's PV up to `max_plies` plies
    and compare the NET material balance (mover minus opponent) at the
    end with before the move.  The net matters: a winning trade
    (rook for queen, recapture included) ends the sequence BETTER
    than it started and must read 0 -- only a stuck sacrifice (queen
    for pawn, never regained) stays down.  Documented approximations:
    the PV is trusted as the forced sequence (the band being best is
    the soundness certificate), and 4 plies cover sac-take-regain
    shapes."""
    if best_line_after is None:
        return 0
    work = board_after.copy(stack=False)
    for move in list(best_line_after.moves)[:max_plies]:
        if move not in work.legal_moves:
            break
        work.push(move)
    net_before = (_material_balance(board_before, color)
                  - _material_balance(board_before, not color))
    net_end = (_material_balance(work, color)
               - _material_balance(work, not color))
    return max(0, net_before - net_end)


def apply_context_overlays(
    classification: MoveClassification,
    *,
    played: chess.Move,
    board_before: chess.Board,
    board_after: chess.Board,
    color: chess.Color,
    second_best_before: LineEval | None = None,
    second_best_after: LineEval | None = None,
    best_line_after: LineEval | None = None,
    book_move: bool = False,
    legal_move_count: int | None = None,
) -> MoveClassification:
    """Re-badge `classification` with the chess.com context labels.

    Order of precedence (each rule cites chess.com's published prose):

    - book: known opening theory -- chess.com offers no judgement on
      theory moves at all.
    - brilliant: the band is best AND the mover is still down
      >= BRILLIANT_MIN_DEFICIT_CP after the opponent's best reply
      sequence has played out (the sacrifice sticks along the PV) --
      "a great move that involves a sacrifice", engine-certified
      sound because the band is best.
    - great: the band is best AND the second-best move is >=
      GREAT_MARGIN_WIN_PCT worse -- "the only good move".
    - forced: one legal move, or every alternative leaves the mover
      CLEARLY LOSING (<= FORCED_ALTERNATIVE_WIN_PCT) while the played
      move stays best-band -- "the only reasonable move" (not the
      player's credit or fault).  Relative dominance alone is NOT
      force: one clearly-best move in a sharp position is play (the
      first cut's relative rule fired on 9.3% of real corpus plies).
    - miss: the mover was clearly winning and is no longer winning --
      "you missed a win" (overrides the mistake family).
    - tricky: a good/inaccuracy-band concession whose opponent now
      faces a narrow path (their second-best reply is clearly worse
      than their best) -- the December 2026 badge, "a good move or an
      inaccuracy that leaves the other player with a difficult
      decision".
    """
    label = classification.label
    band = classification.band or label
    best_pct = classification.win_pct_before
    after_pct = classification.win_pct_after
    opp = not color
    new_label = label

    if book_move:
        new_label = "book"
    elif label == "best":
        offered = (see_gain_for(board_after, opp)
                   - see_gain_for(board_before, opp))
        if (offered >= BRILLIANT_OFFER_MIN_CP
                and persistent_deficit(board_before, board_after,
                                       best_line_after,
                                       color) >= BRILLIANT_MIN_DEFICIT_CP):
            # the move NEWLY offers material (cut 1's instrument) and
            # the offer STICKS along the PV (cut 2's) -- together they
            # are a sacrifice; cut 1 alone fired 2.2% (routine winning
            # captures), cut 2 alone 7.2% (lost positions)
            new_label = "brilliant"
        elif legal_move_count == 1:
            new_label = "forced"
        elif (second_best_before is not None
              and line_win_percent(second_best_before, color)
              <= FORCED_ALTERNATIVE_WIN_PCT
              and best_pct >= FORCED_PLAYED_FLOOR
              and best_pct - line_win_percent(second_best_before, color)
              >= GREAT_MARGIN_WIN_PCT):
            # every alternative leaves the mover clearly LOSING while
            # the played move HOLDS the balance and is meaningfully
            # better: the forced-recapture / only-saving-move shape
            new_label = "forced"
        elif (second_best_before is not None
              and best_pct - line_win_percent(second_best_before, color)
              >= GREAT_MARGIN_WIN_PCT):
            # the alternatives are worse but the margin leaves room for
            # skill credit ("the only good move")
            new_label = "great"
    elif label in ("excellent", "good", "inaccuracy", "mistake", "blunder"):
        if legal_move_count == 1:
            new_label = "forced"
        elif (label in ("inaccuracy", "mistake", "blunder")
              and best_pct >= MISS_WIN_FLOOR
              and MISS_AFTER_FLOOR <= after_pct <= MISS_AFTER_CEILING):
            new_label = "miss"

    if (new_label == label and label in ("good", "inaccuracy")
            and classification.loss >= TRICKY_MIN_LOSS
            and second_best_after is not None):
        opp_best = 100.0 - after_pct
        opp_second = line_win_percent(second_best_after, opp)
        if opp_best - opp_second >= TRICKY_REPLY_GAP:
            new_label = "tricky"

    if new_label == label:
        return classification
    return MoveClassification(
        label=new_label,
        win_pct_before=classification.win_pct_before,
        win_pct_after=classification.win_pct_after,
        loss=classification.loss,
        missed_mate=classification.missed_mate,
        walked_into_mate=classification.walked_into_mate,
        band=band,
    )
