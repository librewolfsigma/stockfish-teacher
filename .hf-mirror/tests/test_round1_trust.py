"""Round 1 trust fixes: cache-key identity (B2).

Old failure mode these tests pin: the cache key was (FEN, limit, multipv)
ONLY, so a cache written by one Stockfish build was served to another --
evals from engine A were silently reused as engine B's numbers even though
labels already flip between builds.  The key now carries the engine's UCI
identity plus a schema version, and on-disk caches written in the old
format (or under a different schema) are ignored entirely.
"""
from __future__ import annotations

import json

import chess
import pytest

from teacher.cache import AnalysisCache, CACHE_SCHEMA_VERSION, CacheKey
from teacher.filecache import FileAnalysisCache
from teacher.types import Analysis, LineEval


def make_analysis(fen: str = "x") -> Analysis:
    return Analysis(fen=fen, lines=[LineEval(moves=[], cp=10, mate=None, depth=20)])


class StubEngine:
    """Duck-typed stand-in for teacher.engine.Engine (identity + analyse)."""

    def __init__(self, name: str) -> None:
        self._name = name
        self.analyse_calls = 0

    def identity(self) -> str:
        return self._name

    def analyse(self, board, **kwargs):
        self.analyse_calls += 1
        return Analysis(fen=board.fen(),
                        lines=[LineEval(moves=[], cp=25, mate=None, depth=12)])


# --- key identity ------------------------------------------------------------

def test_same_position_different_engine_never_shares_entries() -> None:
    cache = AnalysisCache()
    k_a = cache.key_for("FEN", time_s=0.4, engine="Stockfish 16.1")
    k_b = cache.key_for("FEN", time_s=0.4, engine="Stockfish 17.1")
    assert k_a != k_b
    cache.put(k_a, make_analysis())
    assert cache.get(k_b) is None  # engine B must not be served engine A's eval


def test_same_position_different_schema_never_shares_entries() -> None:
    k_old = CacheKey(fen="FEN", limit_kind="time", limit_value=0.4,
                     multipv=1, engine="sf", schema=1)
    k_new = CacheKey(fen="FEN", limit_kind="time", limit_value=0.4,
                     multipv=1, engine="sf", schema=CACHE_SCHEMA_VERSION)
    assert k_old != k_new


def test_key_for_rejects_engine_blind_calls() -> None:
    # a regression to engine-blind keys must fail loudly here, not silently
    # mix labels across engine builds in production
    with pytest.raises(TypeError):
        AnalysisCache.key_for("FEN", time_s=0.4)  # type: ignore[call-arg]


def test_key_for_defaults_schema_to_current() -> None:
    key = AnalysisCache.key_for("FEN", depth=10, engine="sf")
    assert key.schema == CACHE_SCHEMA_VERSION


# --- analyse_cached threads the engine identity into the key -----------------

def test_analyse_cached_isolates_engines_with_shared_cache() -> None:
    from teacher.explain import analyse_cached
    board = chess.Board("4k3/8/8/8/8/8/8/4K3 w - - 0 1")
    cache = AnalysisCache()
    eng_a = StubEngine("fake-A v1")
    eng_b = StubEngine("fake-B v9")
    first = analyse_cached(eng_a, cache, board, time_s=0.4)
    second = analyse_cached(eng_b, cache, board, time_s=0.4)
    # engine B may NOT reuse engine A's cached analysis...
    assert eng_a.analyse_calls == 1 and eng_b.analyse_calls == 1
    assert first is not second
    # ...but engine A repeating the question is a cache hit
    third = analyse_cached(eng_a, cache, board, time_s=0.4)
    assert eng_a.analyse_calls == 1 and third is first


# --- on-disk format: schema header + engine-aware keys -----------------------

OLD_FORMAT = {
    # exactly what save() wrote before this round: flat dict, 4-part keys
    "4k3/8/8/8/8/8/8/4K3 w - - 0 1|time|0.4|1": {
        "fen": "4k3/8/8/8/8/8/8/4K3 w - - 0 1",
        "lines": [{"moves": [], "cp": 10, "mate": None, "depth": 5}],
    },
}


def _new_format_file() -> dict:
    key = f"4k3/8/8/8/8/8/8/4K3 w - - 0 1|time|0.4|1|Stockfish 17.1|{CACHE_SCHEMA_VERSION}"
    return {"schema": CACHE_SCHEMA_VERSION, "entries": {
        key: {"fen": "4k3/8/8/8/8/8/8/4K3 w - - 0 1",
              "lines": [{"moves": [], "cp": 10, "mate": None, "depth": 5}]}}}


def test_filecache_ignores_pre_schema_caches(tmp_path) -> None:
    # the old on-disk format must be ignored (start empty), never served:
    # its entries were written without engine identity
    path = tmp_path / "old.json"
    path.write_text(json.dumps(OLD_FORMAT), encoding="utf-8")
    cache = FileAnalysisCache(str(path))
    assert len(cache._store) == 0


def test_filecache_ignores_other_schema_versions(tmp_path) -> None:
    payload = _new_format_file()
    payload["schema"] = CACHE_SCHEMA_VERSION + 1  # a FUTURE format
    path = tmp_path / "future.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    cache = FileAnalysisCache(str(path))
    assert len(cache._store) == 0


def test_filecache_roundtrip_keeps_engine_in_key(tmp_path) -> None:
    path = str(tmp_path / "new.json")
    cache = FileAnalysisCache(path)
    key = AnalysisCache.key_for("4k3/8/8/8/8/8/8/4K3 w - - 0 1",
                                time_s=0.4, engine="Stockfish 17.1")
    cache.put(key, make_analysis("4k3/8/8/8/8/8/8/4K3 w - - 0 1"))
    cache.save()
    reloaded = FileAnalysisCache(path)
    assert len(reloaded._store) == 1
    (loaded_key,) = reloaded._store.keys()
    assert loaded_key.engine == "Stockfish 17.1"
    assert loaded_key.schema == CACHE_SCHEMA_VERSION
    # a different engine builds a different key: miss, never engine A's eval
    other = AnalysisCache.key_for("4k3/8/8/8/8/8/8/4K3 w - - 0 1",
                                  time_s=0.4, engine="Stockfish 16.1")
    assert reloaded.get(other) is None


def test_filecache_save_writes_schema_header(tmp_path) -> None:
    path = tmp_path / "hdr.json"
    cache = FileAnalysisCache(str(path))
    cache.put(AnalysisCache.key_for("FEN1", depth=8, engine="sf"), make_analysis("FEN1"))
    cache.save()
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw.get("schema") == CACHE_SCHEMA_VERSION
    assert isinstance(raw.get("entries"), dict) and raw["entries"]


# --- engine identity comes from the UCI handshake (engine-backed) ------------

def test_engine_identity_reports_uci_name() -> None:
    from conftest import make_engine
    with make_engine() as engine:
        ident = engine.identity()
        assert ident and ident != "unstarted-engine"
        assert "stockfish" in ident.lower(), ident
