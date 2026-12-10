"""Turn reviewed games into a concrete training plan.

The sequenced answer to Froggy's "15-minute daily plan": the plan is
built ONLY from data the review already proved -- the overall accuracy,
the top recurring verified patterns, and the queue of your own blunder
positions to drill.  Every suggestion names the exact command to run,
so the loop is: import -> review -> plan -> do it tomorrow.
"""
from __future__ import annotations

from dataclasses import dataclass

from .accuracy import game_accuracy
from .drill import build_drills, due_fens
from .explain import ReviewEntry
from .patterns import pattern_counts, weak_moves

WEAK_LABELS = ("inaccuracy", "mistake", "blunder")


@dataclass
class PlanItem:
    """One block of the training session."""

    minutes: int
    activity: str
    detail: str


def top_patterns(games: list[list[ReviewEntry]], count: int = 3):
    """The (kind, count, example) triples with the highest verified counts."""
    counted = pattern_counts(weak_moves(games))
    ordered = sorted(counted.items(), key=lambda item: (-item[1][0], item[0]))
    return [(kind, c, example) for kind, (c, example) in ordered[:count]]


def build_plan(games: list[list[ReviewEntry]],
               stats: dict | None = None) -> list[PlanItem]:
    """Deterministic 15-minute plan: memory -> patterns -> drills -> play.

    With a drill stats file (W2.2), the day LEADS with the due drills --
    they take the drill block (new positions stay in the drill-queue),
    so the total stays 15 minutes.  Due counts are facts from the stats
    file, never invented."""
    items: list[PlanItem] = []
    due = due_fens(stats) if stats else []
    entries = [e for game in games for e in game]
    weak = [e for e in entries if e.classification.label in WEAK_LABELS]
    if not entries:
        return [PlanItem(15, "import and review a game first",
                         "run: teacher import lichess <user> then "
                         "teacher review imported_games.pgn")]
    accuracy = sum(game_accuracy(game) for game in games) / len(games)
    items.append(PlanItem(
        2, "baseline check",
        f"your verified accuracy is {accuracy:.1f}% over {len(entries)} "
        f"moves ({len(weak)} weak moves). Rerun after training to see the "
        "trend (teacher accuracy imported_games.pgn)."))
    patterns = top_patterns(games)
    if patterns:
        detail_lines = []
        for kind, occurrences, (game_index, entry) in patterns:
            detail_lines.append(
                f"- {kind} ({occurrences}x): replay the example -- game "
                f"{game_index + 1}, {entry.san} ({entry.classification.label}), "
                f"position {entry.fen_before}")
        items.append(PlanItem(
            5, "study your top recurring causes",
            "for each pattern, set up the FEN, find what the fact sees, then "
            "find the move that removes it:\n" + "\n".join(detail_lines)))
    drills = [] if due else [d for game in games
                             for d in build_drills(game)]
    if drills:
        items.append(PlanItem(
            5, f"drill your own mistakes ({len(drills)} queued)",
            "run: teacher drill imported_games.pgn --labels "
            "blunder,mistake -- until you solve every position "
            "without the hint."))
    # W2.2: the day LEADS with the memory schedule -- the due item goes
    # first (before the baseline), ahead of new causes
    if due:
        items.insert(0, PlanItem(
            5, f"review your due drills ({len(due)} due)",
            "your memory schedule says these positions are right before "
            "forgetting -- solve them before new material.\n"
            "run: teacher due (then teacher drill imported_games.pgn); "
            "new positions stay in the queue: teacher drill-queue"))
    # the focused game gets whatever the other blocks left: never zero
    items.append(PlanItem(
        max(3, 15 - sum(i.minutes for i in items)),
        "play one focused game",
        "run: teacher play --opponent maia --elo 1500 (or plain Stockfish) "
        "-- one game, applying today's top pattern only."))
    return items


def plan_text(games: list[list[ReviewEntry]],
              stats: dict | None = None) -> str:
    items = build_plan(games, stats)
    lines = []
    # A5 cold open: the day's single teaching idea, derived from the top
    # verified pattern, stated BEFORE the item list.  With no patterns
    # (or no games) there is no idea to teach: no opener, the plan starts
    # at the baseline/import guidance honestly.
    if games:
        top = top_patterns(games, count=1)
        if top:
            kind, occurrences, (game_index, entry) = top[0]
            lines.append(
                f"Today's single teaching idea: work on {kind} -- the most "
                f"common verified cause in your games ({occurrences}x). "
                f"Replay the example first: game {game_index + 1}, "
                f"{entry.san}, position {entry.fen_before}")
            lines.append("")
    lines.append(f"training plan ({sum(i.minutes for i in items)} minutes, "
                 "built only from verified review data):")
    for i, item in enumerate(items, start=1):
        lines.append(f"{i}. [{item.minutes} min] {item.activity}")
        for line in item.detail.splitlines():
            lines.append(f"   {line}")
    return "\n".join(lines)
