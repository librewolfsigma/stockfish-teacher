"""Drill-queue tests (engine-backed): the scheduled issue's daily queue."""
from __future__ import annotations
from conftest import make_engine

MISSED_MATE_GAME = '[Event "Missed mate"]\n[Result "*"]\n\n' \
                   "1. e4 e5 2. Bc4 Bc5 3. Qh5 Nf6 4. d3 *\n"

CLEAN_GAME = '[Event "Solid"]\n[Result "*"]\n\n' \
             "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O *\n"


def _review(pgn_text):
    from teacher.engine import Engine
    from teacher.explain import review_pgn_all
    with make_engine() as engine:
        return review_pgn_all(pgn_text, engine)


def test_queue_lists_the_missed_mate(monkeypatch) -> None:
    # the S49 consequence gate is tested in tests/test_consequence.py;
    # these tests pin the QUEUE MECHANICS (floor, visibility, limits) on
    # fixtures whose poisoned-pawn hanging claims the gate now honestly
    # drops — so they run under the documented kill-switch, and the
    # above-floor path is pinned on swapped constants (the honest S49b
    # hanging rate is 40.9%)
    monkeypatch.setenv("TEACHER_NO_CONSEQUENCE", "1")
    from teacher import confidence
    monkeypatch.setattr(confidence, "KIND_AGREEMENT",
                        {**confidence.KIND_AGREEMENT, "hanging": (90, 100)})
    from teacher.drill import queue_report
    games = _review(MISSED_MATE_GAME)
    text = queue_report(games, labels=("missed_mate", "blunder"), limit=5)
    # the COUNT depends on the engine build's eval of the border-line
    # moves (macOS CI classified one move differently -> 1 not 2); the
    # test's contract is the queue CONTENT, not the engine's tally
    first = text.splitlines()[0]
    assert first.startswith("drill queue: ") \
        and "actionable position(s)" in first
    # the missed mate's classification is a border-line engine call:
    # under CI contention a shallower search can drop move 4 from a
    # drillable blunder to a below-floor/unmeasured cause — the queue
    # then lists it as an ESCALATED visibility entry instead of a
    # drill (both are the documented mechanics: escalations are shown
    # for visibility, never drilled; the 2026-12-15 full-suite run
    # flipped exactly this line under contention).  The contract is
    # the queue CONTENT: the missed mate is LISTED, and a drillable
    # listing carries its verified explanation.
    listed = ("[blunder] move 4 (White): played d3, best Qxf7#" in text
              or ("escalated" in text
                  and "played d3, best Qxf7#" in text))
    assert listed, text
    if "[blunder] move 4 (White)" in text:
        assert "mate in one" in text
        assert "FEN:" in text and "why:" in text


def test_queue_respects_limit_and_reports_empty(monkeypatch) -> None:
    # the S49 consequence gate is tested in tests/test_consequence.py;
    # these tests pin the QUEUE MECHANICS (floor, visibility, limits) on
    # fixtures whose poisoned-pawn hanging claims the gate now honestly
    # drops — so they run under the documented kill-switch, and the
    # above-floor path is pinned on swapped constants (the honest S49b
    # hanging rate is 40.9%)
    monkeypatch.setenv("TEACHER_NO_CONSEQUENCE", "1")
    from teacher import confidence
    monkeypatch.setattr(confidence, "KIND_AGREEMENT",
                        {**confidence.KIND_AGREEMENT, "hanging": (90, 100)})
    from teacher.drill import queue_report
    games = _review(MISSED_MATE_GAME)
    text = queue_report(games, labels=("missed_mate", "blunder"), limit=1)
    assert text.splitlines()[0].endswith("showing top 1")
    assert text.count("FEN:") == 1
    clean = queue_report(_review(CLEAN_GAME))
    assert "nothing to drill" in clean  # honest when the batch is clean


def test_cli_drill_queue_end_to_end(capsys, tmp_path, monkeypatch) -> None:
    # the CLI path is what the scheduled daily run executes — and it was
    # the ONLY surface exercising cmd_drill_queue, which v0.3.0's
    # 3-tuple _review_with_cache migration missed (ValueError "too many
    # values to unpack", caught by scheduled-review run #5 on
    # 2026-12-09 because no test ever went through cli.main here)
    from conftest import require_stockfish
    require_stockfish()
    import teacher.cli as cli
    from teacher.config import find_stockfish
    monkeypatch.setenv("STOCKFISH_PATH", find_stockfish())
    # the gate is tested in tests/test_consequence.py; this pins the
    # CLI drill-queue mechanics (see the constant at file top of the
    # unit tests) under the documented kill-switch
    monkeypatch.setenv("TEACHER_NO_CONSEQUENCE", "1")
    from teacher import confidence
    monkeypatch.setattr(confidence, "KIND_AGREEMENT",
                        {**confidence.KIND_AGREEMENT, "hanging": (90, 100)})
    # headers so the NEW --player flag has real names to match
    headed = '[Event "Missed mate"]\n[White "Tester"]\n[Black "Visitor"]\n' \
             '[Result "*"]\n\n1. e4 e5 2. Bc4 Bc5 3. Qh5 Nf6 4. d3 *\n'
    pgn = tmp_path / "game.pgn"
    pgn.write_text(headed)
    rc = cli.main(["drill-queue", str(pgn), "--player", "Tester"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "drill queue" in out
    assert "FEN:" in out  # the queue is rendered, not crashed on
