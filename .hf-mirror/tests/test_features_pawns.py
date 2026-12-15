"""Pawn-structure detector tests (positive + negative hand-built positions)."""
from __future__ import annotations

import chess

from positions import build
from teacher.features import collect_facts, facts_of_kind


def analyse(pieces: dict):
    board = build(pieces)
    return board, collect_facts(board)


# --- passed pawns --------------------------------------------------------
def test_passed_pawn_e4() -> None:
    # 6k1/pp6/8/8/4P3/8/8/4K3 w - - 0 1  -- no enemy pawn on d/e/f ahead of e4
    board, facts = analyse({"e1": "K", "e4": "P", "g8": "k", "a7": "p", "b7": "p"})
    passed = [f for f in facts_of_kind(facts, "passed_pawn") if f.side is True]
    assert any(f.data["square"] == "e4" for f in passed)


def test_passed_negative_blocked_same_file() -> None:
    # 6k1/8/8/4p3/4P3/8/8/4K3 w - - 0 1  -- e5 pawn stops e4
    board, facts = analyse({"e1": "K", "e4": "P", "g8": "k", "e5": "p"})
    white_passed = [f for f in facts_of_kind(facts, "passed_pawn") if f.side is True]
    assert white_passed == []


def test_passed_negative_enemy_on_adjacent_file() -> None:
    # 6k1/8/8/3p4/4P3/8/8/4K3 w - - 0 1  -- d5 pawn guards the path
    board, facts = analyse({"e1": "K", "e4": "P", "g8": "k", "d5": "p"})
    white_passed = [f for f in facts_of_kind(facts, "passed_pawn") if f.side is True]
    assert white_passed == []


# --- isolated pawns ------------------------------------------------------
def test_isolated_pawn_e4() -> None:
    # 6k1/8/8/8/4P3/8/P7/4K3 w - - 0 1  -- no friendly pawn on d or f files
    board, facts = analyse({"e1": "K", "e4": "P", "a2": "P", "g8": "k"})
    isolated = [f for f in facts_of_kind(facts, "isolated_pawn") if f.side is True]
    assert any(f.data["square"] == "e4" for f in isolated)


def test_isolated_negative_supported_by_d3() -> None:
    # 6k1/8/8/8/4P3/3P4/8/4K3 w - - 0 1  -- d3 pawn sits on the adjacent file
    board, facts = analyse({"e1": "K", "e4": "P", "d3": "P", "g8": "k"})
    assert facts_of_kind(facts, "isolated_pawn") == []


# --- doubled pawns -------------------------------------------------------
def test_doubled_pawns_on_e_file() -> None:
    # 6k1/8/8/8/4P3/8/4P3/4K3 w - - 0 1  -- e2 and e4 share a file
    board, facts = analyse({"e1": "K", "e2": "P", "e4": "P", "g8": "k"})
    doubled = facts_of_kind(facts, "doubled_pawns")
    assert len(doubled) == 1 and doubled[0].side is True
    assert doubled[0].data["file"] == "e" and doubled[0].data["count"] == 2


def test_doubled_negative_single_pawn() -> None:
    # 6k1/8/8/8/4P3/8/8/4K3 w - - 0 1  -- one pawn per file
    board, facts = analyse({"e1": "K", "e4": "P", "g8": "k"})
    assert facts_of_kind(facts, "doubled_pawns") == []


# --- Black mirrors (S1.3: every pawn fact kind must be checked for Black) ---

def test_passed_pawn_black_mirror() -> None:
    board, facts = analyse({"e8": "k", "e5": "p", "a2": "P", "b2": "P",
                            "e1": "K"})
    black = [f for f in facts_of_kind(facts, "passed_pawn")
             if f.side == chess.BLACK]
    assert any(f.data["square"] == "e5" for f in black)


def test_isolated_pawn_black_mirror() -> None:
    board, facts = analyse({"e8": "k", "d5": "p", "a2": "P", "e1": "K"})
    black = [f for f in facts_of_kind(facts, "isolated_pawn")
             if f.side == chess.BLACK]
    assert any(f.data["square"] == "d5" for f in black)


def test_doubled_pawns_black_mirror() -> None:
    board, facts = analyse({"e8": "k", "d6": "p", "d5": "p", "a2": "P",
                            "e1": "K"})
    black = [f for f in facts_of_kind(facts, "doubled_pawns")
             if f.side == chess.BLACK]
    assert any(f.data.get("file") == "d" or f.squares for f in black)
