"""Tests for teacher.import_games -- fully OFFLINE: the HTTP layer is
monkeypatched, so CI never touches the network.  The live endpoints were
probed manually on 2026-12-04 (lichess export API 404s for datacenter IPs;
chess.com is behind a Cloudflare challenge) -- the mocked tests pin the
request shapes that work from a normal user machine."""
from __future__ import annotations

import json

import pytest

import teacher.import_games as ig

LICHESS_PGN = (
    '[Event "Rated blitz"]\n[Site "https://lichess.org/abc"]\n'
    '[Result "1-0"]\n\n1. e4 e5 2. Nf3 Nc6 1-0\n\n'
    '[Event "Rated blitz"]\n[Site "https://lichess.org/def"]\n'
    '[Result "0-1"]\n\n1. d4 d5 2. c4 0-1\n'
)

ARCHIVES = {"archives": ["https://api.chess.com/x/games/2026/11",
                         "https://api.chess.com/x/games/2026/12"]}
ARCHIVE_11 = {"games": [{"pgn": '[Event "A"]\n\n1. e4 1-0\n'}]}
ARCHIVE_12 = {"games": [{"pgn": '[Event "B"]\n\n1. d4 0-1\n'},
                        {"pgn": '[Event "C"]\n\n1. c4 1-0\n'}]}


def test_lichess_fetch_requests_pgn(monkeypatch) -> None:
    calls = []

    def fake_get(url, headers=None, timeout=30.0):
        calls.append((url, headers))
        return LICHESS_PGN

    monkeypatch.setattr(ig, "_get", fake_get)
    text = ig.fetch_lichess("someone", max_games=2)
    assert text.count("[Event") == 2
    url, headers = calls[0]
    assert "lichess.org/api/games/user/someone" in url
    assert "max=2" in url
    assert headers["Accept"] == "application/x-chess-pgn"


def test_chesscom_fetch_walks_archives_newest_first(monkeypatch) -> None:
    seen = []

    def fake_get(url, headers=None, timeout=30.0):
        seen.append((url, headers))
        if url.endswith("/archives"):
            return json.dumps(ARCHIVES)
        if url.endswith("/2026/12"):
            return json.dumps(ARCHIVE_12)
        return json.dumps(ARCHIVE_11)

    monkeypatch.setattr(ig, "_get", fake_get)
    text = ig.fetch_chesscom("Someone", max_games=2)
    # newest archive first, capped at max_games
    assert text.index("[Event \"B\"") < text.index("[Event \"C\"") < 10**9
    assert "[Event \"A\"]" not in text  # older archive never needed
    listing_url, listing_headers = seen[0]
    assert listing_headers["User-Agent"] == ig.USER_AGENT
    assert listing_url.endswith("/pub/player/someone/games/archives")


def test_chesscom_cap_and_username_lowercased(monkeypatch) -> None:
    def fake_get(url, headers=None, timeout=30.0):
        if url.endswith("/archives"):
            assert "/pub/player/someone/" in url
            return json.dumps(ARCHIVES)
        return json.dumps({"games": []})

    monkeypatch.setattr(ig, "_get", fake_get)
    assert ig.fetch_chesscom("SomeOne", max_games=5) == "\n"


def test_unknown_site_rejected() -> None:
    with pytest.raises(ValueError, match="unknown site"):
        ig.import_games("chess24", "someone")


def test_save_pgn_counts_and_rejects_empty(tmp_path) -> None:
    out = tmp_path / "games.pgn"
    assert ig.save_pgn(LICHESS_PGN, str(out)) == 2
    assert out.read_text(encoding="utf-8").count("[Event") == 2
    with pytest.raises(ValueError, match="0 parsable games"):
        ig.save_pgn("<html>blocked</html>", str(out))
