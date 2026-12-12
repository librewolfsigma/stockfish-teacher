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


def test_prober_timeout_yields_neutral_and_recovers() -> None:
    import time as _time
    from teacher.consequence import ConsequenceProber
    from teacher.types import Analysis, LineEval

    class Wedger:
        def analyse(self, board, depth=None):
            _time.sleep(2.0)
            return Analysis(fen=board.fen(),
                            lines=[LineEval(moves=[], cp=1, mate=None,
                                            wdl=None, depth=0)])

    class Fine:
        def analyse(self, board, depth=None):
            return Analysis(fen=board.fen(),
                            lines=[LineEval(moves=[], cp=7, mate=None,
                                            wdl=None, depth=0)])

    made = []

    def factory():
        made.append(Wedger() if len(made) < 2 else Fine())
        return made[-1]

    prober = ConsequenceProber(factory, timeout_s=0.3)
    started = _time.monotonic()
    # two wedged probes (initial + the one recreate): both time out ->
    # neutral 0, claim kept; the recreate-once budget is spent
    assert prober.eval_cp(chess.Board()) == 0
    elapsed = _time.monotonic() - started
    assert elapsed < 2.5, f"timeout not bounded: {elapsed:.1f}s"
    assert len(made) == 2
    # the NEXT call builds a fresh engine (budget reset per call) -> 7
    assert prober.eval_cp(chess.Board()) == 7
    prober.close()


def test_prober_converts_mate_and_cp_white_pov() -> None:
    from teacher.consequence import ConsequenceProber
    from teacher.types import Analysis, LineEval

    class Stub:
        def __init__(self):
            self.mode = "mate"

        def analyse(self, board, depth=None):
            mate = 1 if self.mode == "mate" else None
            cp = None if self.mode == "mate" else -150
            return Analysis(fen=board.fen(),
                            lines=[LineEval(moves=[], cp=cp, mate=mate,
                                            wdl=None, depth=0)])

    stub = Stub()
    prober = ConsequenceProber(lambda: stub)
    assert prober.eval_cp(chess.Board()) == 10000  # white mates
    stub.mode = "cp"
    assert prober.eval_cp(chess.Board()) == -150
    prober.close()


def test_prober_swallows_closing_a_dead_engine() -> None:
    # closing a wedged/dead engine raises inside the bounded closer
    # thread; the suite runs warnings-as-errors, so that exception must
    # be caught INSIDE the thread (the CI nosf/macos/3.11 failures)
    from teacher.consequence import ConsequenceProber
    from teacher.types import Analysis, LineEval

    class LoudClose:
        def analyse(self, board, depth=None):
            return Analysis(fen=board.fen(),
                            lines=[LineEval(moves=[], cp=5, mate=None,
                                            wdl=None, depth=0)])

        def __exit__(self, *a):
            raise RuntimeError("engine died during close")

    eng = LoudClose()
    prober = ConsequenceProber(lambda: eng)
    assert prober.eval_cp(chess.Board()) == 5
    prober.close()  # must not raise, must not leak a thread exception
    prober.close()  # idempotent


def test_prober_without_any_engine_yields_neutral() -> None:
    # the nosf CI job: find_stockfish raises; the gate must degrade to
    # neutral (claim kept), never crash the review
    from teacher.consequence import ConsequenceProber

    def factory():
        raise FileNotFoundError("no stockfish on this box")

    prober = ConsequenceProber(factory)
    assert prober.eval_cp(chess.Board()) == 0
    prober.close()
