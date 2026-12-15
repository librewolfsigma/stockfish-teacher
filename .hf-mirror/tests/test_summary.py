"""Tests for the one-page summary (engine-backed, like the report tests)."""
from __future__ import annotations

from teacher.summary import summary_report
from conftest import make_engine

TWO_GAMES = """[Event "Scholar"]
[Result "1-0"]

1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0

[Event "Legal"]
[Result "1-0"]

1. e4 e5 2. Bc4 d6 3. Nf3 Bg4 4. Nc3 g6 5. Nxe5 Bxd1 6. Bxf7+ Ke7 7. Nd5# 1-0
"""


def _review_two_games():
    from teacher.engine import Engine
    from teacher.explain import review_pgn_all
    with make_engine() as engine:
        return review_pgn_all(TWO_GAMES, engine)


def test_summary_states_games_moves_labels_accuracy() -> None:
    games = _review_two_games()
    text = summary_report(games)
    assert text.startswith("summary over 2 game(s), 20 moves")
    # label COUNTS differ by engine build (CI #17 lesson: apt SF labels
    # boundary moves differently than local SF19) - assert the shape, and
    # the one engine-independent fact: 3...Nf6 is a blunder on every build
    labels_line = next(line for line in text.splitlines()
                       if line.startswith("labels:"))
    assert "best" in labels_line and "blunder" in labels_line
    count_before = int(labels_line.split(" blunder")[0].split()[-1])
    assert count_before >= 1
    assert "accuracy (Lichess formula): overall" in text
    assert "weakest game: #" in text and "best: #" in text
    assert "weak moves:" in text and "top verified causes:" in text
    assert "position" in text  # replayable example FEN
    # both test games open 1.e4 e5 2.Bc4 -> Bishop's Opening (pure table
    # match, engine-independent)
    assert "openings: #1 Bishop's Opening (C23), #2 Bishop's Opening (C23)" \
        in text


def test_summary_is_deterministic() -> None:
    games = _review_two_games()
    assert summary_report(games) == summary_report(games)
