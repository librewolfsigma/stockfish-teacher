"""Owner-specified regression cases for positional_reasons (Phase 1).

The expected fact sets below were fixed by the task owner BEFORE the
detector code existed.  A failing case means the detector is wrong, not
the expectation; expectations are never edited to make a test pass.

Owner-approved exception (external verdict, remediation items 1-2,
accepted by the owner 2026-12-07): mobility_gain's metric changed from
attacked-squares to LEGAL destination squares, and the outpost detector
now models the enemy pawn's file-advance path.  The owner-case numbers in
E/I are identical under both metrics (verified by
scripts/calc_mobility_legal.py, printed output in PROGRESS.md); the only
expectation edits are the provenance field ``metric: legal`` added to the
mobility data dicts and the evidence field ``blocked_by`` added to the
outpost data dict (case D: same square, no blockers -- numbers unchanged).
Cases L and O1/O2 are NEW post-verdict cases: L pins the legal-mobility
semantics (it fires under legal mobility and must NOT fire under the old
attacked-squares metric), O1 pins the blocked-pawn acceptance, O2 the
clear-path rejection.

Black coverage: one mirrored position per detector.  The mirrored
expectations are derived mechanically from the owner's case (ranks flip,
colours swap; files, counts and distances are rank-symmetric) rather than
hand-retyped.
"""
from __future__ import annotations

import chess
import pytest

from teacher.features.positional import positional_reasons

# (fen, uci, expected {kind: data}) -- the owner's ten fixed cases.
CASES = {
    "A": ("r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
          "f1b5",
          {"development": {"piece": "bishop", "from_square": "f1",
                           "to_square": "b5"}}),
    "B": ("r1bqk1nr/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
          "e1g1",
          {"castling": {"side": "kingside", "shield_pawns": 3}}),
    "C": ("r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2P2N2/PP1P1PPP/RNBQK2R w KQkq - 1 5",
          "d2d4",
          {"pawn_lever": {"target_squares": ["e5"]}}),
    "D": ("4k3/pp3ppp/8/8/4P3/2N5/PPP2PPP/4K3 w - - 0 1",
          "c3d5",
          {"outpost": {"square": "d5", "blocked_by": []}}),
    "E": ("4k3/pp3ppp/8/8/8/8/PP3PPP/R3K3 w - - 0 1",
          "a1d1",
          {"rook_open_file": {"file": "d", "state": "open"},
           "mobility_gain": {"piece": "rook", "before": 3, "after": 10,
                             "metric": "legal"}}),
    "G": ("8/5k2/8/3P4/8/8/4K3/8 w - - 0 1",
          "d5d6",
          {"passed_pawn_push": {"square": "d6", "was_passed": True}}),
    "H": ("8/5pk1/6p1/8/8/6P1/5PK1/8 w - - 0 1",
          "g2f3",
          {"king_activity": {"before": 2, "after": 1, "from_square": "g2"}}),
    "I": ("4k3/pp3ppp/8/8/8/N7/PPP2PPP/4K3 w - - 0 1",
          "a3c4",
          {"mobility_gain": {"piece": "knight", "before": 3, "after": 7,
                             "metric": "legal"}}),
    # Post-verdict case L (Fix-1, legal mobility): Ra4 blocks the e-file
    # check, then stands pinned.  In check: 1 legal move (the block); after:
    # 6 legal moves along the pin line.  The old attacked-squares metric
    # gives 14 -> 13 (gain 1 < MOBILITY_GAIN_MIN) and must NOT fire.
    "L": ("3kr3/8/8/8/R7/8/8/4K3 w - - 0 1",
          "a4e4",
          {"rook_open_file": {"file": "e", "state": "open"},
           "mobility_gain": {"piece": "rook", "before": 1, "after": 6,
                             "metric": "legal"}}),
    # Post-verdict cases O1/O2 (Fix-2, verdict item 2: outpost reachability).
    # The detector now models the enemy pawn's file-advance path: a pawn on
    # an adjacent file beyond the attack rank only rejects the outpost if
    # its path is clear; pawn CAPTURES are not modeled (documented
    # limitation, docs/KNOWN_LIMITS.md), and the wording states the
    # detector's criteria instead of "no enemy pawn can EVER attack".
    # O1: black pawn d7 wants to reach d6 to attack e5, but d6 is occupied
    #     (by a black knight, which does not itself attack e5) -> ACCEPT.
    # O2: same position without the blocker -> the pawn can advance -> the
    #     outpost is rejected.
    "O1": ("4k3/3p4/3n4/8/3P2N1/8/8/4K3 w - - 0 1",
           "g4e5",
           {"outpost": {"square": "e5", "blocked_by": ["d6"]}}),
    "O2": ("4k3/3p4/8/8/3P2N1/8/8/4K3 w - - 0 1",
           "g4e5", {}),
    "N1": ("4k3/pp3ppp/4p3/8/4P3/2N5/PPP2PPP/4K3 w - - 0 1",
           "c3d5", {}),
    "N2": ("4k3/pp3ppp/8/8/8/8/PP1P1PPP/R3K3 w - - 0 1",
           "a1d1", {}),
    "P": ("7k/P7/8/8/8/8/8/K7 w - - 0 1",
          "a7a8q",
          {"promotion": {"square": "a8", "piece": "queen"}}),
}

