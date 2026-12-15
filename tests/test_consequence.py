"""W1.7 (S49-corrected): consequence-measured hanging — a claim survives
unless PLAYING the capture is a catastrophe for the attacker.

The gate mirrors the FIXED oracle audit's safety semantics (the fork
check's own shape): the capture is played on a copy, the engine answers
with best play, and the attacker's eval must not drop by more than the
noise tolerance.  The claim's magnitude (victim - attacker) is NOT
re-measured here — the review's before-eval already prices a free
capture, so a swing of ~0 is the signature of a TRUE claim, not a
refutation (the S49 finding).  The engine call is INJECTED as a
callable: the gate stays engine-free and unit-testable; explain.py
wires the real engine in (TEACHER_NO_CONSEQUENCE=1 is the
kill-switch)."""
import chess
import pytest

from teacher.consequence import gate_hanging_facts, MATE_CP
from teacher.features.tactics import detect_hanging
from teacher.types import Fact


def hanging_fact(fen: str, side: chess.Color) -> Fact:
    facts = detect_hanging(chess.Board(fen), side)
    assert facts, f"test position must produce a hanging fact: {fen}"
    return facts[0]


def _const_eval(cp: int):
    return lambda board: cp


# white knight b5, attacked by the black pawn a6 (a6 attacks b5),
# undefended: axb5 wins knight-for-pawn (N=300, P=100 per config)
KEPT_FEN = "4k3/8/p7/1N6/8/8/8/4K3 w - - 0 1"
# white queen d6, attacked by the black pawn e7 (e7 attacks d6/f6),
# undefended: exd6 wins the queen for a pawn ON THE BOARD — the review
# before-eval already prices that, so a swing of ~0 KEEPS the claim
QUEEN_FEN = "4k3/4p3/3Q4/8/8/8/8/4K3 w - - 0 1"


def _stack_eval(before_cp: int, after_cp: int):
    """Same-strength eval fixture: the BEFORE board has no moves
    played, the AFTER board carries the capture."""
    return lambda board: after_cp if board.move_stack else before_cp


def test_a_safe_capture_keeps_the_claim_even_at_zero_swing() -> None:
    fact = hanging_fact(QUEEN_FEN, chess.WHITE)  # attacker = black pawn
    # the SAME eval (measured before and after) -> swing 0: the claim
    # is TRUE and survives
    kept, dropped = gate_hanging_facts([fact], chess.Board(QUEEN_FEN),
                                       eval_after=_const_eval(100))
    assert kept and not dropped


def test_a_catastrophic_capture_drops_the_claim() -> None:
    fact = hanging_fact(QUEEN_FEN, chess.WHITE)
    # the S49 counter-case family: playing the capture drops the
    # attacker's eval: before the capture black is at -100 (own POV,
    # white-pov +100); after it white-pov jumps to +1000 = black at
    # -1000: drop 900cp > TOL — the "free" queen is poisoned
    kept, dropped = gate_hanging_facts([fact], chess.Board(QUEEN_FEN),
                                       eval_after=_stack_eval(100, 1000))
    assert not kept and len(dropped) == 1
    assert dropped[0]["drop"] == pytest.approx(900)


def test_non_hanging_facts_pass_through_without_engine_calls() -> None:
    fact = Fact(kind="fork", side=chess.WHITE, squares=[chess.E4],
                pieces=["N"], data={})
    calls = []

    def spy(board):
        calls.append(board)
        return 0

    kept, dropped = gate_hanging_facts([fact], chess.Board(), spy)
    assert kept == [fact] and not dropped and not calls


def test_promotion_capture_is_built_with_the_queen_promotion() -> None:
    # white pawn e7 attacks the undefended black rook d8: exd8=Q
    fen = "3r4/4P3/8/8/8/8/8/4K2k w - - 0 1"
    fact = hanging_fact(fen, chess.BLACK)  # attacker = white pawn
    # before: black up a rook (-400 white-pov); after exd8=Q: level (0)
    # -> the capture GAINS for the attacker (swing +400) -> kept
    kept, dropped = gate_hanging_facts([fact], chess.Board(fen),
                                       eval_after=_stack_eval(-400, 0))
    assert kept and not dropped


