"""Material detector tests (positive + negative on hand-built positions).

Positions are built square by square via tests/positions.py; the FEN in each
comment was printed by that script and can be checked by hand.
"""
from __future__ import annotations

import chess

from positions import build
from teacher.features import collect_facts, facts_of_kind
from teacher.features.material import balance
from teacher.types import LineEval, replay


def analyse(pieces: dict, line: LineEval | None = None):
    board = build(pieces)
    return board, collect_facts(board, line)


def test_balance_counts_standard_values() -> None:
    # rnb1k3/8/8/8/8/8/8/R2QK3 w - - 0 1
    board, facts = analyse({"e1": "K", "d1": "Q", "a1": "R", "e8": "k", "a8": "r", "b8": "n", "c8": "b"})
    assert balance(board, chess.WHITE) == 900 + 500
    assert balance(board, chess.BLACK) == 500 + 300 + 320
    fact = facts_of_kind(facts, "material_balance")[0]
    assert fact.data["white_minus_black"] == 280


def test_equal_trade_is_never_win_or_lose_zero() -> None:
    # k7/2n5/4n3/8/3N4/8/8/K7 w - - 0 1 -- Nxe6 Nxe6: one whole EQUAL trade
    board, facts = analyse(
        {"a1": "K", "a8": "k", "d4": "N", "e6": "n", "c7": "n"},
        LineEval(moves=[chess.Move.from_uci("d4e6"),
                        chess.Move.from_uci("c7e6")],
                 cp=None, mate=None, depth=10),
    )
    changes = facts_of_kind(facts, "material_change")
    assert len(changes) == 1
    fact = changes[0]
    assert fact.data["delta_white_minus_black"] == 0
    assert fact.data["equal"] is True
    from teacher.templates import render_fact
    for reader in (chess.WHITE, chess.BLACK):
        text = render_fact(fact, reader)
        assert "equal trade" in text
        assert "0 points" not in text
        assert "win" not in text and "lose" not in text


def test_material_change_wins_a_knight() -> None:
    # 4k3/8/8/3n4/8/8/8/3QK3 w - - 0 1  -- queen takes the undefended knight on d5
    # (knight deliberately on d5: on e5 the capture would be CHECK, not quiet)
    board, facts = analyse(
        {"e1": "K", "d1": "Q", "e8": "k", "d5": "n"},
        LineEval(moves=[chess.Move.from_uci("d1d5")], cp=None, mate=None, depth=10),
    )
    changes = facts_of_kind(facts, "material_change")
    assert len(changes) == 1
    fact = changes[0]
    assert fact.side == chess.WHITE
    assert fact.data["delta_white_minus_black"] == 300
    assert fact.pieces == ["n"] and fact.data["quiet"] is True
    # evidence replay proves the claim: after the line White is +900 total
    end = replay(board.fen(), fact.evidence)
    assert balance(end, chess.WHITE) - balance(end, chess.BLACK) == 900


def test_change_stops_at_quiet_position_not_mid_capture() -> None:
    # 4k3/8/3p4/3n4/8/8/8/3QK3 w - - 0 1  -- Qxd5 dxd5 is one whole trade:
    # White loses the queen (900) for the knight (300); Black keeps the pawn.
    board, facts = analyse(
        {"e1": "K", "d1": "Q", "e8": "k", "d5": "n", "d6": "p"},
        LineEval(moves=[chess.Move.from_uci("d1d5"), chess.Move.from_uci("d6d5")], cp=None, mate=None, depth=10),
    )
    fact = facts_of_kind(facts, "material_change")[0]
    assert fact.data["plies"] == 2  # counted after the recapture, not after Qxd5
    assert fact.data["delta_white_minus_black"] == -600
    assert fact.pieces == ["n", "Q"] and fact.data["quiet"] is True
    assert fact.side == chess.BLACK  # Black is the one who wins material


def test_quiet_line_reports_no_change() -> None:
    # 4k3/8/8/3n4/8/8/8/3QK3 w - - 0 1  -- line is a quiet queen move
    board, facts = analyse(
        {"e1": "K", "d1": "Q", "e8": "k", "d5": "n"},
        LineEval(moves=[chess.Move.from_uci("d1d3")], cp=None, mate=None, depth=10),
    )
    assert facts_of_kind(facts, "material_change") == []
    assert facts_of_kind(facts, "material_balance")


def test_no_line_means_no_change_fact() -> None:
    board, facts = analyse({"e1": "K", "e4": "P", "g8": "k"})
    assert facts_of_kind(facts, "material_change") == []


def test_material_delta_counts_the_played_move() -> None:
    # 3.Qxf7+ Kxf7: the played move itself wins the f7 pawn and the reply
    # takes the queen — net for White is -800 (lose 8), never -900.
    before = chess.Board()
    for san in ("e4", "e5", "Qh5", "Nc6"):
        before.push_san(san)
    played = before.parse_san("Qxf7")
    after = before.copy(stack=False)
    after.push(played)
    walked = after.copy(stack=False)  # parse each reply on its own position
    kxf7 = walked.parse_san("Kxf7")
    walked.push(kxf7)
    nf3 = walked.parse_san("Nf3")
    line = LineEval(moves=[kxf7, nf3], cp=None, mate=None, depth=10)
    facts = collect_facts(after, line, before=before, played=played)
    fact = facts_of_kind(facts, "material_change")[0]
    assert fact.data["delta_white_minus_black"] == -800
    assert fact.data["captured"] == ["p", "Q"]
    assert fact.side == chess.BLACK
    # without before/played the old baseline (after the played move) loses
    # the +100 the capture already won: that is the bug this test pins.
    legacy = collect_facts(after, line)
    assert facts_of_kind(legacy, "material_change")[0].data["delta_white_minus_black"] == -900
