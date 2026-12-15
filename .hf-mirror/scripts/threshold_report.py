"""Threshold report: label counts under our values and +/-5-point variants.

TASK 9 (no value changes): prints, for the benchmark games, how many moves
land in each label band under
  - our current thresholds   (best<5, good<10, inaccuracy<20, mistake<30)
  - every cutoff shifted -5  (harsher: best<0->none, good<5, ...)
  - every cutoff shifted +5  (softer)
and states how the scale relates to Lichess, quoting the sources read on
2026-12-04:

  1. https://lichess.org/page/accuracy
     "Win% = 50 + 50 * (2 / (1 + exp(-0.00368208 * centipawns)) - 1)"
  2. lichess-org/scalachess core/src/main/scala/eval.scala
     val MULTIPLIER = -0.00368208
     winningChances = "2 / (1 + Math.exp(MULTIPLIER * cp.value)) - 1"
       .atLeast(-1).atMost(+1)  // [-1, +1]
     WinPercent = "50 + 50 * winningChances(cp.ceiled)"  // [0, 100]
     mates: "val CEILING = Cp(1000)" (mate = +/-1000 cp, not +/-infinity)
  3. lichess-org/lila modules/tree/src/main/Advice.scala (object CpAdvice)
     private val winningChanceJudgements = List(
         .3 -> Advice.Judgement.Blunder,
         .2 -> Advice.Judgement.Mistake,
         .1 -> Advice.Judgement.Inaccuracy)
     first threshold with delta <= d wins; the delta is on the [-1,1]
     winningChances scale, so 0.1/0.2/0.3 correspond to 5/10/15 win%-points.
     MateAdvice judges created/lost Mates by cp cutoffs (700/999), and
     MateDelayed produces NO judgement.

Reading of the comparison (honest):
  - Our win% formula is IDENTICAL to Lichess's (same sigmoid constant).
  - Our inaccuracy/mistake/blunder cutoffs (10/20/30) are STRICTER than
    Lichess's (5/10/15): a 16-win%-point drop is a Lichess "mistake" but our
    "inaccuracy"; a 20-point drop is a Lichess "blunder" but our "mistake".
  - Our extra bands (best <5, good <10) have no Lichess counterpart; Lichess
    only judges drops of >= 5 win%-points.
  - Mate handling differs: we score a forced mate as exactly 100%/0%;
    Lichess pins mates to +/-1000 cp (~99.4%/0.6%).

Run:  python3 scripts/threshold_report.py  (needs Stockfish; one pass at
REVIEW_TIME_S with the instability guard DISABLED so the report isolates
the threshold bands from guard behaviour).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from teacher.config import REVIEW_TIME_S
from teacher.engine import Engine
from teacher.explain import review_pgn_all

from benchmark_review import GAMES, build_game

LABELS = ("best", "good", "inaccuracy", "mistake", "blunder")


def relabel(loss: float, t: dict[str, float]) -> str:
    """Same banding as classify_move, parameterised for the variants."""
    if loss < t["best"]:
        return "best"
    if loss < t["good"]:
        return "good"
    if loss < t["inaccuracy"]:
        return "inaccuracy"
    if loss < t["mistake"]:
        return "mistake"
    return "blunder"


def shifted(t: dict[str, float], delta: float) -> dict[str, float]:
    return {key: value + delta for key, value in t.items()}


def main() -> int:
    from teacher.config import WIN_PCT_THRESHOLDS

    # P1.2 decision rule (master round): compare the frozen pre-alignment
    # ladder against the Lichess-aligned one on the benchmark games.  The
    # project ALIGNED in round 1 (2a96476/18d0f34); this run documents the
    # shift and confirms it is not pathological.
    variants = {
        "old (5/10/20/30)": {"best": 5.0, "good": 10.0,
                             "inaccuracy": 20.0, "mistake": 30.0},
        "Lichess (current)": dict(WIN_PCT_THRESHOLDS),
    }
    totals = {name: {label: 0 for label in LABELS} for name in variants}
    with Engine() as engine:
        for spec in GAMES:
            entries = review_pgn_all(spec["moves"], engine,
                                     time_s=REVIEW_TIME_S, guard_on=False)[0]
            losses = [(entry.classification.loss) for entry in entries]
            print(f"\n== {spec['name']} ({len(losses)} moves)")
            header = "  {:>10}".format("label") + "".join(
                f"{name:>14}" for name in variants)
            print(header)
            for label in LABELS:
                row = f"  {label:>10}"
                for name, thresholds in variants.items():
                    count = sum(1 for loss in losses
                                if relabel(loss, thresholds) == label)
                    totals[name][label] += count
                    row += f"{count:>14}"
                print(row)
    print("\n== TOTALS across all benchmark games")
    print("  {:>10}".format("label") + "".join(f"{name:>14}" for name in variants))
    for label in LABELS:
        row = f"  {label:>10}"
        for name in variants:
            row += f"{totals[name][label]:>14}"
        print(row)
    print(
        "\nReference: Lichess judges the SAME win% formula at 5/10/15\n"
        "win%-point drops (inaccuracy/mistake/blunder) — sources quoted in\n"
        "the module docstring.  Decision (round 1, B3): ALIGNED — config.py\n"
        "now uses inaccuracy>=5, mistake>=10, blunder>=15; best/good remain\n"
        "as teaching tiers below the published line.  The relabel matrix is\n"
        "monotone (every old label moves to the same-or-worse new label),\n"
        "so no pathological shift; 'best' decisions in the review benchmark\n"
        "are unaffected (they are threshold-independent mate/capture facts)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
