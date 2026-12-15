"""teacher doctor: diagnose the installation in one command.

Prints package version, Stockfish path / version string / UCI_Elo range /
threads & hash, lc0 and Maia weights status, Python version and OS.  Exits 1
with a clear fix message when Stockfish is missing, so the failure mode is a
sentence instead of a traceback.
"""
from __future__ import annotations

import importlib.metadata
import os
import platform
import shutil
import sys
from pathlib import Path

import chess.engine

from .config import (
    DEFAULT_HASH_MB,
    DEFAULT_THREADS,
    MAIA_WEIGHTS_SHA256,
    STOCKFISH_DOWNLOAD_URL,
    StockfishNotFoundError,
    find_stockfish,
)


def package_version() -> str:
    """Installed distribution version; falls back to the in-tree constant."""
    try:
        return importlib.metadata.version("stockfish-teacher")
    except importlib.metadata.PackageNotFoundError:
        from . import __version__

        return __version__


def probe_engine(path: str) -> dict:
    """One UCI handshake: version string + UCI_Elo range, then quit."""
    se = chess.engine.SimpleEngine.popen_uci(path)
    try:
        elo = se.options.get("UCI_Elo")
        return {
            "name": se.id.get("name", "unknown"),
            "elo_range": (int(elo.min), int(elo.max)) if elo is not None else None,
        }
    finally:
        se.quit()


def lc0_status() -> str:
    """Path of the lc0 binary, or '' when absent (Maia play needs it)."""
    env = os.environ.get("LC0_PATH")
    if env and Path(env).exists():
        return env
    found = shutil.which("lc0")
    return found or ""


def maia_status() -> str:
    """Path of the Maia weights file, or '' when absent or corrupt.

    Uses the same finder as the engine (MAIA_WEIGHTS env var first, then
    weights/ next to the project root — never the current directory),
    scans every known Elo, and verifies the checksum before reporting a
    path: doctor must not bless a corrupted download.
    """
    from .maia import MaiaWeightsChecksumError, find_maia_weights, verify_maia_weights

    for elo in sorted(MAIA_WEIGHTS_SHA256):
        try:
            path = find_maia_weights(elo)
            verify_maia_weights(path, elo)
        except (FileNotFoundError, MaiaWeightsChecksumError):
            continue
        return path
    return ""


def gather() -> dict:
    """Everything doctor prints, as a dict (also used by tests)."""
    info: dict = {
        "version": package_version(),
        "python": sys.version.split()[0],
        "os": f"{platform.system()} {platform.release()}",
        "lc0": lc0_status(),
        "maia_weights": maia_status(),
        "threads": DEFAULT_THREADS,
        "hash_mb": DEFAULT_HASH_MB,
    }
    path = find_stockfish()
    info["stockfish_path"] = path
    probed = probe_engine(path)
    info["stockfish_name"] = probed["name"]
    info["elo_range"] = probed["elo_range"]
    return info


def render(info: dict) -> str:
    lines = [
        f"teacher version      : {info['version']}",
        f"python               : {info['python']}",
        f"os                   : {info['os']}",
        f"stockfish path       : {info['stockfish_path']}",
        f"stockfish version    : {info['stockfish_name']}",
        f"uci_elo range        : {info['elo_range']}",
        f"threads / hash       : {info['threads']} / {info['hash_mb']} MB",
        f"lc0                  : {info['lc0'] or 'not found (Maia play unavailable)'}",
        f"maia weights         : {info['maia_weights'] or 'not found (run scripts/download_maia.sh 1500)'}",
    ]
    return "\n".join(lines)


def run() -> int:
    try:
        info = gather()
    except StockfishNotFoundError as exc:
        print(f"PROBLEM: {exc}")
        print("FIX: download Stockfish (free) and either put it on your PATH "
              "or set STOCKFISH_PATH to the binary.")
        return 1
    print(render(info))
    return 0
