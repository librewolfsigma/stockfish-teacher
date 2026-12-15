"""W3.1 repertoire extraction: the user's openings from THEIR corpus.

The most-played lines, ranked, with the collapse spots (where YOUR
eval dropped) carrying the FEN and the replay movetext so every claim
can be set up on the board.  Unlike the W3.2 deviation drills (which
fire only OUT of book), the repertoire owns ALL of the user's
collapses inside their lines: an opening problem is a repertoire
problem whether or not the tables still call it book.

Honesty: counts cite games; the user side comes from --player (header
match) or --color, and without them BOTH sides are reported
symmetrically; an opening the tables cannot name goes in an "unnamed
line" bucket, never guessed; a line with no collapse says so instead
of inventing a problem.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import chess

from .openings import opening_for
from .patterns import WEAK_LABELS


@dataclass
class RepertoireSpot:
    """One collapse in the user's repertoire: the position, the move,
    the published win% delta, and the line to replay."""

    game_index: int
    fen_before: str
    san: str
    label: str
    move_number: int
    is_black: bool
    win_pct_before: float
    win_pct_after: float
    loss: float           # the published collapse (before - after)
    line_sans: list[str] = field(default_factory=list)  # up to + incl.


@dataclass
class RepertoireLine:
    """One named line of the user's repertoire, most-played first."""

    opening: str          # "Italian Game (C50)" | "unnamed line"
    side: str             # "white" | "black": the USER's side
    games: list[int] = field(default_factory=list)   # 0-based, sorted
    spots: list[RepertoireSpot] = field(default_factory=list)


def repertoire_lines(games: list[list[object]],
                     user_is_black: list[bool]) -> list[RepertoireLine]:
    """Group the corpus into the user's named lines.

    user_is_black[i] = the side the USER played in game i (False when
    unknown/unspecified and the caller wants the White view).  Spots
    are the USER's weak moves only -- the opponent's collapses are
    theirs, not repertoire problems."""
    groups: dict[tuple[str, str], RepertoireLine] = {}
    for index, entries in enumerate(games):
        sans = [entry.san for entry in entries]
        info = opening_for(sans)
        opening = (f"{info.name} ({info.eco})"
                   if info is not None else "unnamed line")
        side = "black" if user_is_black[index] else "white"
        line = groups.setdefault(
            (opening, side), RepertoireLine(opening, side))
        line.games.append(index)
        user_color = chess.BLACK if user_is_black[index] else chess.WHITE
        for entry in entries:
            if entry.color != user_color:
                continue
            if entry.classification.label not in WEAK_LABELS:
                continue
            cls = entry.classification
            line.spots.append(RepertoireSpot(
                index, entry.fen_before, entry.san, cls.label,
                entry.move_number, entry.is_black,
                cls.win_pct_before, cls.win_pct_after, cls.loss,
                sans[:entry.ply + 1]))
    lines = sorted(groups.values(),
                   key=lambda l: (-len(l.games), l.opening, l.side))
    return lines


def _movetext(sans: list[str]) -> str:
    """The line as compact movetext ("1.e4 e5 2.Nf3 Nc6 ...").

    Standard-start assumption, same as the opening tables (duplicated
    from deviations.py on purpose: a tiny pure helper, two owners)."""
    parts = []
    for index, san in enumerate(sans):
        if index % 2 == 0:
            parts.append(f"{index // 2 + 1}.{san}")
        else:
            parts.append(san)
    return " ".join(parts)


def repertoire_report(lines: list[RepertoireLine]) -> str:
    """The rendered report (deterministic: most-played first, then
    opening name, then side)."""
    game_count = len({g for line in lines for g in line.games})
    header = (f"your repertoire ({game_count} game(s), {len(lines)} "
              "line(s); every collapse spot cites the position and the "
              "line so each claim replays on the board)")
    if not lines:
        return header + "\n(no games to analyze)"
    out = [header]
    for line in lines:
        cited = ", ".join(str(g + 1) for g in line.games)
        out.append(f"{line.opening} as {line.side.capitalize()} -- "
                   f"{len(line.games)} game(s) (games {cited}):")
        if not line.spots:
            out.append("  (no eval collapse recorded in this line)")
            continue
        for spot in line.spots:
            who = f"{spot.move_number}..." if spot.is_black \
                else f"{spot.move_number}."
            out.append(
                f"- game {spot.game_index + 1}: {who}{spot.san} "
                f"({spot.label}) -- win% {spot.win_pct_before:.1f} -> "
                f"{spot.win_pct_after:.1f} (-{spot.loss:.1f}); replay: "
                f"{_movetext(spot.line_sans)}; position: "
                f"{spot.fen_before}")
    return "\n".join(out)
