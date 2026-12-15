"""Branch/variation labeling — the designed semantics for sidelines.

A PGN sideline is a HYPOTHETICAL move: nobody played it.  Its label
therefore describes the quality of the CANDIDATE move in that position
(same thresholds, same verified-explanation machinery as the mainline),
never the player's record.  Variation plies never enter the player's
stats: summary, patterns, drill, accuracy and report stay mainline-only
by contract; only `review --variations` and the export comments see
them.  This is the honest replacement for the old "mainline-only review
is inherent" limitation.

Mechanics: each sideline root-to-leaf path is replayed as a synthetic
game (header-FEN setup + `add_line`), so `_review_game`'s whole
machinery — escalation guard, mate guards, verified sentences — runs
unmodified on the line.  Shared positions (the mainline prefix, trans-
positions) hit the analysis cache, so the branch point costs one extra
engine call, not a re-analysis.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import chess
import chess.pgn

from .engine import Engine
from .explain import ReviewEntry, _review_game


@dataclass
class VariationReview:
    """One sideline and its per-ply candidate-move review."""

    start_fen: str
    path: list[chess.Move]          # root -> leaf, through >=1 sideline
    branch_ply: int                 # index of the first non-mainline move
    entries: list[ReviewEntry] = field(default_factory=list)

    def branch_move_number(self) -> int:
        board = chess.Board(self.start_fen)
        for move in self.path[:self.branch_ply]:
            board.push(move)
        return board.fullmove_number


def _all_lines(node: chess.pgn.GameNode, path: list[chess.Move],
               out: list[list[chess.Move]]) -> None:
    """Every root-to-leaf path in the game's variation tree."""
    if not node.variations:
        if path:
            out.append(list(path))
        return
    for child in node.variations:
        path.append(child.move)
        _all_lines(child, path, out)
        path.pop()


def _branch_ply(path: list[chess.Move],
                mainline: list[chess.Move]) -> int | None:
    """Index of the first move that leaves the mainline (None if the
    path IS the mainline)."""
    for i, move in enumerate(path):
        if i >= len(mainline) or move != mainline[i]:
            return i
    return None


def enumerate_lines(
    game: chess.pgn.Game,
    cap: int = 8,
) -> list[tuple[int, list[chess.Move]]]:
    """Sideline paths as (branch_ply, path), earliest branches first,
    at most `cap` lines.  A game without sidelines yields []."""
    mainline = list(game.mainline_moves())
    lines: list[list[chess.Move]] = []
    _all_lines(game, [], lines)
    scored: list[tuple[int, list[chess.Move]]] = []
    for path in lines:
        bp = _branch_ply(path, mainline)
        if bp is not None:
            scored.append((bp, path))
    scored.sort(key=lambda pair: pair[0])
    return scored[:cap]


def review_line(
    path: list[chess.Move],
    start_fen: str,
    engine: Engine,
    cache,
    *,
    time_s: float,
    adaptive: bool = False,
    guard_on: bool = True,
    depth: int | None = None,
) -> list[ReviewEntry]:
    """Review one root-to-leaf path with the mainline machinery, by
    replaying it as a synthetic header-FEN game."""
    synthetic = chess.pgn.Game()
    if start_fen != chess.STARTING_FEN:
        synthetic.headers["SetUp"] = "1"
        synthetic.headers["FEN"] = start_fen
    synthetic.add_line(path)
    return _review_game(synthetic, engine, cache, time_s=time_s,
                        adaptive=adaptive, guard_on=guard_on, depth=depth)


def review_variations(
    game: chess.pgn.Game,
    engine: Engine,
    cache,
    *,
    time_s: float,
    adaptive: bool = False,
    guard_on: bool = True,
    depth: int | None = None,
    cap: int = 8,
) -> list[VariationReview]:
    """Review every capped sideline of one parsed game."""
    start_fen = game.board().fen()
    reviews: list[VariationReview] = []
    for bp, path in enumerate_lines(game, cap):
        try:
            entries = review_line(path, start_fen, engine, cache,
                                  time_s=time_s, adaptive=adaptive,
                                  guard_on=guard_on, depth=depth)
        except ValueError as exc:
            # a malformed PGN (parser errors produce impossible boards)
            # must not take the whole review down with it: skip THIS
            # line, say why, keep the mainline report
            import sys
            print(f"teacher: skipping an unreviewable variation "
                  f"({exc})", file=sys.stderr)
            continue
        reviews.append(VariationReview(start_fen=start_fen, path=path,
                                       branch_ply=bp, entries=entries))
    return reviews


def format_variation_reviews(reviews: list[VariationReview]) -> str:
    """Compact text section: one block per line, one row per ply."""
    if not reviews:
        return ""
    out = ["",
           "VARIATIONS — hypothetical moves, labeled as candidate quality; "
           "they are not the player's record"]
    for i, vr in enumerate(reviews, 1):
        board = chess.Board(vr.start_fen)
        try:
            san_line = board.variation_san(vr.path)
        except ValueError:
            san_line = " ".join(m.uci() for m in vr.path)
        out.append(f"  line {i} (branches at move "
                   f"{vr.branch_move_number()}): {san_line}")
        for entry in vr.entries:
            detail = entry.better or ""
            if not detail and entry.what_happened:
                detail = entry.what_happened[0]
            out.append("    " + entry.header() +
                       (f" — {detail}" if detail else ""))
    return "\n".join(out)
