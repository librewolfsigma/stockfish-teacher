"""Progressive hints: 1 = theme, 2 = piece or area, 3 = the move.

Theme words follow the Lichess puzzle-theme vocabulary (fork, hanging piece,
skewer, discovered attack, back-rank mate...).  A hint only names facts the
detectors verified on the position.
"""
from __future__ import annotations

import chess

from .config import HINT_TIME_S
from .cache import AnalysisCache
from .engine import Engine
from .explain import analyse_cached, causal_squares, fact_is_causal
from .features import DANGER_KINDS, collect_facts, sort_facts
from .types import Fact

THEME_WORDS = {
    "mate_in_1": "mate in one",
    "mate_threat": "defending against mate",
    "hanging": "a hanging piece",
    "trapped": "a trapped piece",
    "fork": "a fork",
    "skewer": "a skewer",
    "discovered_attack": "a discovered attack",
    "pin_absolute": "a pin",
    "pin_relative": "a pin",
    "back_rank_weakness": "the back rank",
    "missing_pawn_shield": "the pawn shield",
    "open_file_near_king": "an open file",
    "passed_pawn": "a passed pawn",
    "isolated_pawn": "an isolated pawn",
    "doubled_pawns": "doubled pawns",
    "material_change": "winning material",
}

# Facts about OWN pieces/tactics that matter to the side to move, beyond the
# pure dangers (which DANGER_KINDS already covers).
OWN_INTERESTING = {"fork", "mate_in_1", "passed_pawn", "trapped"}


def _choose_fact(board: chess.Board) -> Fact | None:
    """The most instructive verified fact for the side to move."""
    facts = collect_facts(board)
    mover = board.turn
    relevant: list[Fact] = []
    for fact in facts:
        if fact.side == mover:
            if fact.kind in DANGER_KINDS or fact.kind in OWN_INTERESTING:
                relevant.append(fact)
        elif fact.kind == "hanging":  # enemy piece hanging: an opportunity
            relevant.append(fact)
    return sort_facts(relevant)[0] if relevant else None


def _fact_for_best_move(board: chess.Board, line) -> Fact | None:
    """The most instructive fact the ENGINE'S best move actually uses.

    Levels 1-2 once named whatever the static detectors saw first, which
    can point at a square the engine's move never touches (hanging d5
    while the engine plays h5).  Here the same selection runs over facts
    that pass the shared causality rule for the best move and its reply,
    so the hint describes the motif the engine would exploit.  None when
    no causal fact qualifies (the caller falls back to the static pick)."""
    if not line.moves:
        return None
    best = line.moves[0]
    reply = line.moves[1] if len(line.moves) > 1 else None
    relevant = causal_squares(best, reply)
    mover = board.turn
    candidates: list[Fact] = []
    for fact in collect_facts(board):
        if not fact_is_causal(fact, relevant):
            continue
        if fact.side == mover:
            if fact.kind in DANGER_KINDS or fact.kind in OWN_INTERESTING:
                candidates.append(fact)
        elif fact.kind == "hanging":
            candidates.append(fact)
    return sort_facts(candidates)[0] if candidates else None


def hint(fen: str, level: int, engine: Engine, cache: AnalysisCache | None = None) -> str:
    """Return hint level 1 (theme), 2 (piece or area) or 3 (the move).

    One engine call backs all three levels; 1 and 2 describe the best
    move's verified consequences, not static board noise."""
    if level not in (1, 2, 3):
        raise ValueError("hint level must be 1, 2 or 3")
    board = chess.Board(fen)
    if board.is_game_over():
        return "The game is over in this position."
    if not board.is_valid():
        # levels 1-2 now reach the engine; a kingless/impossible FEN made
        # Stockfish die (exit 1) instead of answering -- fail honestly
        return "Invalid position (missing king or impossible material)."
    analysis = analyse_cached(engine, cache, board, time_s=HINT_TIME_S)
    line = analysis.lines[0]
    if not line.moves:
        return "The engine has no move to suggest."
    fact = _fact_for_best_move(board, line) or _choose_fact(board)
    if level == 1:
        theme = THEME_WORDS.get(fact.kind, fact.kind) if fact else "general technique"
        return f"Theme: {theme}."
    if level == 2:
        if fact is None:
            return "No concrete tactic found; improve your worst-placed piece."
        names = [chess.square_name(sq) for sq in fact.squares[:3]]
        if not names and fact.data.get("uci"):
            names = [fact.data["uci"][2:4]]  # the mating move's target square
        if not names and fact.data.get("square"):
            names = [fact.data["square"]]
        area = ", ".join(names) or "?"
        return f"It involves {THEME_WORDS.get(fact.kind, fact.kind)} on squares {area}."
    # level 3: the move itself (reuses the same analysis object)
    san = board.san(line.moves[0])
    if line.mate is not None:
        return f"Play {san} — it forces mate."
    return f"Play {san}."
