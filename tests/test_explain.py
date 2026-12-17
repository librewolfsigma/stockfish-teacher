"""Milestone 4 tests: templates render every fact, weak moves get the full
explanation block, best moves stay one line."""
from __future__ import annotations

import chess
import pytest

from positions import POSITIONS, SCHOLAR_FEN, build
from teacher.engine import Engine
from teacher.explain import format_report, review_pgn, review_pgn_all
from teacher.features import collect_facts
from teacher.templates import render_fact
from teacher.types import Fact, LineEval

PGN = "1. e4 e5 2. Qh5 Nc6 3. Qxf7+ Kxf7 4. Nf3"


def test_blunder_gets_full_block(engine: Engine) -> None:
    entries = review_pgn(PGN, engine)
    qxf7 = entries[4]
    assert qxf7.header() == "Move 3. Qxf7+?? (blunder)"
    assert qxf7.what_happened, "a blunder must quote at least one verified fact"
    assert qxf7.why_it_matters is not None
    assert "win chance falls from" in qxf7.why_it_matters
    assert qxf7.better is not None and qxf7.better.startswith("Better: ")
    # material names the trade, not an ambiguous flat list
    assert "a queen for a pawn" in qxf7.why_it_matters
    # What happened shows only causes: the pawn shield has nothing to do
    # with Qxf7+ dropping the queen
    assert "pawn shield" not in qxf7.render()
    # the Better line states what the best move does (Bc4 defends f7, so
    # Qxf7# is a verified mate threat), not the generic fallback
    assert qxf7.better == "Better: Bc4 because it threatens Qxf7#"


def test_best_move_stays_one_line(engine: Engine) -> None:
    entries = review_pgn(PGN, engine)
    kxf7 = entries[5]
    assert kxf7.header() == "Move 3... Kxf7 (forced)"
    assert kxf7.what_happened == [] and kxf7.why_it_matters is None
    assert kxf7.better is None


def test_report_has_no_leftover_slots(engine: Engine) -> None:
    report = format_report(review_pgn(PGN, engine))
    assert "{" not in report and "}" not in report
    assert "None" not in report
    assert "Move 3. Qxf7+?? (blunder)" in report


MULTI_GAME_PGN = (
    "1. e4 e5 2. Qh5 Nc6 3. Qxf7+ Kxf7 4. Nf3\n\n"
    "1. d4 d5 2. c4 e6 3. Nc3 Nf6\n"
)


def test_review_pgn_all_reviews_every_game(engine: Engine) -> None:
    reviews = review_pgn_all(MULTI_GAME_PGN, engine)
    assert len(reviews) == 2
    assert [e.san for e in reviews[0]][:4] == ["e4", "e5", "Qh5", "Nc6"]
    assert len(reviews[0]) == 7 and len(reviews[1]) == 6


def test_review_pgn_returns_only_the_first_game(engine: Engine) -> None:
    entries = review_pgn(MULTI_GAME_PGN, engine)
    assert len(entries) == 7  # game 2's six plies are not included


def test_review_pgn_no_games_raises(engine: Engine) -> None:
    for text in ("", "\n\n"):
        with pytest.raises(ValueError):
            review_pgn_all(text, engine)
        with pytest.raises(ValueError):
            review_pgn(text, engine)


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


def test_pawn_shield_renders_square_names_not_a_list() -> None:
    """Regression: the missing_pawn_shield template had no _DERIVED helper,
    so the slot rendered the raw Python list ("missing its pawn shield on
    ['e2']")."""
    fact = Fact(
        kind="missing_pawn_shield",
        side=chess.WHITE,
        squares=[chess.E2, chess.F2, chess.G2],
        data={"missing": ["e2", "f2", "g2"], "shield": []},
    )
    text = render_fact(fact, chess.WHITE)
    assert "missing its pawn shield on e2, f2 and g2." in text
    assert "[" not in text and "'" not in text


def test_one_point_is_singular() -> None:
    """Regression: "1 points of material" — the unit was hard-coded plural."""
    fact = Fact(
        kind="material_change",
        side=chess.WHITE,
        pieces=["p"],
        data={"delta_white_minus_black": 100, "captured": ["p"]},
    )
    assert "You lose 1 point of material (a pawn)." in render_fact(fact, chess.BLACK)
    assert "You win 1 point of material (a pawn)." in render_fact(fact, chess.WHITE)


def test_long_capture_sequence_is_summarised() -> None:
    """Regression: a long engine line chains many captures for a tiny net;
    itemising all of them buries the number (Opera Game: nine pieces for
    0.6 points)."""
    trade = Fact(kind="material_change", side=chess.WHITE,
                 data={"delta_white_minus_black": 100,
                       "captured": ["n", "P", "P"]})
    assert "You lose 1 point of material (a knight for two pawns)." \
        in render_fact(trade, chess.BLACK)
    five = Fact(kind="material_change", side=chess.WHITE,
                data={"delta_white_minus_black": 60,
                      "captured": ["p", "n", "b", "r", "q"]})
    text = render_fact(five, chess.BLACK)
    assert "in the sequence of captures" in text
    assert "(" not in text
