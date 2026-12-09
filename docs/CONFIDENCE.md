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

Both scheduled audits of 2026-12-09 (200 sampled facts each —
dispatched run 48335804189 and automatic cron run 48360685414; the two
runs agree within the documented engine-noise band):

| kind | agreed/total | rate | status |
|---|---|---|---|
| hanging | 140/162 | 86.4% | ok |
| **fork** | **14/20** | **70.0%** | **NEEDS FIX — below the floor** |
| mate_in_1 | 2/2 | 100% | ok |
| trapped | 10/10 | 100% | ok |
| mate_threat | 0 sampled | — | unmeasured |

The fork finding is real and diagnosable: the disagreement lines show
the detector expecting a material swing of `400 - 150` cp for a rook
attacker while the deep oracle sees roughly zero ("swing -4 < expected
400 - 150 (attacker=r)") — attacked pieces escape or are defended.
The fix (ROADMAP W1.5): score a fork by the WORST defended consequence
instead of assuming capture, then re-audit until the pooled rate clears
80%.  **No kind is ever marked ok by anything other than a fresh audit.**

## Fail-closed rules

- **Unmeasured ≠ measured.**  A kind with no sampled facts
  (`mate_threat` today) prints as "unmeasured: never claimed as
  measured"; it can never make a drill eligible and its rate is never
  invented.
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
