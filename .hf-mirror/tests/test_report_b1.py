"""P5 HTML-report tests: what `teacher report` already did is guarded by
tests/test_report.py; these cover the B1 additions — inline chess.svg
diagrams, verified-fact footnotes with FEN, and ESCAPING of every
dynamic string (player names, title; PGN comments never reach any report
surface, asserted here too).  Synthetic fixtures, no engine."""
from __future__ import annotations

import chess

from teacher.report import build_report, read_game_headers_from_text
from tests.test_p4_engagement import _entry  # synthetic entry fixture


def _one_weak_game() -> list:
    return [_entry(loss=25.0, facts=[])]


def test_board_diagrams_are_inlined_and_single_file() -> None:
    # the diagram is machine-generated svg from the FEN (python-chess
    # ships chess.svg: no new dependency) and the document stays one file
    html_text = build_report([_one_weak_game()], "title")
    assert "<svg" in html_text, "no inline board diagram"
    assert "Headline moment:" in html_text  # the diagrammed moment is named
    # self-contained: no external asset fetches anywhere in the page
    assert "link href" not in html_text and "script src" not in html_text


def test_fact_footnotes_carry_the_replayable_fen() -> None:
    from teacher.types import Fact
    entry = _entry(loss=25.0, facts=[
        Fact(kind="hanging", side=chess.BLACK, squares=[chess.E5],
             pieces=["q"], data={"square": "e5", "piece": "queen",
                                 "win": 900, "defender_count": 0,
                                 "attacker_squares": ["d6"]})])
    html_text = build_report([[entry]], "title")
    assert "Verified facts (replayable)" in html_text
    assert "hanging" in html_text and entry.fen_before in html_text


def test_player_names_and_title_are_escaped() -> None:
    evil = "<script>alert(1)</script>"
    headers = [{"White": evil, "Black": "Honest Player"}]
    html_text = build_report([_one_weak_game()], f"Report {evil}",
                             game_headers=headers)
    assert evil not in html_text, "raw HTML from a player name/title leaked"
    assert "&lt;script&gt;" in html_text
    assert "Honest Player" in html_text


def test_malicious_pgn_text_never_leaks_into_the_report() -> None:
    # a PGN with a <script> in the headers AND in a move comment: the
    # report surface renders headers (escaped) and review data only —
    # comments are export-only and never flow into build_report
    pgn = ('[Event "Evil <script>alert(1)</script>"]\n'
           '[White "Tricky <img src=x onerror=alert(2)>"]\n'
           '[Result "*"]\n\n'
           "1. f3 { <script>alert(3)</script> } e5 2. g4 *\n")
    headers = read_game_headers_from_text(pgn)
    assert headers[0]["White"].startswith("Tricky")
    html_text = build_report([[_entry(loss=25.0)]], headers[0]["Event"],
                             game_headers=headers)
    # escaping must make every injection INERT: the raw tags are gone
    # (attribute text survives as escaped, visible text)
    assert "<script>alert(1)</script>" not in html_text
    assert "<script>alert(3)</script>" not in html_text
    assert "<img" not in html_text
    assert "&lt;script&gt;" in html_text  # escaped, visible as text


def test_no_diagram_for_a_game_without_a_moment() -> None:
    fine = _entry(label="best", loss=0.0)
    html_text = build_report([[fine]], "title")
    # honest: nothing to highlight -- no static chess.svg diagram (the
    # interactive viewer's empty board shell is fine: it renders positions,
    # not highlights, and carries no diagram either)
    assert "<div class='diagram'>" not in html_text
    assert "Headline moment" not in html_text
