"""S4.2: stable, versioned JSON output for `review` and `summary`.

SCHEMA_VERSION = 1.  Bump on ANY breaking change and update
docs/JSON_SCHEMA.md in the same commit; additive fields are allowed
within a version (consumers must ignore unknown keys).  The structure is
derived from ReviewEntry/summary data classes — golden-file tests
(tests/test_json_output.py) pin it.
"""
from __future__ import annotations

import json

import chess
from chess import BLACK, WHITE

from .confidence import THRESHOLD, fact_confidence
from .explain import ReviewEntry
from .summary import game_accuracy, summary_report

SCHEMA_VERSION = 1


def _color_name(color: chess.Color) -> str:
    return "white" if color == WHITE else "black"


def confidence_json(entry: ReviewEntry) -> dict[str, object] | None:
    """The measured confidence breakdown for one weak-move claim (W1.6),
    or None when the entry carries no teaching claim (best/good without
    mate flags).  An unmeasured component serializes as null — it is
    never claimed as measured."""
    result = fact_confidence(entry)
    if result is None:
        return None
    score, components = result
    return {
        "score": score,
        "floor": THRESHOLD,
        "components": components,
    }


def entry_json(entry: ReviewEntry) -> dict[str, object]:
    classification = entry.classification
    return {
        "move_number": entry.move_number,
        "san": entry.san,
        "mover": _color_name(entry.color),
        "fen_before": entry.fen_before,
        "fen_after": entry.fen_after,
        "label": classification.label,
        "win_pct_before": round(classification.win_pct_before, 1),
        "win_pct_after": round(classification.win_pct_after, 1),
        "loss": round(classification.loss, 1),
        "missed_mate": classification.missed_mate,
        "walked_into_mate": classification.walked_into_mate,
        "confidence": confidence_json(entry),
        "escalated": entry.escalated,
        "what_happened": list(entry.what_happened),
        "why_it_matters": entry.why_it_matters,
        "better": entry.better,
        "facts": [
            {
                "kind": fact.kind,
                "side": _color_name(fact.side),
                "squares": [chess.square_name(s) for s in fact.squares],
                "data": fact.data,
            }
            for fact in entry.facts
        ],
    }


def review_json(games: list[list[ReviewEntry]]) -> dict[str, object]:
    return {
        "schema_version": SCHEMA_VERSION,
        "command": "review",
        "games": [
            {
                "index": index,
                "accuracy": round(game_accuracy(entries), 1),
                "moves": [entry_json(e) for e in entries],
            }
            for index, entries in enumerate(games, start=1)
        ],
    }


def summary_json(games: list[list[ReviewEntry]]) -> dict[str, object]:
    counts: dict[str, int] = {}
    for entries in games:
        for entry in entries:
            label = entry.classification.label
            counts[label] = counts.get(label, 0) + 1
    accuracies = [game_accuracy(entries) for entries in games]
    return {
        "schema_version": SCHEMA_VERSION,
        "command": "summary",
        "games": len(games),
        "moves": sum(len(entries) for entries in games),
        "labels": counts,
        "accuracy_per_game": [round(a, 1) for a in accuracies],
        "accuracy_overall": (round(sum(accuracies) / len(accuracies), 1)
                             if accuracies else None),
        "text": summary_report(games),
    }


def dumps(payload: dict[str, object]) -> str:
    return json.dumps(payload, indent=1, sort_keys=True)
