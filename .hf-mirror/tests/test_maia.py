"""Maia opponent tests: lc0 + maia weights, play via `go nodes 1`.

Skips with a clear message when lc0 or the weights file is not installed,
so the suite still passes on machines without the optional Maia stack.
"""
from __future__ import annotations

import chess
import hashlib
import pytest

from teacher.config import MAIA_WEIGHTS_SHA256
from teacher.maia import (
    Lc0NotFoundError,
    MaiaEngine,
    MaiaWeightsChecksumError,
    find_lc0,
    find_maia_weights,
    verify_maia_weights,
    weights_elo,
)
from teacher.play import play_game


@pytest.fixture(scope="session")
def maia() -> MaiaEngine:
    try:
        find_lc0()
        find_maia_weights(1500)
    except FileNotFoundError as exc:
        pytest.skip(f"Maia stack not available: {exc}")
    with MaiaEngine(elo=1500) as engine:
        yield engine


def test_find_lc0_error_message(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LC0_PATH", raising=False)
    monkeypatch.setenv("PATH", "")
    with pytest.raises(Lc0NotFoundError) as excinfo:
        find_lc0()
    assert "LC0_PATH" in str(excinfo.value)


def test_weights_elo_parsing() -> None:
    assert weights_elo("weights/maia-1500.pb.gz") == 1500
    assert weights_elo("maia-1900.pb.gz") == 1900
    assert weights_elo("something.pb.gz") is None


def test_find_maia_weights_env(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    # any existing file counts (the real weights are checked by the maia fixture)
    fake = tmp_path / "maia-1500.pb.gz"
    fake.write_bytes(b"x")
    monkeypatch.setenv("MAIA_WEIGHTS", str(fake))
    assert find_maia_weights(1500) == str(fake)


def test_verify_maia_weights_accepts_matching_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    monkeypatch.setitem(MAIA_WEIGHTS_SHA256, 1500, hashlib.sha256(b"weights bytes").hexdigest())
    fake = tmp_path / "maia-1500.pb.gz"
    fake.write_bytes(b"weights bytes")
    verify_maia_weights(str(fake), 1500)  # must not raise


def test_verify_maia_weights_rejects_corruption(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    monkeypatch.setitem(MAIA_WEIGHTS_SHA256, 1500, "a" * 64)
    fake = tmp_path / "maia-1500.pb.gz"
    fake.write_bytes(b"corrupted")
    with pytest.raises(MaiaWeightsChecksumError) as excinfo:
        verify_maia_weights(str(fake), 1500)
    assert "checksum mismatch" in str(excinfo.value)
    assert "download_maia.sh" in str(excinfo.value)


def test_verify_maia_weights_ignores_unknown_elo(tmp_path) -> None:
    fake = tmp_path / "maia-9999.pb.gz"
    fake.write_bytes(b"custom training net")
    verify_maia_weights(str(fake), 9999)  # unknown Elo: cannot verify, must not raise


def test_maia_plays_a_legal_move(maia: MaiaEngine) -> None:
    move = maia.best_move(chess.Board())
    assert move in chess.Board().legal_moves


def test_maia_engine_is_play_only(maia: MaiaEngine) -> None:
    with pytest.raises(RuntimeError):
        maia.analyse(chess.Board(), depth=1)


def test_full_game_vs_maia_with_comments(maia: MaiaEngine) -> None:
    events: list[tuple[str, dict]] = []

    def player(board: chess.Board) -> chess.Move:
        return next(iter(board.legal_moves))

    game = play_game(
        player_color=chess.WHITE,
        player_move=player,
        max_plies=6,
        opponent="maia",
        elo=1500,
        comment=True,
        on_event=lambda kind, info: events.append((kind, info)),
    )
    assert len(list(game.mainline_moves())) == 6
    comments = [info["comment"] for kind, info in events if kind == "opponent_move"]
    assert len(comments) == 3 and all(comments)
    # every comment carries a quality label in parentheses (win%-based)
    assert all("(" in c and ")" in c for c in comments)
    assert "{" not in "".join(comments) and "None" not in "".join(comments)
