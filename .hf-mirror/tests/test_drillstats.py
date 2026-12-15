"""Drill stats persistence tests (injected IO, no engine needed)."""
from __future__ import annotations

import json
from datetime import date, timedelta

from teacher.drill import Drill, load_stats, run_session, stats_summary

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def make_drill(fen=START):
    return Drill(fen_before=fen, san="Nf3", label="blunder", best_san="Nf3",
                 best_uci="g1f3", explanation="test", move_number=1,
                 is_black=False)


def test_solved_first_try_recorded(tmp_path) -> None:
    path = str(tmp_path / "stats.json")
    said = []
    result = run_session([make_drill()], reply=lambda: "Nf3",
                         say=said.append, stats_path=path)
    assert result == "1/1"
    stats = load_stats(path)
    entry = stats[START]
    assert entry["solved"] == 1 and entry["asked"] == 1
    assert entry["last"] == "solved"
    assert any("all-time" in s for s in said)


def test_wrong_then_correct_counts_two_asked(tmp_path) -> None:
    path = str(tmp_path / "stats.json")
    answers = iter(["e4", "Nf3"])
    result = run_session([make_drill()], reply=lambda: next(answers),
                         say=lambda s: None, stats_path=path)
    assert result == "1/2"
    assert load_stats(path)[START]["asked"] == 2


def test_sessions_merge_across_runs(tmp_path) -> None:
    path = str(tmp_path / "stats.json")
    run_session([make_drill()], reply=lambda: "Nf3", say=lambda s: None,
                stats_path=path)
    run_session([make_drill()], reply=iter(["e4", "q"]).__next__,
                say=lambda s: None, stats_path=path)  # wrong, then quit
    run_session([make_drill()], reply=lambda: "Nf3", say=lambda s: None,
                stats_path=path)
    entry = load_stats(path)[START]
    assert entry["solved"] == 2 and entry["asked"] == 3
    assert entry["last"] == "solved"


def test_skip_records_skipped_not_asked(tmp_path) -> None:
    path = str(tmp_path / "stats.json")
    result = run_session([make_drill()], reply=lambda: "s",
                         say=lambda s: None, stats_path=path)
    assert result == "0/0"
    entry = load_stats(path)[START]
    assert entry["skipped"] == 1 and entry["asked"] == 0


def test_quit_mid_drill_records_missed(tmp_path) -> None:
    path = str(tmp_path / "stats.json")
    answers = iter(["e4", "q"])
    result = run_session([make_drill()], reply=lambda: next(answers),
                         say=lambda s: None, stats_path=path)
    assert result == "0/1"
    entry = load_stats(path)[START]
    assert entry["asked"] == 1 and entry["solved"] == 0
    assert entry["last"] == "missed"


def test_corrupt_stats_file_does_not_break_session(tmp_path) -> None:
    path = tmp_path / "broken.json"
    path.write_text("{{{{", encoding="utf-8")
    said = []
    result = run_session([make_drill()], reply=lambda: "Nf3",
                         say=said.append, stats_path=str(path))
    assert result == "1/1"
    assert load_stats(str(path))[START]["solved"] == 1


def test_eof_on_stdin_quits_cleanly(tmp_path) -> None:
    path = str(tmp_path / "stats.json")
    said = []
    result = run_session([make_drill()], reply=lambda: "s",
                         say=said.append, stats_path=path)
    assert result == "0/0"  # skip path still records
    # EOF mid-session (piped input exhausted / Ctrl-D) must not raise:
    # first answer is a wrong move, then the callable raises EOFError
    answers = iter(["e4"])
    def flaky_reply():
        try:
            return next(answers)
        except StopIteration:
            raise EOFError
    result = run_session([make_drill()], reply=flaky_reply,
                         say=lambda s: None, stats_path=path)
    assert result == "0/1" and load_stats(path)[START]["last"] == "missed"


def test_summary_names_weakest_positions(tmp_path) -> None:
    stats = {START: {"solved": 0, "asked": 3, "skipped": 0,
                     "label": "blunder", "last": "missed"}}
    text = stats_summary(stats)
    assert "0/3 solved (0%)" in text and "weakest" in text


# --- Group 3: a wrong-shaped stats file starts empty, never raises --------
def test_drill_load_stats_non_dict_starts_empty(tmp_path) -> None:
    for text in ("[]", "null", '"a string"', "{corrupt"):
        path = tmp_path / "d.json"
        path.write_text(text, encoding="utf-8")
        assert load_stats(str(path)) == {}, f"{text!r} must load empty"


# --- W2.1: SM-2-lite retention schedule (schedule changes never touch
# --- the verified content of a drill: only the four schedule fields) ------
def test_schedule_update_first_solve_one_day() -> None:
    from teacher.drill import schedule_update
    entry: dict = {}
    schedule_update(entry, solved=True, skipped=False,
                    today=date(2026, 12, 10))
    assert entry["interval"] == 1 and entry["streak"] == 1
    assert entry["ease"] == 2.5
    assert entry["due"] == "2026-12-11"


def test_schedule_ladder_second_six_then_times_ease() -> None:
    from teacher.drill import schedule_update
    entry: dict = {}
    schedule_update(entry, True, False, today=date(2026, 12, 10))
    schedule_update(entry, True, False, today=date(2026, 12, 11))
    assert entry["interval"] == 6 and entry["streak"] == 2
    schedule_update(entry, True, False, today=date(2026, 12, 17))
    assert entry["interval"] == 15 and entry["streak"] == 3  # round(6 * 2.5)
    assert entry["due"] == "2027-01-01"


