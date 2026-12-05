"""Drill-queue tests (engine-backed): the scheduled issue's daily queue."""
from __future__ import annotations
from conftest import make_engine

MISSED_MATE_GAME = '[Event "Missed mate"]\n[Result "*"]\n\n' \
                   "1. e4 e5 2. Bc4 Bc5 3. Qh5 Nf6 4. d3 *\n"

CLEAN_GAME = '[Event "Solid"]\n[Result "*"]\n\n' \
             "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O *\n"


def _review(pgn_text):
    from teacher.engine import Engine
    from teacher.explain import review_pgn_all
    with make_engine() as engine:
        return review_pgn_all(pgn_text, engine)


def test_queue_lists_the_missed_mate() -> None:
    from teacher.drill import queue_report
    games = _review(MISSED_MATE_GAME)
    text = queue_report(games, labels=("missed_mate", "blunder"), limit=5)
    assert text.startswith("drill queue: 2 actionable position(s)")
    # the queue shows the classification label; the missed-mate nature
    # is carried by the verified explanation
    assert "[blunder] move 4 (White): played d3, best Qxf7#" in text
    assert "mate in one" in text
    assert "FEN:" in text and "why:" in text


def test_queue_respects_limit_and_reports_empty() -> None:
    from teacher.drill import queue_report
    games = _review(MISSED_MATE_GAME)
    text = queue_report(games, labels=("missed_mate", "blunder"), limit=1)
    assert text.splitlines()[0].endswith("showing top 1")
    assert text.count("FEN:") == 1
    clean = queue_report(_review(CLEAN_GAME))
    assert "nothing to drill" in clean  # honest when the batch is clean
