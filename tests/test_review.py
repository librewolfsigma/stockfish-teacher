"""Milestone 2 acceptance test: review a full PGN.

In this game White plays Qxf7+ (losing the queen for a pawn) and Black's
Kxf7 is the engine's best move — so Qxf7 must be labeled blunder and Kxf7
must be labeled best.
"""
from __future__ import annotations

import chess

from teacher.cache import AnalysisCache
from teacher.engine import Engine
from teacher.explain import format_report, review_pgn

PGN = "1. e4 e5 2. Qh5 Nc6 3. Qxf7+ Kxf7 4. Nf3"


def test_review_labels_hung_queen_and_best_reply(engine: Engine) -> None:
    entries = review_pgn(PGN, engine)
    assert len(entries) == 7
    qxf7 = entries[4]  # 3. Qxf7+
    assert qxf7.san == "Qxf7+" and qxf7.color == chess.WHITE
    assert qxf7.classification.label == "blunder"
    assert qxf7.classification.loss > 30

    kxf7 = entries[5]  # 3... Kxf7
    assert kxf7.san == "Kxf7" and kxf7.color == chess.BLACK
    assert kxf7.classification.label == "forced"  # the only legal move: chess.com Forced (W8)


def test_review_report_text(engine: Engine) -> None:
    report = format_report(review_pgn(PGN, engine))
    assert "Move 3. Qxf7+?? (blunder)" in report
    assert "Move 3... Kxf7 (forced)" in report  # W8: the only legal recapture is Forced, not Best


def test_cache_is_reused_across_moves(engine: Engine) -> None:
    cache = AnalysisCache()
    review_pgn(PGN, engine, cache)
    # the position after each move is re-analysed as the "before" of the next
    assert cache.stats()["hits"] >= 1
    assert cache.stats()["misses"] >= 7


def test_qxf7_block_no_false_trapped_and_net_8(engine: Engine) -> None:
    """Regression: the whole-review claims must hold on the printed text.

    The queen on f7 is attacked but NOT trapped (it was White's move —
    python-chess generates legal moves only for the side to move), and the
    material sentence must count the played move's own capture: net 8, not 9.
    """
    entries = review_pgn(PGN, engine)
    block = entries[4].render()  # 3. Qxf7+
    assert "trapped" not in block
    assert "8 points" in block
