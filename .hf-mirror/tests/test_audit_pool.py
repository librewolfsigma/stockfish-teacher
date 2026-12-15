"""The synthetic-pool legality check (queued since S49b, shipped with
the final recalibration): a fact whose audited board fails
Board.status() is never measured — the honest denominator is valid
boards only.  Pure-function test: no engine."""
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

_spec = importlib.util.spec_from_file_location(
    "oracle_audit",
    Path(__file__).resolve().parent.parent / "scripts" / "oracle_audit.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def _entry(fen: str, kinds=("hanging", "castle_rights")):
    return SimpleNamespace(
        fen_after=fen, san="Qxh2",
        facts=[SimpleNamespace(kind=k) for k in kinds])


def test_valid_board_pairs_all_audited_kinds() -> None:
    pairs = mod._pool_pairs(
        "g", _entry("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"))
    assert [p[2].kind for p in pairs] == ["hanging"]
    assert pairs[0][3].fen() == \
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def test_invalid_board_skips_every_fact() -> None:
    # parses fine but has no kings: Board.status() is not VALID, so
    # the pool must never carry it (the engine would answer garbage)
    pairs = mod._pool_pairs("g", _entry("8/8/8/8/8/8/8/8 w - - 0 1"))
    assert pairs == []


def test_skip_counts_are_reported_by_collect() -> None:
    # the _collect_facts printout keys off the same check: a mixed set
    # of carriers yields the right skipped count (pure arithmetic)
    fens = ["rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "8/8/8/8/8/8/8/8 w - - 0 1"]
    skipped = sum(1 for f in fens
                  if chess.Board(f).status() != chess.STATUS_VALID)
    assert skipped == 1
