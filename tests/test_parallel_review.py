"""W8.1 parallel position analysis: the parallel path only PREFILLS the
analysis cache (every distinct position analyzed once, across several
engine processes); the review walk is the serial code unchanged,
replaying the cache.  The contract, pinned here:

1. given the SAME cache contents, the parallel run's output is
   byte-identical to the serial run's (deterministic, by construction);
2. the prefill is COMPLETE: with a fresh cache, a parallel review makes
   ZERO analysis calls on the caller's engine (phase B replays only).
"""
from __future__ import annotations

from conftest import require_stockfish
from teacher.explain import _collect_review_positions, review_pgn_all
from teacher.jsonout import dumps, review_json

TWO_GAMES = """[Event "Scholar"]
[Result "1-0"]

1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0

[Event "Legal"]
[Result "1-0"]

1. e4 e5 2. Bc4 d6 3. Nf3 Bg4 4. Nc3 g6 5. Nxe5 Bxd1 6. Bxf7+ Ke7 7. Nd5# 1-0
"""


def test_parallel_reviews_are_byte_identical_to_serial(monkeypatch) -> None:
    require_stockfish()
    import teacher.explain as explain
    from teacher.cache import AnalysisCache
    from teacher.engine import Engine

    # the gates' probes are LIVE depth-12 searches, and Lazy-SMP noise
    # between independent processes is exactly the noise this test
    # declares out of scope — pin the probe answers (swing 0, every
    # claim kept) so byte-identity is exact by construction; the
    # scripted-probe equivalence is property-tested in
    # tests/test_probe_pool.py
    class _ZeroProbe:
        def analyse(self, board, depth=None):
            line = type("L", (), {"mate": None, "cp": 0})()
            return type("A", (), {"best": lambda self: line})()

    monkeypatch.setattr(explain, "_new_probe_engine", lambda: _ZeroProbe())
    with Engine() as engine:
        # ONE shared cache: the serial run fills it, the parallel run
        # replays exactly the same entries — byte-identical output is
        # the CONTRACT (engine noise between independent processes is
        # not a pipeline property and is deliberately out of scope)
        cache = AnalysisCache()
        serial = review_pgn_all(TWO_GAMES, engine, cache=cache, depth=1,
                                time_s=0.05, adaptive=False, guard_on=False)
        parallel = review_pgn_all(TWO_GAMES, engine, cache=cache, depth=1,
                                  time_s=0.05, adaptive=False,
                                  guard_on=False, workers=3)
    assert dumps(review_json(serial)) == dumps(review_json(parallel)), \
        "parallel reviews drifted from the serial path"


def test_parallel_prefill_covers_every_position() -> None:
    require_stockfish()
    from teacher.cache import AnalysisCache
    from teacher.engine import Engine
    with Engine() as engine:
        calls = {"n": 0}
        original = type(engine).analyse

        def counting(self, board, **kwargs):
            if self is engine:  # workers are separate instances
                calls["n"] += 1
            return original(self, board, **kwargs)

        type(engine).analyse = counting
        try:
            cache = AnalysisCache()
            review_pgn_all(TWO_GAMES, engine, cache=cache, depth=1,
                           time_s=0.05, adaptive=False, guard_on=False,
                           workers=3)
        finally:
            type(engine).analyse = original
        # phase B replayed the cache: the caller's engine was never used
        assert calls["n"] == 0, \
            f"serial walk made {calls['n']} analysis calls the prefill missed"
        # and the cache holds exactly the distinct review positions
        expected = len(_collect_review_positions(TWO_GAMES, 0.05, False, 1))
        assert len(cache._store) == expected


def test_workers_default_one_is_serial() -> None:
    # workers=1 (the default) must not build a worker pool at all: the
    # serial path is exactly the pre-W8.1 code (spawn count unchanged)
    require_stockfish()
    from teacher.engine import Engine
    engine = Engine()
    engine.__enter__()
    try:
        before = engine.spawn_count
        review_pgn_all(TWO_GAMES, engine, depth=1, time_s=0.05,
                       guard_on=False)
        assert engine.spawn_count == before  # the one reused process
    finally:
        engine.__exit__(None, None, None)
