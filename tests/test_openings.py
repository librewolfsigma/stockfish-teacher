"""Opening detection tests (pure table matching, no engine, no network)."""
from __future__ import annotations

import io

import chess.pgn

from teacher.openings import opening_for, openings_report


def test_italian_game_detected() -> None:
    info = opening_for(["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "Nf3"])
    assert info.name == "Italian Game" and info.eco == "C50"
    assert info.book_plies == 5
    assert info.deviation_san == "Bc5"  # the move after 3.Bc4


def test_longest_prefix_wins() -> None:
    # Najdorf is reached through the generic Sicilian prefixes
    najdorf = ("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be2 e5").split()
    info = opening_for(najdorf)
    assert info.name == "Sicilian, Najdorf" and info.eco == "B90"
    assert info.book_plies == 10  # the table prefix has 10 moves
    assert info.deviation_san == "Be2"


def test_check_suffixes_and_deviation_are_normalized() -> None:
    info = opening_for(["e4", "e5+", "Nf3#", "Nc6", "Bb5"])
    assert info.name == "Ruy Lopez"
    assert info.deviation_san == "a6" or info.deviation_san is None


def test_whole_game_still_in_book() -> None:
    # 1.e4 e5 2.Nf3 Nc6 3.Bb5 4...Nf6: the Ruy prefix ends at 3.Bb5, so
    # the 6th move (4...Nf6) is the first move beyond the matched prefix
    info = opening_for(["e4", "e5", "Nf3", "Nc6", "Bb5", "Nf6"])
    assert info.name == "Ruy Lopez"
    assert info.book_plies == 5
    assert info.deviation_san == "Nf6"


def test_unknown_sequence_returns_none() -> None:
    assert opening_for(["h4", "g5"]) is None
    assert opening_for([]) is None


def test_white_deviation_gets_one_dot() -> None:
    # 1.e4 c5 2.Nf3 leaves the 2-ply Sicilian book on WHITE's 2nd move:
    # White moves print n., Black moves print n...  (bug used to invert)
    text = openings_report([["e4", "c5", "Nf3"]])
    assert "game 1: Sicilian Defense (B20), left book at 2.Nf3" in text


def test_whole_game_still_in_book_reports_plies() -> None:
    text = openings_report([["e4", "c5", "Nf3", "d6"]])
    assert "still in book after 4 plies" in text  # plies, not "moves"


def test_openings_report_over_a_pgn() -> None:
    pgn = ('[Event "Italian"]\n\n'
           "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 *\n\n"
           '[Event "Odd"]\n\n'
           "1. h4 g5 *\n")
    sans_per_game = []
    stream = io.StringIO(pgn)
    while True:
        game = chess.pgn.read_game(stream)
        if game is None:
            break
        board = game.board()
        sans = []
        for move in game.mainline_moves():
            sans.append(board.san(move))
            board.push(move)
        sans_per_game.append(sans)
    text = openings_report(sans_per_game)
    assert "game 1: Ruy Lopez (C60), left book at 3...a6" in text
    assert "game 2: not in the built-in table" in text
