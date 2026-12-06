# Release notes — stockfish-teacher 0.1.2

## What this release is

The trust round: every number the tool prints can now be independently
re-derived, the labels follow Lichess's published standard, and the
learner-facing reports lead with the single most instructive verified
moment.  No new runtime dependencies; the product stays one offline
Stockfish + one Python package.

## Highlights

- **Claim verifier** (`scripts/verify_claims.py`, CI job): the review is
  replayed move by move and every printed Fact is re-derived from its
  stored FEN with independent probes — "unverifiable facts: N" with
  target 0.
- **Lichess-aligned labels**: inaccuracy >= 5, mistake >= 10, blunder >= 15
  win%-points, quoted verbatim from lila's Advice.scala; the two tiers
  below the published line ("best", "good") stay as teaching vocabulary.
- **Cache trust**: cache keys carry the engine's UCI identity and a schema
  version; caches written by any other engine build or schema are ignored.
- **Engagement round**: each game opens with its headline moment
  (deterministic, documented, honest when there is none), weak moves show
  what the position is now worth, the pattern report opens with its arc
  only when the numbers can carry it (>= 3 games, >= 3 occurrences), and
  the scheduled issue leads with the drill.
- **HTML report (B1)**: inline board diagram of each game's headline
  moment (python-chess's chess.svg — no new dependency), verified-fact
  footnotes with replayable FENs, player names (always escaped).
- **Detector legality**: the independent cross-check now covers ALL nine
  tactical/positional detectors plus seven adversarial scenarios — zero
  disagreements.

## Known limitations

- Labels are engine-dependent: a quiet move near a threshold band can
  flip between Stockfish builds (the tests assert engine-independent
  properties only).
- The "best"/"good" teaching tiers below Lichess's inaccuracy line remain
  our own choice; the 3 win%-point split is the last arbitrary boundary
  (documented in teacher/config.py).
- Mobility facts count ATTACKED squares (attacks_mask minus own pieces),
  not legal mobility — the wording matches.
- Maia (lc0) on Windows is untested in CI; lc0 builds run on Linux only.
- The scheduled review needs GitHub Actions cron and `gh` auth; local
  dry-runs work with TEACHER_NO_POST=1.

## Install

See README.md ("Install") — Linux/macOS and Windows PowerShell blocks,
`teacher doctor` for diagnosis, sample game with real output.
