"""W4.2 convert/defend drills: the phase where points are actually
won and lost.

The review can score a position decisively (win% at/above
CONVERT_WIN_PCT) yet the game can still drift: the winning technique
failed (the result was a draw or a loss for that side), or the
draw-necessary defense held (win% at/below DEFEND_WIN_PCT and the
game still drew).  Drift is measured by the SAME win% engine as
everything else; the drill carries the crossing position's FEN so the
claim replays on the board.

Honesty: a game with no Result header makes no drift claim (skipped
and counted); a decisive eval that was converted fires nothing; a
lost position that was lost anyway is not a defense; the drill fires
at the FIRST crossing only; the user side comes from --player (header
match) or --color, and without them both sides are reported
symmetrically.
"""
from __future__ import annotations

from dataclasses import dataclass

import chess

from .config import CONVERT_WIN_PCT, DEFEND_WIN_PCT


@dataclass
class DriftDrill:
    """One decisive-eval crossing the game did not cash in (or saved).

    kind: "convert" (winning technique failed) or "defend" (draw held
    from a lost position)."""

    game_index: int
    kind: str            # "convert" | "defend"
    side: str            # "white" | "black": the side that drifted
    fen: str
    san: str
    move_number: int
    is_black: bool
    win_pct: float       # the user's standing at the crossing
    result: str          # for this side: "draw" | "loss" | "win"


def user_result(result: str | None, user_is_black: bool) -> str | None:
    """The game's Result header from the user's side, or None."""
    if result == "1/2-1/2":
        return "draw"
    if result == "1-0":
        return "loss" if user_is_black else "win"
    if result == "0-1":
        return "win" if user_is_black else "loss"
    return None  # "*" or missing


def drift_drills(games: list[list[object]], results: list[str | None],
                 user_is_black: list[bool]) -> list[DriftDrill]:
    """The drifted games across the corpus, in game order.

    The user's standing for one of their entries is the mover's win%
    (win_pct_before); a crossing counts only on the USER's own moves.
    """
    out: list[DriftDrill] = []
    for game_index, entries in enumerate(games):
        result = user_result(results[game_index], user_is_black[game_index])
        if result is None:
            continue  # no Result header: no drift claim possible
        user_color = (chess.BLACK if user_is_black[game_index]
                      else chess.WHITE)
        side = "black" if user_is_black[game_index] else "white"
        converted = defended = False
        for entry in entries:
            if entry.color != user_color:
                continue
            pct = entry.classification.win_pct_before
            if not converted and result != "win" \
                    and pct >= CONVERT_WIN_PCT:
                converted = True
                out.append(DriftDrill(
                    game_index, "convert", side, entry.fen_before,
                    entry.san, entry.move_number, entry.is_black, pct,
                    result))
            if not defended and result == "draw" \
                    and pct <= DEFEND_WIN_PCT:
                defended = True
                out.append(DriftDrill(
                    game_index, "defend", side, entry.fen_before,
                    entry.san, entry.move_number, entry.is_black, pct,
                    result))
            if converted and defended:
                break  # first crossing of each kind is the drill
    return out


def drift_report(drills: list[DriftDrill], game_count: int,
                 skipped: int) -> str:
    """The rendered report (deterministic: game order, then ply)."""
    lines = [f"convert/defend drills ({game_count} game(s) with "
             f"results; decisive = win% >= {CONVERT_WIN_PCT:.0f} / "
             f"<= {DEFEND_WIN_PCT:.0f}; drift measured by the same "
             "win% engine)"]
    if skipped:
        lines.append(f"({skipped} game(s) skipped: no Result header, "
                     "so no drift claim is possible)")
    if not drills:
        if not skipped and game_count == 0:
            lines.append("(no games to analyze)")
        else:
            lines.append("(no drifted games in this corpus)")
        return "\n".join(lines)
    for drill in drills:
        who = f"{drill.move_number}..." if drill.is_black \
            else f"{drill.move_number}."
        ending = "the game ended in a draw" if drill.result == "draw" \
            else "the game was lost"
        role = ("the position was winning"
                if drill.kind == "convert"
                else "the position was lost")
        tail = ("replay the technique from:"
                if drill.kind == "convert" else "replay the defense from:")
        lines.append(
            f"- game {drill.game_index + 1}, {drill.kind} as "
            f"{drill.side}: win% {drill.win_pct:.1f} at {who}{drill.san} "
            f"({role}) -- {ending}; {tail} {drill.fen}")
    return "\n".join(lines)
