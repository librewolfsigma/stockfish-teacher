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
                depth: int | None = None,
                workers: int = 1,
                ) -> list[list[ReviewEntry]]:
    """Review every game in `pgn_text` with up to `jobs` engines.

    engine_factory() must return an engine-like object (the real Engine
    or a test fake).  With jobs <= 1 this is a plain sequential review on
    ONE engine; results are identical in both modes for a deterministic
    engine.
    """
    chunks = _split_games(pgn_text, jobs)
    if len(chunks) <= 1:
        # A single-game PGN with --jobs N still needs a STARTED engine:
        # engine_factory() only constructs the object (the old code
        # crashed with "engine not started" here), so enter its context
        # exactly like run_chunk does, tolerating context-less fakes.
        engine = engine_factory()
        entered = hasattr(engine, "__enter__")
        if entered:
            engine.__enter__()
        kwargs = {"cache": cache, "adaptive": adaptive, "depth": depth}
        if time_s is not None:
            kwargs["time_s"] = time_s
        try:
            kwargs["workers"] = workers
            return review_pgn_all(chunks[0], engine, **kwargs)
        finally:
            if entered:
                engine.__exit__(None, None, None)

    def run_chunk(chunk: str) -> tuple[list[list[ReviewEntry]], AnalysisCache]:
        # Each worker owns its cache and RETURNS it (no shared mutable
        # state across threads); caches are merged after the join.
        worker_cache = AnalysisCache()
        engine = engine_factory()
        entered = hasattr(engine, "__enter__")
        if entered:
            engine.__enter__()
        try:
            return (review_pgn_all(chunk, engine, cache=worker_cache,
                                   adaptive=adaptive, time_s=time_s,
                                   depth=depth, workers=workers),
                    worker_cache)
        finally:
            if entered:
                engine.__exit__(None, None, None)

    with ThreadPoolExecutor(max_workers=len(chunks)) as pool:
        futures = [pool.submit(run_chunk, chunk) for chunk in chunks]
        parts = [future.result() for future in futures]

    # deterministic output order: worker i reviewed games i, i+N, i+2N ...;
    # index-major re-interleave restores the original game order
    reviews_per_worker = [part[0] for part in parts]
    merged = []
    max_len = max(len(part) for part in reviews_per_worker)
    for game_index in range(max_len):
        for part in reviews_per_worker:
            if game_index < len(part):
                merged.append(part[game_index])
    # merge caches sequentially (after the join): last-writer-wins per key
    if cache is not None:
        for _, worker_cache in parts:
            cache.merge(worker_cache)
    return merged
