"""Owner-specified regression cases for positional_reasons (Phase 1).

The expected fact sets below were fixed by the task owner BEFORE the
detector code existed.  A failing case means the detector is wrong, not
the expectation; expectations are never edited to make a test pass.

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
          {"outpost": {"square": "d5"}}),
    "E": ("4k3/pp3ppp/8/8/8/8/PP3PPP/R3K3 w - - 0 1",
          "a1d1",
          {"rook_open_file": {"file": "d", "state": "open"},
           "mobility_gain": {"piece": "rook", "before": 3, "after": 10}}),
    "G": ("8/5k2/8/3P4/8/8/4K3/8 w - - 0 1",
          "d5d6",
          {"passed_pawn_push": {"square": "d6", "was_passed": True}}),
    "H": ("8/5pk1/6p1/8/8/6P1/5PK1/8 w - - 0 1",
          "g2f3",
          {"king_activity": {"before": 2, "after": 1}}),
    "I": ("4k3/pp3ppp/8/8/8/N7/PPP2PPP/4K3 w - - 0 1",
          "a3c4",
          {"mobility_gain": {"piece": "knight", "before": 3, "after": 7}}),
    "N1": ("4k3/pp3ppp/4p3/8/4P3/2N5/PPP2PPP/4K3 w - - 0 1",
           "c3d5", {}),
    "N2": ("4k3/pp3ppp/8/8/8/8/PP1P1PPP/R3K3 w - - 0 1",
           "a1d1", {}),
    "P": ("7k/P7/8/8/8/8/8/K7 w - - 0 1",
          "a7a8q",
          {"promotion": {"square": "a8", "piece": "queen"}}),
}

# one owner case per detector, for the black mirror tests
MIRRORED_CASES = ["A", "B", "C", "D", "E", "G", "H", "I"]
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
