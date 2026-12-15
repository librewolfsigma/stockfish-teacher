"""CLI smoke tests: each command runs end-to-end and prints verified text."""
from __future__ import annotations

from io import StringIO

from conftest import require_stockfish
from teacher import cli

PGN = "1. e4 e5 2. Qh5 Nc6 3. Qxf7+ Kxf7 4. Nf3"
SCHOLAR_FEN = "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"


def test_cli_review_from_stdin(monkeypatch, capsys) -> None:
    require_stockfish()
    monkeypatch.setattr("sys.stdin", StringIO(PGN + "\n"))
    assert cli.main(["review", "-"]) == 0
    out = capsys.readouterr().out
    assert "Move 3. Qxf7+?? (blunder)" in out
    assert "What happened:" in out


def test_cli_hint_and_why_not(capsys) -> None:
    require_stockfish()
    assert cli.main(["hint", SCHOLAR_FEN, "3"]) == 0
    assert "Play Qxf7#" in capsys.readouterr().out
    assert cli.main(["why-not", SCHOLAR_FEN, "Qxf7"]) == 0
    assert "mates in one" in capsys.readouterr().out


def test_cli_threats(capsys) -> None:
    require_stockfish()
    backrank = "r5k1/5ppp/8/8/8/8/5PPP/6K1 w - - 0 1"
    assert cli.main(["threats", backrank]) == 0
    assert "Ra1#" in capsys.readouterr().out
