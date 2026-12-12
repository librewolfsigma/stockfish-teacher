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

# Measured oracle-audit agreement per fact kind.  Source: the FULL-POOL
# audit of 2026-12-10 (local SF19, --sample 400 = the entire fact pool,
# oracle depth 10; table pasted in PROGRESS.md S21) — the first audit
# after the W1.5 fork fix.  History: the pooled Dec-9 2026 audits (both
# scheduled runs, 200 facts each) measured fork 14/20 = 70.0% — BELOW
# the floor — which forced W1.5 (the detector's rigid swing expectation
# vs the deep oracle when the recapture refutes the fork); the fix
# lifted fork to 7/8 = 87.5% on this run.  Rates refresh ONLY from
# audit runs (docs/CONFIDENCE.md); a kind absent from this dict is
# UNMEASURED and never claimed as measured.
KIND_AGREEMENT: dict[str, tuple[int, int]] = {
    # all pairs from the S49b recalibration (2026-12-12, sample 400,
    # oracle depth 10) — the first audit on the CORRECTED capture-
    # safety check.  The pre-S49 numbers measured the INVERTED check
    # and are artifacts (S49/S49b)
    "fork": (7, 8),         # 87.5% (pre-fix Dec-9: 14/20 = 70.0%)
    "hanging": (72, 176),   # 40.9% — the honest raw rate; the detector
                            # over-claims poisoned captures (the
                            # consequence gate drops the worst at
                            # review time) — detector fix = next item
    "mate_in_1": (1, 1),
    "mate_threat": (3, 3),  # measured for the first time 2026-12-10
    "trapped": (1, 3),      # 33.3% (+5 probe errors, excluded)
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
    if label in ("best", "good") and not flags:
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
