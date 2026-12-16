"""W6 perf round: the consequence-probe pool.

The W5 measurement (20 real games, wall 1114.7s) put ~2/3 of the
review wall on the SERIAL consequence probes; the pool fans the same
probes across K engines.  The contract is the W8.1 shape: the parallel
path must be indistinguishable from the serial one — the same boards
requested (completeness), the same verdicts (equivalence), byte-
identical reviews given a scripted probe factory, fail-closed
preserved (S50), and the kill-switch intact.
"""
from __future__ import annotations

import chess
import chess.pgn

from conftest import require_stockfish
from teacher.consequence import (ProbePool, RecordingEval,
                                 gate_hanging_facts)
from teacher.explain import (_collect_probe_tasks, _dry_gate, _review_game,
                             _new_probe_engine, review_pgn_all)
from teacher.types import Fact


# ---------------------------------------------------------------- fakes
class _FakeLine:
    def __init__(self, cp: int | None):
        self.cp = cp
        self.mate = None


class _FakeAnalysis:
    def __init__(self, cp: int | None):
        self._cp = cp

    def best(self):
        return None if self._cp is None else _FakeLine(self._cp)


class _FakeProbeEngine:
    """The probe-engine surface only: analyse(board, depth=...)."""

    def __init__(self, table: dict[str, int], *, die: bool = False):
        self._table = table
        self._die = die

    def analyse(self, board, depth=None):
        if self._die:
            raise RuntimeError("probe engine died")
        return _FakeAnalysis(self._table.get(board.fen(), 0))


def _hang_facts(board: chess.Board, side: bool) -> list[Fact]:
    """A hanging claim built by hand: `side`'s piece on e5 attacked by
    the other side's queen on h5, undefended (the detector's contract
    reduced to the fields the gate reads)."""
    attackers = [s for s in board.attackers(not side, chess.E5)]
    return [Fact(kind="hanging", side=side, squares=[chess.E5],
                 data={"square": "e5", "piece": "p",
                       "attacker_squares": [chess.square_name(s)
                                            for s in attackers]})]


HANG_GAME = """[Event "Hang"]
[Result "*"]

1. e4 e5 2. Qh5 Ke7 3. Qxe5+ *
"""


# ---------------------------------------------------------------- pool
def test_probe_pool_eval_batch_is_order_preserving() -> None:
    boards = []
    board = chess.Board()
    for mv in ("e2e4", "e7e5", "g1f3", "b8c6"):
        boards.append(board.copy(stack=False))
        board.push(chess.Move.from_uci(mv))
    table = {b.fen(): 100 + i for i, b in enumerate(boards)}
    constructions = []

    def factory():
        constructions.append(1)
        return _FakeProbeEngine(table)

    pool = ProbePool(factory, size=4)
    try:
        out = pool.eval_batch(boards)
    finally:
        pool.close()
    assert out == [100, 101, 102, 103], out
    assert 1 <= len(constructions) <= 4


def test_probe_pool_parallelizes_a_batch() -> None:
    import time as _time

    class _SlowEngine(_FakeProbeEngine):
        def analyse(self, board, depth=None):
            _time.sleep(0.1)
            return super().analyse(board, depth=depth)

    boards = [chess.Board(fen) for fen in
              ("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",)
              * 8]
    pool = ProbePool(lambda: _SlowEngine({}), size=4)
    try:
        t0 = _time.perf_counter()
        pool.eval_batch(boards)
        wall = _time.perf_counter() - t0
    finally:
        pool.close()
    assert wall < 0.65, f"8x0.1s probes took {wall:.2f}s — not parallel"


def test_probe_pool_fail_closed_on_dead_engines() -> None:
    boards = [chess.Board(), chess.Board()]
    boards[1] = boards[0].copy(stack=False)
    boards[1].push(chess.Move.from_uci("e2e4"))
    pool = ProbePool(lambda: _FakeProbeEngine({}, die=True), size=2)
    try:
        out = pool.eval_batch(boards)
    finally:
        pool.close()
    assert out == [None, None], "a dead probe must yield None (S50)"


# ------------------------------------------------------- dry gate/recorder
def test_dry_gate_records_what_the_gates_probe() -> None:
    # Qe4 (not Qh5): the fixture itself must be a legal position —
    # Qh5 checked the black king along the h5-e8 diagonal, the exact
    # OPPOSITE_CHECK class the W7 legality round hunts
    board = chess.Board("4k3/8/8/4p3/4Q3/8/8/4K3 w - - 0 1")
    record = RecordingEval()
    _dry_gate(_hang_facts(board, False), board, record)
    fens = [b.fen() for b in record.boards]
    assert board.fen() in fens, "the before-eval must be recorded"
    assert len(fens) == 2, f"before + one capture position, got {fens}"
    # the capture position: the queen took e5
    after = chess.Board("4k3/8/8/4Q3/8/8/8/4K3 b - - 0 1")
    assert after.fen() in fens, fens


