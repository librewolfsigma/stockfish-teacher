"""P3.2: adversarial positions (pinned attacker, pinned blocker, pinned
defender, king-as-target, in-check side to move, en passant, promotion)
run through EVERY tactical detector against its independent checker.

The primary assertion everywhere is detector/checker EXACT agreement for
BOTH colors; secondary assertions pin the chess semantics where they are
unambiguous (a pinned attacker threatens nothing; a promotion can mate).
"""
from __future__ import annotations

import chess

from test_tactics_crosscheck import (
    checker_discovered,
    checker_fork,
    checker_hanging,
    checker_pins,
    checker_skewers,
)
from test_tactics_crosscheck2 import (
    checker_back_rank,
    checker_mate_in_1,
    checker_mate_threat,
    checker_trapped,
)
from teacher.features.king import detect_back_rank
from teacher.features.lines import detect_discovered, detect_pins, detect_skewers
from teacher.features.tactics import (
    detect_fork,
    detect_hanging,
    detect_mate_in_1,
    detect_mate_threat,
    detect_trapped,
)


def assert_all_detectors_agree(board: chess.Board) -> None:
    """Every detector vs its independent checker, both colors, exact sets."""
    for color in (chess.WHITE, chess.BLACK):
        pairs = (
            ("hanging", detect_hanging(board, color), checker_hanging(board, color),
             lambda f: f.squares[0]),
            ("fork", detect_fork(board, color), checker_fork(board, color),
             lambda f: f.squares[0]),
            ("pins", detect_pins(board, color), checker_pins(board, color),
             lambda f: (f.kind, f.squares[0])),
            ("skewer", detect_skewers(board, color), checker_skewers(board, color),
             lambda f: f.squares[0]),
            ("discovered", detect_discovered(board, color),
             checker_discovered(board, color), lambda f: f.squares[0]),
            ("trapped", detect_trapped(board, color), checker_trapped(board, color),
             lambda f: f.squares[0]),
            ("back_rank", detect_back_rank(board, color), checker_back_rank(board, color),
             lambda f: frozenset(f.squares)),
        )
        for name, facts, expected, key_of in pairs:
            got = {key_of(f) for f in facts}
            assert got == expected, (
                f"{name}({color}) @ {board.fen()}: detector={sorted(map(str, got))} "
                f"checker={sorted(map(str, expected))}")
    # side-to-move detectors
    got = {f.data["uci"] for f in detect_mate_in_1(board)}
    assert got == checker_mate_in_1(board), (
        f"mate_in_1 @ {board.fen()}: detector={sorted(got)} "
        f"checker={sorted(checker_mate_in_1(board))}")
    threat = {f.data["uci"] for f in detect_mate_threat(board)}
    assert threat == checker_mate_threat(board), (
        f"mate_threat @ {board.fen()}: detector={sorted(threat)} "
        f"checker={sorted(checker_mate_threat(board))}")


def test_pinned_attacker_threatens_nothing() -> None:
    # White Re4 is pinned by Re8 against Ke1: it attacks the black queen
    # on c4 along the rank but may never legally capture her
    board = chess.Board("4r3/k7/8/8/2q1R3/8/8/4K3 w - - 0 1")
    assert_all_detectors_agree(board)
    assert chess.E4 in {f.squares[0] for f in detect_pins(board, chess.WHITE)}
    hanging = {f.squares[0] for f in detect_hanging(board, chess.BLACK)}
    assert chess.C4 not in hanging, (
        "a queen attacked only by a pinned rook must not be reported hanging")


def test_pinned_defender_cannot_recapture() -> None:
    # Nc6 defends Qe5 but is pinned by Bd7 against the White king on a4:
    # after dxe5 the knight may NOT legally capture on e5 (off the pin ray)
    board = chess.Board("4k3/3b4/2Np4/4Q3/K7/8/8/8 b - - 0 1")
    assert_all_detectors_agree(board)
    assert chess.C6 in {f.squares[0] for f in detect_pins(board, chess.WHITE)}
    assert chess.E5 in {f.squares[0] for f in detect_hanging(board, chess.WHITE)}, (
        "the queen defended only by a pinned knight is hanging")


def test_pinned_blocker_never_skewers() -> None:
    # the g6 White pawn stands between the black Qg8 and the white king g1;
    # the pawn is itself pinned on the g-file and can never legally move
    board = chess.Board("k5q1/8/6p1/8/8/8/8/6K1 w - - 0 1")
    assert_all_detectors_agree(board)
    skewered = {f.squares[0] for f in detect_skewers(board, chess.WHITE)}
    assert chess.G6 not in skewered


def test_king_is_a_fork_target_only_when_reachable() -> None:
    # Nf6 attacks the d7 queen AND (on a king-removed probe) the g8 king
    board = chess.Board("6k1/3q4/5N2/8/8/8/8/K7 w - - 0 1")
    assert_all_detectors_agree(board)
    assert chess.F6 in {f.squares[0] for f in detect_fork(board, chess.WHITE)}
    # negative: a knight "attacking" only an unreachable king is no fork
    board2 = chess.Board("4k3/8/8/8/8/8/2N5/K7 w - - 0 1")
    assert_all_detectors_agree(board2)
    assert not detect_fork(board2, chess.WHITE)


def test_in_check_side_to_move_has_no_pass_threat() -> None:
    # Kd1 is in check from the d8 rook: mate_threat must report nothing (a
    # pass is illegal in check) and every other detector must still agree
    board = chess.Board("3r4/8/8/8/8/8/8/3K4 w - - 0 1")
    assert board.is_check()
    assert_all_detectors_agree(board)
    assert detect_mate_threat(board) == []


def test_en_passant_positions_agree() -> None:
    # a just-played double push leaves an en-passant square: the trapped
    # detector clears it for turn-shifted probes, the mate/hanging
    # detectors must not care -- everything must agree
    board = chess.Board(
        "rnbqkbnr/ppp1pppp/8/8/3pP3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 2")
    assert board.ep_square == chess.E3
    assert_all_detectors_agree(board)


def test_promotion_mates_and_non_mates() -> None:
    # g8=Q# is the only mate: the queen covers h8 and h7, Kf7 guards g8
    board = chess.Board("7k/5KP1/8/8/8/8/8/8 w - - 0 1")
    assert_all_detectors_agree(board)
    mates = {f.data["uci"] for f in detect_mate_in_1(board)}
    assert mates == {"g7g8q", "g7g8r"} or mates == {"g7g8q"}, mates
    assert mates, "a promotion mate must be found"
    # a bare promotion with the king able to step away is NOT a mate
    board2 = chess.Board("7k/2P5/8/8/8/8/8/K7 w - - 0 1")
    assert_all_detectors_agree(board2)
    assert {f.data["uci"] for f in detect_mate_in_1(board2)} == set()
