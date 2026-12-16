#!/usr/bin/env python3
"""W7: WHY are 100 of 1508 real-game probes unmeasurable, and what
does the walk's 43% actually run?

The phase decomposition (scripts/speed_phases.py) left two questions
its timers could not answer:

1.  F1 -- 100 probes came back None (fail-closed drops) in a 101.7s
    phase.  A 30s wedge needs 60s per None (both attempts), so 100
    wedges cannot fit the phase wall: these must be FAST failures
    (engine death twice per failed probe).  This run classifies them:
    per-phase engine.analyse call counts and exception classes, plus
    the pool probers' own recreate counters.
2.  F2 -- the walk is 43% of wall; escalate_if_needed deep-checks
    borderline labels at DEEP_TIME_S on the CALLER's single engine.
    The walk-phase analyse-call count IS the live deep-search count
    (the prefill already covered every shallow key).

Script-only instrumentation: an analyse-counting wrapper on
teacher.engine.Engine, and an instance-recording ConsequenceProber
subclass patched into both import sites.  The wrapped callables stay
the originals.

Engine-heavy: run solo (the ledger's CI lesson).
"""
from __future__ import annotations

import io
import time
from pathlib import Path

import chess.pgn

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "tests" / "data" / "real_games.pgn"
N_GAMES = 20
TIME_S = 0.2
WORKERS = 4


def corpus_text(n: int) -> tuple[str, int]:
    games = []
    with CORPUS.open() as f:
        while len(games) < n:
            g = chess.pgn.read_game(f)
            if g is None:
                break
            games.append(g)
    out = io.StringIO()
    for g in games:
        exporter = chess.pgn.StringExporter(headers=True, variations=False,
                                            comments=False)
        out.write(g.accept(exporter) + "\n\n")
    return out.getvalue(), len(games)


def main() -> None:
    import teacher.consequence as cons
    import teacher.explain as explain
    from teacher.cache import AnalysisCache
    from teacher.engine import Engine

    # ---- instrumentation ------------------------------------------------
    real_analyse = Engine.analyse
    calls = [0]
    errs: dict[str, int] = {}

    def _telemetry_analyse(self, *a, **k):
        calls[0] += 1
        try:
            return real_analyse(self, *a, **k)
        except Exception as e:
            name = type(e).__name__
            errs[name] = errs.get(name, 0) + 1
            raise

    Engine.analyse = _telemetry_analyse

    class _TelProber(cons.ConsequenceProber):
        """Counts eval_cp outcomes on top of the real prober."""

        instances: list = []

        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.nones = 0
            self.calls = 0
            type(self).instances.append(self)

        def eval_cp(self, board):
            out = super().eval_cp(board)
            self.calls += 1
            if out is None:
                self.nones += 1
            return out

    real_prober_cls = cons.ConsequenceProber
    cons.ConsequenceProber = _TelProber
    explain.ConsequenceProber = _TelProber

    text, ngames = corpus_text(N_GAMES)
    print(f"corpus: {ngames} real games from {CORPUS.name}", flush=True)

    def phase_line(label: str, t_prev: float, prev_calls: int) -> float:
        t = time.perf_counter()
        print(f"  {label}: {t - t_prev:6.1f}s  analyse calls="
              f"{calls[0] - prev_calls}  errors={errs if errs else '{}'}",
              flush=True)
        return t

    try:
        with Engine(threads=1, hash_mb=64) as engine:
            cache = AnalysisCache()
            t0 = time.perf_counter()
            explain._prefill_cache(
                explain._collect_review_positions(text, TIME_S, False, None),
                cache, engine, None, WORKERS)
            t1 = phase_line("prefill", t0, 0)
            prev_calls = calls[0]
            probe_evals = explain._probe_preflight(text, engine, cache,
                                                   TIME_S, False, None,
                                                   WORKERS)
            t2 = phase_line("probes", t1, prev_calls)
            prev_calls = calls[0]
            n_probes = 0 if probe_evals is None else len(probe_evals)
            n_none = (0 if probe_evals is None else
                      sum(1 for v in probe_evals.values() if v is None))
            reviews = []
            stream = io.StringIO(text)
            while True:
                game = chess.pgn.read_game(stream)
                if game is None:
                    break
                reviews.append(explain._review_game(
                    game, engine, cache, time_s=TIME_S, adaptive=False,
                    guard_on=True, depth=None, probe_evals=probe_evals))
            t3 = phase_line("walk", t2, prev_calls)
    finally:
        Engine.analyse = real_analyse
        cons.ConsequenceProber = real_prober_cls
        explain.ConsequenceProber = real_prober_cls

    plies = sum(len(e) for e in reviews)
    total = t3 - t0
    print(f"{ngames} games, {plies} plies, total={total:.1f}s")
    print(f"probe batch: {n_probes} dedup'd board(s), {n_none} None in dict")
    if probe_evals is not None and n_none:
        # dissect the unmeasured boards WITHOUT the engine: their
        # status names the invalidity class; matching a corpus
        # mainline fen says 'before-board problem', anything else is
        # a capture-after board the gates built
        import io as _io
        mainline: set[str] = set()
        stream2 = _io.StringIO(text)
        while True:
            g = chess.pgn.read_game(stream2)
            if g is None:
                break
            b = g.board()
            mainline.add(b.fen())
            for n in g.mainline():
                b.push(n.move)
                mainline.add(b.fen())
        shown = 0
        for fen, cp in probe_evals.items():
            if cp is not None or shown >= 8:
                continue
            shown += 1
            origin = ("mainline(before)" if fen in mainline
                      else "capture-after/other")
            print(f"  None fen: {fen}  status="
                  f"{chess.Board(fen).status()!r}  origin={origin}")
    busy = [p for p in _TelProber.instances if p.calls]
    idle = [p for p in _TelProber.instances if not p.calls]
    print(f"prober instances: {len(busy)} with work, {len(idle)} idle "
          f"(per-game probers are lazy and count 0 when the preflight "
          f"covers everything)")
    for i, p in enumerate(busy):
        print(f"  prober#{i}: eval_cp calls={p.calls} None={p.nones} "
              f"recreates={p.recreates}")
    print(f"analyse errors by class: {errs if errs else 'NONE'}")
    print("note: recreates increments once per eval_cp death-cycle; "
          "deaths that recovered on attempt 1 also increment it, so "
          "None-results <= recreates; wedges (30s timeouts) leave no "
          "error entry but bound the phase wall from below")
    print("TELEMETRY COMPLETE", flush=True)


if __name__ == "__main__":
    main()
