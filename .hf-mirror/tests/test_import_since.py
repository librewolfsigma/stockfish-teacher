"""Import filter tests: --since builds the right query without network
(monkeypatched _get) and the chess.com month cutoff stops the walk."""
from __future__ import annotations

import json
import time
from unittest.mock import patch

from teacher import import_games


def test_lichess_since_builds_epoch_ms_url() -> None:
    captured = {}

    def fake_get(url, headers=None, timeout=30.0):
        captured["url"] = url
        return ""

    with patch.object(import_games, "_get", fake_get), \
         patch.object(import_games.time, "time", lambda: 1_700_000_000.0):
        import_games.fetch_lichess("someone", max_games=5, since_days=30)
    url = captured["url"]
    assert "max=5" in url and "since=" in url
    expected_ms = int((1_700_000_000 - 30 * 86400) * 1000)
    assert f"since={expected_ms}" in url


def test_lichess_without_since_has_no_since_param() -> None:
    captured = {}

    def fake_get(url, headers=None, timeout=30.0):
        captured["url"] = url
        return ""

    with patch.object(import_games, "_get", fake_get):
        import_games.fetch_lichess("someone")
    assert "since=" not in captured["url"]


def test_chesscom_since_stops_at_older_archive_month() -> None:
    now = time.time()
    this_month = time.strftime("%Y/%m", time.gmtime(now))
    # 70 days back: 40 landed INSIDE the 30-day cutoff's month when
    # the calendar rolled (a month is <= 31 days, so today-70 and
    # today-30 can never share one) -- the stop must not depend on
    # where the month boundary falls
    older = time.strftime("%Y/%m", time.gmtime(now - 70 * 86400))
    recent = time.strftime("%Y/%m", time.gmtime(now - 5 * 86400))
    archives = [f"https://api.chess.com/pub/player/u/games/{older}",
                f"https://api.chess.com/pub/player/u/games/{recent}"]
    fetched = []

    def fake_get(url, headers=None, timeout=30.0):
        fetched.append(url)
        if url.endswith("/archives"):
            return json.dumps({"archives": archives})
        return json.dumps({"games": []})

    with patch.object(import_games, "_get", fake_get):
        import_games.fetch_chesscom("u", since_days=30)
    assert not any(older in url for url in fetched)  # walk stopped there
    assert any(recent in url for url in fetched)


def test_unknown_site_raises_value_error() -> None:
    try:
        import_games.import_games("example.org", "someone")
    except ValueError as exc:
        assert "unknown site" in str(exc)
    else:
        raise AssertionError("expected ValueError")