def test_dry_gate_records_nothing_without_a_capture() -> None:
    board = chess.Board("4k3/8/8/4p3/8/8/8/4K3 w - - 0 1")  # no attacker
    record = RecordingEval()
    _dry_gate(_hang_facts(board, False), board, record)
    assert record.boards == [], "no legal capture -> no probes"


def test_recording_eval_answers_zero_and_dedups() -> None:
    record = RecordingEval()
    board = chess.Board()
    assert record(board) == 0
    assert record(board.copy(stack=False)) == 0
    assert len(record.boards) == 1, "the same position dedups by fen"


# ------------------------------------------------------- completeness
def test_preflight_completeness_and_zero_live_probes() -> None:
    """The dry walk must record EVERY board the real walk probes, so
    the review with a complete dict never boots a live probe engine
    (the patched factory raises if it is ever called)."""
    require_stockfish()
    import teacher.explain as explain
    from teacher.cache import AnalysisCache
    from teacher.engine import Engine

    with Engine() as engine:
        cache = AnalysisCache()
        boards = _collect_probe_tasks(HANG_GAME, engine, cache,
                                      time_s=0.05, adaptive=False, depth=1)
        assert boards, "the hang corpus must request probes"
        table = {b.fen(): 0 for b in boards}
        probe_evals = {b.fen(): 0 for b in boards}

        class _BoomFactory:
            def __call__(self):
                raise AssertionError("live probe engine booted — the "
                                     "preflight missed a board")

        games = []
        import io as _io
        stream = _io.StringIO(HANG_GAME)
        while True:
            game = chess.pgn.read_game(stream)
            if game is None:
                break
            games.append(game)
        old_factory = explain._new_probe_engine
        explain._new_probe_engine = _BoomFactory()
        try:
            entries = _review_game(games[0], engine, cache, time_s=0.05,
                                   adaptive=False, guard_on=False, depth=1,
                                   probe_evals=probe_evals)
        finally:
            explain._new_probe_engine = old_factory
        assert entries, "the review completed on the preflight dict alone"
        assert table.keys() == probe_evals.keys()


# ------------------------------------------------------- byte identity
def test_parallel_review_byte_identity_with_scripted_probes() -> None:
    """Serial vs workers=4 with the SAME scripted probe answers: the
    outputs must be byte-identical (the W8.1 property, extended to the
    probe path)."""
    require_stockfish()
    import io as _io
    import teacher.explain as explain
    from teacher.cache import AnalysisCache
    from teacher.engine import Engine
    from teacher.jsonout import dumps, review_json

    corpus = TWO_GATES_GAMES
    stream = _io.StringIO(corpus)

    def scripted_factory():
        # one shared table: every probe answers by fen, deterministically
        return _ScriptedProbeEngine()

    class _ScriptedProbeEngine(_FakeProbeEngine):
        TABLE: dict[str, int] = {}

        def analyse(self, board, depth=None):
            return _FakeAnalysis(self.TABLE.get(board.fen(), 0))

    with Engine() as engine:
        cache = AnalysisCache()
        # collect the probe requests ONCE (the same walk both paths use)
        boards = _collect_probe_tasks(corpus, engine, cache,
                                      time_s=0.05, adaptive=False, depth=1)
        _ScriptedProbeEngine.TABLE = {b.fen(): (len(b.fen()) % 40) - 20
                                      for b in boards}

        old_factory = explain._new_probe_engine
        explain._new_probe_engine = scripted_factory
        try:
            serial = review_pgn_all(corpus, engine, cache=cache,
                                    time_s=0.05, adaptive=False,
                                    guard_on=False, depth=1)
            parallel = review_pgn_all(corpus, engine, cache=cache,
                                      time_s=0.05, adaptive=False,
                                      guard_on=False, depth=1, workers=4)
        finally:
            explain._new_probe_engine = old_factory
    assert dumps(review_json(serial)) == dumps(review_json(parallel)), \
        "the probe pool drifted from the serial path"


TWO_GATES_GAMES = HANG_GAME + """
[Event "Scholar"]
[Result "1-0"]

1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0
"""


# ------------------------------------------------------- kill switch
def test_kill_switch_skips_the_pool(monkeypatch) -> None:
    require_stockfish()
    from teacher.cache import AnalysisCache
    from teacher.engine import Engine

    monkeypatch.setenv("TEACHER_NO_CONSEQUENCE", "1")
    import teacher.explain as explain

    def _boom(*a, **k):
        raise AssertionError("the pool booted with the kill-switch on")

    monkeypatch.setattr(explain, "ProbePool", _boom)
    with Engine() as engine:
        reviews = review_pgn_all(HANG_GAME, engine, cache=AnalysisCache(),
                                 time_s=0.05, adaptive=False,
                                 guard_on=False, depth=1, workers=4)
    assert reviews and reviews[0], "the kill-switch path stays serial"
