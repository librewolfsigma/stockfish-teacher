"""Tactics detector tests: hanging, fork, pin, skewer, discovered, mate in 1,
mate threat, trapped — each with positive and negative hand-built positions
(FEN comments printed by tests/positions.py)."""
from __future__ import annotations

import chess

from positions import build
from teacher.features import collect_facts, facts_of_kind
from teacher.types import replay

SCHOLAR_FEN = "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"


def analyse(pieces: dict | None = None, fen: str | None = None):
    board = chess.Board(fen) if fen else build(pieces or {})
    return board, collect_facts(board)


# --- hanging -------------------------------------------------------------
def test_hanging_undefended_queen() -> None:
    # 3rk3/8/8/8/3Q4/8/8/4K3 w - - 0 1  -- Rd8 attacks Qd4, nothing defends it
    board, facts = analyse({"e1": "K", "d4": "Q", "e8": "k", "d8": "r"})
    assert board.piece_at(chess.D4).symbol() == "Q"
    hanging = facts_of_kind(facts, "hanging")
    assert len(hanging) == 1 and hanging[0].side == chess.WHITE
    assert hanging[0].data["square"] == "d4" and hanging[0].data["reason"] == "undefended"


def test_hanging_lower_value_attacker() -> None:
    # 4k3/8/8/2p5/3Q4/8/8/3RK3 w - - 0 1  -- c5 pawn attacks Qd4 (defended by Rd1)
    board, facts = analyse({"e1": "K", "d4": "Q", "d1": "R", "e8": "k", "c5": "p"})
    hanging = [f for f in facts_of_kind(facts, "hanging") if f.side == chess.WHITE]
    assert len(hanging) == 1
    assert hanging[0].data["reason"] == "lower_value_attacker"
    assert hanging[0].data["min_attacker_value"] < hanging[0].data["value"]


def test_hanging_negative_defended_against_equal_attacker() -> None:
    # 3qk3/8/8/8/3Q4/8/8/3RK3 w - - 0 1 -- Qd8 vs Qd4.  The WHITE queen is
    # defended: after Qxd4 the Rd1 recapture is legal, so White has no
    # hanging fact.  The BLACK queen is "defended" only by Ke8, but the
    # recapture is illegal (Qxd8+ is followed by Kxd8?? -- Rd1 guards d8),
    # so the black queen is genuinely lost.  Engine-verified: bestmove
    # d4d8, +15.46, pv d4d8 e8f7 d1d7 (the king never recaptures).
    board, facts = analyse({"e1": "K", "d4": "Q", "d1": "R", "e8": "k", "d8": "q"})
    hanging = [f for f in facts_of_kind(facts, "hanging")
               if f.side == chess.WHITE]
    assert hanging == []
    black_hang = [f for f in facts_of_kind(facts, "hanging")
                  if f.side == chess.BLACK]
    assert len(black_hang) == 1 and black_hang[0].data["square"] == "d8"
    assert black_hang[0].data["reason"] == "undefended"
    assert black_hang[0].data["defender_count"] == 0


def test_hanging_negative_quiet_position() -> None:
    # 4k3/4p3/8/8/4Q3/8/8/4K3 w - - 0 1  -- pawn e7 is defended, Qe4 unattacked
    board, facts = analyse({"e1": "K", "e4": "Q", "e8": "k", "e7": "p"})
    assert facts_of_kind(facts, "hanging") == []


# --- fork ----------------------------------------------------------------
def test_fork_knight_two_undefended_rooks() -> None:
    # 4k3/8/8/8/8/2N5/r3r3/7K w - - 0 1  -- Nc3 attacks both rooks on a2/e2
    board, facts = analyse({"h1": "K", "c3": "N", "e8": "k", "a2": "r", "e2": "r"})
    forks = facts_of_kind(facts, "fork")
    assert len(forks) == 1 and forks[0].side == chess.WHITE
    assert forks[0].data["square"] == "c3" and len(forks[0].data["targets"]) == 2


