"""S14 (critique round): --review-time.

The external critique's one substantive point is that the default
0.4 s/position can misclassify hard positions.  The owner-facing answer:
the flag exists on every whole-PGN command, its budget is part of the
cache key (deep and shallow entries never mix), and every report states
the depth its labels were computed at."""

from __future__ import annotations

import json

import pytest

import teacher.cli as cli
from teacher.cache import AnalysisCache
from teacher.report import build_report

TINY_PGN = """[Event "t"]
[Result "1-0"]

1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0
"""


def test_review_time_is_part_of_the_cache_key() -> None:
    shallow = AnalysisCache.key_for("x", engine="e", time_s=0.4)
    deep = AnalysisCache.key_for("x", engine="e", time_s=2.0)
    assert shallow != deep  # a deep review never reuses shallow entries


def test_report_states_its_analysis_depth() -> None:
    document = build_report([], "t", review_time_s=0.4)
    assert "Analysis depth: 0.4 s per position" in document
    deep = build_report([], "t", review_time_s=2.0, adaptive=True)
    assert "Analysis depth: 2 s per position · adaptive on" in deep
    assert "--review-time" in deep
    bare = build_report([], "t")  # direct caller without the flag
    assert "Analysis depth" not in bare


def test_cli_rejects_non_positive_review_time() -> None:
    for bad in ("0", "-1", "abc"):
        with pytest.raises(SystemExit) as exc:
            cli.main(["review", "whatever.pgn", "--review-time", bad])
        assert exc.value.code == 2  # argparse error, not a crash


def test_cli_review_time_reaches_the_engine_and_the_cache(tmp_path) -> None:
    from tests.conftest import require_stockfish

    require_stockfish()  # nosf CI: skip like every other product-path test
    pgn = tmp_path / "t.pgn"
    pgn.write_text(TINY_PGN, encoding="utf-8")
    cache_path = tmp_path / "c.json"
    assert cli.main(["review", str(pgn), "--review-time", "2.0",
                     "--cache", str(cache_path)]) == 0
    document = json.loads(cache_path.read_text(encoding="utf-8"))
    keys = document.get("entries", {})
    assert keys, "the review must have stored analysis"
    assert any("|time|2.0|" in k for k in keys)
    assert not any("|time|0.4|" in k for k in keys)
