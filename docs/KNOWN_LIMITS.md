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

## Win% now comes from the engine's own WDL (with a sigmoid fallback)

Since v0.4.0 every analysis enables `UCI_ShowWDL` when the engine
supports it, and `line_win_percent` reads the engine's own
(win, draw, loss) estimate — the practical draw rate in fortress and
opposite-colored-bishop endings is no longer hidden by the cp sigmoid
(probe: opposite bishops with one pawn each, cp +12, engine says 99.2%
draw).  Mate lines stay exact 100/0; lines without wdl (old cache
entries — the schema bump to 3 restarts caches once, deliberately — or
engines without the option) fall back to the Lichess sigmoid unchanged.

## PGN sidelines: hypothetical moves, labeled but never the player's record

`export` re-serializes the full game tree, so annotated sidelines a
player saved during the game survive annotation (pinned by a test; the
second critique's StringExporter claim was false).  Since v0.6.0 the
sideline semantics are DESIGNED, not just absent: `review --variations`
walks up to `--variations-limit` (default 8) sideline lines per game
(earliest branches first) and labels every ply with the same verified
machinery as the mainline — a sideline label describes the quality of
the CANDIDATE move in that position, never the player's record.
Shared prefixes and transpositions hit the analysis cache, so a branch
point costs one extra engine call, not a re-analysis.  Honest
boundaries: sideline plies are excluded from accuracy, summary,
patterns, drill, plan and trends BY CONTRACT (a move nobody played
must not change anyone's blunder rate); `--format json` and `--jobs`
honestly refuse `--variations` (the JSON schema is versioned and does
not carry variation entries yet); malformed PGNs that parse with
errors can produce impossible variation boards — those lines are
skipped with a printed reason instead of taking the review down.
`export --variations` writes candidate labels as `(variation)`
comments (and NAG glyphs) on the variation nodes only, deduplicated
per node.  Drill grading still evaluates alternative candidate moves
inside the mainline (win% band check).

## Invalid FENs are refused before the engine sees them

A probe for the WDL work found that Stockfish exits(1) on invalid
positions (kingless boards, impossible material or castling rights) —
with or without UCI_ShowWDL — and a shared engine dies mid-suite with
it.  `Engine.analyse` and `Engine.best_move` now raise ValueError with
the status before the engine sees such a position, and the
single-question CLI commands print "cannot answer: ..." instead of
crashing (v0.4.0).

## `teacher serve` is a localhost single-user board, not a service

The browser bridge binds 127.0.0.1 by default; `--host 0.0.0.0` is
possible but exposes your machine.  There is no authentication, no
HTTPS, no persistence: positions live in the browser tab, the analysis
cache dies with the server (session-only, in-memory), and nothing is
written to disk.  Engine calls are serialized behind a lock (python-chess
engines are not thread-safe), so a long analysis delays the next
request — fine for one curious human, wrong for two.  Promotions are
always auto-queen in the browser (choose otherwise via the CLI).  The
board explores positions; reviews, drills and reports remain CLI
commands.  The page ships inside the wheel (package-data, pinned by a
test) and is fully self-contained — no external fonts, scripts or
images, so it works with the network off.

## W8 taxonomy round (2026-12-17)

The chess.com Game Review vocabulary is mirrored, not cloned: their
exact thresholds are proprietary, ours are documented in config.py and
docs/TAXONOMY.md.  Four approximations, stated plainly:

- Brilliant is the engine-verifiable core (best move + >= 300cp newly
  offered material); chess.com also weighs "not already winning" and
  player strength.
- Escalated moves (deep re-check under the confidence guard) cannot
  earn the tricky badge: the deep analysis runs MultiPV=1, and the
  deep numbers -- not the badge -- are the authority on those plies.
- Book mid-tree positions inherit the first registered containing
  line's name (transpositions have several legitimate parents); the
  in-book/out-of-book verdict itself is exact.
- The sacrifice instruments ignore en passant and promotions (SEE)
  and trust the PV as the forced sequence (deficit walk); brilliant
  needs BOTH the newly-offered test and the stuck-deficit test --
  each alone measured as an over-firing cut (2.2% and 7.2% of real
  corpus plies) and was fixed before shipping.  The final measured
  badge rates on the 10-game slice: brilliant 0.4%, great 3.9%,
  forced 5.9%, miss 0.7%, tricky 0.3%; the 60-game
  release-confidence run held them (0.8% / 4.2% / 4.4% / 1.0% /
  0.7%).