def test_fork_queen_two_rooks() -> None:
    # 4k3/8/8/7r/r7/8/8/3QK3 w - - 0 1  -- Qd1 hits Ra4 and Rh5 on diagonals
    board, facts = analyse({"e1": "K", "d1": "Q", "e8": "k", "a4": "r", "h5": "r"})
    forks = facts_of_kind(facts, "fork")
    assert len(forks) == 1
    assert {t.split(" on ")[1] for t in forks[0].data["targets"]} == {"a4", "h5"}


def test_fork_negative_single_target() -> None:
    # 4k3/8/8/8/8/2N5/r7/7K w - - 0 1  -- only one rook: not a fork
    board, facts = analyse({"h1": "K", "c3": "N", "e8": "k", "a2": "r"})
    assert facts_of_kind(facts, "fork") == []


def test_fork_negative_targets_defended_and_cheap() -> None:
    # 4k3/8/8/8/3n4/1n2b3/b7/3QK3 w - - 0 1  -- both knights defended by bishops
    board, facts = analyse({"e1": "K", "d1": "Q", "e8": "k", "a2": "b", "e3": "b", "b3": "n", "d4": "n"})
    assert facts_of_kind(facts, "fork") == []


# --- pins ----------------------------------------------------------------
def test_pin_absolute_against_king() -> None:
    # 6k1/8/8/8/1b6/8/3N4/4K3 w - - 0 1  -- Bb4 pins Nd2 to Ke1
    board, facts = analyse({"e1": "K", "d2": "N", "b4": "b", "g8": "k"})
    assert board.is_pinned(chess.WHITE, chess.D2)
    pins = facts_of_kind(facts, "pin_absolute")
    assert len(pins) == 1 and pins[0].data["pinner"] == "b4"


def test_pin_relative_to_queen() -> None:
    # 3r2k1/8/8/3N4/3Q4/8/8/4K3 w - - 0 1  -- Rd8 pins Nd5 to the Qd4 behind it
    board, facts = analyse({"e1": "K", "d5": "N", "d4": "Q", "d8": "r", "g8": "k"})
    pins = facts_of_kind(facts, "pin_relative")
    assert len(pins) == 1
    assert pins[0].data["pinner"] == "d8" and pins[0].data["shield"] == "queen on d4"


def test_pin_absolute_pinner_must_align_with_king() -> None:
    # after 1.e4 e5 2.Qh5 Nc6 3.Bc4 the f7 pawn is pinned to Ke8 by the
    # QUEEN on h5 (king ray e8-f7-g6-h5); the bishop on c4 also attacks f7
    # but is off that ray and must not be reported as the pinner
    board, facts = analyse({"e1": "K", "h5": "Q", "c4": "B", "e8": "k",
                            "c6": "n", "e5": "p", "f7": "p"})
    assert board.is_pinned(chess.BLACK, chess.F7)
    pins = facts_of_kind(facts, "pin_absolute")
    assert len(pins) == 1 and pins[0].data["pinner"] == "h5"


# --- pinned attackers -----------------------------------------------------
def test_hanging_ignores_pinned_attacker() -> None:
    # 4k3/4b3/8/6N1/8/8/8/4R1K1 w - - 0 1 -- Be7 is pinned to Ke8 by Re1
    # (Bxg5 would expose the king), so the knight on g5 is NOT hanging
    fen = "4k3/4b3/8/6N1/8/8/8/4R1K1 w - - 0 1"
    print("FEN", fen)
    board, facts = analyse(fen=fen)
    assert board.is_pinned(chess.BLACK, chess.E7)
    hanging = facts_of_kind(facts, "hanging")
    assert [f.data["square"] for f in hanging if f.side == chess.WHITE] == []


