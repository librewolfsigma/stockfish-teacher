"""Answer "why not <move>?" and "what does the opponent threaten?".

Both are single questions, so they analyse deeply (config.DEEP_TIME_S /
DEEP_MULTI_PV) instead of using the fast review limits.  Every sentence is
rendered from verified Facts; nothing is free-form.
"""
from __future__ import annotations

import chess

from config import DEEP_MULTI_PV, DEEP_TIME_S
from .cache import AnalysisCache
from .classify import classify_move, line_win_percent
from .engine import Engine
from .explain import analyse_cached
from .features import DANGER_KINDS, collect_facts, sort_facts
from .templates import BETTER, render_fact
from .types import Analysis, Fact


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


def _danger_sentences(facts: list[Fact], perspective: chess.Color, limit: int = 2) -> list[str]:
    dangers = sort_facts(f for f in facts if f.kind in DANGER_KINDS and f.side == perspective)
    return [render_fact(f, perspective) for f in dangers[:limit]]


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

    if best_move is not None and move == best_move:
        facts_before = collect_facts(board)
        reason = _best_reason(engine, cache, board, move, color, facts_before)
        return BETTER.format(best_san=san, reason=reason)

    board.push(move)
    after = _analyse_position(engine, cache, board)
    classification = classify_move(move, best_line, after.lines[0], color,
                                   board_after=board)
    facts_after = collect_facts(board, line=after.lines[0])

    parts = [f"{san} would be a {classification.label}: "
             f"your win chance falls from {classification.win_pct_before:.0f}% "
             f"to {classification.win_pct_after:.0f}%."]
    refutation = after.lines[0]
    if refutation.moves:
        parts.append(f"Stockfish answers {board.variation_san(refutation.moves[:4])}.")
    parts += _danger_sentences(facts_after, color)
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
        reason = _best_reason(engine, cache, board, best_move, color, facts_before)
        parts.append(BETTER.format(best_san=best_san, reason=reason))
    return " ".join(parts)


def _best_reason(engine: Engine, cache: AnalysisCache | None,
                 board: chess.Board, move: chess.Move, color: chess.Color,
                 facts_before: list[Fact]) -> str:
    """Verified reason for the engine's choice, same logic as the reviewer."""
    opponent = not color
    for fact in facts_before:
        if fact.kind == "mate_in_1" and fact.side == color and fact.data["uci"] == move.uci():
            return f"it mates in one ({fact.data['san']})"
    if board.is_capture(move):
        target = chess.square_name(move.to_square)
        for fact in facts_before:
            if (fact.kind == "hanging" and fact.side == opponent
                    and fact.data["square"] == target):
                return f"it wins the {fact.data['piece']} on {target}, which is hanging"
    threats = [f for f in facts_before if f.kind == "mate_threat" and f.side == opponent]
    if threats:
        after = board.copy()
        after.push(move)
        if not any(f.kind == "mate_threat" for f in collect_facts(after)):
            return f"it stops {threats[0].data['san']}"
    win_pct = line_win_percent(_analysis_line(engine, cache, board, move), color)
    return f"it is the engine's top choice (win chance {win_pct:.0f}%)"


def _analysis_line(engine: Engine, cache: AnalysisCache | None,
                   board: chess.Board, move: chess.Move):
    """Best line after playing `move` (used only for the fallback reason)."""
    probe = board.copy()
    probe.push(move)
    analysis = _analyse_position(engine, cache, probe)
    return analysis.lines[0]


def threats(fen: str, engine: Engine, cache: AnalysisCache | None = None) -> str:
    """What does the opponent threaten right now?  Pass first, then see."""
    board = chess.Board(fen)
    color = board.turn
    if board.is_game_over():
        return "The game is over in this position."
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
