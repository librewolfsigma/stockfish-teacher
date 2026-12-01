"""Print the verified FEN of every hand-built test position.

Positions are built square by square with python-chess, so the printed FEN
is what the board really contains; the feature tests embed these FENs as
comments for human verification.
"""
from __future__ import annotations

import chess


def build(pieces: dict[str, str]) -> chess.Board:
    board = chess.Board(None)
    for square_name, symbol in pieces.items():
        board.set_piece_at(chess.parse_square(square_name), chess.Piece.from_symbol(symbol))
    return board


POSITIONS: dict[str, dict[str, str]] = {
    # material
    "balance_qr_vs_r2minor": {"e1": "K", "d1": "Q", "a1": "R", "e8": "k", "a8": "r", "b8": "n", "c8": "b"},
    "line_wins_knight": {"e1": "K", "d1": "Q", "e8": "k", "d5": "n"},
    "line_queen_trade": {"e1": "K", "d1": "Q", "e8": "k", "d5": "n", "d6": "p"},
    "line_no_captures": {"e1": "K", "d1": "Q", "e8": "k", "d5": "n"},
    # tactics: hanging
    "hanging_queen_undefended": {"e1": "K", "d4": "Q", "e8": "k", "d8": "r"},
    "hanging_negative_defended": {"e1": "K", "d4": "Q", "d1": "R", "e8": "k", "d8": "q"},
    "hanging_queen_pawn_attack": {"e1": "K", "d4": "Q", "d1": "R", "e8": "k", "c5": "p"},
    "hanging_quiet_position": {"e1": "K", "e4": "Q", "e8": "k", "e7": "p"},
    # tactics: fork
    "fork_knight_two_rooks": {"h1": "K", "c3": "N", "e8": "k", "a2": "r", "e2": "r"},
    "fork_knight_one_rook": {"h1": "K", "c3": "N", "e8": "k", "a2": "r"},
    "fork_queen_two_rooks": {"e1": "K", "d1": "Q", "e8": "k", "a4": "r", "h5": "r"},
    "fork_targets_defended": {"e1": "K", "d1": "Q", "e8": "k", "a2": "b", "e3": "b", "b3": "n", "d4": "n"},
    # tactics: pins
    "pin_absolute_knight": {"e1": "K", "d2": "N", "b4": "b", "g8": "k"},
    "pin_relative_knight": {"e1": "K", "d5": "N", "d4": "Q", "d8": "r", "g8": "k"},
    "pin_negative_enemy_behind": {"e1": "K", "d5": "N", "d4": "q", "d8": "r", "g8": "k"},
    "pin_negative_not_aligned": {"e1": "K", "b5": "N", "d8": "r", "g8": "k"},
    # tactics: skewers
    "skewer_rook_rook": {"e1": "K", "d3": "R", "f1": "R", "a6": "b", "g8": "k"},
    "skewer_queen_rook": {"h1": "K", "b3": "Q", "f7": "R", "a2": "b", "g8": "k"},
    "skewer_negative_no_back": {"e1": "K", "d3": "R", "a6": "b", "g8": "k"},
    # tactics: discovered
    "discovered_attack_queen": {"e1": "K", "b2": "B", "d4": "N", "g8": "k", "g7": "q"},
    "discovered_check_king": {"e1": "K", "b2": "B", "d4": "N", "g7": "k"},
    "discovered_negative_two_blockers": {"e1": "K", "b2": "B", "d4": "N", "f6": "P", "g7": "q", "g8": "k"},
    "discovered_negative_enemy_blocker": {"e1": "K", "b2": "B", "d4": "N", "c3": "p", "g7": "q", "g8": "k"},
    # tactics: mate in 1 / mate threat
    "scholar_mate_in_1": None,  # uses chess.Board(SCHOLAR_FEN)
    "mate_threat_back_rank": {"g1": "K", "f2": "P", "g2": "P", "h2": "P", "g8": "k", "a8": "r", "f7": "p", "g7": "p", "h7": "p"},
    "mate_threat_negative_luft": {"g1": "K", "f2": "P", "g2": "P", "h3": "P", "g8": "k", "a8": "r", "f7": "p", "g7": "p", "h7": "p"},
    "mate_threat_negative_in_check": {"g1": "K", "f2": "P", "g2": "P", "h2": "P", "g8": "k", "a1": "r", "f7": "p", "g7": "p", "h7": "p"},
    # tactics: trapped
    "trapped_knight_h1": {"g1": "K", "h1": "N", "g8": "k", "g2": "p", "g3": "p", "h4": "p"},
    "trapped_knight_h8_black": {"e1": "K", "g7": "P", "e6": "P", "h5": "P", "g8": "k", "h8": "n"},
    "trapped_negative_escape": {"g1": "K", "h1": "N", "g8": "k", "g2": "p"},
    "trapped_negative_not_attacked": {"g1": "K", "h1": "N", "g8": "k"},
    # king safety
    "back_rank_weak": {"g1": "K", "f2": "P", "g2": "P", "h2": "P", "f1": "R", "g8": "k", "a1": "r"},
    "back_rank_negative_luft": {"g1": "K", "f2": "P", "g2": "P", "h3": "P", "f1": "R", "g8": "k", "a1": "r"},
    "back_rank_negative_no_heavy": {"g1": "K", "f2": "P", "g2": "P", "h2": "P", "g8": "k", "b8": "n"},
    "shield_missing_g2": {"g1": "K", "f2": "P", "h2": "P", "g8": "k", "e8": "r"},
    "shield_missing_black": {"a1": "R", "e1": "K", "g8": "k", "f7": "p", "h7": "p"},
    "shield_negative_intact": {"g1": "K", "f2": "P", "g2": "P", "h2": "P", "g8": "k", "e8": "r"},
    "shield_negative_king_advanced": {"e4": "K", "g8": "k", "e8": "r"},
    "open_file_f": {"g1": "K", "a2": "P", "b2": "P", "g8": "k", "f8": "r", "a7": "p", "b7": "p"},
    "open_file_semi_open_g": {"g1": "K", "h2": "P", "g8": "r", "g7": "p", "h8": "k"},
    "open_file_negative_shield": {"g1": "K", "f2": "P", "g2": "P", "h2": "P", "a8": "k", "g8": "r"},
    "open_file_negative_no_heavy": {"g1": "K", "g8": "k", "b8": "n"},
    # pawns
    "passed_e4": {"e1": "K", "e4": "P", "g8": "k", "a7": "p", "b7": "p"},
    "passed_negative_blocked": {"e1": "K", "e4": "P", "g8": "k", "e5": "p"},
    "passed_negative_adjacent": {"e1": "K", "e4": "P", "g8": "k", "d5": "p"},
    "isolated_e4": {"e1": "K", "e4": "P", "a2": "P", "g8": "k"},
    "isolated_negative_supported": {"e1": "K", "e4": "P", "d3": "P", "g8": "k"},
    "doubled_e_file": {"e1": "K", "e2": "P", "e4": "P", "g8": "k"},
    "doubled_negative_single": {"e1": "K", "e4": "P", "g8": "k"},
}

if __name__ == "__main__":
    SCHOLAR_FEN = "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"
    for name, pieces in POSITIONS.items():
        if pieces is None:
            print(f"{name:34s} {SCHOLAR_FEN}")
            continue
        board = build(pieces)
        print(f"{name:34s} {board.fen()}")
