"""P2 master-round guard tests for already-fixed audit items
(4 wording, 11 crash-safe __enter__, 12 download script, 30 equal trades)
plus textual guards that keep the fixes from regressing."""
from __future__ import annotations

import chess
import pytest

from teacher.types import Fact


# --- item 4: mobility wording names its metric, never "available squares" ---
# (the metric itself changed from attacked squares to LEGAL destinations by
# owner-approved verdict remediation item 1, 2026-12-07; the guard's point
# stands: the rendered wording must name the metric actually counted)

def test_mobility_wording_names_legal_squares() -> None:
    # positional facts render through render_positional_reason, not
    # render_fact (they are quiet-move reasons, not weak-move facts)
    from teacher.explain import render_positional_reason
    fact = Fact(kind="mobility_gain", side=chess.WHITE,
                data={"piece": "knight", "before": 3, "after": 7})
    text = render_positional_reason(fact)
    assert "legal squares" in text
    assert "available" not in text
    assert "attacked squares" not in text


# --- item 11: a failed configure() terminates the child and re-raises -------

def test_failed_configure_terminates_the_engine_process(monkeypatch) -> None:
    import chess.engine

    from teacher.engine import Engine

    closed = {"count": 0}

    class FakeChild:
        id = {"name": "Fake SF 0.0"}

        def configure(self, options):
            raise RuntimeError("configure exploded")

        def close(self):
            closed["count"] += 1

        def quit(self):  # must never be reached from a failed __enter__
            raise AssertionError("quit called after a failed configure")

    monkeypatch.setattr(chess.engine.SimpleEngine, "popen_uci",
                        lambda path: FakeChild())
    engine = Engine(path="/nonexistent/stockfish")
    with pytest.raises(RuntimeError, match="configure exploded"):
        engine.__enter__()
    assert closed["count"] == 1, "the child process was not terminated"
    assert engine._se is None


def test_maia_engine_enter_uses_the_same_crash_guard() -> None:
    # textual guard: MaiaEngine.__enter__ must terminate the child on a
    # failed configure exactly like Engine.__enter__ does
    import pathlib

    src = (pathlib.Path(__file__).resolve().parent.parent
           / "teacher" / "maia.py").read_text(encoding="utf-8")
    enter = src[src.index("def __enter__"):]
    body = enter[:enter.index("return self")]
    assert "except BaseException" in body
    assert ".close()" in body and "raise" in body


# --- item 12: download_maia.sh is allowlisted, argv-based, portable ---------

def test_download_maia_script_safety_properties() -> None:
    import pathlib

    root = pathlib.Path(__file__).resolve().parent.parent
    script = (root / "scripts" / "download_maia.sh").read_text(encoding="utf-8")
    assert 'ALLOWED_ELO="1100 1200 1300 1400 1500 1600 1700 1800 1900"' in script
    assert 'case " $ALLOWED_ELO " in' in script, "allowlist gate missing"
    assert "int(sys.argv[1])" in script, "ELO must reach python as argv"
    assert "shasum -a 256" in script, "macOS sha256 fallback missing"
    assert "sha256sum" in script


# --- item 30: an equal trade never says win/lose 0 points -------------------

def test_equal_trade_gets_its_own_sentence() -> None:
    from teacher.templates import render_fact
    fact = Fact(kind="material_change", side=chess.WHITE, pieces=["N", "N"],
                data={"equal": True, "delta_white_minus_black": 0,
                      "captured": ["N", "N"], "plies": 2,
                      "replay_fen": chess.STARTING_FEN})
    text = render_fact(fact, chess.WHITE)
    assert "equal trade" in text.lower()
    assert "0 point" not in text.lower()
    assert "win" not in text.lower() and "lose" not in text.lower()
