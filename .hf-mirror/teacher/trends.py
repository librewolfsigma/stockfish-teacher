"""Batch-over-batch trends: are you improving?

Compares two independently reviewed batches (e.g. last month's games vs
this month's) using only numbers the review already proved: overall
accuracy, weak-move and blunder rates, and the delta on recurring
verified causes.  Deterministic; no new analysis.
"""
from __future__ import annotations

from .accuracy import game_accuracy
from .explain import ReviewEntry
from .openings import opening_for
from .patterns import pattern_counts, weak_moves


def _accuracy_by_opening(games: list[list[ReviewEntry]]) -> dict[str, float]:
    """Mean Lichess-formula accuracy per detected opening."""
    buckets: dict[str, list[float]] = {}
    for entries in games:
        info = opening_for([e.san for e in entries])
        if info is None:
            continue
        buckets.setdefault(f"{info.name} ({info.eco})", []).append(
            game_accuracy(entries))
    return {name: sum(accs) / len(accs)
            for name, accs in buckets.items()}


def _batch_stats(games: list[list[ReviewEntry]]) -> dict:
    total = sum(len(entries) for entries in games)
    weak = weak_moves(games)
    blunders = sum(1 for _, entry in weak
                   if entry.classification.label == "blunder")
    accuracies = [game_accuracy(entries) for entries in games]
    return {
        "games": len(games),
        "moves": total,
        "accuracy": (sum(accuracies) / len(accuracies)) if accuracies else 0.0,
        "weak_rate": 100.0 * len(weak) / total if total else 0.0,
        "blunder_rate": 100.0 * blunders / total if total else 0.0,
        "weak": len(weak),
    }


def _arrow(delta: float, lower_is_better: bool = True) -> str:
    if abs(delta) < 0.05:
        return "="
    improved = (delta < 0) if lower_is_better else (delta > 0)
    return "better" if improved else "WORSE"


def trends_report(old: list[list[ReviewEntry]],
                  new: list[list[ReviewEntry]],
                  old_label: str = "old batch",
                  new_label: str = "new batch") -> str:
    a, b = _batch_stats(old), _batch_stats(new)
    acc_delta = b["accuracy"] - a["accuracy"]
    lines = [
        f"trends: {old_label} ({a['games']} game(s), {a['moves']} moves) "
        f"vs {new_label} ({b['games']} game(s), {b['moves']} moves)",
        f"- accuracy: {a['accuracy']:.1f}% -> {b['accuracy']:.1f}% "
        f"({acc_delta:+.1f}) {_arrow(acc_delta, lower_is_better=False)}",
        f"- weak moves per 100: {a['weak_rate']:.1f} -> "
        f"{b['weak_rate']:.1f} {_arrow(b['weak_rate'] - a['weak_rate'])}",
        f"- blunders per 100: {a['blunder_rate']:.1f} -> "
        f"{b['blunder_rate']:.1f} "
        f"{_arrow(b['blunder_rate'] - a['blunder_rate'])}",
    ]
    old_counts = {kind: count for kind, (count, _) in
                  pattern_counts(weak_moves(old)).items()}
    new_counts = {kind: count for kind, (count, _) in
                  pattern_counts(weak_moves(new)).items()}
    kinds = sorted(set(old_counts) | set(new_counts),
                   key=lambda k: -(new_counts.get(k, 0) - old_counts.get(k, 0)))
    if kinds:
        lines.append("recurring verified causes (count in old -> new):")
        for kind in kinds[:6]:
            was, now = old_counts.get(kind, 0), new_counts.get(kind, 0)
            lines.append(f"- {kind}: {was} -> {now}")
    openings_old = _accuracy_by_opening(old)
    openings_new = _accuracy_by_opening(new)
    shared = sorted(set(openings_old) & set(openings_new))
    if shared:
        lines.append("per-opening accuracy (old -> new, shared openings):")
        for name in shared:
            was, now = openings_old[name], openings_new[name]
            lines.append(f"- {name}: {was:.1f}% -> {now:.1f}% "
                         f"{_arrow(now - was, lower_is_better=False)}")
    only_new = sorted(set(openings_new) - set(openings_old))
    if only_new:
        lines.append("new in this batch: " + ", ".join(
            f"{name} {openings_new[name]:.1f}%" for name in only_new))
    lines.append("every number comes from the offline review of both "
                 "batches; nothing left the machine.")
    return "\n".join(lines)
