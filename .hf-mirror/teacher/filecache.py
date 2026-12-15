"""Persistent on-disk cache of engine analyses (JSON).

Same keying as AnalysisCache ((FEN, limit, multipv, ENGINE, SCHEMA)), but
the entries survive the process: re-reviewing the same games with the same
settings costs ZERO engine calls the second time.  The file is plain JSON:

    {"schema": <CACHE_SCHEMA_VERSION>, "entries": {"<key str>": <analysis>}}

A file written by ANY other schema (including the pre-schema flat format,
whose entries carried no engine identity) is ignored entirely: missing,
corrupt or version-mismatched files are an empty cache, and a broken cache
must never break a review.  Saving is explicit via save(), which writes
only when something new was put() since load.
"""
from __future__ import annotations

import json
import os
from collections import OrderedDict

from .cache import CACHE_SCHEMA_VERSION, AnalysisCache, CacheKey
from .types import Analysis, LineEval


def _key_str(key: CacheKey) -> str:
    return (f"{key.fen}|{key.limit_kind}|{key.limit_value}|{key.multipv}"
            f"|{key.engine}|{key.schema}")


def _analysis_to_json(analysis: Analysis) -> dict:
    return {
        "fen": analysis.fen,
        "lines": [
            {"moves": [m.uci() for m in line.moves], "cp": line.cp,
             "mate": line.mate, "depth": line.depth,
             "wdl": list(line.wdl) if line.wdl is not None else None}
            for line in analysis.lines
        ],
    }


def _analysis_from_json(payload: dict) -> Analysis:
    import chess
    return Analysis(fen=payload["fen"], lines=[
        LineEval(moves=[chess.Move.from_uci(u) for u in line["moves"]],
                 cp=line["cp"], mate=line["mate"], depth=line["depth"],
                 wdl=tuple(line["wdl"]) if line.get("wdl") else None)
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
        # "null"), a file from another schema version (including the old
        # flat format, whose keys carried no engine identity) or one bad
        # entry must start the cache empty, never raise and never
        # half-load.
        parsed: dict[CacheKey, Analysis] = {}
        try:
            if (isinstance(raw, dict) and raw.get("schema") == CACHE_SCHEMA_VERSION
                    and isinstance(raw.get("entries"), dict)):
                for key_str, payload in raw["entries"].items():
                    (fen, limit_kind, limit_value, multipv,
                     engine, schema) = key_str.rsplit("|", 5)
                    parsed[CacheKey(fen=fen, limit_kind=limit_kind,
                                    limit_value=float(limit_value),
                                    multipv=int(multipv), engine=engine,
                                    schema=int(schema))] = \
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
        raw = {"schema": CACHE_SCHEMA_VERSION,
               "entries": {_key_str(key): _analysis_to_json(analysis)
                           for key, analysis in self._store.items()}}
        tmp_path = self.path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as handle:
            json.dump(raw, handle)
        os.replace(tmp_path, self.path)
        self._dirty = False
        return len(raw["entries"])
