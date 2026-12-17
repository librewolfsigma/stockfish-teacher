# stockfish-teacher

[![CI](https://github.com/librewolfsigma/stockfish-teacher/actions/workflows/ci.yml/badge.svg)](https://github.com/librewolfsigma/stockfish-teacher/actions/workflows/ci.yml)

A chess teaching tool in Python. It reviews games with a full-strength
[Stockfish](https://stockfishchess.org/) engine and explains every move in
plain human language: why it was good, bad, or best — and answers follow-up
questions like "why not Nf3?".

Runs **fully offline**. No LLM, no internet inside the product: every
sentence is assembled from templates filled with *verified facts* (each fact
carries a move sequence that can be replayed to prove it).

Release-ready: the 0.8.0 sdist + wheel build with the correct version,
pass `twine check` with no warnings, and install cleanly into a fresh venv —
publish steps in [`docs/RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md).

## How it works

- **Stockfish** is an external, unmodified engine process (UCI). Python only
  sends commands and reads results, so Python speed never affects strength.
- **python-chess** provides all chess rules (attacks, pins, checkmate...);
  the project never invents chess logic.
- Feature detectors produce `Fact` objects (hanging piece, fork, pin,
  skewer, discovered attack, mate threat, back-rank weakness, pawn
  structure, plus eight positional detectors for quiet moves).
  `explain.py` turns facts + engine lines into text via `templates.py`.
  No free-form generation.

## Install

### 1. The Python package

From a virtual environment (recommended), which also installs the `teacher`
command:

Linux / macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install .          # installs the package + its dependencies
```

Windows PowerShell:

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
pip install .
```

For development (editable install + test runner):

```bash
git clone https://github.com/librewolfsigma/stockfish-teacher.git
cd stockfish-teacher
pip install -e ".[dev]"
```

### 2. The Stockfish engine

The tool needs the Stockfish binary on your machine (one per platform):

| Platform    | Easiest install                                                    |
| ----------- | ------------------------------------------------------------------ |
| Ubuntu      | `sudo apt-get install stockfish`                                   |
| macOS       | `brew install stockfish`                                           |
| Windows     | download the official Windows build from <https://stockfishchess.org/download/>, extract the zip, e.g. `Expand-Archive stockfish-windows-x86-64-avx2.zip` |
| any         | or build/download from <https://stockfishchess.org/download/>      |

The binary is located in this order:

1. `STOCKFISH_PATH` environment variable (absolute path to the binary),
2. `stockfish` on your `PATH`,
3. otherwise it fails with a clear message pointing to
   <https://stockfishchess.org/download/>.

Linux/macOS example: `export STOCKFISH_PATH=/opt/stockfish/stockfish`
Windows PowerShell example: `$env:STOCKFISH_PATH = "C:\stockfish\stockfish.exe"`

## Quick start — review your first game

Use the shipped example (`examples/sample.pgn`) and run (either the
installed command or the module form):

```bash
teacher review examples/sample.pgn
# or, without installing:  python -m teacher.cli review examples/sample.pgn
```

Real output of that exact game:

```text
Move 1. e4 (book)

Move 1... e5 (book)

Move 2. Bc4 (book)

Move 2... Nc6 (book)

Move 3. Qh5 (good)

Move 3... Nf6?? (blunder)
What happened: After this move White has a forced mate (mate in 1). Your pawn on f7 is pinned against the king by the piece on h5.
Why it matters: after 4. Qxf7# your win chance falls from 52% to 0%; You lose 1 point of material (a pawn); Where this leaves you: clearly worse.
Better: g6 because it stops Qxf7#

Move 4. Qxf7# (forced)
```

(The decisive labels are stable on any Stockfish build: Nf6?? is the
blunder that allows Qxf7#, and Qxf7# itself is `forced` -- every
alternative forfeits the mate, so the W8 taxonomy gives it the
no-credit badge.  The opening moves are `book` because the bundled
Lichess opening table recognizes them; the full badge vocabulary --
brilliant !!, great !, best, excellent, good, book, forced, miss,
tricky !?, inaccuracy ?!, mistake ?, blunder ?? -- is documented in
docs/TAXONOMY.md with the exact rules.  The quiet moves sit from best
to inaccuracy: since the Lichess-aligned thresholds (round 1, item
B3) an inaccuracy starts at a 5 win%-point loss, so quiet developments
near that line flip by engine build; the block above is one captured
run, engine and time noted in the repo's capture script.  Since v0.4.0
the win chances come from the engine's own WDL estimate where the
build offers it (UCI_ShowWDL), so fortress and opposite-bishop endings
no longer look "70% winning" on a +2 cp line — the engine's draw rate
is on the record instead; older cache lines and engines without the
option keep the Lichess sigmoid.)

## Usage

```bash
teacher review game.pgn          # label every move, explain mistakes
teacher review game.pgn --variations # + PGN sidelines as candidate-quality labels
teacher review game.pgn --adaptive   # experimental: more time on tactical positions
teacher why-not <fen> <move>     # "why is Nf3 not best here?"
teacher threats <fen>            # what does the opponent threaten?
teacher hint <fen> 1             # 1 = theme, 2 = piece, 3 = move
teacher play                     # play a weakened engine (separate instance)
teacher play --opponent maia     # play Maia-1500 (human-like, needs lc0)
teacher import lichess <user>    # fetch recent games as PGN (the ONLY online step)
teacher patterns games.pgn       # recurring verified causes behind weak moves
teacher drill games.pgn --labels missed_mate  # drill the mates you missed
teacher drill-queue games.pgn    # top positions to replay today (FENs, no interactivity)
# drill sessions resurface the plan's teaching idea: the batch's top verified
# cause is printed once at session start, and the drills exercising it are tagged
teacher confidence               # the 80% confidence floor: per-kind audit rates, needs-fix playbook (exit 1 below floor)
teacher play --opponent maia --stats play_stats.json  # track your all-time record
teacher bestmove "<fen>"         # one-shot: engine best move + eval for one position
teacher uci                      # UCI protocol mode — chess GUIs plug in like any engine
teacher serve                    # interactive analysis board in your browser (localhost)
teacher serve --fen "<fen>" --port 8080  # start the board from any position
teacher accuracy games.pgn       # Lichess-formula accuracy score
teacher plan games.pgn           # 15-minute training plan from the review data
teacher summary games.pgn        # one-page overview: labels, accuracy, weakest game
teacher export games.pgn -o annotated.pgn  # reviewed games as annotated PGN (?!/?? + comments)
teacher openings games.pgn       # opening of every game from the bundled ECO tables (~3.7k lines, CC0; no engine)
teacher trends last_month.pgn this_month.pgn  # are you improving? accuracy/rates/causes
teacher report games.pgn -o out.html  # self-contained HTML report with an interactive step-through board
teacher report games.pgn -o out.html --explorer  # + baked-in human-move shares (Lichess explorer; fails open offline)
teacher explorer games.pgn --ratings 1400  # what humans at that rating play in your weak-move positions
teacher doctor                   # diagnose the installation (engines, weights, versions)
teacher --version                # print the package version
```

(All commands also work as `python -m teacher.cli ...`.)

`teacher serve` opens an interactive analysis board in your browser
(127.0.0.1 by default — a local single-user tool, not a network
service): click a piece, then a square.  A legal move gets the same
verified play-mode commentary the CLI gives and is applied to the
board; an illegal one gets a why-not explanation instead of being
rejected silently.  Every position shows the engine's best move, eval
(with the v0.4.0 WDL draw rate), verified threats, and hints are one
button away.  The page is self-contained (no external fonts, scripts
or images), positions live in the tab, and reviews/drills stay CLI
commands — the board is for exploring, not for batch work.

### Use the teacher inside a chess GUI

`teacher uci` speaks the UCI protocol, so GUIs treat it like any engine:
in **En Croissant**, **Arena**, **Cute Chess** or **Banksia**, add an
engine whose path is the `teacher` executable with argument `uci` (or
`python -m teacher uci`) and start analysing — the GUI sends
`position`/`go`, the teacher answers `bestmove`.  Two honest limits of
the v1 adapter: the search loop is synchronous, so `stop` takes effect
at move boundaries and `go infinite` is capped at 5 s per move; clock
budgets (`wtime`/`btime`) read the side to move's clock and assume ~20
more moves per side.  The engine behind it is your real Stockfish —
the teacher is the adapter, not a weaker search.

`import` is the only command that touches the network (public Lichess /
Chess.com APIs, no token); everything else runs fully offline on the PGN
file it produces.  The one exception is the OPTIONAL human-move panel:
`teacher explorer` / `report --explorer` queries the free Lichess
explorer (no token) and fails open — offline you get an honest note and
the full report without it.  Chess.com sits behind Cloudflare and may challenge
non-browser clients — `lichess` is the reliable source.  A typical loop:

```bash
teacher import lichess <user> --games 20
teacher summary imported_games.pgn    # one page: what happened across the batch
teacher openings imported_games.pgn   # which openings you actually played
teacher patterns imported_games.pgn   # what keeps going wrong (with FEN evidence)
teacher drill imported_games.pgn      # replay those mistakes
teacher plan imported_games.pgn       # today's 15-minute plan, from your data
teacher export imported_games.pgn -o annotated.pgn  # annotations into any GUI
teacher trends last_month.pgn imported_games.pgn    # is the training working?
teacher report imported_games.pgn -o report.html   # open in any browser
teacher accuracy imported_games.pgn   # score comparable to lichess.org
```

Scheduled reviews (the real cron): this repo ships
`.github/workflows/schedule.yml` — GitHub runs it daily, reviews the
configured account's recent games, and creates/updates ONE issue
("Scheduled teacher review") with summary, patterns, and trends vs the
previous run.  Configure with repo variables `TEACHER_SITE`,
`TEACHER_USER`, `TEACHER_GAMES` (defaults: lichess / thibault / 10);
start manually from the Actions tab ("Run workflow").  Local dry-run:

```bash
TEACHER_NO_POST=1 TEACHER_USER=you python scripts/scheduled_review.py
```

Three conveniences for repeated use:

- `--cache analysis.json` (review, patterns, drill, accuracy, report,
  plan, summary, export): analyses are stored in a JSON file keyed by
  position + settings, so re-running on the same games costs **zero
  engine time** the second time. A corrupt cache file is treated as
  empty — it can never break a review.
- `teacher import ... --since 30` — only games from the last 30 days
  (exact via lichess `since=`, month-granular for chess.com archives).
- `teacher drill ... --stats drill_stats.json` — solve rates per position
  are merged across sessions and each session ends with an all-time
  summary naming your weakest positions.

Follow-up questions work too — real output of
`teacher why-not "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4" Nf3`
(Scholar's setup, black to move, asking about Nf3):

```text
Nf3 would be a blunder: your win chance falls from 100% to 3%. Nf3: it develops the knight from g1. Stockfish answers 4...Nxh5 5. Nc3 Nf4 6. d4. White threatens mate in one with Qxf7# (if you do nothing). Your pawn on e4 is attacked by the piece on f6 and is undefended. You lose 9 points of material (a queen). You had a forced mate in 1 and would let it slip. Better: Qxf7# because it mates in one (Qxf7#)
```

Whose mistakes, how deep, whose hardware — three groups of flags every
stats-bearing command accepts:

```bash
teacher accuracy games.pgn --player you --color white   # YOUR moves only
teacher drill games.pgn --color black                   # never drill the opponent's blunders
teacher report games.pgn --player you -o mine.html      # filter games by header name
teacher review games.pgn --threads 4 --hash 512         # engine hardware budget
teacher review games.pgn --depth 18                     # fixed depth instead of wall-clock (hardware-independent labels; deeper = slower)
teacher report games.pgn --review-time 2                # deeper wall-clock budget (see "Analysis depth")
```

## Play against Maia (optional, human-like opponent)

[Maia](https://github.com/CSSLab/maia-chess) is a neural network trained on
human games: with its search disabled (`go nodes 1`, per the Maia project's
own instructions) it plays the move a human at the target rating would most
likely make. It needs the [lc0](https://lczero.org/play/download/) binary
plus the weights file:

```bash
./scripts/download_maia.sh 1500        # downloads weights/maia-1500.pb.gz (~1.3 MB)
export LC0_PATH=/path/to/lc0           # or put lc0 on your PATH
teacher play --opponent maia --elo 1500
```

Move quality and per-move comments still come from the full-strength
Stockfish instance — the Maia process never analyses. Other ratings
(1100–1900) work the same way: `./scripts/download_maia.sh 1900` and
`--elo 1900`. If lc0 was built in a conda env, you may also need
`export LD_LIBRARY_PATH=/path/to/env/lib`.

## How explanations are verified

Every sentence the tool prints is assembled from a *verified Fact*: a fact
carries the board squares and (where applicable) the move sequence that a
checker can replay to prove the claim — nothing is free-form text.  The
eight positional detectors for quiet moves are cross-checked in CI against
independent brute-force re-implementations on 300 seeded random games
(`tests/test_detector_crosscheck.py`), and move labels are anchored to the
engine's own win-percentage numbers, which are quoted in the output.  The
review benchmark (`scripts/benchmark_review.py`) runs eight famous games
through the full product path with hand-adjudicated expectations.  The
claim verifier (`scripts/verify_claims.py`, also a CI job) goes one step
further: it replays every printed Fact from its stored FEN and re-derives
the claim with independent probes — its report ends in "unverifiable
facts: N" with target 0.

### Analysis depth and label agreement

The default review budget is 0.4 s per position (`teacher/config.py`,
`REVIEW_TIME_S`) — fast enough to review a game in seconds, shallow
enough that hard positions deserve caution.  The honest numbers, from
the calibration benchmark (`scripts/benchmark_calibration.py`): on the
22 hardest tactical positions of the benchmark set, 0.4 s labels matched
3.0 s labels exactly in 16/22 cases, **all 5 blunders held**, and every
disagreement was an adjacent-band flip at the inaccuracy/good boundary —
no missed blunders, no invented ones.  Borderline weak-move labels are
additionally re-checked at 3 s by the eval-instability guard.

For deciding moments, raise the budget: every whole-game command accepts
`--review-time SECONDS` (e.g. `teacher report games.pgn --review-time 2`;
the cache key carries the budget, so deep and shallow analyses never
mix), and `review --adaptive` / `report --adaptive` (opt-in,
experimental) triples the time on tactically loaded positions.  Every
generated report states the exact depth its labels were computed at.
Treat the review as a chess-learning assistant, not an unquestionable
authority — that is a design statement, not modesty.

## Privacy and engine provenance

- **Network**: `teacher import` is the only command that must go online
  (public Lichess/chess.com game archives, read-only GETs by username);
  `report --explorer` / `teacher explorer` optionally query the free
  Lichess explorer for human-move shares and fail open offline.  Nothing
  else contacts the network: no telemetry, no accounts, no game uploads.
- **The engine is never bundled.**  Stockfish is an external, unmodified
  UCI process you install yourself (`teacher doctor` tells you exactly
  what is missing).  Download it only from the official releases
  (stockfishchess.org/download or the official-stockfish GitHub releases)
  and verify the checksum of the binary you unpack; `teacher doctor`
  prints the engine identity the tool found, so you can compare it
  against what you installed.

## Known limitations

- **The weak-move labels are Lichess-aligned; the two tiers below the
  published line remain ours.**  Since round 1 (item B3) `teacher/config.py`
  judges the same win% formula exactly where Lichess does — 5/10/15
  win%-point drops for inaccuracy/mistake/blunder (`lichess-org/lila`,
  `modules/tree/src/main/Advice.scala`, `winningChanceJudgements = List(.3
  -> Blunder, .2 -> Mistake, .1 -> Inaccuracy)` on the [-1,1]
  winning-chances scale from `lichess-org/scalachess`,
  `core/src/main/scala/eval.scala`; 0.1/0.2/0.3 chance drops are 5/10/15
  points on the 0-100 win% scale).  The "best" (<3 win%) and "good"
  (<5 win%) tiers are this project's teaching vocabulary below Lichess's
  own inaccuracy line; the split at 3 win% is the one remaining arbitrary
  boundary, documented in config.py.  Compared to the old placeholder
  ladder (5/10/20/30) the labels are more sensitive — blunders start at a
  15-point loss instead of 30 — so drill queues and weak-move counts grow;
  the before/after distribution on 12 seeded games is pasted in
  PROGRESS.md ("Round 1").
- **A brilliancy that wins against a human defence but is not engine-best
  is labelled by the engine's evaluation.**  Example: the Immortal Game's
  18.Bd6!! — Stockfish 16 (25 s, depth 33) scores it +0.23 while the best
  move Re1 scores +3.87, so the tool labels it by that loss, not by its
  historical fame (an earlier "forced mate in 6 that the engine misses"
  reading was wrong and has been removed).
- **Labels depend on the engine and the analysis time.**  Reviews run at
  0.4 s per position; borderline mistake/blunder labels are re-checked at
  3 s (the eval-instability guard), but a different Stockfish version or
  hardware can shift individual labels.  Raise the budget with
  `--review-time` (see "Analysis depth and label agreement" above).
- **Maia play on Windows is untested** (lc0 Windows builds exist but the
  CI matrix has no lc0 job outside Ubuntu; the Windows CI job covers the
  pure-logic subset).

## Development

```bash
python -m pytest          # from the project root
```

Engine-backed tests skip cleanly when no Stockfish is available, and the
Maia tests need lc0 + weights. Benchmarks live in `scripts/`:

- `benchmark_facts.py` — 20 hand-verified positions through the detectors,
- `benchmark_review.py` — 8 famous games through the review path,
- `benchmark_calibration.py` — fast labels vs a deeper search,
- `benchmark_positional_coverage.py` — which detectors fire on real games,
- `threshold_report.py` — label counts under our thresholds and +/-5-point
  variants, with the Lichess comparison quoted from source,
- `gen_unreviewed_cases.py` — regenerates the UNREVIEWED positional case
  proposals (`tests/unreviewed_positional_cases.json`, not run by CI).

`teacher doctor` diagnoses an installation in one command.  See
`PROGRESS.md` for milestone status and real test output.
