"""HTTP wrapper for the review pipeline: POST a PGN, get the review
JSON back.

Built for container deployment (the snapdeploy.dev free tier is
512 MB RAM / 0.25 vCPU and sleeps after 15 min idle, so the defaults
are frugal): ONE shared Engine behind a lock (the review pipeline is
sequential anyway on that budget), Threads/Hash and the default time
budget come from env vars, and request-supplied budgets are CAPPED so
one stray client cannot wedge the box.  The engine boots lazily on the
first request -- /health only checks that a binary is findable, so the
platform's health probe stays cheap before wake-up.
"""
from __future__ import annotations

import io
import os
import threading

import chess
import chess.pgn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from . import __version__
from .bestmove import DEFAULT_DEPTH
from .config import REVIEW_TIME_S, StockfishNotFoundError, find_stockfish
from .engine import Engine
from .explain import ReviewEntry, review_pgn_all

# container sizing knobs (see DEPLOY.md): 1 thread + a small hash fits
# the 512 MB free tier; raise them on a paid plan
THREADS = int(os.environ.get("TEACHER_THREADS", "1"))
HASH_MB = int(os.environ.get("TEACHER_HASH_MB", "64"))
TIME_S = float(os.environ.get("TEACHER_TIME_S", str(REVIEW_TIME_S)))
# request budgets are capped: a caller asking for 30 s/move on a
# 0.25-vCPU box would hold the single lock all day
MAX_TIME_S = 2.0
MAX_DEPTH = 18
MAX_PGN_CHARS = 200_000

_lock = threading.Lock()
_engine: Engine | None = None

app = FastAPI(title="stockfish-teacher", version=__version__,
              docs_url="/docs")


def _engine_lazy() -> Engine:
    global _engine
    if _engine is None:
        # the S50 lesson applies here too: the Engine wrapper raises
        # "engine not started" on analyse() until __enter__ runs — an
        # unentered engine is the same hole the review's probe factory
        # had
        engine = Engine(threads=THREADS, hash_mb=HASH_MB)
        engine.__enter__()
        _engine = engine
        import atexit
        atexit.register(_shutdown_engine)
    return _engine


def _shutdown_engine() -> None:
    global _engine
    if _engine is not None:
        engine, _engine = _engine, None
        try:
            engine.__exit__(None, None, None)
        except Exception:
            pass


class ReviewRequest(BaseModel):
    pgn: str
    time_s: float | None = None
    adaptive: bool = False
    # the S49.2 consequence gate stays ON by default (it is the
    # product); callers may opt out to audit the raw detectors
    guard: bool = True


class BestMoveRequest(BaseModel):
    fen: str
    depth: int | None = None


def _line_json(line) -> dict:
    return {
        "cp": line.cp,
        "mate": line.mate,
        "depth": line.depth,
        "pv_uci": [m.uci() for m in line.moves[:6]],
    }


def _entry_json(e: ReviewEntry) -> dict:
    return {
        "ply": e.ply,
        "move_number": e.move_number,
        "san": e.san,
        "color": "white" if e.color == chess.WHITE else "black",
        "fen_before": e.fen_before,
        "fen_after": e.fen_after,
        "classification": {
            "label": e.classification.label,
            "win_pct_before": e.classification.win_pct_before,
            "win_pct_after": e.classification.win_pct_after,
            "loss": e.classification.loss,
            "missed_mate": e.classification.missed_mate,
            "walked_into_mate": e.classification.walked_into_mate,
        },
        "facts": [
            {
                "kind": f.kind,
                "side": "white" if f.side == chess.WHITE else "black",
                "pieces": f.pieces,
                "squares": [chess.square_name(s) for s in f.squares],
                "data": f.data,
            }
            for f in e.facts
        ],
        "what_happened": e.what_happened,
        "why_it_matters": e.why_it_matters,
        "better": e.better,
        "escalated": e.escalated,
        "best_line_before": (_line_json(e.best_line_before)
                             if e.best_line_before else None),
        "best_line_after": (_line_json(e.best_line_after)
                            if e.best_line_after else None),
    }


def _validate_pgn(pgn_text: str):
    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None:
        raise ValueError("no game found in the PGN text")
    if game.errors:
        raise ValueError(f"PGN parse errors: {game.errors[:2]}")


