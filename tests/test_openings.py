"""Opening detection tests (pure table matching, no engine, no network).

W8 note: these pins were rewritten when the bundled-table parse bug
was fixed (the old number-stripping regex ate digits INSIDE SANs --
"Nf3" parsed as "Nf" -- so the 3.9k-line Lichess table silently never
matched and every lookup fell through to the tiny built-in BOOK).
The pins below assert the REAL table's answers, each verified against
chess truth; transposition names (a mid-tree position inherits the
first registered containing line's name) are a documented
approximation -- membership and the deviation ply are exact."""
from __future__ import annotations

import io

import chess.pgn

from teacher.openings import opening_for, openings_report


def test_italian_sequence_with_a_nonsense_fourth() -> None:
    # the table covers 1.e4 e5 2.Nf3 Nc6 3.Bc4 Bc5 (Giuoco Piano
    # tree); the 4th "Nf3" is impossible chess (the knight is already
    # there) -- the first move the book does not know
    info = opening_for(["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5", "Nf3"])
    assert info is not None and info.book_plies == 6
    assert info.deviation_san == "Nf3"
    assert "Italian" in info.name


def test_longest_prefix_wins() -> None:
    # Najdorf is reached through the generic Sicilian prefixes, and
    # the real table's Najdorf tree covers ...a6 Be2 e5 itself
    najdorf = ("e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be2 e5").split()
    info = opening_for(najdorf)
    assert info is not None
    assert "Najdorf" in info.name
    assert info.book_plies == 12
    assert info.deviation_san is None


def test_check_suffixes_and_deviation_are_normalized() -> None:
    info = opening_for(["e4", "e5+", "Nf3#", "Nc6", "Bb5"])
    assert info.name == "Ruy Lopez"
    assert info.deviation_san == "a6" or info.deviation_san is None


def test_whole_game_still_in_book() -> None:
    # 3...Nf6 (the Berlin) is inside the Ruy Lopez tree in the real
    # table: the game has not left theory, no deviation exists
    info = opening_for(["e4", "e5", "Nf3", "Nc6", "Bb5", "Nf6"])
    assert info is not None and info.book_plies == 6
    assert info.deviation_san is None
    assert "Ruy Lopez" in info.name


def test_empty_sequence_returns_none() -> None:
    # every legal first move is named in the bundled table (the A00
    # family), so no non-empty sequence is ever "unknown" any more;
    # only the empty game is
    assert opening_for([]) is None


def test_white_deviation_gets_one_dot() -> None:
    # 1.h4 g5 is the Kádas Opening: Schneider Gambit; 2.Nc3 leaves
    # the table on WHITE's 2nd move: White moves print n., Black
    # moves print n...  (bug used to invert)
    text = openings_report([["h4", "g5", "Nc3"]])
    assert "game 1: Kádas Opening: Schneider Gambit (A00), left book at 2.Nc3" in text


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
    # Bird's Defense Deferred IS the table's line for 3...a6 4.Ba4:
    # the game never left theory.  And 1.h4 g5 is the Schneider Gambit
    assert "game 1: Ruy Lopez: Bird's Defense Deferred (C70), still in book after 7 plies" in text
    assert "game 2: Kádas Opening: Schneider Gambit (A00), still in book after 2 plies" in text
