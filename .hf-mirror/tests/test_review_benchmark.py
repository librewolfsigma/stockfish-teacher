"""Engine-backed review regression subset (scripts/benchmark_review.py runs
the full 6-game benchmark offline; these four assertions are the version-
robust core that must hold for any reasonable Stockfish)."""
from __future__ import annotations

from teacher.engine import Engine
from teacher.explain import review_pgn_all

SCHOLAR = "1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7#"
OPERA_TO_THIRTEEN = (
    "1.e4 e5 2.Nf3 d6 3.d4 Bg4 4.dxe5 Bxf3 5.Qxf3 dxe5 6.Bc4 Nf6 7.Qb3 Qe7 "
    "8.Nc3 c6 9.Bg5 b5 10.Nxb5 cxb5 11.Bxb5+ Nbd7 12.0-0-0 Rd8 13.Rxd7 Rxd7 "
    "14.Rd1 Qe6"
)
LEGAL = "1.e4 e5 2.Bc4 d6 3.Nf3 Bg4 4.Nc3 g6 5.Nxe5 Bxd1 6.Bxf7+ Ke7 7.Nd5#"
PETROFF = "1.e4 e5 2.Nf3 Nf6 3.Nxe5 d6 4.Nf3 Nxe4 5.Qe2 Qe7 6.d3 Nf6 7.Bg5 Qxe2+"


def _entry(engine: Engine, pgn: str, san: str):
    entries = review_pgn_all(pgn, engine)[0]
    return next(e for e in entries if e.san == san)


def test_scholar_knight_walks_into_mate(engine: Engine) -> None:
    """3...Nf6?? allows Qxf7# -- the threshold-independent flag must fire."""
    entry = _entry(engine, SCHOLAR, "Nf6")
    assert entry.classification.walked_into_mate is True


def test_opera_exchange_sacrifice_is_the_engine_best(engine: Engine) -> None:
    """13.Rxd7!! wins the exchange by force: the famous sacrifice must be
    the engine's best move (or within noise of it), never a slandered
    blunder."""
    entry = _entry(engine, OPERA_TO_THIRTEEN, "Rxd7")
    assert entry.classification.label == "best"


def test_legal_greedy_queen_grab_crashes_the_win_pct(engine: Engine) -> None:
    """5...Bxd1?? takes the poisoned queen and walks into Nd5#.

    v0.4.0 WDL note: black's position before the grab already reads
    99.9% lost, so the numeric drop saturates (loss 0.1) and the label
    comes from the verified mate fact instead — the WDL-saturation
    guard floors it out of best/good (a 'best' label would have kept
    the move out of the drill queue)."""
    entry = _entry(engine, LEGAL, "Bxd1")
    assert entry.classification.walked_into_mate is True
    assert entry.classification.loss < 20  # WDL says: already ~lost
    assert entry.classification.label not in ("best", "good")


def test_petroff_queen_trade_is_not_slandered(engine: Engine) -> None:
    """7...Qxe2+ is a clean queen trade (Bf1 recaptures -- BOTH bishops are
    home); the review must not call it worse than good."""
    entry = _entry(engine, PETROFF, "Qxe2+")
    assert entry.classification.label in {"best", "good"}
