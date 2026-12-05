"""Play-stats tests (pure, no engine)."""
from __future__ import annotations

import chess

from teacher.playstats import (
    load_stats,
    record_result,
    save_stats,
    stats_text,
)


def test_record_result_outcomes() -> None:
    stats = {"games": []}
    stats = record_result(stats, "1-0", chess.WHITE, "Maia", 1500)
    stats = record_result(stats, "1-0", chess.BLACK, "Maia", 1500)
    stats = record_result(stats, "0-1", chess.WHITE, "Stockfish", 1500)
    stats = record_result(stats, "1/2-1/2", chess.WHITE, "Stockfish", 1500)
    outcomes = [g["outcome"] for g in stats["games"]]
    assert outcomes == ["win", "loss", "loss", "draw"]


def test_record_result_rejects_unknown() -> None:
    try:
        record_result({"games": []}, "*", chess.WHITE, "Maia", 1500)
    except ValueError:
        return
    raise AssertionError("expected ValueError for unfinished game '*'")


def test_stats_text_buckets_and_points() -> None:
    stats = {"games": []}
    stats = record_result(stats, "1-0", chess.WHITE, "Maia", 1500)
    stats = record_result(stats, "0-1", chess.WHITE, "Maia", 1500)
    stats = record_result(stats, "1/2-1/2", chess.WHITE, "Maia", 1500)
    text = stats_text(stats)
    assert "all-time play record: 3 game(s)" in text
    assert "- Maia (as w): 1 win, 1 loss, 1 draw (50.0% points)" in text


def test_stats_text_empty_and_roundtrip(tmp_path) -> None:
    assert "no games recorded yet" in stats_text({"games": []})
    path = str(tmp_path / "play_stats.json")
    # 1-0 means WHITE won, so a player who is Black LOST that game
    save_stats(record_result({"games": []}, "1-0", chess.BLACK, "Maia", 1900),
               path)
    loaded = load_stats(path)
    assert loaded["games"][0]["outcome"] == "loss"
    assert "as b" in stats_text(loaded)
