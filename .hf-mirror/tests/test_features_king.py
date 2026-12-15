"""King-safety detector tests (positive + negative hand-built positions)."""
from __future__ import annotations

import chess

from positions import build
from teacher.features import collect_facts, facts_of_kind


def analyse(pieces: dict):
    board = build(pieces)
    return board, collect_facts(board)


# --- back-rank weakness --------------------------------------------------
def test_back_rank_weakness_no_luft() -> None:
    # 4k3/8/8/8/8/8/5PPP/....rRKN w - - 0 1 -- f2/g2/h2 are own pawns and
    # Rf1 + Nh1 seal f1/h1: the king has NO legal move at all, while Re1
    # eyes the back rank (Rf1 blocks the check on g1)
    board, facts = analyse({"g1": "K", "f2": "P", "g2": "P", "h2": "P", "f1": "R",
                            "h1": "N", "e1": "r", "e8": "k"})
    weak = facts_of_kind(facts, "back_rank_weakness")
    assert len(weak) == 1 and weak[0].side == chess.WHITE
    assert weak[0].data["enemy_heavy"] == ["e1"]


def test_back_rank_negative_king_has_safe_king_move() -> None:
    # 6k1/8/8/8/8/8/5PPP/r4RK1 w - - 0 1 -- f2/g2/h2 are all blocked, but
    # Kh1 is LEGAL and SAFE (Ra1's rank sight is blocked by Rf1): the
    # detector must NOT claim "no escape squares"
    board, facts = analyse({"g1": "K", "f2": "P", "g2": "P", "h2": "P", "f1": "R",
                            "g8": "k", "a1": "r"})
    assert facts_of_kind(facts, "back_rank_weakness") == []


def test_back_rank_negative_escape_exists() -> None:
    # 6k1/8/8/8/8/7P/5PP1/r4RK1 w - - 0 1  -- h2 is free for the king
    board, facts = analyse({"g1": "K", "f2": "P", "g2": "P", "h3": "P", "f1": "R",
                            "g8": "k", "a1": "r"})
    assert facts_of_kind(facts, "back_rank_weakness") == []


def test_back_rank_negative_no_enemy_heavy() -> None:
    # 1n4k1/8/8/8/8/8/5PPP/6K1 w - - 0 1  -- no rook/queen on the back rank
    board, facts = analyse({"g1": "K", "f2": "P", "g2": "P", "h2": "P", "g8": "k", "b8": "n"})
    assert facts_of_kind(facts, "back_rank_weakness") == []


# --- pawn shield ---------------------------------------------------------
def test_missing_shield_g2() -> None:
    # 4r1k1/5ppp/8/8/8/8/5P1P/6K1 w - - 0 1  -- white g2 empty; black shield intact
    board, facts = analyse({"g1": "K", "f2": "P", "h2": "P", "g8": "k", "e8": "r",
                            "f7": "p", "g7": "p", "h7": "p"})
    missing = facts_of_kind(facts, "missing_pawn_shield")
    assert len(missing) == 1 and missing[0].side == chess.WHITE
    assert missing[0].data["missing"] == ["g2"]


def test_missing_shield_black_king() -> None:
    # 6k1/5p1p/8/8/8/8/3PPP2/R3K3 w - - 0 1  -- black g7 empty; white shield intact
    board, facts = analyse({"a1": "R", "e1": "K", "d2": "P", "e2": "P", "f2": "P",
                            "g8": "k", "f7": "p", "h7": "p"})
    missing = facts_of_kind(facts, "missing_pawn_shield")
    assert len(missing) == 1 and missing[0].side == chess.BLACK
    assert missing[0].data["missing"] == ["g7"]


def test_shield_negative_intact() -> None:
    # 4r1k1/5ppp/8/8/8/8/5PPP/6K1 w - - 0 1  -- both shields complete
    board, facts = analyse({"g1": "K", "f2": "P", "g2": "P", "h2": "P", "g8": "k",
                            "e8": "r", "f7": "p", "g7": "p", "h7": "p"})
    assert facts_of_kind(facts, "missing_pawn_shield") == []


def test_shield_negative_king_advanced() -> None:
    # 4r1k1/5ppp/8/8/4K3/8/8/8 w - - 0 1  -- Ke4 has no shield concept anymore
    board, facts = analyse({"e4": "K", "g8": "k", "e8": "r", "f7": "p", "g7": "p", "h7": "p"})
    assert facts_of_kind(facts, "missing_pawn_shield") == []


# --- open files near the king -------------------------------------------
def test_open_file_next_to_king() -> None:
    # 5rk1/pp6/8/8/8/8/PP6/6K1 w - - 0 1  -- f-file open with Rf8 on it
    board, facts = analyse({"g1": "K", "a2": "P", "b2": "P", "g8": "k", "f8": "r",
                            "a7": "p", "b7": "p"})
    files = facts_of_kind(facts, "open_file_near_king")
    assert len(files) == 1 and files[0].side == chess.WHITE
    assert files[0].data["file"] == "f" and files[0].data["open"] is True


def test_semi_open_file_next_to_king() -> None:
    # 6rk/6p1/8/8/8/8/7P/6K1 w - - 0 1  -- g-file: no white pawn, Pg7/Rg8 black
    board, facts = analyse({"g1": "K", "h2": "P", "g8": "r", "g7": "p", "h8": "k"})
    files = facts_of_kind(facts, "open_file_near_king")
    assert len(files) == 1
    assert files[0].data["file"] == "g" and files[0].data["open"] is False


def test_open_file_negative_shield_intact() -> None:
    # k5r1/8/8/8/8/8/5PPP/6K1 w - - 0 1  -- g2 pawn blocks the g-file
    board, facts = analyse({"g1": "K", "f2": "P", "g2": "P", "h2": "P", "a8": "k", "g8": "r"})
    assert facts_of_kind(facts, "open_file_near_king") == []


def test_open_file_negative_no_enemy_heavy() -> None:
    # 1n4k1/8/8/8/8/8/8/6K1 w - - 0 1  -- files are open but no rook/queen
    board, facts = analyse({"g1": "K", "g8": "k", "b8": "n"})
    assert facts_of_kind(facts, "open_file_near_king") == []
