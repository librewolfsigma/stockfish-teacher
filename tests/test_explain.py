"""Milestone 4 tests: templates render every fact, weak moves get the full
explanation block, best moves stay one line."""
from __future__ import annotations

import chess

from positions import POSITIONS, SCHOLAR_FEN, build
from teacher.engine import Engine
from teacher.explain import format_report, review_pgn
from teacher.features import collect_facts
from teacher.templates import render_fact
from teacher.types import LineEval

PGN = "1. e4 e5 2. Qh5 Nc6 3. Qxf7+ Kxf7 4. Nf3"


def test_blunder_gets_full_block(engine: Engine) -> None:
    entries = review_pgn(PGN, engine)
    qxf7 = entries[4]
    assert qxf7.header() == "Move 3. Qxf7+?? (blunder)"
    assert qxf7.what_happened, "a blunder must quote at least one verified fact"
    assert qxf7.why_it_matters is not None
    assert "win chance falls from" in qxf7.why_it_matters
    assert qxf7.better is not None and qxf7.better.startswith("Better: ")


def test_best_move_stays_one_line(engine: Engine) -> None:
    entries = review_pgn(PGN, engine)
    kxf7 = entries[5]
    assert kxf7.header() == "Move 3... Kxf7 (best)"
    assert kxf7.what_happened == [] and kxf7.why_it_matters is None
    assert kxf7.better is None


def test_report_has_no_leftover_slots(engine: Engine) -> None:
    report = format_report(review_pgn(PGN, engine))
    assert "{" not in report and "}" not in report
    assert "None" not in report
    assert "Move 3. Qxf7+?? (blunder)" in report


def test_every_fact_kind_renders_from_both_perspectives() -> None:
    """Walk every hand-built position, render every fact both ways: no
    template may leave a slot unfilled or print None."""
    seen_kinds: set[str] = set()
    for name, pieces in POSITIONS.items():
        board = chess.Board(SCHOLAR_FEN) if pieces is None else build(pieces)
        for fact in collect_facts(board):
            seen_kinds.add(fact.kind)
            for perspective in (chess.WHITE, chess.BLACK):
                text = render_fact(fact, perspective)
                assert text and "{" not in text and "None" not in text, (
                    f"{name}/{fact.kind}: {text!r}"
                )
    # material_change only appears when a line is analysed, so render one here
    board = build({"e1": "K", "d1": "Q", "e8": "k", "d5": "n"})
    line = LineEval(moves=[chess.Move.from_uci("d1d5")], cp=None, mate=None, depth=10)
    fact = [f for f in collect_facts(board, line=line) if f.kind == "material_change"][0]
    assert "You win" in render_fact(fact, chess.WHITE)
    assert "You lose" in render_fact(fact, chess.BLACK)
    assert "material_balance" in seen_kinds and "hanging" in seen_kinds
