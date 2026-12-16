#!/usr/bin/env python3
"""W7: the phase decomposition of the W6 number.

The W6 ledger stated the next-lever decision must come from data, not
guesswork.  This run times the three phases of
review_pgn_all(workers>1) SEPARATELY on the same 20-game corpus,
budget, and worker count that produced wall=347.6s, plus the honest
telemetry the pool's fail-closed contract owes:

- prefill wall (the W8.1 parallel cache fill),
- probe-batch wall + how many distinct boards the gates ask for
  (the dedup'd preflight batch) + how many came back None
  (unmeasurable -> fail-closed drops),
- walk wall + how many positions escalated (live deep searches in the
  serial walk) + how many live-fallback probe engines had to boot
  (dict misses -- the completeness telemetry on REAL games).

No product code is instrumented: the phases are driven through the
same internal functions review_pgn_all calls, in the same order, with
the same defaults (guard_on=True, adaptive=False, depth=None), so the
total must reproduce the W6 number up to engine noise.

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
    import teacher.explain as explain
    from teacher.cache import AnalysisCache
    from teacher.engine import Engine

    text, ngames = corpus_text(N_GAMES)
    print(f"corpus: {ngames} real games from {CORPUS.name}", flush=True)

    # script-only counters around the module callables (_review_game
    # resolves these names from the module globals at call time)
    real_escalate = explain.escalate_if_needed
    real_factory = explain._new_probe_engine
    esc_count = [0]
    boots = [0]

    def _counting_escalate(*a, **k):
        esc_count[0] += 1
        return real_escalate(*a, **k)

    def _counting_factory():
        boots[0] += 1
        return real_factory()

    explain.escalate_if_needed = _counting_escalate
    explain._new_probe_engine = _counting_factory

    try:
        with Engine(threads=1, hash_mb=64) as engine:
            cache = AnalysisCache()
            t0 = time.perf_counter()
            explain._prefill_cache(
                explain._collect_review_positions(text, TIME_S, False, None),
                cache, engine, None, WORKERS)
            t1 = time.perf_counter()
            boots_before = boots[0]
            probe_evals = explain._probe_preflight(text, engine, cache,
                                                   TIME_S, False, None,
                                                   WORKERS)
            t2 = time.perf_counter()
            pool_boots = boots[0] - boots_before
            n_probes = 0 if probe_evals is None else len(probe_evals)
            n_none = (0 if probe_evals is None
                      else sum(1 for v in probe_evals.values() if v is None))
            reviews = []
            stream = io.StringIO(text)
            while True:
                game = chess.pgn.read_game(stream)
                if game is None:
                    break
                reviews.append(explain._review_game(
                    game, engine, cache, time_s=TIME_S, adaptive=False,
                    guard_on=True, depth=None, probe_evals=probe_evals))
            t3 = time.perf_counter()
    finally:
        explain.escalate_if_needed = real_escalate
        explain._new_probe_engine = real_factory

    plies = sum(len(e) for e in reviews)
    walk_boots = boots[0] - boots_before - pool_boots
    pre, probe, walk = t1 - t0, t2 - t1, t3 - t2
    total = t3 - t0
    print(f"{ngames} games, {plies} plies, workers={WORKERS}, "
          f"time_s={TIME_S}, guard_on=True")
    print(f"prefill: {pre:7.1f}s  ({pre / total * 100:4.1f}%)")
    print(f"probes:  {probe:7.1f}s  ({probe / total * 100:4.1f}%)  "
          f"{n_probes} dedup'd board(s), {n_none} unmeasurable (None)")
    print(f"walk:    {walk:7.1f}s  ({walk / total * 100:4.1f}%)  "
          f"{esc_count[0]} escalation(s), {walk_boots} live-fallback "
          f"engine boot(s)")
    print(f"total:   {total:7.1f}s  (W6 measured 347.6s on this corpus)")
    (ROOT / "download").mkdir(exist_ok=True)
    (Path("/tmp") / "speed_phases.json").write_text(
        '{\n'
        f' "games": {ngames}, "plies": {plies},\n'
        f' "prefill_s": {pre:.1f}, "probe_s": {probe:.1f},'
        f' "walk_s": {walk:.1f}, "total_s": {total:.1f},\n'
        f' "probe_boards": {n_probes}, "probe_none": {n_none},\n'
        f' "escalations": {esc_count[0]}, "fallback_boots": {walk_boots},'
        f' "pool_boots": {pool_boots}\n}}\n')
    print("PHASE DECOMPOSITION COMPLETE", flush=True)


if __name__ == "__main__":
    main()
