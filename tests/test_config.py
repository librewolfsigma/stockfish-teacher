"""find_stockfish discovery tests: the resolution order (STOCKFISH_PATH,
then PATH) must work on every supported platform.  Pure tests -- no engine
process is started."""
from __future__ import annotations

import os

import pytest

import teacher.config as config


def test_stockfish_path_env_var_wins(monkeypatch, tmp_path) -> None:
    fake = tmp_path / "stockfish"
    fake.write_bytes(b"#!/bin/sh\n")
    monkeypatch.setenv("STOCKFISH_PATH", str(fake))
    assert config.find_stockfish() == str(fake)


def test_stockfish_path_env_var_missing_binary_raises(monkeypatch) -> None:
    monkeypatch.setenv("STOCKFISH_PATH", "/no/such/place/stockfish")
    with pytest.raises(config.StockfishNotFoundError):
        config.find_stockfish()


def test_path_lookup(monkeypatch, tmp_path) -> None:
    # shutil.which needs PATHEXT on Windows: name the fake accordingly
    name = "stockfish.exe" if os.name == "nt" else "stockfish"
    fake = tmp_path / name
    fake.write_bytes(b"#!/bin/sh\n")
    if os.name != "nt":
        fake.chmod(0o755)
    monkeypatch.delenv("STOCKFISH_PATH", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    # shutil.which may return the extension with different casing on Windows
    # (PATHEXT is ".EXE"), so compare case-insensitively via normcase
    assert os.path.normcase(config.find_stockfish()) == os.path.normcase(str(fake))


def test_not_found_message_mentions_download(monkeypatch) -> None:
    monkeypatch.delenv("STOCKFISH_PATH", raising=False)
    monkeypatch.setattr(config.shutil, "which", lambda _: None)
    with pytest.raises(config.StockfishNotFoundError) as exc:
        config.find_stockfish()
    assert "stockfishchess.org" in str(exc.value)
