"""Tests for the Lichess-explorer human-move statistics (explorer.py).

NO test touches the network: the opener is a fake that serves fixture
bytes and a count of calls, so the offline fail-open contract is tested
deterministically."""
from __future__ import annotations

import io
import json
from contextlib import contextmanager
from urllib.parse import parse_qs, urlparse

from teacher.explorer import (_parse_share, fetch_stats, format_stats,
                              weak_move_fens)

FIXTURE = {
    "white": 500, "draws": 100, "black": 400,
    "moves": [
        {"san": "Nc6", "white": 300, "draws": 40, "black": 160},
        {"san": "d6", "white": 100, "draws": 30, "black": 70},
        {"san": "Nf6", "white": 60, "draws": 20, "black": 60},
        {"san": "e5", "white": 5, "draws": 1, "black": 4},
    ],
}

FEN = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"


class FakeOpener:
    """Callable opener: returns fixture bytes, counts calls, optionally
    raises for marked FENs (simulating a network failure)."""

    def __init__(self, data: dict | str, fail_fens: tuple[str, ...] = ()):
        self.body = json.dumps(data).encode() if isinstance(data, dict) \
            else data.encode()
        self.fail_fens = fail_fens
        self.calls: list[str] = []

    @contextmanager
    def __call__(self, url: str, timeout: float = 10):
        self.calls.append(url)
        fen = (parse_qs(urlparse(url).query).get("fen") or [""])[0]
        if fen in self.fail_fens:
            raise OSError("network down (simulated)")
        yield io.BytesIO(self.body)


def test_parse_share_top_three_with_percentages() -> None:
    out = _parse_share(FIXTURE)
    assert len(out) == 3  # the panel shows the top three, like theirs
    assert out[0] == {"san": "Nc6", "pct": 50}   # 500/1000 games
    assert out[1] == {"san": "d6", "pct": 20}
    assert out[2] == {"san": "Nf6", "pct": 14}
    assert sum(m["pct"] for m in out) <= 100


def test_parse_share_empty_position() -> None:
    assert _parse_share({"white": 0, "draws": 0, "black": 0, "moves": []}) \
        == []


def test_fetch_stats_succeeds_and_encodes_the_query() -> None:
    opener = FakeOpener(FIXTURE)
    stats = fetch_stats([FEN], ratings=(1400,), speeds=("blitz",),
                        opener=opener)
    assert FEN in stats and stats[FEN][0]["san"] == "Nc6"
    url = opener.calls[0]
    assert "explorer.lichess.ovh/lichess" in url
    assert "ratings=1400" in url
    assert "speeds=blitz" in url
    assert "variant=standard" in url
    assert "fen=" in url and "KQkq" in url  # FEN travels URL-encoded


def test_fetch_stats_fails_open_on_network_error() -> None:
    broken = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    opener = FakeOpener(FIXTURE, fail_fens=(broken,))
    stats = fetch_stats([FEN, broken], opener=opener)
    assert FEN in stats and broken not in stats  # good data survives


def test_weak_move_fens_only_weak_labels_deduped_capped() -> None:
    class FakeCls:
        def __init__(self, label: str):
            self.label = label

    class FakeEntry:
        def __init__(self, label: str, fen: str):
            self.classification = FakeCls(label)
            self.fen_before = fen

    entries = [FakeEntry("best", "a"), FakeEntry("mistake", "b"),
               FakeEntry("blunder", "b"), FakeEntry("good", "c"),
               FakeEntry("inaccuracy", "d")]
    assert weak_move_fens(entries) == ["b", "d"]
    assert weak_move_fens(entries, limit=1) == ["b"]


def test_format_stats_carries_replayable_fen() -> None:
    class FakeCls:
        def __init__(self, label: str):
            self.label = label

    class FakeEntry:
        def __init__(self, label: str, fen: str):
            self.classification = FakeCls(label)
            self.fen_before = fen
            self.move_number = 3
            self.is_black = True
            self.san = "Nxe4"

    stats = {FEN: [{"san": "Nc6", "pct": 50}]}
    entries = [[FakeEntry("blunder", FEN)]]
    text = format_stats(entries, stats, ratings=(1400,))
    assert "Human moves at rating 1400" in text
    assert "Nc6 50%" in text
    assert "3... Nxe4 (blunder)" in text
    assert FEN in text  # every row carries its verifiable FEN


def test_format_stats_without_data_is_honest() -> None:
    text = format_stats([], {}, ratings=(1400,))
    assert "no explorer data" in text
