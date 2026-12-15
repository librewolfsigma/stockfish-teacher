# Release notes — stockfish-teacher 0.2.1 (verdict-remediation round)

This release implements the remediation plan the maintainer approved on
2026-12-07 for the external verdict on the positional-analysis work
("promising, not yet at parity").  It is a correctness-and-honesty
release: no new detectors, three measured-honesty fixes, and the
case-review gate moved into CI.

## Fixed

- **mobility_gain is real legal mobility** (verdict item 1).  The
  detector used to count geometric attack squares and could describe
  them as reachable.  It now counts the piece's LEGAL destinations, with
  the after-count generated under the mover's own turn (pins and checks
  constrain it).  The rendered sentence says "legal squares".  New facts
  carry `data.metric=legal`; stored entries predating the change keep
  the attack-based re-derivation in the claim verifier.  The owner's
  frozen expectations in cases E/I were verified numerically identical
  under both metrics before the change
  (`scripts/calc_mobility_legal.py`).
- **Outpost reachability** (verdict item 2).  The detector used to
  reject the outpost whenever ANY enemy pawn stood on an adjacent file
  beyond the square, even one blocked by pieces and unable to advance.
  It now models the pawn's file-advance path (the path includes the
  attack square — a piece parked there blocks the pawn), and the
  sentence states the detector's criteria instead of claiming the square
  can never be attacked.  Pawn captures are NOT modeled; that residual
  risk is documented in docs/KNOWN_LIMITS.md.  The fact data carries the
  blocker evidence (`blocked_by`), which the claim verifier re-derives.
- **Fact ≠ strategic evaluation** (verdict item 3).  The castling
  sentence states the pawn count on the king's three files ("3 of your
  pawns stand on the three files around the king") instead of implying
  shelter quality; development is documented as naming the movement
  only.  A KNOWN_LIMITS section states the rule: detector sentences
  describe reproducible counts/movements; the strategic claim comes
  solely from the engine's choice.
- **competitive-analysis.md contradictions** (verdict item 7).  The
  feature table and the "What we honestly lack" list now distinguish
  AUTOMATED DELIVERY (the GitHub Actions cron posting the daily review
  issue — implemented) from NATIVE reminders (the application pinging
  you — absent).  The differentiator is rewritten as "deterministic,
  board-derived facts with replayable evidence — auditable by design,
  not generated coaching text", with "reproducible does not mean
  strategically validated" stated explicitly.
- **Percentage rounding**.  Full-block Better-reason category
  percentages use largest-remainder rounding and sum to exactly 100.0
  (the old independent per-row rounding could print 101%).

## Honesty

- **COVERAGE.md retraction restructured** (owner-accepted, three kept-
  apart distinctions): the 60-game before/after pair was measured
  (29.2% → 27.4% — kept verbatim as a historical record marked INVALID
  for conclusions); the comparison was noise-contaminated (time-bounded
  engine search → labels drift between runs); therefore NO reliable
  performance change can be inferred from it, and neither number may be
  quoted elsewhere as evidence of a real change.
- **Cross-check boundary stated** (crosscheck docstring +
  docs/KNOWN_LIMITS.md): the 355k-check agreement proves that the
  independent re-implementations and the detectors behave consistently.
  It does not prove the definitions are strategically correct, the
  explanations useful, the detected feature causal for the engine's
  choice, or edge cases covered.

## Added

- **Case review moved into CI** (verdict item 4).  All 15 proposed
  positional cases are individually resolved
  (`tests/reviewed_positional_cases.json`, per-case decision + note,
  generated and validated by `scripts/make_reviewed_cases.py`) and
  imported by `tests/test_reviewed_positional_cases.py`, which refuses
  to run if any imported case lacks an approval decision.  13 cases
  approved as written; 2 approved with the co-firing mobility fact
  their own reasoning anticipated; the outpost disagreement (case 2)
  was resolved BY the new reachability model — the old conservative
  rule was the false-negative side.  docs/POSITIONAL_REVIEW.md is
  marked RESOLVED per case; final wording sign-off remains the
  maintainer's (APPROVALS.md).
- **Stratified coverage benchmark** (verdict item 5,
  `scripts/benchmark_stratified.py`).  Games are sampled from the
  committed 120-game corpus per Elo tier (beginner <1500, intermediate
  1500–2200, master ≥2200) and spread across each tier's length
  distribution so openings and endgames are both exercised; the report
  splits detector firings by game phase.  Latest run recorded in
  docs/COVERAGE.md.
- **publish-release.yml**: a dispatch-only workflow that publishes the
  DRAFT release created by release.yml, so a release no longer requires
  a stored personal-access token.
- **APPROVALS.md**: the maintainer-approval log (owner approvals A1–A4
  with their conditions, and the credential-recycle note).

## Known limitations (unchanged in spirit, updated)

- The ≤15% generic-fallback target is still not met (see
  docs/COVERAGE.md for the honest current numbers).
- The outpost criteria are static (no capture modeling); mobility is
  legal-move based (not "influence"); positional facts describe, they
  do not evaluate.  See docs/KNOWN_LIMITS.md.
- Maia lc0 tests skip when no lc0 binary is configured (CI included).

## Upgrade

```bash
pip install --upgrade stockfish-teacher   # or install from the release wheel
```

No data-format changes: review caches carry the engine identity + schema
version and stay compatible; stored positional facts re-derive under
their recorded metric.
