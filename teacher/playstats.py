"""All-time play results: record every finished game, print the record.

The stats file is a small JSON document ({"games": [...]}) keyed by
nothing — append-only, so the all-time record is recomputed from the
raw results and never drifts.
"""
from __future__ import annotations

import json
import os

import chess

DEFAULT_STATS_PATH = "play_stats.json"


def load_stats(path: str) -> dict:
    """The stats file, or an empty book when it is missing, corrupt or
    wrong-shaped: stats must never break a play session (so "[]", "null"
    and truncated JSON all load as {"games": []} instead of raising)."""
    if not os.path.exists(path):
        return {"games": []}
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {"games": []}
    if not isinstance(data, dict) or not isinstance(data.get("games"), list):
        return {"games": []}
    return data


def save_stats(stats: dict, path: str) -> None:
    """Write the stats atomically: a temp file is fully written first and
    then os.replace()d into place, so a crash mid-write never destroys
    the previous stats."""
    tmp_path = path + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as handle:
            json.dump(stats, handle, indent=1, sort_keys=True)
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise


def record_result(stats: dict, result: str, player_color: chess.Color,
                  opponent: str, elo: int) -> dict:
    """Append one finished game; `result` is the PGN Result header."""
    if result not in ("1-0", "0-1", "1/2-1/2"):
        raise ValueError(f"unknown result: {result!r}")
    if result == "1/2-1/2":
        outcome = "draw"
    elif (result == "1-0") == (player_color == chess.WHITE):
        outcome = "win"
    else:
        outcome = "loss"
    stats = {**stats, "games": [*stats.get("games", []), {
        "outcome": outcome,
        "opponent": opponent,
        "elo": elo,
        "color": "w" if player_color == chess.WHITE else "b",
    }]}
    return stats


def stats_text(stats: dict) -> str:
    """One line per opponent bucket, plus the overall record."""
    buckets: dict[str, dict[str, int]] = {}
    for game in stats.get("games", []):
        key = f"{game['opponent']} (as {game['color']})"
        slot = buckets.setdefault(key, {"win": 0, "loss": 0, "draw": 0})
        slot[game["outcome"]] += 1
    lines = [f"all-time play record: {len(stats.get('games', []))} game(s)"]
    for key, counts in sorted(buckets.items()):
        total = sum(counts.values())
        points = 100.0 * (counts["win"] + 0.5 * counts["draw"]) / total
        lines.append(f"- {key}: {counts['win']} win, {counts['loss']} loss, "
                     f"{counts['draw']} draw ({points:.1f}% points)")
    if not buckets:
        lines.append("- no games recorded yet")
    return "\n".join(lines)
