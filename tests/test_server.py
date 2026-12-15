"""The HTTP wrapper (teacher/server.py): the container deployment's
contract.  Engine-heavy (a real review + a real probe), so they skip
under nosf like the other review tests."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from conftest import require_stockfish  # noqa: E402

pytestmark = pytest.mark.filterwarnings(
    "ignore::DeprecationWarning:websockets")


def test_health_reports_the_engine() -> None:
    require_stockfish()
    from fastapi.testclient import TestClient
    from teacher.server import app
    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok" and body["engine"].endswith("stockfish")


def test_landing_serves_the_root() -> None:
    # the deployed root must answer 200 with the product page (the
    # platform health probe GETs /; a bare 404 would read as "down")
    from fastapi.testclient import TestClient
    from teacher.server import app
    with TestClient(app) as client:
        r = client.get("/")
        assert r.status_code == 200
        assert "stockfish-teacher" in r.text
        assert "v1/review" in r.text


def test_bestmove_returns_a_legal_move() -> None:
    require_stockfish()
    from fastapi.testclient import TestClient
    from teacher.server import app
    with TestClient(app) as client:
        r = client.post("/v1/bestmove", json={
            "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "depth": 6})
        assert r.status_code == 200
        body = r.json()
        assert body.get("game_over") is not True
        import chess
        assert chess.Move.from_uci(body["bestmove_uci"]) in \
            chess.Board(body["fen"]).legal_moves
        assert body["bestmove_san"]


def test_review_returns_labeled_moves() -> None:
    require_stockfish()
    from fastapi.testclient import TestClient
    from teacher.server import app
    with TestClient(app) as client:
        r = client.post("/v1/review", json={
            "pgn": '[Event "smoke"]\n[Result "*"]\n\n1. e4 e5 2. Nf3 *',
            "time_s": 0.1})
        assert r.status_code == 200
        game = r.json()["games"][0]
        assert game["summary"]["moves"] == 3
        assert all(m["san"] for m in game["moves"])
        assert "labels" in game["summary"]
        first = game["moves"][0]
        assert first["classification"]["label"]


def test_bad_pgn_is_400_not_500() -> None:
    from fastapi.testclient import TestClient
    from teacher.server import app
    with TestClient(app) as client:
        r = client.post("/v1/review", json={"pgn": ""})
        assert r.status_code == 400
