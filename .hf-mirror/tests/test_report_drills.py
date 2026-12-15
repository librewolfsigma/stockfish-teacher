"""W6.2 in-browser drill mode: the drill ask/reveal loop rendered
client-side against the STORED data in the interactive report.

The contract pinned here: the browser shows EXACTLY the strings the
CLI drill session shows -- the prompt line ("drill i/n: your move
1.e4 was a blunder", "position (FEN): ...", "find the better move")
and the reveal line ("Not this one. Better: Qxf7 -- ...") come from
ONE formatter in drill.py, so the report can never drift from the
session.  The answer key ships in the file BY DESIGN (the reveal is
the stored explanation; no engine call exists at view time, so
alternatives cannot be engine-graded in the browser -- the check is
legality + exact best match, anything else shows the answer for
self-grading).  Selection parity: the embedded drills are exactly
build_drills' default selection (blunders), in game order.  The
payload travels with the same < -> \\u003c escaping as the viewer,
inserted via textContent only; output is byte-deterministic.
"""
from __future__ import annotations

import chess

from teacher.drill import Drill, build_drills, reveal_line, drill_prompt
from teacher.reviewboard import drill_payload, drills_section

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def _entry(label="blunder", best_uci="g1f3", best_san="Nf3",
           san="e4", explanation="it hangs the queen."):
    cls = type("C", (), {"label": label, "win_pct_before": 54.0,
                         "win_pct_after": 21.3, "missed_mate": False,
                         "walked_into_mate": False})
    board = chess.Board(START)
    board.push_san(san)
    line = None
    if best_uci:
        from teacher.types import LineEval
        move = chess.Move.from_uci(best_uci)
        assert move in chess.Board(START).legal_moves
        line = LineEval(moves=[move], cp=-200, mate=None, depth=12)
    return type("E", (), {"classification": cls, "color": chess.WHITE,
                          "facts": [], "san": san,
                          "fen_before": START, "fen_after": board.fen(),
                          "best_line_before": line,
                          "best_line_after": None,
                          "ply": 0, "move_number": 1,
                          "is_black": False,
                          "what_happened": [explanation],
                          "why_it_matters": None,
                          "better": None, "escalated": False})()


def test_prompt_and_reveal_come_from_one_formatter() -> None:
    games = [[_entry()]]
    drills = build_drills([_entry()])
    assert len(drills) == 1
    assert drill_prompt(drills[0], 1, 1) == \
        "drill 1/1: your move 1. e4 was a blunder"
    assert reveal_line(drills[0]) == \
        "Not this one. Better: Nf3 -- it hangs the queen."


def test_payload_matches_build_drills_selection() -> None:
    games = [[_entry(), _entry(label="mistake"), _entry(label="best")]]
    payload = drill_payload(games)
    expected = build_drills(games[0])
    assert len(payload) == len(expected) == 1
    assert payload[0]["fen"] == expected[0].fen_before
    assert payload[0]["best_san"] == expected[0].best_san
    assert payload[0]["game"] == 1                 # 1-based, like the report
    assert payload[0]["prompt"] == drill_prompt(expected[0], 1, 1)


def test_payload_carries_the_answer_key() -> None:
    payload = drill_payload([[_entry()]])
    item = payload[0]
    assert item["best_uci"] == "g1f3"
    assert item["explanation"] == "it hangs the queen."
    assert item["reveal"] == "Not this one. Better: Nf3 -- it hangs the queen."


def test_section_ships_the_key_escaped_and_deterministic() -> None:
    games = [[_entry()]]
    section = drills_section(games)
    again = drills_section(games)
    assert section == again                        # byte-deterministic
    assert "application/json" in section
    assert "Nf3" in section                        # the answer key ships
    raw = section.split('id="brd-data">', 1)[1].split("</script>", 1)[0]
    assert "<" not in raw                          # escaped payload
    assert "find the better move" in section
    assert "drill 1/1" in section


def test_empty_case_is_honest() -> None:
    games = [[_entry(label="best")]]
    section = drills_section(games)
    assert "no drills" in section


def test_cli_report_ships_the_drill_mode(tmp_path) -> None:
    from conftest import require_stockfish
    require_stockfish()
    from teacher import cli
    pgn = tmp_path / "r.pgn"
    out = tmp_path / "report.html"
    # a real (engine-verified) blunder: 5.Nxe5?? loses the knight
    pgn.write_text(
        '[Event "a"]\n[White "A"]\n[Black "B"]\n[Result "1-0"]\n\n'
        "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. b4 Bxb4 5. Nxe5 Nxe5 1-0\n",
        encoding="utf-8")
    rc = cli.main(["report", str(pgn), "-o", str(out),
                   "--review-time", "0.05"])
    assert rc == 0
    html = out.read_text(encoding="utf-8")
    assert "brd-data" in html                      # the drill payload id
    assert "drill 1/" in html or "no drills" in html
