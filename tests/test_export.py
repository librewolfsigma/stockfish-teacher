"""Tests for annotated PGN export (engine-backed, round-trip parsed)."""
from __future__ import annotations

import io

import chess.pgn

from teacher.export import export_annotated

TWO_GAMES = """[Event "Scholar"]
[Result "1-0"]

1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0

[Event "Legal"]
[Result "1-0"]

1. e4 e5 2. Bc4 d6 3. Nf3 Bg4 4. Nc3 g6 5. Nxe5 Bxd1 6. Bxf7+ Ke7 7. Nd5# 1-0
"""


def _review_and_export():
    from teacher.engine import Engine
    from teacher.explain import review_pgn_all
    with Engine() as engine:
        reviews = review_pgn_all(TWO_GAMES, engine)
    return reviews, export_annotated(reviews, TWO_GAMES)


def test_export_round_trips_with_nags_and_comments() -> None:
    reviews, annotated = _review_and_export()
    stream = io.StringIO(annotated)
    games = []
    while True:
        game = chess.pgn.read_game(stream)
        if game is None:
            break
        games.append(game)
    assert len(games) == len(reviews) == 2
    assert games[0].headers["Event"] == "Scholar"  # headers preserved
    first_blunder = None
    for node in games[0].mainline():
        if 4 in node.nags:  # ?? = blunder glyph
            first_blunder = node
            break
    assert first_blunder is not None
    # the attached comment is the verified block (header carries the SAN)
    blunder_entries = [e for e in reviews[0]
                       if e.classification.label == "blunder"]
    assert any(e.san in first_blunder.comment for e in blunder_entries)
    # best/good moves carry neither comment nor nag
    plain = [n for n in games[0].mainline()
             if not n.nags and not n.comment]
    assert len(plain) >= len(reviews[0]) - 1


def test_exported_moves_are_unchanged() -> None:
    reviews, annotated = _review_and_export()
    stream = io.StringIO(annotated)
    for entries in reviews:
        game = chess.pgn.read_game(stream)
        assert game is not None
        moves = [node.move for node in game.mainline()]
        assert len(moves) == len(entries)  # same move count as the review
        board = game.board()
        for move in moves:
            board.push(move)  # raises if the sequence became illegal
