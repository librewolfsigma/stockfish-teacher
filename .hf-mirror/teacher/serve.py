"""`teacher serve` — an interactive analysis board in your browser.

A localhost bridge (the one second-critique ask this project had left
open): a single self-contained HTML page plus three JSON endpoints,
backed by the same verified-explanation pipeline the CLI uses —
threats, best move and eval per position, the play-mode commentary for
any legal move you try, why-not explanations for illegal ones, and
progressive hints.

Honest scope, by design:
- binds 127.0.0.1 by default (a local single-user tool, not a service);
  `--host 0.0.0.0` is possible but exposes your machine to the network;
- one engine, one in-memory analysis cache, requests serialized by a
  lock (python-chess engines are not thread-safe);
- nothing persists: positions live in the browser tab, the cache dies
  with the server, reviews/drills remain CLI commands.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import chess

from . import __version__
from .cache import AnalysisCache
from .classify import line_win_percent
from .engine import Engine
from .explain import analyse_cached
from .hints import hint
from .play import comment_on_move
from .why_not import threats, why_not

_PAGE_PATH = Path(__file__).parent / "static" / "serve.html"


def _board_from_param(raw: str | None) -> chess.Board:
    """Build the request's board; refuse bad input before the engine."""
    if raw is None or raw in ("", "start"):
        return chess.Board()
    board = chess.Board(raw)
    if not board.is_valid():
        # same contract as Engine.analyse: impossible positions never
        # reach Stockfish (S16: they exit(1) the engine with or without
        # UCI_ShowWDL)
        raise ValueError(
            f"invalid position ({board.status()!r}): {board.fen()}"
        )
    return board


def position_payload(
    board: chess.Board,
    engine: Engine,
    cache: AnalysisCache,
    time_s: float = 0.6,
) -> dict:
    """Everything the page's Position/Threats panels show, as JSON."""
    if board.is_checkmate():
        game_over = "checkmate"
    elif board.is_stalemate():
        game_over = "stalemate"
    elif board.is_insufficient_material():
        game_over = "insufficient material"
    elif board.is_seventyfive_moves():
        game_over = "75-move rule"
    elif board.is_fivefold_repetition():
        game_over = "fivefold repetition"
    else:
        game_over = None

    line = analyse_cached(engine, cache, board, time_s=time_s).lines[0]
    best_san: str | None = None
    if line.moves:
        best_san = board.san(line.moves[0])

    if line.mate is not None:
        text = (f"White mates in {line.mate}" if line.mate > 0
                else f"Black mates in {-line.mate}")
    elif line.cp is not None:
        text = f"white {line_win_percent(line, chess.WHITE):.0f}% / " \
               f"black {line_win_percent(line, chess.BLACK):.0f}% " \
               f"(cp {line.cp:+d}"
        if line.wdl is not None:
            text += f", engine draw rate {line.wdl[1] / 10:.0f}%"
        text += ")"
    else:
        text = "no evaluation available"

    return {
        "fen": board.fen(),
        "turn": "white" if board.turn == chess.WHITE else "black",
        "in_check": board.is_check(),
        "game_over": game_over,
        "best_move": best_san,
        "eval": {
            "kind": "mate" if line.mate is not None
                    else ("cp" if line.cp is not None else "none"),
            "cp": line.cp,
            "mate": line.mate,
            "wdl": list(line.wdl) if line.wdl is not None else None,
            "win_pct_white": round(line_win_percent(line, chess.WHITE), 1),
            "win_pct_mover": round(line_win_percent(line, board.turn), 1),
            "text": text,
        },
        "threats": threats(board.fen(), engine, cache),
    }


def explain_move_payload(
    board: chess.Board,
    uci: str,
    engine: Engine,
    cache: AnalysisCache,
) -> dict:
    """Legal move -> play-mode commentary + the new position; illegal
    move -> the verified why-not explanation.  The page applies legal
    moves itself from `new_fen`."""
    try:
        move = chess.Move.from_uci(uci)
    except chess.InvalidMoveError:
        raise ValueError(f"malformed uci {uci!r}") from None
    if move not in board.legal_moves:
        return {"legal": False, "why": why_not(board.fen(), uci, engine, cache)}
    after = board.copy()
    after.push(move)
    return {
        "legal": True,
        "san": board.san(move),
        "commentary": comment_on_move(board, move, board.turn, engine, cache),
        "new_fen": after.fen(),
        "check": after.is_check(),
        "mate": after.is_checkmate(),
    }


