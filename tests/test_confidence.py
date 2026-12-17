"""Confidence system tests: the 80% floor is measured data, enforced in
the drill queue, and fail-closed on unmeasured kinds (2026-12-09
directive: anything below the floor needs an immediate fix)."""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

MISSED_MATE_GAME = '[Event "Missed mate"]\n[Result "*"]\n\n' \
                   "1. e4 e5 2. Bc4 Bc5 3. Qh5 Nf6 4. d3 *\n"


def _review(pgn_text):
    from conftest import make_engine
    from teacher.engine import Engine
    from teacher.explain import review_pgn_all
    with make_engine() as engine:
        return review_pgn_all(pgn_text, engine)


def test_measured_rates_match_the_cited_audit() -> None:
    # the constants come from the FINAL recalibration audit of
    # 2026-12-14 (--sample 200 post-shuffle, --games 8 seeded pool,
    # oracle depth 10; audit_final.json; table in PROGRESS.md) — the
    # first completed audit with both consequence gates in the
    # pipeline.  The S49b raw hanging 40.9% measured the UNGATED
    # pipeline; the consequence gate lifted it above the floor, which
    # is the whole point of the gate.  Trapped remains sparse and
    # below the floor (the W1.5 fork precedent: measured honestly,
    # fixed next).
    from teacher.confidence import KIND_AGREEMENT, THRESHOLD, kind_rate
    assert KIND_AGREEMENT["fork"] == (15, 17)
    assert KIND_AGREEMENT["hanging"] == (135, 153)
    assert KIND_AGREEMENT["trapped"] == (6, 7)
    assert KIND_AGREEMENT["mate_threat"] == (2, 2)
    assert kind_rate("fork") == pytest.approx(88.2, abs=0.1)
    assert kind_rate("fork") >= THRESHOLD          # W1.5/W1.6 held it
    assert kind_rate("hanging") == pytest.approx(88.2, abs=0.1)
    assert kind_rate("hanging") >= THRESHOLD       # the gate lifted it
    assert kind_rate("trapped") == pytest.approx(85.7, abs=0.1)
    assert kind_rate("trapped") >= THRESHOLD       # W1.8 lifted it
    # the unmeasured rule is still pinned: a kind with no sampled
    # facts (the other detector kinds are not audited) is never
    # invented
    assert kind_rate("pin_absolute") is None
    assert kind_rate("missed_mate") is None


def test_floor_check_rules(monkeypatch) -> None:
    from teacher import confidence
    from teacher.confidence import floor_check
    # mechanism test: hanging's honest S49b rate (40.9%) is BELOW the
    # floor, so the above-floor path is pinned on swapped constants
    monkeypatch.setattr(confidence, "KIND_AGREEMENT",
                        {**confidence.KIND_AGREEMENT, "hanging": (90, 100)})
    ok, below = floor_check({"hanging"})
    assert ok and not below                       # measured, clears floor
    ok, below = floor_check({"fork"})
    assert ok and not below                       # W1.5: fork now clears
    # the below-floor mechanism, pinned on swapped constants
    monkeypatch.setattr(confidence, "KIND_AGREEMENT",
                        {**confidence.KIND_AGREEMENT, "fork": (1, 10)})
    ok, below = floor_check({"fork"})
    assert not ok and below == {"fork"}           # measured, below floor
    ok, below = floor_check({"fork", "hanging"})
    assert ok and below == {"fork"}               # mixed: eligible, fork named
    ok, below = floor_check({"mate_threat"})
    assert ok and not below                       # measured 2026-12-10: clears
    assert floor_check(set()) == (True, frozenset())  # fail-open: no claim made


def test_fact_confidence_components_and_min(monkeypatch) -> None:
    from teacher import confidence
    from teacher.confidence import fact_confidence
    # mechanism test: the component math is pinned on an above-floor
    # hanging rate (the honest S49b rate is 40.9% and is exercised by
    # the escalation tests, not here)
    monkeypatch.setattr(confidence, "KIND_AGREEMENT",
                        {**confidence.KIND_AGREEMENT, "hanging": (90, 100)})
    games = _review(MISSED_MATE_GAME)
    claims = 0
    for game in games:
        for entry in game:
            fc = fact_confidence(entry)
            # W8: the whole quiet family skips -- the taxonomy badges
            # (book/forced/excellent...) carry no fact-confidence claim
            if entry.classification.label in ("best", "excellent", "good",
                                               "book", "forced",
                                               "brilliant", "great"):
                continue
            assert fc is not None
            score, components = fc
            assert score >= 80                    # real rates clear the floor
            assert components["replayable"] == 100
            claims += 1
            if getattr(entry.classification, "walked_into_mate", False):
                assert components["mate_flag"] == 100
    assert claims >= 1                            # the Nf6 blunder at minimum


