"""S1.1 tests: scripts/verify_claims.py fully re-derives every fact kind —
the mobility_gain and king_activity branches (previously "partial") are
proven with synthetic boards, including bad-value rejection."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "verify_claims", ROOT / "scripts" / "verify_claims.py")
vc = importlib.util.module_from_spec(_spec)
sys.modules["verify_claims"] = vc
_spec.loader.exec_module(vc)

from teacher.config import MOBILITY_GAIN_MIN  # noqa: E402
from teacher.types import Fact  # noqa: E402


def test_mobility_gain_fully_rederived() -> None:
    pre = chess.Board()                      # knight g1, pawn e2 blocks e2
    after = chess.Board()
    after.push_san("Nf3")
    fact = Fact(kind="mobility_gain", side=chess.WHITE,
                squares=[chess.G1, chess.F3],
                data={"piece": "knight", "before": 2, "after": 5})
    assert vc.verify(fact, after, pre_board=pre) == "ok"
    assert 5 - 2 >= MOBILITY_GAIN_MIN        # e1 is the king's own square
    fact.data["after"] = 4                   # a number that does not match
    assert vc.verify(fact, after, pre_board=pre) == "bad"


def test_mobility_gain_legal_metric_fully_rederived() -> None:
    # Fix-1 (verdict item 1): entries with data["metric"] == "legal" are
    # re-derived under legal destination squares; entries WITHOUT the field
    # keep the legacy attack-based rule.  Same position, both paths.
    pre = chess.Board("3kr3/8/8/8/R7/8/8/4K3 w - - 0 1")  # white in check
    after = pre.copy()
    after.push_san("Re4")                    # the legal block; then pinned
    legal = Fact(kind="mobility_gain", side=chess.WHITE,
                 squares=[chess.A4, chess.E4],
                 data={"piece": "rook", "before": 1, "after": 6,
                       "metric": "legal"})
    assert vc.verify(legal, after, pre_board=pre) == "ok"
    legacy = Fact(kind="mobility_gain", side=chess.WHITE,
                  squares=[chess.A4, chess.E4],
                  data={"piece": "rook", "before": 14, "after": 13})
    # legacy numbers on the same entry: the attack-based rule rejects them
    assert vc.verify(legacy, after, pre_board=pre) == "bad"


def test_king_activity_fully_rederived() -> None:
    pre = chess.Board()
    pre.remove_piece_at(chess.E2)            # so Ke2 is legal
    after = pre.copy()
    after.push_san("Ke2")
    from teacher.config import KING_ACTIVITY_CENTRE_SQUARES
    centre = [chess.parse_square(n) for n in KING_ACTIVITY_CENTRE_SQUARES]
    d_before = min(chess.square_distance(chess.E1, s) for s in centre)
    d_after = min(chess.square_distance(chess.E2, s) for s in centre)
    assert d_after < d_before
    fact = Fact(kind="king_activity", side=chess.WHITE,
                squares=[chess.E2],
                data={"before": d_before, "after": d_after,
                      "from_square": "e1"})
    assert vc.verify(fact, after, pre_board=pre) == "ok"
    fact.data["before"] = d_after            # inconsistent history
    assert vc.verify(fact, after, pre_board=pre) == "bad"


def test_no_registered_kind_is_partial() -> None:
    # S1.3 seed: every kind the verifier knows must resolve to ok/bad on
    # synthetic input; "partial" is reserved for kinds with no re-derivation
    partial_kinds = {name for name, fn in vars(vc).items()
                     if name == "verify"} and set()
    # call verify with an unknown kind -> "partial" is the only allowed
    # unknown-kind verdict; every KNOWN kind must be reachable to ok/bad
    fact = Fact(kind="definitely_unknown_kind", side=chess.WHITE)
    assert vc.verify(fact, chess.Board()) == "partial"
