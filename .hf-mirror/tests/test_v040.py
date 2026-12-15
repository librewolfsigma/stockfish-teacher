"""v0.4.0 (S16): WDL-sourced win% and the invalid-position guard.

Both were named as open work in the second critique round; the guard was
forced by a probe finding: invalid FENs (kingless, impossible material
or castling rights) make Stockfish exit(1) mid-answer -- with or without
UCI_ShowWDL -- poisoning any shared engine afterwards."""

from __future__ import annotations

import json

import chess
import pytest

import teacher.cli as cli
from teacher.classify import cp_to_win_percent, line_win_percent
from teacher.types import LineEval


OPP_BISHOPS = "4k3/8/1b6/8/8/8/1P2B3/4K3 w - - 0 1"  # dead draw, cp tiny
KINGLESS = "2r5/8/8/8/8/2N5/1P6/2K5 w - - 0 1"  # no black king
TWO_QUEENS = ("r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/5P2/PPPPP2P/"
              "RNBQKBNR b KQkq - 0 3")  # probe casualty: impossible material


# --- WDL win% ---------------------------------------------------------------

def test_wdl_beats_the_sigmoid_when_present() -> None:
    line = LineEval(moves=[], cp=200, mate=None, depth=12, wdl=(700, 200, 100))
    assert line_win_percent(line, chess.WHITE) == pytest.approx(80.0)
    assert line_win_percent(line, chess.BLACK) == pytest.approx(20.0)


def test_sigmoid_fallback_is_unchanged_for_old_lines() -> None:
    # cache entries written before the schema bump (and engines without
    # UCI_ShowWDL) keep the exact historical cp -> win% behavior
    line = LineEval(moves=[], cp=200, mate=None, depth=12)
    assert line_win_percent(line, chess.WHITE) == pytest.approx(
        cp_to_win_percent(200))
    assert line_win_percent(line, chess.BLACK) == pytest.approx(
        100.0 - cp_to_win_percent(200))


def test_wdl_draw_share_beats_a_blind_sigmoid() -> None:
    # the probe's headline case: cp says 50.3%, but the engine knows the
    # position is 99.2% DRAW -- win% stays honest and the draw share is
    # now on the record instead of hidden
    line = LineEval(moves=[], cp=12, mate=None, depth=20, wdl=(4, 992, 4))
    assert line_win_percent(line, chess.WHITE) == pytest.approx(50.0)
    assert line_win_percent(line, chess.BLACK) == pytest.approx(50.0)


def test_real_engine_lines_carry_wdl() -> None:
    from tests.conftest import require_stockfish
    from teacher.explain import analyse_cached
    from teacher.engine import Engine
    require_stockfish()
    with Engine() as engine:
        line = analyse_cached(engine, None, chess.Board(OPP_BISHOPS),
                              time_s=0.6).lines[0]
        assert line.wdl is not None, "UCI_ShowWDL available on SF16+"
        wins, draws, losses = line.wdl
        assert wins + draws + losses == 1000
        assert draws > 500, "opposite bishops: the engine knows it's a draw"


# --- the invalid-position guard ---------------------------------------------

def test_engine_refuses_invalid_positions_and_survives() -> None:
    from tests.conftest import require_stockfish
    from teacher.explain import analyse_cached
    from teacher.engine import Engine
    require_stockfish()
    with Engine() as engine:
        for bad_fen in (KINGLESS, TWO_QUEENS):
            with pytest.raises(ValueError):
                engine.analyse(chess.Board(bad_fen), time_s=0.2)
        # the same engine is still alive and answering afterwards
        line = analyse_cached(engine, None, chess.Board(OPP_BISHOPS),
                              time_s=0.4).lines[0]
        assert line.wdl is not None


def test_cli_why_not_on_invalid_fen_is_honest() -> None:
    from tests.conftest import require_stockfish
    require_stockfish()
    # a legal move on the kingless board: the analysis path hits the guard
    assert cli.main(["why-not", KINGLESS, "b3"]) == 1
    assert cli.main(["bestmove", TWO_QUEENS]) == 1


# --- cache round-trip with wdl ----------------------------------------------

def test_filecache_roundtrip_preserves_wdl(tmp_path) -> None:
    from teacher.cache import CACHE_SCHEMA_VERSION, CacheKey
    from teacher.filecache import FileAnalysisCache
    from teacher.types import Analysis
    path = tmp_path / "c.json"
    cache = FileAnalysisCache(str(path))
    analysis = Analysis(fen="fen", lines=[LineEval(moves=[], cp=30, mate=None,
                                                   depth=15,
                                                   wdl=(60, 900, 40))])
    key = CacheKey(fen="fen", limit_kind="time", limit_value=0.4,
                   multipv=1, engine="engine", schema=CACHE_SCHEMA_VERSION)
    cache.put(key, analysis)
    cache.save()
    fresh = FileAnalysisCache(str(path))
    got = fresh.get(key)
    assert got is not None and got.lines[0].wdl == (60, 900, 40)


def test_old_schema_cache_starts_empty() -> None:
    # schema 2 files (pre-WDL) must not mix sigmoid labels with WDL ones
    from teacher.cache import CACHE_SCHEMA_VERSION
    from teacher.filecache import FileAnalysisCache
    assert CACHE_SCHEMA_VERSION == 3
    raw = {"schema": 2, "entries": {"x|time|0.4|1|e|2": {"fen": "x", "lines": []}}}
    import tempfile, os
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(raw, fh)
        name = fh.name
    try:
        cache = FileAnalysisCache(name)
        assert len(cache._store) == 0
    finally:
        os.unlink(name)


# --- export preserves the user's sidelines (pinned: critique claim 4) -------

def test_export_keeps_sidelines(tmp_path) -> None:
    # the critique claimed export strips variations via
    # StringExporter(variations=False); no such call exists -- games are
    # re-serialized through chess.pgn's default exporter, which keeps
    # the full tree.  Pinned so it never regresses.
    from teacher.export import export_to_file
    pgn = ('[Event "s"]\n[Result "*"]\n\n1. e4 e5 (1... c5 2. Nf3 d6) '
           "2. Nf3 *\n")
    out = tmp_path / "annotated.pgn"
    export_to_file([[]], pgn, str(out))
    text = out.read_text(encoding="utf-8")
    assert "1... c5" in text and "2. Nf3 d6" in text
