"""Confidence system: the 80% floor for every teaching claim.

Maintainer directive (2026-12-09): every claim the coach makes must
carry >= 80% confidence, and anything measured below the floor needs an
immediate fix until it clears.  Confidence here is MEASURED, not
asserted: the per-kind rates are pooled oracle-audit agreement tables
(scripts/oracle_audit.py checks sampled facts against Stockfish at
depth 12), and a fact's score is the WEAKEST of its components — a
claim is at most as confident as its weakest link.

Fail-closed rules:
- an UNMEASURED kind is never treated as measured (it cannot make a
  drill eligible, and it is printed as "unmeasured", never invented);
- a drill is eligible only when at least one of its MEASURED causes
  clears the floor (an entry with no verifiable causes stays fail-open,
  the same policy drill.py documents: no cause claim is made at all);
- below-floor causes are escalated in the drill queue text — visible,
  never silently dropped.
"""
from __future__ import annotations

from .patterns import entry_causes

THRESHOLD = 80

# Measured oracle-audit agreement per fact kind.  Source: the FINAL
# recalibration audit of 2026-12-14 (local SF19, --sample 200 post-
# shuffle, --games 8 seeded pool, oracle depth 10; audit_final.json;
# table pasted in PROGRESS.md) — the first completed audit on the
# fixed factory with BOTH consequence gates in the pipeline (S49.2
# hanging, W1.6 fork).  History: the Dec-9 audits measured fork 14/20
# = 70.0% — BELOW the floor — which forced W1.5 (the detector's rigid
# swing expectation vs the deep oracle when the recapture refutes the
# fork); the fix lifted fork to 7/8 = 87.5% (S49b), and the W1.6 gate
# held it at 15/17 = 88.2% on this run.  Hanging's 40.9% (S49b raw)
# measured the UNGATED pipeline — the consequence gate lifted it to
# 135/153 = 88.2%.  Rates refresh ONLY from audit runs
# (docs/CONFIDENCE.md); a kind absent from this dict is UNMEASURED and
# never claimed as measured.
KIND_AGREEMENT: dict[str, tuple[int, int]] = {
    # all pairs from the final recalibration (2026-12-14, sample 200,
    # oracle depth 10) — the audit the S50 constants refresh was
    # waiting for; three earlier attempts died in collection
    "fork": (15, 17),       # 88.2% (S49b: 7/8; W1.6 held the floor)
    "hanging": (135, 153),  # 88.2% — the consequence gate lifted the
                            # S49b raw 40.9%: the over-claiming poisoned
                            # captures no longer ship
    "mate_in_1": (4, 4),    # +6 reported: unparsable mate scores on a
                            # mated board (excluded, not disagreements)
    "mate_threat": (2, 2),
    "trapped": (6, 7),      # 85.7% — the W1.8 consequence gate dropped
                            # the poisoned-capture family and the
                            # promo fix cleaned the instrument (the
                            # S52 run: 1/4 = 25.0%, +8 no-verdict and
                            # +6 probe errors excluded); the
                            # trapped-only re-audit (2026-12-14,
                            # --kinds trapped, sample 7) cleared the
                            # floor; the one disagreement is
                            # same-depth residue (198 cp vs 150)
}

# Every fact kind the detectors can emit (the audit samples these);
# kinds absent from KIND_AGREEMENT are unmeasured.
KNOWN_KINDS: tuple[str, ...] = ("fork", "hanging", "mate_in_1",
                                "mate_threat", "trapped")

# Magnitude band from the published classification buckets: a bigger
# loss is a more confident claim.  Labels outside the weak set (and any
# unexpected label) score 60 -- below the floor, conservative by
# default.  mate flags are not banded: "this move allows mate" is
# binary and replayable, scored 100.
LABEL_SCORE: dict[str, int] = {"blunder": 100, "mistake": 90,
                               "inaccuracy": 80}

# The immediate-fix playbook, keyed by kind.  EMPTY since 2026-12-10:
# the fork entry (the first REAL below-threshold finding, 70.0% pooled
# on the Dec-9 audits) was fixed by W1.5 and re-audited to 87.5%.
# The playbook is filled from audit evidence when a measured kind dips
# below the floor again.
NEEDS_FIX_PLAYBOOK: dict[str, str] = {}


