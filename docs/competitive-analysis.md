# Competitive analysis: stockfish-teacher vs ChessSigma "Froggy Coach"

Date: 2026-12-04.  Everything about the competitor comes from public pages
retrieved via web search on this date; every claim about OUR tool comes
from this repository (commits, CI runs, test output).  Nothing below is
guessed; gaps are stated plainly.

## What the competitor is (evidence)

"Coach Froggy" is the AI coach of [Chessigma](https://www.chessigma.com)
(Chess Sigma).  Public surface as of 2026-12-04:

- Free unlimited chess game analysis & reports; a report "splits your game
  into five areas"; a 15-minute daily plan; blunder training and bot
  sparring; "learn each move with Coach Froggy"
  (chessigma.com landing page).
- "Supercoach": an AI coach that "analyzes 12 months of your Chess.com
  games", "spots your patterns, drills your real mistakes, writes your
  training plan" (chessigma.com/supercoach).
- Froggy chat is PAID: 200 messages/month, 400/month on the higher plan;
  pricing $14/mo founder, $97/yr, one-time lifetime (~$479 CAD per the
  kingchess.io review) (chessigma.com/pricing).
- Third-party comparisons corroborate the split "free reports; Froggy
  coaching paid" (chessvia.ai/blog/chessigma-alternative, Sep 2026;
  chessiro.com/blog/best-chess-analysis-tools, Jul 2026;
  kingchess.io/compare/chessigma-alternatives, Sep 2026;
  chesslogix.com/compare/chesslogix-vs-chessigma, Sep 2026).

## Feature-by-feature (them vs us today)

| Feature | Froggy/Chessigma | stockfish-teacher (verified in repo) |
| --- | --- | --- |
| Game review with labels | yes, free | yes: best/good/inaccuracy/mistake/blunder + win% loss numbers, 0.4 s/move, guard re-checks borderline labels at 3 s |
| Move explanations | "learn each move with Coach Froggy" | every sentence from replay-verified Facts; zero free-form generation |
| Follow-up questions | open chat (paid, 200-400 msgs/mo) | fixed commands: `why-not`, `threats`, `hint` (free, offline) |
| Play/sparring | bot sparring | play vs strength-limited Stockfish or Maia-1500/1900 (human-like neural net) |
| Cross-game pattern analysis | Supercoach reads 12 months of Chess.com games | NOT PRESENT (single-game only) |
| Personalized training plan | 15-minute daily plan | NOT PRESENT |
| Drills from own mistakes | blunder training | NOT PRESENT |
| Game import from chess sites | Chess.com native | NOT PRESENT (PGN file/stdin only) |
| Board/GUI | web UI with arrows | CLI only (plain text) |
| Accuracy score | yes | NOT PRESENT (we label moves, not a summary score) |
| Offline / privacy | unknown (web service) | fully offline; no account; no data leaves the machine |
| Explanation verifiability | LLM chat (no replayable proof) | every claim carries replayable evidence; detectors cross-checked vs independent re-implementations (355,279 checks, 0 disagreements) |
| Price | free reports; coach behind $14/mo / $97/yr / lifetime | free (this repo), MIT-style openness, no server |

## What we honestly lack (ranked by user impact)

1. **No web GUI** — the single biggest adoption blocker vs a click-to-use
   website.  Our whole product is a terminal command.
2. **No cross-game profile** — Supercoach's core value (patterns over
   months of games) has no equivalent here.
3. **No drills / training loop** — we diagnose mistakes but never feed
   them back as practice.
4. **No site import** — users must export PGNs themselves.
5. **No free-form Q&A** — "why not Nf3?" works, "what should my plan be?"
   does not.

## How to close the gaps — and outperform by margins

The honest strategy is NOT to clone an LLM chat coach.  Our structural
advantage is that **every claim we print is provable on the board**, while
chat-coach answers are unprovable text.  Build the missing surfaces on top
of that invariant:

1. **Site import (small, do first).**  Lichess offers free PGN export APIs;
   Chess.com has a public games endpoint.  A `teacher import --site
   lichess --user NAME` that pulls N recent games into the existing review
   pipeline removes the biggest friction.  Margin: works offline after
   fetch, no account, no upload of the user's games to a third party.
2. **Cross-game verified pattern report (medium).**  Review N games, then
   aggregate the VERIFIED fact kinds behind the user's weak moves
   ("hanging pieces after move 20 in 7 of 30 games", "back-rank weakness
   recurring").  Because our facts are deterministic and replayable, the
   pattern report can show the actual games/positions as evidence — a
   guarantee an LLM coach cannot make.  This is Froggy/Supercoach's
   headline feature, matched with strictly stronger evidence.
3. **Blunder drills (medium).**  We already store `fen_before` + the best
   move for every mistake.  `teacher drill` replays the user's own blunder
   positions and asks them to find the improvement; `hint` (already
   built) provides the 3-level assist; `play` already proves the
   interactive loop works.  Margin: drills built from YOUR verified
   mistakes, free, offline.
4. **Accuracy score compatible with Lichess (small).**  We use Lichess's
   exact win% formula (same sigmoid constant, verified from scalachess
   source) — computing the same accuracy curve is a few dozen lines, and
   our threshold report already documents where our labels differ.
   Margin: numbers users can compare against lichess.org, plus our
   stricter mistake/blunder detection is a feature, not a bug, once
   documented (done).
5. **A read-only local web UI (large, last).**  A single-file static
   report (HTML with the review text, board diagrams, the verified-fact
   footnotes) keeps the no-server property while matching their
   click-to-read surface.  The report generator already produces the text;
   this is a rendering layer, not a new brain.

Deliberately NOT planned: an open-ended chat.  The product's moat is
anti-hallucination ("never invents chess logic"), and a chat surface
would trade that away.  `why-not`/`threats`/`hint` stay the answer
surfaces, extended by intent mapping if needed.

## Bottom line

Today we are **better** at: verifiability of every claim, offline/privacy,
cost (free vs $14/mo coach), platform-proven CLI (CI on 3 OSes), and
human-like sparring via Maia.  We are **behind** on: web surface,
cross-game profiles, drills, site import, and open Q&A.  Items 1-4 above
are each small enough to land in a single focused round and would take us
from "better engine-honest reviewer" to "the provable alternative to
Froggy" on their two flagship features (pattern report, blunder training).

Sources read on 2026-12-04: chessigma.com (landing, /supercoach,
/pricing), chessvia.ai/blog/chessigma-alternative,
chessiro.com/blog/best-chess-analysis-tools,
kingchess.io/compare/chessigma-alternatives,
chesslogix.com/compare/chesslogix-vs-chessigma.
