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

## Milestone 3 — feature detectors — DONE

## Milestone 4 — templates + explain — DONE

## Milestone 5 — why-not, threats, hints, cli — DONE

## Milestone 6 — opponent mode — DONE

## Milestone 7 — optional Maia opponent — awaiting user decision
