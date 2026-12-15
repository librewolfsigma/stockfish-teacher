"""P4 engagement-round tests (A1 headline, A2 stakes, A4 arc, A5 plan
opener, A6 issue lead + fixed title, A3 coach tone).

All fixtures are synthetic (direct MoveClassification/Fact/ReviewEntry
construction) -- no engine, no live Stockfish.  Assertions check FACTS
(which moment is selected, whether the gate fired), not exact wording.
"""
from __future__ import annotations

import inspect
from pathlib import Path

import chess

from teacher.automation import ISSUE_TITLE, build_report_markdown
from teacher.classify import MoveClassification
from teacher.explain import (
    ReviewEntry,
    _fill_block,
    format_report,
    headline_text,
)
from teacher.plan import plan_text
from teacher.patterns import pattern_report
from teacher.types import Analysis, Fact, LineEval

ROOT = Path(__file__).resolve().parent.parent
START = chess.STARTING_FEN


def _entry(label="blunder", loss=25.0, before=80.0, ply=1, missed=False,
           walked=False, escalated=False, facts=None,
           fen_before=START) -> ReviewEntry:
    win_after = max(0.0, before - loss)
    board = chess.Board(fen_before)
    san = "f3" if board.turn == chess.WHITE else "f6"
    mover = board.turn
    board.push_san(san)
    return ReviewEntry(
        ply=ply, move_number=ply, is_black=mover == chess.BLACK,
        san=san, color=mover,
        fen_before=fen_before,
        fen_after=board.fen(),
        best_line_before=LineEval(moves=[], cp=10, mate=None, depth=12),
        best_line_after=LineEval(moves=[chess.Move.from_uci("e7e5")],
                                 cp=-10, mate=None, depth=12),
        classification=MoveClassification(
            label=label, win_pct_before=before, win_pct_after=win_after,
            loss=loss, missed_mate=missed, walked_into_mate=walked),
        facts=facts or [],
        escalated=escalated,
    )


# --- A1 headline --------------------------------------------------------------

def test_missed_mate_beats_a_bigger_loss() -> None:
    big_loss = _entry(loss=40.0, ply=1)
    missed = _entry(label="best", loss=0.0, missed=True, ply=2)
    top = headline_text([big_loss, missed])
    assert "move 2" in top and "slipped away" in top


def test_headline_tie_breaks_by_earliest_ply() -> None:
    a = _entry(loss=30.0, ply=1)
    b = _entry(loss=30.0, ply=3)
    top = headline_text([a, b])
    assert "move 1" in top


def test_no_weak_moves_says_so_honestly() -> None:
    fine = _entry(label="best", loss=0.0)
    assert headline_text([fine]) is None
    report = format_report([fine])
    assert "No headline" in report
    assert "Next step" not in report  # no moment -> no drill invitation


def test_format_report_leads_with_headline_and_ends_with_drill_invite() -> None:
    e1 = _entry(loss=25.0, ply=1)
    e2 = _entry(label="mistake", loss=12.0, missed=True, ply=2)
    report = format_report([e1, e2])
    first, last = report.split("\n\n")[0], report.split("\n\n")[-1]
    assert first.startswith("Headline:") and "move 2" in first
    assert last.startswith("Next step:") and e2.fen_before in last


# --- A2 stakes ----------------------------------------------------------------

def _stake_entry(loss: float, escalated: bool) -> ReviewEntry:
    entry = _entry(loss=loss, escalated=escalated)
    after = Analysis(fen=entry.fen_after,
                     lines=[LineEval(moves=[chess.Move.from_uci("e7e5")],
                                     cp=-10, mate=None, depth=12)])
    _fill_block(entry, chess.Board(entry.fen_after), after, "Qd6", "it wins material")
    return entry


def test_stake_level_shown_when_guard_stood_behind_the_numbers() -> None:
    entry = _stake_entry(loss=25.0, escalated=False)  # far from boundaries
    assert entry.why_it_matters is not None
    assert "Where this leaves you:" in entry.why_it_matters
    # win% after = 55: per the documented bands that is "level"
    assert "level" in entry.why_it_matters


def test_stake_level_hidden_for_unconfirmed_borderline() -> None:
    entry = _stake_entry(loss=11.5, escalated=False)  # inside the guard radius
    assert entry.why_it_matters is not None
    assert "Where this leaves you:" not in entry.why_it_matters


