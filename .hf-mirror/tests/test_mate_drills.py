"""Mate-flag drill tests (engine-backed): missed_mate and walked_into_mate
are selectable as first-class drill targets via --labels."""
from __future__ import annotations
from conftest import make_engine

MISSED_MATE_GAME = '[Event "Missed mate"]\n[Result "*"]\n\n' \
                   "1. e4 e5 2. Bc4 Bc5 3. Qh5 Nf6 4. d3 *\n"

WALKED_INTO_MATE_GAME = '[Event "Scholar"]\n[Result "1-0"]\n\n' \
                        "1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0\n"


def _review(pgn_text):
    from teacher.engine import Engine
    from teacher.explain import review_pgn_all
    with make_engine() as engine:
        return review_pgn_all(pgn_text, engine)


def test_missed_mate_is_drillable() -> None:
    from teacher.drill import build_drills
    entries = _review(MISSED_MATE_GAME)[0]
    # 4.d3?? had mate in one (4.Qxf7#) - the flag must be set, and the
    # flag must be selectable as a drill target on its own
    missed = [e for e in entries if e.classification.missed_mate]
    assert missed and missed[0].san == "d3"
    drills = build_drills(entries, labels=("missed_mate",))
    assert [d.san for d in drills] == ["d3"]


def test_walked_into_mate_is_drillable() -> None:
    from teacher.drill import build_drills
    entries = _review(WALKED_INTO_MATE_GAME)[0]
    drills = build_drills(entries, labels=("walked_into_mate",))
    assert drills and drills[0].san == "Nf6"  # walked into 4.Qxf7#


def test_flag_and_label_selection_do_not_duplicate() -> None:
    from teacher.drill import build_drills
    entries = _review(MISSED_MATE_GAME)[0]
    both = build_drills(entries, labels=("missed_mate", "blunder"))
    sans = [d.san for d in both]
    assert sans.count("d3") == 1  # one entry, one drill
