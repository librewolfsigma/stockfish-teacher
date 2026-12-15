# Release notes — v0.1.1 (release-ready, not yet tagged)

The maintainer publishes: exact steps in `docs/RELEASE_CHECKLIST.md`.
Everything below is verified in-repo with command evidence in PROGRESS.md.

## Highlights

- **Verified explanations, not chat.** Every move label and explanation
  sentence comes from replay-verified Facts (hanging, trapped, fork,
  pin, skewer, missing pawn shield, mate …); there is no free-form
  text generation anywhere in the tool.
- **Game import (`teacher import lichess|chesscom <user>`)** — pulls
  recent games as PGN; the only network-touching step. Lichess works
  from any network; chess.com may 403 datacenter IPs (Cloudflare).
- **Cross-game patterns (`teacher patterns games.pgn`)** — recurring
  verified causes behind your weak moves, each count with a replayable
  FEN example. Live: 10 distinct causes over 2 imported games.
- **Drills from your own mistakes (`teacher drill games.pgn`)** — replays
  YOUR weak positions; you find the engine's improvement; verified
  explanation on a miss. Headless-testable session logic.
- **Accuracy score (`teacher accuracy games.pgn`)** — Lichess's exact
  formula (constants quoted verbatim from lila `AccuracyPercent.scala`),
  so the number is directly comparable to lichess.org reports.
- **Training plan (`teacher plan games.pgn`)** — a 15-minute session
  sequenced from verified data only: accuracy baseline, top patterns
  with FEN examples, your drill queue, one focused game; minutes always
  sum to 15. Live: 91.0% baseline, 10 weak moves, 5 drills queued.
- **Static HTML report (`teacher report games.pgn -o report.html`)** —
  one self-contained responsive file (no server, no external assets):
  summary cards, verified patterns, per-game accuracy, per-move table
  with win% before/after, drop, engine best, and a deep-link per move to
  lichess.org's analysis board. Live: 21 KB / 152 rows on 2 games.
- **Eval-instability guard.** Borderline mistake/blunder labels (within
  10 win%-points of a boundary) are re-analysed at 3 s and the deeper
  classification wins; far-from-boundary labels untouched, thresholds
  unchanged. Escalation counts printed by the review benchmark.
- **Detector cross-check in CI.** All 8 positional detectors checked
  against independent brute-force re-implementations over 300 seeded
  random games — 355,279 move checks, 0 disagreements at time of writing.
- **Threshold report (`scripts/threshold_report.py`)** — label counts
  under our 5/10/20/30 and ±5 variants, with the Lichess definition
  quoted from source: our win% formula is identical to Lichess's; our
  cutoffs are stricter than Lichess's 5/10/15.
- **`teacher doctor`** — package version, Stockfish path/version/UCI_Elo
  range, threads/hash, lc0 + Maia weights status, Python, OS; exits 1
  with a clear fix message when Stockfish is missing. Tested against a
  fake UCI engine, not just real binaries. `teacher --version` and
  `python -m teacher` work; version single-sourced in
  `teacher/__init__.py`.
- **Packaging policy + repo guard in CI**: the sdist/wheel build fails on
  `.env`, `*.db`, `*.pb.gz`, wheels, a `weights/` directory, a missing
  LICENSE, any tracked file over 1 MB or matching banned patterns;
  `twine check` passes; a fresh-venv wheel install prints 0.1.1.
- **Corrected the Immortal Game claim**: 18.Bd6 is NOT a forced mate the
  engine misses — Stockfish 16 (25 s, depth 33) scores Bd6 +0.23 vs best
  Re1 +3.87 (annotated, not hidden).
- **README**: per-OS install blocks, "How explanations are verified",
  the typical import→patterns→drill→plan→report→accuracy loop, and a
  test that re-checks the README's sample labels against real output.

## Known limitations

- Move-label thresholds (5/10/20/30 win%-points) are placeholders and
  stricter than Lichess's equivalent judgement bands; labels are
  engine-honest but not Lichess-compatible (README "Known limitations",
  `scripts/threshold_report.py`).
- Labels depend on engine version, hardware and analysis time. The guard
  re-checks borderline labels at 3 s but cannot make different engines
  agree.
- Windows CI runs the pure-logic subset. macOS CI proof is pending
  GitHub runner capacity (runs queued without a machine being assigned —
  never failed, never ran); Linux 3.11/3.12 + Windows + packaging are
  green at draft time.
- chess.com import can 403 from datacenter IPs (Cloudflare challenge);
  lichess import is the reliable path.
- Maia play on Windows is untested. No reminder scheduling inside the
  tool (the plan is printed on demand).
- The proposed quiet-move test cases in
  `tests/unreviewed_positional_cases.json` are UNREVIEWED and excluded
  from CI until the maintainer approves the expectations.

## Upgrade

Once tagged: `pip install . --upgrade` inside your virtual environment
(or `pip install stockfish-teacher==0.1.1` once on PyPI, or the wheel
from the GitHub release). `teacher doctor` verifies the installation
afterwards.
