"""W3.2 deviation drills: replay the line, the drill fires on the move
where YOUR eval collapsed -- judged by the ENGINE, not by the book.

The opening tables only supply CONTEXT (the line name, how much of the
game was still in book); a collapse inside the book line is not a
deviation (the normal drills cover it), and an opening the tables
cannot name still fires (book 0, unnamed line): a bad move is bad
whether or not a table knows the position.  The collapse itself is the
review's published win% delta -- no book judgement anywhere.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .openings import opening_for
from .patterns import WEAK_LABELS


@dataclass
class DeviationDrill:
    """One collapse to replay: the opening context, the line up to the
    collapse move, and the published win% delta."""

    game_index: int
    opening: str | None   # "Evans Gambit (C51)"; None: unnamed line
    book_plies: int       # plies the tables covered (0 if unnamed)
    san: str
    label: str
    move_number: int
    is_black: bool
    win_pct_before: float
    win_pct_after: float
    loss: float           # the published collapse (before - after)
    line_sans: list[str] = field(default_factory=list)  # up to + incl.


def deviation_drills(games: list[list[object]]) -> list[DeviationDrill]:
    """The out-of-book collapses across the corpus, in game order.

    Out of book = the move's ply is at or after the tables' matched
    prefix (review ply is 0-based, book_plies counts matched plies).
    """
    out: list[DeviationDrill] = []
    for game_index, entries in enumerate(games):
        sans = [entry.san for entry in entries]
        info = opening_for(sans)
        book_plies = info.book_plies if info is not None else 0
        opening = (f"{info.name} ({info.eco})"
                   if info is not None else None)
        for entry in entries:
            if entry.classification.label not in WEAK_LABELS:
                continue
            if entry.ply < book_plies:
                continue  # still in book: the normal drills cover it
            cls = entry.classification
            out.append(DeviationDrill(
                game_index, opening, book_plies, entry.san, cls.label,
                entry.move_number, entry.is_black,
                cls.win_pct_before, cls.win_pct_after, cls.loss,
                sans[:entry.ply + 1]))
    return out


def _movetext(sans: list[str]) -> str:
    """The line as compact movetext ("1.e4 e5 2.Nf3 Nc6 ...").

    Standard-start assumption, same as the opening tables: even plies
    are White's moves."""
    parts = []
    for index, san in enumerate(sans):
        if index % 2 == 0:
            parts.append(f"{index // 2 + 1}.{san}")
        else:
            parts.append(san)
    return " ".join(parts)


def deviation_report(drills: list[DeviationDrill]) -> str:
    """The rendered report (deterministic: game order, then ply)."""
    game_count = len({d.game_index for d in drills})
    lines = [f"deviation drills ({game_count} game(s); each fires where "
             "YOUR eval collapsed -- judged by the engine, not by the "
             "book)"]
    if not drills:
        lines.append("(no deviation drills: no eval collapse outside "
                     "the book line in this corpus)")
        return "\n".join(lines)
    for drill in drills:
        opening = drill.opening or "unnamed line"
        who = f"{drill.move_number}..." if drill.is_black \
            else f"{drill.move_number}."
        lines.append(
            f"- game {drill.game_index + 1}, {opening}, book "
            f"{drill.book_plies} plies: {who}{drill.san} "
            f"({drill.label}) -- win% {drill.win_pct_before:.1f} -> "
            f"{drill.win_pct_after:.1f} (-{drill.loss:.1f}); replay: "
            f"{_movetext(drill.line_sans)}")
    return "\n".join(lines)
