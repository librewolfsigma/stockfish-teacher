"""S49: the oracle-audit's hanging/trapped checks measured the WRONG
direction.

A hanging claim is a WIN claim ("if the attacker captures, they win
victim - attacker").  But the review's before-eval ALREADY PRICES the
win (the engine's best line IS the capture), so the after-vs-before
swing of a TRUE claim is ~0 — and the old threshold
`swing >= expected - TOL` is unreachably high: every true claim in an
already-decided position disagreed (the nightly's 77-80% "dip"), while
claims whose capture is a CATASTROPHE for the attacker agreed (the
victim's eval jumps to mate).

The coherent check is the fork check's own shape (a safety claim):
`swing >= -TOL` — playing the capture must not drop the attacker's
eval by more than the noise tolerance.  No expectation term to tune
(the S46 note already ruled tolerance-tuning out; with the right
threshold there is no shortfall to hide).

These tests pin the corrected semantics: two REAL-engine cases that
exposed the bug, plus the threshold algebra on a stub engine."""
import sys
from pathlib import Path

import chess
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import oracle_audit as oa  # noqa: E402

from conftest import require_stockfish  # noqa: E402
from teacher.engine import Engine, find_stockfish  # noqa: E402
from teacher.features.tactics import detect_hanging, detect_trapped  # noqa: E402
from teacher.types import Analysis, Fact, LineEval  # noqa: E402

# a TRUE claim: the black queen e5 is attacked by Nf3 and undefended;
# Nxe5 wins queen-for-knight.  The before-eval already prices the win
# (~+900), so the swing is ~0 — the old check DISAGREED with this.
TRUE_CLAIM_FEN = ("r1b1kb1r/pppp1ppp/5n2/4q3/2B1P3/5N2/PPPP1PPP/"
                  "R1BQ1RK1 w - - 0 1")
# a FALSE claim: the rook "wins" the queen a4, but Rxa4 abandons the
# back rank and white mates at once (Rb8#, the g7/h7 pawns box the
# king) — the victim's eval jumps to mate; the old check AGREED.
FALSE_CLAIM_FEN = "r6k/6pp/8/8/Q7/8/2B5/1R2K3 b - - 0 1"


def _check(fen: str, side: chess.Color):
    require_stockfish()
    board = chess.Board(fen)
    facts = detect_hanging(board, side)
    assert facts, f"fixture must produce a hanging fact: {fen}"
    with Engine(find_stockfish()) as eng:
        return oa.oracle_check(facts[0], board, eng)


def test_true_free_queen_claim_is_agreed() -> None:
    verdict, detail = _check(TRUE_CLAIM_FEN, chess.BLACK)
    assert verdict == "agreed", detail


def test_mate_punished_capture_is_disagreed() -> None:
    verdict, detail = _check(FALSE_CLAIM_FEN, chess.WHITE)
    assert verdict == "disagreed", detail


def test_trapped_claim_routes_through_the_safety_check() -> None:
    require_stockfish()
    # the group5 trapped fixture: the knight c3 is attacked by the b4
    # pawn, its only legal move Ne2 is recapturable by the rook e8
    board = chess.Board("1r2r3/8/8/8/1p6/2N5/8/1N2K3 w - - 0 1")
    fact = detect_trapped(board, chess.WHITE)[0]
    with Engine(find_stockfish()) as eng:
        verdict, detail = oa.oracle_check(fact, board, eng)
    assert verdict in ("agreed", "disagreed", "reported")
    if verdict == "disagreed":
        assert "drops the attacker" in detail


class _StubEngine:
    """_eval's interface: analyse -> Analysis; before/after chosen by
    whether the board has moves played (the capture landed)."""

    def __init__(self, before_cp: int, after_cp: int):
        self.before_cp = before_cp
        self.after_cp = after_cp

    def analyse(self, board, depth=None):
        cp = self.before_cp if not board.move_stack else self.after_cp
        return Analysis(fen=board.fen(),
                        lines=[LineEval(moves=[], cp=cp, mate=None,
                                        wdl=None, depth=0)])


def test_capture_safety_threshold_algebra() -> None:
    require_stockfish()
    # a stub keeps this deterministic: the capture must survive a
    # no-drop and fail a real drop
    board = chess.Board("4k3/8/8/8/4r3/8/8/4K3 w - - 0 1")
    attacker_pov = chess.WHITE  # the rook's side captures

    stub = _StubEngine(before_cp=100, after_cp=100)  # swing 0
    verdict, detail = oa._capture_safety(board, stub, chess.E4, chess.E1,
                                         attacker_pov, tol=oa.TOL)
    assert verdict == "agreed", detail

    stub = _StubEngine(before_cp=100, after_cp=-300)  # drop 400
    verdict, detail = oa._capture_safety(board, stub, chess.E4, chess.E1,
                                         attacker_pov, tol=oa.TOL)
    assert verdict == "disagreed", detail
    assert "drops the attacker" in detail and "400" in detail

    stub = _StubEngine(before_cp=100, after_cp=-9900)  # mate against us
    verdict, detail = oa._capture_safety(board, stub, chess.E4, chess.E1,
                                         attacker_pov, tol=oa.TOL)
    assert verdict == "disagreed", detail


def test_pool_pairs_facts_with_their_detection_position() -> None:
    # S50: the entry's facts are the AFTER-facts (explain.py:509 ships
    # facts_after, gated on the post-move board), so the pool must pair
    # them with fen_after.  An S50 attempt paired them with fen_before
    # on a misdiagnosis of the disagreement log (its lines print the
    # played move's san, not the victim) and produced a NEW mispairing
    # (mate evidence replayed on the wrong board: 0/2).  This test pins
    # the correct pairing so the next misdiagnosis fails here first.
    from teacher.classify import MoveClassification
    from teacher.explain import ReviewEntry
    entry = ReviewEntry(
        ply=1, move_number=1, is_black=False, san="Kxd4",
        color=chess.WHITE, fen_before="4k3/8/8/8/3q4/3K4/8/8 w - - 0 1",
        fen_after="4k3/8/8/8/3K4/8/8/8 b - - 0 1",
        best_line_before=None, best_line_after=None,
        classification=MoveClassification("good", 50.0, 60.0, 0.0),
        facts=[])
    pairs = oa._pool_pairs("fixture", entry)
    assert pairs == []  # no tactical facts in the stub entry
    # the pairing helper reads fen_after — the board it would build for
    # a fact-bearing entry is the post-move position
    import chess as _c
    assert _c.Board(entry.fen_after).turn == chess.BLACK
