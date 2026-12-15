"""Tests for the interactive board review (reviewboard.py).

Engine-backed like the static-report tests; the assertions focus on the
guarantees that make the viewer safe and honest: self-containment, the
JSON-escape of user-controlled text, deterministic output, and that the
viewer's data is exactly the review's own numbers and sentences."""
from __future__ import annotations

import json

from conftest import make_engine

TWO_GAMES = """[Event "Scholar"]
[White "Alice <script>alert(1)</script>"]
[Black "Bob"]
[WhiteElo "1500"]
[Result "1-0"]

1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0

[Event "Legal"]
[Result "1-0"]

1. e4 e5 2. Bc4 d6 3. Nf3 Bg4 4. Nc3 g6 5. Nxe5 Bxd1 6. Bxf7+ Ke7 7. Nd5# 1-0
"""

SUSPECT = "<script>alert(1)</script>"


def _review_two_games():
    from teacher.engine import Engine
    from teacher.explain import review_pgn_all

    with make_engine() as engine:
        return review_pgn_all(TWO_GAMES, engine)


def _payload_of(document: str, index: int = 0) -> dict:
    import re

    from teacher.reviewboard import _json_embed  # noqa: F401  (shape check)
    match = re.search(
        rf'<script type="application/json" id="brv-data-{index}">(.*?)'
        rf"</script>", document, re.S)
    assert match, "viewer payload missing from the document"
    return json.loads(match.group(1).replace("\\u003c", "<"))


def test_viewer_is_embedded_and_self_contained() -> None:
    from teacher.report import build_report

    document = build_report(_review_two_games(), title="t")
    assert 'id="brv-0"' in document          # game 1 viewer present
    assert 'id="brv-1"' in document          # game 2 viewer present
    assert "application/json" in document    # data travels as JSON
    assert "src=" not in document            # still zero external assets
    assert "viewBox=\"0 0 800 800\"" in document
    # the viewer controls exist (nav, autoplay, strip, graph, coach card)
    for marker in ('class="first"', 'class="play"', 'class="strip"',
                   'class="coach"', 'class="graph"'):
        assert marker in document
    # the embedded viewer JS must reference the REAL ids, not the template
    # token (unreplaced '__ID__' made the whole viewer inert: bug caught by
    # the browser check, guarded here forever)
    assert "__ID__" not in document
    assert "getElementById('brv-0')" in document
    assert "getElementById('brv-data-0')" in document


def test_user_supplied_names_cannot_break_out_of_the_json_block() -> None:
    from teacher.report import build_report, read_game_headers_from_text

    games = _review_two_games()
    headers = read_game_headers_from_text(TWO_GAMES)
    document = build_report(games, title="t", game_headers=headers)
    assert SUSPECT not in document           # raw tag never appears ...
    assert "\\u003cscript>" in document      # ... "<" travels as \\u003c
    payload = _payload_of(document)
    assert payload["white"] == f"Alice {SUSPECT}"  # lossless round-trip


def test_viewer_payload_carries_verified_data_only() -> None:
    from teacher.reviewboard import game_payload

    games = _review_two_games()
    entries = games[0]
    payload = game_payload(entries, {"White": "Alice", "Black": "Bob",
                                     "WhiteElo": "1500", "Result": "1-0"})
    assert len(payload["moves"]) == len(entries)
    for entry, move in zip(entries, payload["moves"]):
        assert move["san"] == entry.san
        assert move["label"] == entry.classification.label
        assert move["wb"] == round(entry.classification.win_pct_before, 1)
        assert move["fenBefore"] == entry.fen_before
        # the coach card text is the SAME deterministic CLI text
        assert move["what"] == " ".join(entry.what_happened).strip()
    assert payload["accuracy"] > 0.0
    assert payload["white"] == "Alice" and payload["result"] == "1-0"
    # the headline blunder (Qxf7#) has a best-move arrow on real squares
    blunder = next(m for m in payload["moves"] if m["label"] == "blunder")
    assert blunder["bestArrow"] is not None
    for endpoint in (blunder["bestArrow"]["from"], blunder["bestArrow"]["to"]):
        assert len(endpoint) == 2 and endpoint[0] in "abcdefgh"
        assert endpoint[1] in "12345678"


def test_interactive_false_restores_plain_static_report() -> None:
    from teacher.report import build_report

    games = _review_two_games()
    document = build_report(games, title="t", interactive=False)
    assert 'id="brv-0"' not in document      # no viewer anywhere
    assert "<table>" in document             # tables still there


def test_report_with_viewer_is_deterministic() -> None:
    from teacher.report import build_report

    games = _review_two_games()
    first = build_report(games, title="t")
    second = build_report(games, title="t")
    assert first == second  # byte-for-byte; no wall-clock data


def test_humans_panel_is_baked_in_when_provided() -> None:
    from teacher.reviewboard import game_payload

    games = _review_two_games()
    entries = games[0]
    fen = entries[0].fen_before
    humans = {fen: [{"san": "e5", "pct": 65}, {"san": "c5", "pct": 20}]}
    payload = game_payload(entries, None, humans=humans)
    assert payload["moves"][0]["humans"][0] == {"san": "e5", "pct": 65}
    # positions without explorer data simply carry no humans key
    assert "humans" not in payload["moves"][1]


