"""Adaptive analysis time (opt-in, experimental): tactically loaded
positions get a longer search.  Pure tests for the time rule plus one
engine smoke test that the review stays correct with adaptive on."""
from __future__ import annotations

import chess

from teacher.config import ADAPTIVE_TIME_MULTIPLIER, REVIEW_TIME_S
from teacher.engine import Engine
from teacher.explain import _analysis_time, review_pgn
from teacher.types import Fact


def _fact(kind: str) -> Fact:
    return Fact(kind=kind, side=chess.WHITE, squares=[], pieces=[], data={})


def test_quiet_position_gets_base_time() -> None:
    facts = [_fact("isolated_pawn"), _fact("passed_pawn")]
    assert _analysis_time(facts, REVIEW_TIME_S, adaptive=True) == REVIEW_TIME_S


def test_loaded_position_gets_multiplier() -> None:
    for kind in ("hanging", "mate_in_1", "mate_threat", "fork", "trapped"):
        facts = [_fact(kind)]
        assert _analysis_time(facts, REVIEW_TIME_S, adaptive=True) == (
            REVIEW_TIME_S * ADAPTIVE_TIME_MULTIPLIER), kind


def test_adaptive_off_is_always_base() -> None:
    facts = [_fact("hanging")]
    assert _analysis_time(facts, REVIEW_TIME_S, adaptive=False) == REVIEW_TIME_S


def test_cli_review_accepts_adaptive_flag() -> None:
    from teacher.cli import build_parser
    args = build_parser().parse_args(["review", "game.pgn", "--adaptive"])
    assert args.adaptive is True
    args_plain = build_parser().parse_args(["review", "game.pgn"])
    assert args_plain.adaptive is False


YOU_MISSED_PGN = "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. a3 Nf6 5. h3 d6"


def test_review_with_adaptive_smoke(engine: Engine, monkeypatch) -> None:
    # the gate is tested in tests/test_consequence.py; this pins the
    # adaptive-time-budget mechanics under the documented kill-switch
    monkeypatch.setenv("TEACHER_NO_CONSEQUENCE", "1")
    entries = review_pgn(YOU_MISSED_PGN, engine, adaptive=True)
    d6 = entries[9]
    assert d6.san == "d6"
    assert d6.what_happened and d6.what_happened[0].startswith("You missed that")
