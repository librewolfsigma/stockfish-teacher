"""Command line interface.

    python -m teacher.cli review <pgn-file|->      label + explain every move
    python -m teacher.cli why-not <fen> <move>     why is this move not best?
    python -m teacher.cli threats <fen>            what does the opponent threaten?
    python -m teacher.cli hint <fen> [1|2|3]       progressive hint
    python -m teacher.cli play [--elo N] [--color w|b]
    python -m teacher.cli import <site> <user>     fetch games as PGN (only online step)
    python -m teacher.cli patterns <pgn>           recurring verified weak-move causes
    python -m teacher.cli drill <pgn>              replay your blunders, find the fix
    python -m teacher.cli accuracy <pgn>           Lichess-formula accuracy score
    python -m teacher.cli report <pgn> -o out.html static self-contained HTML report
    python -m teacher.cli plan <pgn>               15-minute training plan from review data
    python -m teacher.cli doctor                   diagnose the installation
"""
from __future__ import annotations

import argparse
import logging
import sys

import chess

# python-chess logs a warning whenever a null-move probed position reaches the
# engine; that is normal operation for `threats`, not something to show users.
logging.getLogger("chess").setLevel(logging.ERROR)

from .accuracy import accuracy_report
from .bestmove import DEFAULT_DEPTH, bestmove_text
from .confidence import (NEEDS_FIX_PLAYBOOK, THRESHOLD, floor_report)
from .config import find_stockfish, DEFAULT_HASH_MB, REVIEW_TIME_S
from .cache import AnalysisCache
from .doctor import package_version, run as doctor_run
from .lab import lab_report
from .drill import (build_drills, drill_context, due_fens,
                    load_stats, queue_report, run_socratic_session, run_session)
from .engine import Engine
from .explain import format_report, review_pgn_all
from .explorer import fetch_stats, format_stats, weak_move_fens
from .opponents import opponents_report
from .deviations import deviation_drills, deviation_report
from .repertoire import repertoire_lines, repertoire_report
from .tablebase import Tablebase, endgame_probes, endgame_report
from .drift import drift_drills, drift_report, user_result
from .evolution import goals_report
from .tiers import tiers_report
from .export import export_to_file
from .serve import serve as serve_run
from .filecache import FileAnalysisCache
from .hints import hint
from .import_games import import_games, save_pgn_report
from .openings import openings_report
from .patterns import pattern_report
from .plan import plan_text
from .play import play_interactive
from .report import (read_game_clocks_from_text, read_game_headers_from_text,
                     report_to_file)
from .summary import summary_report
from .trends import trends_report
from .why_not import threats, why_not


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


def cmd_review(args: argparse.Namespace) -> int:
    from .jsonout import dumps, review_json
    from .variations import format_variation_reviews

    if getattr(args, "variations", False):
        # honest refusals BEFORE any engine work: silently ignoring the
        # flag (in json mode or parallel mode) would be a lie
        if getattr(args, "format", "text") == "json":
            print("teacher review: --variations is not part of the JSON "
                  "schema yet; use the text report", file=sys.stderr)
            return 1
        jobs = getattr(args, "jobs", 1) or 1
        if jobs > 1:
            print("teacher review: --variations is not supported with "
                  "--jobs yet; run without --jobs", file=sys.stderr)
            return 1

    jobs = getattr(args, "jobs", 1) or 1
    if jobs > 1:
        from .parallel import review_many

        cache = (FileAnalysisCache(args.cache)
                 if getattr(args, "cache", None) else None)
        reviews = review_many(_read_pgn_arg(args.pgn), Engine, jobs=jobs,
                              cache=cache, adaptive=args.adaptive,
                              time_s=(getattr(args, "review_time", None)
                                      or REVIEW_TIME_S),
                              depth=getattr(args, "depth", None),
                              workers=getattr(args, "workers", 1))
        if cache is not None:
            cache.save()
        if getattr(args, "format", "text") == "json":
            print(dumps(review_json(reviews)))
            return 0
        for i, entries in enumerate(reviews):
            if len(reviews) > 1:
                print(f"=== Game {i + 1} of {len(reviews)} ===")
            print(format_report(entries))
        return 0
    with Engine(**_engine_kwargs(args)) as engine:
        reviews, cache, pgn_text = _review_with_cache(
            args, engine, adaptive=args.adaptive,
            workers=getattr(args, "workers", 1))
        if cache is not None:
            cache.save()
        if getattr(args, "format", "text") == "json":
            print(dumps(review_json(reviews)))
            return 0
        vrs = (_variation_reviews(args, pgn_text, engine, cache)
               if getattr(args, "variations", False) else None)
        for i, entries in enumerate(reviews):
            if len(reviews) > 1:
                print(f"=== Game {i + 1} of {len(reviews)} ===")
            print(format_report(entries))
            if vrs is not None:
                print(format_variation_reviews(vrs[i]))
    return 0


def cmd_why_not(args: argparse.Namespace) -> int:
    with Engine() as engine:
        try:
            print(why_not(args.fen, args.move, engine, AnalysisCache()))
        except ValueError as exc:
            # invalid FENs used to reach Stockfish and kill the process
            # mid-answer (S16 probe); the guard in Engine.analyse now
            # refuses them with a reason before that can happen
            print(f"cannot answer: {exc}")
            return 1
    return 0


