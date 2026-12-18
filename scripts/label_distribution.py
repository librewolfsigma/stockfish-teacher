#!/usr/bin/env python3
"""W8 acceptance: the label distribution on REAL games.

The taxonomy must not degenerate: brilliant/great/miss/tricky stay
RARE, book appears only in openings, forced is sparse (forced
recaptures), and the mistake-family bands keep their Lichess shape.
Run AFTER the full suite (engine-heavy: run solo).
"""
from __future__ import annotations

import io
import sys
import time
from collections import Counter
from pathlib import Path

import chess.pgn

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "tests" / "data" / "real_games.pgn"
N_GAMES = 10
TIME_S = 0.2


def main() -> None:
    sys.path.insert(0, str(ROOT))
    from teacher.engine import Engine
    from teacher.explain import review_pgn_all

    games = []
    with CORPUS.open() as f:
        while len(games) < N_GAMES:
            g = chess.pgn.read_game(f)
            if g is None:
                break
            games.append(g)
    out = io.StringIO()
    for g in games:
        exporter = chess.pgn.StringExporter(headers=True, variations=False,
                                            comments=False)
        out.write(g.accept(exporter) + "\n\n")
    text = out.getvalue()

    t0 = time.perf_counter()
    with Engine(threads=1, hash_mb=64) as engine:
        # guard OFF: the distribution question is about the LABELS (the
        # band backbone + the W8 overlays), which do not depend on the
        # escalation probes; guard-on adds ~3x wall for re-verification
        # this measurement does not need.  workers=2 = the 2-vCPU floor.
        reviews = review_pgn_all(text, engine, time_s=TIME_S,
                                 guard_on=False, workers=2)
    wall = time.perf_counter() - t0

    labels = Counter()
    bands = Counter()
    book_plies = []
    for entries in reviews:
        for e in entries:
            labels[e.classification.label] += 1
            bands[e.classification.band or e.classification.label] += 1
            if e.classification.label == "book":
                book_plies.append(e.ply)
    plies = sum(labels.values())
    print(f"{len(reviews)} games, {plies} plies, {TIME_S}s budget, "
          f"wall {wall:.0f}s")
    print("labels:", dict(labels.most_common()))
    print("bands:", dict(sorted(bands.items())))
    print(f"book plies: min={min(book_plies) if book_plies else '-'} "
          f"max={max(book_plies) if book_plies else '-'} "
          f"count={len(book_plies)}")
    # the sanity shape (soft, honest bounds -- not hard asserts):
    for rare in ("brilliant", "great", "miss", "tricky"):
        pct = labels.get(rare, 0) / plies * 100 if plies else 0
        print(f"{rare}: {labels.get(rare, 0)} ({pct:.1f}%)")
    print("DISTRIBUTION COMPLETE")


if __name__ == "__main__":
    main()
