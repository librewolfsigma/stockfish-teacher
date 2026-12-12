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
import threading

from .features.tactics import PIECE_VALUES
from .types import Fact

# the audit's own tolerance and depth: the gate and the oracle must
# speak the same numbers, or the fix just moves the disagreement
HANGING_CONSEQUENCE_TOL_CP = 150
ORACLE_DEPTH = 12

# mate scores map to ±this cp so a forced-mate consequence dominates
# any material comparison (the win% helper's saturation precedent)
MATE_CP = 10000

# a wedged probe engine must not hang the review (the CI incident of
# S49.1): the probe thread is joined with this timeout, then abandoned
PROBE_TIMEOUT_S = 30.0


class ConsequenceProber:
    """Bounded-cost engine probes for the consequence gate.

    ONE probe engine per review game (engine boot was the S49 CI cost
    regression — a fresh process per probe); recreated once when it
    dies; a wedged probe is bounded by a thread timeout and yields a
    NEUTRAL eval (which KEEPS the claim — the audit still judges it
    independently).  The review's main engine is never shared with
    probes, so a wedge there cannot take the review down."""

    def __init__(self, factory, *, timeout_s: float = PROBE_TIMEOUT_S):
        self._factory = factory
        self._timeout_s = timeout_s
        self._engine = None
        self.recreates = 0

    def _close(self) -> None:
        if self._engine is not None:
            engine, self._engine = self._engine, None
            # __exit__ on a WEDGED engine can itself block forever —
            # close it on a bounded daemon thread and abandon a stuck
            # closer (the process leaks until the CLI exits; bounded by
            # the number of wedged probes, which is rare)
            closer = threading.Thread(
                target=lambda: engine.__exit__(None, None, None),
                daemon=True)
            closer.start()
            closer.join(1.0)

    def close(self) -> None:
        self._close()

    def _convert(self, analysis) -> int:
        line = analysis.best()
        if line is None:
            return 0
        if line.mate is not None:
            return MATE_CP if line.mate > 0 else -MATE_CP
        return line.cp or 0

    def eval_cp(self, board: chess.Board) -> int | None:
        """White-POV cp of `board` at the oracle's depth, or None when
        the probe is unmeasurable (timeout, engine death twice, no
        engine at all).

        None is the honest signal (S50): the old neutral-0 read as
        "measured, no consequence" and the gate KEPT claims it never
        measured — the wedge-keep fail-open shipped unverifiable claims
        and poisoned the calibration pool.  The gate fails closed on
        None."""
        for attempt in (0, 1):
            try:
                engine = self._engine or self._factory()
            except Exception:
                # no probe engine constructible (the nosf CI job: no
                # stockfish installed) — unmeasurable
                return None
            self._engine = engine
            result: dict = {}

            def _probe() -> None:
                # a dying/wedged engine must not spam thread tracebacks
                # into the review output: swallow, the empty result IS
                # the signal (recreate-once, then neutral 0)
                try:
                    result.setdefault("a",
                                      engine.analyse(board,
                                                     depth=ORACLE_DEPTH))
                except Exception:
                    result.setdefault("a", None)

            runner = threading.Thread(target=_probe, daemon=True)
            runner.start()
            runner.join(self._timeout_s)
            if not runner.is_alive() and result.get("a") is not None:
                return self._convert(result["a"])
            # dead or wedged: unmeasurable; one recreation, then None
            self._close()
            if attempt == 0:
                self.recreates += 1
        return None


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
    eval_after,
    *,
    tol_cp: int = HANGING_CONSEQUENCE_TOL_CP,
) -> tuple[list[Fact], list[dict]]:
    """Filter hanging facts by their engine-measured consequence.

    BOTH evals are measured by the SAME injected engine at the SAME
    depth (S49.2): `eval_after` is called first on `board` itself (the
    before-eval, cached for the whole call — one measurement per
    position, not per fact) and then on each capture position; mixing
    the review's time-based before-eval with a depth-12 probe produced
    spurious catastrophes on the engine's own best moves.  Mate scores
    arrive as ±MATE_CP from the closure.  Returns (kept_facts,
    dropped_reports) — the report carries the evidence fields a
    PROGRESS entry or audit-style log needs (fen, square, attacker,
    swing vs expected)."""
    before_eval = None
    before_failed = False
    kept: list[Fact] = []
    dropped: list[dict] = []
    for fact in facts:
        if fact.kind != "hanging":
            kept.append(fact)
            continue
        attacker = not fact.side
        cap = _capture_move(board, fact)
        if cap is None:
            # no legal attacker replays on this board: the claim cannot
            # be verified — fail closed (the old defensive keep was the
            # same fail-open hole as the neutral-0 wedge)
            dropped.append({"fen": board.fen(),
                            "square": fact.data["square"],
                            "piece": fact.data["piece"],
                            "reason": "no_legal_capture"})
            continue
        if before_eval is None and not before_failed:
            before_eval = eval_after(board)
            if before_eval is None:
                before_failed = True
        if before_failed:
            # the position itself is unmeasurable: no hanging claim in
            # it can be certified (S50 fail-closed)
            dropped.append({"fen": board.fen(),
                            "square": fact.data["square"],
                            "piece": fact.data["piece"],
                            "reason": "probe_unavailable",
                            "when": "before"})
            continue
        after_board = board.copy(stack=False)
        after_board.push(cap)
        after_cp = eval_after(after_board)
        if after_cp is None:
            dropped.append({"fen": board.fen(),
                            "square": fact.data["square"],
                            "piece": fact.data["piece"],
                            "attacker_square": chess.square_name(cap.from_square),
                            "reason": "probe_unavailable",
                            "when": "after"})
            continue
        swing = _pov(after_cp, attacker) - _pov(before_eval, attacker)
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
