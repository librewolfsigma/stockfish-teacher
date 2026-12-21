"""Shared CLI helpers: PGN reading, option attachers, the cached
review pipeline, and the side filters.

Extracted verbatim from cli.py in W11 (the split round): every
command body and the parser build import these from here, so a
change to --review-time/--cache/--player handling happens in ONE
place.  Behavior contract: tests/test_v030.py calls cli._filter_sides
directly, and the attachers shape every subcommand's --help output
byte for byte."""
from __future__ import annotations

import argparse
import sys

import chess

from .cache import AnalysisCache
from .config import DEFAULT_HASH_MB, REVIEW_TIME_S
from .engine import Engine
from .explain import review_pgn_all
from .filecache import FileAnalysisCache
from .report import read_game_headers_from_text


def _read_pgn_arg(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def _positive_seconds(text: str) -> float:
    """--review-time validator: seconds per position, must be > 0."""
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {text!r}") from None
    if value <= 0:
        raise argparse.ArgumentTypeError(
            f"must be > 0 seconds (got {text})")
    return value


def _add_review_time(p: argparse.ArgumentParser) -> None:
    """Attach the shared --review-time option (all commands that run the
    engine over a whole PGN).  The cache key carries the time budget, so
    deep and shallow cache entries never mix (teacher/cache.py key_for)."""
    p.add_argument("--review-time", type=_positive_seconds, default=None,
                   metavar="SECONDS",
                   help="engine time per position (default "
                        f"{REVIEW_TIME_S:g}s); raise it for a deeper, "
                        "slower review")


def _review_with_cache(args: argparse.Namespace, engine: Engine,
                       adaptive: bool = False, workers: int = 1):
    """Review the PGN named by args, honoring --cache (a persistent JSON
    cache: re-reviewing the same games makes zero engine calls) and
    --review-time (per-position engine time; None = config default).
    Returns (reviews, cache, pgn_text) -- the text is needed again by the
    side filters and header consumers, and a second stdin read would not
    work."""
    pgn_text = _read_pgn_arg(args.pgn)
    # always a real cache object (FileAnalysisCache persists to disk; an
    # in-memory one just lives for this call): the caller reuses it for
    # --variations, so positions shared with the mainline (branch points,
    # transpositions) cost ONE engine call, not a re-analysis
    cache = (FileAnalysisCache(args.cache)
             if getattr(args, "cache", None) else AnalysisCache())
    # None = flag absent -> the config default; review_pgn_all's signature
    # does not accept None as "no limit" (a limit is REQUIRED).
    reviews = review_pgn_all(pgn_text, engine,
                             cache=cache, adaptive=adaptive,
                             time_s=(getattr(args, "review_time", None)
                                     or REVIEW_TIME_S),
                             depth=getattr(args, "depth", None),
                             workers=workers)
    return reviews, cache, pgn_text


def _variation_reviews(args: argparse.Namespace, pgn_text: str,
                       engine: Engine, cache):
    """Sideline reviews for every parsed game (only called when
    --variations is on).  Same engine knobs as the mainline review;
    positions shared with the mainline hit the same cache."""
    import io
    import chess.pgn

    from .variations import review_variations
    stream = io.StringIO(pgn_text)
    out = []
    while True:
        game = chess.pgn.read_game(stream)
        if game is None:
            break
        out.append(review_variations(game, engine, cache,
                                     time_s=(getattr(args, "review_time",
                                                     None) or REVIEW_TIME_S),
                                     adaptive=getattr(args, "adaptive", False),
                                     guard_on=True,
                                     depth=getattr(args, "depth", None),
                                     cap=getattr(args, "variations_limit", 8)))
    return out


def _filter_sides(reviews, args, pgn_text):
    """--player NAME keeps only the games NAME played (header match,
    case-insensitive); --color white|black keeps only that side's
    reviewed moves.  Without the flags both sides are kept -- the
    historical default, which mixes the two players' accuracies and can
    put the OPPONENT's weak moves into drill queues (fixed in v0.3.0)."""
    player = getattr(args, "player", None)
    color_arg = getattr(args, "color", None)
    if player:
        wanted = player.strip().lower()
        try:
            headers = read_game_headers_from_text(pgn_text)
        except (OSError, ValueError):
            headers = []
        keep = [i for i, h in enumerate(headers)
                if wanted in (str(h.get("White", "")).lower(),
                              str(h.get("Black", "")).lower())]
        if not keep:
            raise SystemExit(f"--player {player!r} matches no game in "
                             "this PGN (headers carry the names)")
        if len(keep) < len(reviews):
            reviews = [reviews[i] for i in keep if i < len(reviews)]
    if color_arg:
        want = chess.WHITE if color_arg.lower() in ("w", "white") \
            else chess.BLACK
        reviews = [[e for e in game if e.color == want] for game in reviews]
    return reviews


def _add_side_filters(p: argparse.ArgumentParser) -> None:
    """Attach --player/--color (whose mistakes are analyzed?)."""
    p.add_argument("--player", default=None, metavar="NAME",
                   help="analyze only the games this player took part in "
                        "(matched against the PGN's White/Black headers)")
    p.add_argument("--color", default=None,
                   choices=("white", "black", "w", "b"),
                   help="analyze only this side's moves (default: both "
                        "sides are mixed together)")


def _add_engine_opts(p: argparse.ArgumentParser) -> None:
    """Attach --threads/--hash/--depth: direct control of the engine
    hardware budget (the wall-clock default stays 0.4 s x 2 threads)."""
    p.add_argument("--threads", type=_positive_int, default=None, metavar="N",
                   help="Stockfish threads (default 2)")
    p.add_argument("--hash", type=_positive_int, default=None, metavar="MB",
                   help="Stockfish hash size in MB (default "
                        f"{DEFAULT_HASH_MB})")
    p.add_argument("--depth", type=_positive_int, default=None, metavar="D",
                   help="fixed depth per position instead of a wall-clock "
                        "budget (hardware-independent labels; the cache "
                        "key carries the depth)")


def _engine_kwargs(args: argparse.Namespace) -> dict:
    kwargs: dict = {}
    if getattr(args, "threads", None):
        kwargs["threads"] = args.threads
    if getattr(args, "hash", None):
        kwargs["hash_mb"] = args.hash
    return kwargs


def _positive_int(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not an integer: {text!r}") from None
    if value <= 0:
        raise argparse.ArgumentTypeError(f"must be > 0 (got {text})")
    return value
