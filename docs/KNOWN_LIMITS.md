# Known limits

Honest limits of the current engine and explanations, so nobody mistakes
an approximation for a fact.

## Labels are engine-dependent

A quiet move whose win%-loss sits near a threshold band can flip between
Stockfish builds (a "mistake" on one build can be an "inaccuracy" on
another).  The tests therefore assert engine-independent properties only;
the labels themselves come from the engine you have installed.  The
instability guard re-checks borderline labels at a deeper time budget,
which reduces but does not remove the flip risk.

## Label thresholds

The inaccuracy/mistake/blunder cutoffs are Lichess's published judgement
levels (5/10/15 win%-points; sources quoted in teacher/config.py).  The
"best"/"good" teaching tiers BELOW the published line remain our own
choice — the 5 win%-point split between them is the last arbitrary
boundary in the tool.

## Mobility counts legal destinations

mobility_gain counts LEGAL destination squares for the mover (verdict
remediation item 1, 2026-12-07; it used to count geometric attack
squares).  The after-count is generated with the turn flipped back to the
mover, so pins and checks constrain it.  Entries stored before the change
carry no `metric` field in the fact data and keep the attack-based
re-derivation in the claim verifier.

## Cross-checks prove consistency, not correctness

The independent cross-checks (355k+ move checks, 0 disagreements) prove
that the production detectors and their independent re-implementations
agree on the SAME documented definitions (verdict item, 2026-12-07).
They do not prove the definitions are strategically correct chess, that
the explanations are useful, that a detected feature CAUSED the engine's
choice, or that every edge case is covered — both implementations could
share the same blind spot (they even share python-chess primitives).
Correctness comes from targeted tests, the reviewed case file
(tests/reviewed_positional_cases.json) and human review.

## Positional facts describe, they do not evaluate

Every positional detector sentence states a reproducible count or
movement only (verdict remediation item 3, 2026-12-07): castling quotes
the pawn count on the king's three files — it is not a king-safety
evaluation; development names the piece leaving its home square — it does
not judge the destination; mobility counts legal destinations — it does
not say the move is strategically good.  The strategic claim ("this is
the better move") comes solely from the engine's choice quoted by the
Better line, never from a detector sentence.

## Outpost criteria are static

The outpost detector's "no enemy pawn attacks it now or can advance to
attack it" models the enemy pawn's file-advance path (any piece on the
path — including the attack square itself — blocks the pawn), but it does
NOT model pawn captures: a capture could re-route a pawn toward the
outpost square from a different file.  The criteria are the detector's,
not a game-tree proof; the wording states them as such (verdict
remediation item 2, 2026-12-07).

## Brilliancies are not engine-best

A move the engine calls best is quoted as "Better"; the tool never
romanticises a speculative sacrifice the engine dislikes.  Humans find
brilliancies the engine underestimates; that gap is inherent to an
engine-verified product and is documented, not fixed.

## Structure facts quote single-move effects

The S3 structure detectors (trade_quality, pawn_structure_change,
pin_change, rook_on_seventh, doubled_rooks, long_diagonal_bishop) measure
the played move's immediate effect only; they do not forecast the
opponent's best long-term plan.

## Maia on Windows is untested in CI

The lc0 build job runs on Linux only; Maia strength-limited play is
smoke-tested locally but not exercised in CI on Windows.

## python-chess 2.0 migration pending

python-chess 2.0 removed `GameNode.comment`, which the annotated-export
path appends to.  The dependency is pinned to `chess>=1.10,<2.0` and a
packaging guard test fails loudly if the pin is loosened before the
export path is migrated.

## The generic-fallback target is not met

The S3 structure detectors reduced the "Better:" generic-fallback rate
from 29.2% to 27.4% of weak moves on the 60-game benchmark
(docs/COVERAGE.md) — below the 15% target.  The biggest remaining
fallback cluster is generic piece repositioning (36% of fallbacks);
explaining quiet repositioning in verified, non-generic terms is open
work.

## Real-corpus PGN warnings

A handful of corpus games contain a SAN token python-chess cannot parse
at one point (5 of 120 games); `chess.pgn.read_game` logs a warning and
skips that token, so those games are reviewed with one move missing.  No
game is dropped.

## Oracle-audit engine quirk

On artificial seeded positions (e.g. three knights on the back rank),
Stockfish 17.1 has been observed to emit an ILLEGAL PV move, which
python-chess logs as a protocol error.  The oracle audit
(scripts/oracle_audit.py) restarts the engine on such errors and counts
the fact as errored; errored facts are reported per-kind and excluded
from the agreement rate.  They are engine quirks, not detector bugs.

## Time budget and label agreement

Reviews default to 0.4 s per position (spec range 0.3-0.5 s).  The
calibration benchmark (`scripts/benchmark_calibration.py`) measured 16/22
exact-label agreement against 3.0 s gold on the hardest positions, with
all 5 blunders held and every disagreement an adjacent-band flip at the
inaccuracy/good boundary; borderline weak-move labels are re-checked at
3 s by the instability guard.  Raise the budget with `--review-time`
(the cache key carries the budget, so deep and shallow entries never
mix) or `--adaptive` (opt-in, experimental).  A separate rerun found the
Immortal Game's Bd6!! does not reach the engine's top-3 even at 9 s —
more time does not rescue every move, which is why adaptive stays
opt-in.

## Open work: WDL and PGN sidelines

- Win percentages come from centipawns through the Lichess sigmoid
  (`classify.py cp_to_win_percent`).  Stockfish's own `UCI_ShowWDL`
  knows the practical draw rate in fortress/opposite-colored-bishop
  endgames, where the sigmoid overstates winning chances; wiring WDL
  into the labeller is open work (v0.3.0).
- PGN parsing walks the mainline only (`game.mainline()`); annotated
  sidelines a player saved during the game are ignored by review/export
  (v0.3.0).  Drill grading now evaluates alternative candidate moves
  (win% band check), and hints 1-2 describe the engine's best move's
  verified consequences, but both still run inside the mainline.
