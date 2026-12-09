"""Confidence system tests: the 80% floor is measured data, enforced in
the drill queue, and fail-closed on unmeasured kinds (2026-12-09
directive: anything below the floor needs an immediate fix)."""
from __future__ import annotations

import json
import pathlib
import sys

MISSED_MATE_GAME = '[Event "Missed mate"]\n[Result "*"]\n\n' \
                   "1. e4 e5 2. Bc4 Bc5 3. Qh5 Nf6 4. d3 *\n"


def _review(pgn_text):
    from conftest import make_engine
    from teacher.engine import Engine
    from teacher.explain import review_pgn_all
    with make_engine() as engine:
        return review_pgn_all(pgn_text, engine)


def test_pooled_rates_match_both_dec9_audits() -> None:
    # the constants pool the per-kind tables of BOTH 2026-12-09 scheduled
    # runs (dispatched 48335804189: fork 7/10, hanging 71/81, mate_in_1
    # 1/1, trapped 5/5; cron 48360685414: fork 7/10, hanging 69/81,
    # mate_in_1 1/1, trapped 5/5) -- 200 sampled facts each
    from teacher.confidence import KIND_AGREEMENT, THRESHOLD, kind_rate
    assert KIND_AGREEMENT["fork"] == (14, 20)
    assert KIND_AGREEMENT["hanging"] == (140, 162)
    assert KIND_AGREEMENT["mate_in_1"] == (2, 2)
    assert KIND_AGREEMENT["trapped"] == (10, 10)
    assert kind_rate("fork") == 70.0
    assert kind_rate("fork") < THRESHOLD          # the first real finding
    assert kind_rate("hanging") >= THRESHOLD
    assert kind_rate("mate_threat") is None       # unmeasured, never invented


def test_floor_check_rules() -> None:
    from teacher.confidence import floor_check
    ok, below = floor_check({"hanging"})
    assert ok and not below                       # measured, clears floor
    ok, below = floor_check({"fork"})
    assert not ok and below == {"fork"}           # measured, below floor
    ok, below = floor_check({"fork", "hanging"})
    assert ok and below == {"fork"}               # mixed: eligible, fork named
    ok, below = floor_check({"mate_threat"})
    assert not ok and not below                   # unmeasured alone: not eligible
    assert floor_check(set()) == (True, frozenset())  # fail-open: no claim made


def test_fact_confidence_components_and_min() -> None:
    from teacher.confidence import fact_confidence
    games = _review(MISSED_MATE_GAME)
    claims = 0
    for game in games:
        for entry in game:
            fc = fact_confidence(entry)
            if entry.classification.label in ("best", "good"):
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


def test_confidence_cli_fails_while_fork_is_below(capsys) -> None:
    from conftest import require_stockfish
    require_stockfish()  # cli.main fail-fasts on find_stockfish (nosf)
    # the shipped constants have fork at 70%: the command MUST exit 1
    # until the W1.5 fix re-audits it above the floor
    import teacher.cli as cli
    rc = cli.main(["confidence"])
    out = capsys.readouterr().out
    assert rc == 1
    assert "confidence floor: 80%" in out
    assert "fork" in out and "70.0%" in out and "NEEDS FIX" in out
    assert "WORST defended consequence" in out    # the playbook line
    assert "mate_threat" in out and "unmeasured" in out
    assert "hanging" in out and "86.4%" in out and "ok" in out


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