def test_hanging_still_reports_unpinned_attacker() -> None:
    # k7/4b3/8/6N1/8/8/8/4R1K1 w - - 0 1 -- same shape, black king on a8:
    # Be7 is unpinned, Bxg5 is legal, so the knight on g5 IS hanging
    fen = "k7/4b3/8/6N1/8/8/8/4R1K1 w - - 0 1"
    print("FEN", fen)
    board, facts = analyse(fen=fen)
    assert not board.is_pinned(chess.BLACK, chess.E7)
    hanging = [f for f in facts_of_kind(facts, "hanging")
               if f.side == chess.WHITE]
    assert len(hanging) == 1 and hanging[0].data["square"] == "g5"
    assert hanging[0].data["reason"] == "undefended"


def test_fork_ignores_pinned_forker() -> None:
    # 4k3/8/4n3/6R1/3Q4/8/8/4R2K b - - 0 1 -- Ne6 is pinned to Ke8 by Re1
    # and has no legal moves, so it does not fork Qd4 and Rg5
    fen = "4k3/8/4n3/6R1/3Q4/8/8/4R2K b - - 0 1"
    print("FEN", fen)
    board, facts = analyse(fen=fen)
    assert board.is_pinned(chess.BLACK, chess.E6)
    probe = board.copy()
    probe.turn = chess.BLACK
    assert list(probe.generate_legal_moves(chess.BB_SQUARES[chess.E6])) == []
    assert facts_of_kind(facts, "fork") == []


def test_fork_still_reports_unpinned_forker() -> None:
    # k7/8/4n3/6R1/3Q4/8/8/4R2K b - - 0 1 -- same shape, black king on a8:
    # Ne6 is unpinned and out of check, so the fork of Qd4 and Rg5 is real
    fen = "k7/8/4n3/6R1/3Q4/8/8/4R2K b - - 0 1"
    print("FEN", fen)
    board, facts = analyse(fen=fen)
    assert not board.is_pinned(chess.BLACK, chess.E6)
    forks = [f for f in facts_of_kind(facts, "fork") if f.side == chess.BLACK]
    assert len(forks) == 1 and forks[0].data["square"] == "e6"
    assert {t.split(" on ")[1] for t in forks[0].data["targets"]} == {"d4", "g5"}


def test_pin_negative_enemy_piece_behind() -> None:
    # 3r2k1/8/8/3N4/3q4/8/8/4K3 w - - 0 1  -- black queen behind: no pin fact
    board, facts = analyse({"e1": "K", "d5": "N", "d4": "q", "d8": "r", "g8": "k"})
    assert facts_of_kind(facts, "pin_absolute") == []
    assert facts_of_kind(facts, "pin_relative") == []


def test_pin_negative_not_aligned() -> None:
    # 3r2k1/8/8/1N6/8/8/8/4K3 w - - 0 1  -- Nb5 is off the d-file
    board, facts = analyse({"e1": "K", "b5": "N", "d8": "r", "g8": "k"})
    assert facts_of_kind(facts, "pin_absolute") == []
    assert facts_of_kind(facts, "pin_relative") == []


# --- skewers -------------------------------------------------------------
def test_skewer_rook_in_front_of_rook() -> None:
    # 6k1/8/b7/8/8/3R4/8/4KR2 w - - 0 1  -- Ba6 hits Rd3, Rf1 stands behind
    board, facts = analyse({"e1": "K", "d3": "R", "f1": "R", "a6": "b", "g8": "k"})
    skewers = facts_of_kind(facts, "skewer")
    assert len(skewers) == 1 and skewers[0].side == chess.WHITE
    assert skewers[0].data["attacker"] == "a6"


def test_skewer_queen_in_front_of_rook() -> None:
    # 6k1/5R2/8/8/8/1Q6/b7/7K w - - 0 1  -- Ba2 hits Qb3, Rf7 stands behind
    board, facts = analyse({"h1": "K", "b3": "Q", "f7": "R", "a2": "b", "g8": "k"})
    skewers = facts_of_kind(facts, "skewer")
    assert len(skewers) == 1 and skewers[0].data["back"] == "rook on f7"


