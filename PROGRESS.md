# PROGRESS

Milestone-by-milestone log. Each section records what was built, the files
touched, and the real pytest output from the run that closed the milestone.

## Milestone 1 — setup, config, engine.py, cache.py — DONE

Files touched: `README.md`, `PROGRESS.md`, `pyproject.toml`, `.gitignore`,
`config.py`, `teacher/__init__.py`, `teacher/types.py`, `teacher/engine.py`,
`teacher/cache.py`, `tests/conftest.py`, `tests/test_engine.py`,
`tests/test_cache.py`.

Decisions:

- Shared dataclasses (`LineEval`, `Analysis`, `Fact`) live in
  `teacher/types.py` so `features/`, `explain.py` and `why_not.py` can import
  them without circular imports; `engine.py` re-exports nothing extra.
- Scores are stored from White's POV so cache entries and comparisons never
  depend on the side to move.
- Cache keys are (FEN, limit kind, limit value, multipv); time-limited
  entries are reused as-is.
- Piece values (for facts like "a pawn attacks the queen") are in
  `config.py`; engine strength never depends on them.

Acceptance criteria:

- `pytest` passes: `10 passed in 2.02s`
- Starting position with multipv=3 returns exactly 3 lines, best-first
  (`test_start_position_returns_three_lines`).
- FEN `r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4`
  returns a mate in 1 with Qxf7# (`test_scholar_fen_mate_in_1`).

## Milestone 2 — classify.py on a full PGN — DONE

Files touched: `teacher/classify.py`, `teacher/explain.py`,
`tests/test_classify.py`, `tests/test_review.py`, `PROGRESS.md`.

Decisions:

- Lichess win% formula implemented in `classify.cp_to_win_percent`; mate
  scores map to 100% / 0% for the mating / mated side.
- Label thresholds live in `config.WIN_PCT_THRESHOLDS` and are PLACEHOLDERS
  (best < 5, good < 10, inaccuracy < 20, mistake < 30, else blunder win%-
  points lost). A move that equals the engine's best is always "best".
- `missed_mate` / `walked_into_mate` are recorded explicitly on the
  classification and will be surfaced by templates in milestone 4.

Acceptance criteria:

- `pytest` passes: `22 passed in 11.68s`
- In the PGN `1. e4 e5 2. Qh5 Nc6 3. Qxf7+ Kxf7 4. Nf3` the hung queen
  `Qxf7+` is labeled **blunder** and the engine's best reply `Kxf7` is
  labeled **best** (`tests/test_review.py`).

## Milestone 3 — feature detectors — DONE

Files touched: `teacher/features/__init__.py`, `teacher/features/material.py`,
`teacher/features/tactics.py`, `teacher/features/king.py`,
`teacher/features/pawns.py`, `tests/positions.py`, `tests/test_features_material.py`,
`tests/test_features_tactics.py`, `tests/test_features_king.py`,
`tests/test_features_pawns.py`, `PROGRESS.md`.

Decisions:

- Detectors cover: material balance + change-along-line (stops at the first
  quiet position, never mid-capture), hanging (undefended or lower-value
  attacker), fork (2+ valuable/undefended targets), absolute and relative
  pins (relative = friendlier, more valuable piece behind on the ray),
  skewer (front piece at least as valuable as the back piece), discovered
  attack (exactly one own blocker), mate in 1, mate threat after a null move
  (only when not in check), trapped piece (no safe escape), back-rank
  weakness, missing pawn shield, open/semi-open files near the king with an
  enemy heavy piece on them, passed / isolated / doubled pawns.
- Pin vs skewer share geometry; they are distinguished by which piece is
  more valuable, so one position never double-fires as both.
- All test positions are built square-by-square in `tests/positions.py`
  (no FEN typed from memory); running that script prints the verified FEN
  of every position for hand-checking.

Acceptance criteria:

- `pytest` passes: `74 passed in 11.84s`
- Every detector has at least 2 positive and 2 negative tests on hand-built
  positions (see the four test_features_*.py files, FENs in comments).
- Evidence replay is tested: mate-in-1 and mate-threat facts replay to a
  position where `is_checkmate()` is True.

## Milestone 4 — templates + explain — DONE

## Milestone 5 — why-not, threats, hints, cli — DONE

## Milestone 6 — opponent mode — DONE

## Milestone 7 — optional Maia opponent — awaiting user decision
