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

## Update 2026-12-04 (third round): plan sequencer + static HTML report

- `teacher plan games.pgn` — the sequenced answer to Froggy's
  "15-minute daily plan": accuracy baseline, top verified patterns with
  replayable FEN examples, your own drill queue, one focused game.  Live
  evidence on 2 freshly imported games (152 moves): accuracy 91.0%
  baseline, missing_pawn_shield 10x / hanging 9x / skewer 5x, 5 drills
  queued, minutes always sum to 15 with no zero-minute filler.
- `teacher report games.pgn -o report.html` — a static, self-contained
  HTML report (no server, no external assets, responsive): summary
  cards, the verified pattern report, per-game accuracy, and a per-move
  table (played / label / win% before-after / drop / engine best).  Live
  evidence: 21 KB, 152 move rows on the imported games.  Middle ground
  for the web-GUI gap: double-click the file, it works offline.
- lc0 v0.32.1 rebuilt locally (meson PATH fix): the 3 Maia tests now run
  locally instead of skipping (CI still runs without lc0 — parity holds).

## Update 2026-12-04 (second round): four of five gaps closed

Landed and live-tested in this round (all offline except the import
fetch):

- `teacher import lichess <user>` / `chesscom` — pulls recent games as
  PGN (public APIs, no token).  Live evidence: imported 2 games from
  lichess in one command from this sandbox.
- `teacher patterns games.pgn` — the cross-game verified pattern report
  (Supercoach's headline feature, on provable terms).  Live evidence on
  2 imported blitz games (126 moves, 22 weak moves): missing_pawn_shield
  22x, open_file_near_king 17x, pin_relative 16x, hanging 11x, skewer 6x,
  pin_absolute 3x, plus mate flags — every count carries a replayable FEN.
- `teacher drill games.pgn` — replays YOUR weak positions; you find the
  engine's improvement; verified explanation on a miss.  Headless
  testable (injected IO), so CI covers the session logic.
- `teacher accuracy games.pgn` — Lichess's own accuracy formula
  (constants quoted verbatim from `AccuracyPercent.scala`).  Live
  evidence on the imported games: 81.0% / 86.1%, overall 83.6% —
  directly comparable to a lichess.org report.

Remaining gaps after this round: the web/HTML report surface (planned)
and open-ended chat (deliberately excluded — see the strategy note).

## Feature-by-feature (them vs us today)

| Feature | Froggy/Chessigma | stockfish-teacher (verified in repo) |
| --- | --- | --- |
| Game review with labels | yes, free | yes: best/good/inaccuracy/mistake/blunder + win% loss numbers, 0.4 s/move, guard re-checks borderline labels at 3 s |
| Move explanations | "learn each move with Coach Froggy" | every sentence from replay-verified Facts; zero free-form generation |
| Follow-up questions | open chat (paid, 200-400 msgs/mo) | fixed commands: `why-not`, `threats`, `hint` (free, offline) |
| Play/sparring | bot sparring | play vs strength-limited Stockfish or Maia-1500/1900 (human-like neural net) |
| Cross-game pattern analysis | Supercoach reads 12 months of Chess.com games | YES since 2026-12-04: `teacher patterns` aggregates verified causes across games, each with replayable FEN evidence; `import --since 365` covers a year of games |
| Personalized training plan | 15-minute daily plan | YES since 2026-12-04: `teacher plan` sequences baseline + top patterns + drill queue + focused game; scheduled delivery since 2026-12-04 via the repo's GitHub Actions cron (daily issue with summary/patterns/trends) |
| Scheduled reminders | "we remind you" | PARTIAL since 2026-12-04, two different things: AUTOMATED DELIVERY is implemented (`.github/workflows/schedule.yml` runs the review daily on GitHub's cron and posts ONE issue; config = repo variables); NATIVE reminders (the app itself pinging you) are still absent — see "What we honestly lack" #2 |
| Drills from own mistakes | blunder training | YES since 2026-12-04: `teacher drill` replays your own weak positions; `--stats` persists per-position solve rates across sessions with an all-time summary |
| Game import from chess sites | Chess.com native | YES since 2026-12-04: `teacher import` (lichess + chesscom, `--since` filter; the only online step) |
| Board/GUI | web UI with arrows | CLI + static HTML report + annotated PGN export since 2026-12-04 (`teacher report` self-contained with per-move lichess deep-links; `teacher export` writes ?!/?? glyphs + verified comments, opens in any GUI); hosted interactive GUI still absent |
| One-page overview | dashboard | YES since 2026-12-04: `teacher summary` aggregates labels, accuracy, weakest game, top verified causes |
| Opening detection | unknown | YES since 2026-12-04: `teacher openings` names the opening + ECO code of every game and the exact deviation point (built-in table of ~50 well-known sequences; unknown = "not in table", never guessed) |
| Progress tracking | "Supercoach tracks your progress" | YES since 2026-12-04: `teacher trends` compares two batches (accuracy, weak/blunder rates, per-cause counts old -> new) |
| Accuracy score | yes | YES since 2026-12-04: `teacher accuracy` uses Lichess's exact formula |
| Offline / privacy | unknown (web service) | fully offline except the optional import; no account; no data leaves the machine; `--cache` keeps re-reviews at zero engine cost |
| Explanation verifiability | LLM chat (no replayable proof) | deterministic, board-derived facts with replayable evidence — auditable by design, not generated coaching text; detector correctness is validated SEPARATELY (targeted tests, independent cross-checks 355,279 moves / 0 disagreements, human case review in progress) — reproducible does not mean strategically validated |
| Price | free reports; coach behind $14/mo / $97/yr / lifetime | free (this repo), MIT-style openness, no server |

## What we honestly lack (ranked by user impact)

1. **No hosted interactive GUI** — the report is now a shareable static
   HTML file (responsive, self-contained), but there is no hosted web
   app with arrows/moves like Froggy's site.  Deliberate trade: no
   server, no accounts, no data leaves the machine.
2. **No native reminders** — automated DELIVERY exists (GitHub Actions
   posts the daily review issue), but the application itself never pings
   you: no push/e-mail/app notification, nothing resurfaces the plan
   inside a training session (the CLI prints the plan on demand).
3. **No free-form Q&A** — "why not Nf3?" works, "what should my plan be?"
   does not (deliberate: no unprovable text).

## How to close the gaps — and outperform by margins

The honest strategy is NOT to clone an LLM chat coach.  Our structural
advantage is that **every claim we print is reproducible from the board**
(reproducible is not the same as strategically validated: each detector's
accuracy and usefulness are validated separately — targeted tests,
independent cross-checks, human case review), while chat-coach answers
are unprovable text.  Build the missing surfaces on top of that invariant:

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
