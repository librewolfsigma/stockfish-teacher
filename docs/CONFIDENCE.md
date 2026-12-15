# The confidence system — the 80% floor

Directive (maintainer, 2026-12-09): everything the coach chooses must be
**highest confidence**, with a hard floor of **80%** — anything measured
below the floor needs an immediate fix until it clears.  This document
defines what "confidence" measurably means in this repo, where it is
enforced, and what happens when the floor is not met.

## What confidence is (and is not)

Confidence here is **measured claim quality**, not a vibe and not engine
depth: it is the oracle-audit agreement rate — how often the fact a
detector emitted was confirmed by an independent, deeper Stockfish pass
(`scripts/oracle_audit.py`, depth 12, fresh process per fact).  A
claim's score is the **weakest of its components** (a chain is at most
as strong as its weakest link):

| component | source | score |
|---|---|---|
| `kind:<kind>` | pooled oracle-audit agreement for that fact kind | the measured rate |
| `magnitude` | the published classification buckets (blunder 100 / mistake 90 / inaccuracy 80; anything unexpected 60) | band score |
| `mate_flag` | missed/walked-into mate: binary, replayable proof | 100 |
| `replayable` | the move replays on its own board (drill.py's guard, but fail-CLOSED here) | 100, or 0 |

Components that do not apply are carried as `None` in the breakdown, so
a score never silently hides what was not measured.

## Measured rates (pooled, 2026-12-09)

History — the pooled scheduled audits of 2026-12-09 (200 sampled facts
each — dispatched run 48335804189 and automatic cron run 48360685414)
found the FIRST below-floor kind:

| kind | agreed/total | rate | status (2026-12-09) |
|---|---|---|---|
| **fork** | **14/20** | **70.0%** | **NEEDS FIX — below the floor** |
| hanging | 140/162 | 86.4% | ok |
| mate_in_1 | 2/2 | 100% | ok |
| trapped | 10/10 | 100% | ok |
| mate_threat | 0 sampled | — | unmeasured |

Current — the FINAL recalibration audit of 2026-12-14 (local SF19,
`--sample 200` post-shuffle, `--games 8` seeded pool, oracle depth 10;
the first COMPLETED audit on the fixed factory with both consequence
gates in the pipeline — S49.2 hanging, W1.6 fork; three earlier
attempts died in collection, see PROGRESS.md; audit_final.json), with
trapped refreshed the same day by the trapped-only re-audit
(`--kinds trapped`, sample 7, audit_trapped.json) after W1.8 — the
first constants measured with all THREE consequence gates in the
pipeline:

| kind | agreed/total | rate | status |
|---|---|---|---|
| fork | 15/17 | 88.2% | ok — the W1.6 gate held the W1.5 floor |
| hanging | 135/153 | 88.2% | ok — the consequence gate lifted the raw 40.9% |
| mate_in_1 | 4/4 (+6 unparsable reported) | 100% | ok |
| mate_threat | 2/2 | 100% | ok |
| trapped | 6/7 | 85.7% | ok — W1.8 gate + the promo fix lifted the S52 25.0% (trapped-only re-audit, sample 7) |

### S49b recalibration (2026-12-12, local SF19, sample 400 = the whole
pool, oracle depth 10) — the first audit on the CORRECTED capture-safety
check (S49).  The pre-S49 rates above measured the INVERTED check and
are artifacts; the honest rates below REPLACE them in
teacher/confidence.py.

| kind | agreed/total | rate | status |
|---|---|---|---|
| fork | 7/8 | 87.5% | ok — unchanged (its check was already correct) |
| hanging | 72/176 | **40.9%** | **NEEDS FIX — the honest raw rate** |
| mate_in_1 | 1/1 | 100% | ok |
| mate_threat | 3/3 | 100% | ok |
| trapped | 1/3 (+5 probe errors) | 33.3% | below floor, sparse |

The hanging collapse is the S49 story completed: the old 81.8% was the
inverted check passing TRUE claims trivially; the corrected check shows
the raw detector over-claims by ~2:1 — the disagreement sample is
dominated by poisoned-capture claims (playing the cheapest capture
drops the attacker's eval by 200-10000 cp; e.g. seeded-23 Bf4 hanging,
drop 9252) and synthetic-pool absurdities (seeded-6 "Ke3 hanging" to a
pawn = an illegal-position artifact of the seeded generator).  The
S49.2 consequence gate already drops the worst of these at review
time; the DETECTOR fix is the next roadmap item (the W1.5 fork
precedent: fix, then re-audit).  Until then the drill queue honestly
escalates hanging-cause positions (visible, never drilled).

