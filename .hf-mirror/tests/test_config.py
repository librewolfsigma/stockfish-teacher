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


def test_env_var_accepts_exe_name_and_spaces(monkeypatch, tmp_path) -> None:
    # an explicit STOCKFISH_PATH must accept any existing file: ".exe" names
    # (Windows convention) and directories with spaces included
    spaced = tmp_path / "My Tools"
    spaced.mkdir()
    fake = spaced / "stockfish.exe"
    fake.write_bytes(b"#!")
    monkeypatch.setenv("STOCKFISH_PATH", str(fake))
    assert config.find_stockfish() == str(fake)


def test_path_lookup_in_directory_with_spaces(monkeypatch, tmp_path) -> None:
    name = "stockfish.exe" if os.name == "nt" else "stockfish"
    spaced = tmp_path / "My Tools"
    spaced.mkdir()
    fake = spaced / name
    fake.write_bytes(b"#!/bin/sh\n")
    if os.name != "nt":
        fake.chmod(0o755)
    monkeypatch.delenv("STOCKFISH_PATH", raising=False)
    monkeypatch.setenv("PATH", str(spaced))
    assert os.path.normcase(config.find_stockfish()) == os.path.normcase(str(fake))


def test_windows_pathext_lookup_faked_on_posix(monkeypatch, tmp_path) -> None:
    # Exercise shutil.which's Windows branch (PATHEXT-driven) everywhere, so
    # the stockfish.EXE-vs-.exe discovery path does not depend on the CI
    # Windows runner alone.  On Python 3.11+ the branch keys on
    # sys.platform == "win32" (not os.name) and splits PATHEXT on
    # os.pathsep, so the fake mirrors both details; PATHEXT is uppercased to
    # reproduce the real Windows PATHEXT casing that CI #12 tripped over.
    if os.name == "nt":
        pytest.skip("real Windows already covered by test_path_lookup")
    import shutil
    import sys
    import types

    spaced = tmp_path / "My Tools"
    spaced.mkdir()
    fake = spaced / "stockfish.exe"
    fake.write_bytes(b"#!/bin/sh\n")
    fake.chmod(0o755)
    monkeypatch.delenv("STOCKFISH_PATH", raising=False)
    # both branch keys are faked: shutil.which keyed on os.name in 3.11 and
    # on sys.platform == "win32" in 3.12+ (verified in the 3.12.16 source)
    monkeypatch.setattr(os, "name", "nt")
    monkeypatch.setattr(sys, "platform", "win32")
    # 3.12.x consults _winapi inside _win_path_needs_curdir (None on POSIX);
    # 3.11's shutil has no _winapi attribute at all, hence the hasattr guard
    if hasattr(shutil, "_winapi"):
        monkeypatch.setattr(
            shutil,
            "_winapi",
            types.SimpleNamespace(NeedCurrentDirectoryForExePath=lambda exe: True),
        )
    monkeypatch.setenv("PATH", str(spaced))
    monkeypatch.setenv("PATHEXT", os.pathsep.join([".EXE", ".exe"]))
    found = config.find_stockfish()
    # shutil.which returns the path spelled with the matched PATHEXT
    # suffix, so on a case-insensitive filesystem (macOS) the found name
    # may be stockfish.EXE for a file created as stockfish.exe — compare
    # file identity, not spelling (normcase is a no-op on POSIX)
    assert os.path.samefile(found, str(fake))


def test_env_var_case_insensitive_fallback(monkeypatch, tmp_path) -> None:
    # Windows builds ship stockfish.exe, but hand-unzipped archives are
    # seen as Stockfish.EXE / STOCKFISH.EXE; on a case-SENSITIVE
    # filesystem (Linux, case-sensitive APFS) a STOCKFISH_PATH spelled
    # with the wrong case must not die with "file does not exist" while
    # the binary sits right there: probe the parent directory for a
    # case-insensitive match before giving up (the S42 audit item).
    real = tmp_path / "Stockfish.EXE"
    real.write_bytes(b"binary")
    monkeypatch.setenv("STOCKFISH_PATH", str(tmp_path / "stockfish.exe"))
    assert os.path.samefile(config.find_stockfish(), real)


def test_env_var_case_fallback_is_not_a_guess(monkeypatch, tmp_path) -> None:
    # no case variant of the engine in the directory: the error still
    # raises -- the fallback never points at an unrelated file
    (tmp_path / "not-the-engine").write_bytes(b"x")
    monkeypatch.setenv("STOCKFISH_PATH", str(tmp_path / "stockfish.exe"))
    with pytest.raises(config.StockfishNotFoundError):
        config.find_stockfish()


def test_env_var_case_fallback_skips_directories(monkeypatch, tmp_path) -> None:
    # a DIRECTORY named like the engine must not be returned as the
    # binary (isfile guard)
    (tmp_path / "Stockfish.EXE").mkdir()
    monkeypatch.setenv("STOCKFISH_PATH", str(tmp_path / "stockfish.exe"))
    with pytest.raises(config.StockfishNotFoundError):
        config.find_stockfish()
