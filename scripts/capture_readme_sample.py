"""Re-capture the README sample-output block from a real run.

Runs the shipped sample game through the real review pipeline at the
product's default settings and prints the block in the README's format
(one rendered entry per move).  Paste the output into README.md's
'Real output of that exact game' section.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from teacher.config import REVIEW_TIME_S  # noqa: E402
from teacher.engine import Engine  # noqa: E402
from teacher.explain import review_pgn_all  # noqa: E402

SAMPLE = ROOT / "examples" / "sample.pgn"


def main() -> None:
    pgn_text = SAMPLE.read_text(encoding="utf-8")
    with Engine() as engine:
        print(f"# engine identity: {engine.identity()}, time {REVIEW_TIME_S}s")
        entries = review_pgn_all(pgn_text, engine, time_s=REVIEW_TIME_S)[0]
    print("\n\n".join(entry.render() for entry in entries))


if __name__ == "__main__":
    main()
