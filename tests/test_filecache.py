"""FileAnalysisCache tests (engine-backed): the second review must make
ZERO engine analyse calls and produce identical labels."""
from __future__ import annotations

import chess

from teacher.filecache import FileAnalysisCache

GAME = ('[Event "Scholar"]\n[Result "1-0"]\n\n'
        "1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0\n")


class CountingEngine:
    """Delegates everything to a real Engine but counts analyse calls."""

    def __init__(self, engine) -> None:
        self._engine = engine
        self.analyse_calls = 0

    def analyse(self, board, **kwargs):
        self.analyse_calls += 1
        return self._engine.analyse(board, **kwargs)

    def __getattr__(self, name):
        return getattr(self._engine, name)


def _review(engine, cache):
    from teacher.explain import review_pgn
    return review_pgn(GAME, engine, cache=cache)


def _labels(entries):
    return [(e.san, e.classification.label, e.classification.win_pct_after)
            for e in entries]


def test_second_review_makes_zero_engine_calls(tmp_path) -> None:
    from teacher.engine import Engine
    cache_path = str(tmp_path / "cache.json")
    with Engine() as real:
        first = CountingEngine(real)
        cache = FileAnalysisCache(cache_path)
        entries = _review(first, cache)
        assert first.analyse_calls > 0
        assert cache.save() > 0  # the same instance the review populated
        second = CountingEngine(real)
        entries2 = _review(second, FileAnalysisCache(cache_path))
    assert second.analyse_calls == 0  # everything came from the file
    assert _labels(entries) == _labels(entries2)


def test_corrupt_cache_file_behaves_as_empty(tmp_path) -> None:
    from teacher.engine import Engine
    cache_path = tmp_path / "broken.json"
    cache_path.write_text("{not json at all", encoding="utf-8")
    with Engine() as real:
        counting = CountingEngine(real)
        entries = _review(counting, FileAnalysisCache(str(cache_path)))
    assert counting.analyse_calls > 0 and entries


def test_cache_survives_lru_limits_and_reloads_chess_moves(tmp_path) -> None:
    from teacher.engine import Engine
    cache_path = str(tmp_path / "c2.json")
    with Engine() as real:
        cache = FileAnalysisCache(cache_path)
        _review(CountingEngine(real), cache)
        cache.save()
    reloaded = FileAnalysisCache(cache_path)
    assert len(reloaded._store) > 0
    for analysis in reloaded._store.values():
        assert analysis.fen and analysis.lines
        board = chess.Board(analysis.fen)
        for line in analysis.lines:
            for move in line.moves:  # every cached move must be legal
                assert move in board.legal_moves or move == chess.Move.null(), \
                    f"illegal cached move {move.uci()}"
                board.push(move)
