"""Annotated PGN export: standard glyphs + verified comments.

Writes the reviewed games back as a normal PGN file, adding the standard
annotation glyphs to weak moves (?! = inaccuracy, ? = mistake, ?? =
blunder) and the verified explanation text as a comment on every move
that gets a full block (weak moves and missed/walked-into mate).  Best
and good moves stay untouched, so the file stays readable in any GUI
(chess.com/lichess import, Arena, Scid, ...).
"""
from __future__ import annotations

import io

import chess.pgn

from .explain import FULL_BLOCK_LABELS, ReviewEntry

# standard NAG codes for the labels we emit
NAG_FOR_LABEL = {"inaccuracy": 6, "mistake": 2, "blunder": 4}


def export_annotated(reviews: list[list[ReviewEntry]], pgn_text: str) -> str:
    """The annotated PGN text for the reviewed games (same order/count)."""
    stream = io.StringIO(pgn_text)
    out = io.StringIO()
    for entries in reviews:
        game = chess.pgn.read_game(stream)
        if game is None:
            break
        for node, entry in zip(game.mainline(), entries):
            nag = NAG_FOR_LABEL.get(entry.classification.label)
            if nag is not None:
                node.nags.add(nag)
            if (entry.classification.label in FULL_BLOCK_LABELS
                    or entry.classification.missed_mate
                    or entry.classification.walked_into_mate):
                # APPEND to any comment the PGN already carried: wiping a
                # user's annotation would lose information
                node.comment = (f"{node.comment} {entry.render()}"
                                if node.comment else entry.render())
        print(game, file=out, end="\n\n")
    return out.getvalue()


def export_to_file(reviews: list[list[ReviewEntry]], pgn_text: str,
                   out_path: str) -> int:
    """Write the annotated PGN; returns its byte size."""
    text = export_annotated(reviews, pgn_text)
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return len(text.encode("utf-8"))
