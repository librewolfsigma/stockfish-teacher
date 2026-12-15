"""Structural checks on the scheduled-review workflow (no yaml dep).

The workflow IS the scheduled task: these assertions fail loudly if a
refactor drops the cron, the dispatch trigger, the issue permission or
the runner script call.
"""
from __future__ import annotations

WORKFLOW = ".github/workflows/schedule.yml"


def _text() -> str:
    with open(WORKFLOW, encoding="utf-8") as handle:
        return handle.read()


def test_workflow_has_cron_and_dispatch() -> None:
    text = _text()
    assert "schedule:" in text and "cron:" in text
    assert "workflow_dispatch" in text  # manual start must stay possible


def test_workflow_posts_an_issue_and_runs_the_script() -> None:
    text = _text()
    assert "issues: write" in text
    assert "scripts/scheduled_review.py" in text
    assert "actions/cache@v4" in text and "teacher-state-" in text
    assert "GH_TOKEN" in text
