"""Automation-helper tests (pure, no network, no engine)."""
from __future__ import annotations

import os

from teacher.automation import (
    ISSUE_TITLE,
    build_report_markdown,
    config_from_env,
    old_snapshot_path,
    rotate_snapshot,
)


def test_config_defaults_and_env(tmp_path=None) -> None:
    assert config_from_env({}) == ("lichess", "thibault", 10)
    env = {"TEACHER_SITE": "chesscom", "TEACHER_USER": "alice",
           "TEACHER_GAMES": "5"}
    assert config_from_env(env) == ("chesscom", "alice", 5)


def test_config_rejects_zero_games() -> None:
    try:
        config_from_env({"TEACHER_GAMES": "0"})
    except ValueError:
        return
    raise AssertionError("expected ValueError for TEACHER_GAMES=0")


def test_snapshot_rotation(tmp_path) -> None:
    state = str(tmp_path / "state")
    assert old_snapshot_path(state) is None  # first run: nothing yet
    os.makedirs(state)
    new_pgn = tmp_path / "games.pgn"
    new_pgn.write_text("[Event \"x\"]\n")
    rotate_snapshot(state, str(new_pgn))
    old = old_snapshot_path(state)
    assert old is not None and old.endswith("prev_games.pgn")
    assert open(old, encoding="utf-8").read() == "[Event \"x\"]\n"


def test_report_markdown_sections() -> None:
    md = build_report_markdown("lichess", "thibault", 10,
                               "summary over 1 game(s)",
                               "pattern report", None)
    assert "# Scheduled teacher review" in md
    assert "`lichess` user `thibault`" in md
    assert "## Summary" in md and "summary over 1 game(s)" in md
    assert "## Patterns" in md and "pattern report" in md
    assert "first run" in md  # no trends yet -> honest placeholder
    assert "## Drill queue" not in md  # optional sections stay absent
    assert "## Drill progress" not in md
    md2 = build_report_markdown("lichess", "thibault", 10, "s", "p",
                                "trends: old vs new")
    assert "## Trends vs the previous scheduled run" in md2
    assert "trends: old vs new" in md2
    md3 = build_report_markdown("lichess", "thibault", 10, "s", "p", None,
                                drill_queue_text="drill queue: 3",
                                drill_stats_text="all-time play record")
    # A6: the drill queue LEADS the body as the "Start here" invitation
    assert "## Start here" in md3 and "drill queue: 3" in md3
    assert md3.index("## Start here") < md3.index("## Summary")
    assert "## Drill progress (all-time)" in md3
    assert "all-time play record" in md3
    assert ISSUE_TITLE == "Scheduled teacher review"
