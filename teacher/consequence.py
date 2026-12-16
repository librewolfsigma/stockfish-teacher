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
from concurrent.futures import ThreadPoolExecutor

from .features.tactics import PIECE_VALUES
from .types import Fact

# the audit's own tolerance and depth: the gate and the oracle must
# speak the same numbers, or the fix just moves the disagreement
HANGING_CONSEQUENCE_TOL_CP = 150
# mirrors the audit's TOL_FORK: forks may sacrifice, the claim is the
# two targets — the noise band is wider than hanging's
FORK_CONSEQUENCE_TOL_CP = 250
# the audit's trapped comment: "the capture-safety oracle like hanging,
# same tolerance" — the gate must speak the same number (S49.2 contract)
TRAPPED_CONSEQUENCE_TOL_CP = HANGING_CONSEQUENCE_TOL_CP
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
            # an already-dead engine raises EngineTerminatedError on
            # quit — expected, swallowed: the closer's job is done
            # either way (the 2026-12-13 audit run printed 1147 of
            # these from wedged probes during contention)
            def _quit_quietly():
                try:
                    engine.__exit__(None, None, None)
                except Exception:
                    pass
            closer = threading.Thread(target=_quit_quietly, daemon=True)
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


def gate_fork_facts(
    facts: list[Fact],
    board: chess.Board,
    eval_after,
    *,
    tol_cp: int = FORK_CONSEQUENCE_TOL_CP,
) -> tuple[list[Fact], list[dict]]:
    """Filter fork facts by their engine-measured consequence (W1.6).

    The measurement MIRRORS the oracle audit's fork verdict exactly —
    that verdict is the definition the claim is judged by: pick the
    forker's highest-value LEGALLY-capturable target, play it, and
    measure the attacker's swing with the SAME injected engine at the
    SAME depth (the S49.2 identical-measurement contract).  The W1.5
    static-SEE floor survives (it runs in the detector), but SEE is
    static: the S50b audit's 64.5% fork family was claims the deep
    answer refutes dynamically — a recapture chain or a tempo move the
    exchange count never sees.  Fail-closed on unmeasurable (the S50
    contract: a claim the gate could not measure does not ship)."""
    before_eval = None
    before_failed = False
    kept: list[Fact] = []
    dropped: list[dict] = []
    for fact in facts:
        if fact.kind != "fork":
            kept.append(fact)
            continue
        enemy = not fact.side
        from_sq = chess.parse_square(fact.data["square"])
        # the oracle's pick: enemy pieces attacked by the forker,
        # highest VALUE first, first with a LEGAL capture wins —
        # kings cannot be captured so they never get picked
        targets = [t for t in board.attacks(from_sq)
                   if (p := board.piece_at(t)) is not None
                   and p.color == enemy]
        targets.sort(key=lambda s: -PIECE_VALUES[board.piece_type_at(s)])
        cap_sq = next((t for t in targets
                       if chess.Move(from_sq, t) in board.legal_moves),
                      None)
        if cap_sq is None:
            dropped.append({"fen": board.fen(),
                            "square": fact.data["square"],
                            "reason": "no_legal_capture"})
            continue
        if before_eval is None and not before_failed:
            before_eval = eval_after(board)
            if before_eval is None:
                before_failed = True
        if before_failed:
            dropped.append({"fen": board.fen(),
                            "square": fact.data["square"],
                            "reason": "probe_unavailable",
                            "when": "before"})
            continue
        after_board = board.copy(stack=False)
        after_board.push(chess.Move(from_sq, cap_sq))
        after_cp = eval_after(after_board)
        if after_cp is None:
            dropped.append({"fen": board.fen(),
                            "square": fact.data["square"],
                            "attacker_square": chess.square_name(from_sq),
                            "reason": "probe_unavailable",
                            "when": "after"})
            continue
        swing = _pov(after_cp, fact.side) - _pov(before_eval, fact.side)
        if swing >= -tol_cp:
            kept.append(fact)
        else:
            dropped.append({
                "fen": board.fen(),
                "square": fact.data["square"],
                "attacker_square": chess.square_name(from_sq),
                "piece": fact.data.get("piece",
                                       board.piece_at(from_sq).symbol()),
                "capture": chess.square_name(cap_sq),
                "swing": swing,
                "drop": -swing,
                "tol": tol_cp,
            })
    return kept, dropped


