"""Engine-backed test for the cross-game pattern report: reviews a two-game
PGN (Scholar's mate + Légal's mate) and checks the report's contract --
counts line, at least one verified-cause pattern with a replayable FEN."""
from __future__ import annotations

from pathlib import Path

from teacher.config import REVIEW_TIME_S
from teacher.engine import Engine
from teacher.explain import review_pgn_all
from teacher.patterns import pattern_report
from conftest import make_engine

TWO_GAMES = """[Event "Scholar"]
[Result "1-0"]

1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0

[Event "Legal"]
[Result "1-0"]

1. e4 e5 2. Bc4 d6 3. Nf3 Bg4 4. Nc3 g6 5. Nxe5 Bxd1 6. Bxf7+ Ke7 7. Nd5# 1-0
"""


def test_pattern_report_on_two_real_games() -> None:
    with make_engine() as engine:
        reviews = review_pgn_all(TWO_GAMES, engine, time_s=REVIEW_TIME_S)
    report = pattern_report(reviews)
    assert "2 game(s)" in report
    assert "weak move" in report
    # the weak moves in these games involve mate flags (Nf6?? walks into
    # Qxf7#; Bxd1?? loses to Nd5#) -- the report must cite them with FENs
    assert "walked_into_mate" in report or "missed_mate" in report
    assert "position " in report  # every pattern line carries its FEN
    assert report.rstrip().endswith("check the fact on the board.")
