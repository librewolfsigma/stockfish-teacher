"""Guard unit tests (pure, no engine): near_boundary logic + the short
circuit that leaves non-borderline labels untouched."""
from __future__ import annotations

import chess

from teacher.classify import MoveClassification
from teacher.guard import GUARD_LABELS, near_boundary, escalate_if_needed


def _cls(label: str, loss: float) -> MoveClassification:
    return MoveClassification(label=label, win_pct_before=50.0,
                              win_pct_after=50.0 - loss, loss=loss)


def test_near_boundary_truth_table() -> None:
    # near_boundary is pure geometry: any loss within 10 of the 20 or 30
    # boundary is "near" -- the LABEL gate decides escalation, not this
    assert near_boundary(20.5)
    assert near_boundary(24.0)
    assert near_boundary(29.0)
    assert near_boundary(12.0)   # 8 below the 20 boundary
    assert near_boundary(16.0)
    assert near_boundary(31.0)   # blunder, 1 above the 30 boundary
    assert not near_boundary(4.0)   # 16 from the nearest boundary
    assert not near_boundary(45.0)  # 15 from the nearest boundary


def test_non_borderline_labels_short_circuit_without_engine() -> None:
    board = chess.Board()
    move = chess.Move.from_uci("e2e4")
    for label in ("best", "good", "inaccuracy"):
        result = escalate_if_needed(board, board.copy(), move, chess.WHITE,
                                    engine=None, cache=None,
                                    shallow=_cls(label, 2.0))
        assert result == (_cls(label, 2.0), None, None, False)
    # a far-from-boundary blunder also never escalates (engine untouched)
    result = escalate_if_needed(board, board.copy(), move, chess.WHITE,
                                engine=None, cache=None,
                                shallow=_cls("blunder", 55.0))
    assert result[3] is False


def test_guard_labels_are_the_full_block_pair() -> None:
    assert GUARD_LABELS == ("mistake", "blunder")
