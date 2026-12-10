"""W5.1 plan evolution: weekly goals from the cause-count trends, each
graded next week from the SAME data (the same entry_causes rules as
the plan, the drill tags and the pattern report -- no surface can
disagree about what caused what).

Honesty pinned here: the goal target is stated arithmetic (cut in
half, GOAL_CUT = 2 in config), never invented; undated games are
EXCLUDED and counted (a week is never guessed from move counts); a
goal with no next week in the corpus is published but NOT graded
(stated); the empty case is honest.
"""
from __future__ import annotations

from teacher.evolution import (grade_goals, goals_report, week_of,
                               weekly_cause_counts, weekly_goals)


def _entry(label="blunder", missed_mate=False, walked=False):
    cls = type("C", (), {"label": label, "win_pct_before": 60.0,
                         "win_pct_after": 20.0,
                         "missed_mate": missed_mate,
                         "walked_into_mate": walked})
    return type("E", (), {"classification": cls, "color": False,
                          "facts": [], "san": "e4",
                          "fen_before":
                              "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/"
                              "RNBQKBNR w KQkq - 0 1",
                          "best_line_after": None,
                          "ply": 0, "move_number": 1, "is_black": False})()


def test_week_of_pgn_dates() -> None:
    assert week_of("2026.12.01") == "2026-W49"   # verified by datetime
    assert week_of("2026.12.08") == "2026-W50"
    assert week_of("????.??.??") is None
    assert week_of(None) is None
    assert week_of("not a date") is None


def test_undated_games_excluded_and_counted() -> None:
    games = [[_entry(missed_mate=True)], [_entry(missed_mate=True)]]
    dates = [None, "2026.12.01"]
    text = goals_report(games, dates)
    assert "1 undated game(s) excluded" in text
    assert "week 2026-W49 (1 game(s))" in text


def test_counts_use_the_same_cause_rules() -> None:
    games = [[_entry(missed_mate=True), _entry(walked=True)],
             [_entry(missed_mate=True)]]
    dates = ["2026.12.01", "2026.12.01"]
    text = goals_report(games, dates)
    assert "missed_mate 2" in text and "walked_into_mate 1" in text


def test_goal_target_is_cut_in_half() -> None:
    games = [[_entry(missed_mate=True), _entry(missed_mate=True),
              _entry(missed_mate=True), _entry(missed_mate=True)]]
    counts, _ = weekly_cause_counts(games, ["2026.12.01"])
    goals = weekly_goals(counts)
    assert goals[0].count == 4 and goals[0].target == 2


def test_goal_history_cites_all_weeks() -> None:
    g1 = [_entry(missed_mate=True), _entry(missed_mate=True)]
    g2 = [_entry(missed_mate=True), _entry(missed_mate=True),
          _entry(missed_mate=True), _entry(missed_mate=True)]
    counts, _ = weekly_cause_counts(
        [g1, g2], ["2026.12.01", "2026.12.08"])
    goals = weekly_goals(counts)
    assert [g.week for g in goals] == ["2026-W49", "2026-W50"]
    assert goals[0].count == 2 and goals[1].count == 4
    # the trend history is the same for both (one cause, all weeks)
    assert goals[0].history == {"2026-W49": 2, "2026-W50": 4}
    assert goals[1].history == goals[0].history


def test_grading_against_the_next_week() -> None:
    g1 = [_entry(missed_mate=True), _entry(missed_mate=True),
          _entry(missed_mate=True), _entry(missed_mate=True)]  # 4 -> 2
    g2 = [_entry(missed_mate=True), _entry(missed_mate=True)]  # achieved
    g3 = [_entry(missed_mate=True), _entry(missed_mate=True),
          _entry(missed_mate=True), _entry(missed_mate=True),
          _entry(missed_mate=True), _entry(missed_mate=True)]  # 6, no next
    counts, _ = weekly_cause_counts([g1, g2, g3],
                                    ["2026.12.01", "2026.12.08",
                                     "2026.12.15"])
    goals = weekly_goals(counts)
    grades = grade_goals(goals, counts)
    by_week = {g.goal.week: g for g in grades}
    assert by_week["2026-W49"].achieved is True   # 2 <= target 2
    assert by_week["2026-W50"].achieved is False  # 6 > target 2
    assert by_week["2026-W51"].graded_week is None  # no next week yet


def test_last_week_goal_stated_not_graded() -> None:
    counts, _ = weekly_cause_counts([[_entry(missed_mate=True)]],
                                    ["2026.12.01"])
    goals = weekly_goals(counts)
    grades = grade_goals(goals, counts)
    assert grades[0].graded_week is None and grades[0].achieved is None
    text = goals_report([[_entry(missed_mate=True)]], ["2026.12.01"])
    assert "no next week in the corpus yet" in text


def test_no_causes_empty_honesty() -> None:
    games = [[_entry(label="best")]]
    dates = ["2026.12.01"]
    text = goals_report(games, dates)
    assert "no verified causes" in text or "no goals" in text


def test_report_lines_deterministic() -> None:
    g1 = [_entry(missed_mate=True), _entry(missed_mate=True),
          _entry(missed_mate=True), _entry(missed_mate=True)]
    g2 = [_entry(missed_mate=True), _entry(missed_mate=True)]
    text = goals_report([g1, g2], ["2026.12.01", "2026.12.08"])
    assert "weekly goals" in text
    assert "week 2026-W49 (1 game(s)): missed_mate 4" in text
    assert ("goal missed_mate: 4 -> 2 by next week -- graded "
            "2026-W50: 2 occurrence(s) (achieved)") in text
    assert "week 2026-W50 (1 game(s)): missed_mate 2" in text
    assert "goal missed_mate: 2 -> 1 (no next week in the corpus " \
           "yet: grade it when next week's games are analyzed)" in text


def test_cli_end_to_end(tmp_path, capsys) -> None:
    from conftest import require_stockfish
    require_stockfish()
    from teacher import cli
    pgn = tmp_path / "goals.pgn"
    # two dated games with a real (engine-verified) collapse each
    pgn.write_text(
        '[Event "a"]\n[White "A"]\n[Black "B"]\n[Date "2026.12.01"]\n'
        '[Result "1-0"]\n\n'
        "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. b4 Bxb4 5. Nxe5 Nxe5 1-0\n"
        "\n"
        '[Event "b"]\n[White "A"]\n[Black "C"]\n[Date "2026.12.08"]\n'
        '[Result "1-0"]\n\n'
        "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. b4 Bxb4 5. Nxe5 Nxe5 1-0\n",
        encoding="utf-8")
    rc = cli.main(["goals", str(pgn), "--review-time", "0.05"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "weekly goals" in out
    assert "2026-W49" in out and "2026-W50" in out