# --- S11: engine PV line + eval chip, improvement chip, clocks ---------


def test_engine_line_and_eval_chip_in_payload() -> None:
    import re

    from teacher.reviewboard import _eval_chip, game_payload
    from teacher.types import LineEval

    games = _review_two_games()
    payload = game_payload(games[0], None)
    for entry, move in zip(games[0], payload["moves"]):
        if entry.best_line_before and entry.best_line_before.moves:
            assert move["bestLine"], "PV row missing where a line exists"
            # the row starts with the very move the arrows draw, and any
            # truncation is marked with an ellipsis
            assert move["bestLine"].split()[0] == move["bestSan"]
            assert re.fullmatch(r"[+-]\d+\.\d{2}|M\d+|-M\d+",
                                move["bestEval"]), move["bestEval"]
        else:
            assert move["bestLine"] is None and move["bestEval"] is None
    # the eval-chip formatter, white POV straight over (unit-level)
    assert _eval_chip(LineEval(moves=[], cp=43, mate=None, depth=1)) == "+0.43"
    assert _eval_chip(LineEval(moves=[], cp=-112, mate=None, depth=1)) == "-1.12"
    assert _eval_chip(LineEval(moves=[], cp=None, mate=3, depth=1)) == "M3"
    assert _eval_chip(LineEval(moves=[], cp=None, mate=-3, depth=1)) == "-M3"
    assert _eval_chip(None) is None


def test_improvement_chip_numbers_on_weak_moves() -> None:
    from teacher.reviewboard import game_payload

    games = _review_two_games()
    payload = game_payload(games[0], None)
    weak = [m for m in payload["moves"]
            if m["label"] in ("inaccuracy", "mistake", "blunder")]
    assert weak, "the demo games contain weak moves"
    for move in weak:
        # the chip is rendered from these fields: best move + the win%
        # it keeps vs what the played move left
        assert move["bestSan"], move["san"]
        assert move["wb"] >= move["wa"], move["san"]


CLOCK_PGN = """[Event "Clock demo"]
[White "Alice"]
[Black "Bob"]
[Result "1-0"]

1. e4 {[%clk 0:09:56]} e5 {[%clk 0:09:48]} 2. Bc4 {[%clk 0:09:30]}
Nc6 {[%clk 0:09:10]} 3. Qh5 {[%clk 0:09:05]} Nf6?? {[%clk 0:08:40]}
4. Qxf7# {[%clk 0:08:59]} 1-0
"""


def test_clocks_embedded_only_when_pgn_has_them() -> None:
    from teacher.report import read_game_clocks_from_text
    from teacher.reviewboard import game_payload

    clocks = read_game_clocks_from_text(CLOCK_PGN)
    assert len(clocks) == 1 and len(clocks[0]) == 7
    assert clocks[0][0] == "0:09:56" and clocks[0][5] == "0:08:40"
    # a plain PGN without clock comments yields all-None plies
    plain = read_game_clocks_from_text(TWO_GAMES)
    assert all(c is None for per_game in plain for c in per_game)


def test_viewer_clock_cards_render_from_pgn_clocks() -> None:
    from teacher.engine import Engine
    from teacher.explain import review_pgn_all
    from teacher.report import build_report, read_game_clocks_from_text

    with make_engine() as engine:
        games = review_pgn_all(CLOCK_PGN, engine)
    clocks = read_game_clocks_from_text(CLOCK_PGN)
    document = build_report(games, title="t", clocks_per_game=clocks)
    assert "clockw" in document and "clockb" in document  # card slots exist
    assert '"clk": "0:09:56"' in document   # real PGN data embedded
    # without clock data the cards are hidden by the viewer, and no fake
    # clock values travel in the payload
    plain = build_report(games, title="t")
    assert '"clk"' not in plain


# --- S12: the A1 headline moment, inside the viewer ---------------------


def test_viewer_marks_exactly_the_headline_move() -> None:
    from teacher.explain import _headline_entry, headline_text
    from teacher.reviewboard import game_payload

    games = _review_two_games()
    for entries in games:
        payload = game_payload(entries, None)
        moments = [m for m in payload["moves"] if m.get("moment")]
        assert len(moments) <= 1  # at most one star per game
        if headline_text(entries) is None:
            assert not moments  # no invented moment
        else:
            assert len(moments) == 1
            entry = _headline_entry(entries)
            assert moments[0]["san"] == entry.san
            assert moments[0]["n"] == entry.move_number


def test_viewer_moment_star_is_deterministic_and_rendered() -> None:
    from teacher.report import build_report

    games = _review_two_games()
    first = build_report(games, title="t")
    second = build_report(games, title="t")
    assert first == second  # byte-for-byte determinism keeps holding
    starred = [seg for seg in first.split('textContent')
               if '\u2605' in seg]
    assert starred  # the star travels in the payload + JS (strip/coach)
    assert "The most instructive moment of the game." in first
