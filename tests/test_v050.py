"""v0.5.0 (S17): `teacher serve` — the localhost analysis board bridge.

The one second-critique ask still open after v0.4.0: a browser surface
over the same verified-explanation pipeline.  Scope is deliberately
honest: localhost single-user, one engine behind a lock, session-only
cache, no persistence."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

import chess
import pytest

import teacher.cli as cli
from teacher.cache import AnalysisCache
from teacher.serve import (
    explain_move_payload,
    hint_payload,
    make_server,
    position_payload,
)

MATE_THREAT = "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"
KINGLESS = "2r5/8/8/8/8/2N5/1P6/2K5 w - - 0 1"


@pytest.fixture()
def engine():
    from tests.conftest import require_stockfish
    from teacher.engine import Engine
    require_stockfish()
    with Engine() as eng:
        yield eng


def test_position_payload_full(engine) -> None:
    board = chess.Board(MATE_THREAT)
    data = position_payload(board, engine, AnalysisCache())
    assert data["best_move"] == "Qxf7#"
    assert data["turn"] == "white" and data["in_check"] is False
    assert data["eval"]["kind"] == "mate"
    assert data["eval"]["win_pct_white"] == 100.0
    assert "mates in 1" in data["eval"]["text"]
    assert len(data["threats"]) > 10  # real verified threat text


def test_position_payload_draw_rate_is_on_the_record(engine) -> None:
    # the v0.4.0 WDL contract surfaces here too: opposite bishops
    board = chess.Board("4k3/8/1b6/8/8/8/1P2B3/4K3 w - - 0 1")
    data = position_payload(board, engine, AnalysisCache())
    assert data["eval"]["wdl"] is not None
    assert data["eval"]["wdl"][1] > 500  # draws per-mille


def test_explain_move_legal_and_illegal(engine) -> None:
    board = chess.Board()
    legal = explain_move_payload(board, "e2e4", engine, AnalysisCache())
    assert legal["legal"] is True
    assert legal["san"] == "e4"
    assert len(legal["commentary"]) > 10
    assert chess.Board(legal["new_fen"]).piece_at(chess.E4) is not None
    illegal = explain_move_payload(board, "e2e5", engine, AnalysisCache())
    assert illegal["legal"] is False
    assert "not legal" in illegal["why"]


def test_hint_payload_and_level_guard(engine) -> None:
    data = hint_payload(chess.Board(), 1, engine, AnalysisCache())
    assert data["level"] == 1 and data["text"]
    with pytest.raises(ValueError):
        hint_payload(chess.Board(), 4, engine, AnalysisCache())


def _get(url: str) -> tuple[int, dict | str]:
    try:
        with urllib.request.urlopen(url) as res:
            body = res.read().decode("utf-8")
            ctype = res.headers.get("Content-Type", "")
            code = res.status
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))
    if "application/json" in ctype:
        return code, json.loads(body)
    return code, body


def test_http_smoke_startpos_and_errors(engine) -> None:
    from urllib.parse import quote
    httpd, _state = make_server("127.0.0.1", 0, None, engine=engine)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        code, page = _get(base + "/")
        assert code == 200 and "stockfish-teacher" in page
        assert "viewport" in page  # responsive, per the page contract
        code, data = _get(base + "/api/position?fen=start")
        # startpos best is a genuine near-tie: e4/d4/Nf3/c4 flip with
        # depth and thread nondeterminism — pin the CONTRACT (200 + a
        # legal startpos move), not one move ('e4' alone flaked CI once:
        # a runner got 'd4' at 12:16 on 2026-12-08, run 48055328519;
        # identical content passed minutes later)
        assert code == 200 and data["best_move"] in ("e4", "d4", "Nf3",
                                                     "c4", "g3")
        code, data = _get(base + "/api/position?fen=start")  # cache hit
        assert code == 200
        code, data = _get(base + "/api/position?fen=" + quote(KINGLESS, safe=""))
        assert code == 400 and "invalid position" in data["error"]
        code, data = _get(base + "/api/explain-move?fen=start&uci=e2e5")
        assert code == 200 and data["legal"] is False
        code, data = _get(base + "/api/nope")
        assert code == 404
        # the engine is untouched by all of the above: still identified,
        # still answering (CI runs 17.1, the sandbox 19 — the contract is
        # "survived", not "is a particular build")
        assert engine.identity() not in ("", "unstarted-engine")
        move = engine.best_move(chess.Board(), time_s=0.3)
        assert move in chess.Board().legal_moves
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_serve_cli_help_and_bad_fen_is_honest(capsys) -> None:
    from tests.conftest import require_stockfish
    require_stockfish()
    with pytest.raises(SystemExit) as exc:
        cli.main(["serve", "--help"])
    assert exc.value.code == 0
    # bad --fen fails BEFORE the server binds, with a reason
    assert cli.main(["serve", "--fen", KINGLESS, "--port", "0"]) == 1
    assert "cannot serve" in capsys.readouterr().out


def test_wheel_ships_the_page() -> None:
    # package-data contract: the page must ride inside the wheel like
    # the ECO TSVs do (a wheel without it serves 404s on "/")
    import glob
    import os
    import subprocess
    import sys
    import zipfile
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    dist = os.path.join(root, "dist-test-v050")
    subprocess.run([sys.executable, "-m", "pip", "wheel", ".", "--no-deps",
                    "-w", dist], check=True, capture_output=True)
    wheel = glob.glob(os.path.join(dist, "*.whl"))[0]
    try:
        names = zipfile.ZipFile(wheel).namelist()
        assert any(n == "teacher/static/serve.html" for n in names)
    finally:
        import shutil
        shutil.rmtree(dist, ignore_errors=True)
