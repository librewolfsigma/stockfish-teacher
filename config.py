"""Global configuration for the Stockfish teacher.

Everything a user may want to tune lives here: how to find the Stockfish
binary, default engine limits, and the win%-loss thresholds used to label
moves.  The thresholds below are PLACEHOLDERS chosen as a starting point
(5 / 10 / 20 / 30 win%-points); tune them after looking at real reviews.
"""
from __future__ import annotations

import os
import shutil

STOCKFISH_DOWNLOAD_URL = "https://stockfishchess.org/download/"

# --- engine defaults (the analysis engine is NEVER weakened) ---
DEFAULT_THREADS = 2
DEFAULT_HASH_MB = 256

# --- analysis limits ---
REVIEW_TIME_S = 0.4   # per position in full-game review (spec: 0.3-0.5 s)
DEEP_TIME_S = 3.0     # single-question mode (why-not / threats / hints)
DEEP_MULTI_PV = 3
REVIEW_MULTI_PV = 1
PLAY_TIME_S = 0.5     # opponent thinking time in play mode
HINT_TIME_S = 1.5     # level-3 hint reveals the engine's move

# --- classification thresholds: win%-points lost by the mover ---
# best < best_cutoff <= good < good_cutoff <= inaccuracy < ...
# (label names follow the Lichess vocabulary used on its puzzle themes page)
WIN_PCT_THRESHOLDS = {
    "best": 5.0,        # within 5 win% of the best line => still "best"
    "good": 10.0,
    "inaccuracy": 20.0,
    "mistake": 30.0,
    # 30 or more => "blunder"
}

# Standard teaching piece values (centipawns).  Used only to describe facts
# like "a pawn attacks the queen" or "White is up a knight"; engine strength
# never depends on these.
PIECE_VALUES: dict[int, int] = {
    1: 100,   # pawn
    2: 300,   # knight
    3: 320,   # bishop
    4: 500,   # rook
    5: 900,   # queen
    6: 20000, # king (can never be captured; used only in comparisons)
}


class StockfishNotFoundError(FileNotFoundError):
    """Raised when no Stockfish binary can be located."""


def find_stockfish() -> str:
    """Locate the Stockfish binary.

    Priority:
      1. the STOCKFISH_PATH environment variable (absolute path),
      2. whatever "stockfish" resolves to on PATH,
      3. otherwise raise StockfishNotFoundError with a clear fix.
    """
    env_path = os.environ.get("STOCKFISH_PATH")
    if env_path:
        if os.path.isfile(env_path):
            return env_path
        raise StockfishNotFoundError(
            f"STOCKFISH_PATH is set to {env_path!r} but that file does not exist. "
            f"Download Stockfish from {STOCKFISH_DOWNLOAD_URL} and point the "
            "variable at the binary."
        )
    on_path = shutil.which("stockfish")
    if on_path:
        return on_path
    raise StockfishNotFoundError(
        "Stockfish binary not found. Download it from "
        f"{STOCKFISH_DOWNLOAD_URL}, then either put it on your PATH or run "
        "`export STOCKFISH_PATH=/path/to/stockfish` before starting the teacher."
    )
