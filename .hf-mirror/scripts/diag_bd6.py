"""Diagnostic: eval of the position after 17...Qxb2 in the Immortal Game
(white to move, 18.Bd6!! was played) at review time vs deep time."""
from __future__ import annotations

import io

import chess
import chess.pgn

from teacher.engine import Engine

MOVES = (
    "1.e4 e5 2.f4 exf4 3.Bc4 Qh4+ 4.Kf1 b5 5.Bxb5 Nf6 6.Nf3 Qh6 7.d3 Nh5 "
    "8.Nh4 Qg5 9.Nf5 c6 10.g4 Nf6 11.Rg1 cxb5 12.h4 Qg6 13.h5 Qg5 14.Qf3 Ng8 "
    "15.Bxf4 Qf6 16.Nc3 Bc5 17.Nd5 Qxb2"
)

game = chess.pgn.read_game(io.StringIO(MOVES))
board = game.board()
for move in game.mainline_moves():
    board.push(move)
print("fen:", board.fen())

with Engine() as eng:
    for t in (0.4, 3.0):
        a = eng.analyse(board, time_s=t)
        line = a.lines[0]
        print(f"t={t}: cp={line.cp} mate={line.mate} best={line.moves[0].uci if line.moves else None}")
        print("   pv uci:", " ".join(m.uci() for m in line.moves[:8]))
        bd6 = board.parse_san("Bd6")
        probe = board.copy()
        probe.push(bd6)
        after = eng.analyse(probe, time_s=t)
        print(f"   after Bd6: cp={after.lines[0].cp} mate={after.lines[0].mate} "
              f"reply={after.lines[0].moves[0].uci if after.lines[0].moves else None}")
