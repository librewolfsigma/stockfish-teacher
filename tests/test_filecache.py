"""FileAnalysisCache tests (engine-backed): the second review must make
ZERO engine analyse calls and produce identical labels."""
from __future__ import annotations

import chess

from teacher.filecache import FileAnalysisCache
from conftest import make_engine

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
    with make_engine() as real:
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
    with make_engine() as real:
        counting = CountingEngine(real)
        entries = _review(counting, FileAnalysisCache(str(cache_path)))
    assert counting.analyse_calls > 0 and entries


def test_cache_survives_lru_limits_and_reloads_chess_moves(tmp_path) -> None:
    from teacher.engine import Engine
    cache_path = str(tmp_path / "c2.json")
    with make_engine() as real:
        cache = FileAnalysisCache(cache_path)
        _review(CountingEngine(real), cache)
        cache.save()
    reloaded = FileAnalysisCache(cache_path)
    assert len(reloaded._store) > 0
    for analysis in reloaded._store.values():
        assert analysis.fen and analysis.lines
        for line in analysis.lines:
            # W8: reviews now cache MultiPV=2 lines -- each line is its
            # own PV from the SAME fen, so the board resets per line
            board = chess.Board(analysis.fen)
            for move in line.moves:  # every cached move must be legal
                assert move in board.legal_moves or move == chess.Move.null(), \
                    f"illegal cached move {move.uci()}"
                board.push(move)


# --- Group 3: the whole file is validated before anything is committed ----
GOOD_ENTRY = {"fen": "4k3/8/8/8/8/8/8/4K3 w - - 0 1",
              "lines": [{"moves": [], "cp": 10, "mate": None, "depth": 5}]}


def test_cache_file_type_garbage_starts_empty(tmp_path) -> None:
    # "[]", "null" and friends must not raise (the old loader called
    # .items() on whatever json.load returned and crashed with
    # AttributeError on a list or None)
    for text in ("[]", "null", "3", '"a string"', "true"):
        path = tmp_path / "c.json"
        path.write_text(text, encoding="utf-8")
        cache = FileAnalysisCache(str(path))
        assert len(cache._store) == 0, f"{text!r} should load as empty"


def test_one_bad_entry_invalidates_whole_file(tmp_path) -> None:
    # all-or-nothing: a file with one bad entry must start EMPTY (the old
    # loader committed the entries parsed before the bad one)
    import json as _json
    path = tmp_path / "c.json"
    path.write_text(
        '{"4k3/8/8/8/8/8/8/4K3 w - - 0 1|depth|10|1": '
        + _json.dumps(GOOD_ENTRY) + ','
        '"garbage-without-enough-pipes": {"fen": "x", "lines": []}}',
        encoding="utf-8")
    cache = FileAnalysisCache(str(path))
    assert len(cache._store) == 0
