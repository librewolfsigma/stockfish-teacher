"""W7: the probe boards must be LEGAL positions.

The telemetry round (scripts/speed_telemetry.py) caught it on real
games: 186 ValueErrors / 100 unmeasurable probes, one root cause —
the hanging and trapped gates pushed the cheapest attacker's capture
WITHOUT checking it was legal, and a PINNED attacker made the pushed
position invalid (king en prise).  The engine wrapper correctly
refuses invalid input, both probe attempts fail identically, and the
claim is dropped probe_unavailable — unmeasured, when the gate
actually knows the answer.  The fork gate already picks
LEGALLY-capturable targets (the oracle's own definition); hanging and
trapped now use the same instrument."""
from __future__ import annotations

import chess
import chess.pgn

from teacher.consequence import _capture_move, gate_hanging_facts
from teacher.types import Fact


def _hang_fact(fen: str, side: bool, square: str,
               attackers: list[str]) -> tuple[chess.Board, Fact]:
    board = chess.Board(fen)
    fact = Fact(kind="hanging", side=side, squares=[chess.parse_square(square)],
                data={"square": square, "piece": "p",
                      "attacker_squares": attackers})
    return board, fact


class _RecordingEval:
    """The dry-run eval_after: records probed boards, answers 0."""

    def __init__(self) -> None:
        self.boards: list[chess.Board] = []

    def __call__(self, board: chess.Board) -> int:
        self.boards.append(board.copy(stack=False))
        return 0


# a victim black pawn d5; white Nc3 attacks it and is PINNED against
# Ke1 by the black bishop b4 (b4-c3-d2-e1); white Rd1 also attacks it
# along the d-file and is free — the knight is the CHEAPER attacker
PINNED_CHEAPEST = "4k3/8/8/3p4/1b6/2N5/8/3RK3 w - - 0 1"
PINNED_ONLY = "4k3/8/8/3p4/1b6/2N5/8/4K3 w - - 0 1"


def test_capture_move_skips_a_pinned_cheapest_attacker() -> None:
    board, fact = _hang_fact(PINNED_CHEAPEST, False, "d5", ["c3", "d1"])
    cap = _capture_move(board, fact)
    assert cap is not None and cap.uci() == "d1d5", \
        "the pinned knight must be skipped for the free rook"
    after = board.copy(stack=False)
    after.push(cap)
    assert after.status() == chess.STATUS_VALID, \
        f"the pushed probe board must be legal ({after.status()!r})"


def test_capture_move_is_none_when_every_attacker_is_pinned() -> None:
    board, fact = _hang_fact(PINNED_ONLY, False, "d5", ["c3"])
    assert _capture_move(board, fact) is None, \
        "no legal capture exists: None, never a corrupted board"


def test_capture_move_promotion_still_works() -> None:
    # white pawn b7, black rook a8 (the victim): b7xa8 promotes — and
    # must be found legal (the S52 promo fix survives the rewrite)
    board, fact = _hang_fact("rn1qkbnr/1P3ppp/8/8/8/8/8/4K3 w - - 0 1",
                             False, "a8", ["b7"])
    cap = _capture_move(board, fact)
    assert cap is not None and cap.promotion == chess.QUEEN, cap


def test_hanging_gate_drops_all_pinned_claims_without_probing() -> None:
    board, fact = _hang_fact(PINNED_ONLY, False, "d5", ["c3"])
    record = _RecordingEval()
    kept, dropped = gate_hanging_facts([fact], board, record)
    assert kept == [], "a claim no attacker can legally act on must drop"
    assert dropped[0]["reason"] == "no_legal_capture", dropped
    assert record.boards == [], \
        "the gate knew the answer statically: zero probes, no invalid board"


def test_hanging_gate_probes_the_free_attacker_when_one_exists() -> None:
    board, fact = _hang_fact(PINNED_CHEAPEST, False, "d5", ["c3", "d1"])
    record = _RecordingEval()
    kept, dropped = gate_hanging_facts([fact], board, record)
    fens = [b.fen() for b in record.boards]
    assert all(chess.Board(f).status() == chess.STATUS_VALID for f in fens)
    rook_took = chess.Board("4k3/8/8/3R4/1b6/2N5/8/4K3 b - - 0 1").fen()
    assert rook_took in fens, \
        f"the probe must be the LEGAL capture's board, got {fens}"


def test_no_gate_board_is_ever_invalid() -> None:
    """The regression property: whatever the gates record is pushable
    and valid — the engine wrapper's ValueError guard never fires on
    a probe board again."""
    for fen, side, sq, atts in (
            (PINNED_CHEAPEST, False, "d5", ["c3", "d1"]),
            (PINNED_ONLY, False, "d5", ["c3"]),
            ("4k3/8/8/4p3/4Q3/8/8/4K3 w - - 0 1", False, "e5", ["e4"]),
    ):
        board, fact = _hang_fact(fen, side, sq, atts)
        record = _RecordingEval()
        gate_hanging_facts([fact], board, record)
        for b in record.boards:
            assert b.status() == chess.STATUS_VALID, \
                f"invalid probe board from {fen}: {b.fen()} ({b.status()!r})"


# ---------------------------------------------------- unjudgeable
# a capture that CHECKS the victim's king cannot be measured by the
# capture-fiction: the attacker is modelled out of turn, so the pushed
# board leaves the victim not-to-move in check (OPPOSITE_CHECK) — the
# exact board the engine wrapper refuses, and the exact fact class the
# oracle audit SKIPS (its status() check).  Drop, zero engine calls.
CHECKING_CAPTURE = "r2r4/1p3p1p/8/8/8/8/P2Q2PP/6K1 w - - 0 1"


def test_checking_capture_drops_without_probing() -> None:
    board, fact = _hang_fact(CHECKING_CAPTURE, True, "d1", ["d8"])
    record = _RecordingEval()
    kept, dropped = gate_hanging_facts([fact], board, record)
    assert kept == [], "the capture-fiction cannot judge a checking capture"
    assert dropped[0]["reason"] == "no_legal_capture", dropped
    assert record.boards == [], "no probe board may reach the engine"


def test_king_victim_never_probes() -> None:
    # a "hanging king" claim: capturing a king can never produce a
    # valid pushed board (NO_WHITE_KING) — skipped like the audit does
    board, fact = _hang_fact("4k3/8/8/8/8/4r3/8/4K3 w - - 0 1",
                             True, "e1", ["e3"])
    record = _RecordingEval()
    kept, dropped = gate_hanging_facts([fact], board, record)
    assert kept == []
    assert dropped[0]["reason"] == "no_legal_capture", dropped
    assert record.boards == [], record.boards
