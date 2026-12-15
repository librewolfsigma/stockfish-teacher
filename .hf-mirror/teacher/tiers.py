"""W5.2 difficulty tiers: the same cause drilled at escalating depth.

Progression, not repetition -- one weak move becomes three drills:

- tier 1 RECOGNISE: the position after the move (fen_after) with the
  question "what is the danger?"; the answer (the verified causes)
  sits on its own answer line.
- tier 2 EXPLAIN: why was the played move a {label}?  The answer adds
  the published win% delta to the causes.
- tier 3 PLAY: the position before the move (fen_before) with "play
  the full best line"; the answer is the stored best line before the
  move, rendered in SAN (house movetext style, numbered from the
  entry's own position).

Every tier renders EXISTING facts (fen_after/fen_before, entry_causes,
the classification delta, best_line_before) -- no new analysis,
nothing invented.  A move with no verified cause gets no pack; a move
whose best line was not stored renders tier 3 as unavailable, stated.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import chess

from .patterns import WEAK_LABELS, entry_causes, weak_moves

CAUSE_ORDER = ("missed_mate", "walked_into_mate", "hanging_piece",
               "fork", "pin", "material_change", "mate_threat")


@dataclass
class TierPack:
    """One weak move and its three drills (question + answer each)."""

    game_index: int
    ply: int
    move_number: int
    is_black: bool
    san: str
    label: str
    fen_before: str
    fen_after: str
    causes: list[str]      # sorted by CAUSE_ORDER, then name
    tier1: str
    answer1: str
    tier2: str
    answer2: str
    tier3: str
    answer3: str


def _side_name(is_black: bool) -> str:
    return "Black" if is_black else "White"


def _move_token(entry) -> str:
    dots = "..." if entry.is_black else "."
    return f"{entry.move_number}{dots}{entry.san}"


def _line_sans(fen: str, moves: list[chess.Move]) -> str:
    """The line as compact house movetext, numbered from fen."""
    san = chess.Board(fen).variation_san(moves)
    return re.sub(r"(\d+)\.{1,3} ", r"\1...", san, count=0) \
        if "..." in san.split(" ")[0] else re.sub(r"(\d+)\. ", r"\1.", san)


def _tier1(entry, causes: list[str]) -> tuple[str, str]:
    question = (f"tier 1 recognise: set up {entry.fen_after} -- a "
                f"danger for {_side_name(entry.is_black)} sits in "
                "this position; name it.")
    answer = f"answer: {', '.join(causes)}"
    return question, answer


def _tier2(entry, causes: list[str]) -> tuple[str, str]:
    question = (f"tier 2 explain: why was {_move_token(entry)} a "
                f"{entry.classification.label}?")
    answer = (f"answer: it allowed {', '.join(causes)} -- win% "
              f"{entry.classification.win_pct_before:.1f} -> "
              f"{entry.classification.win_pct_after:.1f}")
    return question, answer


def _tier3(entry) -> tuple[str, str]:
    line = entry.best_line_before
    if line is None or not line.moves:
        return ("tier 3 play the full best line: (no best line stored "
                "for this move: shallower analysis cannot render this "
                "tier)"), ""
    sans = _line_sans(entry.fen_before, list(line.moves))
    question = (f"tier 3 play the full best line: set up "
                f"{entry.fen_before} -- {_side_name(entry.is_black)} "
                "to move; play the whole line the engine would.")
    return question, f"answer: {sans}"


def _cause_key(kind: str) -> tuple[int, str]:
    return (CAUSE_ORDER.index(kind) if kind in CAUSE_ORDER
            else len(CAUSE_ORDER), kind)


def tier_packs(games: list[list[object]]) -> list[TierPack]:
    """One pack per weak move with a verified cause, in game order
    then ply order (the drill-selection rules, not new ones)."""
    packs: list[TierPack] = []
    for game_index, entries in enumerate(games):
        for _idx, entry in weak_moves([entries]):
            causes = sorted(entry_causes(entry), key=_cause_key)
            if not causes:
                continue  # a weak move with no verified cause is not a drill
            t1, a1 = _tier1(entry, causes)
            t2, a2 = _tier2(entry, causes)
            t3, a3 = _tier3(entry)
            packs.append(TierPack(
                game_index, entry.ply, entry.move_number,
                entry.is_black, entry.san,
                entry.classification.label,
                entry.fen_before, entry.fen_after, causes,
                t1, a1, t2, a2, t3, a3))
    return packs


def tiers_report(games: list[list[object]]) -> str:
    """The rendered report (deterministic: game order, then ply)."""
    lines = ["difficulty tiers (recognise -> explain -> play the "
             "full line; every tier renders existing facts)"]
    packs = tier_packs(games)
    if not packs:
        lines.append("(no tier drills in this corpus: no weak move "
                     "carried a verified cause)")
        return "\n".join(lines)
    for pack in packs:
        dots = "..." if pack.is_black else "."
        lines.append(f"- game {pack.game_index + 1}, ply {pack.ply + 1}, "
                     f"{pack.move_number}{dots}{pack.san} "
                     f"({pack.label}); causes: {', '.join(pack.causes)}")
        lines.append(f"  {pack.tier1}")
        lines.append(f"  {pack.answer1}")
        lines.append(f"  {pack.tier2}")
        lines.append(f"  {pack.answer2}")
        lines.append(f"  {pack.tier3}")
        if pack.answer3:
            lines.append(f"  {pack.answer3}")
    return "\n".join(lines)
