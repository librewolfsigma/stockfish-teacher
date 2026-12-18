# Changelog

All notable changes to stockfish-teacher are documented here.  The format
follows [Keep a Changelog](https://keepachangelog.com/) and the project
versions [SemVer](https://semver.org/).

## [0.9.0] - 2026-12-18

### Added
- The chess.com Game Review taxonomy (W8 + W8.1): brilliant, great,
  book, forced, miss and tricky badges on top of the win% bands,
  which now split best / excellent / good.  Brilliant = the move
  newly offers material (SEE delta) AND the deficit sticks along the
  PV; Forced = one legal move or (every alternative clearly losing
  AND the played move holds AND the gap is real).  Two over-firing
  cuts were measured and fixed before shipping (forced 9.3% then
  22.8%, brilliant 2.2% then 7.2% of real corpus plies; final rates
  on the 10-game slice: brilliant 0.4%, great 3.9%, forced 5.9%; the
  60-game release-confidence run held every rare badge: 0.8% / 4.2%
  / 4.4%).  Definitions and exact
  rules: docs/TAXONOMY.md (chess.com's thresholds are proprietary;
  ours are documented and test-pinned).  Reviews analyse at
  MultiPV=2 for the context lines (same budget, best line
  unchanged).
- `teacher.openings.is_book_move` and a prefix-complete opening-table
  index for move-level Book detection.

### Fixed
- The bundled Lichess opening tables never actually loaded: the PGN
  number-stripping regex also ate digits inside SANs ("Nf3" parsed as
  "Nf"), so every lookup silently fell back to the 53-line built-in
  table.  Opening detection, book badges, deviation drills, repertoire
  and trends reports now resolve against the real ~3.9k-line table.
- Weak-move consumers (deviation drills, repertoire, opponents,
  patterns, plan, explorer) now judge by the classification BAND as
  well as the label: the miss/tricky overlays re-badge a weak move
  without losing its drill/block eligibility.
- The review walk doubled the played SAN into the book lookup, so no
  book badge could ever fire (found by the sample-game run).
- benchmark_calibration now re-checks every one of the twelve badges
  against gold time (its pre-W8 label filter silently skipped the
  new quiet labels), and fact_confidence skips the whole quiet
  family -- a badge that passes no judgement carries no
  fact-confidence claim.

## [0.8.1] - 2026-12-15

### Added

- **The HTTP API** (S51, PROGRESS.md): a FastAPI app exposing
  `GET /health`, `POST /v1/bestmove` and `POST /v1/review` — the same
  review pipeline, budget-capped server-side (time_s ≤ 2.0,
  depth ≤ 18, request-size limits).  `teacher-serve` is the console
  entry point (`PORT` selects the port).  The Dockerfile builds
  Stockfish at the pinned sf_19 ref from the official repo and runs
  the API as a non-root user; `DEPLOY.md` documents the tuning and
  the deploy paths.  A one-click landing page ships at `/` (a real
  v0.8.0 review sample + the audited honesty rates).

- Deploy/verification tooling under `scripts/`: the Hugging Face
  mirror push (the code mirror lives at
  huggingface.co/bravesigma/stockfish-teacher), the Docker-Space
  push, and the demo-page builders.

### Changed

- **Every loss-claim kind is consequence-measured** (S49–S53): a
  hanging/fork/trapped claim survives review only when PLAYING the
  capture on a copy does not collapse the attacker's engine eval at
  oracle depth (the capture-safety semantics shared with the oracle
  audit; identical measurement, fail-closed on unmeasurable, bounded
  probe cost).  The recalibration that decided it: honest raw hanging
  was 40.9% — the gate lifts the shipped rate to 88.2% (135/153);
  fork 88.2% (15/17), mate_in_1 100% (4/4), mate_threat 100% (2/2),
  trapped 85.7% (6/7) — every measured kind clears the 80% floor
  (`teacher confidence` exits 0).

- The oracle audit's capture-safety check was found to measure the
  wrong direction (S49) and was redefined before recalibration; the
  roadmap is closed with the full citation chain
  (docs/ROADMAP.md — zero open rows).

### Fixed

- The trapped detector's poisoned-capture family (S52/S53, W1.8) and
  the full-suite stale pin (the tests now pin the shipped build).

## [0.8.0] - 2026-12-11

### Added

- **W2.1/W2.2 — spaced-repetition memory (the habit loop)**: drill
  results now carry an SM-2-lite schedule on the same stats entry
  (`interval`/`ease`/`streak`/`due`; ladder 1 -> 6 -> interval*ease, a
  miss resets to one day and costs one ease step, skips move nothing).
  `teacher due` lists the positions the schedule says to review today
  (engine-free, fail-open on pre-schedule and corrupt entries); with
  `--stats`, `teacher plan` LEADS with the due-drill block — the total
  stays 15 minutes and schedule changes never touch a drill's verified
  content.

- **The confidence system — the 80% floor** (maintainer directive
  2026-12-09: everything the coach chooses must be highest confidence,
  measured, and anything below 80% needs an immediate fix).  Every
  teaching claim's score is the weakest of its measured components:
  pooled oracle-audit agreement for its fact kind, the magnitude band
  from the published classification buckets, binary replayability.
  `teacher confidence` prints the per-kind table with the needs-fix
  playbook and exits 1 while any measured kind is below the floor; the
  drill queue refuses below-floor drills (escalated in the text with
  their measured rates, never silently dropped); the nightly audit
  writes its table as JSON and the confidence step fails the job while
  a kind is below the floor.  First real finding, shipped with the
  system: the fork detector measures 70% pooled (14/20 across both
  Dec-9 audits) — its fix is ROADMAP W1.5.  Unmeasured kinds are never
  claimed as measured (fail-closed).  Design: `docs/CONFIDENCE.md`.

### Changed

- **W8.1 — parallel position analysis**: `teacher review --workers N`
  pre-analyses every distinct position once across N Stockfish
  processes, then reviews from the cache; the review walk is the
  unchanged serial code, so the output is byte-identical to
  `--workers 1` (property-tested).  Composes with the existing
  game-level `--jobs` and the persistent `--cache`.

- **W8.2 — incremental corpus review**: `benchmark_coverage.py
  --state FILE` skips unchanged games (keyed by movetext + review time
  + engine identity) and reuses their stored aggregates and fallback
  dumps; the coverage table separates reviewed vs skipped counts, and
  a missing or corrupt state file reviews everything.

- **W2.3 — the coach remembers**: causes recurring across games now
  carry their drill history.  Drill stats entries record WHEN drills
  happened (`last_played` + a ten-date `history`, real answers only),
  and `teacher plan` quotes it on repeat causes: "drilled on
  2026-12-03 and 2026-12-07: the drill did not hold".  A cause in a
  single game is never called a repeat; undrilled positions claim no
  history.

- **W3.3 — the opponent model**: new `teacher opponents <pgn>`
  reports the setups opponents actually bring against you — their
  first moves, the defenses they choose (bundled ECO tables), and
  where they crack (their weak moves' verified causes).  Every count
  cites its games; a setup seen in fewer than 3 distinct games is
  never called a pattern.

- **W3.2 — deviation drills**: new `teacher deviations <pgn>` replays
  your opening lines and fires on the move where YOUR eval collapsed
  (engine-judged, not book-judged), quoting the published win% delta
  and the line to replay.  Collapses inside the book line stay with
  the normal drills.

- **W3.1 — repertoire extraction**: new `teacher repertoire <pgn>`
  groups your corpus into your most-played NAMED lines and lists, per
  line, the positions where YOUR eval collapsed — each with the FEN,
  the replay line and the published win% delta, so every claim can be
  set up on the board.

- **W4.1 — tablebase probing**: new `teacher endgame <pgn> --syzygy
  DIR` probes every <= 7-men position in the reviewed corpus against
  the local Syzygy files and publishes, side by side, the absolute WDL
  verdict and the engine's win% wherever the two disagree — each with
  the exact FEN, so the claim replays on the board.

- **W4.2 — convert/defend drills**: new `teacher drift <pgn>` finds
  the games where a decisive eval drifted — the winning technique that
  failed and the draw-necessary defense that held — each drill citing
  the crossing position (FEN), the published win%, and the final
  result.

- **W5.1 — plan evolution**: new `teacher goals <pgn>` turns the
  weekly cause-count trends into stated reduction goals ("cut it in
  half") and grades each goal against the next week's data with the
  same counting function — achieved / not yet, no invention.

- **W5.2 — difficulty tiers**: new `teacher tiers <pgn>` renders
  every cause-carrying weak move as three escalating drills —
  recognise the danger, explain the mistake (with the win% delta),
  play the full best line — each question with its answer on a
  separate line, all content from facts the review already produced.

- **W6.2 — in-browser drill mode**: the interactive report now ships
  the drill ask/reveal loop client-side — the same prompts the CLI
  session prints (one shared formatter), legality + exact-best
  grading in the page, the stored answer for self-grading; the
  answer key is in the file by design.

- **W7.1 — measured reliability**: the import HTTP layer now retries
  transient failures (429/5xx/network) with exponential backoff and
  honors Retry-After (capped); permanent blocks (403) fail fast, and
  exhausted retries raise the real last error.  The import line
  reports imported + skipped (duplicate, malformed) counts.
- **W7.2 — PGN file/dir import**: new `teacher import-file <path>`
  imports a tournament file or a directory of .pgn files through the
  same dedup + validity rules as the site imports (one shared code
  path).

- **W9.1 — adaptive tone**: the coach voice adapts to the learner's
  measured accuracy (three bands computed from the same accuracy module
  the report prints); the A3 shame-word scan is now a CI test.
- **W9.2 — Socratic drills**: `teacher drill --socratic` leads each
  prompt with the verified cause's question; the reveal stays the
  existing verified answer.

- **W10 — evidence lab**: `teacher lab` + `teacher report --stats`
  measure the repeat-cause rate before vs after the learner's first
  drill day (dates split the corpus; no claim under n=5).


### Fixed

- **W1.5 — the fork detector (the confidence floor's first finding)**:
  fork facts were claimed from geometry alone (2+ valuable-or-undefended
  capturable targets) with no consequence check, which the oracle audit
  measured at 70.0% pooled (14/20, Dec-9 audits) — below the 80% floor.
  The detector now requires EVERY capturable target's static exchange
  evaluation to clear `FORK_MIN_SEE_CP = -150` (the worst defended
  consequence; detector-only, templates untouched, `worst_capture_see`
  carried on the fact).  Re-audited on the full pool (2026-12-10):
  fork 7/8 = **87.5%** — floor cleared, `teacher confidence` exits 0.

- **find_stockfish case fallback**: a `STOCKFISH_PATH` spelled with
  the wrong case (Windows `Stockfish.EXE` on a case-sensitive
  filesystem) now resolves the real binary instead of dying; no match
  still raises honestly.

## [0.7.1] - 2026-12-09

### Fixed

- **`teacher drill-queue` crashed at the CLI level** (caught by
  scheduled-review run #5 on 2026-12-09, the first daily run after the
  v0.3.0 side-filter round): v0.3.0 changed `_review_with_cache` to
  return a 3-tuple and migrated seven commands off the old 2-tuple
  unpack — `cmd_drill_queue` was missed entirely, so every
  `drill-queue` invocation died with `ValueError: too many values to
  unpack (expected 2)` after the review finished.  v0.3.0–v0.7.0 all
  carried the break: the test suite covers the rendering layer
  (`queue_report`) but nothing went through `cli.main` for this
  command — a CLI-level regression test now closes that gap.
  `--player/--color` are also added to the drill-queue parser
  (completing the v0.3.0 intent: the opponent's weak moves must not
  land in your drill queue).

### Changed

- nightly-audit jobs' timeout raised 30 -> 60 minutes: the workflow has
  NEVER completed inside 30 minutes (Dec 7 run cancelled at the cap,
  Dec 8 run failed at it — fact-pool collection alone reviews ~24
  games before the 200-fact audit begins).

## [0.7.0] - 2026-12-08

### Added

- **the plan resurfaced inside a training session**: every
  `teacher drill` session now opens with one context line naming the
  batch's top verified cause (the same deterministic computation
  `teacher plan` leads with), and the drill prompts that exercise that
  cause carry a `[kind]` tag.  The context is printed only when at
  least one drill actually exercises the cause, and the kind comes
  from the same causal-fact machinery as the pattern report
  (`entry_causes` — extracted from `pattern_counts` so both surfaces
  can never disagree about what caused a move) — nothing is invented,
  and with no context the output is byte-identical to v0.6.0.

## [0.6.0] - 2026-12-08

### Added

- **branch/variation labeling (the designed sidelines semantics)**:
  `review --variations` reviews up to `--variations-limit` (default 8)
  PGN sideline lines per game (earliest branches first) with the same
  verified-explanation machinery as the mainline, via synthetic
  header-FEN games — escalation guard, mate guards and verified
  sentences all apply.  A sideline label describes the CANDIDATE move's
  quality in that position, never the player's record: summary,
  patterns, drill, accuracy, plan and trends stay mainline-only by
  contract.  Shared prefixes hit the analysis cache; unreviewable lines
  (impossible boards from malformed PGNs) are skipped with a printed
  reason.  `--format json` and `--jobs>1` honestly refuse
  `--variations`.
- `export --variations`: candidate labels as `(variation)` comments and
  NAG glyphs on the variation nodes (deduplicated per node; mainline
  comments unchanged).
- In-memory `AnalysisCache` gained a no-op `save()` so callers can hold
  one cache object across mainline + variation reviews.

## [0.5.0] - 2026-12-08

### Added

- **`teacher serve` — the localhost analysis board** (the one
  second-critique ask still open after v0.4.0): a browser surface over
  the same verified-explanation pipeline.  Click a piece, then a
  square — a legal move gets play-mode commentary and is applied; an
  illegal one gets a why-not explanation.  Every position shows best
  move, eval with the WDL draw rate, verified threats, and a hint
  button.  stdlib-only HTTP server (no new dependencies), self-contained
  responsive page shipped inside the wheel (pinned by test), engine
  behind a lock, invalid FENs refused before binding (400 with the
  reason), 127.0.0.1 by default.  Honest scope documented in
  KNOWN_LIMITS: single-user, session-only cache, no persistence;
  reviews/drills remain CLI commands.

## [0.4.0] - 2026-12-08

### Added

- **WDL-sourced win percentages**: every analysis enables
  `UCI_ShowWDL` (when the engine supports it) and the labeller reads
  the engine's own win/draw/loss estimate — the practical draw rate in
  fortress and opposite-colored-bishop endings is no longer hidden by
  the cp sigmoid.  Lines without wdl fall back to the Lichess sigmoid
  unchanged (mate lines stay exact 100/0).  Cache schema bumped to 3:
  old cp-only entries restart the cache once, deliberately, so sigmoid
  and WDL labels never mix inside one review.
- **WDL-saturation label guard**: in positions the engine rates as
  effectively decided, a forced mate can hide inside a 0.1% numeric
  drop (the greedy-queen-grab benchmark move 5...Bxd1?? read as
  "best" on raw WDL).  The verified mate fact now floors such labels
  into the block band — unless the mover was already being mated
  before the move, where "best" really was the best of forced losers.
- **Invalid-position guard**: `Engine.analyse` and `Engine.best_move`
  raise `ValueError` (with the position status) for kingless boards,
  impossible material or castling rights, before Stockfish can exit(1)
  on them — a probe for the WDL work found such FENs kill the engine
  with or without UCI_ShowWDL and poison any shared engine afterwards.
  The why-not / threats / hint / bestmove commands print
  "cannot answer: ..." and exit 1 instead of crashing.

### Fixed

- `KNOWN_LIMITS.md` corrected: `export` re-serializes the full game
  tree, so the user's own PGN sidelines survive annotation (now pinned
  by a test; the second critique's StringExporter claim was false).
  Review/accuracy remain mainline-only, as documented.

## [0.3.0] - 2026-12-08

### Added

- `--player NAME` / `--color white|black` on accuracy, patterns, drill,
  plan, summary, export, explorer and report: analyze one player's games
  (header match) and one side's moves only.  Before this, both sides'
  moves were averaged into every number and the OPPONENT's blunders
  could land in your drill queue.
- `--threads N`, `--hash MB`, `--depth D` on review and report: direct
  control of the engine hardware budget; `--depth` gives
  hardware-independent labels (the cache key carries the depth).
- Drill grading evaluates a non-best answer by its own quick eval
  (DRILL_CHECK_TIME_S) and accepts alternatives that stay inside the
  "good" win% band — a second mate-in-2 or an equally winning trade is
  no longer "wrong".
- Hints 1 and 2 are now derived from the engine's best move via the
  shared causality rule (they describe the motif the engine would
  exploit, with the static pick as honest fallback); one engine call
  backs all three levels.
- Bundled CC0 Lichess chess-openings tables (~3.7k named lines,
  teacher/data/openings/) with longest-prefix matching; the built-in
  52-line BOOK remains the fallback when the data files are absent.
- `threats` says "You are in check: address the check first" instead of
  null-moving out of a check.

### Fixed

- `review --jobs N` on a single-game PGN crashed ("engine not started")
  — the sequential path now enters the engine context like the workers
  do; worker caches are returned from tasks instead of mutated through
  a shared list.
- play-mode comments misused `f.side == player` for dangers (a player's
  own mating threat was reported as a danger to them) — now the
  documented `is_danger_for()` per-kind rule.
- why-not quotes only causally relevant dangers (the shared
  fact_is_causal rule) instead of the top static dangers on the board.
- Grammar: "a inaccuracy" → "an inaccuracy"; the hanging template
  pluralizes ("1 piece" / "2 pieces", both defender and attacker
  slots); MISSED_HANGING carries its period (no more run-on sentences);
  material_balance on an equal board reads "level in material" instead
  of "down 0 points of material".
- explain.py copy-paste stutter (`shown = refutation.moves[:6]` twice).
- Stale comments: config.py claimed placeholder 5/10/20/30 thresholds
  (they are Lichess-aligned 3/5/10/15) and described mobility_gain as
  attacked squares (the comment, not the code, was wrong).

## [0.2.3] - 2026-12-07

### Added

- `--review-time SECONDS` on every whole-game command (review, report,
  patterns, drill, accuracy, plan, summary): the per-position engine
  budget is user-controlled; the default stays 0.4 s
  (`teacher/config.py`).  The analysis-cache key carries the budget, so
  a deep review never silently reuses shallow cached entries
  (`tests/test_review_time.py` proves it end to end through the CLI).
- `report --adaptive` (the opt-in experimental time-tripling previously
  available only on `review`).
- Every generated report states its analysis depth ("Analysis depth:
  0.4 s per position · adaptive on …") — the honesty line answering the
  external critique that shallow searches can misclassify moves.
- README "Analysis depth and label agreement" (the real calibration
  numbers: 16/22 exact vs 3.0 s gold on the hardest positions, all 5
  blunders held, adjacent-band flips only), "Privacy and engine
  provenance" (exact network inventory, official Stockfish sources,
  checksum guidance); docs/KNOWN_LIMITS.md "Time budget and label
  agreement".

### Fixed

- CHANGELOG headers: the 0.2.0-0.2.2 releases shipped while this file
  still said "draft for v0.1.1".

## [Unreleased]

Content below shipped across v0.2.0-v0.2.2 (see PROGRESS.md for the
per-commit mapping); retained verbatim per the no-rewrite doctrine.

### Added

- Round 1 (trust round, 2026-12-05): cache keys carry the engine's UCI
  identity plus a schema version, and on-disk caches from any other
  schema are ignored (`teacher/cache.py`, `teacher/filecache.py`);
  label thresholds aligned with Lichess's published judgement cutoffs —
  inaccuracy >= 5, mistake >= 10, blunder >= 15 win%-points (`Advice.scala`,
  quoted verbatim in `teacher/config.py`); guard re-check radius 10 -> 2
  win%-points to fit the tighter boundary spacing; the tactical-detector
  randomized cross-check runs as a named CI gate step; the macOS job
  keeps `macos-latest` (macos-13 is retired) and gains `timeout-minutes:
  30`.
- Eval-instability guard (`teacher/guard.py`): borderline mistake/blunder
  labels are re-checked at DEEP_TIME_S (3 s); deeper search wins, no
  threshold values changed, escalation counts logged.
- Independent detector cross-check in CI
  (`tests/test_detector_crosscheck.py`): 300 seeded random games, every
  legal move, brute-force checkers on a separate code path.
- `scripts/threshold_report.py`: label counts under current and +/-5-point
  thresholds with the Lichess definition quoted from source.
- `teacher doctor` (install diagnosis, exit 1 with fix message when
  Stockfish is missing) and `teacher --version`; `python -m teacher` works;
  version single-sourced in `teacher/__init__.py`.
- CI packaging policy + repo guard: sdist/wheel must not contain `.env`,
  `*.db`, `*.pb.gz`, wheels or `weights/`; sdist must include LICENSE; no
  tracked file over 1 MB or matching the banned patterns.
- README: "How explanations are verified" + "Known limitations" sections;
  a test re-checks the README sample labels against the tool's real output.
- `RELEASE_NOTES_v0.1.1.md` (draft).
- `teacher import <lichess|chesscom> <user>`: fetch recent games as PGN —
  the only network-touching step, explicitly opt-in; save_pgn refuses to
  write unparsable downloads.  Live-tested against lichess.
- `teacher patterns games.pgn`: cross-game verified pattern report —
  recurring Fact-kind causes behind weak moves, each with a replayable FEN
  example (live-tested: 10 distinct causes over 2 imported games).
- `teacher drill games.pgn`: replays YOUR weak positions from a reviewed
  PGN; you find the engine's improvement; verified explanation on a miss.
  Session IO is injected, so tests run headless.
- `teacher accuracy games.pgn`: Lichess-formula accuracy score (constants
  quoted verbatim from lila AccuracyPercent.scala; comparable to
  lichess.org reports).
- `teacher plan games.pgn`: 15-minute training plan sequenced from the
  review data only — accuracy baseline, top verified patterns with FEN
  examples, own drill queue, focused game; minutes always sum to 15.
- `teacher report games.pgn -o report.html`: static, self-contained,
  responsive HTML report (summary cards, verified patterns, per-game
  accuracy, full per-move table); deterministic output, all data
  html-escaped.
- lc0 v0.32.1 rebuild procedure fixed (pip meson/ninja + PATH export);
  the 3 Maia tests now run locally instead of skipping.
- `teacher summary games.pgn`: one-page overview across all games —
  label counts, overall accuracy, weakest/best game, top verified causes
  with a replayable example; deterministic, builds only on review data.
- `.github/workflows/schedule.yml` + `scripts/scheduled_review.py` +
  `teacher/automation.py`: a REAL scheduled review — GitHub's cron runs
  the offline review daily and posts one issue with summary, patterns
  and run-over-run trends (previous snapshot rotated through the
  Actions cache); `TEACHER_NO_POST=1` gives a local dry-run; structural
  tests pin cron/dispatch/issue-permission/cache.
- `teacher drill-queue games.pgn`: the actionable queue without the
  interactive session — top positions with FENs, played vs engine best
  and the verified cause (default labels missed_mate,blunder).  The
  scheduled issue now embeds this queue, plus the all-time drill
  progress when a drill_stats.json lives in the state directory.
- `teacher trends`: per-opening accuracy comparison (shared openings
  old -> new; new openings listed honestly as new).
- `teacher play --stats play_stats.json`: every finished game is
  appended to a small JSON file and the all-time record per opponent is
  printed (win/loss/draw, points %).
- `teacher drill --labels missed_mate` (and `walked_into_mate`): the
  review's verifiable mate flags are now first-class drill targets —
  drill the mates you missed or the walks into mate, not just blunders;
  flag+label combinations never duplicate a position.
- `teacher bestmove "<fen>"`: one-shot answer for a single position —
  best move, eval from White's view (cp or mate N), search depth; no
  PGN, no files.
- `teacher report`: every game section now names the opening + ECO code
  (same built-in table as `teacher openings`).
- `teacher openings games.pgn`: opening detection for every game from a
  built-in ECO table (~50 well-known sequences, longest-prefix match) —
  no engine, no network; each line names the opening, the ECO code and
  the exact deviation point ("left book at 3.a6"); the summary command
  gained an openings line too. Unknown sequences are reported as "not
  in the built-in table" instead of guessed.
- `teacher trends old.pgn new.pgn`: batch-over-batch comparison —
  accuracy, weak moves per 100, blunders per 100, and per-cause counts
  old -> new; the summary/training feedback loop is now closed.
- `teacher export games.pgn -o annotated.pgn`: writes the reviewed games
  back as standard annotated PGN — standard glyphs (?! inaccuracy,
  ? mistake, ?? blunder) and the verified explanation block as comments
  on weak moves; round-trip-parsed in tests, headers preserved, moves
  unchanged (importable into any GUI).
- `--cache analysis.json` on review/patterns/drill/accuracy/report/plan:
  a persistent JSON analysis cache (FileAnalysisCache) — re-reviewing the
  same games makes zero engine calls the second time (regression-tested
  with a counting engine wrapper: 0 analyse calls, identical labels);
  corrupt cache files behave as empty.
- `teacher import ... --since DAYS`: only recent games (lichess `since=`
  epoch-ms, month-granular archive cutoff for chess.com); URL construction
  tested without network via a patched transport.
- `teacher drill ... --stats drill_stats.json`: per-position solve rates
  merged across sessions (solved/asked/skipped), all-time summary with
  the weakest positions printed at the end; corrupt stats files never
  break a session.
- Release readiness: fixed the dynamic-version packaging blocker (the
  wheel built as 0.0.0 because pyproject lacked
  `[tool.setuptools.dynamic]`; now resolves `teacher.__version__` = 0.1.1,
  regression-tested in tests/test_packaging.py), added README
  long_description metadata (twine check now warning-free), per-move
  lichess analysis deep-links in the HTML report, finalized
  RELEASE_NOTES_v0.1.1.md and added docs/RELEASE_CHECKLIST.md with the
  exact publish steps.

### Changed

- Corrected the Immortal Game claim: 18.Bd6 is not a forced mate (Stockfish
  16, 25 s, depth 33: Bd6 +0.23 vs best Re1 +3.87); the tool labels moves
  by engine evaluation. The wrong "forced mate in 6 / horizon limit"
  wording was removed from README, benchmark comments and annotated in
  PROGRESS.md.
- `scripts/benchmark_review.py` runs the eval-instability guard and prints
  per-game escalation counts.

### Removed

- Stray `.env` from the repository (content was a local sandbox path, not
  a secret); `.gitignore` now covers `.env`, `.env.*`, `*.db`.

## [0.1.0] - 2026-12-03

First public release.

### Added

- Full-game review (`teacher review game.pgn`): every move labelled
  (best / good / inaccuracy / mistake / blunder) with win%-loss numbers,
  plus a "What happened / Why it matters / Better" block for weak moves.
  Every sentence is rendered from verified facts — the project never
  free-forms chess claims.
- Deterministic explanation system: feature detectors produce `Fact`
  objects whose data can be replayed on the board; `templates.py` renders
  them.  Tactical detectors (hanging, fork, pin, skewer, discovered
  attack, mate in 1, mate threat, trapped, material change/balance,
  back-rank, pawn shield, open files, passed/isolated/doubled pawns).
- Positional reasons for quiet moves: eight pure detectors (development,
  castling + pawn shield, pawn lever, outpost, open/semi-open rook file,
  mobility gain, passed-pawn push, king activity) fill the "Better:"
  sentence when no tactical reason applies; at most two reasons, fixed
  priority order, byte-stable fallback to the engine evaluation.
- Missed-opportunity wording: when the played move was not best and the
  best move mates or wins hanging material, "What happened" starts with
  "You missed that ..." (capped at two facts).
- Follow-up questions: `teacher why-not <fen> <move>` (including verified
  explanations of illegal moves and the asked move's own positional
  facts), `teacher threats <fen>`, `teacher hint <fen> 1..3`.
- Play mode: strength-limited full-strength Stockfish (UCI_Elo) or
  Maia (1100–1900) via lc0 with `go nodes 1` search disabled and
  sha256-verified weights.
- Benchmarks: 20 hand-verified fact positions, 8 famous games through the
  review path with hand-adjudicated label/flag expectations, a
  fast-vs-deep label calibration report, and a positional-detector
  coverage report.
- Packaging: wheel + sdist, `teacher` console entry point, CI on
  Ubuntu (Python 3.11/3.12, engine suite), macOS and Windows
  (pure/packaging suite), clean-venv import test.

## [0.1.2] (2026-12-06, master round)

### Added
- P6.1 claim verifier (`scripts/verify_claims.py`): reviews the benchmark
  games plus 30 seeded random games and re-derives EVERY printed Fact with
  independent probes from the stored FEN; prints "unverifiable facts: N"
  (target 0); wired as a CI job on a smaller sample.
- Round 1 trust work: cache keys carry engine identity + schema version
  (pre-schema caches ignored); label thresholds aligned with Lichess's
  published judgement cutoffs (5/10/15 win%-points, source quoted in
  config.py); tactical-detector cross-check as a named CI gate; macOS job
  on `macos-latest` with `timeout-minutes: 30`.
- P0 hygiene gate (no tracked download//tmp/ artifacts, no bare-UUID
  commit subjects) + CONTRIBUTING.md "Gates and why".
- P2 pipeline fixes: the Better move is ALWAYS re-derived from the deep
  line after an escalation; one shared per-position time budget in
  adaptive mode; ONE shared persistent cache across the scheduled run;
  header-only PGNs and empty accuracy inputs give messages instead of
  crashes; material_change evidence leads with the played move and stores
  the replay FEN; the calibration benchmark re-checks every label with
  the guard off.
- P3 cross-check extended to ALL tactical detectors (mate_in_1,
  mate_threat, trapped, back_rank_weakness) + 7 adversarial scenario
  tests — zero disagreements, no detector changes needed.
- P4 engagement round: game headline (documented deterministic selection,
  honest no-moment case), stake levels from verified win%, pattern arc
  gated at >=3 games and >=3 occurrences, plan cold open, issue body
  leads with the drill queue (issue title unchanged), coach-tone guards.
- P5 HTML report: inline chess.svg diagram of each game's headline
  moment, verified-fact footnotes with replayable FENs, player names
  rendered (always escaped).

### Changed
- Mobility wording says "attacked squares" (the fact computes
  attacks_mask minus own pieces, never legal mobility).
- Label thresholds moved from placeholders (5/10/20/30) to the Lichess
  values — weak-move counts grow accordingly; distribution evidence in
  PROGRESS.md.

### Fixed
- Pinned-piece and shared-time-budget pipeline defects from the external
  audit (see PROGRESS.md "P2"); caches from one engine build can no
  longer be served to another (B2).

## [0.2.1] (2026-12-07, verdict-remediation round)

### Fixed
- mobility_gain counts LEGAL destination squares for the mover (the
  after-count is generated with the turn flipped back to the mover, so
  pins and checks constrain it), replacing the geometric attack-square
  count; the sentence says "legal squares"; new facts carry
  data.metric=legal and stored entries without the field keep the
  attack-based re-derivation (external verdict item 1).
- The outpost detector models the enemy pawn's file-advance path instead
  of rejecting the outpost whenever ANY adjacent-file pawn stands beyond
  the square; the sentence states the detector's criteria ("attacks now"
  / "clear advance path", the path including the attack square); pawn
  captures stay unmodeled and documented (external verdict item 2).
- The castling sentence states the pawn count on the king's three files
  instead of implying shelter quality; "positional facts describe, they
  do not evaluate" documented (external verdict item 3).
- docs/competitive-analysis.md: the reminder contradiction resolved
  (automated delivery via the GitHub cron issue = implemented; native
  reminders = absent) and the differentiator rewritten as "auditable by
  design; reproducible != strategically validated" (external verdict
  item 7).
- docs/COVERAGE.md: the 60-game before/after pair is retracted as
  performance evidence in three kept-apart distinctions (observed result
  / evidence quality / conclusion); the original numbers stay in the
  file as a historical record marked INVALID for conclusions.
- Full-block "Better:" reason percentages now use largest-remainder
  rounding and sum to exactly 100.0 (the old independent rounding could
  print 101%).

### Added
- All 15 proposed positional cases individually resolved and imported
  into CI: tests/reviewed_positional_cases.json (generated and validated
  by scripts/make_reviewed_cases.py) with per-case decisions and notes,
  imported by tests/test_reviewed_positional_cases.py with a guard that
  a non-approved case can never reach CI; docs/POSITIONAL_REVIEW.md
  marked RESOLVED per case (external verdict item 4).
- Stratified coverage benchmark (scripts/benchmark_stratified.py): games
  sampled per Elo tier across the length distribution of the committed
  corpus, per-phase detector firing rates, largest-remainder percentages.
- publish-release.yml: dispatch-only workflow that publishes the DRAFT
  release created by release.yml, so releasing no longer requires a
  stored personal-access token.
- APPROVALS.md: the maintainer-approval decision log (owner approvals
  A1-A4 with their conditions).

### Documentation
- The cross-check boundary stated explicitly: the 355k-check agreement
  proves implementation consistency, NOT strategic correctness,
  usefulness, causality or edge coverage (crosscheck docstring +
  docs/KNOWN_LIMITS.md).

## [0.2.0] (2026-12-06, super round)

### Added
- S1 independent verification: verify_claims fully re-derives every Fact
  kind (no "partial" kinds); engine-as-oracle audit (nightly); the
  registry meta-test (tests/test_fact_registry.py) proving every Fact
  kind has a template, a checker/verifier branch, an adversarial
  exercise and a Black-mirror case; docs/POSITIONAL_REVIEW.md lists the
  15 unreviewed positional cases as PENDING HUMAN REVIEW.
- S2 real-game coverage benchmark: 120-game Lichess corpus (CC0, mixed
  ratings, documented in tests/data/README.md);
  scripts/benchmark_coverage.py prints the coverage table nightly.
- S3 six structure detectors (trade_quality, pawn_structure_change,
  pin_change, rook_on_seventh, doubled_rooks, long_diagonal_bishop) with
  exact docstring definitions, independent checkers, adversarial + Black
  mirror tests, templates, verifier branches and registry entries.
- S5 release machinery: tag-triggered draft-release workflow (built-in
  gh + GITHUB_TOKEN only), dependabot (actions + pip weekly), pyproject
  metadata (license, classifiers, URLs), twine check in the packaging
  job, docs/USER_GUIDE.md, docs/ARCHITECTURE.md, docs/KNOWN_LIMITS.md.
- Nightly audit workflow (oracle audit + coverage benchmark) — report
  jobs, not gates.

### Changed
- Every CI workflow install now carries the same chess constraint as the
  package (chess>=1.10,<2.0) — installing chess directly bypassed the
  pin and pulled 2.0.0.
