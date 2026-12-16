#!/usr/bin/env python3
"""W7: dissect the unmeasured probe boards by geometry.

For each None fen from the telemetry run, find the corpus mainline
position it was built from (a one-move child) and print the exact
piece delta.  The delta names the construction bug without any
engine involvement."""
from __future__ import annotations

import io
from pathlib import Path

import chess
import chess.pgn

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "tests" / "data" / "real_games.pgn"

NONE_FENS = [
    "rnbqkbnb/pppppp1p/6p1/8/1P6/8/P1PPPPPP/RN1QKBNR w KQq - 0 3",
    "8/1p3pkp/n4qp1/Q1p5/2P5/4PB1P/4BPP1/3r2K1 b - - 0 24",
    "r2qkbnr/ppp2ppp/3p4/3P1b2/8/NP6/PB3PPP/R2QNBNR b kq - 0 8",
    "2kr1b1r/ppp2ppp/3p1b2/3P1Q2/8/1P6/P4PPP/2KR2NR w - - 0 14",
    "rnbqkb1r/5ppp/p2ppn2/2p5/2P1P3/2NPBN2/PPP2PPP/R2QK2R b KQkq - 0 7",
    "rnbq1rk1/4bppp/p2ppn2/1p6/3PP3/1PN1BN2/PPP2PPP/R2Q1RK1 b - - 0 10",
    "rnbq1rk1/4bppp/p2ppp2/1p6/2pP4/1BN1BN2/PPP2PPP/R2Q1RK1 w - - 0 11",
    "r5k1/5ppp/p1b1pn2/8/2Pb4/2N2P2/P1P3PP/1Q2R1K1 b - - 0 22",
]


def piece_map(board: chess.Board) -> dict[int, str]:
    return {sq: board.piece_at(sq).symbol()
            for sq in chess.SQUARES if board.piece_at(sq)}


def one_move_child(parent: chess.Board, child: chess.Board
                   ) -> chess.Move | None:
    """The single move that turns `parent` into `child` under a blind
    push, if the delta fits one move (origin emptied, target set,
    optional capture removed)."""
    pm, cm = piece_map(parent), piece_map(child)
    gone_src = [sq for sq in pm if sq not in cm]
    changed = [sq for sq in pm if sq in cm and pm[sq] != cm[sq]]
    gained = [sq for sq in cm if sq not in pm]
    # a blind push: origin empties (gone_src), target changes
    # (changed) — a capture keeps the target in `changed` with a new
    # symbol; a quiet move empties nothing else
    if not changed:
        return None
    (to_sq,) = changed
    if len(gone_src) != 1:
        return None
    (from_sq,) = gone_src
    mv = chess.Move(from_sq, to_sq)
    parent2 = parent.copy(stack=False)
    parent2.push(mv)
    return mv if piece_map(parent2) == cm else None


def main() -> None:
    mainline: list[chess.Board] = []
    with CORPUS.open() as f:
        while True:
            g = chess.pgn.read_game(f)
            if g is None:
                break
            b = g.board()
            mainline.append(b.copy(stack=False))
            for n in g.mainline():
                b.push(n.move)
                mainline.append(b.copy(stack=False))
    print(f"{len(mainline)} mainline positions")
    for fen in NONE_FENS:
        child = chess.Board(fen)
        print(f"\n== {fen}")
        print(f"   child status: {child.status()!r}")
        found = False
        for parent in mainline:
            mv = one_move_child(parent, child)
            if mv is None:
                continue
            found = True
            piece = parent.piece_at(mv.from_square)
            victim = parent.piece_at(mv.to_square)
            print(f"   parent: {parent.fen()}")
            print(f"   move:   {mv.uci()}  mover={piece.symbol() if piece else '?'}"
                  f"  victim={victim.symbol() if victim else 'EMPTY'}"
                  f"  parent turn={'w' if parent.turn else 'b'}")
            break
        if not found:
            print("   NO one-move parent found among mainline positions")


if __name__ == "__main__":
    main()
