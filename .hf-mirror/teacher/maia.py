"""Maia opponent: a separate lc0 process loaded with Maia weights.

Maia is not a search engine: per the Maia project's own instructions, it
runs with a nodes limit of 1 (`go nodes 1`), so it simply plays the move
that the most common human at its target rating would play in the position
(https://github.com/CSSLab/maia-chess).  It therefore needs no strength
capping.  Like the strength-limited Stockfish opponent, this instance
refuses analysis calls: move quality comments are always computed by the
full-strength Stockfish engine instead.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil

import chess
import chess.engine

from .config import MAIA_WEIGHTS_SHA256, StockfishNotFoundError, STOCKFISH_DOWNLOAD_URL

LC0_DOWNLOAD_URL = "https://lczero.org/play/download/"
MAIA_WEIGHTS_URL = "https://github.com/CSSLab/maia-chess/releases/download/v1.0/maia-{elo}.pb.gz"
DEFAULT_MAIA_ELO = 1500


class Lc0NotFoundError(FileNotFoundError):
    """Raised when no lc0 binary can be located."""


class MaiaWeightsNotFoundError(FileNotFoundError):
    """Raised when the Maia weights file cannot be located."""


class MaiaWeightsChecksumError(Exception):
    """Raised when the Maia weights file does not match its known sha256."""


def sha256_of_file(path: str) -> str:
    """Streaming sha256 of a file."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_maia_weights(weights_path: str, elo: int) -> None:
    """Verify the weights file against the known sha256 for this Elo.

    Only Elos listed in MAIA_WEIGHTS_SHA256 are verified — a custom
    training net or an unknown Elo must not be rejected.  Raises
    MaiaWeightsChecksumError on a mismatch, so a corrupted or swapped
    download fails loudly instead of crashing lc0 with an unreadable-net
    error.
    """
    expected = MAIA_WEIGHTS_SHA256.get(elo)
    if expected is None:
        return
    actual = sha256_of_file(weights_path)
    if actual != expected:
        raise MaiaWeightsChecksumError(
            f"maia-{elo}.pb.gz checksum mismatch: got {actual}, expected "
            f"{expected}. Re-download with scripts/download_maia.sh {elo} "
            f"({MAIA_WEIGHTS_URL.format(elo=elo)})."
        )


def find_lc0() -> str:
    """Locate the lc0 binary: LC0_PATH env var first, then PATH."""
    env_path = os.environ.get("LC0_PATH")
    if env_path:
        if os.path.isfile(env_path):
            return env_path
        raise Lc0NotFoundError(f"LC0_PATH is set to {env_path!r} but that file does not exist.")
    on_path = shutil.which("lc0")
    if on_path:
        return on_path
    raise Lc0NotFoundError(
        "lc0 binary not found. Build or download it (see " + LC0_DOWNLOAD_URL +
        "), then either put it on your PATH or run `export LC0_PATH=/path/to/lc0`."
    )


def find_maia_weights(elo: int = DEFAULT_MAIA_ELO) -> str:
    """Locate the maia-<elo>.pb.gz weights file: MAIA_WEIGHTS env var first,
    then ./weights/ next to the project root."""
    candidates: list[str] = []
    env_path = os.environ.get("MAIA_WEIGHTS")
    if env_path:
        candidates.append(env_path)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates.append(os.path.join(here, "weights", f"maia-{elo}.pb.gz"))
    for path in candidates:
        if os.path.isfile(path):
            return path
    raise MaiaWeightsNotFoundError(
        f"maia-{elo}.pb.gz not found (looked in: {', '.join(candidates)}). "
        f"Download it from {MAIA_WEIGHTS_URL.format(elo=elo)} into weights/."
    )


class MaiaEngine:
    """Owns one lc0 process with Maia weights. Use as a context manager.

    Play-only: best_move() issues `go nodes 1` (the documented Maia usage);
    analyse() always raises, because move-quality analysis belongs to the
    full-strength Stockfish engine.
    """

    def __init__(self, elo: int = DEFAULT_MAIA_ELO, *, lc0_path: str | None = None,
                 weights_path: str | None = None) -> None:
        self.elo = elo
        self._lc0_path = lc0_path
        self._weights_path = weights_path
        self._se: chess.engine.SimpleEngine | None = None

    def __enter__(self) -> "MaiaEngine":
        lc0 = self._lc0_path or find_lc0()
        weights = self._weights_path or find_maia_weights(self.elo)
        if self._weights_path is None:
            # a checksummed download is verified; a user-supplied weights
            # file is trusted as-is (a custom net for a known Elo must not
            # be rejected just because it is not the official file)
            verify_maia_weights(weights, self.elo)
        # lc0 requires the equals form: lc0 --weights=/path/to/file.pb.gz
        self._se = chess.engine.SimpleEngine.popen_uci([lc0, f"--weights={weights}"])
        try:
            self._se.configure({"Threads": 1})
        except BaseException:
            # configure failed with the lc0 process already running:
            # terminate it here, a failed __enter__ never reaches __exit__
            self._se.close()
            self._se = None
            raise
        return self

    def __exit__(self, *exc: object) -> bool:
        if self._se is not None:
            self._se.quit()
            self._se = None
        return False

    def best_move(self, board: chess.Board) -> chess.Move | None:
        """Maia's move for `board`: policy argmax via `go nodes 1`."""
        if self._se is None:
            raise RuntimeError("MaiaEngine not started; use it as a context manager")
        return self._se.play(board, chess.engine.Limit(nodes=1)).move

    def analyse(self, *args, **kwargs):
        raise RuntimeError(
            "MaiaEngine is a playing engine; analyse with the full-strength "
            "Stockfish engine instead"
        )


def weights_elo(weights_path: str) -> int | None:
    """Extract the rating from a weights filename like maia-1500.pb.gz."""
    match = re.search(r"maia-(\d+)\.pb\.gz$", os.path.basename(weights_path))
    return int(match.group(1)) if match else None
