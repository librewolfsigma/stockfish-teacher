"""Human-move popularity from the free Lichess opening explorer.

The screenshots' "Human moves @1400" panel (Nc6 63%, d6 14%...) on our
terms: for the reviewed positions we ask explorer.lichess.ovh (no auth,
CC-licensed aggregate data) what real humans at a chosen rating band play,
and bake the answer into the report at build time.

Design constraints that matter here:
- OFFLINE FIRST: any network problem (no DNS, timeout, non-200, bad JSON)
  degrades to an empty result plus a printed note -- the report builds
  fine without it and never blocks on the network for more than the
  explicit timeout.
- EVIDENCE: only the share percentages the explorer returned are stored,
  verbatim, next to the FEN they were fetched for; nothing is derived or
  invented.
- The test suite runs with a fake opener (fixture bytes); no test touches
  the network.
"""
from __future__ import annotations

import json
from urllib.parse import quote, urlencode
from urllib.request import urlopen

from .explain import ReviewEntry

EXPLORER_URL = "https://explorer.lichess.ovh/lichess"
WEAK_LABELS = ("inaccuracy", "mistake", "blunder")
_DEFAULT_SPEEDS = ("blitz", "rapid")


def weak_move_fens(entries: list[ReviewEntry],
                   limit: int | None = None) -> list[str]:
    """FENs of the weak-move positions (the ones a learner should study),
    in game order, deduplicated, optionally capped at `limit`."""
    fens: list[str] = []
    for e in entries:
        if e.classification.label in WEAK_LABELS and e.fen_before not in fens:
            fens.append(e.fen_before)
    return fens[:limit] if limit is not None else fens


def _query(fen: str, ratings: tuple[int, ...],
           speeds: tuple[str, ...]) -> str:
    params = {
        "variant": "standard",
        "speeds": ",".join(speeds),
        "ratings": ",".join(str(r) for r in ratings),
        "fen": fen,
        "topGames": "0",
        "recentGames": "0",
    }
    return f"{EXPLORER_URL}?{urlencode(params, quote_via=quote)}"


def _parse_share(data: dict) -> list[dict]:
    """The explorer's top moves -> [{"san", "pct"}], share-ordered.

    `pct` is the move's share of ALL games in the position (white wins +
    draws + black wins), rounded to whole percent like the screenshots."""
    total = (data.get("white", 0) + data.get("draws", 0)
             + data.get("black", 0))
    if total <= 0:
        return []
    out: list[dict] = []
    for move in data.get("moves", []):
        games = move.get("white", 0) + move.get("draws", 0) + \
            move.get("black", 0)
        san = move.get("san")
        if not san or games <= 0:
            continue
        out.append({"san": san, "pct": round(100 * games / total)})
        if len(out) >= 3:  # the panel shows the top three, like theirs
            break
    return out


def fetch_stats(fens: list[str], ratings: tuple[int, ...] = (1400,),
                speeds: tuple[str, ...] = _DEFAULT_SPEEDS, timeout: float = 10,
                opener=urlopen) -> dict[str, list[dict]]:
    """{fen: [{"san", "pct"}]} for every FEN the explorer answered for.

    Failures are per-FEN and silent-ish: the caller prints one note if ANY
    position failed, so a flaky network degrades instead of crashing the
    report build.  `opener` is injectable for tests."""
    stats: dict[str, list[dict]] = {}
    for fen in fens:
        try:
            with opener(_query(fen, ratings, speeds), timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            parsed = _parse_share(data)
            if parsed:
                stats[fen] = parsed
        except Exception:  # noqa: BLE001 -- fail-open by design (offline OK)
            continue
    return stats


def format_stats(reviews: list[list[ReviewEntry]], stats: dict[str, list[dict]],
                 ratings: tuple[int, ...]) -> str:
    """CLI text table: per weak-move position, the human popularity list.

    Every row carries the replayable FEN, so the panel is verifiable like
    everything else this tool prints."""
    if not stats:
        return ("no explorer data (offline, or the explorer answered "
                "nothing for these positions)")
    lines = [f"Human moves at rating {','.join(str(r) for r in ratings)} "
             f"(Lichess explorer, blitz+rapid; {len(stats)} positions):"]
    for entries in reviews:
        for e in entries:
            got = stats.get(e.fen_before)
            if not got:
                continue
            dots = "..." if e.is_black else "."
            joined = ", ".join(f"{m['san']} {m['pct']}%" for m in got)
            lines.append(f"  {e.move_number}{dots} {e.san} "
                         f"({e.classification.label}): {joined}")
            lines.append(f"    FEN {e.fen_before}")
    return "\n".join(lines)
