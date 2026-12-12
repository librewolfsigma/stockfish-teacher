"""W1.7 (S49-corrected): consequence-measured hanging.

The gate mirrors the FIXED oracle audit's capture-safety semantics
(the fork check's own shape): the capture is played on a copy, the
engine answers with best play, and the ATTACKER's eval must not drop
by more than the noise tolerance.  A win claim's magnitude is
reference-only here: the review's before-eval already prices a free
capture, so a swing of ~0 is the signature of a TRUE claim — the old
win-measure thresholds (audit and gate) measured the wrong direction
(the S49 finding: the nightly's 77-80% "dip" was that artifact, not
engine noise and not positional concession).

The engine is INJECTED as a callable (eval_after(board) -> cp,
White-POV): this module stays engine-free and unit-testable;
teacher/explain.py wires the real engine in, with
TEACHER_NO_CONSEQUENCE=1 as the operational kill-switch (the
TEACHER_NO_STRUCTURE precedent)."""
from __future__ import annotations

import chess

from .features.tactics import PIECE_VALUES
from .types import Fact

# the audit's own tolerance and depth: the gate and the oracle must
# speak the same numbers, or the fix just moves the disagreement
HANGING_CONSEQUENCE_TOL_CP = 150
ORACLE_DEPTH = 12

# mate scores map to ±this cp so a forced-mate consequence dominates
# any material comparison (the win% helper's saturation precedent)
MATE_CP = 10000


def _capture_move(board: chess.Board, fact: Fact) -> chess.Move | None:
    """The cheapest attacker's capture of the fact's square, promotion
    aware (mirrors _live_defenders' construction)."""
    square = chess.parse_square(fact.data["square"])
    attackers = fact.data.get("attacker_squares", [])
    if not attackers:
        return None
    cheapest = min(attackers,
                   key=lambda s: PIECE_VALUES[board.piece_type_at(
                       chess.parse_square(s)) or chess.PAWN])
    piece = board.piece_at(chess.parse_square(cheapest))
    promo = chess.QUEEN if (piece.piece_type == chess.PAWN
                            and chess.square_rank(square) in (0, 7)) else None
    return chess.Move(chess.parse_square(cheapest), square, promotion=promo)


def _pov(cp_white: int, color: chess.Color) -> int:
    return cp_white if color == chess.WHITE else -cp_white


def gate_hanging_facts(
    facts: list[Fact],
    board: chess.Board,
    before_cp: int,
    eval_after,
    *,
    tol_cp: int = HANGING_CONSEQUENCE_TOL_CP,
) -> tuple[list[Fact], list[dict]]:
    """Filter hanging facts by their engine-measured consequence.

    `before_cp` is the White-POV eval of `board` (the review's own
    analysis); `eval_after(board_after)` returns the White-POV cp of the
    position after the capture (mate scores arrive as ±MATE_CP from the
    closure).  Returns (kept_facts, dropped_reports) — the report
    carries the evidence fields a PROGRESS entry or audit-style log
    needs (fen, square, attacker, swing vs expected)."""
    attacker = None
    kept: list[Fact] = []
    dropped: list[dict] = []
    for fact in facts:
        if fact.kind != "hanging":
            kept.append(fact)
            continue
        attacker = not fact.side
        cap = _capture_move(board, fact)
        if cap is None:  # defensive: no legal attacker found (stale data)
            kept.append(fact)
            continue
        after_board = board.copy(stack=False)
        after_board.push(cap)
        after_cp = eval_after(after_board)
        swing = _pov(after_cp, attacker) - _pov(before_cp, attacker)
        expected = (PIECE_VALUES[board.piece_type_at(cap.to_square) or
                                 chess.PAWN]
                    - PIECE_VALUES[board.piece_at(cap.from_square).piece_type])
        # the FIXED audit's safety semantics (S49): the claim survives
        # unless PLAYING the capture is a catastrophe; the magnitude is
        # reference-only because the before-eval already prices a free
        # capture (a ~0 swing is the signature of a TRUE claim)
        if swing >= -tol_cp:
            kept.append(fact)
        else:
            dropped.append({
                "fen": board.fen(),
                "square": fact.data["square"],
                "attacker_square": chess.square_name(cap.from_square),
                "piece": fact.data["piece"],
                "swing": swing,
                "drop": -swing,
                "expected": expected,
                "tol": tol_cp,
            })
    return kept, dropped