def test_attacker_pov_swing_is_signed_correctly() -> None:
    # victim owner = black; attacker = white pawn g3 (g3 attacks f4/h4)
    fen = "4k3/8/8/8/7n/6P1/8/4K3 w - - 0 1"
    fact = hanging_fact(fen, chess.BLACK)
    # before: white-pov -200 (black better); after gxh4: white-pov +100
    # -> attacker (white) swing = 100 - (-200) = +300 -> kept
    kept, dropped = gate_hanging_facts([fact], chess.Board(fen),
                                       eval_after=_stack_eval(-200, 100))
    assert kept and not dropped


def test_a_mate_against_the_attacker_drops_the_claim_decisively() -> None:
    fact = hanging_fact(QUEEN_FEN, chess.WHITE)
    # after the capture the ATTACKER (black) is getting mated: the
    # closure maps that to +MATE_CP white-pov -> drop = MATE_CP for black
    kept, dropped = gate_hanging_facts([fact], chess.Board(QUEEN_FEN),
                                       eval_after=_stack_eval(0, MATE_CP))
    assert not kept and dropped[0]["drop"] == pytest.approx(MATE_CP)


def test_dropped_report_carries_the_evidence_fields() -> None:
    fact = hanging_fact(QUEEN_FEN, chess.WHITE)
    _, dropped = gate_hanging_facts([fact], chess.Board(QUEEN_FEN),
                                    eval_after=_stack_eval(100, 1000))
    report = dropped[0]
    assert report["square"] == "d6"
    assert report["attacker_square"] == "e7"
    assert report["piece"] == "queen"
    assert report["fen"] == QUEEN_FEN
    assert report["expected"] == 900 - 100  # Q=900, P=100 (reference only)
    assert report["drop"] == pytest.approx(900)


def test_real_engine_keeps_a_genuinely_winning_capture() -> None:
    require_stockfish()
    from conftest import make_engine

    def eval_board(board: chess.Board) -> int:
        with make_engine() as eng:
            analysis = eng.analyse(board, depth=12)
        line = analysis.lines[0]
        if line.mate is not None:
            return MATE_CP if line.mate > 0 else -MATE_CP
        return line.cp

    # a realistic middlegame shape (the audit warns SF wedges on
    # artificial sparse positions): black queen e5 is attacked by the
    # white knight f3 and undefended; Nxe5 wins queen-for-knight
    fen = ("r1b1kb1r/pppp1ppp/5n2/4q3/2B1P3/5N2/PPPP1PPP/"
           "R1BQ1RK1 w - - 0 1")
    fact = hanging_fact(fen, chess.BLACK)  # attacker = white knight
    kept, dropped = gate_hanging_facts([fact], chess.Board(fen),
                                       eval_after=eval_board)
    assert kept, (f"engine-measured consequence rejected a winning "
                  f"capture: dropped={dropped}")


from conftest import require_stockfish  # noqa: E402


# ---------------------------------------------------------------------------
# S49.1: the prober — one engine per review game, recreated once on death,
# a wedged probe bounded by a thread timeout (CI hang fix)


def test_prober_reuses_one_engine_across_probes() -> None:
    from teacher.consequence import ConsequenceProber
    from teacher.types import Analysis, LineEval

    class CPEngine:
        def analyse(self, board, depth=None):
            return Analysis(fen=board.fen(),
                            lines=[LineEval(moves=[], cp=100, mate=None,
                                            wdl=None, depth=0)])

    made = []

    def factory():
        made.append("e")
        return CPEngine()

    prober = ConsequenceProber(factory)
    for _ in range(3):
        assert prober.eval_cp(chess.Board()) == 100
    assert len(made) == 1
    prober.close()


