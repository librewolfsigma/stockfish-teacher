"""W3.3 opponent-model notes: recurring opponent setups in the corpus.

From the SAME games and the SAME fact rules the rest of the teacher
uses: the opponent's first move (their choice as White), the opening
they defended with (their choice as Black, named by the bundled ECO
tables -- no engine, no network), and where opponents crack (their
weak moves' verified causes, judged by entry_causes like every other
surface).

Honesty: counts cite games; a setup seen in fewer than
OPPONENT_MIN_GAMES distinct games is never called a pattern (the
minimum-N gate -- no invented trends from thin data); games the
--player filter cannot place are excluded and the exclusion is stated;
a defense the opening tables cannot name is skipped, not guessed.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import chess

from .config import OPPONENT_MIN_GAMES
from .openings import opening_for
from .patterns import WEAK_LABELS, entry_causes
from .report import read_game_headers_from_text


@dataclass
class SetupNote:
    """One recurring opponent setup, with the games that cite it."""

    side: str           # "white" | "black": the OPPONENT's color
    kind: str           # "first move" | "defense (opening)"
    detail: str         # "e4" or "Sicilian Defense (B20)"
    games: list[int] = field(default_factory=list)  # 0-based, sorted


@dataclass
class CauseNote:
    """One recurring verified cause in the OPPONENT's weak moves."""

    kind: str
    count: int
    games: list[int] = field(default_factory=list)


def opponent_setups(sans_per_game: list[list[str]],
                    opponent_is_black: list[bool],
                    min_games: int = OPPONENT_MIN_GAMES,
                    ) -> list[SetupNote]:
    """The opponent setups recurring across >= min_games distinct
    games.  A White opponent is described by their first move (their
    unambiguous choice); a Black opponent by the opening name (their
    defense choice).  Below the gate: nothing is claimed."""
    first_moves: dict[str, list[int]] = {}
    defenses: dict[str, list[int]] = {}
    for index, (sans, is_black) in enumerate(
            zip(sans_per_game, opponent_is_black)):
        if is_black:
            if len(sans) >= 2:
                info = opening_for(sans)
                if info is not None:  # unnamed lines are skipped, not guessed
                    defenses.setdefault(f"{info.name} ({info.eco})",
                                        []).append(index)
        else:
            if sans:
                first_moves.setdefault(sans[0], []).append(index)
    notes = [SetupNote("white", "first move", move, sorted(games))
             for move, games in first_moves.items()]
    notes += [SetupNote("black", "defense (opening)", name, sorted(games))
              for name, games in defenses.items()]
    notes = [n for n in notes if len(n.games) >= min_games]
    notes.sort(key=lambda n: (-len(n.games), n.side, n.kind, n.detail))
    return notes


def opponent_weak_causes(reviews: list[list[object]],
                         opponent_is_black: list[bool],
                         min_games: int = OPPONENT_MIN_GAMES,
                         ) -> list[CauseNote]:
    """Where opponents crack: the verified causes of their weak moves,
    same fact rules as every other surface, gated like the setups."""
    counts: dict[str, int] = {}
    games_per_kind: dict[str, set[int]] = {}
    for index, (entries, is_black) in enumerate(
            zip(reviews, opponent_is_black)):
        want = chess.BLACK if is_black else chess.WHITE
        for entry in entries:
            if entry.color != want:
                continue
            if entry.classification.label not in WEAK_LABELS:
                continue
            try:
                kinds = entry_causes(entry)
            except (AttributeError, ValueError):
                continue  # malformed entry: no verifiable causes
            for kind in kinds:
                counts[kind] = counts.get(kind, 0) + 1
                games_per_kind.setdefault(kind, set()).add(index)
    notes = [CauseNote(kind, counts[kind], sorted(games_per_kind[kind]))
             for kind in counts
             if len(games_per_kind[kind]) >= min_games]
    notes.sort(key=lambda n: (-len(n.games), -n.count, n.kind))
    return notes


