"""In-memory cache of engine analyses.

Key: (FEN, limit kind, limit value, multipv, ENGINE IDENTITY, SCHEMA).
The engine identity and schema version are part of the key because evals
are engine-build-specific (labels flip between builds): an entry written
by one Stockfish must never be served to another.  Time-limited entries
are reused as-is (same settings, same query); the cache stores the
Analysis object with whatever depth the engine reached.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass

from .types import Analysis

# Bumped whenever the Analysis payload shape or the key semantics change.
# Version 2: key gained engine identity + schema (pre-schema caches are
# ignored).  Version 3: lines carry the engine's own wdl estimate; old
# entries (cp-only) would mix sigmoid labels with WDL labels in one
# review, so the whole file restarts empty instead.
CACHE_SCHEMA_VERSION = 3


@dataclass(frozen=True)
class CacheKey:
    """Hashable identity of one analysis request."""

    fen: str
    limit_kind: str  # "depth" or "time"
    limit_value: float
    multipv: int
    engine: str = ""  # UCI "id name"; key_for() REQUIRES it explicitly
    schema: int = CACHE_SCHEMA_VERSION


class AnalysisCache:
    """Simple LRU cache for Analysis results, with hit/miss statistics."""

    def __init__(self, max_entries: int = 8192) -> None:
        self._store: OrderedDict[CacheKey, Analysis] = OrderedDict()
        self._max_entries = max_entries
        self.hits = 0
        self.misses = 0

    def save(self) -> int:
        """No-op: the in-memory cache has nothing to persist.  Callers
        save whatever cache object they hold (FileAnalysisCache overrides
        this with a real dump); the v0.6.0 --variations sharing made
        holding an in-memory cache past one review normal."""
        return 0

    @staticmethod
    def key_for(
        fen: str,
        *,
        engine: str,
        time_s: float | None = None,
        depth: int | None = None,
        multipv: int = 1,
    ) -> CacheKey:
        # `engine` is REQUIRED: an engine-blind key silently mixed evals
        # across engine builds (see tests/test_round1_trust.py)
        if depth is not None:
            return CacheKey(fen=fen, limit_kind="depth", limit_value=float(depth),
                            multipv=multipv, engine=engine)
        return CacheKey(fen=fen, limit_kind="time", limit_value=float(time_s or 0.0),
                        multipv=multipv, engine=engine)

    def get(self, key: CacheKey) -> Analysis | None:
        analysis = self._store.get(key)
        if analysis is None:
            self.misses += 1
            return None
        self.hits += 1
        self._store.move_to_end(key)  # mark as recently used
        return analysis

    def merge(self, other: "AnalysisCache") -> int:
        """Copy every entry from `other` (used by --jobs: worker caches are
        merged after the workers join — sequential, no locking needed).
        Returns the number of entries copied."""
        copied = 0
        for key, analysis in other._store.items():
            if key not in self._store:
                self._store[key] = analysis
                copied += 1
        while len(self._store) > self._max_entries:
            self._store.popitem(last=False)
        return copied

    def put(self, key: CacheKey, analysis: Analysis) -> None:
        self._store[key] = analysis
        self._store.move_to_end(key)
        while len(self._store) > self._max_entries:
            self._store.popitem(last=False)

    def stats(self) -> dict:
        return {"entries": len(self._store), "hits": self.hits, "misses": self.misses}
