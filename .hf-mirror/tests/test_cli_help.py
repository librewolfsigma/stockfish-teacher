"""S39: every `teacher --help` surface must FORMAT, not crash.

argparse interpolates `%`-specifiers in help strings at format time,
not at build time: a bare `win% delta` in a subcommand's listing help
is read as a `%d` conversion against a dict and crashes
(`TypeError: %d format: a real number is required, not dict`).  This
broke `teacher --help` (and `python -m teacher --help`, the nightly
oracle-audit's entry point) with exit 1 while every actual command
still worked — green suites never build help text.

Pinned twice: the known offenders, and a SWEEP that formats the main
parser plus every subcommand recursively — a future `%` in any help
string fails CI here instead of on a user's terminal.
"""
from __future__ import annotations

import argparse

from teacher.cli import build_parser


def _walk(parser: argparse.ArgumentParser, path: str = "main"):
    parser.format_help()  # raises on any unescaped % in help text
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, sub in action.choices.items():
                _walk(sub, f"{path}/{name}")


def test_known_offenders_render() -> None:
    parser = build_parser()
    main_help = parser.format_help()
    assert "usage:" in main_help
    # the escaped win%% help renders as literal "win% delta" in the
    # subcommand LISTING (it lives on the pseudo actions, not the
    # subparser's own help)
    assert "win% delta" in main_help


def test_every_help_surface_formats() -> None:
    _walk(build_parser())
