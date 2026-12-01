"""Hand verification for the trapped-queen regression FEN (reviewer item 5).

FEN: 3r1b2/3b2pr/p2k4/1p2N2P/5Q2/4Pp2/QBP1q2R/2R3K1 w - - 2 33

For every legal move of Black's queen on e2, print whether the landing
square is attacked by White BEFORE the move (old rule) and AFTER the move
on a copy (new rule), and whether the capture would win.  Then report the
old-rule and new-rule verdicts side by side.
"""
import chess

from teacher.config import PIECE_VALUES
from teacher.features.tactics import detect_trapped

FEN = "3r1b2/3b2pr/p2k4/1p2N2P/5Q2/4Pp2/QBP1q2R/2R3K1 w - - 2 33"


def main() -> None:
    board = chess.Board(FEN)
    print("FEN:", board.fen())
    print("black in check (probe turn=black)?", end=" ")
    probe0 = board.copy()
    probe0.ep_square = None
    probe0.turn = chess.BLACK
    print(probe0.is_check())

    probe = probe0
    square = chess.E2
    piece = board.piece_at(square)
    assert piece is not None and piece.symbol() == "q"
    print("queen on e2 attacked by White before any move:",
          board.is_attacked_by(chess.WHITE, square))

    old_safe = new_safe = 0
    print(f"{'move':8} {'pre-attacked':12} {'post-attacked':13} {'winning':8} verdict")
    for move in probe.generate_legal_moves(chess.BB_SQUARES[square]):
        san = probe.san(move)
        victim = probe.piece_at(move.to_square)
        winning = (victim is not None
                   and PIECE_VALUES[victim.piece_type] >= PIECE_VALUES[piece.piece_type])
        pre_attacked = board.is_attacked_by(chess.WHITE, move.to_square)
        after = probe.copy()
        after.push(move)
        post_attacked = after.is_attacked_by(chess.WHITE, move.to_square)
        if not pre_attacked or winning:
            old_safe += 1
        if not post_attacked or winning:
            new_safe += 1
        verdict = "SAFE" if (not post_attacked or winning) else "unsafe"
        print(f"{san:8} {str(pre_attacked):12} {str(post_attacked):13} "
              f"{str(winning):8} {verdict}")

    print(f"\nold rule safe escapes: {old_safe}  -> trapped: {old_safe == 0}")
    print(f"new rule safe escapes: {new_safe}  -> trapped: {new_safe == 0}")
    facts = detect_trapped(board, chess.BLACK)
    e2 = [f for f in facts if f.data.get("square") == "e2"]
    print("detect_trapped(side=BLACK) e2 fact:",
          f"escape_count={e2[0].data['escape_count']}" if e2 else "ABSENT")
    other = [(f.data["square"], f.data["escape_count"]) for f in facts
             if f.data.get("square") != "e2"]
    print("other black trapped facts:", other or "none")


if __name__ == "__main__":
    main()
