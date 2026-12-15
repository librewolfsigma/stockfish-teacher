"""Answer "why not <move>?" and "what does the opponent threaten?".

Both are single questions, so they analyse deeply (teacher.config.DEEP_TIME_S /
DEEP_MULTI_PV) instead of using the fast review limits.  Every sentence is
rendered from verified Facts; nothing is free-form.
"""
from __future__ import annotations

import chess

from .config import DEEP_MULTI_PV, DEEP_TIME_S
from .cache import AnalysisCache
from .classify import classify_move
from .engine import Engine
from .explain import (_best_move_reason, analyse_cached, causal_squares,
                      fact_is_causal)
from .features import DANGER_KINDS, collect_facts, sort_facts
from .features.positional import positional_reasons
from .templates import BETTER, render_fact, render_positional_reason
from .types import Analysis, Fact, LineEval


def _parse_move(board: chess.Board, move_str: str) -> chess.Move:
    """Accept SAN ("Nf3") or UCI ("g1f3"); raise ValueError otherwise."""
    try:
        return board.parse_san(move_str)
    except ValueError:
        move = chess.Move.from_uci(move_str)
        if move in board.legal_moves:
            return move
        raise ValueError(f"{move_str!r} is not a legal move in this position") from None


def _why_illegal(board: chess.Board, move_str: str) -> str:
    """Verified explanation for a legal-looking but illegal move."""
    try:
        move = chess.Move.from_uci(move_str)
    except chess.InvalidMoveError:
        # SAN input: find the intended pseudo-legal move by SAN match
        move = None
        for candidate in board.generate_pseudo_legal_moves():
            try:
                if board.san(candidate) == move_str:
                    move = candidate
                    break
            except Exception:
                continue
        if move is None:
            return f"{move_str!r} is not a move at all (expected SAN like Nf3 or UCI like g1f3)."
    color = board.turn
    from_square = move.from_square
    piece = board.piece_at(from_square)
    color_name = "White" if color else "Black"
    if piece is None or piece.color != color:
        return f"There is no {color_name.lower()} piece on {chess.square_name(from_square)}."
    checkers = list(board.checkers())
    if checkers and not board.is_pinned(color, from_square):
        checker = chess.square_name(checkers[0])
        return f"Your king is in check from {checker}; {move_str} does not deal with the check."
    if board.is_pinned(color, from_square) and move not in board.legal_moves:
        pinner_sq = next((a for a in board.attackers(not color, from_square)
                          if board.piece_at(a).piece_type in (chess.BISHOP, chess.ROOK, chess.QUEEN)), None)
        if pinner_sq is not None:
            return (f"The {chess.piece_name(piece.piece_type)} on {chess.square_name(from_square)} "
                    f"is pinned against your king by the piece on {chess.square_name(pinner_sq)}.")
    return f"{move_str} is not legal in this position (the piece cannot move there)."


def _analyse_position(engine: Engine, cache: AnalysisCache | None, board: chess.Board) -> Analysis:
    return analyse_cached(engine, cache, board, time_s=DEEP_TIME_S, depth=None, multipv=DEEP_MULTI_PV)


def _article(word: str) -> str:
    """"an" before a vowel sound (an inaccuracy), "a" otherwise."""
    return "an " if word[:1].lower() in "aeiou" else "a "


def _danger_sentences(facts: list[Fact], perspective: chess.Color,
                      limit: int = 2,
                      relevant: set[int] | None = None) -> list[str]:
    """Danger sentences for `perspective`.  When `relevant` is given (the
    why-not flow), only causally relevant dangers are quoted — the shared
    fact_is_causal rule, so a danger the asked move neither caused nor
    touched does not masquerade as a reason against the move.  The
    threats flow passes None: board-wide dangers ARE the answer there."""
    dangers = [f for f in facts if f.kind in DANGER_KINDS
               and f.side == perspective]
    if relevant is not None:
        dangers = [f for f in dangers if fact_is_causal(f, relevant)]
    ordered = sort_facts(dangers)
    return [render_fact(f, perspective) for f in ordered[:limit]]


def _asked_move_sentence(board: chess.Board, san: str, move: chess.Move) -> str | None:
    """What the asked move itself does, verified by the same pure detectors
    the Better line uses ("d6: it advances your passed pawn to d6.").
    None when no positional detector fires for it."""
    reasons = positional_reasons(board, move)[:2]
    if not reasons:
        return None
    joined = " and ".join(render_positional_reason(f) for f in reasons)
    return f"{san}: {joined}."


