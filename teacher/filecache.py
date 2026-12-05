"""Persistent on-disk cache of engine analyses (JSON).

Same keying as AnalysisCache ((FEN, limit, multipv)), but the entries
survive the process: re-reviewing the same games with the same settings
costs ZERO engine calls the second time.  The file is plain JSON;
a missing or corrupt file is an empty cache (a broken cache must never
break a review).  Saving is explicit via save(), which writes only when
something new was put() since load.
"""
from __future__ import annotations

import json
import os
from collections import OrderedDict

from .cache import AnalysisCache, CacheKey
from .types import Analysis, LineEval


def _key_str(key: CacheKey) -> str:
    return f"{key.fen}|{key.limit_kind}|{key.limit_value}|{key.multipv}"


def _analysis_to_json(analysis: Analysis) -> dict:
    return {
        "fen": analysis.fen,
        "lines": [
            {"moves": [m.uci() for m in line.moves], "cp": line.cp,
             "mate": line.mate, "depth": line.depth}
            for line in analysis.lines
        ],
    }


def _analysis_from_json(payload: dict) -> Analysis:
    import chess
    return Analysis(fen=payload["fen"], lines=[
        LineEval(moves=[chess.Move.from_uci(u) for u in line["moves"]],
                 cp=line["cp"], mate=line["mate"], depth=line["depth"])
        for line in payload["lines"]
    ])


class FileAnalysisCache(AnalysisCache):
    """AnalysisCache backed by a JSON file; call save() to persist."""

    def __init__(self, path: str, max_entries: int = 8192) -> None:
        super().__init__(max_entries=max_entries)
        self.path = path
        self._dirty = False
        try:
            with open(path, encoding="utf-8") as handle:
                raw = json.load(handle)
        except (OSError, json.JSONDecodeError):
            return  # missing or unreadable file = start empty
        # The WHOLE file is validated into a fresh structure first and only
        # committed if every entry is good: a wrong-shaped file ("[]",
        # "null") or one bad entry must start the cache empty, never raise
        # and never half-load.
        parsed: dict[CacheKey, Analysis] = {}
        try:
            if isinstance(raw, dict):
                for key_str, payload in raw.items():
                    fen, limit_kind, limit_value, multipv = key_str.rsplit("|", 3)
                    parsed[CacheKey(fen=fen, limit_kind=limit_kind,
                                    limit_value=float(limit_value),
                                    multipv=int(multipv))] = \
                        _analysis_from_json(payload)
        except (ValueError, KeyError, TypeError, AttributeError):
            return  # anything malformed: start empty, keep nothing
        self._store.update(parsed)
        # a loaded file can exceed the cap (the cap was lowered, or the
        # file was edited by hand): trim oldest-first, exactly like put()
        while len(self._store) > self._max_entries:
            self._store.popitem(last=False)
            self._dirty = True  # the next save() persists the trimmed file

    def put(self, key: CacheKey, analysis: Analysis) -> None:
        super().put(key, analysis)
        self._dirty = True

    def save(self) -> int:
        """Write the cache; returns the number of entries saved."""
        if not self._dirty:
            return len(self._store)
        raw = {_key_str(key): _analysis_to_json(analysis)
               for key, analysis in self._store.items()}
        tmp_path = self.path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as handle:
            json.dump(raw, handle)
        os.replace(tmp_path, self.path)
        self._dirty = False
        return len(raw)
