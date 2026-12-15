# Release notes — v0.8.0

**stockfish-teacher 0.8.0** — the coaching round. Everything in this
release was built against the maintainer directive *"make our app THE
best coach in the entire world"*, under the project's one hard rule:
every sentence the coach says renders a replayable, engine-verified
Fact.  Full suite: 718 passed, 4 skipped.  All claims below the 80%
measured-confidence floor are refused by the tool itself.

## What's new

### The habit loop (spaced repetition)
- **`teacher due`** — an SM-2-lite retention schedule on every drill
  (ladder 1 → 6 → interval×ease; a miss resets and costs one ease step;
  skips move nothing).  The schedule knows which positions you are about
  to forget and lists today's review set, engine-free.
- **`teacher plan --stats`** leads with the due-drill block — the total
  stays 15 minutes, and schedule changes never touch a drill's verified
  content.
- **The coach remembers**: drill stats record when drills happened
  (`last_played` + a ten-date history, real answers only), and repeat
  causes quote it: "drilled on 2026-12-03 and 2026-12-07: the drill did
  not hold."

### Depth: what to actually practice
- **`teacher repertoire <pgn>`** — your most-played NAMED lines, and the
  positions inside each where YOUR eval collapsed (FEN + replay line +
  published win% delta on every claim).
- **`teacher deviations <pgn>`** — fires on the move where your eval
  collapsed (engine-judged, not book-judged), quoting the win% delta.
- **`teacher opponents <pgn>`** — the setups opponents bring against
  you, the defenses they choose (bundled ECO tables), and where they
  crack.  A setup seen in fewer than 3 distinct games is never called a
  pattern.
- **`teacher endgame <pgn> --syzygy DIR`** — probes every ≤7-men
  position against local Syzygy tablebases, publishing the absolute WDL
  verdict beside the engine's win% wherever the two disagree.
- **`teacher drift <pgn>`** — convert/defend drills from games where a
  decisive eval drifted: the winning technique that failed, the
  draw-necessary defense that held.
- **`teacher goals <pgn>`** — weekly cause-count trends become stated
  reduction goals, graded against next week's data with the same
  counting function.
- **`teacher tiers <pgn>`** — every cause-carrying weak move as three
  escalating drills: recognise, explain, play.

### Speed
- **`teacher review --workers N`** — every distinct position analysed
  once across N Stockfish processes, then the unchanged serial walk
  replays the cache (byte-identical output, property-tested).
- **`benchmark_coverage.py --state FILE`** — nightly corpus coverage
  skips unchanged games (keyed by movetext + review time + engine
  identity) and reuses their stored aggregates.

### Reach
- **`teacher import-file <path>`** — a .pgn file or a directory, through
  the same dedup + validity rules as the site imports.
- **Measured reliability** — the import HTTP layer retries transient
  failures (429/5xx/network) with exponential backoff, honors
  Retry-After (capped), fails fast on 403, and reports imported +
  skipped (duplicate, malformed) counts.

### The coach's voice
- **Adaptive tone** — encourage / grow / precision framing selected by
  the same measured accuracy the report prints; the shame-word audit is
  now a CI test.
- **`teacher drill --socratic`** — each prompt leads with the verified
  cause's question; the reveal stays the verified answer.

### Proof it works
- **`teacher lab <pgn> --stats`** and **`teacher report --stats`** — the
  evidence lab: repeat-cause rate before vs after the learner's first
  drill day, quoted only at n ≥ 5 (no claim under it).
- **The 80% confidence floor** — every teaching claim's score is the
  weakest of its measured components (pooled oracle-audit agreement,
  magnitude band, replayability).  `teacher confidence` prints the
  per-kind table and exits 1 while anything measured is below the
  floor; the drill queue refuses below-floor drills (escalated in the
  text, never silently dropped); the nightly audit enforces it in CI.
  Its first real finding — the fork detector measuring 70.0% pooled —
  was fixed in this release and re-audited at 87.5%.

### Fixed
- Fork facts require every capturable target's static exchange
  evaluation to clear −150 cp (oracle-audit 70.0% → 87.5%).
- A `STOCKFISH_PATH` spelled with the wrong case (Windows
  `Stockfish.EXE` on a case-sensitive filesystem) now resolves the real
  binary; no match still raises honestly.

## Install

```bash
pip install stockfish-teacher          # PyPI, when published
# or from the GitHub release wheel
```

Stockfish is an external binary (not a pip dependency): download it from
[stockfishchess.org](https://stockfishchess.org/download/), put it on
your PATH or point `STOCKFISH_PATH` at it.  Everything except the engine
runs fully offline.

Upgrade from 0.7.x: no breaking changes — every new surface is a new
subcommand or a flag on an existing one, and old stats/review-cache
files keep working.
