# S50 — the gate shipped claims it never measured (plan, corrected)

Written 2026-12-12, during the S49b follow-up.  Native execution (the
repo's slice discipline; no human available mid-task).

## The wrong turn, recorded honestly

The S49b recalibration collapsed hanging to 40.9%.  The first S50
diagnosis blamed the audit's pool pairing (facts vs fen_before) —
based on two misreadings of the disagreement log: its lines print the
PLAYED MOVE's san (`{entry.san} {fact.kind}`), not the victim square
("Ke3 hanging" was "the move Ke3 + a hanging claim"), and explain.py
ships `facts_after` (detected at fen_after, explain.py:509), not the
fen_before facts the diagnosis assumed.  The pairing was "fixed" to
fen_before, a re-audit ran, and the numbers came back WORSE and
incoherent (mate_in_1 0/2 — mate evidence replayed on the wrong board)
— which falsified the diagnosis.  The pairing was REVERTED to
fen_after, the audit's log now prints the audited fen, and a test pins
the correct pairing so the next misdiagnosis fails in CI first.

## The real hole (evidence-backed)

The S49.2 consequence prober returned a NEUTRAL 0 on every failure
path (no engine, probe exception, wedged timeout), and
`gate_hanging_facts` KEPT claims whose measurement had failed — the
S49.1 "neutral eval KEEPS the claim" fail-open.  Those unverifiable
claims (a) shipped to the user as if measured, and (b) entered the
calibration pool, where the audit's fresh-engine per-fact measurement
honestly disagrees with them — the real driver of the S49b hanging
collapse (the audit's own engines never wedge on these positions:
hanging errors=0, so the poison is the wedge-kept claims, not the
detector).

The static-SEE hypothesis (a W1.5-style gate on the hanging detector)
was tested and ruled out: no replayable disagreement fails SEE.

## The fix (TDD, all green)

- `ConsequenceProber.eval_cp` returns `int | None`: None on every
  unmeasurable path.  One wedged attempt + one recreate within a call
  is still a MEASUREMENT (the retry answers); None only when BOTH
  attempts fail — the honest "we could not measure this".
- `gate_hanging_facts` fails CLOSED: a failed before-probe drops every
  hanging claim in the position ("probe_unavailable" / when=before), a
  failed after-probe drops the claim (when=after), and a claim whose
  capture cannot be replayed ("no_legal_capture") drops instead of the
  old defensive keep.
- tests/test_consequence.py: the two S49.1 prober tests rewritten to
  the None contract; four new fail-closed tests.

## Rules pinned (unchanged from S49b)

- Constants come from the recalibration JSON only, never carried over.
- The audit pool = the gate-MEASURED-and-passed claims (fail-closed);
  the audit re-measures them with fresh engines — the audited rate is
  the honest rate of the shipped claims.
- Below-floor after the re-audit => the detector/gate depths are the
  suspect — investigate per systematic-debugging, never tune TOL.

## Tasks

1. RED/GREEN: pairing revert + log fix + pinning test.  DONE.
2. RED/GREEN: fail-closed prober + gate.  DONE (family 42 passed).
3. Re-audit (sample 400, oracle depth 10) → /tmp/s50b_recal.json.
4. Recalibrate KIND_AGREEMENT from that JSON only; update
   docs/CONFIDENCE.md, PROGRESS.md S50, the release checklist.
5. Full suite + gates + commit (ALL touched files — the S49b turn
   lost tests/test_drill_queue.py to a recycle because the commit
   never staged it) + HF mirror.