def test_prober_recreates_once_after_engine_death() -> None:
    from teacher.consequence import ConsequenceProber
    from teacher.types import Analysis, LineEval

    class DyingThenFine:
        def __init__(self):
            self.calls = 0

        def analyse(self, board, depth=None):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("engine process died")
            return Analysis(fen=board.fen(),
                            lines=[LineEval(moves=[], cp=50, mate=None,
                                            wdl=None, depth=0)])

    class Holder:
        def __init__(self):
            self.eng = DyingThenFine()

    holder = Holder()
    made = []

    def factory():
        made.append("e")
        return holder.eng

    prober = ConsequenceProber(factory)
    assert prober.eval_cp(chess.Board()) == 50
    assert len(made) == 2  # the dead one, then the recreation
    assert prober.recreates == 1
    prober.close()


def test_prober_timeout_yields_unmeasurable_and_recovers() -> None:
    # S50: the S49.1 bounded probe used to yield a NEUTRAL 0 (the gate
    # kept claims it never measured); the honest contract is None and
    # the engine is still recreated for the NEXT probe
    import threading
    import time as _time
    from teacher.consequence import ConsequenceProber

    class _WedgesOnce:
        def __init__(self):
            self.calls = 0

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def analyse(self, board, depth):
            self.calls += 1
            if self.calls <= 2:
                _time.sleep(999)  # wedged: both attempts of call 1
            from teacher.types import Analysis, LineEval
            return Analysis(fen=board.fen(),
                            lines=[LineEval(moves=[], cp=100, mate=None,
                                            depth=depth)])

    # one wedged attempt + one recreate within a call is still a
    # MEASUREMENT (the retry answers); None only when BOTH attempts
    # fail — the honest "we could not measure this"
    engine = _WedgesOnce()
    prober = ConsequenceProber(factory=lambda: engine, timeout_s=0.2)
    assert prober.eval_cp(chess.Board()) is None   # both attempts wedged
    assert prober.recreates == 1                   # recreated once
    assert prober.eval_cp(chess.Board()) == 100    # next call recovers


def test_prober_without_any_engine_yields_unmeasurable() -> None:
    # the nosf path: no engine constructible -> None, not a neutral 0
    def _boom():
        raise FileNotFoundError("no stockfish")
    from teacher.consequence import ConsequenceProber
    prober = ConsequenceProber(factory=_boom)
    assert prober.eval_cp(chess.Board()) is None


# ---------------------------------------------------------------------------
# W1.6: fork claims get the same engine-measured consequence gate.  The
# measurement MIRRORS the oracle audit's fork verdict exactly (the
# highest-value LEGALLY-capturable target is played, the attacker's
# swing is measured by the SAME engine at the SAME depth) — a fork
# whose best capture loses more than the noise tolerance is not a fork
# the board honors, and the S50b audit's 64.5% family (static SEE
# fine, dynamic refutation real) is what this suppresses.
# ---------------------------------------------------------------------------

from teacher.consequence import gate_fork_facts  # noqa: E402
from teacher.features.tactics import detect_fork  # noqa: E402

# white knight e5 forks the black rook c6 and queen g6 (both attacked
# and capturable; the rook recaptures on g6, the queen on c6 — the
# static SEE clears the floor, so only the DYNAMIC gate can drop it;
# kings off the g-file: the queen must NOT already check the king or
# the knight has no legal move but resolving the check)
FORK_FEN = "4k3/8/2r3q1/4N3/8/8/8/4K3 w - - 0 1"


def fork_fact(fen: str, side: chess.Color) -> Fact:
    facts = detect_fork(chess.Board(fen), side)
    assert facts, f"test position must produce a fork fact: {fen}"
    return facts[0]


def test_a_sound_fork_is_kept() -> None:
    fact = fork_fact(FORK_FEN, chess.WHITE)
    # constant eval -> swing 0: capturing the queen costs nothing
    kept, dropped = gate_fork_facts([fact], chess.Board(FORK_FEN),
                                    eval_after=_const_eval(0))
    assert kept and not dropped