def cmd_opponents(args: argparse.Namespace) -> int:
    """W3.3: the opponent model -- recurring opponent setups in the
    corpus (first moves, defenses, where they crack), same games, same
    fact rules, minimum-N gate (OPPONENT_MIN_GAMES)."""
    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
    print(opponents_report(reviews, pgn_text,
                           player=getattr(args, "player", None),
                           color=getattr(args, "color", None)))
    return 0


def cmd_deviations(args: argparse.Namespace) -> int:
    """W3.2: deviation drills -- replay the line, the drill fires on
    the move where YOUR eval collapsed (engine-judged, not book)."""
    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
    reviews = _filter_sides(reviews, args, pgn_text)
    print(deviation_report(deviation_drills(reviews)))
    return 0


def cmd_repertoire(args: argparse.Namespace) -> int:
    """W3.1: the repertoire -- the user's most-played openings from
    their corpus, ranked, with the collapse spots (FEN + replay line)
    so every claim replays on the board."""
    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
    total = len(reviews)
    player = getattr(args, "player", None)
    color = getattr(args, "color", None)
    excluded_note = None
    if color:
        user_is_black = [color.lower() in ("b", "black")] * total
        lines = repertoire_lines(reviews, user_is_black)
    elif player:
        wanted = player.strip().lower()
        try:
            headers = read_game_headers_from_text(pgn_text)
        except (OSError, ValueError):
            headers = []
        kept: list[list] = []
        user_is_black = []
        for index, entries in enumerate(reviews):
            header = headers[index] if index < len(headers) else {}
            white = str(header.get("White", "")).lower()
            black = str(header.get("Black", "")).lower()
            if wanted == white:
                kept.append(entries)
                user_is_black.append(False)
            elif wanted == black:
                kept.append(entries)
                user_is_black.append(True)
        lines = repertoire_lines(kept, user_is_black)
        if total and len(kept) < total:
            excluded_note = (f"excluded {total - len(kept)} of {total} "
                             f"game(s): {player!r} is not in the headers "
                             "(case-insensitive)")
    else:
        # no user identity given: BOTH sides, symmetrically
        lines = (repertoire_lines(reviews, [False] * total)
                 + repertoire_lines(reviews, [True] * total))
    if excluded_note:
        print(excluded_note)
    print(repertoire_report(lines))
    return 0


def cmd_endgame(args: argparse.Namespace) -> int:
    """W4.1: endgame check -- positions with <= 7 men probed against
    the local Syzygy tablebase; disagreements with the engine's eval
    are published side by side (FEN included, so the claim replays)."""
    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
    tb = Tablebase(args.syzygy)
    print(endgame_report(endgame_probes(tb, reviews), tb))
    return 0


def cmd_drift(args: argparse.Namespace) -> int:
    """W4.2: convert/defend drills -- decisive evals that drifted (the
    winning technique that failed, the draw-necessary defense that
    held), measured by the same win% engine."""
    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
    try:
        headers = read_game_headers_from_text(pgn_text)
    except (OSError, ValueError):
        headers = []
    results = [(headers[i].get("Result") if i < len(headers) else None)
               for i in range(len(reviews))]
    player = getattr(args, "player", None)
    color = getattr(args, "color", None)
    excluded_note = None
    if color:
        is_black = [color.lower() in ("b", "black")] * len(reviews)
        drills = drift_drills(reviews, results, is_black)
        skipped = sum(1 for r in results if user_result(r, is_black[0])
                      is None)
    elif player:
        wanted = player.strip().lower()
        kept, is_black, kept_results = [], [], []
        for index, entries in enumerate(reviews):
            header = headers[index] if index < len(headers) else {}
            white = str(header.get("White", "")).lower()
            black = str(header.get("Black", "")).lower()
            result = (header.get("Result")
                      if index < len(headers) else None)
            if wanted == white:
                kept.append(entries)
                is_black.append(False)
                kept_results.append(result)
            elif wanted == black:
                kept.append(entries)
                is_black.append(True)
                kept_results.append(result)
        drills = drift_drills(kept, kept_results, is_black)
        skipped = sum(1 for r in kept_results
                      if user_result(r, False) is None)
        if len(reviews) and len(kept) < len(reviews):
            excluded_note = (f"excluded {len(reviews) - len(kept)} of "
                             f"{len(reviews)} game(s): {player!r} is not "
                             "in the headers (case-insensitive)")
    else:
        drills = (drift_drills(reviews, results, [False] * len(reviews))
                  + drift_drills(reviews, results, [True] * len(reviews)))
        skipped = sum(1 for r in results if r not in
                      ("1-0", "0-1", "1/2-1/2"))
    if excluded_note:
        print(excluded_note)
    print(drift_report(drills, len(reviews), skipped))
    return 0


def cmd_lab(args: argparse.Namespace) -> int:
    """W10.1: the evidence lab -- the repeat-cause rate before vs
    after the learner's first drill day (the corpus splits by dates;
    no claim under n=5 weak moves with verified causes)."""
    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
    try:
        headers = read_game_headers_from_text(pgn_text)
    except (OSError, ValueError):
        headers = []
    dates = [(headers[i].get("Date") if i < len(headers) else None)
             for i in range(len(reviews))]
    stats = load_stats(args.stats) if args.stats else {}
    print(lab_report(reviews, dates, stats))
    return 0


def cmd_goals(args: argparse.Namespace) -> int:
    """W5.1: plan evolution -- weekly goals from the cause-count
    trends, graded next week from the same data."""
    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
    try:
        headers = read_game_headers_from_text(pgn_text)
    except (OSError, ValueError):
        headers = []
    dates = [(headers[i].get("Date") if i < len(headers) else None)
             for i in range(len(reviews))]
    print(goals_report(reviews, dates))
    return 0


