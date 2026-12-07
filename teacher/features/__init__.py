"""Feature detector package: verified Facts about a position.

Each module below exposes detectors that are pure functions of a
python-chess Board and return a list of Facts.  Nothing here invents chess
rules: attacks, pins, legal moves and checkmate all come from python-chess.
"""
from __future__ import annotations

import os

import chess

from ..types import Fact, LineEval
from . import king, material, pawns, positional, structure, tactics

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
    # S3 structure kinds (below the tactical ones on purpose)
    "trade_quality": 20,
    "pawn_structure_change": 21,
    "pin_change": 22,
    "rook_on_seventh": 23,
    "doubled_rooks": 24,
    "long_diagonal_bishop": 25,
    "blocked_own_bishop": 26,
    "edge_retreat": 27,
    "knight_outpost": 28,
    "centralization": 29,
    "rook_to_open_file": 30,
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
    # S3: side = the side that comes out worse (or the mover for the
    # neutral structure descriptions -- those carry their harm in data
    # and are filtered by the explanation, not by danger)
    "trade_quality",
    "pawn_structure_change",
    "pin_change",
    "rook_on_seventh",
    "doubled_rooks",
    "long_diagonal_bishop",
    "blocked_own_bishop",
    "edge_retreat",
    "knight_outpost",
    "centralization",
    "rook_to_open_file",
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
    reply = None
    if line is not None and line.moves:
        reply = line.moves[0]
    return [
        *material.detect(board, line, before=before, played=played),
        *tactics.detect(board),
        *king.detect(board),
        *pawns.detect(board),
        # S3 structure facts: the played move's own structural effects
        # (trade quality, pawn-structure change, pin change, rook/bishop
        # placement).  The reply is the engine's ALREADY-COMPUTED best
        # line head -- no new engine calls.  TEACHER_NO_STRUCTURE=1 turns
        # them off (A/B measurement of the coverage benchmark; also an
        # operational kill-switch).
        *(structure.detect(board, played, reply)
          if played and os.environ.get("TEACHER_NO_STRUCTURE") != "1"
          else []),
    ]


def sort_facts(facts: list[Fact]) -> list[Fact]:
    """Most instructive facts first, for explanations that quote 1-2 facts."""
    return sorted(facts, key=lambda f: FACT_ORDER.get(f.kind, 99))


def facts_of_kind(facts: list[Fact], kind: str) -> list[Fact]:
    return [f for f in facts if f.kind == kind]
