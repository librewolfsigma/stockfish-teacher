"""Tests for the static HTML report (engine-backed: a real two-game review
feeds the generator)."""
from __future__ import annotations

from pathlib import Path

from teacher.report import build_report, report_to_file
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


def test_report_is_self_contained_and_real() -> None:
    games = _review_two_games()
    document = build_report(games, title="My report")
    assert document.startswith("<!DOCTYPE html>")
    assert 'name="viewport"' in document  # responsive per repo HTML rules
    assert "<style>" in document and "src=" not in document  # no externals
    assert "Overall accuracy" in document
    assert "Recurring verified patterns" in document
    assert "Lichess formula" in document
    assert ">blunder<" in document  # a real label from these games
    assert "<table>" in document and "Engine best" in document
    # every move row deep-links to lichess analysis with the exact FEN
    assert "https://lichess.org/analysis#fen=" in document
    assert "<a href='" in document
    assert " src=" not in document  # links out, never loads external assets


def test_report_escapes_user_supplied_title() -> None:
    games = _review_two_games()
    document = build_report(games, title="<script>alert(1)</script>")
    assert "<script>alert(1)</script>" not in document
    assert "&lt;script&gt;" in document


def test_report_to_file_writes_nonempty(tmp_path: Path) -> None:
    games = _review_two_games()
    out = tmp_path / "report.html"
    size = report_to_file(games, str(out), title="t")
    assert size > 5000 and out.read_text(encoding="utf-8").startswith(
        "<!DOCTYPE html>")


def test_report_carries_the_confidence_column() -> None:
    # W1.6: the learner sees how sure the coach is — the measured score
    # with the component breakdown as the tooltip
    games = _review_two_games()
    document = build_report(games, title="My report")
    assert "<th>Confidence</th>" in document
    assert "replayable 100" in document          # the breakdown tooltip
    assert "c-ok" in document                    # real rates clear the floor