# the landing page: a visitor opening the deployed root must see what
# this service is (the ZCode Sites health probe also GETs / and prefers
# 200; FastAPI's default would be a 404).  Static HTML, no JS: the API
# itself is the product, /docs is the interactive surface.
LANDING = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>stockfish-teacher — chess move review API</title>
<style>
body{font-family:system-ui,sans-serif;max-width:42rem;margin:0 auto;
padding:1.5rem;line-height:1.55;color:#1a1a2e}
h1{font-size:1.4rem;margin:0 0 .25rem}code,pre{background:#f4f4f8;
border-radius:6px;padding:.1rem .35rem;font-size:.9em}
pre{padding:.75rem;overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:.9em}
td,th{border:1px solid #ddd;padding:.3rem .5rem;text-align:left}
.small{color:#555;font-size:.85em}
</style>
</head>
<body>
<h1>stockfish-teacher</h1>
<p>POST a chess game (PGN) and get a move-by-move review back: every
tactical claim the engine ships — hanging pieces, forks, trapped
pieces, mates — is <strong>consequence-gated</strong> (the engine
measures the claim's consequence before the claim leaves the review)
and <strong>oracle-audited</strong> (measured rates from
docs/CONFIDENCE.md, v0.8.0):</p>
<table>
<tr><th>kind</th><th>oracle agreement</th></tr>
<tr><td>fork</td><td>88.2%</td></tr>
<tr><td>hanging</td><td>88.2%</td></tr>
<tr><td>mate in 1</td><td>100%</td></tr>
<tr><td>mate threat</td><td>100%</td></tr>
<tr><td>trapped</td><td>85.7%</td></tr>
</table>
<p>Every measured kind clears the 80% confidence floor.</p>
<h2>Try it</h2>
<pre>curl -s localhost:8000/v1/review \
  -H 'content-type: application/json' \
  -d '{"pgn": "1. e4 e5 2. Nf3 Nc6 3. Bb5 *", "time_s": 0.4}'</pre>
<h2>Endpoints</h2>
<table>
<tr><th>endpoint</th><th>what</th></tr>
<tr><td><code>GET /health</code></td><td>engine-binary check (cheap probe)</td></tr>
<tr><td><code>POST /v1/review</code></td><td>full move-by-move review per game</td></tr>
<tr><td><code>POST /v1/bestmove</code></td><td>one position, structured move + eval</td></tr>
<tr><td><code>GET /docs</code></td><td>interactive OpenAPI docs</td></tr>
</table>
<p class="small">version __VERSION__ · engine: Stockfish (sf_19,
audited) · budgets capped server-side (time_s ≤ 2.0, depth ≤ 18)</p>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def landing() -> str:
    return LANDING.replace("__VERSION__", __version__)


@app.get("/health")
def health() -> dict:
    try:
        path = find_stockfish()
    except StockfishNotFoundError:
        raise HTTPException(status_code=503, detail="engine binary missing")
    return {"status": "ok", "version": __version__, "engine": path}


@app.post("/v1/review")
def review(req: ReviewRequest) -> dict:
    if len(req.pgn) > MAX_PGN_CHARS:
        raise HTTPException(status_code=413, detail="PGN too large")
    if req.time_s is not None and req.time_s > MAX_TIME_S:
        raise HTTPException(status_code=400,
                            detail=f"time_s capped at {MAX_TIME_S}")
    try:
        _validate_pgn(req.pgn)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    try:
        with _lock:
            games = review_pgn_all(
                req.pgn, _engine_lazy(),
                time_s=req.time_s if req.time_s is not None else TIME_S,
                adaptive=req.adaptive, guard_on=req.guard)
    except StockfishNotFoundError:
        raise HTTPException(status_code=503, detail="engine binary missing")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    out = []
    for entries in games:
        labels: dict[str, int] = {}
        for e in entries:
            labels[e.classification.label] = \
                labels.get(e.classification.label, 0) + 1
        out.append({"moves": [_entry_json(e) for e in entries],
                    "summary": {"labels": labels,
                                "moves": len(entries)}})
    return {"games": out}


@app.post("/v1/bestmove")
def bestmove(req: BestMoveRequest) -> dict:
    if req.depth is not None and req.depth > MAX_DEPTH:
        raise HTTPException(status_code=400,
                            detail=f"depth capped at {MAX_DEPTH}")
    try:
        board = chess.Board(req.fen)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"bad FEN: {exc}")
    if board.is_game_over():
        return {"fen": req.fen, "game_over": True,
                "checkmate": board.is_checkmate()}
    try:
        with _lock:
            analysis = _engine_lazy().analyse(
                board, depth=req.depth if req.depth is not None
                else DEFAULT_DEPTH)
    except StockfishNotFoundError:
        raise HTTPException(status_code=503, detail="engine binary missing")
    line = analysis.lines[0] if analysis.lines else None
    if line is None or not line.moves:
        raise HTTPException(status_code=502,
                            detail="engine returned no line")
    return {
        "fen": req.fen,
        "bestmove_uci": line.moves[0].uci(),
        "bestmove_san": board.san(line.moves[0]),
        "cp": line.cp,
        "mate": line.mate,
        "depth": line.depth,
    }


def main() -> None:
    import uvicorn
    # 0.0.0.0 + the platform-injected PORT (SnapDeploy auto-detects the
    # exposed port; docker run uses -p to map it)
    uvicorn.run(app, host="0.0.0.0",
                port=int(os.environ.get("PORT", "8000")),
                log_level="info")


if __name__ == "__main__":
    main()
