"""W3.1 repertoire extraction: the user's openings from THEIR corpus,
grouped into named lines, ranked most-played first, with the collapse
spots (where YOUR eval dropped) carrying the FEN and the replay line
so every claim can be set up on the board.

Honesty pinned here: counts cite games; the user side comes from
--player/--color (without them BOTH sides are reported, no assumption
of who the user is); an opening the tables cannot name goes in an
"unnamed line" bucket, never guessed; a line with no collapse says so
instead of inventing a problem.
"""
from __future__ import annotations

import chess

from teacher.repertoire import repertoire_lines, repertoire_report

ITALIAN = ["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "b4"]  # Evans, 7 plies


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
        entries.append(type("E", (), {
            "ply": index, "move_number": board.fullmove_number,
            "is_black": color == chess.BLACK, "san": san,
            "color": color, "fen_before": fen,
            "best_line_before": type("L", (), {"moves": [best]})(),
            "classification": cls, "facts": [],
            "what_happened": [], "best_line_after": None})())
        board.push(move)
    return entries


def test_groups_by_opening_and_user_side() -> None:
    games = [_game(ITALIAN + ["Bxb4", "Nxe5"], weak_at={8}),
             _game(ITALIAN + ["Bxb4", "Nxe5"], weak_at=set()),
             _game(["e4", "c5", "Nf3", "d6"], weak_at=set())]
    # the user is White in games 0-1 and Black in game 2
    lines = repertoire_lines(games, [False, False, True])
    assert [(ln.opening, ln.side, len(ln.games)) for ln in lines] \
        == [("Italian Game: Evans Gambit (C51)", "white", 2),
            ("Sicilian Defense (B50)", "black", 1)]
    assert lines[0].games == [0, 1]     # cites games, most-played first


def test_spots_carry_fen_and_replay_line() -> None:
    games = [_game(ITALIAN + ["Bxb4", "Nxe5"], weak_at={8})]
    lines = repertoire_lines(games, [False])
    assert len(lines[0].spots) == 1
    spot = lines[0].spots[0]
    board = chess.Board(spot.fen_before)  # replays on the board
    assert board.san(board.parse_san(spot.san)) == spot.san
    assert spot.line_sans == ITALIAN + ["Bxb4", "Nxe5"]
    assert spot.loss == 54.0 - 21.3


def test_user_side_filters_the_spots() -> None:
    # the collapse is the OPPONENT's (Black's Bxb4); the user is White
    games = [_game(ITALIAN + ["Bxb4"], weak_at={7})]
    lines = repertoire_lines(games, [False])
    assert lines[0].spots == []
    lines_black_user = repertoire_lines(games, [True])
    assert len(lines_black_user[0].spots) == 1  # their collapse


def test_collapse_inside_book_is_still_a_repertoire_spot() -> None:
    # unlike W3.2 deviations, the repertoire owns ALL collapses in the
    # line -- in book or out; ply 2 is the USER's Nf3, still in book
    games = [_game(ITALIAN + ["Bxb4"], weak_at={2})]
    lines = repertoire_lines(games, [False])
    assert len(lines[0].spots) == 1


def test_unnamed_line_bucket(monkeypatch) -> None:
    # W8: every first move is named in the loaded table (the Lemming
    # Defense is real), so the unnamed bucket is only reachable in the
    # stripped-install fallback -- simulate it: no TSV index, a first
    # move the built-in BOOK does not know
    import teacher.openings as openings_module
    monkeypatch.setattr(openings_module, "_TSV_INDEX", {})
    games = [_game(["g3", "g5", "Bg2"], weak_at={2})]
    lines = repertoire_lines(games, [False])
    assert lines[0].opening == "unnamed line"


def test_report_cites_games_and_replays() -> None:
    games = [_game(ITALIAN + ["Bxb4", "Nxe5"], weak_at={8})]
    text = repertoire_report(repertoire_lines(games, [False]))
    assert "your repertoire (1 game(s), 1 line(s)" in text
    assert "Evans Gambit (C51) as White -- 1 game(s) (games 1)" in text
    assert "5.Nxe5 (blunder) -- win% 54.0 -> 21.3 (-32.7)" in text
    assert "replay: 1.e4 e5 2.Nf3 Nc6 3.Bc4 Bc5 4.b4 Bxb4 5.Nxe5" in text
    assert "position:" in text


def test_line_without_collapse_is_honest() -> None:
    games = [_game(ITALIAN + ["Bxb4"], weak_at=set())]
    text = repertoire_report(repertoire_lines(games, [False]))
    assert "no eval collapse recorded in this line" in text


def test_cli_repertoire_end_to_end(tmp_path, capsys) -> None:
    from conftest import require_stockfish
    require_stockfish()
    from teacher import cli
    pgn = tmp_path / "games.pgn"
    pgn.write_text(
        '[Event "a"]\n[White "A"]\n[Black "B"]\n\n'
        "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. b4 Bxb4 5. Nxe5 Nxe5 6. d4 "
        "1-0\n\n"
        '[Event "b"]\n[White "A"]\n[Black "C"]\n\n'
        "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. b4 Bxb4 5. Nxe5 Nxe5 6. d4 "
        "1-0\n\n"
        # A as Black here: the both-sides... the player view must show
        # BOTH of A's sides
        '[Event "c"]\n[White "D"]\n[Black "A"]\n\n'
        "1. e4 c5 2. Nf3 d6 1-0\n", encoding="utf-8")
    rc = cli.main(["repertoire", str(pgn), "--player", "A",
                   "--review-time", "0.05"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "your repertoire" in out
    assert "as White" in out and "as Black" in out  # both of A's sides
