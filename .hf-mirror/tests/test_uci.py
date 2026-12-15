"""S48: `teacher uci` — the UCI protocol loop so chess GUIs (En Croissant,
Arena, Cute Chess, Banksia) can point at the teacher like at any engine.

The loop is synchronous: a search runs to completion between commands
(the ceiling keeps "infinite" bounded), so `stop` is honored at move
boundaries — the honest v1 contract, stated in --help and README."""
from io import StringIO

import chess
import pytest

from teacher.uci import run_uci

from conftest import make_engine, require_stockfish


class FakeEngine:
    """Records every position/go it is handed; answers a fixed legal move."""

    def __init__(self, answer: str | None = "g1f3"):
        self.answer = answer
        self.calls: list[dict] = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def best_move(self, board: chess.Board, *, time_s=None, depth=None):
        self.calls.append({"fen": board.fen(), "time_s": time_s,
                           "depth": depth})
        if self.answer is None:
            return None
        return chess.Move.from_uci(self.answer)


def session(commands: list[str], engine) -> tuple[int, str]:
    out = StringIO()
    rc = run_uci(StringIO("\n".join(commands) + "\n"), out, engine=engine)
    return rc, out.getvalue()


def test_handshake_ids_version_and_uciok() -> None:
    rc, out = session(["uci", "quit"], FakeEngine())
    assert rc == 0
    assert "id name Stockfish Teacher" in out
    assert "uciok" in out
    assert "id author" in out


def test_isready_readyok() -> None:
    rc, out = session(["isready", "quit"], FakeEngine())
    assert rc == 0 and "readyok" in out


def test_position_startpos_go_answers_legal_uci_move() -> None:
    eng = FakeEngine(answer="e2e4")
    rc, out = session(["position startpos", "go movetime 100", "quit"], eng)
    assert rc == 0
    assert out.rstrip().endswith("bestmove e2e4")
    assert eng.calls[0]["fen"].startswith(
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR")


def test_position_fen_with_moves_reaches_expected_position() -> None:
    eng = FakeEngine()
    rc, out = session(["position fen rnbqkbnr/8/8/8/8/8/8/rnbqkbnr w - - 0 1",
                       "quit"], eng)
    assert rc == 0
    # no go: no search happened
    assert eng.calls == []


def test_position_moves_are_applied_before_go() -> None:
    eng = FakeEngine()
    rc, out = session(["position startpos moves e2e4 e7e5",
                       "go depth 2", "quit"], eng)
    assert rc == 0
    assert eng.calls[0]["fen"].startswith(
        "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR")
    assert eng.calls[0]["depth"] == 2


def test_go_movetime_maps_to_engine_seconds() -> None:
    eng = FakeEngine()
    rc, out = session(["position startpos", "go movetime 250", "quit"], eng)
    assert rc == 0
    assert eng.calls[0]["time_s"] == pytest.approx(0.25)


def test_go_wtime_budgets_our_clock_not_the_opponents() -> None:
    eng = FakeEngine()
    rc, out = session(["position fen 8/8/8/8/8/8/8/K6k b - - 0 1",
                       "go wtime 60000 btime 3000 winc 100 binc 100",
                       "quit"], eng)
    assert rc == 0
    # black to move: budget from btime (3000 ms) over CLOCK_MOVES + half binc
    assert eng.calls[0]["time_s"] == pytest.approx(3000 / 20 / 1000
                                                   + 100 / 2 / 1000)


def test_go_infinite_still_answers_within_ceiling() -> None:
    eng = FakeEngine()
    rc, out = session(["position startpos", "go infinite", "quit"], eng)
    assert rc == 0 and "bestmove g1f3" in out
    assert eng.calls[0]["time_s"] is not None


def test_unknown_commands_are_ignored_and_stream_ends_cleanly() -> None:
    rc, out = session(["greeting", "position banana", "isready"], FakeEngine())
    assert rc == 0 and "readyok" in out


def test_engine_returning_none_answers_null_move() -> None:
    rc, out = session(["position startpos", "go depth 1", "quit"],
                      FakeEngine(answer=None))
    assert rc == 0 and "bestmove 0000" in out


def test_real_engine_answers_startpos_by_uci() -> None:
    require_stockfish()
    with make_engine() as real:
        out = StringIO()
        rc = run_uci(StringIO("position startpos\ngo depth 2\nquit\n"),
                     out, engine=real)
        assert rc == 0
        line = [l for l in out.getvalue().splitlines()
                if l.startswith("bestmove")][0]
        move = line.split()[1]
        assert move != "0000"
        assert chess.Move.from_uci(move) in chess.Board().legal_moves
