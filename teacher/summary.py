"""One-page overview across all games in a PGN.

Aggregates ONLY what the offline review already proved: counts per label,
accuracy per game (the Lichess formula), the weakest and best game, and
the top recurring verified causes with a replayable example.  No new
analysis happens here, so the output is deterministic and free.
"""
from __future__ import annotations

from collections import Counter

from .accuracy import game_accuracy
from .explain import ReviewEntry
from .openings import opening_for
from .patterns import pattern_counts, weak_moves

LABEL_ORDER = ("best", "good", "inaccuracy", "mistake", "blunder")


def summary_report(games: list[list[ReviewEntry]]) -> str:
    total_moves = sum(len(entries) for entries in games)
    lines = [f"summary over {len(games)} game(s), {total_moves} moves"]
    counts = Counter(e.classification.label for entries in games
                     for e in entries)
    lines.append("labels: " + ", ".join(
        f"{counts[label]} {label}"
        for label in LABEL_ORDER if counts.get(label)))
    if games:
        openings = []
        for index, entries in enumerate(games, start=1):
            info = opening_for([e.san for e in entries])
            openings.append(f"#{index} {info.name} ({info.eco})"
                            if info else f"#{index} not in table")
        lines.append("openings: " + ", ".join(openings))
    accuracies = [game_accuracy(entries) for entries in games]
    if accuracies:
        overall = sum(accuracies) / len(accuracies)
        lines.append(f"accuracy (Lichess formula): overall {overall:.1f}%")
        ranked = sorted(range(len(games)), key=lambda i: accuracies[i])
        worst, best = ranked[0], ranked[-1]
        weakest = f"weakest game: #{worst + 1} ({accuracies[worst]:.1f}%)"
        if len(games) > 1:
            weakest += (f"; best: #{best + 1} "
                        f"({accuracies[best]:.1f}%)")
        lines.append(weakest)
    weak = weak_moves(games)
    lines.append(f"weak moves: {len(weak)}")
    counted = pattern_counts(weak)
    top = sorted(counted.items(), key=lambda item: (-item[1][0], item[0]))[:3]
    if top:
        lines.append("top verified causes:")
        for kind, (count, (game_index, entry)) in top:
            lines.append(
                f"- {kind}: {count}x -- e.g. game {game_index + 1}: "
                f"{entry.san} ({entry.classification.label}), position "
                f"{entry.fen_before}")
    lines.append("every claim comes from the offline review; nothing left "
                 "the machine.")
    return "\n".join(lines)
