"""W4.1 tablebase probing: endgame positions (<= 7 men) probed against
Syzygy ground truth, the engine's eval compared to it, and every claim
replaying on the board via the FEN.

Honesty pinned here: a missing or broken tablebase directory means
endgame claims stay engine-only (stated plainly, never guessed);
material the installed files do not cover is not probed; positions
with more than 7 men are not probed and are counted; a disagreement
is a PUBLISHED fact (the TB verdict and the engine's win% side by
side), not a correction of the review.
"""
from __future__ import annotations

from pathlib import Path

import chess

from teacher.tablebase import (Tablebase, engine_category, endgame_probes,
                               endgame_report)

FIXTURES = Path(__file__).parent / "data" / "syzygy"
KQVK_W = "8/8/8/8/8/2k5/8/K2Q4 w - - 0 1"
KQVK_B = "8/8/8/8/8/2k5/8/K2Q4 b - - 0 1"
KRVK_W = "8/8/8/8/8/2k5/8/K6R w - - 0 1"
KVK_W = "8/8/8/8/8/2k5/8/K7 w - - 0 1"


def _entry(fen, win_pct):
    cls = type("C", (), {"win_pct_before": win_pct, "label": "best"})
    return type("E", (), {"fen_before": fen, "classification": cls,
                          "ply": 0, "san": "Qd3", "move_number": 50,
                          "is_black": False})()


def test_probe_known_endgames() -> None:
    tb = Tablebase(FIXTURES)
    assert tb.available
    wdl, dtz = tb.probe(chess.Board(KQVK_W))
    assert wdl == 2 and dtz == 11          # verified empirically
    wdl_b, _ = tb.probe(chess.Board(KQVK_B))
    assert wdl_b == -2                      # the side-to-move perspective
    assert tb.probe(chess.Board(KRVK_W))[0] == 2
    assert tb.probe(chess.Board(KVK_W))[0] == 0   # no file needed for KvK


def test_crowded_positions_are_not_probed() -> None:
    tb = Tablebase(FIXTURES)
    wdl, reason = tb.probe(chess.Board())
    assert wdl is None and "men" in reason


def test_missing_dir_is_honest() -> None:
    tb = Tablebase("/nonexistent/syzygy")
    assert not tb.available
    wdl, reason = tb.probe(chess.Board(KQVK_W))
    assert wdl is None and reason


def test_engine_categories() -> None:
    assert engine_category(90.0) == "winning"
    assert engine_category(67.0) == "winning"
    assert engine_category(50.0) == "drawish"
    assert engine_category(33.0) == "losing"
    assert engine_category(10.0) == "losing"


def test_disagreement_engine_undervalues_a_win() -> None:
    games = [[_entry(KQVK_W, 50.0)]]  # engine says drawish, TB says win
    probes = endgame_probes(Tablebase(FIXTURES), games)
    assert len(probes) == 1
    assert probes[0].disagreement
    assert probes[0].tb_verdict == "win"
    assert probes[0].engine_category == "drawish"


def test_agreement_is_not_a_finding() -> None:
    games = [[_entry(KQVK_W, 90.0)]]  # engine says winning, TB says win
    probes = endgame_probes(Tablebase(FIXTURES), games)
    assert len(probes) == 1 and not probes[0].disagreement


def test_tb_draw_with_engine_claiming_win() -> None:
    games = [[_entry(KVK_W, 85.0)]]  # KvK is drawn, engine says winning
    probes = endgame_probes(Tablebase(FIXTURES), games)
    assert probes[0].disagreement and probes[0].tb_verdict == "draw"


def test_report_publishes_both_sides() -> None:
    games = [[_entry(KQVK_W, 50.0)]]
    tb = Tablebase(FIXTURES)
    text = endgame_report(endgame_probes(tb, games), tb)
    assert "endgame check" in text and "syzygy" in text.lower()
    assert "tablebase says win" in text
    assert "the engine said win% 50.0 (drawish)" in text
    assert f"set up: {KQVK_W}" in text
    assert "1 position(s) probed" in text and "1 disagreement(s)" in text


def test_report_honest_empty_cases() -> None:
    tb = Tablebase(FIXTURES)
    text = endgame_report([], tb)
    assert "no endgame positions in this corpus" in text
    missing = Tablebase("/nonexistent/syzygy")
    text = endgame_report([], missing)
    assert "endgame claims stay engine-only" in text


def test_cli_end_to_end(tmp_path, capsys) -> None:
    from conftest import require_stockfish
    require_stockfish()
    from teacher import cli
    pgn = tmp_path / "endgame.pgn"
    pgn.write_text(
        '[Event "kqvk"]\n[White "A"]\n[Black "B"]\n[SetUp "1"]\n'
        f'[FEN "{KQVK_W}"]\n\n'
        "1. Qb3+ Kd4 1-0\n", encoding="utf-8")
    rc = cli.main(["endgame", str(pgn), "--syzygy", str(FIXTURES),
                   "--review-time", "0.05"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "endgame check" in out
    assert "probed" in out
