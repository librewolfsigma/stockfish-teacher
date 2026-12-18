"""The HTML report names each game's opening (engine-backed)."""
from __future__ import annotations
from conftest import make_engine

SCHOLAR = '[Event "Scholar"]\n[Result "1-0"]\n\n' \
          "1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0\n"


def test_report_shows_opening_per_game() -> None:
    from teacher.engine import Engine
    from teacher.explain import review_pgn_all
    from teacher.report import build_report
    with make_engine() as engine:
        reviews = review_pgn_all(SCHOLAR, engine)
    html = build_report(reviews, title="t")
    # W8: the game's full sequence resolves through the real table's
    # deepest node -- the Svenonius transposition (1.e4 e5 2.Bc4 Nc6
    # 3.f4 lines) -- not the old 3-ply fallback name (the broken parse
    # era).  Pure table match, so the assertion is engine-independent.
    assert ("<b>Opening:</b> King&#x27;s Gambit Declined: Classical, "
            "Svenonius Variation (C30)") in html