def test_skewer_negative_no_piece_behind() -> None:
    # 6k1/8/b7/8/8/3R4/8/4K3 w - - 0 1  -- just an attacked rook
    board, facts = analyse({"e1": "K", "d3": "R", "a6": "b", "g8": "k"})
    assert facts_of_kind(facts, "skewer") == []


def test_skewer_negative_less_valuable_front() -> None:
    # 3r2k1/8/8/3N4/3Q4/8/8/4K3 w - - 0 1  -- knight before queen: a pin, not a skewer
    board, facts = analyse({"e1": "K", "d5": "N", "d4": "Q", "d8": "r", "g8": "k"})
    assert facts_of_kind(facts, "skewer") == []


# --- discovered attacks --------------------------------------------------
def test_discovered_attack_on_queen() -> None:
    # 6k1/6q1/8/8/3N4/8/1B6/4K3 w - - 0 1  -- Nd4 masks Bb2's aim at Qg7
    board, facts = analyse({"e1": "K", "b2": "B", "d4": "N", "g8": "k", "g7": "q"})
    disc = facts_of_kind(facts, "discovered_attack")
    assert len(disc) == 1 and disc[0].side == chess.WHITE
    assert disc[0].data["slider"] == "bishop on b2" and disc[0].data["masker"] == "d4"
    assert disc[0].data["target_is_king"] is False


def test_discovered_starting_position_is_silent() -> None:
    # in the start position every one-blocker ray ends on a defended pawn
    # worth less than the slider: nothing is worth reporting
    assert facts_of_kind(collect_facts(chess.Board()), "discovered_attack") == []


def test_discovered_check_still_fires() -> None:
    # 8/6k1/8/8/3N4/8/1B6/4K3 w - - 0 1  -- Nd4 masks Bb2's aim at the king g7
    board, facts = analyse({"e1": "K", "b2": "B", "d4": "N", "g7": "k"})
    disc = facts_of_kind(facts, "discovered_attack")
    assert len(disc) == 1 and disc[0].side == chess.WHITE
    assert disc[0].data["target_is_king"] is True


def test_discovered_check() -> None:
    # 8/6k1/8/8/3N4/8/1B6/4K3 w - - 0 1  -- moving the knight unveils Bb2-g7
    board, facts = analyse({"e1": "K", "b2": "B", "d4": "N", "g7": "k"})
    disc = facts_of_kind(facts, "discovered_attack")
    assert len(disc) == 1 and disc[0].data["target_is_king"] is True


def test_discovered_negative_two_blockers() -> None:
    # 6k1/6q1/5P2/8/3N4/8/1B6/4K3 w - - 0 1  -- f6 pawn adds a second blocker
    board, facts = analyse({"e1": "K", "b2": "B", "d4": "N", "f6": "P", "g7": "q", "g8": "k"})
    assert facts_of_kind(facts, "discovered_attack") == []


def test_discovered_negative_enemy_blocker() -> None:
    # 6k1/6q1/8/8/3N4/2p5/1B6/4K3 w - - 0 1  -- c3 pawn is not ours to move away
    board, facts = analyse({"e1": "K", "b2": "B", "d4": "N", "c3": "p", "g7": "q", "g8": "k"})
    assert facts_of_kind(facts, "discovered_attack") == []


# --- mate in 1 / mate threats -------------------------------------------
def test_mate_in_1_scholar() -> None:
    board, facts = analyse(fen=SCHOLAR_FEN)
    mates = facts_of_kind(facts, "mate_in_1")
    assert len(mates) == 1 and mates[0].data["san"] == "Qxf7#"
    proof = replay(board.fen(), mates[0].evidence)
    assert proof.is_checkmate()


