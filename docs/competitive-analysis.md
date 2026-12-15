# Competitive analysis: stockfish-teacher vs ChessSigma "Froggy Coach"

Date: 2026-12-04.  Everything about the competitor comes from public pages
retrieved via web search on this date; every claim about OUR tool comes
from this repository (commits, CI runs, test output).  Nothing below is
guessed; gaps are stated plainly.

## Update 2026-12-07 (SCREENSHOT EVIDENCE): what Chessigma's review actually is — and the brutal gap

The owner captured **119 screenshots** of one real Chessigma review
session (17:59-18:15, a guest account reviewing a 648-vs-509 blitz game,
ply by ply).  The archive is preserved locally (three verified copies,
sha256 `4e5c4de76bc10fe3124cb624fcf39ac07112bbb543078d9d6274bda97a9dbb43`)
and deliberately NOT committed to this public repository (competitor
product captures stay local).  Five screens were studied full-resolution.
This corrects the 2026-12-04 page-based picture with observed behaviour.

### What their review surface does (observed)

1. **Hosted dark app** with persistent sidebar: Home / Report / Train /
   Tools / Brain Games / Advent calendar / Pricing (-60%) / daily-streak
   counter / "1,491 online" — an engagement-looped PRODUCT, not a tool.
2. **Broadcast-style replay**: player cards with names, ratings (648 vs
   509) and TICKING CLOCK times above the board (9:56 -> 2:55 as the
   session steps through); "Next ->" steps one ply.
3. **Board annotations**: numbered arrows for the played sequence (blue
   1-2-3), a GREEN arrow for the engine's recommendation, the blundered
   square highlighted orange with a "?" marker, endangered pieces
   highlighted red, a comment bubble on the annotated move.
4. **Per-move coach card** (Froggy avatar): a one-liner per move —
   "Nf3 is theoretical -- They bring their first minor piece into the
   game." / "Kf4 is nice -- Your opponent's piece sits ahead of the pawn
   and halts its advance." / "Kg2 is bad -- A mistake. You had a stronger
   move than this one." — plus buttons: Show moves / "Best" / and the
   AI "Explain" gated behind a METERED counter (5:44:25, 5:48:44 —
   hours of queued AI-credit cost on a free plan).
5. **Engine PV list** with eval chips (-5.2 / -6.8 / +4.51) and SAN
   continuations; mate lines carry move-number chips (M3 / M10).
