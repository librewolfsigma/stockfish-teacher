"""The README's sample output must match the tool's real labels on the
shipped sample PGN.  Labels only, two tiers (win% numbers legitimately
vary with the engine version and hardware, so they are not asserted):

- STRICT for threshold-independent labels: Nf6?? is a blunder (it walks
  into Qxf7#) and Qxf7# is best (a delivered mate is the engine's top
  move) on every Stockfish build.
- TOLERANT for near-equal quiet moves: e4/e5/Bc4/Nc6/Qh5 sit on the
  best/good boundary (a 5-point loss decides) and flip between "best" and
  "good" across Stockfish builds (CI's apt build says Qh5=good, local
  SF19 says best); the README block is one captured run.  The test only
  requires that this build does not slander them.

Engine-backed test: skips cleanly when no Stockfish is available."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from teacher.config import REVIEW_TIME_S
from teacher.engine import Engine
from teacher.explain import review_pgn_all
from conftest import make_engine

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
SAMPLE = ROOT / "examples" / "sample.pgn"

# W8: Qxf7# is `forced` -- every alternative forfeits the mate (the
# taxonomy gives the only-reasonable-move no credit)
STRICT_LABELS = {"Nf6??": "blunder", "Qxf7#": "forced"}
QUIET_MOVES = {"e4", "e5", "Bc4", "Nc6", "Qh5"}


def readme_labels() -> dict[str, str]:
    """san (as annotated in the README) -> label parsed from the block."""
    block = README.split("Real output of that exact game:")[1]
    text = block.split("```text")[1].split("```")[0]
    labels: dict[str, str] = {}
    for san, label in re.findall(r"Move \d+\.{1,3} (\S+) \((\w+)\)", text):
        labels[san] = label
    return labels


def _plain(san: str) -> str:
    """Strip check/mate/annotation marks: README shows 'Nf6??', the review
    entry carries the plain SAN 'Nf6' (marks are render decoration)."""
    return san.rstrip("?!#+")


def test_readme_move_labels_match_the_tool() -> None:
    expected = readme_labels()
    assert set(expected) == {"e4", "e5", "Bc4", "Nc6", "Qh5", "Nf6??", "Qxf7#"}
    pgn_text = SAMPLE.read_text(encoding="utf-8")
    with make_engine() as engine:
        entries = review_pgn_all(pgn_text, engine, time_s=REVIEW_TIME_S)[0]
    actual = {_plain(entry.san): entry.classification.label for entry in entries}
    for san, label in expected.items():
        actual_label = actual.get(_plain(san))
        if san in STRICT_LABELS:
            assert actual_label == label, (
                f"README says {san} -> {label!r}, the tool says "
                f"{actual_label!r} (this label is engine-independent, so the "
                "README sample output is stale or the labelling broke)")
        else:
            # TOLERANT band (B3 widened it): under the Lichess-aligned
            # thresholds a quiet move losing 5-10 win% is legitimately an
            # "inaccuracy" — that is the published standard, not slander.
            # Slander = mistake/blunder on a near-equal quiet move.
            assert _plain(san) in QUIET_MOVES and actual_label in ("best", "excellent", "good", "inaccuracy",
                                "book", "forced"), (
                f"README shows {san} -> {label!r}; this Stockfish build says "
                f"{actual_label!r} (quiet moves may sit anywhere from best to "
                "inaccuracy by build, but no build may call them mistake/blunder)")