def cmd_tiers(args: argparse.Namespace) -> int:
    """W5.2: difficulty tiers -- the same cause drilled at escalating
    depth (recognise -> explain -> play the full line)."""
    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
    print(tiers_report(reviews))
    return 0


def cmd_threats(args: argparse.Namespace) -> int:
    with Engine() as engine:
        try:
            print(threats(args.fen, engine, AnalysisCache()))
        except ValueError as exc:
            print(f"cannot answer: {exc}")
            return 1
    return 0


def cmd_hint(args: argparse.Namespace) -> int:
    with Engine() as engine:
        try:
            print(hint(args.fen, args.level, engine, AnalysisCache()))
        except ValueError as exc:
            print(f"cannot answer: {exc}")
            return 1
    return 0


def cmd_play(args: argparse.Namespace) -> int:
    player_color = chess.WHITE if args.color == "w" else chess.BLACK
    play_interactive(
        opponent=args.opponent,
        elo=args.elo,
        player_color=player_color,
        path=args.engine_path,
        maia_weights=args.weights,
        comment=not args.no_comment,
        stats_path=args.stats,
    )
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    return doctor_run()


def _import_line(out_path: str, count: int, dupes: int,
                 malformed: int) -> str:
    """The one success line both import paths print (W7.2 parity)."""
    line = f"imported {count} game(s) to {out_path}"
    if dupes or malformed:
        line += (f" (skipped {dupes} duplicate(s), "
                 f"{malformed} malformed)")
    return line


def cmd_import(args: argparse.Namespace) -> int:
    text = import_games(args.site, args.user, max_games=args.games,
                        since_days=args.since)
    count, dupes, malformed = save_pgn_report(text, args.out)
    print(_import_line(args.out, count, dupes, malformed))
    return 0


def cmd_import_file(args: argparse.Namespace) -> int:
    """W7.2: import a PGN file or a directory of .pgn files with the
    same dedup + validity rules as the site imports."""
    import pathlib
    path = pathlib.Path(args.path)
    if path.is_dir():
        files = sorted(path.glob("*.pgn"))
        if not files:
            print(f"no .pgn files in {path}")
            return 1
        text = "\n\n".join(f.read_text(encoding="utf-8")
                           for f in files)
    elif path.is_file():
        text = path.read_text(encoding="utf-8")
    else:
        print(f"not a file or directory: {path}")
        return 1
    count, dupes, malformed = save_pgn_report(text, args.out)
    print(_import_line(args.out, count, dupes, malformed))
    return 0


def cmd_patterns(args: argparse.Namespace) -> int:
    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
    reviews = _filter_sides(reviews, args, pgn_text)
    print(pattern_report(reviews))
    return 0


def cmd_drill(args: argparse.Namespace) -> int:
    labels = tuple(x.strip() for x in args.labels.split(",") if x.strip())
    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
        reviews = _filter_sides(reviews, args, pgn_text)
        drills = [d for entries in reviews
                  for d in build_drills(entries, labels)]
        # the plan's teaching idea resurfaced here, INSIDE the training
        # session (the same verified-cause computation the plan leads
        # with); printed only when a drill exercises it
        context = drill_context(drills, reviews)
        # the session runs INSIDE the engine context: alternative-answer
        # grading evaluates the candidate with this engine
        # W9.2: --socratic leads each prompt with the cause's
        # question; the reveal and the grading are unchanged
        (run_socratic_session if args.socratic else run_session)(
            drills, stats_path=args.stats, engine=engine,
            cache=cache,
            context=context[1] if context else None,
            context_kind=context[0] if context else None)
    return 0


def cmd_accuracy(args: argparse.Namespace) -> int:
    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
    reviews = _filter_sides(reviews, args, pgn_text)
    print(accuracy_report(reviews))
    return 0


def _parse_ratings(spec: str) -> tuple[int, ...]:
    """Comma-separated rating bands for the explorer (400..2500, its range)."""
    try:
        ratings = tuple(int(x) for x in spec.split(",") if x.strip())
    except ValueError:
        raise SystemExit(f"invalid --ratings {spec!r}: use comma-separated "
                         "integers, e.g. 1200,1400,1600") from None
    if not ratings or any(r < 400 or r > 2500 for r in ratings):
        raise SystemExit("--ratings must be integers within 400..2500 "
                         "(the explorer's range)")
    return ratings


def _explorer_for_games(reviews, ratings, speeds, limit):
    """Bake the explorer's human-move shares for every game's weak-move
    positions (capped at `limit` per game); returns (per_game_dicts,
    fetched_count, wanted_count).  Fetched dicts may be empty (offline)."""
    humans_per_game: list[dict] = []
    wanted = 0
    all_fens: list[str] = []
    for entries in reviews:
        fens = weak_move_fens(entries, limit=limit)
        wanted += len(fens)
        humans_per_game.append({fen: None for fen in fens})
        all_fens.extend(fens)
    stats = fetch_stats(all_fens, ratings=ratings, speeds=speeds) \
        if all_fens else {}
    fetched = len(stats)
    for per_game in humans_per_game:
        for fen in list(per_game):
            per_game[fen] = stats.get(fen)
    humans_per_game = [{fen: mv for fen, mv in d.items() if mv}
                       for d in humans_per_game]
    return humans_per_game, fetched, wanted


