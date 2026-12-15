"""Reviewed positional cases in CI (Fix-6, external verdict item 4).

The 15 cases proposed in tests/unreviewed_positional_cases.json are now
individually resolved in tests/reviewed_positional_cases.json (decision +
note per case; see scripts/make_reviewed_cases.py).  This test imports the
REVIEWED file on every CI run: kinds AND fact data must reproduce exactly.
A case whose decision is not an approval must never reach this file --
the guard below fails the suite if one does.
"""
from __future__ import annotations

import json
from pathlib import Path

import chess
import pytest

from teacher.features.positional import positional_reasons

DATA = json.loads(
    (Path(__file__).resolve().parent
     / "reviewed_positional_cases.json").read_text())

CASES = DATA["cases"]


def test_reviewed_file_contains_only_approved_cases() -> None:
    # a rejected or undecided case must stay out of CI -- the reviewed
    # file may only carry cases whose adjudication is an approval
    assert CASES, "reviewed file is empty"
    for case in CASES:
        assert case["decision"].startswith("APPROVED"), \
            f"non-approved case in CI: {case['uci']} ({case['decision']})"


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["uci"])
def test_reviewed_case_reproduces(case: dict) -> None:
    board = chess.Board(case["fen"])
    facts = positional_reasons(board, chess.Move.from_uci(case["uci"]))
    got = {f.kind: f.data for f in facts}
    assert [f.kind for f in facts] == case["expected_kinds"], \
        f"case {case['uci']}: kinds {list(got)} != {case['expected_kinds']}"
    assert got == case["expected_facts"], f"case {case['uci']}: data {got}"