# one owner case per detector, for the black mirror tests (L pins the
# legal-mobility semantics from the Black side too)
MIRRORED_CASES = ["A", "B", "C", "D", "E", "G", "H", "I", "L", "O1"]
_SQUARE_KEYS = {"from_square", "to_square", "square"}


def _facts_as_dict(board: chess.Board, uci: str) -> dict:
    facts = positional_reasons(board, chess.Move.from_uci(uci))
    return {f.kind: f.data for f in facts}


def _mirror_square(name: str) -> str:
    return chess.square_name(chess.square_mirror(chess.parse_square(name)))


def _mirror_data(data: dict) -> dict:
    """Mirror square-name slots (ranks flip, files and counts stay)."""
    out = {}
    for key, value in data.items():
        if key in _SQUARE_KEYS:
            out[key] = _mirror_square(value)
        elif isinstance(value, list):
            out[key] = [_mirror_square(v) for v in value]
        else:
            out[key] = value
    return out


@pytest.mark.parametrize("case_id", sorted(CASES))
def test_owner_case(case_id: str) -> None:
    fen, uci, expected = CASES[case_id]
    got = _facts_as_dict(chess.Board(fen), uci)
    assert got == expected, f"case {case_id}: got {got}"


def _mirror_move(move: chess.Move) -> chess.Move:
    """python-chess has square_mirror for squares but no Move.mirror()."""
    return chess.Move(chess.square_mirror(move.from_square),
                      chess.square_mirror(move.to_square),
                      promotion=move.promotion)


@pytest.mark.parametrize("case_id", MIRRORED_CASES)
def test_black_mirror(case_id: str) -> None:
    fen, uci, expected = CASES[case_id]
    board = chess.Board(fen).mirror()
    move = _mirror_move(chess.Move.from_uci(uci))
    assert board.turn == chess.BLACK
    assert move in board.legal_moves
    facts = positional_reasons(board, move)
    got = {f.kind: f.data for f in facts}
    assert got == {kind: _mirror_data(data) for kind, data in expected.items()}, \
        f"mirrored case {case_id}: got {got}"


def test_board_not_mutated() -> None:
    """positional_reasons is a pure function: the board passed in must be
    exactly the same board afterwards (fen covers piece placement, turn,
    castling rights and en-passant state)."""
    for fen, uci, _ in CASES.values():
        board = chess.Board(fen)
        snapshot = board.fen()
        positional_reasons(board, chess.Move.from_uci(uci))
        assert board.fen() == snapshot, f"board mutated for move {uci}"


# --- explicit kind-name coverage (S1.3 registry: pawn_lever_one/many) -------

def test_pawn_lever_one_kind_white() -> None:
    board = chess.Board("r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2P2N2/"
                        "PP1P1PPP/RNBQK2R w KQkq - 1 5")
    move = board.parse_san("d4")
    facts = positional_reasons(board, move)
    levers = [f for f in facts if f.kind == "pawn_lever"]
    assert levers, [f.kind for f in facts]
    lever = levers[0]
    assert lever.side == chess.WHITE and lever.data["target_squares"] == ["e5"]
    # one target -> the pawn_lever_one wording tier (template split)
    from teacher.templates import POSITIONAL_TEMPLATES
    assert "pawn_lever_one" in POSITIONAL_TEMPLATES
    assert "pawn_lever_many" in POSITIONAL_TEMPLATES


def test_pawn_lever_black_mirror() -> None:
    # black pawn c7-c5 attacks BOTH white pawns b4 and d4: pawn_lever_many
    # must be attributed to Black (the mover), not to White
    pre = chess.Board("k7/2p5/8/8/1P1P4/8/8/K7 b - - 0 1")
    move = pre.parse_san("c5")
    facts = positional_reasons(pre, move)
    levers = [f for f in facts if f.kind == "pawn_lever"
              and f.side == chess.BLACK]
    assert levers, [f.kind for f in facts]
    lever = levers[0]
    # two targets -> the pawn_lever_many wording tier
    assert sorted(lever.data["target_squares"]) == ["b4", "d4"]
    assert len(lever.data["target_squares"]) >= 2


def test_passed_pawn_push_created_kind() -> None:
    # before d5xe6: the enemy e6 pawn made d5 not-passed; after the capture
    # the pawn on e6 is passed -> passed_pawn_push_created (not _push)
    pre = chess.Board("4k3/8/4p3/3P4/8/8/8/4K3 w - - 0 1")
    move = pre.parse_san("dxe6")
    facts = positional_reasons(pre, move)
    pushed = [f for f in facts if f.kind == "passed_pawn_push"]
    assert pushed, [f.kind for f in facts]
    assert pushed[0].side == chess.WHITE
    assert pushed[0].data["square"] == "e6"
    # the pass was CREATED by this move (it was blocked before)
    assert pushed[0].data["was_passed"] is False
    from teacher.templates import POSITIONAL_TEMPLATES
    assert "passed_pawn_push_created" in POSITIONAL_TEMPLATES
