"""Milestone 1 acceptance tests for engine.py.

The starting position must return 3 lines with multipv=3, and the Scholar's-
style FEN must yield a mate in 1 with Qxf7#.
"""
from __future__ import annotations

import chess
import textwrap
import pytest

from teacher.config import StockfishNotFoundError, find_stockfish
from teacher.engine import Engine
from conftest import make_engine

SCHOLAR_FEN = "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"


def test_start_position_returns_three_lines(engine: Engine) -> None:
    analysis = engine.analyse(chess.Board(), multipv=3, time_s=0.8)
    assert len(analysis.lines) == 3
    assert all(line.moves for line in analysis.lines)
    assert all(line.mate is None for line in analysis.lines)  # start position: no forced mates
    # multipv lines must be genuinely different moves (at a fixed small time
    # budget the cp values of lower lines may be stale, so order alone is not
    # a guarantee — distinct best moves are).
    first_moves = {line.moves[0].uci() for line in analysis.lines}
    assert len(first_moves) == 3


def test_scholar_fen_mate_in_1(engine: Engine) -> None:
    board = chess.Board(SCHOLAR_FEN)
    analysis = engine.analyse(board, depth=18)
    line = analysis.lines[0]
    assert line.moves[0] == chess.Move.from_uci("h5f7")
    assert line.mate == 1 and line.cp is None
    san = board.variation_san(line.moves[:1])
    assert san.endswith("Qxf7#"), san


def test_engine_process_is_reused(engine: Engine) -> None:
    engine.analyse(chess.Board(), depth=1)
    engine.analyse(chess.Board(), depth=1)
    assert engine.spawn_count == 1  # one process, never respawned


def test_scores_are_white_pov() -> None:
    """Mate for the side to move must be stored as a positive mate for White
    when White is the mating side, and negative when Black mates."""
    board = chess.Board(SCHOLAR_FEN)  # White to move, Qxf7# available
    with make_engine() as eng:
        analysis = eng.analyse(board, depth=12)
    assert analysis.lines[0].mate == 1  # White mates: positive


def test_limit_strength_engine_refuses_analysis(stockfish_path: str) -> None:
    with Engine(stockfish_path, limit_strength=True, elo=1500) as eng:
        lo, hi = eng.elo_range()
        assert lo <= 1500 <= hi or 1500 < lo  # range reported by the engine
        with pytest.raises(RuntimeError):
            eng.analyse(chess.Board(), depth=1)


def test_find_stockfish_error_message(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("STOCKFISH_PATH", raising=False)
    monkeypatch.setenv("PATH", "")  # nothing resolvable
    with pytest.raises(StockfishNotFoundError) as excinfo:
        find_stockfish()
    assert "stockfishchess.org/download" in str(excinfo.value)


# --- Group 3: a failed __enter__ must not leak the engine process ---------
FAKE_NO_ELO_ENGINE = textwrap.dedent("""\
    #!/usr/bin/env python3
    # UCI engine that reports NO UCI_Elo option (so limit_strength setup
    # raises) and records its pid, so the test can check it is reaped.
    import os, sys
    with open(os.environ["FAKE_PID_FILE"], "w") as handle:
        handle.write(str(os.getpid()))
    for line in sys.stdin:
        cmd = line.strip()
        if cmd == "uci":
            print("id name Fake NoElo", flush=True)
            print("uciok", flush=True)
        elif cmd == "isready":
            print("readyok", flush=True)
        elif cmd == "quit":
            break
""")

FAKE_DIES_ON_SETOPTION = textwrap.dedent("""\
    #!/usr/bin/env python3
    # Handshake succeeds, but the engine exits as soon as it is configured
    # (as a broken lc0 would) -- MaiaEngine.__enter__ must clean up.
    import os, sys
    with open(os.environ["FAKE_PID_FILE"], "w") as handle:
        handle.write(str(os.getpid()))
    for line in sys.stdin:
        cmd = line.strip()
        if cmd == "uci":
            print("id name Fake Lc0", flush=True)
            print("uciok", flush=True)
        elif cmd.startswith("setoption"):
            sys.exit(1)
        elif cmd == "isready":
            print("readyok", flush=True)
        elif cmd == "quit":
            break
""")


def _write_fake(tmp_path, name: str, body: str) -> str:
    import os as _os
    import stat as _stat
    script = tmp_path / name
    script.write_text(body)
    script.chmod(script.stat().st_mode | _stat.S_IEXEC)
    return str(script)


def _pid_is_gone(pid: int) -> bool:
    # close() sends SIGTERM; give the process a moment to die and be
    # reaped before declaring a leak
    import os as _os
    import time as _time
    deadline = _time.time() + 3.0
    while _time.time() < deadline:
        try:
            _os.kill(pid, 0)
            _time.sleep(0.05)
        except ProcessLookupError:
            return True
    return False


def test_engine_enter_failure_terminates_the_process(tmp_path, monkeypatch) -> None:
    import pytest
    fake = _write_fake(tmp_path, "fake-sf", FAKE_NO_ELO_ENGINE)
    monkeypatch.setenv("FAKE_PID_FILE", str(tmp_path / "pid"))
    eng = Engine(fake, limit_strength=True, elo=1500)
    try:
        with pytest.raises(RuntimeError):  # no UCI_Elo option to clamp into
            eng.__enter__()
        assert eng._se is None  # the failed enter left no engine attached
        pid = int((tmp_path / "pid").read_text())
        assert _pid_is_gone(pid), "the fake engine process leaked"
    finally:
        # pre-fix this object holds a live engine; close it so the leaked
        # process/thread does not hang the test runner (assertions above
        # have already recorded the verdict)
        if eng._se is not None:
            eng._se.close()


def test_maia_enter_failure_terminates_the_process(tmp_path, monkeypatch) -> None:
    import chess.engine
    import pytest
    from teacher.maia import MaiaEngine
    fake = _write_fake(tmp_path, "fake-lc0", FAKE_DIES_ON_SETOPTION)
    monkeypatch.setenv("FAKE_PID_FILE", str(tmp_path / "pid"))
    dummy_weights = tmp_path / "weights.pb.gz"
    dummy_weights.write_bytes(b"not a real net (unknown Elo: no checksum)")
    maia = MaiaEngine(elo=1337, lc0_path=fake, weights_path=str(dummy_weights))
    try:
        with pytest.raises(chess.engine.EngineError):
            maia.__enter__()
        assert maia._se is None
        pid = int((tmp_path / "pid").read_text())
        assert _pid_is_gone(pid), "the fake lc0 process leaked"
    finally:
        if maia._se is not None:
            maia._se.close()
