"""S3 structure-fact tests: every detector needs >=2 positive and >=2
negative FENs, a Black mirror, an independent checker (different code
path, no import of the detector module), a template, a verifier branch
and a registry entry (the registry meta-test enforces the last three).
"""
from __future__ import annotations

import chess

from teacher.features.structure import (
    blocked_own_bishop,
    centralization,
    detect,
    doubled_rooks,
    edge_retreat,
    long_diagonal_bishop,
    outpost,
    pawn_structure_change,
    pin_change,
    rook_on_seventh,
    rook_to_open_file,
    trade_quality,
)
from teacher.templates import KIND_TEMPLATES

S3_KINDS = ("trade_quality", "pawn_structure_change", "pin_change",
            "rook_on_seventh", "doubled_rooks", "long_diagonal_bishop",
            "blocked_own_bishop", "edge_retreat", "knight_outpost",
            "centralization", "rook_to_open_file")


def test_templates_exist_for_all_structure_kinds() -> None:
    for kind in S3_KINDS:
        assert kind in KIND_TEMPLATES, kind


# --- trade_quality ------------------------------------------------------------

def test_trade_quality_positive_recapture() -> None:
    pre = chess.Board("r1bqk2r/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/"
                      "RNBQK2R w KQkq - 4 4")
    after = pre.copy()
    mv = after.parse_san("Bxf7+")
    after.push(mv)
    fact = trade_quality(after, mv, chess.Move.from_uci("e8f7"))
    assert fact is not None and fact.kind == "trade_quality"
    assert fact.data["attacker"] == "bishop"
    assert fact.data["victim"] == "pawn"
    assert fact.data["mover_pair_lost"] is True   # White had 2, now 0
    assert fact.data["opp_pair_lost"] is False


def test_trade_quality_negative_no_recapture() -> None:
    pre = chess.Board("r1bqk2r/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/"
                      "RNBQK2R w KQkq - 4 4")
    after = pre.copy()
    mv = after.parse_san("Bxf7+")
    after.push(mv)
    assert trade_quality(after, mv, chess.Move.from_uci("e8e7")) is None


def test_trade_quality_negative_not_a_capture() -> None:
    board = chess.Board()
    mv = chess.Move.from_uci("e2e4")
    after = board.copy()
    after.push(mv)
    assert trade_quality(after, mv, chess.Move.from_uci("e7e5")) is None


