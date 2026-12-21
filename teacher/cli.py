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

# python-chess logs a warning whenever a null-move probed position reaches the
# engine; that is normal operation for `threats`, not something to show users.
logging.getLogger("chess").setLevel(logging.ERROR)

# W11 split: the command bodies live in cli_commands, the shared
# review/option helpers in cli_shared; this module keeps the docstring,
# build_parser(), main() and the re-export surface the tests pin.
# Re-exports pinned by the suite: tests call cli._filter_sides directly
# (tests/test_v030), monkeypatch cli.run_session / cli.run_socratic_session
# (tests/test_v070, tests/test_w9_voice), cli.import_games
# (tests/test_import_file) and cli.find_stockfish (tests/test_v060,
# tests/test_import_file); importing them here keeps those attributes
# settable AND effective (the commands that consume them late-bind
# through this namespace at call time).
from .bestmove import DEFAULT_DEPTH
from .cli_commands import (cmd_accuracy, cmd_bestmove, cmd_confidence,
                           cmd_deviations, cmd_doctor, cmd_drift,
                           cmd_drill, cmd_drill_queue, cmd_due,
                           cmd_endgame, cmd_explorer, cmd_export,
                           cmd_explore, cmd_goals, cmd_hint, cmd_import,
                           cmd_import_file, cmd_lab, cmd_openings,
                           cmd_opponents, cmd_patterns, cmd_plan, cmd_play,
                           cmd_report, cmd_repertoire, cmd_review,
                           cmd_serve, cmd_summary, cmd_tiers, cmd_trends,
                           cmd_threats, cmd_uci, cmd_why_not)
# the drill session functions are re-exported from their true source:
# cmd_drill (in cli_commands) late-binds them through THIS namespace at
# call time, so a monkeypatch of cli.run_session / cli.run_socratic_session
# keeps working exactly as it did before the split
from .drill import run_socratic_session, run_session
from .cli_shared import (_add_engine_opts, _add_review_time,
                         _add_side_filters, _filter_sides, _positive_int)
from .config import find_stockfish
from .doctor import package_version
from .import_games import import_games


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
