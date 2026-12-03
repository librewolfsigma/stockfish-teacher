"""In-memory cache of engine analyses.

Key: (FEN, limit kind, limit value, multipv).  Re-running a review over the
same game, or asking repeated single questions about one position, then costs
nothing.  Time-limited entries are reused as-is (same settings, same query);
the cache stores the Analysis object with whatever depth the engine reached.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass

from .types import Analysis


@dataclass(frozen=True)
class CacheKey:
    """Hashable identity of one analysis request."""

    fen: str
    limit_kind: str  # "depth" or "time"
    limit_value: float
    multipv: int


class AnalysisCache:
    """Simple LRU cache for Analysis results, with hit/miss statistics."""

    def __init__(self, max_entries: int = 8192) -> None:
        self._store: OrderedDict[CacheKey, Analysis] = OrderedDict()
        self._max_entries = max_entries
        self.hits = 0
        self.misses = 0

    @staticmethod
    def key_for(fen: str, *, time_s: float | None = None, depth: int | None = None, multipv: int = 1) -> CacheKey:
        if depth is not None:
            return CacheKey(fen=fen, limit_kind="depth", limit_value=float(depth), multipv=multipv)
        return CacheKey(fen=fen, limit_kind="time", limit_value=float(time_s or 0.0), multipv=multipv)

    def get(self, key: CacheKey) -> Analysis | None:
        analysis = self._store.get(key)
        if analysis is None:
            self.misses += 1
            return None
        self.hits += 1
        self._store.move_to_end(key)  # mark as recently used
        return analysis

    def put(self, key: CacheKey, analysis: Analysis) -> None:
        self._store[key] = analysis
        self._store.move_to_end(key)
        while len(self._store) > self._max_entries:
            self._store.popitem(last=False)

    def stats(self) -> dict:
        return {"entries": len(self._store), "hits": self.hits, "misses": self.misses}