def test_stake_level_shown_after_escalation() -> None:
    entry = _stake_entry(loss=12.0, escalated=True)  # re-checked deep
    assert entry.why_it_matters is not None
    assert "Where this leaves you:" in entry.why_it_matters


# --- A4 pattern arc -----------------------------------------------------------

def _hanging_fact() -> Fact:
    # e5 is the reply's landing square (best_line_after.moves[0] = e7e5),
    # so fact_is_causal counts it; side=WHITE = a White piece at risk (a
    # danger the mover allowed -> is_danger_for(fact, entry.color))
    return Fact(kind="hanging", side=chess.WHITE, squares=[chess.E5],
                pieces=["p"], evidence=[chess.Move.from_uci("e7e5")],
                data={"square": "e5", "piece": "pawn", "win": 100,
                      "defender_count": 0, "attacker_squares": ["e5"]})


def _arc_games(n_games: int, per_game: int = 3):
    games = []
    for _ in range(n_games):
        games.append([_entry(facts=[_hanging_fact()])
                      for _ in range(per_game)])
    return games


def test_arc_line_with_enough_games_and_occurrences() -> None:
    games = _arc_games(3)
    text = pattern_report(games)
    assert "share this cause" in text
    assert "3 of your 9 weak moves" in text or "9 of your 9 weak moves" in text


def test_no_arc_below_the_gate() -> None:
    two_games = _arc_games(2)
    assert "share this cause" not in pattern_report(two_games)
    # 3 games but the top cause occurs only 2x: below the occurrence gate
    fork_fact = Fact(kind="fork", side=chess.WHITE, squares=[chess.E5],
                     pieces=["q"], evidence=[chess.Move.from_uci("e7e5")],
                     data={"square": "e5", "win": 900})
    spread = [[_entry(facts=[_hanging_fact()])],
              [_entry(facts=[_hanging_fact()])],
              [_entry(facts=[fork_fact])]]
    assert "share this cause" not in pattern_report(spread)


# --- A5 plan cold open ---------------------------------------------------------

def test_plan_opens_with_the_teaching_idea() -> None:
    text = plan_text(_arc_games(3))
    first = text.splitlines()[0]
    assert first.startswith("Today's single teaching idea:")
    assert "hanging" in first
    # the item list still follows
    assert "training plan (" in text


def test_plan_without_patterns_has_no_fake_idea() -> None:
    text = plan_text([[_entry(label="best", loss=0.0)]])
    assert "teaching idea" not in text
    assert "training plan (" in text


# --- A6 issue body leads with the drill; TITLE stays fixed ---------------------

def _body(**kwargs) -> str:
    base = dict(site="lichess", user="u", games=3,
                summary_text="summary over 3 game(s)",
                patterns_text="pattern report", trends_text=None,
                drill_queue_text="drill queue: 1 actionable position(s)",
                drill_stats_text=None)
    base.update(kwargs)
    return build_report_markdown(**base)


def test_issue_body_leads_with_the_drill_queue() -> None:
    body = _body()
    assert body.index("## Start here") < body.index("## Summary")
    body_no_queue = _body(drill_queue_text=None)
    assert "## Start here" not in body_no_queue


def test_issue_title_is_unchanged_and_used_by_upsert() -> None:
    # _upsert_issue finds/creates the issue by this exact title; changing
    # it would orphan the existing issue
    assert ISSUE_TITLE == "Scheduled teacher review"
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import scheduled_review  # noqa: E402
    src = inspect.getsource(scheduled_review._upsert_issue)
    assert "ISSUE_TITLE" in src


# --- A3 coach tone --------------------------------------------------------------

SHAME_WORDS = ("terrible", "awful", "horrible", "stupid", "careless",
               "shame", "embarrass", "hopeless", "idiot", "garbage",
               "trash", "why did you", "don't ever")


def test_no_shaming_words_in_any_template() -> None:
    src = (ROOT / "teacher" / "templates.py").read_text(encoding="utf-8")
    lowered = src.lower()
    for word in SHAME_WORDS:
        assert word not in lowered, f"shaming wording found: {word!r}"


def test_one_idea_per_entry_caps_the_fact_sentences() -> None:
    facts = [_hanging_fact() for _ in range(4)]
    entry = _entry(facts=facts)
    after = Analysis(fen=entry.fen_after,
                     lines=[LineEval(moves=[chess.Move.from_uci("e7e5")],
                                     cp=-10, mate=None, depth=12)])
    _fill_block(entry, chess.Board(entry.fen_after), after, None, "")
    assert len(entry.what_happened) <= 2, entry.what_happened
