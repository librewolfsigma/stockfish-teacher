#!/usr/bin/env python3
"""Compute legal-mobility vs attacked-square counts for the Fix-1 cases.

Prints, for each (fen, uci): the piece's attacked-non-own counts (old
metric) and legal-move counts (new metric, turn flipped back to the mover
for the after position) so the test expectations come from printed output,
never from mental arithmetic.
"""
import chess

CASES = {
    "E (owner rook)": ("4k3/pp3ppp/8/8/8/8/PP3PPP/R3K3 w - - 0 1", "a1d1"),
    "I (owner knight)": ("4k3/pp3ppp/8/8/8/N7/PPP2PPP/4K3 w - - 0 1", "a3c4"),
    "P1 (pin discriminator, Re4 pinned -> Ra4)": (
        "3kr3/8/8/8/4R3/8/8/4K3 w - - 0 1", "e4a4"),
    "P1 reverse (Ra4 -> Re4, moves INTO the pin)": (
        "3kr3/8/8/8/R7/8/8/4K3 w - - 0 1", "a4e4"),
}


def legal_count(board: chess.Board, square: chess.Square,
                color: chess.Color) -> int:
    piece = board.piece_at(square)
    if piece is None or piece.color != color:
        return -1
    if board.turn != color:  # after-position: flip the turn back to mover
        board = board.copy(stack=False)
        board.turn = color
    return sum(1 for m in board.legal_moves if m.from_square == square)


def attacked_count(board: chess.Board, square: chess.Square,
                   color: chess.Color) -> int:
    return chess.popcount(board.attacks_mask(square)
                          & ~board.occupied_co[color])


for name, (fen, uci) in CASES.items():
    before = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    color = before.turn
    piece = before.piece_at(move.from_square).symbol().upper()
    after = before.copy(stack=False)
    after.push(move)
    print(f"{name}: piece {piece}")
    print(f"  attacked: before={attacked_count(before, move.from_square, color)}"
          f" after={attacked_count(after, move.to_square, color)}")
    print(f"  legal   : before={legal_count(before, move.from_square, color)}"
          f" after={legal_count(after, move.to_square, color)}")
