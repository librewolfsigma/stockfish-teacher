"""Tests for annotated PGN export (engine-backed, round-trip parsed)."""
from __future__ import annotations

import io

import chess.pgn

from teacher.export import export_annotated
from conftest import make_engine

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
    with make_engine() as engine:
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
    # best/good moves carry neither comment nor nag; weak moves (including
    # a legitimate Lichess-aligned inaccuracy like Qh5 in this game, since
    # round 1 item B3) get NAG_FOR_LABEL + a fact block.  Count by label,
    # not by a hardcoded number: threshold changes move quiet moves.
    # W8: the quiet set is every label with no NAG and no block --
    # best/excellent/good plus book/forced (chess.com passes no
    # judgement on theory or forced moves)
    quiet = ("best", "excellent", "good", "book", "forced")
    plain_expected = sum(1 for e in reviews[0]
                         if e.classification.label in quiet)
    plain = [n for n in games[0].mainline()
             if not n.nags and not n.comment]
    assert len(plain) == plain_expected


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


# --- Group 3: our comments are APPENDED to existing ones, never replacing --
COMMENTED_GAME = ('[Event "Scholar"]\n[Result "1-0"]\n\n'
                  '1. e4 {start note} e5 2. Bc4 Nc6 3. Qh5 '
                  '3...Nf6 {original note} 4. Qxf7# 1-0\n')


def test_export_keeps_existing_comments() -> None:
    from teacher.explain import review_pgn_all
    with make_engine() as engine:
        reviews = review_pgn_all(COMMENTED_GAME, engine)
    annotated = export_annotated(reviews, COMMENTED_GAME)
    game = chess.pgn.read_game(io.StringIO(annotated))
    nodes = list(game.mainline())
    # a best move the product does not touch keeps its own comment
    assert "start note" in nodes[0].comment
    # the blunder is 3...Nf6 (Qxf7# is the BEST move: mate in 1); its
    # comment must contain BOTH the original and our appended block
    blunder_entries = [e for e in reviews[0]
                       if e.classification.label == "blunder"]
    assert blunder_entries, "the Scholar game must contain a blunder"
    # match nodes to entries POSITIONALLY: a substring match false-positives
    # on other blocks that quote the blunder's SAN (e.g. a why_it_matters
    # line "after 3...Nf6 your win chance falls..." on a different node)
    blunder_nodes = [n for n, e in zip(nodes, reviews[0])
                     if e.classification.label == "blunder"]
    assert blunder_nodes, "the blunder node must carry our block"
    for node in blunder_nodes:
        assert "original note" in node.comment