def test_mate_in_1_negative_start_position() -> None:
    board, facts = analyse(fen=chess.STARTING_FEN)
    assert facts_of_kind(facts, "mate_in_1") == []


def test_mate_threat_back_rank() -> None:
    # r5k1/5ppp/8/8/8/8/5PPP/6K1 w - - 0 1  -- after a pass, ...Ra1# is mate
    board, facts = analyse({"g1": "K", "f2": "P", "g2": "P", "h2": "P",
                            "g8": "k", "a8": "r", "f7": "p", "g7": "p", "h7": "p"})
    threats = facts_of_kind(facts, "mate_threat")
    assert len(threats) == 1 and threats[0].side == chess.BLACK
    assert threats[0].data["san"] == "Ra1#"
    proof = replay(board.fen(), threats[0].evidence)  # pass, then Ra1#
    assert proof.is_checkmate()


def test_mate_threat_negative_escape_square() -> None:
    # r5k1/5ppp/8/8/8/7P/5PP1/6K1 w - - 0 1  -- h3 luft: Ra1+ is not mate
    board, facts = analyse({"g1": "K", "f2": "P", "g2": "P", "h3": "P",
                            "g8": "k", "a8": "r", "f7": "p", "g7": "p", "h7": "p"})
    assert facts_of_kind(facts, "mate_threat") == []


def test_mate_threat_negative_in_check() -> None:
    # 6k1/5ppp/8/8/8/8/5PPP/r5K1 w - - 0 1  -- already in check: detector skips
    board, facts = analyse({"g1": "K", "f2": "P", "g2": "P", "h2": "P",
                            "g8": "k", "a1": "r", "f7": "p", "g7": "p", "h7": "p"})
    assert facts_of_kind(facts, "mate_threat") == []


# --- trapped -------------------------------------------------------------
def test_trapped_knight_corner_h1() -> None:
    # 6k1/8/8/8/7p/6p1/6p1/6KN w - - 0 1  -- pawns cover f2 and g3, g2 attacks Nh1
    board, facts = analyse({"g1": "K", "h1": "N", "g8": "k", "g2": "p", "g3": "p", "h4": "p"})
    trapped = facts_of_kind(facts, "trapped")
    assert len(trapped) == 1 and trapped[0].side == chess.WHITE
    assert trapped[0].data["square"] == "h1"


def test_trapped_black_knight_h8() -> None:
    # 6kn/6P1/4P3/7P/8/8/8/4K3 w - - 0 1  -- white pawns take f7 and g6 away
    board, facts = analyse({"e1": "K", "g7": "P", "e6": "P", "h5": "P", "g8": "k", "h8": "n"})
    trapped = facts_of_kind(facts, "trapped")
    assert len(trapped) == 1 and trapped[0].side == chess.BLACK
    assert trapped[0].data["square"] == "h8"


def test_trapped_evaluates_landings_after_the_move() -> None:
    # 3r1b2/3b2pr/p2k4/1p2N2P/5Q2/4Pp2/QBP1q2R/2R3K1 w - - 2 33 -- the
    # queen on e2 looks able to slip to d2 on the pre-move board (nothing
    # attacks d2 yet: the queen herself blocks the Rh2 rank line), but
    # moving there unblocks the rook.  Every landing square is met; the
    # queen is genuinely trapped (verified move by move in
    # scripts/verify_trapped.py).
    fen = "3r1b2/3b2pr/p2k4/1p2N2P/5Q2/4Pp2/QBP1q2R/2R3K1 w - - 2 33"
    print("FEN", fen)
    facts = analyse(fen=fen)[1]
    trapped = [f for f in facts_of_kind(facts, "trapped")
               if f.data["square"] == "e2"]
    assert len(trapped) == 1 and trapped[0].side == chess.BLACK
    assert trapped[0].pieces == ["q"]
    assert trapped[0].data["escape_count"] == 11


