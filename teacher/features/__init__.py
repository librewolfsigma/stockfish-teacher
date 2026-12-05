"""Feature detector package: verified Facts about a position.

Each module below exposes detectors that are pure functions of a
python-chess Board and return a list of Facts.  Nothing here invents chess
rules: attacks, pins, legal moves and checkmate all come from python-chess.
"""
from __future__ import annotations

import chess

from ..types import Fact, LineEval
from . import king, material, pawns, positional, tactics

# Lower number = more important; used when an explanation can quote only a
# couple of facts.
FACT_ORDER = {
    "mate_in_1": 0,
    "mate_threat": 1,
    "hanging": 2,
    "trapped": 3,
    "fork": 4,
    "skewer": 5,
    "discovered_attack": 6,
    "material_change": 7,
    "pin_absolute": 8,
    "pin_relative": 9,
    "back_rank_weakness": 10,
    "missing_pawn_shield": 11,
    "open_file_near_king": 12,
    "passed_pawn": 13,
    "isolated_pawn": 14,
    "doubled_pawns": 15,
    "material_balance": 16,
}

# Fact kinds that describe a DANGER for the side they are about (as opposed
# to an OPPORTUNITY against the opponent).  mate_threat is the exception:
# its side is the side DELIVERING the threatened mate, so whether it is a
# danger depends on the viewer -- see is_danger_for().
DANGER_KINDS = {
    "hanging",
    "trapped",
    "mate_threat",
    "skewer",
    "pin_absolute",
    "pin_relative",
    "back_rank_weakness",
    "missing_pawn_shield",
    "open_file_near_king",
}


def is_danger_for(fact: Fact, color: chess.Color) -> bool:
    """True when `fact` describes a danger for `color`.

    Single source of truth for the per-kind side conventions (documented on
    Fact): most danger kinds carry side = the threatened side, but
    mate_threat is an OPPORTUNITY kind -- side = the side that would
    deliver the mate -- so a mate_threat is a danger for the OTHER color,
    never for the side that threatens.  Filtering dangers with plain
    `f.side == color` would misread the mover's own mating opportunity as
    a danger to the mover."""
    if fact.kind == "mate_threat":
        return fact.side != color
    return fact.side == color


def collect_facts(
    board: chess.Board,
    line: LineEval | None = None,
    before: chess.Board | None = None,
    played: chess.Move | None = None,
) -> list[Fact]:
    """Run every detector on `board` (and along `line`, when given).

    `before`/`played` describe the move that led to `board`; the material
    delta is then measured from before that move (its own capture counts).
    """
    return [
        *material.detect(board, line, before=before, played=played),
        *tactics.detect(board),
        *king.detect(board),
        *pawns.detect(board),
    ]


def sort_facts(facts: list[Fact]) -> list[Fact]:
    """Most instructive facts first, for explanations that quote 1-2 facts."""
    return sorted(facts, key=lambda f: FACT_ORDER.get(f.kind, 99))


def facts_of_kind(facts: list[Fact], kind: str) -> list[Fact]:
    return [f for f in facts if f.kind == kind]
