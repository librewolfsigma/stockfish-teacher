"""W4.2 convert/defend drills: positions where the eval was DECISIVE
but the game drifted -- the winning technique that failed (win >= 90
and the game did not end in a win) and the draw-necessary defense that
held (win% <= 10 and the game ended in a draw).  Drift is measured by
the same win% engine as everything else; the crossing position (FEN)
is published so the drill replays on the board.

Honesty pinned here: a game with no Result header can make no drift
claim and is skipped, counted; a decisive eval that was CONVERTED (or
a lost position that was lost anyway) fires nothing; the drill fires
at the FIRST crossing only; the user side comes from --player/--color,
and without them both sides are reported symmetrically.
"""
from __future__ import annotations

import chess

from teacher.drift import drift_drills, drift_report, user_result


def _entry(index, win_pct, user_color=chess.WHITE):
    """One review entry: the mover is user_color (or the opponent)."""
    cls = type("C", (), {"win_pct_before": win_pct, "label": "best"})
    return type("E", (), {
        "ply": index, "move_number": index // 2 + 1,
        "is_black": (index % 2 == 1), "san": "Qd3", "color": user_color,
        "fen_before": chess.Board().fen(),
        "classification": cls})()


def test_user_result_translation() -> None:
    assert user_result("1/2-1/2", False) == "draw"
    assert user_result("1-0", False) == "win"
    assert user_result("1-0", True) == "loss"
    assert user_result("0-1", True) == "win"
    assert user_result("*", False) is None
    assert user_result(None, False) is None


def test_convert_fires_on_the_drawn_win() -> None:
    game = [_entry(0, 50.0, chess.WHITE),
            _entry(2, 95.0, chess.WHITE),   # decisive, then drifted
            _entry(1, 50.0, chess.BLACK),
            _entry(3, 60.0, chess.BLACK)]
    drills = drift_drills([game], ["1/2-1/2"], [False])
    assert len(drills) == 1
    assert drills[0].kind == "convert" and drills[0].side == "white"
    assert drills[0].win_pct == 95.0 and drills[0].result == "draw"


def test_converted_win_fires_nothing() -> None:
    game = [_entry(0, 95.0, chess.WHITE), _entry(1, 50.0, chess.BLACK)]
    assert drift_drills([game], ["1-0"], [False]) == []


def test_defend_fires_on_the_held_draw() -> None:
    game = [_entry(0, 8.0, chess.BLACK), _entry(1, 50.0, chess.WHITE)]
    drills = drift_drills([game], ["1/2-1/2"], [True])
    assert len(drills) == 1
    assert drills[0].kind == "defend" and drills[0].side == "black"
    assert drills[0].win_pct == 8.0 and drills[0].result == "draw"


def test_defense_that_was_lost_fires_nothing() -> None:
    game = [_entry(0, 8.0, chess.BLACK), _entry(1, 50.0, chess.WHITE)]
    assert drift_drills([game], ["0-1"], [True]) == []


def test_first_crossing_only() -> None:
    game = [_entry(0, 93.0, chess.WHITE), _entry(2, 97.0, chess.WHITE)]
    drills = drift_drills([game], ["1/2-1/2"], [False])
    assert len(drills) == 1 and drills[0].win_pct == 93.0


def test_games_without_results_are_skipped_and_counted() -> None:
    game = [_entry(0, 95.0, chess.WHITE)]
    drills = drift_drills([game], ["*"], [False])
    assert drills == []
    text = drift_report(drift_drills([game], ["*"], [False]),
                        len([game]), skipped=1)
    assert "skipped" in text and "no Result header" in text


def test_both_sides_symmetric() -> None:
    # the same game seen from both sides without a user identity
    game = [_entry(0, 95.0, chess.WHITE), _entry(1, 8.0, chess.BLACK)]
    white = drift_drills([game], ["1/2-1/2"], [False])
    black = drift_drills([game], ["1/2-1/2"], [True])
    assert [d.kind for d in white] == ["convert"]
    assert [d.kind for d in black] == ["defend"]


def test_report_lines() -> None:
    game = [_entry(0, 95.0, chess.WHITE)]
    drills = drift_drills([game], ["1/2-1/2"], [False])
    text = drift_report(drills, 1, skipped=0)
    assert "convert/defend drills (1 game(s)" in text
    assert "win% 90" not in text
    assert ("- game 1, convert as white: win% 95.0 at 1.Qd3 "
            "(the position was winning) -- the game ended in a draw") \
        in text
    assert "replay the technique from:" in text


def test_report_empty_case() -> None:
    text = drift_report([], 1, skipped=0)
    assert "no drifted games in this corpus" in text


def test_cli_end_to_end(tmp_path, capsys) -> None:
    from conftest import require_stockfish
    require_stockfish()
    from teacher import cli
    pgn = tmp_path / "drift.pgn"
    # KQvK: decisively winning for White, "drawn" per the header
    pgn.write_text(
        '[Event "a"]\n[White "A"]\n[Black "B"]\n[Result "1/2-1/2"]\n'
        '[SetUp "1"]\n[FEN "8/8/8/8/8/2k5/8/K2Q4 w - - 0 1"]\n\n'
        "1. Qb3+ Kd4 1/2-1/2\n", encoding="utf-8")
    rc = cli.main(["drift", str(pgn), "--player", "A",
                   "--review-time", "0.05"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "convert/defend drills" in out
    assert "convert as white" in out
    assert "the game ended in a draw" in out