def test_trapped_negative_escape_available() -> None:
    # 6k1/8/8/8/8/8/6p1/6KN w - - 0 1  -- f2 is free: not trapped
    board, facts = analyse({"g1": "K", "h1": "N", "g8": "k", "g2": "p"})
    assert facts_of_kind(facts, "trapped") == []


def test_knight_that_just_captured_is_not_trapped() -> None:
    # after 1.e4 e5 2.Nf3 Nc6 3.Nxe5 it is BLACK to move: the white knight on
    # e5 is attacked (Nc6, d7-pawn) but has 8 escapes if it were to move —
    # never report it trapped just because its side is not to move.
    board = chess.Board()
    for san in ("e4", "e5", "Nf3", "Nc6", "Nxe5"):
        board.push_san(san)
    assert board.turn == chess.BLACK
    probe = board.copy(stack=False)
    probe.turn = chess.WHITE
    escapes = list(probe.generate_legal_moves(chess.BB_SQUARES[chess.E5]))
    assert len(escapes) == 8
    assert facts_of_kind(collect_facts(board), "trapped") == []


def test_trapped_negative_not_attacked() -> None:
    # 6k1/8/8/8/8/8/8/6KN w - - 0 1  -- nothing attacks the knight
    board, facts = analyse({"g1": "K", "h1": "N", "g8": "k"})
    assert facts_of_kind(facts, "trapped") == []


# --- legality of every piece a claim leans on (Group 2) -------------------
# A claim shown to the learner must not rest on a piece that cannot
# legally move: pinned defenders, pinned attackers, pinned maskers.
def test_hanging_pinned_defender_does_not_defend() -> None:
    # 3rr1k1/8/8/8/3N4/4B3/8/4K3 w - - 0 1 -- Nd4 is attacked by Rd8; the
    # only defender, Be3, is pinned by Re8 against Ke1 and cannot
    # recapture: the knight must be reported hanging (undefended)
    fen = "3rr1k1/8/8/8/3N4/4B3/8/4K3 w - - 0 1"
    print("FEN", fen)
    board, facts = analyse(fen=fen)
    assert board.is_pinned(chess.WHITE, chess.E3)
    hanging = [f for f in facts_of_kind(facts, "hanging")
               if f.side == chess.WHITE and f.data["square"] == "d4"]
    assert len(hanging) == 1
    assert hanging[0].data["reason"] == "undefended"
    assert hanging[0].data["defender_count"] == 0


def test_hanging_still_counts_unpinned_defender() -> None:
    # k3rr2/8/8/8/3N4/4B3/5P2/7K w - - 0 1 -- same shape, black king on a8
    # and the white king off the e-file: Be3 is unpinned and CAN recapture
    # after Rd8xd4, so Nd4 is defended (equal attacker: no fact)
    fen = "k3rr2/8/8/8/3N4/4B3/5P2/7K w - - 0 1"
    print("FEN", fen)
    board, facts = analyse(fen=fen)
    assert not board.is_pinned(chess.WHITE, chess.E3)
    hanging = [f for f in facts_of_kind(facts, "hanging")
               if f.side == chess.WHITE and f.data["square"] == "d4"]
    assert hanging == []


def test_absolute_pin_holds_even_if_pinner_is_pinned() -> None:
    # 1r6/1k6/8/2p5/1b6/8/3N4/1R2K3 w - - 0 1 -- Bb4 pins Nd2 to Ke1; the
    # bishop is ITSELF pinned by Rb1 against Kb7, but the geometric claim
    # "the knight cannot legally move" stays true: the pin fact stands
    fen = "1r6/1k6/8/2p5/1b6/8/3N4/1R2K3 w - - 0 1"
    print("FEN", fen)
    board, facts = analyse(fen=fen)
    assert board.is_pinned(chess.WHITE, chess.D2)
    assert board.is_pinned(chess.BLACK, chess.B4)
    pins = [f for f in facts_of_kind(facts, "pin_absolute")
            if f.side == chess.WHITE]
    assert len(pins) == 1 and pins[0].data["pinner"] == "b4"


