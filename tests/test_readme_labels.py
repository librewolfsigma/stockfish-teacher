"""The README's sample output must match the tool's real labels on the
shipped sample PGN.  Labels only: win% numbers legitimately vary with the
engine version and hardware, so they are not asserted.

Engine-backed test: skips cleanly when no Stockfish is available."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from teacher.config import REVIEW_TIME_S
from teacher.engine import Engine
from teacher.explain import review_pgn_all

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
SAMPLE = ROOT / "examples" / "sample.pgn"


def readme_labels() -> dict[str, str]:
    """san -> label parsed from the README's captured output block."""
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
    with Engine() as engine:
        entries = review_pgn_all(pgn_text, engine, time_s=REVIEW_TIME_S)[0]
    actual = {_plain(entry.san): entry.classification.label for entry in entries}
    for san, label in expected.items():
        assert actual.get(_plain(san)) == label, (
            f"README says {san} -> {label!r}, the tool says "
            f"{actual.get(_plain(san))!r} (README sample output is stale)")
