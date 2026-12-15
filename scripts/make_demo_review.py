#!/usr/bin/env python3
"""Produce the demo review JSON for the static Space page.

The sample is REAL output of the v0.8.0 pipeline with the audited
sf_19 engine (the same server path a user would hit).  PGN: the
Scholar's-mate miniature — short, decisive, and the blunder on move
3...Nf6 exercises exactly what the product explains.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

OUT = Path("/tmp/demo_review.json")
PGN = "1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# *"


def main() -> int:
    from teacher.server import app
    with TestClient(app) as client:
        r = client.post("/v1/review", json={
            "pgn": PGN, "time_s": 0.4, "adaptive": False, "guard": True})
    if r.status_code != 200:
        print(f"review failed: {r.status_code} {r.text[:300]}")
        return 1
    payload = r.json()
    OUT.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    game = payload["games"][0]
    print(f"plies reviewed: {len(game['moves'])}")
    for mv in game["moves"]:
        cls = mv.get("classification") or {}
        facts = ",".join(f["kind"] for f in mv.get("facts") or [])
        print(f"{mv['move_number']}{'' if mv['color'] == 'white' else '...'}"
              f"{mv['san']:<8} label={cls.get('label'):<10} "
              f"loss={cls.get('loss')} facts=[{facts}]")
    print(f"written: {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