6. **Human-move statistics per position**: a RATING SLIDER (set to 1400)
   and popularity bars — Nc6 63%, d6 14%, Nf6 13% ("what a 1400 plays
   here"); degrades to a skeleton in sparse endgames.
7. **Move strip** under the board: every move chip with its
   classification glyph, scrubbable; **eval graph** (area chart) with
   move markers colored by classification.
8. Tabs: Report / Analysis / Insights — review is one surface of many.
9. Coach-label catalogue (full-surface study: 16 screens, 30 right-panel
   crops, 6 move strips): "is theoretical", "is best", "is awesome",
   "is ok", "is nice", "is miss", "is bad", "is mistake", "is strange",
   "is clown" — each sentence is a label-keyed template slotting in the
   underlying fact ("You exploit a pinned defender and win a piece.",
   "Your new passed pawn has a pawn-free path to promotion."), keyword
   underlined; plus an improvement chip ("Keep pawns together -6%") and
   an engine-depth slider (14) with a fast-mode toggle.
10. Mate badges: the eval chip switches to M1/M3/M10 on mating lines.

### The brutal verdict

**The owner is right: as a learning EXPERIENCE we are nowhere near
Chessigma.**  They ship a hosted, interactive, visual, engagement-looped
review in the browser; we ship a CLI pipeline plus a static HTML report.
Concretely missing on our side: the interactive board with arrows, the
per-position human-move popularity with a rating slider, the broadcast
replay presentation, the move strip + eval graph, and every engagement
surface.  That list is the honest gap; no wording change hides it.

**What the screenshots do NOT establish**: that their ANALYSIS CORE is
better.  Their per-move one-liners are generic AI-flavored sentences
("is theoretical", "is nice", "is bad") metered behind a five-hour
credit counter; ours are deterministic, board-derived facts, rendered
free and offline, each re-derivable from the stored FEN (355k-check
crosscheck, reviewed case file, claim verifier).  The gap is
PRESENTATION and DELIVERY, not the explanation engine — and the
presentation gap is closable with engineering, not with a pivot.

### How we close the experience gap (priority order)

1. **Interactive board report** (the #1 gap closer): upgrade the static
   `report.html` into a self-contained INTERACTIVE page — embedded board
   renderer (no external assets, still offline), arrows rendered FROM
   our verified Facts (green best / orange mistake — we already have
   every number), classification chips, scrub strip, eval graph with
   move markers.  Every data field it needs already exists in the
   report's per-move rows.
2. **Human-move statistics**: per-position popularity at a chosen
   rating — via the free Lichess explorer API (no auth, CC-licensed
   data) online, and via Maia move-probabilities offline (we already
   run lc0/Maia-1500/1900).  Either gives the "what does a 1400 play
   here" panel the screenshots show.
3. **Broadcast replay presentation** in the same board page: player
   cards + clocks from the PGN headers are trivial once the board
   exists.
4. **Deliberately NOT building**: streaks, advent calendars, online
   counters, paywalls — engagement furniture for a hosted product; our
   product stays offline-first and free, and says so on the tin.

### Shipped the SAME day (gaps 1-2 closed, see PROGRESS S10)

- **Interactive board report** (`teacher/reviewboard.py`, wired into
  `report.py`): every game section now embeds a step-through board —
  SVG board with unicode pieces, played-move arrow (orange on weak
  moves) + best-move arrow (green), fact-square marks, classification
  chip strip, win% graph with weak-move dots, autoplay + keyboard nav,
  player cards, and a per-move coach card rendering the SAME
  deterministic CLI sentences (`ReviewEntry.render()` source).  Output
  remains ONE self-contained .html: no server, no external assets,
  deterministic bytes, names travel as `<`-escaped JSON (never a live
  tag).  `report --no-board` restores the plain static report.
- **Human-move statistics** (`teacher/explorer.py`, new `teacher
  explorer` command + `report --explorer`): the explorer's move shares
  for the weak-move positions (rating bands, blitz+rapid) printed with
  their replayable FENs, or baked into the board viewer's coach cards;
  no auth, no key, per-FEN fail-open so an offline machine still gets
  the full report (with an honest note instead of the panel).
- **Shipped the NEXT day too (v0.2.2, gap 3 partially closed)**: the
  viewer grew the screenshots' remaining per-move surfaces — an engine
  PV-list row with the eval chip (+0.43 / -1.12 / M3, white POV straight
  from the stored LineEval), the improvement chip ("Best: g6 · win
  52.7% -> 0%", the counterpart of their "Keep pawns together -6%" row,
  built from verified win% numbers), and broadcast-style clock cards fed
  ONLY by the PGN's own `{[%clk …]}` comments (absent = cards hidden —
  clocks are never fabricated).  Still one deterministic .html.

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

Remaining gaps after this round: the web/HTML report surface (planned;
CLOSED since — roadmap B1, the interactive single-file report W6.1/W6.2)
and open-ended chat (deliberately excluded — see the strategy note).

## Feature-by-feature (them vs us today)

| Feature | Froggy/Chessigma | stockfish-teacher (verified in repo) |
| --- | --- | --- |
| Game review with labels | yes, free | yes: best/good/inaccuracy/mistake/blunder + win% loss numbers, 0.4 s/move, guard re-checks borderline labels at 3 s |
| Move explanations | per-move coach card: generic AI one-liners ("is theoretical/nice/bad") + AI "Explain" behind a METERED counter (observed 5h44m credit cost, 2026-12-07 screenshots) | every sentence from replay-verified Facts; zero free-form generation; free and offline, each claim re-derivable from the stored FEN |
| Follow-up questions | open chat (paid, 200-400 msgs/mo) | fixed commands: `why-not`, `threats`, `hint` (free, offline) |
| Play/sparring | bot sparring | play vs strength-limited Stockfish or Maia-1500/1900 (human-like neural net) |
| Cross-game pattern analysis | Supercoach reads 12 months of Chess.com games | YES since 2026-12-04: `teacher patterns` aggregates verified causes across games, each with replayable FEN evidence; `import --since 365` covers a year of games |
| Personalized training plan | 15-minute daily plan | YES since 2026-12-04: `teacher plan` sequences baseline + top patterns + drill queue + focused game; scheduled delivery since 2026-12-04 via the repo's GitHub Actions cron (daily issue with summary/patterns/trends) |
| Scheduled reminders | "we remind you" | PARTIAL since 2026-12-04, two different things: AUTOMATED DELIVERY is implemented (`.github/workflows/schedule.yml` runs the review daily on GitHub's cron and posts ONE issue; config = repo variables); NATIVE reminders (the app itself pinging you) are still absent — see "What we honestly lack" #2 |
| Drills from own mistakes | blunder training | YES since 2026-12-04: `teacher drill` replays your own weak positions; `--stats` persists per-position solve rates across sessions with an all-time summary |
| Game import from chess sites | Chess.com native | YES since 2026-12-04: `teacher import` (lichess + chesscom, `--since` filter; the only online step) |
| Board/GUI | interactive hosted board: numbered arrows (blue played / green best), orange "?" mistake squares, red danger highlights, move strip + eval graph, ticking-clock broadcast replay (observed 2026-12-07) | CLOSED 2026-12-07 (`teacher/reviewboard.py`): `teacher report` embeds a step-through board per game — SVG board, played-move + best-move arrows, fact-square marks, classification chip strip, win% graph, autoplay/keyboard, player cards, per-move coach card with the SAME deterministic CLI sentences — still ONE self-contained .html (`--no-board` = plain static) |
| Human-move statistics | rating slider (e.g. 1400) + per-position popularity bars (Nc6 63%, d6 14%...) | CLOSED 2026-12-07 (`teacher/explorer.py`): new `teacher explorer` command prints human-move shares at chosen rating bands for the weak-move positions (with replayable FENs); `report --explorer` bakes them into the board viewer's coach cards; free Lichess-explorer data, no auth, fails open offline with an honest note |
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
   you: no push/e-mail/app notification.  What HAS landed (2026-12-08,
   v0.7.0): the plan now resurfaces INSIDE a training session — every
   `teacher drill` session opens with the batch's top verified cause
   (the same computation `teacher plan` leads with) and tags the drills
   that exercise it, derived only from causal facts, never invented.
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
