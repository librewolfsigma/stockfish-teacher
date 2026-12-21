"""The CLI command bodies: one cmd_<name>(args) -> int per subcommand,
plus their private helpers.

Extracted verbatim from cli.py in W11 (the split round); cli.py keeps
the docstring, the parser, main() and the re-export surface the tests
pin.  Two commands late-bind names through teacher.cli's namespace at
CALL time (the original resolved them as cli.py module globals, and
tests monkeypatch exactly that): cmd_drill -> run_session /
run_socratic_session (tests/test_v070, tests/test_w9_voice) and
cmd_import -> import_games (tests/test_import_file)."""
from __future__ import annotations

import argparse
import sys

import chess

from .accuracy import accuracy_report
from .bestmove import bestmove_text
from .cache import AnalysisCache
from .config import REVIEW_TIME_S
from .confidence import NEEDS_FIX_PLAYBOOK, THRESHOLD, floor_report
from .deviations import deviation_drills, deviation_report
from .doctor import run as doctor_run
from .drill import (build_drills, drill_context, due_fens,
                    load_stats, queue_report)
from .drift import drift_drills, drift_report, user_result
from .engine import Engine
from .evolution import goals_report
from .explain import format_report, review_pgn_all
from .explorer import fetch_stats, format_stats, weak_move_fens
from .export import export_to_file
from .filecache import FileAnalysisCache
from .hints import hint
from .import_games import save_pgn_report
from .lab import lab_report
from .openings import openings_report
from .opponents import opponents_report
from .patterns import pattern_report
from .plan import plan_text
from .play import play_interactive
from .repertoire import repertoire_lines, repertoire_report
from .report import (read_game_clocks_from_text, read_game_headers_from_text,
                     report_to_file)
from .serve import serve as serve_run
from .summary import summary_report
from .tablebase import Tablebase, endgame_probes, endgame_report
from .tiers import tiers_report
from .trends import trends_report
from .why_not import threats, why_not
from .cli_shared import (_engine_kwargs, _filter_sides, _read_pgn_arg,
                         _review_with_cache, _variation_reviews)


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
    # W11: import_games stays resolvable through teacher.cli's namespace
    # at CALL time (the original resolved it as a cli.py module global;
    # tests/test_import_file monkeypatches exactly that attribute to
    # fake the fetch)
    import teacher.cli as _facade
    text = _facade.import_games(args.site, args.user, max_games=args.games,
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
        # W11: run_session / run_socratic_session stay resolvable through
        # teacher.cli's namespace at CALL time -- the original resolved
        # them as cli.py module globals and tests script the drill REPL
        # by monkeypatching exactly those attributes (tests/test_v070,
        # tests/test_w9_voice)
        import teacher.cli as _facade
        (_facade.run_socratic_session if args.socratic
         else _facade.run_session)(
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
