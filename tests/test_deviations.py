"""W3.2 deviation drills: replay the line, the drill fires on the move
where YOUR eval collapsed -- judged by the engine, not by the book.

Honesty pinned here: the collapse is the published win% delta (the
review's own numbers); a collapse while still inside the book line is
NOT a deviation drill (the normal drills cover it); an opening the
tables cannot name still fires (book_plies 0, unnamed line) because
the collapse is engine-judged; no collapse means no drill.
"""
from __future__ import annotations

import chess

from teacher.deviations import (DeviationDrill, deviation_drills,
                                deviation_report)

ITALIAN = ["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "b4"]  # Evans, 7 plies
SICILIAN = ["e4", "c5", "Nf3", "d6", "d4", "cxd4"]        # B50, 6 plies


def _game(sans, weak_at, label="blunder", before=54.0, after=21.3):
    """A coherent fake game: real FENs, real SANs, real best moves."""
    board = chess.Board()
    entries = []
    for index, san in enumerate(sans):
        fen = board.fen()
        color = board.turn
        move = board.parse_san(san)
        is_weak = index in weak_at
        cls = type("C", (), {
            "label": label if is_weak else "best",
            "win_pct_before": before if is_weak else 52.0,
            "win_pct_after": after if is_weak else 51.0,
            "loss": (before - after) if is_weak else 1.0,
            "missed_mate": False, "walked_into_mate": False})
        best = next(iter(board.legal_moves))
        line = type("L", (), {"moves": [best]})()
        entries.append(type("E", (), {
            "ply": index, "move_number": board.fullmove_number,
            "is_black": color == chess.BLACK, "san": san,
            "color": color, "fen_before": fen,
            "best_line_before": line,
            "classification": cls, "facts": [],
            "what_happened": [], "best_line_after": None})())
        board.push(move)
    return entries


def test_drill_fires_out_of_book_with_published_collapse() -> None:
    # the real table covers the 7 Evans plies AND 4...Bxb4 5.c3 (the
    # W8 parse fix made that visible); 4...d6 leaves the book line, so
    # the collapse is Black's genuinely out-of-book 4th move
    game = _game(ITALIAN + ["d6"], weak_at={7})
    drills = deviation_drills([game])
    assert len(drills) == 1
    d = drills[0]
    assert d.opening == "Italian Game: Evans Gambit (C51)"
    assert d.book_plies == 7
    assert d.line_sans == ITALIAN + ["d6"]
    assert d.loss == 54.0 - 21.3
    assert d.win_pct_before == 54.0 and d.win_pct_after == 21.3
    assert d.move_number == 4 and d.is_black is True


def test_collapse_inside_the_book_is_not_a_deviation() -> None:
    game = _game(ITALIAN + ["Bxb4"], weak_at={3})   # still in book
    assert deviation_drills([game]) == []


def test_unnamed_opening_still_fires(monkeypatch) -> None:
    # W8: with the bundled table actually loading, every first move is
    # named somewhere -- the unnamed case now only exists in the
    # stripped-install fallback.  Simulate it: no TSV index, a first
    # move the built-in BOOK does not know (g3), the collapse still
    # fires because it is engine-judged, book or not
    import teacher.openings as openings_module
    monkeypatch.setattr(openings_module, "_TSV_INDEX", {})
    game = _game(["g3", "g5", "Bg2"], weak_at={2})
    drills = deviation_drills([game])
    assert len(drills) == 1
    assert drills[0].opening is None and drills[0].book_plies == 0


def test_no_collapse_no_drill() -> None:
    game = _game(ITALIAN + ["Bxb4"], weak_at=set())
    assert deviation_drills([game]) == []


def test_best_and_good_moves_never_fire() -> None:
    game = _game(ITALIAN + ["d6"], weak_at={7}, label="inaccuracy")
    assert len(deviation_drills([game])) == 1  # weak label: fires
    game2 = _game(ITALIAN + ["d6"], weak_at=set())
    game2[7].classification.label = "good"
    assert deviation_drills([game2]) == []     # quiet bands never fire


def test_deterministic_order_across_games() -> None:
    # 4.h4 leaves the real table's 6-ply Sicilian line (4.Nxd4 /
    # 4.Qxd4 are named -- h4 is not); the Evans d6 leaves at ply 7
    g1 = _game(SICILIAN + ["h4"], weak_at={6})
    g2 = _game(ITALIAN + ["d6"], weak_at={7})
    drills = deviation_drills([g1, g2])
    assert [(d.game_index, d.move_number, d.is_black) for d in drills] \
        == [(0, 4, False), (1, 4, True)]  # ply 6 = White's 4th move
    assert drills[0].opening == "Sicilian Defense (B50)"


def test_report_publishes_the_delta_and_the_line() -> None:
    games = [_game(ITALIAN + ["d6"], weak_at={7})]
    text = deviation_report(deviation_drills(games))
    assert "deviation drills (1 game(s)" in text
    assert "judged by the engine" in text
    assert "Italian Game: Evans Gambit (C51), book 7 plies" in text
    assert "4...d6 (blunder) -- win% 54.0 -> 21.3 (-32.7)" in text
    assert "replay: 1.e4 e5 2.Nf3 Nc6 3.Bc4 Bc5 4.b4 d6" in text


def test_report_empty_case_is_honest() -> None:
    games = [_game(ITALIAN + ["Bxb4"], weak_at=set())]
    text = deviation_report(deviation_drills(games))
    assert "no deviation drills" in text


def test_cli_deviations_end_to_end(tmp_path, capsys) -> None:
    from conftest import require_stockfish
    require_stockfish()
    from teacher import cli
    pgn = tmp_path / "games.pgn"
    pgn.write_text(
        # 5.Nxe5?? loses the knight to ...Nxe5: an out-of-book collapse
        # (the Evans book covers plies 0-6, so White's 5th move is past it)
        '[Event "a"]\n[White "A"]\n[Black "B"]\n\n'
        "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. b4 Bxb4 5. Nxe5 Nxe5 6. d4 "
        "1-0\n\n"
        '[Event "b"]\n[White "A"]\n[Black "C"]\n\n'
        "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. b4 Bxb4 5. Nxe5 Nxe5 6. d4 "
        "1-0\n\n"
        '[Event "c"]\n[White "A"]\n[Black "D"]\n\n'
        "1. e4 e5 2. Nf3 Nc6 3. Bc4 Nf6 4. d3 1-0\n", encoding="utf-8")
    rc = cli.main(["deviations", str(pgn), "--player", "A",
                   "--review-time", "0.05"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "deviation drills" in out
    assert "win%" in out and "->" in out
