# Changelog

All notable changes to stockfish-teacher are documented here.  The format
follows [Keep a Changelog](https://keepachangelog.com/) and the project
versions [SemVer](https://semver.org/).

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