def _lab_dates(all_headers: list[dict], player: str | None,
               count_full: int) -> list[str | None]:
    """Game dates aligned with the (possibly --player-filtered)
    reviews: the filter keeps a subset in order, so the lab walks the
    SAME predicate -- a date is never guessed for a dropped game."""
    if player:
        wanted = player.strip().lower()
        keep = [i for i, h in enumerate(all_headers)
                if wanted in (str(h.get("White", "")).lower(),
                              str(h.get("Black", "")).lower())]
    else:
        keep = list(range(count_full))
    return [(all_headers[i].get("Date") if i < len(all_headers) else None)
            for i in keep]


def cmd_report(args: argparse.Namespace) -> int:
    with Engine(**_engine_kwargs(args)) as engine:
        reviews, cache, pgn_text = _review_with_cache(
            args, engine, adaptive=getattr(args, "adaptive", False))
        if cache is not None:
            cache.save()
    # B1: the game sections name the players -- headers come straight from
    # the reviewed PGN; the report renders them only html-escaped.  The
    # same text is walked once for %clk comments (clock cards are embedded
    # only when the PGN really carries them).
    try:
        headers = read_game_headers_from_text(pgn_text)
        clocks_per_game = read_game_clocks_from_text(pgn_text)
    except (OSError, ValueError):
        headers = None
        clocks_per_game = None
    reviews = _filter_sides(reviews, args, pgn_text)
    lab_text = None
    if getattr(args, "stats", None):
        # W10.2: the lab ships with the report when drill stats exist
        lab_stats = load_stats(args.stats)
        try:
            lab_headers = (headers if headers is not None
                           else read_game_headers_from_text(pgn_text))
        except (OSError, ValueError):
            lab_headers = []
        lab_text = lab_report(
            reviews, _lab_dates(lab_headers, getattr(args, "player", None),
                                len(reviews)), lab_stats)
    humans_per_game = None
    if getattr(args, "explorer", False):
        ratings = _parse_ratings(getattr(args, "ratings", "1400"))
        speeds = tuple(s.strip() for s in
                       getattr(args, "speeds", "blitz,rapid").split(","))
        humans_per_game, fetched, wanted = _explorer_for_games(
            reviews, ratings, speeds, getattr(args, "limit", 6))
        if wanted == 0:
            print("explorer: no weak-move positions to look up")
        elif fetched:
            print(f"explorer: baked human-move shares into "
                  f"{fetched}/{wanted} weak-move positions")
        else:
            print("explorer: no data (offline, or the explorer did not "
                  "answer) -- report built without the human-moves panel")
    size = report_to_file(reviews, args.out, title=args.title,
                          game_headers=headers,
                  lab_text=lab_text,
                          interactive=not getattr(args, "no_board", False),
                          humans_per_game=humans_per_game,
                          clocks_per_game=clocks_per_game,
                          review_time_s=(getattr(args, "review_time", None)
                                         or REVIEW_TIME_S),
                          adaptive=getattr(args, "adaptive", False))
    print(f"wrote {args.out} ({size} bytes)")
    return 0


def cmd_explorer(args: argparse.Namespace) -> int:
    """CLI table of what humans at a chosen rating play in the reviewed
    weak-move positions (Lichess explorer; offline prints an honest note)."""
    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
    reviews = _filter_sides(reviews, args, pgn_text)
    ratings = _parse_ratings(args.ratings)
    speeds = tuple(s.strip() for s in args.speeds.split(","))
    fens: list[str] = []
    for entries in reviews:
        fens.extend(weak_move_fens(entries, limit=args.limit))
    if not fens:
        print("no weak-move positions to look up (nothing below 'good')")
        return 0
    stats = fetch_stats(fens, ratings=ratings, speeds=speeds)
    print(format_stats(reviews, stats, ratings))
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
    reviews = _filter_sides(reviews, args, pgn_text)
    stats = load_stats(args.stats) if getattr(args, "stats", None) else None
    print(plan_text(reviews, stats))
    return 0


def cmd_due(args: argparse.Namespace) -> int:
    """W2.2: the day's memory review -- positions the SM-2-lite
    schedule says are due (today or overdue).  Due counts are facts
    from the stats file; no engine is needed."""
    stats = load_stats(args.stats)
    due = due_fens(stats)
    if not due:
        print("nothing due: your memory schedule has no position due "
              "today (drill with --stats to build one)")
        return 0
    print(f"due today: {len(due)} position(s) from your drill history "
          "(SM-2-lite schedule; solve these before new material)")
    for index, fen in enumerate(due, start=1):
        entry = stats[fen]
        label = entry.get("label", "drill")
        streak = entry.get("streak", 0)
        interval = entry.get("interval", "?")
        shown_due = entry.get("due", "overdue (pre-schedule stats)")
        print(f"- #{index} [{label}] streak {streak}, "
              f"interval {interval}d, due {shown_due}")
        print(f"  FEN: {fen}")
    print("run: teacher drill imported_games.pgn --stats "
          f"{args.stats} --labels blunder,mistake")
    return 0


def cmd_summary(args: argparse.Namespace) -> int:
    from .jsonout import dumps, summary_json

    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
    reviews = _filter_sides(reviews, args, pgn_text)
    if getattr(args, "format", "text") == "json":
        print(dumps(summary_json(reviews)))
        return 0
    print(summary_report(reviews))
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    with Engine() as engine:
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        vrs = (_variation_reviews(args, pgn_text, engine, cache)
               if getattr(args, "variations", False) else None)
        if cache is not None:
            cache.save()
    reviews = _filter_sides(reviews, args, pgn_text)
    size = export_to_file(reviews, pgn_text, args.out,
                          variation_reviews=vrs)
    print(f"wrote {args.out} ({size} bytes)")
    return 0