def test_relative_pin_ignores_pinned_attacker() -> None:
    # 4R3/8/4b3/8/2N5/8/Q7/K3k3 w - - 0 1 -- Be6 attacks Nc4 with Qa2
    # behind (a relative pin by geometry), but the bishop is pinned by
    # Re8 against the black king e1: Bxc4 would expose the king, so the
    # "pin" threatens nothing and must not be reported
    fen = "4R3/8/4b3/8/2N5/8/Q7/K3k3 w - - 0 1"
    print("FEN", fen)
    board, facts = analyse(fen=fen)
    assert board.is_pinned(chess.BLACK, chess.E6)
    assert facts_of_kind(facts, "pin_relative") == []


def test_skewer_ignores_pinned_attacker() -> None:
    # R2r2k1/8/8/8/3Q4/8/8/3R2K1 w - - 0 1 -- Rd8 attacks Qd4 with Rd1
    # behind on the d-file (a skewer by geometry), but Rd8 is pinned by
    # Ra8 against Kg8: it can never legally capture d4 (that would leave
    # the 8th rank and expose the king), so the "skewer" threatens
    # nothing and must not be reported
    fen = "R2r2k1/8/8/8/3Q4/8/8/3R2K1 w - - 0 1"
    print("FEN", fen)
    board, facts = analyse(fen=fen)
    assert board.is_pinned(chess.BLACK, chess.D8)
    assert facts_of_kind(facts, "skewer") == []


def test_skewer_still_fires_with_unpinned_attacker() -> None:
    # R2r4/8/6k1/8/3Q4/8/8/3R2K1 w - - 0 1 -- same shape, black king on
    # g6 (off the 8th rank): Rd8 is unpinned, the skewer of Qd4 (Rd1
    # behind) is real
    fen = "R2r4/8/6k1/8/3Q4/8/8/3R2K1 w - - 0 1"
    print("FEN", fen)
    board, facts = analyse(fen=fen)
    assert not board.is_pinned(chess.BLACK, chess.D8)
    skewers = facts_of_kind(facts, "skewer")
    assert len(skewers) == 1 and skewers[0].data["attacker"] == "d8"


def test_discovered_ignores_pinned_masker() -> None:
    # 4r3/7k/8/5q2/4N3/3B4/8/4K3 w - - 0 1 -- Ne4 masks Bd3's aim at Qf5
    # (d3-e4-f5), but the knight is pinned by Re8 against Ke1: it can
    # never legally move away, so no discovery is waiting to happen
    fen = "4r3/7k/8/5q2/4N3/3B4/8/4K3 w - - 0 1"
    print("FEN", fen)
    board, facts = analyse(fen=fen)
    assert board.is_pinned(chess.WHITE, chess.E4)
    assert facts_of_kind(facts, "discovered_attack") == []


def test_trapped_ignores_pinned_attacker_on_landing_square() -> None:
    # 2R5/3p4/p5p1/4p3/2qN2p1/3p4/8/K1k5 w - - 0 1 -- Nd4 is attacked by
    # the e5 pawn; every landing square is met (b5/a6, c6+d7, e2+d3,
    # f3/g4, f5/g6, e6+d7+Qc4) EXCEPT b3, "attacked" only by Qc4, which
    # is pinned by Rc8 against the black king c1 and can never legally
    # capture there: the knight has a safe escape, not a trap
    fen = "2R5/3p4/p5p1/4p3/2qN2p1/3p4/8/K1k5 w - - 0 1"
    print("FEN", fen)
    board, facts = analyse(fen=fen)
    assert board.is_pinned(chess.BLACK, chess.C4)
    assert facts_of_kind(facts, "trapped") == []