def test_fact_confidence_replay_failure_scores_zero() -> None:
    # an entry whose move cannot be replayed proves nothing: the claim
    # fails CLOSED (score 0), even though drill.py stays fail-open on
    # the same guard for labels (there no cause claim is made)
    from types import SimpleNamespace
    from teacher.confidence import fact_confidence
    entry = SimpleNamespace(
        classification=SimpleNamespace(label="blunder", missed_mate=False,
                                       walked_into_mate=False),
        fen_before="not a fen", fen_after="not a fen", san="??",
        best_line_before=None, what_happened=[], move_number=1,
        is_black=False)
    assert fact_confidence(entry) == (0, {"replayable": 0})


def test_queue_escalates_below_floor_and_stays_visible(monkeypatch) -> None:
    from teacher import confidence
    from teacher.drill import queue_report
    # the S49 consequence gate is tested in tests/test_consequence.py;
    # this test pins the ESCALATION NAMING mechanics under the
    # documented kill-switch
    monkeypatch.setenv("TEACHER_NO_CONSEQUENCE", "1")
    # mechanism test: measured constants swapped for below-floor rates
    monkeypatch.setattr(confidence, "KIND_AGREEMENT",
                        {**confidence.KIND_AGREEMENT,
                         "hanging": (40, 100), "mate_in_1": (1, 10)})
    text = queue_report(_review(MISSED_MATE_GAME),
                        labels=("missed_mate", "blunder"), limit=5)
    assert "drill queue: 0 actionable position(s)" in text
    assert "escalated below the 80% confidence floor" in text
    assert "never drilled" in text
    assert "hanging 40%" in text                   # the measured rate shown
    assert "mate_in_1" not in text.split("escalated")[0]  # only real causes
    assert "played Nf6" in text                    # positions stay visible


def test_audit_payload_shape_and_cli_round_trip(tmp_path, capsys) -> None:
    # writer side: the audit's pure payload function, pinned here
    from conftest import require_stockfish
    require_stockfish()  # the CLI half calls cli.main -> find_stockfish
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent
                           / "scripts"))
    import oracle_audit  # noqa: E402
    payload = oracle_audit._audit_payload(
        {"hanging": {"agreed": 90, "disagreed": 10, "reported": 0, "error": 0},
         "fork": {"agreed": 9, "disagreed": 1, "reported": 0, "error": 0}})
    assert payload["per_kind"] == {  # sorted keys, stats keys verbatim
        "fork": {"agreed": 9, "disagreed": 1, "reported": 0, "error": 0},
        "hanging": {"agreed": 90, "disagreed": 10, "reported": 0, "error": 0}}
    assert payload["source"] == "scripts/oracle_audit.py"
    # reader side: a fresh all-clearing audit passes the floor
    audit = tmp_path / "audit.json"
    audit.write_text(json.dumps(payload), encoding="utf-8")
    import teacher.cli as cli
    assert cli.main(["confidence", "--audit", str(audit)]) == 0
    assert "all measured kinds clear the floor" in capsys.readouterr().out


def test_confidence_cli_all_clear(capsys) -> None:
    from conftest import require_stockfish
    require_stockfish()  # cli.main fail-fasts on find_stockfish (nosf)
    # the all-clear RENDERING is what this pins.  It needed SIMULATED
    # constants once (the S49b hanging collapse, 40.9%, was below the
    # floor and the above-floor world had to be faked with swaps);
    # since the S52/S53 refreshes the REAL constants are all above the
    # floor (fork 88.2, hanging 88.2, trapped 85.7) — the all-clear is
    # the shipped world, no simulation
    import teacher.cli as cli
    rc = cli.main(["confidence"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "confidence floor: 80%" in out
    assert "fork" in out and "88.2%" in out and "ok" in out
    assert "hanging" in out and "85.7%" in out
    assert "all measured kinds clear the floor" in out


def test_confidence_cli_audit_below_floor(tmp_path) -> None:
    from conftest import require_stockfish
    require_stockfish()  # cli.main fail-fasts on find_stockfish (nosf)
    # the REAL payload keys (the printed table says "disagree" but the
    # stats dict says "disagreed" -- a mismatch here once masked a
    # false 100%: 7 agreed + 3 disagreed MUST be 70%, not 100%)
    audit = tmp_path / "audit.json"
    audit.write_text(json.dumps({"per_kind": {
        "fork": {"agreed": 7, "disagreed": 3, "reported": 0, "error": 0}}}),
        encoding="utf-8")
    import teacher.cli as cli
    assert cli.main(["confidence", "--audit", str(audit)]) == 1