def test_miss_resets_interval_and_drops_ease() -> None:
    from teacher.drill import schedule_update
    entry = {"interval": 15, "ease": 2.5, "streak": 3}
    schedule_update(entry, solved=False, skipped=False,
                    today=date(2026, 12, 10))
    assert entry["interval"] == 1 and entry["streak"] == 0
    assert entry["ease"] == 2.3
    assert entry["due"] == "2026-12-11"


def test_ease_never_drops_below_floor() -> None:
    from teacher.drill import schedule_update
    entry = {"interval": 6, "ease": 1.3}
    schedule_update(entry, False, False, today=date(2026, 12, 10))
    assert entry["ease"] == 1.3


def test_skip_is_not_a_verdict() -> None:
    from teacher.drill import schedule_update
    entry = {"interval": 6, "ease": 2.0, "streak": 2, "due": "2026-12-01"}
    before = dict(entry)
    schedule_update(entry, solved=False, skipped=True,
                    today=date(2026, 12, 10))
    assert entry["interval"] == before["interval"]
    assert entry["ease"] == before["ease"]
    assert entry["streak"] == before["streak"]
    assert entry["due"] == before["due"]


def test_interval_caps_at_a_year() -> None:
    from teacher.drill import schedule_update
    entry = {"interval": 400, "ease": 2.5, "streak": 10}
    schedule_update(entry, True, False, today=date(2026, 12, 10))
    assert entry["interval"] == 365


def test_session_records_schedule_fields(tmp_path) -> None:
    path = str(tmp_path / "stats.json")
    run_session([make_drill()], reply=lambda: "Nf3", say=lambda s: None,
                stats_path=path)
    entry = load_stats(path)[START]
    assert entry["interval"] == 1 and entry["streak"] == 1
    assert entry["ease"] == 2.5
    date.fromisoformat(entry["due"])  # a real ISO date
    # the verified content is untouched by the schedule
    assert entry["solved"] == 1 and entry["asked"] == 1
    assert entry["last"] == "solved"


def test_due_fens_selects_due_and_overdue() -> None:
    from teacher.drill import due_fens
    stats = {
        "fenA": {"asked": 2, "due": "2026-12-09"},  # overdue
        "fenB": {"asked": 1, "due": "2026-12-10"},  # due today
        "fenC": {"asked": 1, "due": "2026-12-11"},  # future: not due
        "fenD": {"asked": 0, "due": "2026-12-01"},  # skipped-only: excluded
        "fenE": {"asked": 2},                       # pre-W2.1: overdue
        "fenF": {"asked": 2, "due": "garbage"},     # corrupt: fail open
    }
    due = due_fens(stats, today=date(2026, 12, 10))
    assert due == ["fenE", "fenA", "fenB", "fenF"]  # (no due, then by due)


# --- W2.2: teacher due + plan integration ---------------------------------
def test_due_report_lists_due_positions(tmp_path, capsys) -> None:
    from teacher.cli import cmd_due
    path = tmp_path / "stats.json"
    path.write_text(json.dumps({
        # dues RELATIVE to the real clock: cmd_due uses date.today() and
        # the calendar rolled over mid-project (2026-12-10 -> 12-11),
        # turning yesterday's "future" position due -- the contract is
        # one due + one future, on every calendar day
        "fenA": {"asked": 2, "solved": 2, "skipped": 0, "label": "blunder",
                 "last": "solved", "interval": 6, "ease": 2.5, "streak": 2,
                 "due": (date.today() - timedelta(days=2)).isoformat()},
        "fenB": {"asked": 1, "solved": 1, "skipped": 0, "label": "mistake",
                 "last": "solved", "interval": 1, "ease": 2.5, "streak": 1,
                 "due": (date.today() + timedelta(days=1)).isoformat()},  # future: not listed
    }), encoding="utf-8")
    rc = cmd_due(type("A", (), {"stats": str(path)})())
    out = capsys.readouterr().out
    assert rc == 0
    assert "due today: 1 position(s)" in out
    assert "[blunder] streak 2, interval 6d" in out
    assert "fenA" in out
    assert "fenB" not in out


def test_due_report_empty_schedule(tmp_path, capsys) -> None:
    from teacher.cli import cmd_due
    path = tmp_path / "stats.json"
    path.write_text("{}", encoding="utf-8")
    rc = cmd_due(type("A", (), {"stats": str(path)})())
    out = capsys.readouterr().out
    assert rc == 0 and "nothing due" in out


# --- W2.3: the memory remembers WHEN drills happened ----------------------
def test_record_writes_last_played_and_history() -> None:
    from teacher.drill import _record
    stats: dict = {}
    _record(stats, make_drill(), 1, True, False, today=date(2026, 12, 3))
    entry = stats[START]
    assert entry["last_played"] == "2026-12-03"
    assert entry["history"] == ["2026-12-03"]
    _record(stats, make_drill(), 1, False, False, today=date(2026, 12, 7))
    assert entry["history"] == ["2026-12-03", "2026-12-07"]
    assert entry["last_played"] == "2026-12-07"


def test_record_skip_appends_no_history() -> None:
    from teacher.drill import _record
    stats: dict = {}
    _record(stats, make_drill(), 0, False, True, today=date(2026, 12, 3))
    entry = stats[START]
    assert "history" not in entry and "last_played" not in entry


def test_history_capped_at_ten() -> None:
    from teacher.drill import _record
    stats: dict = {}
    for day in range(1, 13):
        _record(stats, make_drill(), 1, True, False,
                today=date(2026, 1, day))
    entry = stats[START]
    assert len(entry["history"]) == 10
    assert entry["history"][-1] == "2026-01-12"
