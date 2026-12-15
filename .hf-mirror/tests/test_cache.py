"""Tests for the analysis cache keyed by
(FEN, limit, multipv, engine identity, schema)."""
from __future__ import annotations

from teacher.cache import AnalysisCache
from teacher.types import Analysis, LineEval

ENG = "test-engine"  # identity is part of every key since the schema bump


def make_analysis(fen: str = "x") -> Analysis:
    return Analysis(fen=fen, lines=[LineEval(moves=[], cp=10, mate=None, depth=20)])


def test_put_and_get_roundtrip() -> None:
    cache = AnalysisCache()
    key = cache.key_for("FEN", depth=18, multipv=3, engine=ENG)
    cache.put(key, make_analysis("FEN"))
    hit = cache.get(key)
    assert hit is not None and hit.fen == "FEN"
    assert cache.stats() == {"entries": 1, "hits": 1, "misses": 0}


def test_different_keys_do_not_collide() -> None:
    cache = AnalysisCache()
    k1 = cache.key_for("FEN", depth=18, multipv=3, engine=ENG)
    k2 = cache.key_for("FEN", depth=18, multipv=1, engine=ENG)   # different multipv
    k3 = cache.key_for("FEN", time_s=0.4, multipv=3, engine=ENG)  # different limit
    k4 = cache.key_for("FEN", depth=18, multipv=3, engine="other")  # different engine
    cache.put(k1, make_analysis())
    assert cache.get(k2) is None
    assert cache.get(k3) is None
    assert cache.get(k4) is None
    assert cache.get(k1) is not None


def test_time_and_depth_keys_are_distinct_kinds() -> None:
    cache = AnalysisCache()
    kt = cache.key_for("FEN", time_s=0.4, engine=ENG)
    kd = cache.key_for("FEN", depth=18, engine=ENG)
    assert kt.limit_kind == "time" and kd.limit_kind == "depth"
    assert kt != kd


def test_lru_eviction() -> None:
    cache = AnalysisCache(max_entries=2)
    for i, fen in enumerate(["a", "b", "c"]):
        cache.put(cache.key_for(fen, depth=10, engine=ENG), make_analysis(fen))
    assert cache.get(cache.key_for("a", depth=10, engine=ENG)) is None  # oldest evicted
    assert cache.get(cache.key_for("c", depth=10, engine=ENG)) is not None