def _sans_per_game(pgn_text: str) -> list[list[str]]:
    import io

    import chess.pgn
    sans_per_game: list[list[str]] = []
    stream = io.StringIO(pgn_text)
    while True:
        game = chess.pgn.read_game(stream)
        if game is None:
            break
        board = game.board()
        sans: list[str] = []
        for move in game.mainline_moves():
            sans.append(board.san(move))
            board.push(move)
        sans_per_game.append(sans)
    return sans_per_game


def cmd_openings(args: argparse.Namespace) -> int:
    print(openings_report(_sans_per_game(_read_pgn_arg(args.pgn))))
    return 0


def cmd_trends(args: argparse.Namespace) -> int:
    with Engine() as engine:
        cache = (FileAnalysisCache(args.cache) if args.cache else None)
        old = review_pgn_all(_read_pgn_arg(args.old_pgn), engine, cache=cache)
        new = review_pgn_all(_read_pgn_arg(args.new_pgn), engine, cache=cache)
        if cache is not None:
            cache.save()
    print(trends_report(old, new))
    return 0


def cmd_bestmove(args: argparse.Namespace) -> int:
    with Engine() as engine:
        try:
            print(bestmove_text(engine, args.fen, depth=args.depth))
        except ValueError as exc:
            print(f"cannot answer: {exc}")
            return 1
    return 0


def cmd_uci(args: argparse.Namespace) -> int:
    # S48: the UCI loop (En Croissant / Arena / Cute Chess point at the
    # teacher like at any engine).  Runs on stdin/stdout, never post.
    from .uci import run_uci
    return run_uci(sys.stdin, sys.stdout)


def cmd_serve(args: argparse.Namespace) -> int:
    try:
        serve_run(args.host, args.port, args.fen)
    except ValueError as exc:
        # bad --fen is refused before the server binds (S16 contract)
        print(f"cannot serve: {exc}")
        return 1
    except OSError as exc:
        print(f"cannot serve: {exc}")
        return 1
    return 0


def _explore_start_position(arg: str | None) -> str | None:
    """FEN string as-is; a .pgn path becomes its final position."""
    if arg is None:
        return None
    if arg.lower().endswith(".pgn"):
        import io

        import chess.pgn

        game = chess.pgn.read_game(io.StringIO(
            Path(arg).read_text(encoding="utf-8")))
        if game is None:
            raise SystemExit(f"no game found in {arg}")
        board = game.board()
        for move in game.mainline_moves():
            board.push(move)
        return board.fen()
    chess.Board(arg)  # raises on an invalid FEN
    return arg


def cmd_explore(args: argparse.Namespace) -> int:
    from .explore import run

    start = _explore_start_position(args.position)
    with Engine() as engine:
        return run(engine, sys.stdin, sys.stdout, start_fen=start)


def cmd_drill_queue(args: argparse.Namespace) -> int:
    labels = tuple(label.strip() for label in args.labels.split(",")
                   if label.strip())
    with Engine() as engine:
        # v0.3.0 gave seven commands the --player/--color flags and
        # migrated them off the old 2-tuple _review_with_cache return;
        # drill-queue got NEITHER (parser included), so the scheduled
        # daily run — the only CI surface executing this CLI path —
        # crashed on the unpack on 2026-12-09 (run #5, ValueError "too
        # many values to unpack").  This completes that migration.
        reviews, cache, pgn_text = _review_with_cache(args, engine)
        if cache is not None:
            cache.save()
    reviews = _filter_sides(reviews, args, pgn_text)
    print(queue_report(reviews, labels=labels, limit=args.limit))
    return 0