def gate_trapped_facts(
    facts: list[Fact],
    board: chess.Board,
    eval_after,
    *,
    tol_cp: int = TRAPPED_CONSEQUENCE_TOL_CP,
) -> tuple[list[Fact], list[dict]]:
    """Filter trapped facts by their engine-measured consequence (W1.8).

    The S52 final recalibration measured shipped trapped claims at 1/4
    = 25.0%: the disagreement family is the POISONED CAPTURE — the
    detector's mechanism is true (every escape of the piece is met) but
    capturing the "trapped" piece is a mistake for the attacker (the
    seeded-5 audit sample: the capture drops the attacker's eval by
    10624 cp), so the piece is defended by a trap and is not actually
    lost.  The gate mirrors the oracle's trapped verdict exactly (the
    S49.2 identical-measurement contract, the capture-safety shape):
    the cheapest attacker's capture is played, the injected engine
    answers with best play, and the ATTACKER's eval must not drop by
    more than the capture-safety tolerance — "like hanging, same
    tolerance" (the audit's own comment).  The victim's square is the
    attacker's landing square, so a pawn capture there PROMOTES (the
    promo-aware construction of _capture_move; the S52 instrument
    pushed a bare pawn onto the last rank — the same fix went into the
    oracle's trapped branch so the two stay one instrument).  Fail-
    closed on unmeasurable (the S50 contract)."""
    before_eval = None
    before_failed = False
    kept: list[Fact] = []
    dropped: list[dict] = []
    for fact in facts:
        if fact.kind != "trapped":
            kept.append(fact)
            continue
        enemy = not fact.side  # the attacker's color: the capturer
        sq0 = (fact.squares[0] if fact.squares
               else chess.parse_square(fact.data["square"]))
        attackers = sorted(
            board.attackers(enemy, sq0),
            key=lambda s: PIECE_VALUES[board.piece_type_at(s)],
        )
        if not attackers:
            dropped.append({"fen": board.fen(),
                            "square": fact.data["square"],
                            "piece": fact.data["piece"],
                            "reason": "no_legal_capture"})
            continue
        cheapest = attackers[0]
        piece = board.piece_at(cheapest)
        promo = chess.QUEEN if (piece.piece_type == chess.PAWN
                                and chess.square_rank(sq0) in (0, 7)) else None
        cap = chess.Move(cheapest, sq0, promotion=promo)
        if before_eval is None and not before_failed:
            before_eval = eval_after(board)
            if before_eval is None:
                before_failed = True
        if before_failed:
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
                            "attacker_square": chess.square_name(cheapest),
                            "reason": "probe_unavailable",
                            "when": "after"})
            continue
        swing = _pov(after_cp, enemy) - _pov(before_eval, enemy)
        if swing >= -tol_cp:
            kept.append(fact)
        else:
            dropped.append({
                "fen": board.fen(),
                "square": fact.data["square"],
                "attacker_square": chess.square_name(cheapest),
                "piece": fact.data["piece"],
                "swing": swing,
                "drop": -swing,
                "tol": tol_cp,
            })
    return kept, dropped


class RecordingEval:
    """Dry-run eval_after for the probe preflight (W6): records every
    board it is asked about and answers 0 — a valid cp that keeps the
    gates' control flow on the fully-successful path, so the recorded
    set is exactly what a serial run would probe.  A dry pass's
    verdicts are discarded; only the request set is used."""

    def __init__(self) -> None:
        self.boards: list[chess.Board] = []
        self._seen: set[str] = set()

    def __call__(self, board: chess.Board) -> int:
        fen = board.fen()
        if fen not in self._seen:
            self._seen.add(fen)
            self.boards.append(board.copy(stack=False))
        return 0


class ProbePool:
    """The consequence probes, parallelized (the W6 perf round).

    The W5 measurement (20 real games, wall 1114.7s, 1.4 plies/s)
    put ~2/3 of the review wall on the SERIAL probes — one probe
    engine per game, one depth-12 search per claim, run inline in the
    walk.  The pool boots `size` probe engines from the SAME factory
    the serial prober uses (the S49.2 identical-measurement contract:
    same binary, same options, same depth), fans a BATCH of boards
    across them — thread-local probers keep the bounded-timeout and
    recreate-once semantics per engine — and returns the evals in
    input order.  None stays the honest unmeasurable signal (the S50
    fail-closed contract)."""

    def __init__(self, factory, size: int, *,
                 timeout_s: float = PROBE_TIMEOUT_S) -> None:
        self._factory = factory
        self._size = max(1, size)
        self._timeout_s = timeout_s
        self._local = threading.local()
        self._probers: list[ConsequenceProber] = []
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=self._size)

    def _prober(self) -> ConsequenceProber:
        prober = getattr(self._local, "prober", None)
        if prober is None:
            prober = ConsequenceProber(self._factory,
                                       timeout_s=self._timeout_s)
            self._local.prober = prober
            with self._lock:
                self._probers.append(prober)
        return prober

    def eval_batch(self, boards: list[chess.Board]) -> list[int | None]:
        def _one(board: chess.Board) -> int | None:
            return self._prober().eval_cp(board)
        return list(self._pool.map(_one, boards))

    def close(self) -> None:
        self._pool.shutdown(wait=True)
        for prober in self._probers:
            prober.close()
