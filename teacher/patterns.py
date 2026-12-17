"""Cross-game verified pattern report.

Supercoach-style analysis, but on OUR terms: aggregate the weak moves
(inaccuracy/mistake/blunder) of many reviewed games into recurring causes.
Every counted cause is either a verified Fact kind the detectors found on
the position AFTER the weak move (the dangers the mover allowed) or one of
the two verifiable mate flags.  The report quotes counts and one replayable
example (FEN + move) per pattern -- no free-form chess claims anywhere.
"""
from __future__ import annotations

import chess
from collections import Counter

from .explain import ReviewEntry, causal_squares, fact_is_causal
from .features import DANGER_KINDS, is_danger_for

WEAK_LABELS = ("inaccuracy", "mistake", "blunder")


def is_weak(cls) -> bool:
    """A mistake-family classification, whichever badge sits on top.

    W8: the taxonomy overlays re-badge the LABEL (miss, tricky) while
    the BAND keeps the win% truth -- a tricky-inaccuracy is still an
    inaccuracy, and a miss is still a mistake-family event.  Every
    consumer of weak moves must ask this, not the label."""
    return (cls.label in WEAK_LABELS
            or getattr(cls, "band", "") in WEAK_LABELS)
# A4: the pattern arc ("N of your M weak moves share this cause") is only
# claimed when it is statistically honest: >= 3 games and >= 3 occurrences.
ARC_MIN_GAMES = 3
ARC_MIN_OCCURRENCES = 3
# classification flags are verifiable on the board, so they count as causes
FLAG_KINDS = ("missed_mate", "walked_into_mate")


def weak_moves(games: list[list[ReviewEntry]]) -> list[tuple[int, ReviewEntry]]:
    """(game_index, entry) for every weak move across all games."""
    return [
        (index, entry)
        for index, entries in enumerate(games)
        for entry in entries
        if is_weak(entry.classification)
    ]


def entry_causes(entry: ReviewEntry) -> set[str]:
    """The verified Fact kinds that CAUSE this one weak move (or its mate
    flags), judged by the same rules as the explanation pipeline.

    Shared by pattern_counts (the cross-game report) and build_drills
    (per-drill cause tags), so both surfaces can never disagree about
    what caused a move."""
    played = chess.Board(entry.fen_before).parse_san(entry.san)
    reply = None
    if entry.best_line_after is not None and entry.best_line_after.moves:
        reply = entry.best_line_after.moves[0]
    relevant = causal_squares(played, reply)
    kinds = {
        fact.kind for fact in entry.facts
        if fact.kind in DANGER_KINDS
        and is_danger_for(fact, entry.color)
        and fact_is_causal(fact, relevant)
    }
    if entry.classification.missed_mate:
        kinds.add("missed_mate")
    if entry.classification.walked_into_mate:
        kinds.add("walked_into_mate")
    return kinds


def pattern_counts(
    weak: list[tuple[int, ReviewEntry]],
) -> dict[str, tuple[int, tuple[int, ReviewEntry]]]:
    """kind -> (count, first example (game_index, entry)).

    A kind counts only when a fact of that kind is a cause of THAT weak
    move, judged by the same rules as the explanation pipeline
    (causal_squares/fact_is_causal) and actually a danger for the mover
    (is_danger_for: a mate_threat BY the mover is an opportunity, not a
    danger the mover allowed)."""
    counts: Counter[str] = Counter()
    examples: dict[str, tuple[int, ReviewEntry]] = {}
    for game_index, entry in weak:
        for kind in entry_causes(entry):
            counts[kind] += 1
            examples.setdefault(kind, (game_index, entry))
    return {kind: (count, examples[kind]) for kind, count in counts.items()}


def pattern_report(games: list[list[ReviewEntry]]) -> str:
    """The rendered report (deterministic: count desc, then kind name)."""
    weak = weak_moves(games)
    total = sum(len(entries) for entries in games)
    lines = [
        f"pattern report over {len(games)} game(s), {total} moves reviewed, "
        f"{len(weak)} weak move(s) (inaccuracy/mistake/blunder)"
    ]
    if not weak:
        lines.append("no weak moves: nothing to report")
        return "\n".join(lines)
    counted = pattern_counts(weak)
    # A4 pattern arc: the narrative opener only when the numbers can
    # honestly carry it -- at least 3 games AND at least 3 occurrences of
    # the top cause (min thresholds documented here); otherwise no arc
    # sentence, the neutral list below stands on its own.
    ordered = sorted(counted.items(), key=lambda item: (-item[1][0], item[0]))
    if len(games) >= ARC_MIN_GAMES and ordered and ordered[0][1][0] >= ARC_MIN_OCCURRENCES:
        arc_kind, (arc_count, (arc_game, arc_entry)) = ordered[0]
        lines.append(
            f"{arc_count} of your {len(weak)} weak moves share this cause: "
            f"{arc_kind} -- e.g. game {arc_game + 1}: {arc_entry.san} "
            f"({arc_entry.classification.label}), position {arc_entry.fen_before}"
        )
    lines.append(
        "recurring verified causes (a Fact kind found on the position after "
        "the weak move, or a mate flag):"
    )
    for kind, (count, (game_index, entry)) in sorted(
            counted.items(), key=lambda item: (-item[1][0], item[0])):
        lines.append(
            f"- {kind}: {count}x -- e.g. game {game_index + 1}: "
            f"{entry.san} ({entry.classification.label}), position "
            f"{entry.fen_before}"
        )
    lines.append(
        "every claim above is replayable: set up the FEN and check the fact "
        "on the board."
    )
    return "\n".join(lines)