def why_not(fen: str, move_str: str, engine: Engine, cache: AnalysisCache | None = None) -> str:
    """Explain what would happen if `move_str` were played in `fen`."""
    board = chess.Board(fen)
    color = board.turn
    try:
        move = _parse_move(board, move_str)
    except ValueError:
        return _why_illegal(board, move_str)

    before = _analyse_position(engine, cache, board)
    best_line = before.lines[0]
    best_move = best_line.moves[0] if best_line.moves else None
    san = board.san(move)
    asked_sentence = _asked_move_sentence(board, san, move)

    if best_move is not None and move == best_move:
        facts_before = collect_facts(board)
        reason = _best_reason(board, move, color, facts_before, best_line)
        return BETTER.format(best_san=san, reason=reason)

    board.push(move)
    after = _analyse_position(engine, cache, board)
    classification = classify_move(move, best_line, after.lines[0], color,
                                   board_after=board)
    facts_after = collect_facts(board, line=after.lines[0])

    parts = [f"{san} would be {_article(classification.label)}"
             f"{classification.label}: "
             f"your win chance falls from {classification.win_pct_before:.0f}% "
             f"to {classification.win_pct_after:.0f}%."]
    if asked_sentence is not None:
        parts.append(asked_sentence)
    refutation = after.lines[0]
    if refutation.moves:
        parts.append(f"Stockfish answers {board.variation_san(refutation.moves[:4])}.")
    relevant = causal_squares(move, refutation.moves[0]
                              if refutation.moves else None)
    parts += _danger_sentences(facts_after, color, relevant=relevant)
    losing = [f for f in facts_after if f.kind == "material_change" and f.side != color]
    if losing:
        parts.append(render_fact(losing[0], color))
    if classification.missed_mate and best_line.mate is not None:
        parts.append(f"You had a forced mate in {abs(best_line.mate)} and would let it slip.")
    if classification.walked_into_mate and after.lines[0].mate is not None:
        parts.append(f"After it you get mated in {abs(after.lines[0].mate)}.")
    if best_move is not None:
        board.pop()
        best_san = board.san(best_move)
        facts_before = collect_facts(board)
        reason = _best_reason(board, best_move, color, facts_before, best_line)
        parts.append(BETTER.format(best_san=best_san, reason=reason))
    return " ".join(parts)


def _best_reason(board: chess.Board, move: chess.Move, color: chess.Color,
                 facts_before: list[Fact], best_line: LineEval) -> str:
    """Verified reason for the engine's choice — the same cascade the
    reviewer uses (mate, hanging win, mate stop, save, fork, attack)."""
    return _best_move_reason(board, move, color, facts_before, best_line)


def threats(fen: str, engine: Engine, cache: AnalysisCache | None = None) -> str:
    """What does the opponent threaten right now?  Pass first, then see."""
    board = chess.Board(fen)
    color = board.turn
    if board.is_game_over():
        return "The game is over in this position."
    if board.is_check():
        # The null-move pass below is meaningless from a check: the only
        # "threat" is the reply to the check itself, and features/tactics
        # guards the same way.  The engine tolerates a null move out of
        # check, but the answer would describe a fantasy position.
        return ("You are in check: address the check first.  The "
                "threats question assumes a quiet position.")
    passed = board.copy()
    passed.push(chess.Move.null())
    analysis = _analyse_position(engine, cache, passed)
    facts = collect_facts(passed, line=analysis.lines[0])
    parts: list[str] = []
    enemy_mates = [f for f in facts if f.kind == "mate_in_1" and f.side != color]
    mate_threats = [f for f in facts if f.kind == "mate_threat"]
    if enemy_mates:
        # in the passed position the mate shows up as mate_in_1 for the opponent
        parts.append(render_fact(enemy_mates[0], color))
    if mate_threats:
        parts.append(render_fact(mate_threats[0], color))
    if analysis.lines[0].moves:
        parts.append("If you do nothing, Stockfish plays "
                     f"{passed.variation_san(analysis.lines[0].moves[:4])}.")
    parts += _danger_sentences(facts, color)
    losing = [f for f in facts if f.kind == "material_change" and f.side != color]
    if losing:
        parts.append(render_fact(losing[0], color))
    if not parts:
        parts.append("No immediate threats found: the best line stays quiet.")
    return " ".join(parts)
