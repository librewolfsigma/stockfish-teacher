"""Command line interface.

    python -m teacher.cli review <pgn-file|->      label + explain every move
    python -m teacher.cli why-not <fen> <move>     why is this move not best?
    python -m teacher.cli threats <fen>            what does the opponent threaten?
    python -m teacher.cli hint <fen> [1|2|3]       progressive hint
    python -m teacher.cli play [--elo N] [--color w|b]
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

from .config import find_stockfish
from .cache import AnalysisCache
from .doctor import package_version, run as doctor_run
from .engine import Engine
from .explain import format_report, review_pgn_all
from .hints import hint
from .play import play_interactive
from .why_not import threats, why_not


def _read_pgn_arg(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def cmd_review(args: argparse.Namespace) -> int:
    pgn_text = _read_pgn_arg(args.pgn)
    with Engine() as engine:
        reviews = review_pgn_all(pgn_text, engine, adaptive=args.adaptive)
        for i, entries in enumerate(reviews):
            if len(reviews) > 1:
                print(f"=== Game {i + 1} of {len(reviews)} ===")
            print(format_report(entries))
    return 0


def cmd_why_not(args: argparse.Namespace) -> int:
    with Engine() as engine:
        print(why_not(args.fen, args.move, engine, AnalysisCache()))
    return 0


def cmd_threats(args: argparse.Namespace) -> int:
    with Engine() as engine:
        print(threats(args.fen, engine, AnalysisCache()))
    return 0


def cmd_hint(args: argparse.Namespace) -> int:
    with Engine() as engine:
        print(hint(args.fen, args.level, engine, AnalysisCache()))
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
    )
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    return doctor_run()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="teacher", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version",
                        version=f"teacher {package_version()}",
                        help="print the package version and exit")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("review", help="review a PGN file ('-' for stdin)")
    p.add_argument("pgn")
    p.add_argument("--adaptive", action="store_true",
                   help="experimental: spend more time on tactically loaded "
                        "positions (3x the review time)")
    p.set_defaults(func=cmd_review)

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
    p.set_defaults(func=cmd_play)

    p = sub.add_parser("doctor",
                       help="diagnose the installation (engines, weights, versions)")
    p.set_defaults(func=cmd_doctor)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command != "doctor":
        find_stockfish()  # fail early with the clear download message
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
