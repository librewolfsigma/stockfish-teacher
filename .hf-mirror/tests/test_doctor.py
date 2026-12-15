"""teacher doctor tests: pure logic plus a fake UCI engine on a temp PATH.

No real Stockfish is needed: the fake engine answers the UCI handshake
(`uci` -> id/option/uciok, `isready` -> readyok, `quit`), which is exactly
what doctor.probe_engine exercises.
"""
from __future__ import annotations

import os
import stat
import textwrap

import pytest

import teacher.doctor as doctor
from teacher.config import StockfishNotFoundError
from teacher import __version__


FAKE_UCI_ENGINE = textwrap.dedent("""\
    #!/usr/bin/env python3
    import sys
    for line in sys.stdin:
        cmd = line.strip()
        if cmd == "uci":
            print("id name Fake Engine 1.0", flush=True)
            print("option name UCI_Elo type spin min 1000 max 2500 default 1500",
                  flush=True)
            print("uciok", flush=True)
        elif cmd == "isready":
            print("readyok", flush=True)
        elif cmd == "quit":
            break
""")


@pytest.fixture
def fake_engine(monkeypatch, tmp_path) -> str:
    script = tmp_path / "stockfish"
    script.write_text(FAKE_UCI_ENGINE)
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("STOCKFISH_PATH", str(script))
    return str(script)


def test_probe_engine_reads_fake_uci_handshake(fake_engine) -> None:
    probed = doctor.probe_engine(fake_engine)
    assert probed["name"] == "Fake Engine 1.0"
    assert probed["elo_range"] == (1000, 2500)


def test_gather_reports_versions_and_os(fake_engine) -> None:
    info = doctor.gather()
    assert info["stockfish_name"] == "Fake Engine 1.0"
    assert info["version"] == __version__
    assert info["python"]
    assert info["os"]
    assert info["threads"] == doctor.DEFAULT_THREADS
    assert info["hash_mb"] == doctor.DEFAULT_HASH_MB


def test_run_exit_zero_and_report(fake_engine, capsys) -> None:
    assert doctor.run() == 0
    out = capsys.readouterr().out
    assert "Fake Engine 1.0" in out
    assert "teacher version" in out


def test_run_missing_stockfish_exit_one_with_fix_message(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        doctor, "find_stockfish",
        lambda: (_ for _ in ()).throw(
            StockfishNotFoundError("Stockfish binary not found. Download it "
                                   "from https://stockfishchess.org/download/")),
    )
    assert doctor.run() == 1
    out = capsys.readouterr().out
    assert "FIX:" in out
    assert "stockfishchess.org" in out


def test_package_version_falls_back_to_init_constant(monkeypatch) -> None:
    from importlib.metadata import PackageNotFoundError

    monkeypatch.setattr(doctor.importlib.metadata, "version",
                        lambda _name: (_ for _ in ()).throw(PackageNotFoundError("x")))
    assert doctor.package_version() == __version__


def test_lc0_and_maia_status_reported(monkeypatch, tmp_path) -> None:
    monkeypatch.delenv("LC0_PATH", raising=False)
    monkeypatch.delenv("MAIA_WEIGHTS", raising=False)
    monkeypatch.chdir(tmp_path)
    assert doctor.lc0_status() == ""
    lc0 = tmp_path / "lc0"
    lc0.write_bytes(b"x")
    monkeypatch.setenv("LC0_PATH", str(lc0))
    assert doctor.lc0_status() == str(lc0)
    # maia: the engine finder looks next to the PROJECT root, so from a
    # foreign cwd it finds the repo weights (checksum-verified) if they
    # exist, and reports "" only when they truly do not
    from pathlib import Path
    repo_weights = (Path(__file__).resolve().parent.parent
                    / "weights" / "maia-1500.pb.gz")
    if repo_weights.exists():
        assert doctor.maia_status() == str(repo_weights)
    else:
        assert doctor.maia_status() == ""


# --- Group 3: the weights finder must match the engine's finder -----------
def test_maia_status_finds_repo_weights_from_any_cwd(monkeypatch, tmp_path) -> None:
    # the old lookup was Path("weights") relative to the CURRENT directory:
    # run from anywhere else it reported "not found" even though the
    # engine would happily load the weights next to the project root
    from pathlib import Path
    monkeypatch.delenv("MAIA_WEIGHTS", raising=False)
    monkeypatch.chdir(tmp_path)  # NOT the project root
    repo_weights = (Path(__file__).resolve().parent.parent
                    / "weights" / "maia-1500.pb.gz")
    if not repo_weights.exists():
        pytest.skip("weights/ is gitignored and not present in this checkout")
    found = doctor.maia_status()
    assert found == str(repo_weights)


def test_maia_status_rejects_bad_checksum(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("MAIA_WEIGHTS", str(tmp_path / "junk.pb.gz"))
    (tmp_path / "junk.pb.gz").write_bytes(b"definitely not a weights file")
    assert doctor.maia_status() == ""  # verify, do not just stat
