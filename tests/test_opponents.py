"""W3.3 opponent-model notes: recurring opponent setups in the corpus,
from the same games and the same fact rules.

Honesty rules pinned here: counts cite games; a setup seen in fewer
than OPPONENT_MIN_GAMES distinct games is NEVER called a pattern (the
minimum-N gate); the first move is White's choice and the defense name
is Black's choice; games the --player filter cannot place are excluded
and the exclusion is stated.
"""
from __future__ import annotations

import chess

from teacher.opponents import (CauseNote, SetupNote, opponent_setups,
                               opponent_weak_causes, opponents_report)

E4_GAME = ["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "b4"]  # Italian-ish
C4_GAME = ["c4", "e5", "Nc3", "Nf6", "g3"]
D4_GAME = ["d4", "d5", "c4", "e6"]
SICILIAN = ["e4", "c5", "Nf3", "d6", "d4", "cxd4"]


def test_white_opponent_first_moves_with_gate() -> None:
    sans = [E4_GAME, E4_GAME, C4_GAME, E4_GAME]     # 1.e4 x3, 1.c4 x1
    colors = [False, False, False, False]           # opponents all White
    notes = opponent_setups(sans, colors, min_games=3)
    assert [(n.detail, len(n.games)) for n in notes] == [("e4", 3)]
    assert notes[0].games == [0, 1, 3]              # cites games, sorted
    assert notes[0].side == "white" and notes[0].kind == "first move"


def test_black_opponent_defenses_named_by_the_opening() -> None:
    sans = [SICILIAN, SICILIAN, E4_GAME, D4_GAME]   # 2 Sicilians + others
    colors = [True, True, True, True]               # opponents all Black
    notes = opponent_setups(sans, colors, min_games=2)
    # the longest matching prefix wins (6 plies reach B50)
    assert [(n.detail, len(n.games)) for n in notes] \
        == [("Sicilian Defense (B50)", 2)]  # the real table's node name
    assert notes[0].kind == "defense (opening)"
    assert notes[0].games == [0, 1]


def test_below_the_gate_no_setup_is_claimed() -> None:
    sans = [E4_GAME, C4_GAME, D4_GAME]              # three different opens
    colors = [False, False, False]
    assert opponent_setups(sans, colors, min_games=3) == []


START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def _entry(color, label, kinds=(), san="e4"):
    cls = type("C", (), {"label": label, "win_pct_before": 60.0,
                         "win_pct_after": 40.0, "missed_mate": False,
                         "walked_into_mate": False})
    facts = [type("F", (), {"kind": k, "side": color,
                            "squares": []})() for k in kinds]
    # best_line_after exists (None) — entry_causes reads it
    return type("E", (), {"classification": cls, "color": color,
                          "facts": facts, "san": san,
                          "fen_before": START, "what_happened": [],
                          "best_line_after": None})()


def test_opponent_weak_causes_cite_games_and_gate() -> None:
    # opponents are White in all three games; two of them hang material
    reviews = [
        [_entry(chess.WHITE, "blunder", ("hanging",)),
         _entry(chess.BLACK, "best")],
        [_entry(chess.WHITE, "mistake", ("hanging",))],
        [_entry(chess.WHITE, "blunder", ("trapped",))],
    ]
    colors = [False, False, False]
    notes = opponent_weak_causes(reviews, colors, min_games=2)
    assert [(n.kind, n.count, n.games) for n in notes] \
        == [("hanging", 2, [0, 1])]
    # the single trapped case is below the gate: not claimed
    assert all(n.kind != "trapped" for n in notes)


def test_opponent_weak_causes_ignores_the_user_side() -> None:
    reviews = [[_entry(chess.BLACK, "blunder", ("hanging",)),
                _entry(chess.WHITE, "best")]]
    notes = opponent_weak_causes(reviews, [False], min_games=1)
    assert notes == []  # the BLACK blunder is the user's, not theirs


def test_report_states_games_gate_and_citations() -> None:
    reviews = [[_entry(chess.WHITE, "blunder", ("hanging",))]] * 3
    pgn = "\n\n".join(f'[Event "g{i}"]\n[White "B"]\n[Black "A"]\n\n'
                       f"1. e4 *" for i in range(3)) + "\n"
    text = opponents_report(reviews, pgn, player="A")
    assert "opponent notes (3 of 3 games" in text
    assert ">= 3 games" in text or "3 games" in text
    assert "- e4 -- 3 game(s)" in text
    assert "hanging" in text


def test_report_excludes_games_the_player_is_not_in() -> None:
    reviews = [[_entry(chess.WHITE, "best")]] * 2
    pgn = ('[Event "a"]\n[White "A"]\n[Black "B"]\n\n1. e4 *\n\n'
           '[Event "b"]\n[White "X"]\n[Black "Y"]\n\n1. d4 *\n')
    text = opponents_report(reviews, pgn, player="A")
    assert "excluded" in text and "1 of 2" in text


def test_report_without_flags_reports_both_sides() -> None:
    reviews = [[_entry(chess.WHITE, "best"),
                _entry(chess.BLACK, "best", san="e5")]] * 3
    pgn = "\n\n".join('[Event "g"]\n[White "A"]\n[Black "B"]\n\n1. e4 *'
                       for _ in range(3)) + "\n"
    text = opponents_report(reviews, pgn)
    assert "as White" in text and "as Black" in text


def test_cli_opponents_end_to_end(tmp_path, capsys) -> None:
    from conftest import require_stockfish
    require_stockfish()
    from teacher import cli
    pgn = tmp_path / "games.pgn"
    pgn.write_text(
        '[Event "a"]\n[White "B"]\n[Black "A"]\n\n'
        "1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0\n\n"
        '[Event "b"]\n[White "C"]\n[Black "A"]\n\n'
        "1. e4 e5 2. Bc4 d6 3. Nf3 Bg4 4. Nc3 g6 1-0\n\n"
        '[Event "c"]\n[White "D"]\n[Black "A"]\n\n'
        "1. e4 c5 2. Nf3 d6 1-0\n", encoding="utf-8")
    rc = cli.main(["opponents", str(pgn), "--player", "A",
                   "--review-time", "0.05"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "opponent notes (3 of 3 games" in out
    assert "as White, opponents opened:" in out  # A was Black twice
