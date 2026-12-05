"""Drill stats persistence tests (injected IO, no engine needed)."""
from __future__ import annotations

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
