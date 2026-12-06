"""`teacher explore`: an offline interactive teaching loop.

Reads one command per line from stdin and answers with the SAME verified
features the one-shot commands use (bestmove, threats, hints, why-not) —
no new engine code.  Commands:

  best            engine's best move + eval
  eval            static evaluation of the position
  threats         what the opponent threatens
  hint [1|2|3]    progressive hint (theme / piece / move)
  why-not <san>   why a move is not the engine's choice
  line <san...>   play the SAN moves on the current board
  undo            take back the last move
  board           show the board
  help            command list
  quit            leave the loop (also: exit)
"""
from __future__ import annotations

import chess

from .cache import AnalysisCache
from .bestmove import bestmove_text
from .types import LineEval
from .why_not import threats, why_not
from .hints import hint

HELP = """commands: best | eval | threats | hint [1|2|3] |
why-not <san> | line <san...> | undo | board | help | quit"""

_EVAL_DEPTH = 12


def _eval_text(engine, board: chess.Board) -> str:
    if board.is_game_over():
        outcome = board.outcome()
        if outcome is None:
            return "game over (draw)"
        winner = outcome.winner
        return ("checkmate — White wins" if winner is chess.WHITE else
                "checkmate — Black wins" if winner is chess.BLACK else
                "game over (draw)")
    analysis = engine.analyse(board, depth=_EVAL_DEPTH)
    line = analysis.lines[0]
    if line.mate is not None:
        mate = line.mate  # White-POV (teacher convention)
        if mate == 0:
            return "checkmate on the board"
        side = "White" if mate > 0 else "Black"
        return f"forced mate for {side} in {abs(mate)}"
    cp = line.cp or 0
    who = "White" if cp >= 0 else "Black"
    return f"{cp:+d} cp (in centipawns, from {who}'s point of view)"


class ExploreSession:
    """One interactive session: a board plus the one-shot features."""

    def __init__(self, engine, start_fen: str | None = None,
                 cache: AnalysisCache | None = None) -> None:
        self.board = chess.Board(start_fen) if start_fen else chess.Board()
        self.engine = engine
        self.cache = cache if cache is not None else AnalysisCache()

    def handle(self, text: str) -> tuple[bool, str]:
        """(keep_going, reply) for one input line."""
        parts = text.strip().split()
        if not parts:
            return True, ""
        cmd, rest = parts[0].lower(), parts[1:]
        if cmd in ("quit", "exit"):
            return False, "bye"
        if cmd == "help":
            return True, HELP
        if cmd == "board":
            return True, str(self.board)
        if cmd == "best":
            return True, bestmove_text(self.engine, self.board.fen())
        if cmd == "eval":
            return True, _eval_text(self.engine, self.board)
        if cmd == "threats":
            return True, threats(self.board.fen(), self.engine, self.cache)
        if cmd == "hint":
            level = int(rest[0]) if rest and rest[0] in ("1", "2", "3") else 1
            return True, hint(self.board.fen(), level, self.engine,
                              self.cache)
        if cmd == "why-not":
            if not rest:
                return True, "usage: why-not <san>"
            return True, why_not(self.board.fen(), rest[0], self.engine,
                                 self.cache)
        if cmd == "line":
            if not rest:
                return True, "usage: line <san> [<san> ...]"
            probe = self.board.copy()
            for san in rest:
                try:
                    probe.push_san(san)
                except ValueError:
                    return True, f"illegal or ambiguous move: {san}"
            self.board = probe
            return True, f"played {' '.join(rest)}\n{self.board}"
        if cmd == "undo":
            if not self.board.move_stack:
                return True, "nothing to undo"
            self.board.pop()
            return True, "took back one move"
        return True, f"unknown command: {cmd} (try 'help')"


def run(engine, stdin, stdout, start_fen: str | None = None) -> int:
    """Read commands from `stdin`, write answers to `stdout`."""
    session = ExploreSession(engine, start_fen)
    stdout.write("teacher explore — type 'help' for commands\n")
    for line in stdin:
        keep, reply = session.handle(line)
        if reply:
            stdout.write(reply + "\n")
        stdout.flush()
        if not keep:
            break
    return 0
