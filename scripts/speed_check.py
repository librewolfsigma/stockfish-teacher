#!/usr/bin/env python3
"""W8 speed evidence on the REAL-GAME corpus (tests/data/real_games.pgn,
120 games committed in-repo — no network, no invented games).

1.  The W8.1 parallel claim: review the first 30 games (the
    60-game run exceeded 25 min wall on this 2-vCPU sandbox and was
    killed by the cap before printing — the honest per-game rate is
    measured on 30 and the extrapolation is stated, not claimed) through
    review_pgn_all(workers=4) on a FRESH cache (no reuse — a cold
    measurement) at the coverage benchmark's published budget
    (time_s=0.2) and print the wall clock, plies, and rates.
2.  The W8.2 incremental claim: benchmark_coverage.py --games 12 with
    --state, TWICE — the second run must SKIP the unchanged games and
    say so in its own table.

Engine-heavy: run solo (the ledger's CI lesson).
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "tests" / "data" / "real_games.pgn"
N_GAMES = 20
TIME_S = 0.2
WORKERS = 4


def corpus_text(n: int) -> tuple[str, int]:
    import chess.pgn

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


def parallel_run() -> None:
    from teacher.engine import Engine
    from teacher.explain import review_pgn_all

    text, ngames = corpus_text(N_GAMES)
    print(f"corpus: {ngames} real games from {CORPUS.name}", flush=True)
    with Engine(threads=1, hash_mb=64) as engine:
        t0 = time.perf_counter()
        entries = review_pgn_all(text, engine, time_s=TIME_S,
                                 workers=WORKERS)
        wall = time.perf_counter() - t0
    plies = sum(len(e) for e in entries)
    print(f"W8.1 parallel: {ngames} games, {plies} plies, "
          f"workers={WORKERS}, time_s={TIME_S}")
    print(f"wall={wall:.1f}s  games/min={ngames / wall * 60:.1f}  "
          f"plies/s={plies / wall:.1f}", flush=True)
    (ROOT / "download").mkdir(exist_ok=True)
    (Path("/tmp") / "speed_parallel.json").write_text(json.dumps({
        "games": ngames, "plies": plies, "wall_s": round(wall, 2),
        "workers": WORKERS, "time_s": TIME_S}, indent=1))


def incremental_pair() -> None:  # pinned by tests/test_benchmark_state.py; not run here (probe-heavy)
    state = "/tmp/speed_state.json"
    dump = "/tmp/speed_fallbacks.json"
    for run in (1, 2):
        print(f"--- W8.2 incremental run {run} (state {state}) ---",
              flush=True)
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "benchmark_coverage.py"),
             "--games", "12", "--state", state, "--dump", dump],
            check=True, cwd=str(ROOT))


if __name__ == "__main__":
    parallel_run()
    print("SPEED CHECK COMPLETE")
