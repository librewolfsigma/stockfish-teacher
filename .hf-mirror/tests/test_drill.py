"""Headless drill-session tests (no engine, no stdin): the reply/say
callables are injected, so the interaction is scripted."""
from __future__ import annotations

import teacher.drill as drill
from teacher.drill import Drill, ask_once, build_drills, run_session

START = chess_start = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def fake_drill(**overrides) -> Drill:
    base = dict(fen_before=START, san="f3", label="blunder",
                best_san="e4", best_uci="e2e4",
                explanation="opens the king's diagonal", move_number=1,
                is_black=False)
    base.update(overrides)
    return Drill(**base)


def test_correct_answer_is_accepted() -> None:
    ok, feedback = ask_once(fake_drill(), "e4")
    assert ok and "Correct" in feedback and "e4" in feedback


def test_uci_answer_is_accepted() -> None:
    ok, feedback = ask_once(fake_drill(), "e2e4")
    assert ok and "Correct" in feedback


def test_wrong_answer_reveals_verified_better() -> None:
    ok, feedback = ask_once(fake_drill(), "Nf3")
    assert not ok
    assert "Better: e4" in feedback and "king's diagonal" in feedback


def test_unparsable_answer_is_a_retry_not_a_verdict() -> None:
    ok, feedback = ask_once(fake_drill(), "xyz")
    assert not ok and "could not parse" in feedback


def test_session_counts_and_scripted_replies(capsys) -> None:
    drills = [fake_drill(), fake_drill(san="f6", label="mistake")]
    replies = iter(["Nf3", "e4", "e4"])  # wrong, right, right
    summary = run_session(drills, reply=lambda: next(replies))
    out = capsys.readouterr().out
    assert summary == "2/3"
    assert "drill 1/2" in out and "drill 2/2" in out
    assert "was a blunder" in out and "was a mistake" in out


def test_skip_and_quit(capsys) -> None:
    drills = [fake_drill(), fake_drill(san="f6")]
    replies = iter(["skip", "q"])
    summary = run_session(drills, reply=lambda: next(replies))
    assert summary == "0/0"
    out = capsys.readouterr().out
    assert "drill 2/2" in out  # skip advanced to the second drill


def test_no_drills_message(capsys) -> None:
    assert run_session([], reply=lambda: "") == "0/0"
    assert "no drills" in capsys.readouterr().out


def test_build_drills_filters_by_label_and_drops_engineless() -> None:
    class FakeCls:
        def __init__(self, label):
            self.label = label
            self.win_pct_before = 80.0  # v0.3.0: drills store the best
            # line's win% so alternative winning answers can grade

    class FakeEntry:
        def __init__(self, label, fen, best):
            self.classification = FakeCls(label)
            self.fen_before = fen
            self.best_line_before = best
            self.what_happened = ["hanging queen on e5"]
            self.move_number = 3
            self.is_black = True
            self.san = "Nf6"

    best = type("L", (), {"moves": [__import__("chess").Move.from_uci("g1f3")]})()
    entries = [
        FakeEntry("blunder", START, None),          # no engine line -> dropped
        FakeEntry("blunder", START, best),          # kept
        FakeEntry("mistake", START, best),          # filtered out by label
    ]
    drills = build_drills(entries, labels=("blunder",))
    assert len(drills) == 1
    assert drills[0].best_san == "Nf3"
    assert drills[0].explanation == "hanging queen on e5"
    assert drills[0].is_black
    # the fake's move is not replayable on its own board, so no verifiable
    # causes are claimed (v0.7.0 fail-open policy in build_drills)
    assert drills[0].causes == frozenset()
