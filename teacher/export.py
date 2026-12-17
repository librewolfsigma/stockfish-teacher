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

from .explain import FULL_BLOCK_LABELS, ReviewEntry, classification_blocks
from .variations import VariationReview

# standard NAG codes for the labels we emit (W8 taxonomy: !! for
# brilliant, ! for great, ?! for tricky -- the same code as an
# inaccuracy, the badge is in the block text)
NAG_FOR_LABEL = {"inaccuracy": 6, "mistake": 2, "blunder": 4,
                 "brilliant": 3, "great": 1, "tricky": 6}


def _node_path(game: chess.pgn.Game,
               path: list) -> list[chess.pgn.GameNode] | None:
    """Follow the re-parsed tree along `path` (by move identity); None
    if the PGN does not carry that line."""
    node: chess.pgn.GameNode = game
    nodes: list[chess.pgn.GameNode] = []
    for move in path:
        child = next((c for c in node.variations if c.move == move), None)
        if child is None:
            return None
        node = child
        nodes.append(node)
    return nodes


def export_annotated(
    reviews: list[list[ReviewEntry]],
    pgn_text: str,
    variation_reviews: list[list[VariationReview]] | None = None,
) -> str:
    """The annotated PGN text for the reviewed games (same order/count)."""
    stream = io.StringIO(pgn_text)
    out = io.StringIO()
    for gi, entries in enumerate(reviews):
        game = chess.pgn.read_game(stream)
        if game is None:
            break
        for node, entry in zip(game.mainline(), entries):
            nag = NAG_FOR_LABEL.get(entry.classification.label)
            if nag is not None:
                node.nags.add(nag)
            if classification_blocks(entry.classification):
                # APPEND to any comment the PGN already carried: wiping a
                # user's annotation would lose information
                node.comment = (f"{node.comment} {entry.render()}"
                                if node.comment else entry.render())
        vrs = (variation_reviews[gi] if variation_reviews
               and gi < len(variation_reviews) else None)
        if vrs:
            # candidate-move labels go on the variation NODES only, from
            # the branch point onward — the mainline prefix already
            # carries the played-move comments above.  Lines share their
            # prefix nodes, so a node is commented at most once.
            seen_nodes: set[int] = set()
            for vr in vrs:
                nodes = _node_path(game, vr.path)
                if nodes is None or len(nodes) != len(vr.entries):
                    continue
                for node, entry in zip(nodes[vr.branch_ply:],
                                       vr.entries[vr.branch_ply:]):
                    if id(node) in seen_nodes:
                        continue
                    seen_nodes.add(id(node))
                    text = f"(variation) {entry.render()}"
                    node.comment = (f"{node.comment} {text}"
                                    if node.comment else text)
                    nag = NAG_FOR_LABEL.get(entry.classification.label)
                    if nag is not None:
                        node.nags.add(nag)
        print(game, file=out, end="\n\n")
    return out.getvalue()


def export_to_file(reviews: list[list[ReviewEntry]], pgn_text: str,
                   out_path: str,
                   variation_reviews: list[list[VariationReview]] | None = None,
                   ) -> int:
    """Write the annotated PGN; returns its byte size."""
    text = export_annotated(reviews, pgn_text, variation_reviews)
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return len(text.encode("utf-8"))
