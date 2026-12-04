"""Blunder drills from YOUR reviewed games.

Replay the position right before your mistake, find the engine-approved
improvement yourself, and get the verified explanation when you miss it.
The interactive input/output is injected (reply/say callables) so the
session logic is testable headless and the CLI stays a thin wrapper.

Every drill's "better move" is the engine's own best move from the review
(that is why drilling runs on a reviewed PGN, not raw games).
"""
from __future__ import annotations

import chess
from dataclasses import dataclass

from .explain import ReviewEntry

QUIT_WORDS = {"q", "quit", "exit"}
SKIP_WORDS = {"s", "skip"}


@dataclass
class Drill:
    """One weak move to replay, plus the engine's improvement."""

    fen_before: str
    san: str
    label: str
    best_san: str | None
    best_uci: str | None
    explanation: str
    move_number: int
    is_black: bool


def build_drills(
    entries: list[ReviewEntry],
    labels: tuple[str, ...] = ("blunder",),
) -> list[Drill]:
    """Drills for the weak moves with the requested labels, in game order."""
    drills: list[Drill] = []
    for entry in entries:
        if entry.classification.label not in labels:
            continue
        board = chess.Board(entry.fen_before)
        best = (entry.best_line_before.moves[0]
                if entry.best_line_before and entry.best_line_before.moves
                else None)
        if best is None:
            continue  # nothing to drill towards: the review had no best line
        drills.append(Drill(
            fen_before=entry.fen_before,
            san=entry.san,
            label=entry.classification.label,
            best_san=board.san(best) if best is not None else None,
            best_uci=best.uci() if best is not None else None,
            explanation=entry.what_happened[0] if entry.what_happened else "",
            move_number=entry.move_number,
            is_black=entry.is_black,
        ))
    return drills


def ask_once(drill: Drill, reply_text: str) -> tuple[bool, str]:
    """Check one answer; (correct, feedback).  Unparsable input is a retry,
    not a verdict."""
    board = chess.Board(drill.fen_before)
    move: chess.Move | None = None
    try:
        move = board.parse_san(reply_text)
    except ValueError:
        try:
            candidate = chess.Move.from_uci(reply_text)
            if board.is_legal(candidate):
                move = candidate
        except ValueError:
            move = None
    if move is None:
        return False, (f"could not parse {reply_text!r} as a legal move in "
                       "this position; enter SAN like Nf3 (or 'skip')")
    if drill.best_uci is None:
        return False, "no engine best move was stored for this drill"
    if move.uci() == drill.best_uci:
        return True, f"Correct -- {drill.best_san} is what the engine prefers."
    return False, (f"Not this one. Better: {drill.best_san} -- "
                   f"{drill.explanation}".rstrip())


def run_session(
    drills: list[Drill],
    reply=input,
    say=print,
) -> str:
    """Run the drills interactively; returns "correct/asked"."""
    if not drills:
        say("no drills: no matching weak moves in these games")
        return "0/0"
    correct = asked = 0
    for index, drill in enumerate(drills, start=1):
        dots = "..." if drill.is_black else "."
        say(f"drill {index}/{len(drills)}: your move "
            f"{drill.move_number}{dots} {drill.san} was a {drill.label}")
        say(f"  position (FEN): {drill.fen_before}")
        say("  find the better move (SAN), 'skip' to pass, 'q' to quit:")
        while True:
            text = reply().strip()
            if text.lower() in QUIT_WORDS:
                return f"{correct}/{asked}"
            if text.lower() in SKIP_WORDS:
                break
            asked += 1
            is_correct, feedback = ask_once(drill, text)
            say(feedback)
            if is_correct:
                correct += 1
                break
    return f"{correct}/{asked}"
