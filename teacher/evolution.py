"""W5.1 plan evolution: weekly goals from the cause-count trends, each
graded next week from the SAME data.

The goals use the same verified causes as everything else
(entry_causes -- the plan, the drill tags and the pattern report share
the rules, so no surface can disagree about what caused what).  A
week is the ISO week of the game's Date header; games without a
usable date are EXCLUDED and counted, never bucketed by guesswork.

The target is stated arithmetic (cut the count in half, GOAL_CUT = 2
in config): goal = "cause N -> target by next week".  Grading runs
the SAME counting function on the next week's games -- achieved when
the next week's count is at or below the target.  A goal with no next
week in the corpus is published but NOT graded, and the report says
so.  Drill solve rates would be a second trend input, but no solve
store exists yet, so goals currently use cause counts only (stated
here rather than pretending otherwise).
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta

from .config import GOAL_CUT
from .patterns import entry_causes, weak_moves

UNDATED = "undated"


@dataclass
class WeeklyGoal:
    """One cause's reduction goal for one week."""

    week: str
    cause: str
    count: int                      # the goal week's count
    target: int                     # max(0, count // GOAL_CUT)
    history: dict[str, int] = field(default_factory=dict)


@dataclass
class GoalGrade:
    """The goal graded against the next week's data (or not graded)."""

    goal: WeeklyGoal
    graded_week: str | None = None
    graded_count: int | None = None
    achieved: bool | None = None


def week_of(date_str: str | None) -> str | None:
    """The ISO week of a PGN Date header ("2026.12.01"), or None."""
    if not date_str or "?" in date_str:
        return None
    try:
        day = date.fromisoformat(date_str.replace(".", "-"))
    except ValueError:
        return None
    iso = day.isocalendar()
    monday = date.fromisocalendar(iso[0], iso[1], 1)
    return f"{monday.isocalendar()[0]}-W{monday.isocalendar()[1]:02d}"


def weekly_cause_counts(
        games: list[list[object]],
        dates: list[str | None]) -> tuple[dict[str, Counter[str]], int]:
    """week -> Counter(cause -> count) using entry_causes; returns the
    excluded (undated) game count too."""
    counts: dict[str, Counter[str]] = {}
    excluded = 0
    for game_index, entries in enumerate(games):
        week = week_of(dates[game_index] if game_index < len(dates)
                       else None)
        if week is None:
            excluded += 1
            continue
        bucket = counts.setdefault(week, Counter())
        for _idx, entry in weak_moves([entries]):
            for kind in entry_causes(entry):
                bucket[kind] += 1
    return counts, excluded


def weekly_game_counts(
        games: list[list[object]],
        dates: list[str | None]) -> dict[str, int]:
    """week -> the number of DATED games in it (undated excluded)."""
    out: dict[str, int] = {}
    for game_index in range(len(games)):
        week = week_of(dates[game_index] if game_index < len(dates)
                       else None)
        if week is not None:
            out[week] = out.get(week, 0) + 1
    return out


def weekly_goals(counts: dict[str, Counter[str]]) -> list[WeeklyGoal]:
    """Goals for every cause of every week (each is graded against
    that week's successor when the data exists), most frequent first,
    ties alphabetical, so the report is deterministic."""
    goals: list[WeeklyGoal] = []
    for week in sorted(counts):
        for cause in sorted(counts[week],
                            key=lambda kind: (-counts[week][kind], kind)):
            count = counts[week][cause]
            goals.append(WeeklyGoal(
                week, cause, count, max(0, count // GOAL_CUT),
                {wk: counter[cause] for wk, counter in
                 sorted(counts.items()) if counter[cause]}))
    return goals


def grade_goals(goals: list[WeeklyGoal],
                counts: dict[str, Counter[str]]) -> list[GoalGrade]:
    """Each goal graded against the week AFTER its own (the successor
    in the sorted week list); the latest week's goals stay ungraded."""
    weeks = sorted(counts)
    grades: list[GoalGrade] = []
    for goal in goals:
        index = weeks.index(goal.week)
        if index + 1 < len(weeks):
            nxt = weeks[index + 1]
            count = counts[nxt][goal.cause]
            grades.append(GoalGrade(goal, nxt, count,
                                    count <= goal.target))
        else:
            grades.append(GoalGrade(goal))
    return grades


def goals_report(games: list[list[object]],
                 dates: list[str | None]) -> str:
    """The rendered report (deterministic: weeks sorted, goals by
    count then name)."""
    counts, excluded = weekly_cause_counts(games, dates)
    game_counts = weekly_game_counts(games, dates)
    weeks = [week for week in sorted(counts) if counts[week]]
    header = ["weekly goals (target = cut the count in half; "
              "goals use verified cause counts; drill solve rates are "
              "not stored yet)"]
    if excluded:
        header.append(f"({excluded} undated game(s) excluded: a week "
                      "is never guessed)")
    if not weeks:
        header.append("(no dated games with verified causes in this "
                      "corpus: no goals)")
        return "\n".join(header)
    lines = list(header)
    grades_by_week: dict[str, list[GoalGrade]] = {}
    for grade in grade_goals(weekly_goals(counts), counts):
        grades_by_week.setdefault(grade.goal.week, []).append(grade)
    for week in weeks:
        counter = counts[week]
        summary = ", ".join(
            f"{kind} {counter[kind]}"
            for kind in sorted(counter,
                               key=lambda kind: (-counter[kind], kind)))
        lines.append(f"week {week} "
                     f"({game_counts.get(week, 0)} game(s)): {summary}")
        for grade in grades_by_week.get(week, []):
            goal = grade.goal
            if grade.graded_week is None:
                lines.append(
                    f"  goal {goal.cause}: {goal.count} -> {goal.target} "
                    "(no next week in the corpus yet: grade it when "
                    "next week's games are analyzed)")
            else:
                verdict = "achieved" if grade.achieved else "not yet"
                lines.append(
                    f"  goal {goal.cause}: {goal.count} -> {goal.target} "
                    f"by next week -- graded {grade.graded_week}: "
                    f"{grade.graded_count} occurrence(s) ({verdict})")
    return "\n".join(lines)
