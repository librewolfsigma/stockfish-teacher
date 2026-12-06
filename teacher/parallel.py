"""S4.3: parallel review of many games — one engine per worker.

Determinism contract: the OUTPUT ORDER is always the input game order,
regardless of --jobs; with a deterministic engine the results are
byte-identical to --jobs 1 (tests/test_jobs.py).  Caches: each worker
fills its own in-memory AnalysisCache; they are merged into the caller's
cache AFTER the workers join (sequential, lock-free, no corruption).
"""
from __future__ import annotations

import io
from concurrent.futures import ThreadPoolExecutor

import chess.pgn

from .cache import AnalysisCache
from .explain import ReviewEntry, review_pgn_all


def _split_games(pgn_text: str, jobs: int) -> list[str]:
    """One PGN string per game, round-robin balanced across workers."""
    games: list[str] = []
    stream = io.StringIO(pgn_text)
    while True:
        game = chess.pgn.read_game(stream)
        if game is None:
            break
        exporter = chess.pgn.StringExporter(headers=True, comments=True,
                                            variations=False)
        games.append(game.accept(exporter) + "\n")
    if jobs <= 1 or len(games) <= 1:
        return [pgn_text]
    chunks: list[list[str]] = [[] for _ in range(min(jobs, len(games)))]
    for index, text in enumerate(games):
        chunks[index % len(chunks)].append(text)
    return ["\n\n".join(chunk) for chunk in chunks]


def review_many(pgn_text: str, engine_factory, jobs: int = 1,
                cache: AnalysisCache | None = None,
                time_s: float | None = None,
                adaptive: bool = False,
                ) -> list[list[ReviewEntry]]:
    """Review every game in `pgn_text` with up to `jobs` engines.

    engine_factory() must return an engine-like object (the real Engine
    or a test fake).  With jobs <= 1 this is a plain sequential review on
    ONE engine; results are identical in both modes for a deterministic
    engine.
    """
    chunks = _split_games(pgn_text, jobs)
    if len(chunks) <= 1:
        kwargs = {"cache": cache, "adaptive": adaptive}
        if time_s is not None:
            kwargs["time_s"] = time_s
        return review_pgn_all(chunks[0], engine_factory(), **kwargs)

    worker_caches: list[AnalysisCache] = []

    def run_chunk(chunk: str, slot: int) -> list[list[ReviewEntry]]:
        worker_cache = AnalysisCache()
        worker_caches.append(worker_cache)
        kwargs = {"cache": worker_cache, "adaptive": adaptive}
        if time_s is not None:
            kwargs["time_s"] = time_s
        engine = engine_factory()
        entered = hasattr(engine, "__enter__")
        if entered:
            engine.__enter__()
        try:
            return review_pgn_all(chunk, engine, **kwargs)
        finally:
            if entered:
                engine.__exit__(None, None, None)

    with ThreadPoolExecutor(max_workers=len(chunks)) as pool:
        futures = [pool.submit(run_chunk, chunk, slot)
                   for slot, chunk in enumerate(chunks)]
        parts = [future.result() for future in futures]

    # deterministic output order: worker i reviewed games i, i+N, i+2N ...;
    # index-major re-interleave restores the original game order
    merged = []
    per_worker = [len(part) for part in parts]
    max_len = max(per_worker)
    for game_index in range(max_len):
        for part in parts:
            if game_index < len(part):
                merged.append(part[game_index])
    # merge caches sequentially (after the join): last-writer-wins per key
    if cache is not None:
        for worker_cache in worker_caches:
            cache.merge(worker_cache)
    return merged
