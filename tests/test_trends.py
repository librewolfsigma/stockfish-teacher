"""Trends tests (engine-backed over two small batches)."""
from __future__ import annotations
from conftest import make_engine

OLD_BATCH = '[Event "Scholar"]\n[Result "1-0"]\n\n' \
            "1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0\n"
NEW_BATCH = '[Event "Solid"]\n[Result "1-0"]\n\n' \
            "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O b5 1/2-1/2\n"


def _review(pgn_text):
    from teacher.engine import Engine
    from teacher.explain import review_pgn_all
    with make_engine() as engine:
        return review_pgn_all(pgn_text, engine)


def test_trends_reports_accuracy_and_rates() -> None:
    from teacher.trends import trends_report
    old, new = _review(OLD_BATCH), _review(NEW_BATCH)
    text = trends_report(old, new)
    assert text.startswith("trends: old batch (1 game(s), 7 moves) "
                           "vs new batch (1 game(s), 10 moves)")
    assert "- accuracy:" in text and "->" in text
    assert "weak moves per 100:" in text and "blunders per 100:" in text
    assert "recurring verified causes" in text
    assert "->" in text.split("causes")[1]  # counts compared old -> new


def test_trends_per_opening() -> None:
    from teacher.trends import trends_report
    # same game in both batches: the shared opening is compared
    old = _review(OLD_BATCH)
    text = trends_report(old, old)
    assert "per-opening accuracy (old -> new, shared openings):" in text
    # W8: with the real table loading, the game's book node is the
    # Svenonius transposition (1.e4 e5 2.Bc4 Nc6 3.f4 lines)
    assert "- King's Gambit Declined: Classical, Svenonius Variation (C30): " \
        in text and "%" in text
    # a batch with a different opening: the Ruy Lopez appears as "new in
    # this batch" (no shared opening between the two batches)
    new = _review(NEW_BATCH)  # 1.e4 e5 2.Nf3 Nc6 3.Bb5 = Ruy Lopez
    text2 = trends_report(old, new)
    assert "new in this batch: Ruy Lopez: Morphy Defense (C78)" in text2


def test_trends_is_deterministic() -> None:
    from teacher.trends import trends_report
    old, new = _review(OLD_BATCH), _review(NEW_BATCH)
    assert trends_report(old, new) == trends_report(old, new)