def kind_rate(kind: str) -> float | None:
    """Measured agreement rate in percent, or None when unmeasured."""
    measured = KIND_AGREEMENT.get(kind)
    if measured is None:
        return None
    agreed, total = measured
    return 100.0 * agreed / total if total else None


def floor_report(audit_path: str | None = None) -> list[tuple[
        str, int, int, float | None]]:
    """One row per KNOWN kind: (kind, agreed, total, rate|None).

    With audit_path (an oracle-audit --write-json file) the measured
    rows come from the fresh audit; kinds absent from it stay
    unmeasured.  Without it, the pooled KIND_AGREEMENT constants are
    the source of truth."""
    measured: dict[str, tuple[int, int]] = {}
    if audit_path:
        import json
        with open(audit_path, encoding="utf-8") as fh:
            payload = json.load(fh)
        for kind, s in payload.get("per_kind", {}).items():
            total = s.get("agreed", 0) + s.get("disagreed", 0)
            measured[kind] = (s.get("agreed", 0), total)
    else:
        measured = dict(KIND_AGREEMENT)
    rows: list[tuple[str, int, int, float | None]] = []
    for kind in KNOWN_KINDS:
        agreed, total = measured.get(kind, (0, 0))
        rate = 100.0 * agreed / total if total else None
        rows.append((kind, agreed, total, rate))
    return rows


def below_floor(rows: list[tuple[str, int, int, float | None]]) -> list[str]:
    """Measured kinds under THRESHOLD, in row order."""
    return [kind for kind, _a, total, rate in rows
            if total and rate is not None and rate < THRESHOLD]


def unmeasured_kinds(rows: list[tuple[str, int, int, float | None]]) -> list[str]:
    """Known kinds with no sampled facts (never claimed as measured)."""
    return [kind for kind, _a, total, _rate in rows if not total]


def floor_check(causes: frozenset[str] | set[str]) -> tuple[bool,
                                                            frozenset[str]]:
    """(eligible, below-floor causes) for one drill's cause set.

    Eligible iff at least one MEASURED cause clears the floor; a drill
    with no verifiable causes is eligible (fail-open: no cause claim is
    made, the drill teaches "find the better move")."""
    if not causes:
        return True, frozenset()
    rates = [(kind, kind_rate(kind)) for kind in causes]
    below = frozenset(kind for kind, rate in rates
                      if rate is not None and rate < THRESHOLD)
    eligible = any(rate is not None and rate >= THRESHOLD
                   for _, rate in rates)
    return eligible, below


def fact_confidence(entry) -> tuple[int, dict[str, int | None]] | None:
    """(score, components) for one weak-move claim, or None when the
    entry carries no teaching claim (best/good without mate flags).

    score = min of the present integer components; components that do
    not apply (unmeasured kind, no magnitude band) are carried as None
    so the breakdown shows exactly what was and was not measured."""
    classification = entry.classification
    label = classification.label
    flags = bool(getattr(classification, "missed_mate", False)
                 or getattr(classification, "walked_into_mate", False))
    # W8: the whole quiet family carries no fact-confidence claim
    # (book/forced pass no judgement at all; best/excellent/good and
    # the credit badges brilliant/great have no "what went wrong")
    if label in ("best", "excellent", "good", "book", "forced",
                 "brilliant", "great") and not flags:
        return None
    try:
        causes = frozenset(entry_causes(entry))
        replayable = 100
    except (AttributeError, ValueError):
        # an entry whose move cannot be replayed proves nothing: score
        # 0 (drill.py documents the same replay guard fail-open for
        # labels; here the claim itself must fail CLOSED)
        return 0, {"replayable": 0}
    components: dict[str, int | None] = {"replayable": replayable}
    for kind in sorted(causes):
        rate = kind_rate(kind)
        components[f"kind:{kind}"] = (None if rate is None
                                      else int(round(rate)))
    if flags:
        components["mate_flag"] = 100
    else:
        components["magnitude"] = LABEL_SCORE.get(label, 60)
    present = [v for v in components.values() if isinstance(v, int)]
    return min(present), components
