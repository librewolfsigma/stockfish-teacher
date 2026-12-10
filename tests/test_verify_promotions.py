"""S37: the P6.1 claim verifier must replay PROMOTION moves exactly.

The 2026-12-10 full verifier run (38 games, SF19) found 4 unverifiable
facts, all promotion-shaped (gxf8=B+ / Rhxg8 trade_quality, h8=Q
pin_change, bxa1=B trade_quality): the trade_quality and pin_change
branches re-derive the played move from the fact's squares WITHOUT a
promotion field, and a pawn move to the last rank is illegal without
one -- so the branch reports "bad" before it ever checks the fact's
content.  (pawn_structure_change carries a retry; these branches were
written before promotions surfaced.)

The exact recovery: the piece that LANDED on the to-square (the
after-board's piece there) is the promotion piece -- unlike pawn-
structure counting, any other choice reaches a DIFFERENT board, so
"every promotion piece is equally legal" is not honest here.

Pinned with hand-built positions through the REAL detector + the REAL
verifier: each test emits the fact with teacher.features and asserts
vc.verify(...) == "ok" (the pre-fix code fails these with "bad").
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import chess

from teacher.features.structure import pin_change, trade_quality


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "verify_claims", str(Path(__file__).resolve().parent.parent
                              / "scripts" / "verify_claims.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


vc = _load_verifier()


def test_promotion_capture_trade_quality_verifies() -> None:
    # white pawn g7 captures the rook on f8 and promotes; the black king
    # recaptures on f8 (the reply's first move is a capture back on the
    # same square -- the detector's exact trade shape)
    pre = chess.Board("5rk1/5pP1/8/8/8/8/8/6K1 w - - 0 1")
    played = chess.Move.from_uci("g7f8")  # promotion piece chosen below
    move = chess.Move(played.from_square, played.to_square,
                      promotion=chess.BISHOP)
    assert move in pre.legal_moves
    after = pre.copy(stack=False)
    after.push(move)
    reply = chess.Move.from_uci("g8f8")
    fact = trade_quality(after, move, reply)
    assert fact is not None
    assert fact.data["attacker"] == "pawn"
    assert fact.data["victim"] == "rook"
    assert vc.verify(fact, after, pre) == "ok"


def test_quiet_promotion_pin_change_verifies() -> None:
    # white promotes h8=Q; the new queen pins the black bishop on g7
    # against the black king on e5 along the h8-e5 diagonal
    # (pin_change case (b)) -- a BLACK pawn promotes DOWNWARD, so the
    # mover must be white for an h8 landing
    pre = chess.Board("8/6pP/8/4k3/8/8/8/4K3 w - - 0 1")
    from_sq, to_sq = chess.H7, chess.H8
    move = chess.Move(from_sq, to_sq, promotion=chess.QUEEN)
    assert move in pre.legal_moves
    after = pre.copy(stack=False)
    after.push(move)
    assert after.is_pinned(chess.BLACK, chess.G7)
    fact = pin_change(after, move)
    assert fact is not None
    assert fact.data["newly_pinned"] == ["g7"]
    assert vc.verify(fact, after, pre) == "ok"


def test_wrong_promotion_piece_is_still_rejected() -> None:
    # the recovery must not paper over a genuinely wrong fact: a fact
    # whose squares do not replay (no legal move between them, with any
    # promotion piece) stays "bad"
    pre = chess.Board("5rk1/5pP1/8/8/8/8/8/6K1 w - - 0 1")
    after = pre.copy(stack=False)
    from teacher.types import Fact
    fact = Fact(
        kind="trade_quality", side=chess.WHITE,
        squares=[chess.G7, chess.E8, chess.G8],  # E8: no piece was there
        pieces=["P"],
        data={"attacker": "pawn", "victim": "rook", "equal": False,
              "mover_pair_lost": False, "opp_pair_lost": False,
              "reply_san": "Kxf8"})
    assert vc.verify(fact, after, pre) == "bad"


def test_reply_promotion_capture_trade_verifies() -> None:
    # the REPLY can be a promotion capture: black ...Rhxg8 (the h8 rook
    # takes the white rook on g8) and white's best answer is hxg8=Q.
    # The fact's squares are [h8, g8, h7]; replaying the reply WITHOUT
    # its promotion piece is illegal and reported "bad" -- the S37 fix
    # recovered the PLAYED move's promotion; S40 adds the REPLY's, from
    # the fact's own reply_san ("hxg8=Q"), never a guessed piece.
    pre = chess.Board("b4rRr/2p1k2P/7q/1P2p3/p4PQ1/7N/nP1P4/1RB2K2 b - - 0 37")
    played = chess.Move.from_uci("h8g8")
    assert played in pre.legal_moves and pre.is_capture(played)
    after = pre.copy(stack=False)
    after.push(played)
    reply = chess.Move(chess.H7, chess.G8, promotion=chess.QUEEN)
    fact = trade_quality(after, played, reply)
    assert fact is not None
    assert fact.data["reply_san"] == "hxg8=Q"
    assert fact.squares == [chess.H8, chess.G8, chess.H7]
    assert vc.verify(fact, after, pre) == "ok"
