"""W10.1 evidence lab: the repeat-cause rate before vs after the
learner's first drill exposure, computed over the SAME corpus with the
SAME engine -- one corpus, one definition, dates doing the split.

The exposure date is the learner's first drill day (the earliest date
in the drill stats' per-position history, W2.3).  Games bucket by
their PGN Date header: BEFORE the exposure vs AFTER.  A weak move is a
REPEAT when one of its verified cause kinds was already seen in an
EARLIER game of the same bucket (repeats across games, not within
one).  The rate is quoted only for buckets with >= LAB_MIN_WEAK
cause-carrying weak moves; undated games are excluded and counted,
never bucketed by guess.

W10.2: the lab publishes one sentence per falling cause kind ("your X
misses fell a -> b since drilling") -- measured counts only, never a
claim from a bucket that does not clear the guard.
"""
from __future__ import annotations

import datetime as dt

from .drill import load_stats
from .patterns import entry_causes, pattern_counts, weak_moves

LAB_MIN_WEAK = 5  # no claim under n=5 (the W10.1 guard)


def parse_pgn_date(value: str | None) -> str | None:
    """A PGN Date header ("2026.11.30") as ISO ("2026-11-30"); PGN's
    "????" unknown fields (or junk) are None -- never guessed."""
    if not value:
        return None
    parts = value.strip().split(".")
    if len(parts) != 3 or any(not p.isdigit() or len(p) != 2
                              and len(p) != 4 for p in parts):
        return None
    try:
        return dt.date(int(parts[0]), int(parts[1]),
                       int(parts[2])).isoformat()
    except ValueError:
        return None


def exposure_date(stats: dict) -> str | None:
    """The learner's first drill day: the earliest date in any
    position's history (ISO strings sort chronologically)."""
    days = [d for entry in stats.values()
            for d in entry.get("history", [])
            if isinstance(d, str)]
    return min(days) if days else None


def repeat_stats(games: list[list]) -> dict:
    """One bucket's measured numbers: weak moves with verified causes,
    how many repeat an EARLIER game's cause kind, the rate (None when
    nothing carries a cause), and the per-kind counts."""
    seen: set[str] = set()
    weak_causes = repeats = 0
    for game in games:
        game_causes: set[str] = set()
        game_repeats = 0
        for _, entry in weak_moves([game]):
            kinds = entry_causes(entry)
            if not kinds:
                continue
            weak_causes += 1
            if kinds & seen:
                game_repeats += 1
            game_causes |= kinds
        repeats += game_repeats
        seen |= game_causes
    counts = {kind: count for kind, (count, _) in
              pattern_counts(weak_moves(games)).items()}
    return {"weak_causes": weak_causes, "repeats": repeats,
            "rate": (repeats / weak_causes) if weak_causes else None,
            "kinds": counts}


def _rate_line(label: str, stats: dict) -> str:
    if stats["weak_causes"] < LAB_MIN_WEAK:
        return (f"  {label}: n={stats['weak_causes']} weak move(s) "
                "with verified cause(s): too few weak moves for a "
                "claim (no rate)")
    return (f"  {label}: {stats['repeats']}/{stats['weak_causes']} "
            f"repeated an earlier game's cause ({stats['rate']:.0%})")


def lab_report(games: list[list], dates: list[str | None],
               stats: dict) -> str:
    """The rendered evidence lab (deterministic: buckets in order,
    kinds by biggest drop then name)."""
    exposure = exposure_date(stats)
    if exposure is None:
        return ("evidence lab: no drill history yet -- drill with "
                "--stats to split the corpus")
    exposure_day = dt.date.fromisoformat(exposure)
    before: list[list] = []
    after: list[list] = []
    excluded = 0
    for game, raw_date in zip(games, dates):
        iso = parse_pgn_date(raw_date)
        if iso is None:
            excluded += 1
            continue
        (before if dt.date.fromisoformat(iso) < exposure_day
         else after).append(game)
    lines = [f"evidence lab (drill exposure {exposure})"]
    before_stats = repeat_stats(before)
    after_stats = repeat_stats(after)
    lines.append(f"  before drilling: {len(before)} game(s), "
                 f"{before_stats['weak_causes']} weak move(s) with "
                 "verified cause(s)")
    lines.append(f"  after drilling: {len(after)} game(s), "
                 f"{after_stats['weak_causes']} weak move(s) with "
                 "verified cause(s)")
    lines.append(f"  {_rate_line('repeat-cause rate before', before_stats)}")
    lines.append(f"  {_rate_line('repeat-cause rate after', after_stats)}")
    kinds = sorted(set(before_stats["kinds"]) | set(after_stats["kinds"]),
                   key=lambda k: (-(before_stats["kinds"].get(k, 0)
                                    - after_stats["kinds"].get(k, 0)), k))
    for kind in kinds:
        a = before_stats["kinds"].get(kind, 0)
        b = after_stats["kinds"].get(kind, 0)
        lines.append(f"  {kind}: {a} -> {b}")
    claimable = (before_stats["weak_causes"] >= LAB_MIN_WEAK
                 and after_stats["weak_causes"] >= LAB_MIN_WEAK)
    if claimable:
        falling = [(a - b, kind) for kind in kinds
                   for a, b in [(before_stats["kinds"].get(kind, 0),
                                 after_stats["kinds"].get(kind, 0))]
                   if b < a]
        if falling:
            drop, kind = max(falling, key=lambda pair: (-pair[0], pair[1]))
            a = before_stats["kinds"][kind]
            b = after_stats["kinds"][kind]
            lines.append(f"  your {kind} misses fell {a} -> {b} "
                         "since drilling")
    if excluded:
        lines.append(f"  ({excluded} undated game(s) excluded: a date "
                     "is never guessed)")
    return "\n".join(lines)


__all__ = ["LAB_MIN_WEAK", "exposure_date", "lab_report", "parse_pgn_date",
           "repeat_stats", "load_stats"]
