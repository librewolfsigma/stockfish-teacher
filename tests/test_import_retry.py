"""W7.1 measured reliability: the import HTTP layer retries transient
failures with backoff -- the documented datacenter Cloudflare 403
affects web pages, not the games API (verified live 2026-12-04, see
test_import_games.py's header; from this sandbox the API is blocked,
so these tests are OFFLINE and pin the behavior by monkeypatching
urlopen + sleep).

Pinned here: 429/500/502/503/504 and network errors retry (RETRY_
ATTEMPTS attempts, exponential backoff RETRY_BACKOFF_S * 2**n); a
Retry-After header wins and is capped (RETRY_AFTER_CAP_S); a
non-retryable HTTPError (403/404...) raises immediately -- retrying
cannot fix it; exhausted retries raise the last error (the caller
sees the real failure, not a swallowed one).
"""
from __future__ import annotations

import email.message
import urllib.error
import urllib.request

import pytest

import teacher.config as config
import teacher.import_games as ig


class _FakeResponse:
    def __init__(self, body: bytes = b"pgn-body") -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        return None


def _http_error(code: int, retry_after: str | None = None) -> \
        urllib.error.HTTPError:
    headers = email.message.Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return urllib.error.HTTPError("http://x", code, "err", headers,
                                  None)


def _urlopen(monkeypatch, outcomes: list) -> list[str]:
    """Replace urlopen with a queue of outcomes (exception or response);
    returns the urls it was called with."""
    calls: list[str] = []

    def fake_urlopen(request, timeout=None):
        calls.append(request.full_url)
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return calls


def test_get_retries_transient_503_then_succeeds(monkeypatch) -> None:
    calls = _urlopen(monkeypatch, [_http_error(503), _FakeResponse()])
    sleeps = []
    monkeypatch.setattr(ig.time, "sleep", sleeps.append)
    assert ig._get("http://x/games") == "pgn-body"
    assert len(calls) == 2
    assert sleeps == [config.RETRY_BACKOFF_S]     # exponential, first step


def test_get_backoff_doubles(monkeypatch) -> None:
    calls = _urlopen(monkeypatch, [_http_error(500), _http_error(502),
                                   _FakeResponse()])
    sleeps = []
    monkeypatch.setattr(ig.time, "sleep", sleeps.append)
    assert ig._get("http://x/games") == "pgn-body"
    assert sleeps == [config.RETRY_BACKOFF_S, config.RETRY_BACKOFF_S * 2]


def test_get_honors_retry_after_and_caps_it(monkeypatch) -> None:
    calls = _urlopen(monkeypatch, [_http_error(429, retry_after="3600"),
                                   _FakeResponse()])
    sleeps = []
    monkeypatch.setattr(ig.time, "sleep", sleeps.append)
    assert ig._get("http://x/games") == "pgn-body"
    assert sleeps == [config.RETRY_AFTER_CAP_S]   # capped, never 3600


def test_get_does_not_retry_403(monkeypatch) -> None:
    calls = _urlopen(monkeypatch, [_http_error(403)])
    sleeps = []
    monkeypatch.setattr(ig.time, "sleep", sleeps.append)
    with pytest.raises(urllib.error.HTTPError):
        ig._get("http://x/games")
    assert len(calls) == 1 and sleeps == []


def test_get_exhausts_retries_and_raises_the_last_error(monkeypatch) -> None:
    calls = _urlopen(monkeypatch, [_http_error(503), _http_error(503),
                                   _http_error(500)])
    sleeps = []
    monkeypatch.setattr(ig.time, "sleep", sleeps.append)
    with pytest.raises(urllib.error.HTTPError):
        ig._get("http://x/games")
    assert len(calls) == config.RETRY_ATTEMPTS
    assert sleeps == [config.RETRY_BACKOFF_S, config.RETRY_BACKOFF_S * 2]


def test_get_retries_network_errors(monkeypatch) -> None:
    calls = _urlopen(monkeypatch, [urllib.error.URLError("conn reset"),
                                   _FakeResponse()])
    sleeps = []
    monkeypatch.setattr(ig.time, "sleep", sleeps.append)
    assert ig._get("http://x/games") == "pgn-body"
    assert len(calls) == 2 and sleeps == [config.RETRY_BACKOFF_S]