def test_a_dynamically_refuted_fork_is_dropped() -> None:
    fact = fork_fact(FORK_FEN, chess.WHITE)
    # the S50b family: static SEE loves the capture, the depth-10
    # answer refutes it — playing the best capture drops white's eval
    # by 600cp (> TOL 250)
    kept, dropped = gate_fork_facts([fact], chess.Board(FORK_FEN),
                                    eval_after=_stack_eval(0, -600))
    assert not kept and len(dropped) == 1
    assert dropped[0]["swing"] == pytest.approx(-600)
    assert dropped[0]["tol"] == 250


def test_the_gate_measures_the_highest_value_capture() -> None:
    # the oracle picks the top-value capturable target (the queen, 900,
    # over the rook, 500): the after-eval must be measured on the board
    # where the QUEEN is gone
    fact = fork_fact(FORK_FEN, chess.WHITE)
    seen = []

    def spy(board):
        seen.append(board.copy(stack=False))
        return 0

    gate_fork_facts([fact], chess.Board(FORK_FEN), eval_after=spy)
    assert len(seen) == 2  # before + after
    # the AFTER board has the capture landed ON the top-value target:
    # the queen (900) was picked over the rook (500)
    assert seen[0].piece_type_at(chess.G6) == chess.QUEEN
    assert seen[1].piece_type_at(chess.G6) == chess.KNIGHT
    assert seen[1].piece_type_at(chess.C6) == chess.ROOK


def test_fork_fail_closed_when_probe_unavailable() -> None:
    fact = fork_fact(FORK_FEN, chess.WHITE)
    kept, dropped = gate_fork_facts([fact], chess.Board(FORK_FEN),
                                    eval_after=lambda board: None)
    assert not kept and dropped[0]["reason"] == "probe_unavailable"


def test_fork_fail_closed_when_no_capture_replays() -> None:
    # a hand-built fork claim whose forker has no legal capture here
    fact = Fact(kind="fork", side=chess.WHITE, squares=[chess.E4],
                pieces=["N"], data={"square": "e4", "piece": "knight"})
    kept, dropped = gate_fork_facts([fact], chess.Board(),
                                    eval_after=_const_eval(0))
    assert not kept and dropped[0]["reason"] == "no_legal_capture"


# --- the trapped consequence gate (W1.8) -----------------------------------
#
# The S52 final recalibration measured shipped trapped claims at 1/4 =
# 25.0%: the disagreement family is the POISONED CAPTURE — the detector's
# mechanism is true (every escape is met) but the capture of the "trapped"
# piece is a mistake for the attacker (the seeded-5 sample: the capture
# drops the attacker's eval by 10624 cp), so the piece is defended by a
# trap and is not actually lost.  The gate mirrors the oracle's
# capture-safety verdict exactly (the S49.2 identical-measurement
# contract): the cheapest attacker's capture is played, the injected
# engine answers with best play, and the ATTACKER's eval must not drop
# by more than the capture-safety tolerance — "like hanging, same
# tolerance" (the audit's own trapped comment).

from teacher.consequence import (
    HANGING_CONSEQUENCE_TOL_CP,
    TRAPPED_CONSEQUENCE_TOL_CP,
    gate_trapped_facts,
)
from teacher.features.tactics import detect_trapped


def trapped_fact(fen: str, side: chess.Color) -> Fact:
    facts = detect_trapped(chess.Board(fen), side)
    assert facts, f"test position must produce a trapped fact: {fen}"
    return facts[0]


# the canonical corner trap (the detector test's own fixture): the white
# knight h1 has no safe escape; the cheapest attacker is the black pawn
# g2, whose capture gxh1 PROMOTES (the victim square is black's last
# rank) — the after-board must carry a black queen on h1
TRAPPED_FEN = "6k1/8/8/8/7p/6p1/6p1/6KN w - - 0 1"


