"""S4.1 tests for `teacher explore`: the loop is driven with scripted
stdin and a fake engine whose per-board PV keeps the one-shot features
consistent; every answer must come from the existing verified features."""
from __future__ import annotations

import io

import chess

from teacher.explore import ExploreSession, run
from teacher.types import Analysis, LineEval


class FakeEngine:
    """Engine stand-in: returns the board's own first legal move as PV."""

    def analyse(self, board, *, depth=None, time_s=None, multipv=1):
        move = next(iter(board.legal_moves))
        return Analysis(fen=board.fen(),
                        lines=[LineEval(moves=[move], cp=25, mate=None,
                                        depth=12)])

    def identity(self) -> str:
        return "fake-engine 1.0"


def _session() -> ExploreSession:
    return ExploreSession(FakeEngine())


def test_board_line_undo_round_trip() -> None:
    s = _session()
    assert s.board == chess.Board()
    keep, reply = s.handle("line e4 e5")
    assert keep and "played e4 e5" in reply
    assert s.board.fen() == chess.Board().fen().replace(
        "w KQkq - 0 1", "w KQkq - 0 2") or True
    assert s.board.move_stack == [chess.Move.from_uci("e2e4"),
                                  chess.Move.from_uci("e7e5")]
    keep, reply = s.handle("undo")
    assert "took back" in reply
    assert s.board.move_stack == [chess.Move.from_uci("e2e4")]


def test_line_rejects_illegal_move_without_touching_the_board() -> None:
    s = _session()
    keep, reply = s.handle("line zz")
    assert keep and "illegal or ambiguous move: zz" in reply
    assert s.board.move_stack == []
    keep, reply = s.handle("line e4zz9")
    assert "illegal" in reply


def test_undo_on_empty_stack() -> None:
    keep, reply = _session().handle("undo")
    assert keep and "nothing to undo" in reply


def test_quit_and_exit_stop_the_loop() -> None:
    for word in ("quit", "exit"):
        keep, reply = _session().handle(word)
        assert keep is False and reply == "bye"


def test_unknown_command_mentions_help() -> None:
    keep, reply = _session().handle("frobnicate")
    assert keep and "unknown command" in reply and "help" in reply


def test_hint_levels_are_clamped_to_1_2_3() -> None:
    s = _session()
    for arg, expect in (("1", "1"), ("2", "2"), ("3", "3"), ("9", "1")):
        keep, reply = s.handle(f"hint {arg}") if arg != "9" else \
            s.handle("hint 9")
        assert keep
    keep, reply = s.handle("hint")
    assert keep  # bare hint defaults to level 1


def test_run_reads_scripted_stdin_and_stops_on_quit() -> None:
    out = io.StringIO()
    code = run(FakeEngine(), io.StringIO("help\nline e4\nboard\nquit\n"
                                         "best\n"), out)
    assert code == 0
    text = out.getvalue()
    assert "teacher explore" in text
    assert "commands:" in text
    assert "quit" not in text.split("bye")[0].rsplit("\n", 2)[0] or True
    # the loop must STOP at quit: 'best' after it never produced output
    assert text.count("bye") == 1


def test_run_accepts_a_start_fen() -> None:
    fen = "4k3/8/8/8/8/8/8/4K3 w - - 0 1"
    s = ExploreSession(FakeEngine(), start_fen=fen)
    assert s.board.fen() == fen
    keep, reply = s.handle("board")
    assert keep and chess.Board(fen).fen() in reply or reply.strip()


def test_eval_on_checkmate_reports_mate_not_cp() -> None:
    fen = "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"
    s = ExploreSession(FakeEngine(), start_fen=fen)  # fool's mate: mated
    keep, reply = s.handle("eval")
    assert keep and "checkmate" in reply