def opponents_report(reviews: list[list[object]], pgn_text: str,
                     player: str | None = None,
                     color: str | None = None,
                     min_games: int = OPPONENT_MIN_GAMES) -> str:
    """The opponent-model report.  --player NAME keeps the games NAME
    played (header match, like the other commands) and the opponent is
    the other side in each; --color white|black means the side YOU
    played; with neither flag BOTH sides are reported (no assumption
    of who you are)."""
    total = len(reviews)
    if color:
        user_is_black = color.lower() in ("b", "black")
        kept = list(range(total))
        opponent_is_black = [not user_is_black] * total
    else:
        opponent_is_black = [False] * total
        if player:
            wanted = player.strip().lower()
            try:
                headers = read_game_headers_from_text(pgn_text)
            except (OSError, ValueError):
                headers = []
            kept = []
            for index in range(total):
                header = headers[index] if index < len(headers) else {}
                white = str(header.get("White", "")).lower()
                black = str(header.get("Black", "")).lower()
                if wanted == white:
                    opponent_is_black[index] = True
                    kept.append(index)
                elif wanted == black:
                    kept.append(index)
            excluded = total - len(kept)
        else:
            kept = list(range(total))
    lines = [f"opponent notes ({len(kept)} of {total} games; a setup "
             f"needs >= {min_games} games to be called a pattern)"]
    if player and total and len(kept) < total:
        lines.append(f"excluded {excluded} of {total} game(s): {player!r} "
                     "is not in the headers (case-insensitive)")
    if not kept:
        lines.append("no games to analyze")
        return "\n".join(lines)

    sans_per_game = [[e.san for e in game] for game in reviews]
    kept_sans = [sans_per_game[i] for i in kept]
    kept_reviews = [reviews[i] for i in kept]
    both = not (color or player)
    if both:
        # no user identity given: report BOTH sides symmetrically --
        # every game offers its White player as a White opponent AND
        # its Black player as a Black opponent
        setups = (opponent_setups(kept_sans, [False] * len(kept),
                                  min_games)
                  + opponent_setups(kept_sans, [True] * len(kept),
                                    min_games))
        causes_white = opponent_weak_causes(kept_reviews,
                                            [False] * len(kept),
                                            min_games)
        causes_black = opponent_weak_causes(kept_reviews,
                                            [True] * len(kept),
                                            min_games)
    else:
        setups = opponent_setups(kept_sans,
                                 [opponent_is_black[i] for i in kept],
                                 min_games)
        causes_white = opponent_weak_causes(
            kept_reviews, [opponent_is_black[i] for i in kept],
            min_games)
        causes_black = []

    white_notes = [n for n in setups if n.side == "white"]
    black_notes = [n for n in setups if n.side == "black"]
    if white_notes:
        lines.append("as White, opponents opened:")
        for note in white_notes:
            lines.append(_cited(note.detail, note.games))
    if black_notes:
        lines.append("as Black, opponents defended with:")
        for note in black_notes:
            lines.append(_cited(note.detail, note.games))
    if causes_white:
        heading = ("where opponents crack, as White (their weak moves, "
                   "verified causes):" if both else
                   "where opponents crack (their weak moves, verified "
                   "causes):")
        lines.append(heading)
        for note in causes_white:
            lines.append(_cited(f"{note.kind} ({note.count}x)",
                                note.games))
    if causes_black:
        lines.append("where opponents crack, as Black (their weak "
                     "moves, verified causes):")
        for note in causes_black:
            lines.append(_cited(f"{note.kind} ({note.count}x)",
                                note.games))
    if not (white_notes or black_notes or causes_white or causes_black):
        lines.append(f"no recurring opponent setup above the "
                     f"{min_games}-game gate yet: nothing to prepare "
                     "for that the data can back")
    return "\n".join(lines)


def _cited(detail: str, games: list[int]) -> str:
    """One report line: the count CITES the games (1-based)."""
    cited = ", ".join(str(i + 1) for i in games)
    return f"- {detail} -- {len(games)} game(s) (games {cited})"