def hint_payload(
    board: chess.Board,
    level: int,
    engine: Engine,
    cache: AnalysisCache,
) -> dict:
    """One progressive hint (1 theme, 2 piece, 3 move) as JSON."""
    if not 1 <= level <= 3:
        raise ValueError("hint level must be 1, 2 or 3")
    return {"level": level,
            "text": hint(board.fen(), level, engine, cache)}


class _State:
    """Shared server state: one engine, one session cache, one lock."""

    def __init__(self, engine: Engine, cache: AnalysisCache) -> None:
        self.engine = engine
        self.cache = cache
        self.lock = threading.Lock()


def make_server(
    host: str = "127.0.0.1",
    port: int = 8080,
    fen_str: str | None = None,
    engine: Engine | None = None,
) -> tuple[ThreadingHTTPServer, _State]:
    """Build (but do not run) the HTTP server.  Raises ValueError for a
    bad starting position BEFORE anything binds.  When `engine` is None
    a fresh one is created and managed by serve()."""
    _board_from_param(fen_str)  # early, honest failure before bind
    own_engine = engine is None
    if own_engine:
        engine = Engine()
        engine.__enter__()
    state = _State(engine, AnalysisCache())

    class Handler(BaseHTTPRequestHandler):
        server_version = f"stockfish-teacher/{__version__}"

        def log_message(self, fmt: str, *args: object) -> None:
            import sys
            sys.stderr.write("serve: " + (fmt % args) + "\n")

        def _json(self, code: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _fail(self, code: int, message: str) -> None:
            self._json(code, {"error": message})

        def _board(self, params: dict) -> chess.Board:
            return _board_from_param(params.get("fen"))

        def do_GET(self) -> None:  # noqa: N802 (http.server API)
            parsed = urlparse(self.path)
            route = parsed.path.rstrip("/") or "/"
            params = {k: v[0] for k, v in
                      parse_qs(parsed.query).items()}

            if route == "/":
                body = _PAGE_PATH.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if route == "/api/position":
                try:
                    board = self._board(params)
                    with state.lock:
                        payload = position_payload(
                            board, state.engine, state.cache)
                except ValueError as exc:
                    self._fail(400, str(exc))
                else:
                    self._json(200, payload)
                return

            if route == "/api/explain-move":
                uci = params.get("uci")
                if not uci:
                    self._fail(400, "missing uci parameter")
                    return
                try:
                    board = self._board(params)
                    with state.lock:
                        payload = explain_move_payload(
                            board, uci, state.engine, state.cache)
                except ValueError as exc:
                    self._fail(400, str(exc))
                else:
                    self._json(200, payload)
                return

            if route == "/api/hint":
                try:
                    board = self._board(params)
                    level = int(params.get("level", "2"))
                    with state.lock:
                        payload = hint_payload(
                            board, level, state.engine, state.cache)
                except (ValueError, TypeError) as exc:
                    self._fail(400, str(exc))
                else:
                    self._json(200, payload)
                return

            self._fail(404, f"no route {route!r} (the page is at '/')")

    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.daemon_threads = True
    httpd.teacher_state = state  # type: ignore[attr-defined]
    return httpd, state


def serve(
    host: str = "127.0.0.1",
    port: int = 8080,
    fen_str: str | None = None,
) -> None:
    """Run the analysis board until Ctrl-C.  Owns its engine lifecycle."""
    with Engine() as engine:
        httpd, _state = make_server(host, port, fen_str, engine=engine)
        url = f"http://{host}:{port}/"
        print(f"analysis board serving at {url}  (Ctrl-C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nstopped.")
        finally:
            httpd.server_close()