def test_trapped_safe_capture_keeps_the_claim() -> None:
    fact = trapped_fact(TRAPPED_FEN, chess.WHITE)
    kept, dropped = gate_trapped_facts([fact], chess.Board(TRAPPED_FEN),
                                       eval_after=_const_eval(0))
    assert kept and not dropped


def test_trapped_poisoned_capture_drops_the_claim() -> None:
    fact = trapped_fact(TRAPPED_FEN, chess.WHITE)  # attacker = black
    # before White-POV 0; after the capture White-POV +1000 (BLACK just
    # blundered into a lost position): the ATTACKER's POV swing is
    # -1000 — a poisoned capture, the claim is dropped
    kept, dropped = gate_trapped_facts(
        [fact], chess.Board(TRAPPED_FEN),
        eval_after=_stack_eval(0, 1000))
    assert not kept and len(dropped) == 1
    assert dropped[0]["drop"] == 1000
    assert dropped[0]["tol"] == TRAPPED_CONSEQUENCE_TOL_CP
    assert dropped[0]["square"] == "h1"


def test_trapped_tolerance_matches_the_capture_safety_band() -> None:
    # the audit's trapped comment: "the capture-safety oracle like
    # hanging, same tolerance" — the gate must speak the same number
    assert TRAPPED_CONSEQUENCE_TOL_CP == HANGING_CONSEQUENCE_TOL_CP == 150


def test_trapped_fail_closed_when_probe_unavailable() -> None:
    fact = trapped_fact(TRAPPED_FEN, chess.WHITE)
    kept, dropped = gate_trapped_facts([fact], chess.Board(TRAPPED_FEN),
                                       eval_after=lambda board: None)
    assert not kept and dropped[0]["reason"] == "probe_unavailable"


def test_trapped_fail_closed_when_no_attacker_exists() -> None:
    # a corrupt claim (no enemy attacker on the square) cannot be
    # verified — the old defensive keep was the fail-open hole
    fact = Fact(kind="trapped", side=chess.WHITE, squares=[chess.E4],
                pieces=["N"], data={"square": "e4", "piece": "knight"})
    kept, dropped = gate_trapped_facts([fact], chess.Board(),
                                       eval_after=_const_eval(0))
    assert not kept and dropped[0]["reason"] == "no_legal_capture"


def test_trapped_gate_passes_other_kinds_through() -> None:
    fact = hanging_fact(KEPT_FEN, chess.WHITE)
    kept, dropped = gate_trapped_facts([fact], chess.Board(KEPT_FEN),
                                       eval_after=_const_eval(100))
    assert kept == [fact] and not dropped


def test_trapped_capture_promotes_on_the_victim_square() -> None:
    # the promo quirk, pinned: gxh1 must land a black QUEEN on h1 (the
    # S52 instrument pushed a bare pawn onto the last rank — an invalid
    # board and a garbage verdict); the gate and the fixed oracle speak
    # the same promo-aware construction.  The board here is POOL-SHAPED:
    # the victim's side (white) just moved, so the opponent (black, the
    # attacker) is to move — turn "b".  On a turn-mismatched board the
    # push colors the promotion piece by the side to move (a python-
    # chess push() convention, shared with the oracle, not a gate bug):
    # the real pool's fen_after always carries the opponent's turn for
    # the just-moved side's trapped facts, which is the shape pinned
    # here.
    fact = trapped_fact(TRAPPED_FEN, chess.WHITE)
    pool_fen = TRAPPED_FEN.replace(" w - - 0 1", " b - - 0 1")
    seen = []

    def spy(board):
        seen.append(board.copy(stack=False))
        return 0

    gate_trapped_facts([fact], chess.Board(pool_fen), eval_after=spy)
    assert len(seen) == 2  # before + after
    assert seen[1].piece_type_at(chess.H1) == chess.QUEEN
    assert seen[1].piece_at(chess.H1).color == chess.BLACK
