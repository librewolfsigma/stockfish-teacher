#!/usr/bin/env python3
"""Reproduce the 4 unverifiable facts from the S35 verify_claims run
(seeded-23: gxf8=B+ / Rhxg8 trade_quality, h8=Q pin_change; seeded-26:
bxa1=B trade_quality).  Reviews the same seeded games with the same
pipeline, then for each failing fact prints BOTH sides' view: the
detector's stored squares/data and the verifier's re-derivation inputs.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import chess  # noqa: E402

from teacher.engine import Engine  # noqa: E402
from teacher.explain import review_pgn_all  # noqa: E402
import verify_claims as vc  # noqa: E402

TARGETS = {
    (35, "gxf8=B+"): "trade_quality",
    (37, "Rhxg8"): "trade_quality",
    (40, "h8=Q"): "pin_change",
    (42, "bxa1=B"): "trade_quality",
}


def main() -> int:
    games = vc._seeded_games(30)
    pgn_text = "\n\n".join(games)
    with Engine() as engine:
        reviews = review_pgn_all(pgn_text, engine, time_s=0.4)
    for gi, entries in enumerate(reviews):
        if f"seeded-{gi}" not in pgn_text:
            continue
        for entry in entries:
            for fact in entry.facts:
                if fact.kind not in ("trade_quality", "pin_change"):
                    continue
                if entry.move_number not in (35, 37, 40, 42):
                    continue
                san = entry.san
                key_match = any(san.startswith(t.split("=")[0][:2])
                                and entry.move_number == num
                                for (num, t) in TARGETS)
                if not key_match:
                    continue
                pre = chess.Board(entry.fen_before)
                after = chess.Board(entry.fen_after)
                print(f"== seeded-{gi} move {entry.move_number} {san} "
                      f"kind={fact.kind}")
                print("   fen_before:", entry.fen_before)
                print("   squares:", [chess.square_name(s)
                                      for s in fact.squares])
                print("   data:", {k: fact.data[k] for k in
                                   sorted(fact.data)
                                   if k in ("attacker", "victim",
                                            "equal", "mover_pair_lost",
                                            "opp_pair_lost",
                                            "removed", "added",
                                            "new_pin")})
                # the pre-move piece on the from-square and the legal
                # promotions between the two squares
                piece = pre.piece_at(fact.squares[0])
                print("   pre-move piece at from:", piece)
                legal = [m.uci() for m in pre.legal_moves
                         if m.from_square == fact.squares[0]
                         and m.to_square == fact.squares[1]]
                print("   legal moves from->to:", legal)
                # the verifier's re-derivation, verbatim
                verdict = vc.verify(fact, after, pre)
                print("   verifier verdict:", verdict)
    return 0


if __name__ == "__main__":
    sys.exit(main())
