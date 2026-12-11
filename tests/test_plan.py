"""Training-plan tests: pure fakes for the logic, one engine-backed end
to end check on the two-game PGN."""
from __future__ import annotations

import chess

from teacher.plan import build_plan, plan_text, top_patterns
from conftest import make_engine

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def fake_entry(label, fact_kinds=(), has_best=True):
    cls = type("C", (), {"label": label,
                         "win_pct_before": 60.0, "win_pct_after": 40.0,
                         "missed_mate": False, "walked_into_mate": False})
    # faithful ReviewEntry fakes: facts carry side/squares, the san is
    # legal from fen_before, and color/best_line_after exist (the pattern
    # report reads all of these to apply the shared relevance rule)
    facts = [type("F", (), {"kind": k, "side": chess.WHITE,
                            "squares": []})() for k in fact_kinds]
    best = type("L", (), {"moves": [chess.Move.from_uci("g1f3")]})() \
        if has_best else None
    return type("E", (), {"classification": cls, "fen_before": START,
                          "facts": facts, "what_happened": ["hanging"],
                          "best_line_before": best, "move_number": 2,
                          "is_black": False, "san": "e4",
                          "color": chess.WHITE,
                          "best_line_after": None})()


def test_plan_sums_to_15_minutes_and_is_sequenced() -> None:
    games = [[fake_entry("blunder", ("hanging",)),
              fake_entry("mistake", ("hanging",)),
              fake_entry("best")]]
    items = build_plan(games)
    assert sum(i.minutes for i in items) == 15
    assert items[0].activity == "baseline check"
    assert items[-1].activity == "play one focused game"
    assert any("drill" in i.activity for i in items)
    # the top pattern is the verified one, with its replayable FEN example
    pattern_items = [i for i in items if "recurring" in i.activity]
    assert pattern_items and "hanging" in pattern_items[0].detail
    assert START in pattern_items[0].detail


def test_top_patterns_orders_by_verified_count() -> None:
    games = [[fake_entry("blunder", ("hanging",)),
              fake_entry("blunder", ("hanging",)),
              fake_entry("blunder", ("trapped",))]]
    ordered = top_patterns(games)
    assert ordered[0][0] == "hanging" and ordered[0][1] == 2
    assert ordered[1][0] == "trapped"


def test_empty_input_points_to_import() -> None:
    items = build_plan([])
    assert len(items) == 1 and "import" in items[0].activity


def test_plan_text_is_rendered() -> None:
    text = plan_text([[fake_entry("blunder", ("hanging",))]])
    # A5: the day's single teaching idea (from the top verified pattern)
    # comes BEFORE the item list
    assert text.startswith("Today's single teaching idea:")
    assert "training plan (15 minutes" in text
    assert "1. [" in text and "teacher drill" in text


def test_plan_on_real_reviewed_games() -> None:
    from teacher.engine import Engine
    from teacher.explain import review_pgn_all
    pgn = ('[Event "Scholar"]\n[Result "1-0"]\n\n'
           "1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0\n")
    with make_engine() as engine:
        games = review_pgn_all(pgn, engine)
    text = plan_text(games)
    assert "15 minutes" in text and "teacher drill" in text


def test_plan_leads_with_due_drills_and_keeps_15_minutes() -> None:
    # W2.2: with a memory schedule, the day's plan LEADS with the due
    # drills (they take the drill slot; new causes stay in the queue)
    games = [[fake_entry("blunder", ("hanging",)), fake_entry("best")]]
    stats = {"fenA": {"asked": 2, "due": "2020-01-01"}}
    items = build_plan(games, stats=stats)
    assert sum(i.minutes for i in items) == 15
    assert items[0].activity.startswith("review your due drills")
    assert "teacher due" in items[0].detail
    assert items[1].activity == "baseline check"  # then the rest
    assert not any(i.activity.startswith("drill your own") for i in items)


def test_plan_without_stats_is_unchanged() -> None:
    games = [[fake_entry("blunder", ("hanging",))]]
    items = build_plan(games)
    assert items[0].activity == "baseline check"
    assert not any("due" in i.activity for i in items)


# --- W2.3: repeat causes carry their drill history ------------------------
def test_repeat_causes_needs_two_games_and_attaches_history() -> None:
    from teacher.plan import repeat_causes
    games = [[fake_entry("blunder", ("hanging",)), fake_entry("best")],
             [fake_entry("mistake", ("hanging",))]]
    stats = {START: {"asked": 2, "last": "missed",
                     "history": ["2026-12-03", "2026-12-07"]}}
    repeats = repeat_causes(games, stats)
    assert [c.kind for c in repeats] == ["hanging"]
    cause = repeats[0]
    assert cause.occurrences == 2 and cause.games == 2
    assert cause.drill_dates == ["2026-12-03", "2026-12-07"]
    assert cause.drill_held is False  # the last answer was a miss


def test_repeat_causes_single_game_is_not_a_repeat() -> None:
    from teacher.plan import repeat_causes
    games = [[fake_entry("blunder", ("hanging",))]]
    assert repeat_causes(games, {}) == []


def test_repeat_causes_without_drills_claim_no_history() -> None:
    from teacher.plan import repeat_causes
    games = [[fake_entry("blunder", ("hanging",))],
             [fake_entry("mistake", ("hanging",))]]
    repeats = repeat_causes(games, {})
    assert repeats[0].drill_dates == [] and repeats[0].drill_held is None


def test_plan_pattern_line_carries_drill_history() -> None:
    games = [[fake_entry("blunder", ("hanging",))],
             [fake_entry("mistake", ("hanging",))]]
    stats = {START: {"asked": 2, "last": "missed",
                     "history": ["2026-12-03", "2026-12-07"]}}
    text = plan_text(games, stats)
    assert "drilled on 2026-12-03 and 2026-12-07" in text
    assert "the drill did not hold" in text


def test_plan_held_drills_say_held() -> None:
    games = [[fake_entry("blunder", ("hanging",))],
             [fake_entry("mistake", ("hanging",))]]
    stats = {START: {"asked": 2, "last": "solved",
                     "history": ["2026-12-03"]}}
    text = plan_text(games, stats)
    assert "drilled on 2026-12-03" in text
    assert "the drill held" in text


def test_plan_without_history_has_no_drill_claim() -> None:
    games = [[fake_entry("blunder", ("hanging",))],
             [fake_entry("mistake", ("hanging",))]]
    assert "drilled on" not in plan_text(games, None)


def test_plan_skips_header_only_game() -> None:
    # caught by the 0.8.0 release rehearsal (a real 12-game corpus with a
    # header-only game crashed plan with "ValueError: no reviewed moves"):
    # accuracy_report's rule (audit item 16/31 -- an empty game carries no
    # signal, it is labelled, never crashed on) applies to the plan's
    # baseline accuracy too
    real = fake_entry("blunder", ("hanging",))
    items = build_plan([[real], []])
    baseline = [i for i in items if i.activity == "baseline check"]
    assert baseline and "verified accuracy is" in baseline[0].detail
    assert "header-only" in baseline[0].detail
