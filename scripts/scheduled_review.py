#!/usr/bin/env python3
"""Scheduled-review runner: import -> summary/patterns/trends -> GitHub issue.

Called by .github/workflows/schedule.yml (GitHub's cron) and usable
locally as a dry-run.  Configuration comes from TEACHER_* env vars
(see teacher/automation.config_from_env).  The state directory holds
the previous batch so `teacher trends` can compare run-over-run.

Set TEACHER_NO_POST=1 for a local dry-run: the issue body is printed
instead of posted.
"""
from __future__ import annotations

import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from teacher.automation import (  # noqa: E402
    ISSUE_TITLE,
    build_report_markdown,
    config_from_env,
    old_snapshot_path,
    rotate_snapshot,
)

STATE_DIR = os.environ.get("TEACHER_STATE_DIR", ".teacher-state")


def _run(cmd: list[str]) -> str:
    print("+", " ".join(cmd), flush=True)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout + proc.stderr)
        raise SystemExit(f"command failed ({proc.returncode}): {' '.join(cmd)}")
    return proc.stdout


def _upsert_issue(body: str) -> None:
    existing = _run(["gh", "issue", "list", "--state", "open",
                     "--search", f"in:title {ISSUE_TITLE}",
                     "--json", "number",
                     ]).strip()
    if existing.startswith("[") and existing != "[]":
        number = existing.split('"number":')[1].split("}")[0].strip()
        _run(["gh", "issue", "edit", number, "--title", ISSUE_TITLE,
              "--body", body])
        print(f"updated issue #{number}")
    else:
        _run(["gh", "issue", "create", "--title", ISSUE_TITLE, "--body", body])
        print("created a new issue")


def main() -> int:
    site, user, games = config_from_env()
    os.makedirs(STATE_DIR, exist_ok=True)  # first run has no cache restore
    new_pgn = os.path.join(STATE_DIR, "games.pgn")
    _run([sys.executable, "-m", "teacher.cli", "import", site, user,
          "--games", str(games), "--out", new_pgn])
    summary = _run([sys.executable, "-m", "teacher.cli", "summary", new_pgn])
    patterns = _run([sys.executable, "-m", "teacher.cli", "patterns", new_pgn])
    drill_queue = _run([sys.executable, "-m", "teacher.cli", "drill-queue",
                        new_pgn, "--labels", "missed_mate,blunder",
                        "--limit", "5"])
    old = old_snapshot_path(STATE_DIR)
    trends = None
    if old is not None and os.path.abspath(old) != os.path.abspath(new_pgn):
        trends = _run([sys.executable, "-m", "teacher.cli", "trends",
                       old, new_pgn])
    stats_path = os.path.join(STATE_DIR, "drill_stats.json")
    drill_stats = None
    if os.path.exists(stats_path):
        from teacher.drill import load_stats, stats_summary
        drill_stats = stats_summary(load_stats(stats_path))
    rotate_snapshot(STATE_DIR, new_pgn)
    body = build_report_markdown(site, user, games, summary, patterns,
                                 trends, drill_queue_text=drill_queue,
                                 drill_stats_text=drill_stats)
    if os.environ.get("TEACHER_NO_POST") == "1":
        print(body)
        return 0
    _upsert_issue(body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