def cmd_confidence(args: argparse.Namespace) -> int:
    rows = floor_report(args.audit)
    print(f"confidence floor: {THRESHOLD}% (maintainer directive "
          f"2026-12-09)")
    print(f"{'kind':<14} {'agreed/total':>13} {'rate':>8}  status")
    bad: list[str] = []
    for kind, agreed, total, rate in rows:
        if rate is None:
            status = "unmeasured: never claimed as measured"
        elif rate < THRESHOLD:
            status = "NEEDS FIX (below floor)"
            bad.append(kind)
        else:
            status = "ok"
        counts = f"{agreed}/{total}" if total else "0 sampled"
        rate_s = f"{rate:.1f}%" if rate is not None else "-"
        print(f"{kind:<14} {counts:>13} {rate_s:>8}  {status}")
    if bad:
        print("immediate-fix playbook (measured below the floor):")
        # NOTE: the default playbook is concatenated OUTSIDE the f-string
        # expression — implicit concat inside {...} is PEP 701 (3.12+)
        # and was a real SyntaxError on 3.11 (CI run 48410662694)
        default_playbook = (f"fix the detector and re-audit until "
                            f"pooled >= {THRESHOLD}%")
        for kind in bad:
            print(f"- {kind}: {NEEDS_FIX_PLAYBOOK.get(kind, default_playbook)}")
    else:
        print("all measured kinds clear the floor")
    return 1 if bad else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="teacher", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version",
                        version=f"teacher {package_version()}",
                        help="print the package version and exit")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("review", help="review a PGN file ('-' for stdin)")
    p.add_argument("--format", choices=("text", "json"), default="text",
                   help="output format (json: versioned schema, "
                        "docs/JSON_SCHEMA.md)")
    p.add_argument("--jobs", type=int, default=1, metavar="N",
                   help="review many games with N engines; output order is "
                        "always the input game order (deterministic)")
    p.add_argument("--workers", type=int, default=1, metavar="N",
                   help="pre-analyse positions with N engines in parallel "
                        "(W8.1); the review output is byte-identical to "
                        "--workers 1, pinned by a property test")
    p.add_argument("pgn")
    p.add_argument("--adaptive", action="store_true",
                   help="experimental: spend more time on tactically loaded "
                        "positions (3x the review time)")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache (re-reviews of the "
                        "same games then skip the engine)")
    p.add_argument("--variations", action="store_true",
                   help="also review PGN sidelines: hypothetical moves "
                        "labeled as candidate quality (never the player's "
                        "record; summary/drill stay mainline-only)")
    p.add_argument("--variations-limit", type=_positive_int, default=8,
                   metavar="N",
                   help="max sideline lines reviewed per game "
                        "(default 8; earliest branches first)")
    _add_review_time(p)
    _add_engine_opts(p)
    p.set_defaults(func=cmd_review)

    p = sub.add_parser(
        "explore",
        help="interactive loop: best/eval/threats/hint/why-not/line/undo")
    p.add_argument("position", nargs="?", default=None,
                   help="start FEN or a .pgn file (default: start position)")
    p.set_defaults(func=cmd_explore)
    p = sub.add_parser("why-not", help="explain why a move is not best")
    p.add_argument("fen")
    p.add_argument("move")
    p.set_defaults(func=cmd_why_not)

    p = sub.add_parser("threats", help="what does the opponent threaten?")
    p.add_argument("fen")
    p.set_defaults(func=cmd_threats)

    p = sub.add_parser("hint", help="progressive hint (1 theme, 2 piece, 3 move)")
    p.add_argument("fen")
    p.add_argument("level", nargs="?", type=int, default=1, choices=(1, 2, 3))
    p.set_defaults(func=cmd_hint)

    p = sub.add_parser("play", help="play a strength-limited Stockfish or Maia (lc0)")
    p.add_argument("--opponent", choices=("stockfish", "maia"), default="stockfish")
    p.add_argument("--elo", type=int, default=1500,
                   help="UCI_Elo for stockfish, or the Maia rating (1500, 1900, ...)")
    p.add_argument("--color", choices=("w", "b"), default="w")
    p.add_argument("--engine-path", default=None,
                   help="explicit binary path (Stockfish or lc0)")
    p.add_argument("--weights", default=None, help="explicit maia-<elo>.pb.gz path")
    p.add_argument("--no-comment", action="store_true",
                   help="skip per-move comments during play")
    p.add_argument("--stats", default=None, metavar="FILE",
                   help="append the result to a play-stats JSON file and "
                        "print the all-time record (e.g. play_stats.json)")
    p.set_defaults(func=cmd_play)

    p = sub.add_parser("doctor",
                       help="diagnose the installation (engines, weights, versions)")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("import",
                       help="fetch recent games from lichess or chesscom as "
                            "PGN (the only network-touching step)")
    p.add_argument("site", choices=("lichess", "chesscom"))
    p.add_argument("user")
    p.add_argument("--games", type=int, default=10,
                   help="how many recent games to fetch (default 10)")
    p.add_argument("--since", type=float, default=None, metavar="DAYS",
                   help="only games from the last N days (exact via "
                        "lichess since=, month-granular for chesscom)")
    p.add_argument("--out", default="imported_games.pgn",
                   help="output PGN path (default imported_games.pgn)")
    p.set_defaults(func=cmd_import)

    p = sub.add_parser("import-file",
                       help="import a PGN file or a directory of .pgn "
                            "files with the same dedup + validity "
                            "rules as the site imports (W7.2)")
    p.add_argument("path",
                   help="a .pgn file, or a directory whose .pgn files "
                        "are imported in sorted order")
    p.add_argument("-o", "--out", default="imported_games.pgn",
                   help="output PGN path (default imported_games.pgn)")
    p.set_defaults(func=cmd_import_file)

    p = sub.add_parser("patterns",
                       help="recurring verified causes behind the weak moves "
                            "across all games in a PGN")
    p.add_argument("pgn")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache (re-reviews of the "
                        "same games then skip the engine)")
    _add_review_time(p)
    _add_side_filters(p)
    p.set_defaults(func=cmd_patterns)

    p = sub.add_parser("drill",
                       help="replay your own weak moves and find the "
                            "engine-approved improvement")
    p.add_argument("pgn")
    p.add_argument("--labels", default="blunder",
                   help="comma-separated labels to drill "
                        "(e.g. blunder,mistake); the special values "
                        "missed_mate and walked_into_mate select the "
                        "review's verifiable mate flags")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    p.add_argument("--stats", default=None, metavar="FILE",
                   help="persist solve rates per position and print an "
                        "all-time summary (e.g. drill_stats.json)")
    p.add_argument("--socratic", action="store_true",
                   help="lead each prompt with the cause's Socratic "
                        "question; the reveal stays the verified answer")
    _add_review_time(p)
    _add_side_filters(p)
    p.set_defaults(func=cmd_drill)

    p = sub.add_parser("accuracy",
                       help="Lichess-formula accuracy score for a PGN")
    p.add_argument("pgn")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    _add_review_time(p)
    _add_side_filters(p)
    p.set_defaults(func=cmd_accuracy)

    p = sub.add_parser("report",
                       help="write a static self-contained HTML report")
    p.add_argument("pgn")
    p.add_argument("-o", "--out", default="report.html",
                   help="output HTML path (default report.html)")
    p.add_argument("--title", default="Game review report")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    p.add_argument("--stats", default=None, metavar="FILE",
                   help="publish the evidence lab (W10) from the drill "
                        "stats file: the repeat-cause rate before vs "
                        "after the first drill day")
    p.add_argument("--no-board", action="store_true",
                   help="omit the interactive step-through board "
                        "(plain static tables only)")
    p.add_argument("--explorer", action="store_true",
                   help="fetch human-move shares for the weak-move "
                        "positions from the free Lichess explorer "
                        "(needs network; fails open offline)")
    p.add_argument("--ratings", default="1400", metavar="A,B,...",
                   help="explorer rating bands, comma-separated "
                        "(default 1400)")
    p.add_argument("--speeds", default="blitz,rapid", metavar="S,S",
                   help="explorer time controls (default blitz,rapid)")
    p.add_argument("--limit", type=int, default=6, metavar="N",
                   help="max explorer lookups per game (default 6)")
    p.add_argument("--adaptive", action="store_true",
                   help="experimental: spend more time on tactically loaded "
                        "positions (3x the review time)")
    _add_review_time(p)
    _add_engine_opts(p)
    _add_side_filters(p)
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("explorer",
                       help="what humans at a rating band play in your "
                            "weak-move positions (Lichess explorer)")
    p.add_argument("pgn")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    p.add_argument("--ratings", default="1400", metavar="A,B,...",
                   help="explorer rating bands, comma-separated "
                        "(default 1400)")
    p.add_argument("--speeds", default="blitz,rapid", metavar="S,S",
                   help="explorer time controls (default blitz,rapid)")
    p.add_argument("--limit", type=int, default=12, metavar="N",
                   help="max positions per game (default 12)")
    _add_side_filters(p)
    p.set_defaults(func=cmd_explorer)

    p = sub.add_parser("plan",
                       help="15-minute training plan from the review data")
    p.add_argument("pgn")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    _add_review_time(p)
    _add_side_filters(p)
    p.set_defaults(func=cmd_plan)
    p.add_argument("--stats", default=None, metavar="FILE",
                   help="drill stats file: with one, the plan leads with "
                        "the due drills from your memory schedule (W2.2)")
    p.set_defaults(func=cmd_plan)

    p = sub.add_parser("due",
                       help="positions your drill schedule says to review "
                            "today (SM-2-lite, W2.2)")
    p.add_argument("--stats", default="drill_stats.json", metavar="FILE",
                   help="the drill stats file (default drill_stats.json -- "
                        "the same file teacher drill --stats writes)")
    p.set_defaults(func=cmd_due)

    p = sub.add_parser("tiers",
                       help="difficulty tiers: the same cause drilled "
                            "at escalating depth -- recognise -> "
                            "explain -> play the full line (W5.2)")
    p.add_argument("pgn")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    _add_review_time(p)
    p.set_defaults(func=cmd_tiers)

    p = sub.add_parser("goals",
                       help="plan evolution: weekly goals from the "
                            "cause-count trends, graded next week "
                            "from the same data (W5.1)")
    p.add_argument("pgn")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    _add_review_time(p)
    p.set_defaults(func=cmd_goals)

    p = sub.add_parser("drift",
                       help="convert/defend drills: decisive evals "
                            "that drifted (W4.2: winning technique "
                            "failed, draw-necessary defense held)")
    p.add_argument("pgn")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    p.add_argument("--player", default=None, metavar="NAME",
                   help="analyze the games NAME played (header match, "
                        "case-insensitive)")
    p.add_argument("--color", default=None,
                   choices=("white", "black", "w", "b"),
                   help="the side YOU played in every game; without "
                        "--player/--color both sides are reported")
    _add_review_time(p)
    p.set_defaults(func=cmd_drift)

    p = sub.add_parser("endgame",
                       help="probe <= 7-men positions against a local "
                            "Syzygy tablebase and publish disagreements "
                            "with the engine (W4.1)")
    p.add_argument("pgn")
    p.add_argument("--syzygy", default=None, metavar="DIR",
                   help="directory with the Syzygy .rtbw/.rtbz files "
                        "(local, no network)")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    _add_review_time(p)
    p.set_defaults(func=cmd_endgame)

    p = sub.add_parser("repertoire",
                       help="your openings from YOUR corpus, ranked "
                            "most-played first, with the collapse spots "
                            "(W3.1: every claim replays on the board)")
    p.add_argument("pgn")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    p.add_argument("--player", default=None, metavar="NAME",
                   help="analyze the games NAME played (header match, "
                        "case-insensitive); their side per game comes "
                        "from the headers")
    p.add_argument("--color", default=None,
                   choices=("white", "black", "w", "b"),
                   help="the side YOU played in every game; without "
                        "--player/--color both sides are reported")
    _add_review_time(p)
    p.set_defaults(func=cmd_repertoire)

    p = sub.add_parser("deviations",
                       help="drills that fire where YOUR eval collapsed "
                            "out of book (W3.2: engine-judged, win%% "
                            "delta published)")
    p.add_argument("pgn")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    p.add_argument("--player", default=None, metavar="NAME",
                   help="analyze the games NAME played (header match, "
                        "case-insensitive)")
    p.add_argument("--color", default=None,
                   choices=("white", "black", "w", "b"),
                   help="whose mistakes are analyzed (default: both)")
    _add_review_time(p)
    p.set_defaults(func=cmd_deviations)

    p = sub.add_parser("opponents",
                       help="recurring opponent setups across your "
                            "corpus (W3.3: minimum-N gated, counts cite "
                            "games)")
    p.add_argument("pgn")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    p.add_argument("--player", default=None, metavar="NAME",
                   help="analyze the games NAME played (header match, "
                        "case-insensitive); the opponent is the other "
                        "side in each")
    p.add_argument("--color", default=None,
                   choices=("white", "black", "w", "b"),
                   help="the side YOU played (the opponent is the "
                        "other side); without --player/--color both "
                        "sides are reported")
    _add_review_time(p)
    p.set_defaults(func=cmd_opponents)

    p = sub.add_parser("summary",
                       help="one-page overview across all games in a PGN "
                            "(labels, accuracy, weakest game, top causes)")
    p.add_argument("--format", choices=("text", "json"), default="text",
                   help="output format (json: versioned schema, "
                        "docs/JSON_SCHEMA.md)")
    p.add_argument("pgn")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    _add_review_time(p)
    _add_side_filters(p)
    p.set_defaults(func=cmd_summary)

    p = sub.add_parser("export",
                       help="write the reviewed games back as annotated PGN "
                            "(?!/?/?? glyphs + verified comments)")
    p.add_argument("pgn")
    p.add_argument("-o", "--out", default="annotated.pgn",
                   help="output PGN path (default annotated.pgn)")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    p.add_argument("--variations", action="store_true",
                   help="also annotate PGN sidelines (candidate-move "
                        "labels as '(variation)' comments on the "
                        "variation nodes)")
    p.add_argument("--variations-limit", type=_positive_int, default=8,
                   metavar="N",
                   help="max sideline lines per game (default 8)")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("openings",
                       help="detect the opening of every game from a built-in "
                            "ECO table (no engine, no network)")
    p.add_argument("pgn")
    p.set_defaults(func=cmd_openings)

    p = sub.add_parser("trends",
                       help="compare two reviewed batches: accuracy, weak-move "
                            "rate, blunder rate, recurring causes")
    p.add_argument("old_pgn", help="the older batch (e.g. last month)")
    p.add_argument("new_pgn", help="the newer batch (e.g. this month)")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    p.set_defaults(func=cmd_trends)

    p = sub.add_parser("lab",
                       help="W10.1 evidence lab: the repeat-cause rate "
                            "before vs after your first drill day "
                            "(one corpus, dates do the split)")
    p.add_argument("pgn")
    p.add_argument("--stats", default=None, metavar="FILE",
                   help="the drill stats file (drill --stats writes "
                        "it); its earliest drill date splits the "
                        "corpus -- without it there is no split")
    _add_review_time(p)
    p.set_defaults(func=cmd_lab)

    p = sub.add_parser("bestmove",
                       help="one-shot: the engine's best move and eval "
                            "for a single FEN")
    p.add_argument("fen")
    p.add_argument("--depth", type=int, default=DEFAULT_DEPTH,
                   help=f"search depth (default {DEFAULT_DEPTH})")
    p.set_defaults(func=cmd_bestmove)

    p = sub.add_parser("drill-queue",
                       help="the actionable drill queue for a batch "
                            "(top positions with FENs, no interactivity)")
    p.add_argument("pgn")
    p.add_argument("--labels", default="missed_mate,blunder",
                   help="comma-separated labels or mate flags "
                        "(default missed_mate,blunder)")
    p.add_argument("--limit", type=int, default=5,
                   help="how many positions to show (default 5)")
    p.add_argument("--cache", default=None, metavar="FILE",
                   help="persistent JSON analysis cache")
    _add_side_filters(p)
    p.set_defaults(func=cmd_drill_queue)

    p = sub.add_parser("confidence",
                       help="the 80%% confidence floor report: per-kind "
                            "oracle-audit agreement, needs-fix playbook; "
                            "exit 1 while a measured kind is below the "
                            "floor")
    p.add_argument("--audit", default=None, metavar="FILE",
                   help="recompute from an oracle-audit --write-json "
                        "file (default: the pooled measured constants)")
    p.set_defaults(func=cmd_confidence)

    p = sub.add_parser("serve",
                       help="interactive analysis board in your browser "
                            "(localhost; threats/eval/best move per "
                            "position, play-mode commentary for legal "
                            "moves, why-not for illegal ones, hints)")
    p.add_argument("--host", default="127.0.0.1",
                   help="bind address (default 127.0.0.1 — localhost "
                        "only; 0.0.0.0 would expose your machine to "
                        "the network)")
    p.add_argument("--port", type=int, default=8080,
                   help="port to listen on (default 8080)")
    p.add_argument("--fen", default=None,
                   help="starting position FEN (default: standard start)")
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("uci",
                       help="UCI protocol mode: point a chess GUI (En "
                            "Croissant, Arena, Cute Chess) at the "
                            "teacher like at any engine.  Synchronous "
                            "search: stop is honored at move boundaries "
                            "and infinite searches cap at 5 s")
    p.set_defaults(func=cmd_uci)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command not in ("doctor", "import", "import-file",
                         "openings"):
        # import-file is a pure file operation: same class as
        # import -- no engine, so it must not demand one
        find_stockfish()  # fail early with the clear download message
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
