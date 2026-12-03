# Release notes — v0.1.1 (DRAFT, not yet tagged or published)

This is a draft. The maintainer publishes releases; nothing here has been
tagged.

## Highlights

- **Eval-instability guard.** Moves labelled mistake/blunder whose win%-
  point loss sits within 10 points of a label boundary are re-analysed at
  3 s (DEEP_TIME_S) and the deeper classification wins; far-from-boundary
  labels are untouched and no threshold value changed. Escalation counts
  are printed by the review benchmark.
- **Detector cross-check in CI.** All 8 positional detectors are checked
  against independent brute-force re-implementations (separate code path,
  no shared helpers) over 300 seeded random games — 355,279 move checks,
  0 disagreements at time of writing.
- **Threshold report (`scripts/threshold_report.py`)** — label counts under
  our values and +/-5-point variants, with the Lichess definition quoted
  verbatim from source (`lila` Advice.scala + scalachess eval.scala): our
  win% formula is identical to Lichess's; our 10/20/30 mistake/blunder
  cutoffs are stricter than Lichess's 5/10/15.
- **`teacher doctor`** — one command that prints package version, Stockfish
  path/version/UCI_Elo range, threads/hash, lc0 and Maia weights status,
  Python version and OS; exits 1 with a clear fix message when Stockfish is
  missing. Tested against a fake UCI engine, not just real binaries.
- **`teacher --version` and `python -m teacher`** work; the version is
  single-sourced in `teacher/__init__.py`.
- **Packaging policy + repo guard in CI**: the sdist/wheel build fails if
  it contains `.env`, `*.db`, `*.pb.gz`, wheels or a `weights/` directory,
  fails if the sdist lacks LICENSE, and fails if any tracked file exceeds
  1 MB or matches the banned patterns.
- **Corrected the Immortal Game claim**: 18.Bd6 is NOT a forced mate the
  engine misses — Stockfish 16 (25 s, depth 33) scores Bd6 +0.23 vs best
  Re1 +3.87. The tool labels moves by engine evaluation; the wrong
  "forced mate in 6" reading was removed from README, benchmark comments
  and PROGRESS (annotated, not hidden).
- **README**: per-OS install blocks (Linux/macOS/Windows PowerShell), a
  "How explanations are verified" paragraph, and a test that re-checks the
  README's sample labels against the tool's real output on the shipped
  `examples/sample.pgn`.
- Stray `.env` removed from the repository (content was a local sandbox
  path, not a secret); `.gitignore` covers `.env`, `.env.*`, `*.db`.

## Known limitations

- Move-label thresholds (5/10/20/30 win%-points) are placeholders and
  stricter than Lichess's equivalent 5/10/15 judgement bands; labels are
  engine-honest but not Lichess-compatible (see README "Known limitations"
  and `scripts/threshold_report.py`).
- Labels depend on engine version, hardware and analysis time. The guard
  re-checks borderline labels at 3 s but cannot make different engines
  agree.
- Windows CI runs the pure-logic subset (engine discovery + chess logic);
  macOS CI has been waiting on GitHub-hosted runner capacity (runs #13-#16
  queued/cancelled before any step ran) — Windows green across four
  consecutive runs at draft time; macOS unproven in CI as of this draft.
- Maia play on Windows is untested.
- The proposed quiet-move test cases in
  `tests/unreviewed_positional_cases.json` are UNREVIEWED and excluded
  from CI until the maintainer approves the expectations.

## Upgrade

Once the maintainer tags v0.1.1: `pip install . --upgrade` inside your
virtual environment (or `pip install stockfish-teacher==0.1.1` once on
PyPI). `teacher doctor` verifies the installation afterwards.