The fork fix (ROADMAP W1.5, landed 2026-12-10): the detector had no
consequence check at all — it claimed a fork from geometry alone
(2+ valuable-or-undefended capturable targets).  The fix adds a
**static exchange evaluation gate**: the fork is claimed only when
EVERY capturable target's SEE clears `FORK_MIN_SEE_CP = -150` (the
audit's own tolerance) — the defender has no satisfactory material
reply to any capture the forker chooses.  The gate lives in
`teacher/features/tactics.py` (`_static_exchange`), is mirrored by an
independent implementation in the crosscheck suite
(`tests/test_tactics_crosscheck.py`), carries its worst-exchange value
on the fact (`worst_capture_see`), and is detector-only (templates
untouched).  Fork re-audited: 70.0% -> 87.5%.  **No kind is ever
marked ok by anything other than a fresh audit.**

## Fail-closed rules

- **Unmeasured ≠ measured.**  A kind with no sampled facts prints as
  "unmeasured: never claimed as measured"; it can never make a drill
  eligible and its rate is never invented.  (As of 2026-12-10 every
  audited kind is measured; the other detector kinds — pins, discovered
  attacks, … — are not audit-sampled and stay unmeasured.)
- **Eligibility.**  A drill is eligible only when at least one of its
  MEASURED causes clears the floor.  An entry with no verifiable causes
  stays fail-open (the drill teaches "find the better move"; no cause
  claim is made — the same policy drill.py documents).
- **Escalation, not deletion.**  Below-floor drills stay visible in the
  queue text with their measured rates ("escalated below the 80%
  confidence floor … never drilled") — nothing is silently dropped.

## Enforcement surfaces

1. **Drill queue** (`teacher drill-queue`): the filter + escalation
   text lives in `queue_report` (`teacher/drill.py`).
2. **`teacher confidence`**: the report + needs-fix playbook; **exit 1
   while any measured kind is below the floor**.  Engine-free with the
   pooled constants; `--audit audit.json` recomputes from a fresh audit
   file.
3. **Nightly loop** (`.github/workflows/nightly.yml`): the audit runs
   `--write-json audit.json`, then `teacher confidence --audit
   audit.json` fails the job while any measured kind is below the
   floor.  The job is EXPECTED RED until the W1.5 fork fix lands — that
   red is the directive working, not a regression.

## Provenance and refresh

The pooled constants live in `teacher/confidence.py` (`KIND_AGREEMENT`)
with their run IDs cited in the comment.  They are refreshed ONLY from
audit runs: after each nightly audit, update the constants from the
audit's own table (or read them live via `--audit`).  Modifying a rate
without a cited audit run violates the claims gate.

### Final recalibration (2026-12-14, local SF19, sample 200 post-shuffle,
`--games 8` seeded pool, oracle depth 10) — the audit the S50 constants
refresh was waiting for.  It measures the SHIPPED pipeline: facts are
sampled post-gate, so a kind's rate is the rate of claims that actually
leave the review.  Three earlier attempts died in collection (the
seeded playouts wedge the build at ~110 crashed probes/min; --games 8
shrinks the seeded share to fit a session window — PROGRESS.md).

The story this table closes: the S49b hanging collapse (40.9% raw) was
the detector over-claiming poisoned captures — the S49.2 consequence
gate now drops exactly that family at review time, and the shipped
hanging rate rose to 88.2% (135/153) without touching the detector.
The fork rate held at 88.2% (15/17) through the W1.6 gate — the two
remaining fork disagreements are the deep-refutation residue the gate
measures at the same depth the oracle does.  Trapped stays the weak
kind (1/4 = 25%, with 8 no-verdict reports and 6 probe errors on the
wedged build): measured honestly, below the floor, drill queue
escalates it — the detector fix is the next roadmap item, on the W1.5
precedent (fix, then re-audit).

### W1.8 trapped refresh (2026-12-14, trapped-only re-audit, sample 7,
oracle depth 10) — the last kind below the floor is above it.  The S52
trapped rate (1/4 = 25.0%) measured the UNGATED pipeline plus a broken
instrument: the poisoned-capture family (the "trapped" piece's capture
is a mistake for the attacker) shipped unverified, and the oracle
pushed a bare pawn onto the last rank when the cheapest attacker was a
pawn capturing a back-rank victim — an invalid board and a garbage
verdict (the +8 no-verdict and +6 probe errors in the S52 row).
W1.8 fixed both halves as ONE instrument: gate_trapped_facts mirrors
the oracle's capture-safety verdict (cheapest attacker, tolerance 150,
fail-closed) and drops the poisoned family at review time, while the
promo-aware construction landed in the gate and the oracle together.
The re-audit measured 6/7 = 85.7% with ZERO no-verdict reports and
ZERO probe errors — every fact got a real verdict — and the one
disagreement is same-depth residue (198 cp vs the 150 tolerance, the
fork and hanging families' own residue pattern).  Sample 7 is sparse;
the rate is reported honestly at its denominator, and it clears the
floor: all five measured kinds now stand at or above 80%.
