"""W4.1 tablebase probing: endgame positions (<= 7 men) probed against
Syzygy ground truth (chess.syzygy -- local files, no network), the
engine's eval compared to it, and every claim replaying on the board
via the FEN.

Honesty: a missing or broken tablebase directory means endgame claims
stay engine-only (stated plainly, never guessed); material the
installed files do not cover is not probed; positions with more than
7 men are not probed (stated in the report header); a disagreement is
a PUBLISHED fact (the tablebase verdict and the engine's win% side by
side), not a silent correction of the review.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import chess
import chess.syzygy

ENDGAME_MEN = 7  # Syzygy covers positions with up to 7 pieces


@dataclass
class EndgameProbe:
    """One probed position: the tablebase verdict, the engine's claim,
    and whether the two disagree."""

    game_index: int
    fen: str
    wdl: int              # raw probe: 2 win / 0 draw / -2 loss (±1 cursed)
    tb_verdict: str       # "win" | "draw" | "loss"
    dtz: int | None       # plies to zeroing, when the DTZ files exist
    engine_win_pct: float
    engine_category: str  # "winning" | "drawish" | "losing"
    disagreement: bool


class Tablebase:
    """Honest wrapper around chess.syzygy: never raises on a bad
    directory, reports what it can and cannot do."""

    def __init__(self, path: str | Path):
        self.path = str(path)
        self.load_error: str | None = None
        self._base = None
        try:
            self._base = chess.syzygy.open_tablebase(self.path)
        except Exception as exc:  # missing dir, unreadable files
            self.load_error = f"{type(exc).__name__}: {exc}"
        self.wdl_files = len(list(Path(self.path).glob("*.rtbw"))) \
            if Path(self.path).is_dir() else 0

    @property
    def available(self) -> bool:
        return self._base is not None

    def probe(self, board: chess.Board) -> tuple[int | None, int | None] \
            | tuple[None, str]:
        """(wdl, dtz) for the side to move, or (None, reason).

        KvK needs no file (python-chess probes it internally); any
        other uncovered material raises KeyError and is reported."""
        if not self.available:
            return None, f"no tablebase at {self.path}"
        if chess.popcount(board.occupied) > ENDGAME_MEN:
            return None, (f"too many men ({chess.popcount(board.occupied)} "
                          f"> {ENDGAME_MEN})")
        try:
            wdl = self._base.probe_wdl(board)
        except (KeyError, RuntimeError) as exc:
            return None, f"probe failed ({type(exc).__name__})"
        dtz = None
        try:
            dtz = self._base.probe_dtz(board)
        except (KeyError, RuntimeError):
            pass  # DTZ files not installed: the WDL verdict stands alone
        return wdl, dtz


def tb_verdict(wdl: int) -> str:
    """The raw WDL number as a verdict ("win" | "draw" | "loss")."""
    if wdl > 0:
        return "win"
    if wdl < 0:
        return "loss"
    return "draw"


TB_CATEGORY = {"win": "winning", "draw": "drawish", "loss": "losing"}


def engine_category(win_pct: float) -> str:
    """The engine's win% as the same categorical language."""
    if win_pct >= 67.0:
        return "winning"
    if win_pct <= 33.0:
        return "losing"
    return "drawish"


def endgame_probes(tb: Tablebase,
                   games: list[list[object]]) -> list[EndgameProbe]:
    """Probe every position the review produced that the tablebase can
    judge (<= 7 men, covered material)."""
    if not tb.available:
        return []
    probes: list[EndgameProbe] = []
    for game_index, entries in enumerate(games):
        for entry in entries:
            board = chess.Board(entry.fen_before)
            probed = tb.probe(board)
            if probed[0] is None:
                continue  # not probed: too many men or uncovered material
            wdl, dtz = probed
            pct = entry.classification.win_pct_before
            category = engine_category(pct)
            verdict = tb_verdict(wdl)
            probes.append(EndgameProbe(
                game_index, entry.fen_before, wdl, verdict, dtz, pct,
                category,
                disagreement=category != TB_CATEGORY[verdict]))
    return probes


def endgame_report(probes: list[EndgameProbe], tb: Tablebase) -> str:
    """The rendered report (deterministic: game order, then ply)."""
    lines = [f"endgame check (tablebase: {tb.path}; "
             f"{tb.wdl_files} WDL file(s) loaded; positions with more "
             f"than {ENDGAME_MEN} men are not probed)"]
    if not tb.available:
        lines.append(f"(no tablebase at {tb.path}: endgame claims stay "
                     "engine-only)")
        return "\n".join(lines)
    if not probes:
        lines.append("(no endgame positions in this corpus: nothing "
                     "to probe)")
        return "\n".join(lines)
    for probe in probes:
        dtz = (f" (DTZ {abs(probe.dtz)} plies to zeroing)"
               if probe.dtz is not None else "")
        lines.append(
            f"- game {probe.game_index + 1}: the tablebase says "
            f"{probe.tb_verdict}{dtz}; the engine said "
            f"win% {probe.engine_win_pct:.1f} "
            f"({probe.engine_category}) -- set up: {probe.fen}")
    disagreements = sum(1 for probe in probes if probe.disagreement)
    lines.append(f"{len(probes)} position(s) probed: "
                 f"{disagreements} disagreement(s), "
                 f"{len(probes) - disagreements} agreement(s)")
    return "\n".join(lines)
