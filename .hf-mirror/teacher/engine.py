"""Wrapper around one Stockfish process, driven over UCI by python-chess.

Project rules implemented here:
- ONE engine process per Engine object, created in __enter__ and quit in
  __exit__.  Never spawn one engine per position.
- The analysis engine runs at full strength.  Weakening (UCI_LimitStrength)
  exists only for the opponent instance used by play.py, and such an
  instance refuses to answer analyse() calls.
- Scores are normalized to White's point of view before storage.
"""
from __future__ import annotations

import chess
import chess.engine

from .config import DEFAULT_HASH_MB, DEFAULT_THREADS, find_stockfish
from .types import Analysis, LineEval


def _build_limit(depth: int | None, time_s: float | None) -> chess.engine.Limit:
    if depth is not None:
        return chess.engine.Limit(depth=depth)
    if time_s is not None:
        return chess.engine.Limit(time=time_s)
    raise ValueError("analyse needs a limit: pass depth or time_s")


class Engine:
    """Owns a single full-strength Stockfish process. Use as a context manager.

    With ``limit_strength=True`` this becomes a *playing* engine only
    (UCI_LimitStrength / UCI_Elo, clamped to the range the engine reports);
    it then refuses analysis calls, per the project spec.
    """

    def __init__(
        self,
        path: str | None = None,
        *,
        threads: int = DEFAULT_THREADS,
        hash_mb: int = DEFAULT_HASH_MB,
        limit_strength: bool = False,
        elo: int | None = None,
    ) -> None:
        self._path = path
        self._threads = threads
        self._hash_mb = hash_mb
        self._limit_strength = limit_strength
        self._elo = elo
        self.analysis_allowed = not limit_strength
        self._se: chess.engine.SimpleEngine | None = None
        self._spawn_count = 0
        self._id_name: str | None = None

    @property
    def spawn_count(self) -> int:
        """How many engine processes this object has started (1 = reused)."""
        return self._spawn_count

    def identity(self) -> str:
        """The running engine's UCI "id name" (e.g. "Stockfish 17.1").

        Part of the cache key: analysis results are engine-build specific,
        so an entry written by one Stockfish must never be served to
        another.  Before the engine is started this returns a placeholder
        (real callers only analyse inside the `with` block)."""
        return self._id_name or "unstarted-engine"

    def __enter__(self) -> "Engine":
        self._se = chess.engine.SimpleEngine.popen_uci(self._path or find_stockfish())
        self._spawn_count += 1
        self._id_name = self._se.id.get("name") or "unknown-engine"
        options: dict = {"Threads": self._threads, "Hash": self._hash_mb}
        # WDL estimates (v0.4.0): engines that publish UCI_ShowWDL get it
        # enabled so every line carries the engine's own win/draw/loss
        # view; engines without the option silently fall back to cp.
        # getattr: test fakes (and exotic UCI wrappers) may not expose
        # an options table at all.
        _wdl_opt = getattr(self._se, "options", None)
        self._wdl_available = bool(_wdl_opt and _wdl_opt.get("UCI_ShowWDL")
                                   is not None)
        if self._wdl_available:
            options["UCI_ShowWDL"] = True
        try:
            if self._limit_strength:
                lo, hi = self.elo_range()
                elo = min(max(self._elo if self._elo is not None else lo, lo), hi)
                options["UCI_LimitStrength"] = True
                options["UCI_Elo"] = elo
            self._se.configure(options)
        except BaseException:
            # configure/elo discovery failed with the process already
            # running: __exit__ will never run for a failed __enter__, so
            # terminate the child here or it leaks
            self._se.close()
            self._se = None
            raise
        return self

    def __exit__(self, *exc: object) -> bool:
        if self._se is not None:
            self._se.quit()
            self._se = None
        return False

    def elo_range(self) -> tuple[int, int]:
        """(min, max) UCI_Elo the running engine reports; used by play.py."""
        if self._se is None:
            raise RuntimeError("engine not started; use it as a context manager")
        option = self._se.options.get("UCI_Elo")
        if option is None:
            raise RuntimeError("this engine does not offer the UCI_Elo option")
        return int(option.min), int(option.max)

    def analyse(
        self,
        board: chess.Board,
        *,
        time_s: float | None = None,
        depth: int | None = None,
        multipv: int = 1,
    ) -> Analysis:
        """Analyse `board` and return its lines, best first.

        Review mode passes time_s (about 0.4 s per position); single-question
        mode passes depth or a larger time_s.  multipv > 1 returns that many
        alternative lines.
        """
        if self._se is None:
            raise RuntimeError("engine not started; use it as a context manager")
        if not self.analysis_allowed:
            raise RuntimeError(
                "this engine instance is strength-limited for play only; "
                "never use it for analysis"
            )
        if not board.is_valid():
            # Invalid input (kingless, impossible material or castling
            # rights...) makes Stockfish exit(1) mid-suite: refuse it
            # BEFORE the engine sees it, with the reason on record.
            raise ValueError(
                f"invalid position ({board.status()!r}): {board.fen()}"
            )
        infos = self._se.analyse(board, _build_limit(depth, time_s), multipv=multipv)
        if isinstance(infos, dict):  # multipv=1 returns a single InfoDict
            infos = [infos]
        infos = sorted(infos, key=lambda info: info.get("multipv", 1))
        lines: list[LineEval] = []
        for info in infos:
            score = info["score"].pov(chess.WHITE)
            if isinstance(score, chess.engine.Mate):
                cp, mate = None, score.mate()
            else:
                cp, mate = score.score(), None
            wdl_info = info.get("wdl")
            if wdl_info is not None:
                w = wdl_info.white()  # PovWdl -> WHITE's perspective
                wdl = (int(w.wins), int(w.draws), int(w.losses))
            else:
                wdl = None
            lines.append(
                LineEval(
                    moves=list(info.get("pv", [])),
                    cp=cp,
                    mate=mate,
                    depth=int(info.get("depth", 0)),
                    wdl=wdl,
                )
            )
        return Analysis(fen=board.fen(), lines=lines)

    def best_move(
        self,
        board: chess.Board,
        *,
        time_s: float | None = None,
        depth: int | None = None,
    ) -> chess.Move | None:
        """The engine's choice in `board` (cheap `go` rather than full analysis)."""
        if self._se is None:
            raise RuntimeError("engine not started; use it as a context manager")
        if not board.is_valid():
            # same guard as analyse(): Stockfish exits(1) on invalid input
            raise ValueError(
                f"invalid position ({board.status()!r}): {board.fen()}"
            )
        return self._se.play(board, _build_limit(depth, time_s)).move
