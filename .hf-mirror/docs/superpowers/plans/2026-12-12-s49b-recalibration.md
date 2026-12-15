# S49b Recalibration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the confidence constants measured under the S49-inverted audit with recalibrated numbers from the post-fix audit, and record the release-relevant evidence.

**Architecture:** The audit script (`scripts/oracle_audit.py`, now using `_capture_safety`) writes a JSON tally; the constants live in one dict (`teacher/confidence.py:KIND_AGREEMENT`) consumed by `teacher confidence` and pinned by `tests/test_confidence.py`. No new code paths — a data update plus its documentation and evidence trail.

**Tech Stack:** Python 3.11+/3.12, pytest, the repo's own gates (`scripts/gate_claims.py`, `scripts/gate_hygiene.py`).

**Spec:** PROGRESS.md S49 (the finding), docs/ORACLE_AUDIT.md §S49 CORRECTION (the corrected semantics), the roadmap row W1.7 ("then a full-pool re-audit >= 80% fresh decides — no TOL tuning").

## Global Constraints

- Doctrine floor: a measured kind must be POOLED >= 80% agreement, exactly as the playbook rule already states (no new thresholds).
- NO tolerance tuning, NO expectation-term edits: with the right threshold there is no shortfall to hide (the S46/S49 rule).
- A kind absent from the recalibration JSON stays UNMEASURED — never carried over from the inverted-check era and never invented.
- Every number in PROGRESS comes from the recal JSON or a printed computation, never from memory (verification-before-completion).

## Review Focus

- **Audit died again before writing JSON** (sandbox recycles kill background jobs): a missing/empty `/tmp/s49_recal.json` means RE-RUN, never estimate. Test: the task's Step 1 checks file existence and fails loudly.
- **A recalibrated kind lands BELOW the 80% floor** (e.g., the gate now drops facts and the pool shifts): do NOT ship and do NOT tune — investigate per systematic-debugging first; record the honest rate in PROGRESS either way.
- **A kind sampled 0 times in the recal pool** (trapped is historically sparse): treat as unmeasured (`test_confidence.py` already refuses unmeasured kinds — add none).
- **`tests/test_confidence.py` pins stale expectations** (it may assert the old 81.8% numbers): update the test alongside the constants in the same commit, red-first.
- **The claims gate rejects uncited numbers**: every new PROGRESS claim line carries its source (the recal JSON path and its SHA-ish marker — file size + tail line).

---

### Task 1: Recalibrate KIND_AGREEMENT from the post-fix audit JSON

**Files:**
- Modify: `teacher/confidence.py` (KIND_AGREEMENT dict only, lines ~36-42)
- Modify: `docs/CONFIDENCE.md` (the rates table)
- Test: `tests/test_confidence.py` (only if it pins the stale numbers)

**Interfaces:**
- Consumes: `/tmp/s49_recal.json` written by `scripts/oracle_audit.py --write-json` (structure: per-kind `{kind: {"agreed": n, "disagreed": n, "reported": n, "error": n}}` — parse defensively, print the raw tally first).
- Produces: `KIND_AGREEMENT` pairs `(agreed, agreed+disagreed)` — "reported"/"error" facts are NOT agreement evidence and stay out of the denominator, matching the audit's own tally semantics.

- [ ] **Step 1: Verify the recal JSON exists and print its tally**

Run: `ls -la /tmp/s49_recal.json && python -c "import json;d=json.load(open('/tmp/s49_recal.json'));print({k:(v.get('agreed'),v.get('disagreed'),v.get('reported'),v.get('error')) for k,v in d.items()})"`
Expected: a real file (size > 100 bytes) and a per-kind tally. If missing/empty: RE-RUN the audit (command in docs/ORACLE_AUDIT.md) — do not proceed.

- [ ] **Step 2: Compute the new pooled rates in code (never in the head)**

One-liner: print `agreed/(agreed+disagreed)` per kind and the pooled rate over the measured kinds; compare each against 0.80.

- [ ] **Step 3: Write the failing test (if the suite pins stale numbers)**

`tests/test_confidence.py`: any assertion quoting `144/176`/`81.8%`/the old dict pairs gets rewritten to assert the MECHANISM (floor math, unmeasured-kind refusal) with the new pairs as fixtures — watch it fail against the old constants.

- [ ] **Step 4: Replace the five pairs and the history comments**

`KIND_AGREEMENT` values become the recal numbers; keep a one-line history comment per kind ("measured under the inverted check until S49; recalibrated 2026-12-12"). A kind with 0 samples is REMOVED from the dict (unmeasured).

- [ ] **Step 5: Run the confidence tests + the gates**

Run: `pytest tests/test_confidence.py -q` then `python scripts/gate_claims.py && python scripts/gate_hygiene.py`
Expected: PASS, PASS.

- [ ] **Step 6: Commit**

```bash
git add teacher/confidence.py docs/CONFIDENCE.md tests/test_confidence.py
git commit -m "S49b: KIND_AGREEMENT recalibrated from the post-fix audit"
```

### Task 2: Record the evidence and the release implication

**Files:**
- Modify: `PROGRESS.md` (one S49b section)
- Modify: `docs/RELEASE_CHECKLIST.md` (only the §2 confidence line, if it quotes stale rates)

**Interfaces:**
- Consumes: Task 1's printed tally; `docs/RELEASE_CHECKLIST.md` §2.
- Produces: PROGRESS S49b with the per-kind rates, the floor verdict, and what it means for the 0.8.0 release decision (the maintainer still decides; the plan only records the evidence).

- [ ] **Step 1: Write the S49b PROGRESS section (all numbers cited to the recal JSON)**

Include: the audit command line used, the per-kind rates, the pooled rate vs floor, and the explicit note that the old (144/176) numbers measured the inverted check.

- [ ] **Step 2: Update the release checklist §2 confidence line if it quotes stale rates**

- [ ] **Step 3: Gates + push + CI + re-mirror**

Run: `bash scripts/hf_mirror.sh`, then push to GitHub (explicit-URL form), then poll the Actions API for the new run.
Expected: CI green (watch the suite job — the probe-heavy review tests were the S49 slowdown; a hung runner shows as BlobNotFound on job logs → cancel + rerun once).

- [ ] **Step 4: Update the session status file in download/**

Keep the standing "what survived / what died with the recycle" ledger format.
