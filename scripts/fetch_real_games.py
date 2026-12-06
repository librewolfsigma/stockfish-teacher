#!/usr/bin/env python3
"""S2.1: fetch the real-game corpus for the coverage benchmark.

100+ public games from the Lichess API via the EXISTING importer
(teacher.import_games.fetch_lichess): 20 high-level games (DrNykterstein)
plus ~90 games from long-history accounts whose OPPONENTS span a wide
rating range (the PGN headers carry WhiteElo/BlackElo; the printed
distribution documents the mix).  Lichess games are CC0 (documented in
tests/data/README.md).  One file, kept under 800 KB; accounts that no
longer exist are skipped.  If the network is unavailable the script says
so and exits 2 (the benchmark then falls back to benchmark + seeded
games, and PROGRESS records it)."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from teacher.import_games import _get, fetch_lichess  # noqa: E402

OUT = ROOT / "tests" / "data" / "real_games.pgn"
TARGET = 120
PLAN = [
    ("DrNykterstein", 20),      # high level
    ("penguingm1", 25),         # IM Andrew Tang; opponents span levels
    ("FirouzjaAlireza", 25),    # 2700+; opponents span levels
    ("GenghisKhan44", 25),      # long-history account
    ("thibault", 25),           # lichess founder; casual-mixed pool
    ("Lance5500", 25),          # popular streamer account
    ("anselem", 25),            # young IM; opponents span levels
    ("GMWSR", 25),              # GM account
    ("ornicar", 25),            # lichess creator
]
LIMIT_BYTES = 800 * 1024


def _account_exists(username: str) -> bool:
    try:
        _get(f"https://lichess.org/api/user/{username}")
        return True
    except Exception as exc:
        print(f"{username}: not usable ({exc.__class__.__name__}), skipped")
        return False


def _elos(pgn: str) -> list[int]:
    return [int(m.group(2)) for m in
            re.finditer(r'\[(White|Black)Elo "(\d+)"\]', pgn)]


def main() -> int:
    chunks: list[str] = []
    elos: list[int] = []
    total = 0
    taken_per_account: list[str] = []
    try:
        queue = [(u, c) for u, c in PLAN if _account_exists(u)]
        for username, count in queue:
            if total >= TARGET:
                break
            try:
                text = fetch_lichess(username, max_games=count)
            except Exception as exc:
                print(f"{username}: fetch failed "
                      f"({exc.__class__.__name__}), skipped")
                continue
            # split on game boundaries: every PGN game starts with [Event
            games = [g for g in re.split(r"(?=\[Event )", text)
                     if g.startswith("[Event ") and g.strip()]
            if not games:
                games = [text]
            taken = 0
            for game in games:
                if total >= TARGET:
                    break
                chunks.append(game.strip() + "\n\n")
                elos.extend(_elos(game))
                total += 1
                taken += 1
            taken_per_account.append(f"{username}: {taken}")
            print(f"{username}: took {taken} games (total {total})")
    except Exception as exc:
        print(f"NETWORK UNAVAILABLE: {exc.__class__.__name__}: {exc}")
        return 2

    pgn = "".join(chunks)
    if not total:
        print("NETWORK UNAVAILABLE: 0 games fetched")
        return 2

    elos.sort()
    n = len(elos)
    bands = {"<1500": 0, "1500-1999": 0, "2000-2499": 0, "2500+": 0}
    for e in elos:
        key = ("<1500" if e < 1500 else "1500-1999" if e < 2000
               else "2000-2499" if e < 2500 else "2500+")
        bands[key] += 1
    print(f"\ngames: {total}, Elo entries: {n}")
    if n:
        print(f"elo min/median/max: {elos[0]}/{elos[n // 2]}/{elos[-1]}")
    print("rating bands:", bands)
    print(f"size: {len(pgn.encode())} bytes (limit {LIMIT_BYTES})")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(pgn, encoding="utf-8")
    readme = ROOT / "tests" / "data" / "README.md"
    readme.write_text(
        "# Real-game corpus (coverage benchmark)\n\n"
        "- `real_games.pgn`: " + str(total) + " public games fetched from "
        "the Lichess API with teacher.import_games.fetch_lichess "
        "(accounts that resolved: "
        + ", ".join(u for u, _ in queue) + "; per-account counts: "
        + ", ".join(taken_per_account) + ").\n"
        "- License: Lichess games are published under CC0 "
        "(https://lichess.org/terms-of-service); attribution via the PGN "
        "headers (Site/Event/Date/White/Black).\n"
        "- Rating mix (per-game WhiteElo/BlackElo headers): "
        + ", ".join(f"{k}: {v}" for k, v in bands.items()) + ".\n"
        "- Regenerate with `python scripts/fetch_real_games.py`.\n",
        encoding="utf-8")
    print(f"wrote {OUT} and {readme}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
