# Move taxonomy (W8) — this project's labels and how they map to chess.com

Chess.com's Game Review labels each move with one of a fixed set of
badges.  This project now emits the same vocabulary.  Chess.com
publishes prose definitions, not thresholds -- their exact numeric
cutoffs are proprietary -- so the rules below are **this project's
documented teaching vocabulary**, mirroring the published prose with
engine-derivable rules.  Every number lives in
`teacher/config.py` (the `W8 taxonomy overlays` block) and is pinned
by `tests/test_taxonomy.py`.

Sources actually consulted (2026-12-17):

- trickymove.com -- the December 2026 Tricky badge: "a good move or an
  inaccuracy that leaves the other player with a difficult decision".
- chessengineonline.com, "What Makes a Move Brilliant in Chess
  Analysis? The Actual Rules" -- the Brilliant conditions (sacrifice,
  best-or-nearly-best, not immediately recovered, not already winning
  without it) and Great (critical move / only good move, no sacrifice
  required).
- chess.com's own support article could not be opened from this
  sandbox (the URL returns 404); the prose definitions for the
  remaining badges are the widely documented Game Review meanings, and
  every mapping below states which part is ours.

## The bands (win% drop -- the backbone)

The Lichess accuracy formula and the 5/10/15 inaccuracy/mistake/
blunder lines are unchanged from earlier rounds
(docs: Lichess `page/accuracy` and `Advice.scala` judgements).  W8
splits the old "best" noise band:

| Band | Rule (win% lost vs the best line) | chess.com analogue |
| --- | --- | --- |
| best | played the engine's move, or lost < 1.0 | Best |
| excellent | lost 1.0 - 3.0 | Excellent (near-best) |
| good | lost 3.0 - 5.0 | Good |
| inaccuracy | lost 5.0 - 10.0 | Inaccuracy ?! |
| mistake | lost 10.0 - 15.0 | Mistake ? |
| blunder | lost 15.0 + | Blunder ?? |

The pre-W8 "best" band was < 3.0; moves that lost 1-3 win% previously
read "best" and now read "excellent".  Pinned by
`tests/test_classify.py::test_near_transposition_counts_as_excellent`.

## The context overlays (apply_context_overlays)

Overlays re-badge a move the context earns, after the (possibly
deep-verified) band is decided.  The backbone band is preserved on the
classification (`.band`) so blocks and stats never lose information.

| Label | This project's rule | chess.com's prose |
| --- | --- | --- |
| brilliant | band best AND the move newly offers the opponent >= 300cp of static exchange gain (a real sacrifice, engine-certified sound by the band) | "a great move that involves a sacrifice" |
| great | band best AND the second-best move is >= 8 win% worse (but < 12: beyond that it is forced) | "the only good move" |
| forced | one legal move, or every alternative >= 12 win% worse | "the only reasonable move" -- no blame, no credit |
| miss | band in mistake family AND was >= 60% winning before AND lands in 40-50% after | "you missed a win" |
| tricky | band good/inaccuracy AND a real concession (>= 1.5 win%) AND the opponent now faces a narrow path (their second-best reply >= 12 win% worse than their best) | "a good move or an inaccuracy that leaves the other player with a difficult decision" (December 2026) |
| book | the played move, in sequence, is still inside a known opening line | "known theory -- no judgement offered" |

Order of precedence: book first (theory is not judged), then
brilliant > forced > great (the best-band upgrades), then miss >
tricky (the concession re-badges).  A move that throws the game away
from a winning position stays a **blunder** (the miss floor at 40%
after): missing a win and losing the game are different lessons.

The second lines come from the review's analyses, which now run at
MultiPV=2 (`REVIEW_MULTI_PV`): the same search budget, the best line
unchanged, the second line new information.  The deep re-check
(escalation) stays MultiPV=1, so an escalated move can earn
brilliant/forced but not tricky -- the deep numbers are the authority
there, not the badge.

## The SEE instrument (brilliant's "sacrifice")

`see_gain_for` runs the classic swap-algorithm static exchange
evaluation on every capturable square, from the geometry only (the
side to move is irrelevant).  "The move offers material" means the
opponent's best single-square exchange gain INCREASED by >= 300cp
across the played move.  Documented approximations: en passant and
promotions are ignored, and kings participate only through the fold
(an illegal king capture is never the chosen branch).  A capture that
wins the queen for a pawn reads +800; the instrument never confuses
an offered piece with a defended one.

## The book instrument

`is_book_move` is true when the game's full SAN sequence, the played
move included, is still inside a known line of the bundled Lichess
chess-openings tables (CC0, `teacher/data/openings/*.tsv`, ~3.9k
named lines) -- the tree is indexed prefix-complete, so "still in
book" and "left book at ply n" are both exact.  Two caveats,
documented:

- **Transposition naming**: a mid-tree position inherits the name of
  the first registered containing line (e.g. a Four Knights
  transposition names a position also reachable as an Italian).  The
  book/out-of-book VERDICT is exact; the opening NAME can be one of
  several legitimate parents.
- The parse bug that had silently disabled the whole bundled table
  (the number-stripping regex ate digits inside SANs -- "Nf3" parsed
  as "Nf") was found and fixed in this round; before it, every game
  matched the 53-line built-in fallback only.

## What is NOT implemented (honest list)

- chess.com's Brilliant also weighs "not already winning without it"
  and player strength; our rule is the engine-verifiable core only.
- chess.com's rating-dependent bands (easier badges for newer players)
  are not modelled.
- The exact chess.com thresholds are proprietary; every number in
  config.py is this project's, aligned to the published prose.