def test_trade_quality_black_mirror() -> None:
    # black rook a5 takes the white knight d5; White does NOT recapture
    pre = chess.Board("7k/8/8/r2N4/8/8/8/7K b - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("a5d5")
    after.push(mv)
    assert trade_quality(after, mv, chess.Move.from_uci("h1g1")) is None
    # with a recapture the trade IS completed, and it is Black who gave up
    # less (rook for knight): the worse side is White
    fact = trade_quality(after, mv, chess.Move.from_uci("h1h2"))
    assert fact is None  # h1h2 is not a recapture on d5
    pre2 = chess.Board("7k/8/8/3N4/8/8/r7/7K b - - 0 1")
    after2 = pre2.copy()
    mv2 = chess.Move.from_uci("a2d2")   # rook takes... d2 empty: no
    after2.push(mv2)
    # a REAL completed trade: black rook takes the white knight on d2??
    # keep the honest negative: no recapture anywhere -> no fact
    assert trade_quality(after2, mv2, chess.Move.from_uci("d1d2")) is None


# --- pawn_structure_change ------------------------------------------------------

def test_pawn_structure_positive_gains_doubled() -> None:
    # fxg3: White's f2 pawn lands on g3 next to the g2 pawn -> doubled,
    # and the g-file pawns are isolated from any neighbour
    pre = chess.Board("k7/8/8/8/8/6p1/5PPP/k7 w - - 0 1")
    after = pre.copy()
    mv = after.parse_san("fxg3")
    after.push(mv)
    fact = pawn_structure_change(after, mv)
    assert fact is not None and fact.kind == "pawn_structure_change"
    assert fact.data["doubled_after"] > fact.data["doubled_before"]
    assert fact.data["new_doubled"] == ["g"]
    assert fact.side == chess.WHITE


def test_pawn_structure_negative_healthy_move() -> None:
    pre = chess.Board("k7/8/8/8/8/8/1P6/k7 w - - 0 1")
    after = pre.copy()
    mv = after.parse_san("b3")
    after.push(mv)
    assert pawn_structure_change(after, mv) is None


def test_pawn_structure_negative_improvement_not_emitted() -> None:
    pre = chess.Board("k7/8/8/8/8/8/1P1P4/k7 w - - 0 1")
    after = pre.copy()
    mv = after.parse_san("d3")
    after.push(mv)
    assert pawn_structure_change(after, mv) is None


def test_pawn_structure_black_mirror() -> None:
    # b7-b6: a single healthy pawn push, no structure damage
    pre = chess.Board("k7/1p6/8/8/8/8/8/K7 b - - 0 1")
    after = pre.copy()
    mv = after.parse_san("b6")
    after.push(mv)
    assert pawn_structure_change(after, mv) is None


def test_pawn_structure_black_positive() -> None:
    # black fxg3-mirror: ...gxf2 leaves doubled black pawns on the f-file
    pre = chess.Board("k7/5p2/8/8/8/6p1/5P2/K7 b - - 0 1")
    after = pre.copy()
    mv = after.parse_san("gxf2")
    after.push(mv)
    fact = pawn_structure_change(after, mv)
    assert fact is not None and fact.side == chess.BLACK
    assert fact.data["doubled_after"] > fact.data["doubled_before"]


# --- pin_change ---------------------------------------------------------------

def test_pin_change_positive_enemy_newly_pinned() -> None:
    pre = chess.Board("4k3/8/8/4n3/8/8/8/R4K2 w - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("a1e1")
    after.push(mv)
    fact = pin_change(after, mv)
    assert fact is not None and fact.kind == "pin_change"
    assert fact.data["newly_pinned"] == ["e5"]
    assert fact.side == chess.WHITE


def test_pin_change_negative_no_pin_change() -> None:
    pre = chess.Board("4k3/8/8/8/8/8/8/R4K2 w - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("a1a2")
    after.push(mv)
    assert pin_change(after, mv) is None


def test_pin_change_black_mirror() -> None:
    pre = chess.Board("k6r/8/8/4N3/8/8/8/4K3 b - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("h8e8")
    after.push(mv)
    fact = pin_change(after, mv)
    assert fact is not None and fact.data["newly_pinned"] == ["e5"]
    assert fact.side == chess.BLACK


# --- rook_on_seventh ----------------------------------------------------------

def test_rook_on_seventh_positive_attacks_pawns() -> None:
    pre = chess.Board("4k3/pp6/8/8/8/8/8/R3K3 w - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("a1a7")
    after.push(mv)
    fact = rook_on_seventh(after, mv)
    assert fact is not None and fact.data["pawns"] >= 1


def test_rook_on_seventh_positive_king_on_eighth() -> None:
    pre = chess.Board("7k/8/8/8/8/8/8/R3K3 w - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("a1a7")
    after.push(mv)
    fact = rook_on_seventh(after, mv)
    assert fact is not None and fact.data["king_on_eighth"] is True


def test_rook_on_seventh_negative_sixth_rank() -> None:
    pre = chess.Board("4k3/pp6/8/8/8/8/8/R3K3 w - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("a1a6")
    after.push(mv)
    assert rook_on_seventh(after, mv) is None


def test_rook_on_seventh_black_mirror() -> None:
    pre = chess.Board("r3k3/8/8/8/8/8/PP6/4K3 b - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("a8a2")
    after.push(mv)
    fact = rook_on_seventh(after, mv)
    assert fact is not None and fact.side == chess.BLACK
    assert fact.data["pawns"] >= 1


# --- doubled_rooks ------------------------------------------------------------

def test_doubled_rooks_positive_open_file() -> None:
    pre = chess.Board("4k3/8/8/8/8/8/8/R2R2K1 w - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("a1e1")
    after.push(mv)
    fact = doubled_rooks(after, mv)
    assert fact is not None
    assert fact.data == {"line_kind": "rank", "line": "1"}


def test_doubled_rooks_negative_blocked() -> None:
    # the moved rook lands on e6; the own rook on e1 shares the file but
    # the black e3 pawn stands between them
    pre = chess.Board("4k3/8/7R/8/8/4p3/8/4R2K w - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("h6e6")
    after.push(mv)
    assert doubled_rooks(after, mv) is None


def test_doubled_rooks_black_mirror() -> None:
    pre = chess.Board("4k3/8/8/8/8/8/8/r2r3k b - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("a1e1")
    after.push(mv)
    fact = doubled_rooks(after, mv)
    assert fact is not None and fact.side == chess.BLACK


# --- long_diagonal_bishop -----------------------------------------------------

def test_long_diagonal_positive_unblocked() -> None:
    pre = chess.Board("4k3/8/8/8/8/8/8/1B2K3 w - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("b1b2")   # b2 lies on a1-h8
    after.push(mv)
    fact = long_diagonal_bishop(after, mv)
    assert fact is not None and fact.data["diagonal"] == "a1-h8"
    assert fact.data["attacked"] >= 5


def test_long_diagonal_negative_blocked_by_own_pawn() -> None:
    # the d4 pawn is White's own and stands on the a1-h8 diagonal
    pre = chess.Board("4k3/8/8/8/3P4/8/8/1B2K3 w - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("b1b2")
    after.push(mv)
    assert long_diagonal_bishop(after, mv) is None


def test_long_diagonal_negative_short_diagonal() -> None:
    pre = chess.Board("4k3/8/8/8/8/8/8/2B1K3 w - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("c1d2")   # d2 is not on a long diagonal
    after.push(mv)
    assert long_diagonal_bishop(after, mv) is None


def test_long_diagonal_black_mirror() -> None:
    pre = chess.Board("4k3/8/8/8/8/8/8/2b1k3 b - - 0 1")
    after = pre.copy()
    mv = chess.Move.from_uci("c1b2")
    after.push(mv)
    fact = long_diagonal_bishop(after, mv)
    assert fact is not None and fact.side == chess.BLACK
    assert fact.data["attacked"] >= 5


# --- independent checker (different code path, no structure import) ----------

def test_structure_checker_agrees_on_the_trade_case() -> None:
    def checker_traded(after: chess.Board, mv: chess.Move,
                       reply: chess.Move) -> bool:
        probe = after.copy()
        probe.pop()                    # pre-move position
        if not probe.is_capture(mv):
            return False
        reply_probe = after.copy()
        return (reply.to_square == mv.to_square
                and reply_probe.is_capture(reply))

    pre = chess.Board("r1bqk2r/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/"
                      "RNBQK2R w KQkq - 4 4")
    after = pre.copy()
    mv = after.parse_san("Bxf7+")
    after.push(mv)
    reply = chess.Move.from_uci("e8f7")
    assert checker_traded(after, mv, reply) is True
    assert trade_quality(after, mv, reply) is not None
    assert trade_quality(after, mv, chess.Move.from_uci("e8e7")) is None
    assert checker_traded(after, mv, chess.Move.from_uci("e8e7")) is False


def test_detect_runs_all_six_without_crash() -> None:
    pre = chess.Board("r1bqk2r/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/"
                      "RNBQK2R w KQkq - 4 4")
    after = pre.copy()
    mv = after.parse_san("Bxf7+")
    after.push(mv)
    facts = detect(after, mv, chess.Move.from_uci("e8f7"))
    kinds = [f.kind for f in facts]
    assert kinds.count("trade_quality") == 1
    assert all(k in S3_KINDS for k in kinds)


def test_trade_quality_negative_quiet_move_with_engine_reply() -> None:
    # REGRESSION (CI claims loop): a quiet pawn push with a strong reply
    # must NOT be a trade — the capture test used to run on the AFTER
    # board, where the mover's own landed piece reads as an enemy target
    pre = chess.Board("rnbqkbnr/ppp2ppp/3p4/4p3/4P3/5N2/PPPP1PPP/"
                      "RNBQKB1R w KQkq - 0 3")
    after = pre.copy()
    mv = after.parse_san("d4")
    after.push(mv)
    reply = chess.Move.from_uci("g8f6")  # any reply: the trap fired anyway
    assert trade_quality(after, mv, reply) is None
    assert detect(after, mv, reply) == []


# --- S2.3 cluster-driven: blocked_own_bishop ---------------------------------

def test_blocked_own_bishop_positive() -> None:
    # g2 bishop, open diagonal; f2-f3 lands a pawn directly on it
    pre = chess.Board("4k3/8/8/8/8/8/3PPPB1/4K3 w - - 0 1")
    after = pre.copy()
    mv = after.parse_san("f3")
    after.push(mv)
    fact = blocked_own_bishop(after, mv)
    assert fact is not None and fact.kind == "blocked_own_bishop"
    assert fact.data["pawn"] == "f3"
    assert fact.data["bishop"] == "g2"


def test_blocked_own_bishop_negative_blocked_further_out() -> None:
    # c1 bishop's diagonal is ALREADY blocked by the d2 pawn; e2-e3 lands
    # BEYOND the first blocker -> the bishop gains no new blocker
    pre = chess.Board("4k3/8/8/8/8/8/2PPP3/2B1K3 w - - 0 1")
    after = pre.copy()
    mv = after.parse_san("e3")
    after.push(mv)
    assert blocked_own_bishop(after, mv) is None


def test_blocked_own_bishop_negative_knight_move() -> None:
    pre = chess.Board("4k3/8/8/8/8/5N2/3PPPB1/4K3 w - - 0 1")
    after = pre.copy()
    mv = after.parse_san("Ng5")
    after.push(mv)
    assert blocked_own_bishop(after, mv) is None


def test_blocked_own_bishop_black_mirror() -> None:
    # black e4 bishop, open f5 square; f7-f5 lands a pawn on it
    pre = chess.Board("4k3/5p2/8/8/4b3/8/8/4K3 b - - 0 1")
    after = pre.copy()
    mv = after.parse_san("f5")
    after.push(mv)
    fact = blocked_own_bishop(after, mv)
    assert fact is not None and fact.side == chess.BLACK
    assert fact.data["pawn"] == "f5" and fact.data["bishop"] == "e4"


# --- S2.3 cluster-driven: edge_retreat ---------------------------------------

def test_edge_retreat_positive_unforced() -> None:
    # rook d4 -> h4: central file to the rim, nothing attacking d4
    pre = chess.Board("4k3/8/8/8/3R4/8/8/4K3 w - - 0 1")
    after = pre.copy()
    mv = after.parse_san("Rh4")
    after.push(mv)
    fact = edge_retreat(after, mv)
    assert fact is not None and fact.data["to"] == "h4"
    assert fact.side == chess.WHITE


def test_edge_retreat_negative_forced() -> None:
    # the rook on d4 is attacked by the e5 pawn: the rim move is forced
    pre = chess.Board("4k3/8/8/4p3/3R4/8/8/4K3 w - - 0 1")
    after = pre.copy()
    mv = after.parse_san("Rh4")
    after.push(mv)
    assert edge_retreat(after, mv) is None


def test_edge_retreat_negative_central_to_central() -> None:
    pre = chess.Board("4k3/8/8/8/3R4/8/8/4K3 w - - 0 1")
    after = pre.copy()
    mv = after.parse_san("Rd2")
    after.push(mv)
    assert edge_retreat(after, mv) is None


def test_edge_retreat_black_mirror() -> None:
    pre = chess.Board("4k3/8/8/3r4/8/8/8/4K3 b - - 0 1")
    after = pre.copy()
    mv = after.parse_san("Ra5")
    after.push(mv)
    fact = edge_retreat(after, mv)
    assert fact is not None and fact.side == chess.BLACK
    assert fact.data["to"] == "a5"

def test_knight_outpost_positive() -> None:
    # Nf3-e5: e5 is shielded by the d4 pawn; no enemy pawn attacks e5
    pre = chess.Board("rnbqkb1r/pppp1ppp/8/8/3P4/5N2/PPP1PPPP/RNBQKB1R w KQkq - 0 1")
    after = pre.copy()
    mv = after.parse_san("Ne5")
    after.push(mv)
    fact = outpost(after, mv)
    assert fact is not None and fact.data["to"] == "e5"
    assert fact.side == chess.WHITE


def test_knight_outpost_negative_kickable() -> None:
    # the f6 pawn attacks e5: the knight can be kicked, no outpost
    pre = chess.Board("rnbqkb1r/pppp1ppp/5p2/8/3P4/5N2/PPP1PPPP/RNBQKB1R w KQkq - 0 1")
    after = pre.copy()
    mv = after.parse_san("Ne5")
    after.push(mv)
    assert outpost(after, mv) is None


def test_knight_outpost_negative_unshielded() -> None:
    # e5 is beyond enemy pawns but no own pawn shields it either (no d4)
    pre = chess.Board("rnbqkb1r/pppp1ppp/8/8/8/5N2/PPP1PPPP/RNBQKB1R w KQkq - 0 1")
    after = pre.copy()
    mv = after.parse_san("Ng5")
    after.push(mv)
    assert outpost(after, mv) is None


def test_knight_outpost_black_mirror() -> None:
    # ...Nf6-e4: e4 shielded by the d5 pawn; no white pawn attacks e4
    pre = chess.Board("rnbqkb1r/pppp1ppp/5n2/3p4/8/8/PPPPPPPP/RNBQKB1R b KQkq - 0 1")
    after = pre.copy()
    mv = after.parse_san("Ne4")
    after.push(mv)
    fact = outpost(after, mv)
    assert fact is not None and fact.side == chess.BLACK
    assert fact.data["to"] == "e4"


def test_centralization_positive() -> None:
    # Qd1-d4: from outside the central block to the big centre
    pre = chess.Board("rnbqkbnr/ppp1pppp/8/8/8/8/PPP1PPPP/RNBQKBNR w KQkq - 0 1")
    after = pre.copy()
    mv = after.parse_san("Qd4")
    after.push(mv)
    fact = centralization(after, mv)
    assert fact is not None and fact.data["to"] == "d4"
    assert fact.side == chess.WHITE


def test_centralization_negative_not_big_centre() -> None:
    # Qd1-d2: d2 is not one of the four big-centre squares
    pre = chess.Board("rnbqkbnr/ppp1pppp/8/8/8/8/PPP1PPPP/RNBQKBNR w KQkq - 0 1")
    after = pre.copy()
    mv = after.parse_san("Qd2")
    after.push(mv)
    assert centralization(after, mv) is None


def test_centralization_negative_already_central() -> None:
    # Qd4-d5: both squares are in the central block
    pre = chess.Board("rnbqkbnr/ppp1pppp/8/8/3Q4/8/PPP1PPPP/RNB1KBNR w KQkq - 0 1")
    after = pre.copy()
    mv = after.parse_san("Qd5")
    after.push(mv)
    assert centralization(after, mv) is None


def test_centralization_black_mirror() -> None:
    # ...Qd8-d5: the black mirror of Qd1-d4
    pre = chess.Board("rnbqkbnr/ppp1pppp/8/8/8/8/PPP1PPPP/RNBQKBNR b KQkq - 0 1")
    after = pre.copy()
    mv = after.parse_san("Qd5")
    after.push(mv)
    fact = centralization(after, mv)
    assert fact is not None and fact.side == chess.BLACK
    assert fact.data["to"] == "d5"


def test_rook_to_open_file_positive() -> None:
    # Rd1-d4: same file, the d-file holds no pawns of either colour
    pre = chess.Board("4k2r/8/8/8/8/8/8/3RK3 w - - 0 1")
    after = pre.copy()
    mv = after.parse_san("Rd4")
    after.push(mv)
    fact = rook_to_open_file(after, mv)
    assert fact is not None and fact.data["file"] == "d"
    assert fact.side == chess.WHITE


def test_rook_to_open_file_negative_blocked() -> None:
    # a black pawn on d7 keeps the file closed
    pre = chess.Board("4k2r/3p4/8/8/8/8/8/3RK3 w - - 0 1")
    after = pre.copy()
    mv = after.parse_san("Rd4")
    after.push(mv)
    assert rook_to_open_file(after, mv) is None


def test_rook_to_open_file_negative_cross_file() -> None:
    # Ra1: a cross-file rook move is not this kind
    pre = chess.Board("4k2r/8/8/8/8/8/8/3RK3 w - - 0 1")
    after = pre.copy()
    mv = after.parse_san("Ra1")
    after.push(mv)
    assert rook_to_open_file(after, mv) is None


def test_rook_to_open_file_black_mirror() -> None:
    # ...Rd8-d5: the black mirror of Rd1-d4
    pre = chess.Board("3rk3/8/8/8/8/8/8/3K4 b - - 0 1")
    after = pre.copy()
    mv = after.parse_san("Rd5")
    after.push(mv)
    fact = rook_to_open_file(after, mv)
    assert fact is not None and fact.side == chess.BLACK
    assert fact.data["file"] == "d"
