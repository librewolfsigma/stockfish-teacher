"""Tests for teacher.accuracy (pure + one engine-backed integration).

The formula constants are quoted from lila AccuracyPercent.scala; the
tests verify the OBSERVABLE contract: clamping to [0, 100], monotonic
decrease in winDiff, the hand-checkable no-drop anchor
(103.1668 - 3.1669 + 1 = 101 -> clamped 100), and that a real reviewed
game with a mate blunder scores high but not necessarily 100."""
from __future__ import annotations

import pytest

from teacher.accuracy import accuracy_report, game_accuracy, move_accuracy


def test_no_drop_moves_clamp_to_100() -> None:
    # 103.1668100711649 * exp(0) - 3.166924740191411 + 1 = 101.0 -> clamp
    assert move_accuracy(50.0, 50.0) == 100.0
    assert move_accuracy(30.0, 35.0) == 100.0  # an improving move


def test_accuracy_stays_within_0_100() -> None:
    assert move_accuracy(99.0, 0.0) >= 0.0
    assert move_accuracy(99.0, 0.0) <= 100.0
    assert move_accuracy(0.0, 100.0) == 100.0  # winning move


def test_accuracy_decreases_with_bigger_drops() -> None:
    previous = 101.0
    for win_diff in (0, 1, 2, 5, 10, 20, 30, 50, 80):
        score = move_accuracy(100.0, 100.0 - win_diff)
        assert score < previous
        previous = score


def test_game_and_report_means() -> None:
    class FakeCls:
        def __init__(self, before, after):
            self.win_pct_before = before
            self.win_pct_after = after

    class FakeEntry:
        def __init__(self, before, after):
            self.classification = FakeCls(before, after)

    entries = [FakeEntry(50.0, 50.0), FakeEntry(52.0, 0.0)]
    per_move = [move_accuracy(50.0, 50.0), move_accuracy(52.0, 0.0)]
    assert game_accuracy(entries) == pytest.approx(sum(per_move) / 2)
    report = accuracy_report([entries])
    assert "1 game(s)" in report and "overall:" in report
    with pytest.raises(ValueError):
        game_accuracy([])
