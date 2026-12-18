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
| brilliant | band best AND the move NEWLY offers material (the opponent's best SEE gain rises >= 100cp across the move) AND the offer sticks (the mover is still down >= 100cp net after the opponent's best reply sequence, walked along the after-PV) | "a great move that involves a sacrifice" |
| great | band best AND the second-best move is >= 8 win% worse | "the only good move" |
| forced | one legal move, or every alternative leaves the mover clearly LOSING (<= 35%) while the played move holds (>= 45%) and is meaningfully better (>= 8) | "the only reasonable move" -- no blame, no credit |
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

## The sacrifice instrument: OFFER and STICK (W8.1)

Brilliant needs BOTH, and the corpus measurement is why.  Cut 1
(SEE-delta >= 300 only) fired 2.2% of real corpus plies -- a routine
winning capture "offers" its capturing piece.  Cut 2 (persistent net
deficit only) fired 7.2% -- in LOST positions the opponent's best
line wins more material no matter what is played.  The pair works:

- OFFER (`see_gain_for` delta >= 100cp): the classic swap-algorithm
  SEE, from geometry only; "the opponent can now win material they
  could not win before the move".  Approximations documented: en
  passant and promotions ignored, kings participate only through the
  fold.
- STICK (`persistent_deficit` >= 100cp): the NET material balance
  (mover minus opponent) at the end of the after-PV (4 plies) is
  still >= 100cp below before the move -- a capture that regains its
  material inside the PV has no deficit; a stuck queen-for-pawn
  reads 800.

Measured on the real corpus twice: the W8.1 10-game slice (718
plies) read brilliant 0.4% (3), great 3.9%, forced 5.9%, miss 0.7%,
tricky 0.3%, book capped at ply 6; the release-confidence run (60
games, 4206 plies) held every rare badge -- brilliant 0.8% (~1 per
2 games), great 4.2%, forced 4.4%, miss 1.0%, tricky 0.7%, book
6.3% with the deepest named theory at ply 11.  The rare badges stay
rare at 6x the sample.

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
