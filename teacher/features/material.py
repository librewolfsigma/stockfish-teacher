"""Material facts: piece-value balance and material change along a line.

"Balance" is the sum of standard piece values (teacher.config.PIECE_VALUES) of one
side minus the other side's; kings cancel and are ignored.  When an engine
line is supplied we also report the material delta at the first QUIET
position of the line: a capture sequence that ends with 1...Qxe5 must be
counted as a whole trade, never quoted mid-capture.
"""
from __future__ import annotations

import chess

from ..config import PIECE_VALUES
from ..types import Fact, LineEval


def balance(board: chess.Board, color: chess.Color) -> int:
    """Standard piece value of `color`'s pieces (kings excluded)."""
    return sum(
        PIECE_VALUES[p.piece_type]
        for p in board.piece_map().values()
        if p.color == color and p.piece_type != chess.KING
    )


def _victim_square(board: chess.Board, move: chess.Move) -> chess.Square | None:
    """Square of the captured piece (en passant takes on a different rank)."""
    if board.is_en_passant(move):
        return chess.square(chess.square_file(move.to_square), chess.square_rank(move.from_square))
    return move.to_square


def _is_quiet(board: chess.Board) -> bool:
    """The side to move has no capture available (and is not in check)."""
    if board.is_check():
        return False
    return not any(board.is_capture(move) for move in board.legal_moves)


def detect(
    board: chess.Board,
    line: LineEval | None = None,
    before: chess.Board | None = None,
    played: chess.Move | None = None,
) -> list[Fact]:
    """Material facts for `board` (and along `line` when given).

    `before`/`played` describe the move that led to `board`: the delta
    baseline then is the position BEFORE that move, so a capture made by
    the played move itself counts too (Qxf7+ Kxf7 is a net loss of 8, not
    9), and the played move's victim is included in `captured`.
    """
    facts: list[Fact] = []
    facts.append(
        Fact(
            kind="material_balance",
            side=chess.WHITE,
            data={"white_minus_black": balance(board, chess.WHITE) - balance(board, chess.BLACK)},
        )
    )
    if line is None or not line.moves:
        return facts

    base = board if before is None else before
    start_white = balance(base, chess.WHITE)
    start_black = balance(base, chess.BLACK)

    walked = board.copy()
    captured: list[str] = []
    if before is not None and played is not None and before.is_capture(played):
        victim_sq = _victim_square(before, played)
        victim = before.piece_at(victim_sq)
        if victim is not None:
            captured.append(victim.symbol())
    plies = 0
    quiet = False
    for index, move in enumerate(line.moves):
        victim_sq = _victim_square(walked, move) if walked.is_capture(move) else None
        victim = walked.piece_at(victim_sq) if victim_sq is not None else None
        walked.push(move)
        plies = index + 1
        if victim is not None:
            captured.append(victim.symbol())
        next_is_capture = index + 1 < len(line.moves) and walked.is_capture(line.moves[index + 1])
        if not next_is_capture and _is_quiet(walked):
            quiet = True
            break

    delta = (balance(walked, chess.WHITE) - balance(walked, chess.BLACK)) - (start_white - start_black)
    if delta != 0 or captured:
        # delta == 0 (an equal trade) never renders win/lose: templates.py
        # reroutes it to the material_change_equal sentence, where side is
        # unused; WHITE is just a stable placeholder
        winner = chess.WHITE if delta > 0 else chess.BLACK
        # the evidence is replayable from data["replay_fen"] (the PRE-move
        # position): the played move comes first (its capture is part of
        # the delta), then the line prefix that reaches the quiet position
        evidence = ([played] if played is not None else []) + list(line.moves[:plies])
        facts.append(
            Fact(
                kind="material_change",
                side=winner,
                pieces=captured,
                evidence=evidence,
                data={
                    "delta_white_minus_black": delta,
                    "captured": captured,
                    "quiet": quiet,
                    "plies": plies,
                    "equal": delta == 0,  # an equal trade: never "win/lose 0"
                    "replay_fen": base.fen(),
                },
            )
        )
    return facts
