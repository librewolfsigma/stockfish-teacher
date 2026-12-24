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

Files touched: `teacher/templates.py`, `teacher/explain.py` (full version),
`tests/test_explain.py`, `tests/test_review.py` (header now carries ?/?!/??
marks per the spec format), `PROGRESS.md`.

Decisions:

- Output follows the spec exactly: header `Move 12... Nxe4?? (blunder)`,
  then `What happened:`, `Why it matters:` (engine line in SAN + win% drop
  + material sentence), then `Better: <move> because <verified fact>`.
  Best/good moves stay one header line.
- "Better because" reasons, in priority order, all verified in code: the
  best move mates in one; captures a hanging enemy piece; defuses the
  opponent's mate threat (re-checked after the move); otherwise the engine's
  own evaluation ("top choice, win chance N%").
- Material-change sentences are reader-centric ("You lose 8 points of
  material (queen)"); `Fact.side` stays the winning side.
- Real sample output (engine sf_19, 0.4 s/move):

```
Move 3. Qxf7+?? (blunder)
What happened: Your queen on f7 is attacked by the piece(s) on e8 and is undefended. Your queen on f7 is trapped: 0 legal move(s) and none of them is safe.
Why it matters: after 3...Kxf7 4. c3 Ke8 5. Nf3 d5 6. exd5 your win chance falls from 47% to 4%; You lose 9 points of material (queen and pawn)
Better: Bc4 because it is the engine's top choice (win chance 47%)
```

Acceptance criteria:

- `pytest` passes: `78 passed in 21.87s`
- Every fact kind renders from both perspectives with no leftover slots
  (`test_every_fact_kind_renders_from_both_perspectives` walks all
  hand-built positions in tests/positions.py).

## Milestone 5 — why-not, threats, hints, cli — DONE

Files touched: `teacher/why_not.py`, `teacher/hints.py`, `teacher/cli.py`,
`tests/test_why_not.py`, `tests/test_hints.py`, `tests/test_cli.py`,
`tests/test_engine.py` (multipv order assertion corrected — see note),
`tests/test_hints.py` (PINNED_FEN corrected: king must sit on the pin line),
`PROGRESS.md`.

Decisions:

- `why_not` accepts SAN or UCI; for illegal moves it explains the verified
  reason (piece pinned against the king — the pinner square is shown — or
  king in check from a named square). For legal moves it labels the move,
  shows Stockfish's refutation in SAN, quotes danger facts and the material
  sentence, and ends with `Better: <move> because <verified fact>`.
- `threats` passes first (null move), then reports what the opponent would
  do — including mate in 1, rendered from the passed position's facts.
- `hint` levels: 1 theme (Lichess theme vocabulary), 2 squares/piece, 3 the
  engine's move at HINT_TIME_S.
- A pinned piece is excluded from the `trapped` detector: it cannot move
  because of a pin (that fact is reported separately), not because it is
  trapped.
- Test-note: at a fixed 0.8 s budget the cp values of multipv lines 2-3 can
  be stale (they finish their iterations at different depths), so the
  start-position test asserts three DISTINCT best moves instead of strict
  cp ordering.

Acceptance criteria: `pytest` passes: `95 passed in 56.54s` (run with
milestone 6). Real CLI output:

```
$ python -m teacher.cli threats "r5k1/5ppp/8/8/8/8/5PPP/6K1 w - - 0 1"
Black can deliver mate in one: Ra1#. If you do nothing, Stockfish plays 1...Ra1#.
$ python -m teacher.cli hint <scholar-fen> 3
Play Qxf7# — it forces mate.
```

## Milestone 6 — opponent mode — DONE

Post-completion cleanup: `tactics.py` grew past the ~300-line limit, so the
ray-geometry detectors (absolute/relative pins, skewers, discovered attacks)
moved to `teacher/features/lines.py`; `tactics.py` keeps hanging, fork,
mates and trapped pieces and delegates to `lines.detect()`.  Re-ran the full
suite after the split: `95 passed in 56.47s`; every source file is now under
250 lines.

Files touched: `teacher/play.py`, `tests/test_play.py`, `PROGRESS.md`.

Decisions:

- The opponent is a separate `Engine(limit_strength=True, elo=n)` instance;
  `Engine.__enter__` clamps Elo to the range the engine reports
  (Stockfish 19 here: 1320–3190) and sets UCI_LimitStrength=true.
  `analysis_allowed` is False on that instance: every analyse() call raises
  RuntimeError, so the playing engine can never be used to analyse
  (`tests/test_play.py::test_opponent_engine_refuses_analysis`).
- Human moves come from a callback (tests) or stdin SAN/UCI (interactive);
  the finished game is returned as a python-chess PGN.

Acceptance criteria: covered by the same green run: `95 passed in 56.46s`
(`test_play_game_opponent_moves` plays 6 plies at Elo 1320; the opponent
produced its own moves on its turns).

## Milestone 7 — optional Maia opponent — DONE (user approved: "continue, never stop")

Files touched: `teacher/maia.py` (new), `teacher/play.py` (opponent choice +
per-move comments + event callback), `teacher/cli.py` (`play --opponent maia
--elo N --engine-path --weights --no-comment`), `teacher/features/lines.py`
(discovered-attack slider slot now carries the piece name), `scripts/download_maia.sh`,
`tests/test_maia.py`, `tests/test_features_tactics.py`, `README.md`,
`.gitignore` (weights/ ignored), `PROGRESS.md`.

Decisions:

- Weight choice: **maia-1500** (the user said continue without picking;
  1500 is the classic Maia and the most distinct from full-strength
  Stockfish). Ratings 1100–1900 all work via `--elo` /
  `scripts/download_maia.sh <elo>`.
- lc0 has no published Linux binaries, so it was built from source
  (v0.32.1, BLAS backend, conda-forge toolchain via micromamba — no root
  needed). Build logs: scripts/lc0env.log, scripts/lc0-meson-setup.log,
  scripts/lc0-build.log (outside the repo). The binary itself is NOT
  committed; users install lc0 per README and fetch weights with
  `scripts/download_maia.sh` (weights/ is gitignored).
- MaiaEngine runs `lc0 --weights=<file>` and plays via `go nodes 1`
  (python-chess Limit(nodes=1)) — the Maia project's documented usage
  (pure move prediction, no search, no strength capping needed).
  analyse() always raises: comments come from the separate full-strength
  Stockfish instance.
- lc0's CLI requires the equals form (`--weights=path`), not a separated
  argument — caught by the first real run and fixed.

Acceptance criteria:

- `pytest` passes with lc0 + weights installed: `101 passed in 62.43s`
  (all 6 Maia tests ran, none skipped).
- Real end-to-end run: scripted player vs Maia-1500, 6 plies, per-move
  comments computed by Stockfish:

```
Maia: d5 (best) The rook on a8 is ready to hit the pawn on a2 as soon as the piece on a7 moves.
Maia: e5 (best) Your knight on g5 is attacked by the piece(s) on d8 and is undefended.
Maia: Rxh7 (best) The rook on a8 is ready to hit the pawn on a2 as soon as the piece on a7 moves.
```

## Post-milestone hardening — DONE

Files touched: `.github/workflows/ci.yml` (new), `LICENSE` (MIT, new),
`teacher/maia.py` (portable weight discovery), `.gitignore` (local artifact
dirs), `README.md` (CI badge).

- `find_maia_weights()` had a sandbox-only fallback path; removed. The
  discovery is now strictly `MAIA_WEIGHTS` env var, then `weights/` next to
  the repo — nothing machine-specific in the product.
- CI on GitHub Actions (ubuntu-latest, Python 3.12, pip `chess pytest`,
  apt `stockfish`): the suite runs on every push; Maia tests self-skip
  without lc0. CI badge added to the README.
- MIT license added so the public repo has clear terms.
- Fresh-clone acceptance test: cloned the public repo into an empty
  directory and ran everything from it — `101 passed in 62.23s` (same
  engines via env vars), plus a real CLI review from the clone:
  `Move 3. Qxf7+?? (blunder) ... your win chance falls from 48% to 3%`.
- Also verified the suite is engine-version tolerant: re-ran against
  Stockfish 19 after the sandbox lost the older binary — same `101 passed`.

## Review fixes — false facts and material delta (4 bugs from external review)

Files touched: `teacher/features/tactics.py`, `teacher/features/lines.py`,
`teacher/features/material.py`, `teacher/features/__init__.py`,
`teacher/explain.py`, `tests/test_features_tactics.py`,
`tests/test_features_material.py`, `tests/test_review.py`. No new
features, no refactors, no new dependencies.

1. `detect_trapped` counted escapes with `generate_legal_moves()`, which
   only yields moves for the side to move — pieces of the side that just
   moved always showed 0 moves and were reported trapped. Escapes are now
   probed on a copy with the turn set to the piece's side (en passant
   cleared); when that side is in check nothing is reported. Regression:
   after 1.e4 e5 2.Nf3 Nc6 3.Nxe5 the knight on e5 has 8 escapes and is
   not trapped (`test_knight_that_just_captured_is_not_trapped`).
2. `detect_discovered` matched any straight or diagonal ray to any slider
   (14 false facts on the starting position). Rooks now only get
   orthogonal rays, bishops diagonal rays, queens both; and a discovery is
   only reported when the target is the enemy king, worth more than the
   slider, or undefended. Regressions: starting position yields zero
   (`test_discovered_starting_position_is_silent`); a real discovered
   check still fires (`test_discovered_check_still_fires`).
3. `material_change` was measured from the position AFTER the played move,
   so the move's own capture was ignored (Qxf7+ Kxf7 read "lose 9"). The
   delta baseline is now the position before the played move via
   `collect_facts(..., before=..., played=...)`, and the played move's
   victim joins `captured`. Regression:
   `test_material_delta_counts_the_played_move` pins -800 (with before)
   vs -900 (legacy path).
4. Whole-review regression `test_qxf7_block_no_false_trapped_and_net_8`:
   reviewing `1. e4 e5 2. Qh5 Nc6 3. Qxf7+ Kxf7 4. Nf3`, the Qxf7+ block
   contains no "trapped" and says "8 points".

Full suite with the fixes (Stockfish 19, no lc0 installed in this
sandbox — the 3 Maia tests self-skip): `103 passed, 3 skipped in 62.92s`.
Real CLI output for the Qxf7+ game after the fixes:

```
Move 3. Qxf7+?? (blunder)
What happened: Your queen on f7 is attacked by the piece(s) on e8 and is undefended. Your king is missing its pawn shield on ['e2'].
Why it matters: after 3...Kxf7 4. c3 Ke8 5. Nf3 d5 6. exd5 your win chance falls from 49% to 3%; You lose 8 points of material (pawn and queen)
Better: Bc4 because it is the engine's top choice (win chance 49%)
```

## Long-game review (Opera Game) + two more false-claim fixes

The reviewer's suggested next test: review a real long game with several
mistakes — Morphy vs Duke of Brunswick & Count Isouard, Paris 1858 (33
plies, full report saved as `download/opera-game-review.txt`). Claims were
checked against the positions:

- TRUE after inspection: both pin sentences in the 9...b5 block (the b5
  pawn really does shield Nb8 — b7 is empty; Nf6 is really pinned to Qe7),
  both skewers (Qf3–Nf6–f7, Qb3–Qe6–f7), all mate flags ("After this move
  White has a forced mate" for 15...Nxd7 and 16...Nxb8), and the material
  arithmetic (e.g. 9...b5's "pawn, queen and queen" nets exactly −1 point
  for Black: +Q −p −Q).
- FALSE — fixed: the mating move itself was flagged as "missed mate". After
  17.Rd8# the after-position is terminal (no line), so `missed_mate` fired
  and the block said "You had a forced mate (mate in 1) and let it slip"
  for the move that DELIVERED mate. `classify_move` now takes an optional
  `board_after` and suppresses the flag when the played move delivered
  checkmate (`teacher/classify.py`, passed at all three call sites in
  `explain.py`, `play.py`, `why_not.py`). Regression:
  `test_move_that_delivers_mate_is_not_missed_mate`.
- FALSE — rendering: the pawn-shield sentence printed the raw Python list
  ("on ['e2']"): `missing_pawn_shield` had no `_DERIVED` helper. Added
  `_pawn_shield_extra`. Regression: `test_pawn_shield_renders_square_names_not_a_list`.
- Polish: "1 points of material" — the unit was hard-coded plural; both
  material templates now take a `unit` slot. Regression: `test_one_point_is_singular`.

Full suite: `106 passed, 3 skipped in 62.93s` (Stockfish 19, no lc0 in
this sandbox — the 3 Maia tests self-skip). The false 17.Rd8# block is
gone from the re-run report and the shield sentence renders as
"missing its pawn shield on d7 and e7".

Known wart, not fixed here: when the engine line contains a long capture
sequence, the material sentence quotes every captured piece (9 captured
items for a net of 0.6 points) — accurate but unreadable; trimming the
list to the net-relevant captures is future work.

Follow-up (same day): that wart is fixed. When the engine line chains
five or more captures, the material sentence now reads "You lose 2 points
of material in the sequence of captures" instead of quoting every
captured piece; lists of up to four stay itemised, and an empty list no
longer prints "()" or "(capture)". The template takes a `detail` slot
computed by `_material_change_extra`. Regression:
`test_long_capture_sequence_is_summarised`. Full suite after the fix:
`107 passed, 3 skipped in 62.50s`.

## Reviewer round 2: trade wording, cause-only facts, concrete Better lines

The second external review of the Qxf7+ output asked for three things, all
implemented in `teacher/templates.py` + `teacher/explain.py`:

1. Material names the trade. Captured symbols keep their case (victim
   colour), so the sentence now says "You lose 8 points of material
   (a queen for a pawn)" instead of the ambiguous "(pawn and queen)";
   multi-piece trades read "a knight and a pawn for a bishop"; five or
   more captures stay summarised ("in the sequence of captures").
   `_material_change_extra` splits the capture list into pieces the reader
   lost and gained. Regressions: `test_one_point_is_singular`,
   `test_long_capture_sequence_is_summarised` (updated with
   ownership-consistent data).
2. "What happened" shows causes only. Facts must touch the played move
   (from/to squares), the immediate reply's squares, or be causal by
   definition (`ALWAYS_CAUSAL_KINDS`: material_change, material_balance,
   mate_threat). The irrelevant "missing its pawn shield on e2" is gone
   from the Qxf7+ block; the 15...Nxd7 skewer (queen on e6, untouched by
   the move) is gone too, while the 16...Nxb8 open-file and shield notes
   stay because the knight really vacated d7. Regressions: new asserts in
   `test_blunder_gets_full_block` ("pawn shield" absent, trade wording
   present).
3. The Better line states what the best move DOES. The reason cascade in
   `_best_move_reason` gained three verified steps between "stops mate"
   and the fallback: it creates a mate threat (`mate_threat` fact after
   the move — "it threatens Qxf7#" for the scholar position), it saves an
   attacked own piece ("it moves/defends the attacked queen"), it forks
   ("it forks the king and the queen"), and it attacks a newly
   under-defended piece. `why_not._best_reason` now delegates to the same
   cascade (its duplicated copy and the engine-call fallback helper are
   gone). Scholar regression: `qxf7.better == "Better: Bc4 because it
   threatens Qxf7#"`. The generic fallback remains for quiet prophylaxis
   moves (Opera 9...b5: "Kd8 because it is the engine's top choice").

Bonus fix found while probing: absolute pins reported the wrong pinner —
`detect_pins` picked ANY slider attacking the pinned square, so after
3.Bc4 the f7 pawn (pinned to Ke8 by the h5 queen along the king ray) was
reported "pinned ... by the piece on c4", a false claim. The pinner now
must be the slider whose ray continues from the square into the king.
Regression: `test_pin_absolute_pinner_must_align_with_king`.

Full suite: `108 passed, 3 skipped in 63.10s`. Opera Game re-review:
blocks are cause-only, material reads "a knight and a pawn for a bishop"
/ "in the sequence of captures", Better lines concrete where a motif
exists. Report saved as `download/opera-game-review.txt`.




## Reviewer round 3: five confirmed fixes (packaging, pinned attackers,
## resignation, CI matrix, trapped)

Executed the reviewer's 5-item prompt in order, one commit each:

1. PACKAGING (`0343fd1`): `config.py` moved into the package
   (`teacher/config.py`, git mv); the 11 `teacher/*.py` importers use
   package-relative imports (`from .config import`, `from ..config import`
   in the features subpackage) and the two test importers use
   `from teacher.config import`. Verified for real: wheel rebuilt with
   `pip wheel .`, installed into a fresh venv, and
   `python -I -c "import teacher.cli"` imports from a foreign directory
   (`wheel import ok: .../site-packages/teacher/cli.py`). CI gains a
   `packaging` job that repeats exactly that check.
2. PINNED ATTACKERS (`60e5af1`): `detect_hanging` and `detect_fork` now
   count an attacker / fork target only if the capture is legal — probe on
   a copy with the turn set to the attacker's side and ep cleared
   (`_capture_probe` / `_capture_is_legal`; a pawn capture on the last
   rank is probed as a promotion capture). Deliberate deviation from the
   prompt: no blanket "skip if that side is in check" — `legal_moves`
   already yields only evasions when the probed side is in check, so a
   capture that answers the check stays correctly countable; a blanket
   skip would create false "not hanging" facts. Tests print all four FENs
   (the two reviewer FENs as negatives, two hand-built positives with the
   black king moved to a8 so the positions are legal and unpinned).
3. RESIGNATION (`9f20b48`): `play_game` sets the PGN Result to the
   opponent's win on resignation ("0-1" when the player is White, "1-0"
   as Black) instead of leaving "*". Tests: White plays e4, the opponent
   answers, the player resigns -> `PGN Result header: 0-1`; resigning as
   Black -> "1-0".
4. CI (`ff79814`): the test job runs on a Python 3.11 + 3.12 matrix; the
   packaging job stays on 3.12. No other OSes.
5. TRAPPED (`552a8b3`): `detect_trapped` now plays each escape move on a
   copy and probes the landing square on the resulting board. The
   regression FEN was verified move by move first
   (`scripts/verify_trapped.py`): the queen on e2 has NO safe escape —
   and old and new really disagree here: Qd2 looks safe on the pre-move
   board because the queen herself blocks the Rh2 rank line; moving to d2
   unblocks the rook (`pre-attacked False -> post-attacked True`), so the
   old rule counted 1 safe escape and missed the trap, the new rule
   counts 0 and reports it. escape_count 11. The two existing trapped
   tests still pass unchanged.

Full suite after item 5: `115 passed, 3 skipped in 66.53s`.

## Roadmap round 4: multi-game PGN, Maia integrity, CI maia stack, fact
## benchmark

1. MULTI-GAME PGN (`3cf771c`): `review_pgn_all` labels every game in a PGN
   file (one entry list per game, shared AnalysisCache); `review_pgn` stays
   the first-game wrapper; `cli review` prints each game under a
   `=== Game i of n ===` separator. 3 regressions (incl. ValueError on
   game-less text).
2. MAIA CHECKSUMS (`a04f26e`): sha256 table of all nine official
   maia-chess v1.0 weight files in `teacher/config.py` (computed from real
   downloads, not invented); `verify_maia_weights` checks at engine start
   and `scripts/download_maia.sh` at download time (script self-checked
   against the real maia-1500 file: "Checksum ok"); unknown Elo / custom
   nets are never rejected; corruption raises instead of crashing lc0.
   3 regressions.
3. CI MAIA STACK (`d3362c8`): lc0 publishes no Linux binaries (verified
   across all 89 GitHub releases), so CI builds lc0 v0.32.1 from source
   (meson; subprojects fetch the rest) and downloads checksum-verified
   weights. Locally reproduced end to end: built lc0 v0.32.1, 9/9 Maia
   tests pass, full suite `144 passed, 0 skipped` with zero skips.
4. FACT BENCHMARK (`7e7b9a9`): `scripts/benchmark_facts.py` -- 20 famous
   positions with hand-verified expected facts (33 expectations, all 9
   fact kinds), replayed from the games' own moves via python-chess.
   Adjudication notes: the Opera 15...Nxd7 position is a skewer (b7 is
   empty after ...b5), the Immortal position has no hanging queen (the
   h-pawn is on h5) but a mutual pin/discovered web, and the Fried Liver
   e5 pawn is defended by Nc6 -- each mismatch was resolved by hand and
   the expectation corrected, never by editing the detector. Wired into
   the suite as 20 regressions. Report: download/benchmark-report.txt.

## Roadmap round 5: engine-backed review benchmark + mate-score fix

1. REVIEW BENCHMARK (`scripts/benchmark_review.py`): the engine-backed
   review path (review_pgn, 0.4s per position) on 6 famous games (Scholar,
   Opera, Blackburne Shilling, Légal, Petroff, Immortal -- 126 plies), with
   hand-adjudicated label/flag expectations.  6/6 match.  Adjudication
   notes:
   - 13.Rxd7!! in the Opera Game IS the engine's best move at review time
     (loss 0.0) -- famous sacrifices the engine can see are never slandered.
   - The "Petroff trap" is NOT the line it is usually cited for: 7...Qxe2+?
     is a clean queen trade (Bf1xe2; both bishops are home; engine +4 at
     0.4s and 1s).  The review was RIGHT not to flag it; the expectation
     was corrected against the engine, not the folklore.
   - DOCUMENTED HORIZON LIMIT: 18.Bd6!! in the Immortal Game (mate in 6)
     evaluates worse than 18.Rae1 at 0.4s (+0 vs +418) and 3s (+148 vs
     +512).  A review that cannot see 12 plies of forced play cannot
     vindicate it; the benchmark asserts the horizon-limited label and the
     limitation is stated rather than hidden.
2. MATE-SCORE FIX (classify_move): a move that DELIVERS mate showed
   win% 100 -> 50 because a checkmated board carries no engine score and
   fell back to the 50% default.  It now reads 100 -> 100 for the mating
   side; unit test extended.
3. PYTEST SUBSET (tests/test_review_benchmark.py, 4 engine tests): the
   version-robust core (walked_into_mate flags, Opera Rxd7 = best, Légal
   queen-grab crash, Petroff queen trade not slandered).  The full
   benchmark runs offline and its report is saved per run.  Suite: 148
   passed, 0 skipped (with lc0 + checksum-verified weights).

## Positional reasons, Phase 1: eight verified quiet-move detectors

New teacher/features/positional.py: positional_reasons(board, move) is a
pure function (no engine, no randomness, board never mutated) returning
verified Facts with every number stored in Fact.data: development,
castling (with post-move pawn-shield count), pawn_lever, outpost,
rook_open_file, mobility_gain, passed_pawn_push, king_activity -- in the
fixed priority order Phase 2 will quote.  Thresholds are named constants
in config.py (MOBILITY_GAIN_MIN is the PLACEHOLDER; the rank constants
are spec-fixed).  The passed-pawn check mirrors pawns.detect_passed
(that test lives inline in its detect function, which returns Facts, so
it is mirrored rather than refactoring a file this phase must not touch).

tests/test_positional.py: the ten owner-fixed cases (A,B,C,D,E,G,H,I,N1,
N2) with EXACT fact-kind sets and data, one black-mirror test per
detector (expectations derived mechanically from the owner cases), and a
no-mutation test.  Two fixes made while converging: a bitboard passed to
sorted() instead of scan_forward (pawn_lever), and case H's UCI
transcription (the king is on g2 in the owner FEN, so Kf3 = g2f3; the
owner's expected numbers were correct as fixed and were not edited).

Suite: 167 passed, 0 skipped (sf_19 + lc0 v0.32.1 + checksum-verified
weights, local).  Phase 2 (explain.py/templates.py wiring) is NOT
started; awaiting the owner's OK.

## Positional reasons, Phase 2: quiet moves get real Better sentences

2a wiring: _best_move_reason keeps its eight tactical steps and their
priority verbatim, then calls positional_reasons(board, best_move) before
the engine-choice fallback -- at most two reasons, in the detector's fixed
order, joined with " and "; with nothing verified the fallback text is
byte-identical.  All eight sentences live in templates.py (owner wording,
incl. the two derived variants: "creates a passed pawn" and plural
pawn-lever targets).

2b missed opportunities: when the played move is not the best and the best
move mates or captures a hanging piece (both verified by existing facts),
"You missed that <the verified fact>" now LEADS "What happened", before
any structural fact, capped at two facts total (the separate forced-mate
sentence is dropped when it would repeat the missed fact).

Regressions: 13 new tests in tests/test_positional_explain.py -- owner
cases through the REAL pipeline (A,B,D,E,G,H,I positional sentences; C and
E-priority preserved where existing tactical steps win: d4 attacks the
newly-hanging Bc5), template variants, fallback byte-equality, missed
sentence unit tests, and the engine regression on
"1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. a3 Nf6 5. h3 d6" (5...d6? now starts
"You missed that you could win the pawn on e4, which is hanging").

Evidence (2c, scripts/positional_evidence.py, ungraded): A..I table plus
fallback census over the six benchmark games: 3/14 full-block moves still
use the fallback (Opera 9...b5?!, Blackburne 4.Nxe5?!, Immortal 8.Nh4?!).
Suite: 181 passed, 0 skipped.

## External-audit round: claim verification + release prep (0.1.0)

Every factual claim of the external audit (84/100) was re-verified from the
sandbox, nothing taken on trust: threshold table = config.py verbatim
(incl. the PLACEHOLDER docstring); README install quote accurate; no tags
exist (git ls-remote) => "no release" TRUE; CI = ubuntu-only 2-python
matrix + packaging job TRUE; the cited CI run #11 (879f8e1) verified
green via the public Actions page; wheel-into-clean-venv job TRUE; Maia
checksum table in config TRUE.  Own recorded numbers were re-derived too:
benchmark_facts 20/20, review benchmark 6/6, A..I Better sentences
byte-identical, the live 5...d6 block intact.  ONE recorded claim FAILED
the re-check: the fallback census is NOT stable across runs (recorded
3/14, live 2/13 -- Immortal's 8.Nh4?! flipped) because multithreaded
Stockfish at a fixed wall time is nondeterministic; census numbers are
approximate evidence, not regressions.

Phase 3 (why-not positional lines): the asked move's own verified facts
now appear in why_not answers ("d6: it advances your passed pawn to d6")
via the same pure detectors; latent missing LineEval import fixed; 3
regressions.

P0/P1/P2 work items from the audit, delivered: README installation
overhaul (venv + pip install . + per-platform Stockfish incl. Windows
PowerShell + real sample output + teacher command); `teacher` console
entry point in pyproject (verified by wheel E2E: clean-venv install,
import with repo off sys.path, `teacher review` outside the checkout);
CHANGELOG.md; Windows + macOS CI jobs (win runs the pure-logic subset,
macOS the full suite with brew Stockfish); opt-in adaptive analysis
(`review --adaptive`, 3x time on tactically loaded positions, OFF by
default) + scripts/experiment_horizon.py -- rerun finding: Bd6 does not
even reach the top-3 at 0.4/1.2/3/9s (Re1 426->595cp), so more time does
not rescue the Immortal move and adaptive stays opt-in; calibration
benchmark (fast labels vs 3.0s gold, 22 full-block moves: 16/22 exact
agreement, ALL 5 blunders hold, disagreements are adjacent-band flips at
the inaccuracy/good boundary); positional-detector coverage report over
255 plies (development 19%, mobility_gain 18%, castling/rook-file 2%,
outpost/king_activity 0; full-block Better reasons: 67% tactical, 29%
positional, 5% fallback); benchmark expanded to 8 famous games
(Evergreen + Game of the Century, move-verified against Wikipedia,
threshold-independent expectations -- 17...Be6!! is engine-best even at
review time, unlike the Immortal's Bd6).

Suite: 192 passed, 0 skipped (sf_19 + lc0 v0.32.1 + checksum-verified
weights).  Review benchmark: 8/8.  Fact benchmark: 20/20.

## Post-release round: CI #12 diagnosis + sandbox-reset recovery

CI #12 (f0b8df3) verified per-job: Ubuntu test 3.11/3.12 + packaging GREEN;
macos failed on GitHub infra (runner acquisition / arm64 capacity, not
code); windows failed on exactly one test -- the new discovery test
compared shutil.which() output case-sensitively while Windows PATHEXT
returns stockfish.EXE.  Fix: os.path.normcase on both sides (the product
behavior was already correct; 38/38 sibling tests passed on Windows).

The sandbox reset mid-round also wiped untracked local artifacts (bin/,
weights/, dist/) and flipped executable bits on six committed files;
recovered by re-downloading sf_19 + checksum-verified Maia weights,
rebuilding wheel+sdist, and chmod 644.  Lesson recorded: reset recovery
must restore ALL untracked artifacts, not just /tmp.

Round deliverables: sdist E2E (clean-venv install of the .tar.gz, import
with -I, `teacher review` outside the checkout) PASS; the real why-not
capture exposed a missing sentence period in the Phase 3 asked-move line
("...from g1 Stockfish answers" -> "...from g1. Stockfish answers") --
fixed with the exact-string test updated; the Kd2 why-not test was
engine-nondeterministic (asserted the non-best path; this run Kd2 WAS
best) -- made path-independent; CLI --adaptive flag wiring regression;
MANIFEST.in ships examples/, PROGRESS.md, CHANGELOG.md in the sdist;
examples/sample.pgn + README quick start now point at it; README gained
a real captured why-not example.  Release-asset digests: rebuilds are
not byte-reproducible (gzip timestamps), so the released assets are
verified by their server-side sha256 at upload + the clean-venv E2E at
release time, not by rebuild comparison.

Suite: 193 passed, 0 skipped.  Windows subset locally: 41 passed.

## Phase A (v0.1.1 prep): release blockers -- evidence for tasks 1-4

### Task 2: CI #13 diagnosis (from the API, not guessed)
Jobs of run 47162954831 (GET /actions/runs/47162954831/jobs):
```
windows      | completed | success   | 144455214481
test (3.12)  | completed | success   | 144455214882
macos        | completed | cancelled | 144455215039
packaging    | completed | success   | 144455215056
test (3.11)  | completed | success   | 144455215245
```
The macos job's log endpoint returns a 3-line XML:
```
<Error><Code>BlobNotFound</Code><Message>The specified blob does not exist.
RequestId:9e713a27-101e-004e-5d68-83c969000000
Time:2026-12-03T20:54:02.7827326Z</Message></Error>
```
i.e. the job was cancelled while waiting for a hosted runner: no step ever
ran, no log was persisted.  This matches CI #12's macos annotations verbatim:
"The job was not acquired by Runner of type hosted even after multiple
attempts" and "Due to capacity constraints, jobs targeting macOS arm64
runners may experience longer queue times."  No code failure on macOS.

### Task 4: macOS fix
The failure precedes every step, so a retry cannot wrap it.  Changes:
runs-on macos-latest -> macos-13 (moves the job out of the arm64 pool named
in the capacity notice above), plus a bounded retry (max 2 attempts, 10 s
pause between) around the macos job's actual network steps (pip install,
brew install stockfish) -- the only steps a retry can physically wrap.

### Task 3: Windows
The normcase fix from the post-release round is confirmed by CI #13:
windows job = success (see the API table above).  Added discovery tests so
this no longer depends on the Windows runner alone:
- STOCKFISH_PATH accepts an existing file named stockfish.exe inside a
  directory with spaces,
- PATH lookup finds the binary inside "My Tools",
- the Windows PATHEXT branch of shutil.which is exercised on POSIX by
  faking sys.platform="win32" -- the real branch key on Python 3.11+
  (reading the 3.12.16 source: `if sys.platform == "win32": # PATHEXT ...`)
  -- plus a _winapi stub (shutil._win_path_needs_curdir calls
  _winapi.NeedCurrentDirectoryForExePath, None on POSIX) and PATHEXT joined
  with os.pathsep.  Local: tests/test_config.py 7 passed; the exact CI
  windows subset: 43 passed, 2 skipped.

### Task 1: stray .env
`.env` (content was only `DATABASE_URL=file:/home/z/my-project/db/custom.db`)
removed from the index and disk; .gitignore gained .env, .env.*, *.db.
Evidence: `git ls-files | grep env` -> no matches (grep exit 1).

### Local verification before push
Full suite (sf_19 + lc0 v0.32.1 + checksum-verified maia-1500 weights):
`196 passed in 131.05s (0:02:11)` (193 prior + 3 new discovery tests,
0 skipped).  Exact CI windows subset: `43 passed, 2 skipped`.

### CI #14 (36ad5ad) diagnosis + fix
Jobs: windows success, packaging success, test (3.11) FAILURE, test (3.12)
cancelled (matrix fail-fast), macos queued (macos-13 runner still pending).
Failure log line (job test 3.11, step "Run test suite"):
```
E   AttributeError: <module 'shutil' from
    '/opt/hostedtoolcache/Python/3.11.18/x64/lib/python3.11/shutil.py'>
    has no attribute '_winapi'
FAILED tests/test_config.py::test_windows_pathext_lookup_faked_on_posix
```
Cause: the _winapi stub in the new PATHEXT test used monkeypatch.setattr
(raising=True), but Python 3.11's shutil has no _winapi attribute at all
(only 3.12.x has it, as None on POSIX, for _win_path_needs_curdir).
Fix: hasattr guard around the stub + fake BOTH os.name (3.11 branch key)
and sys.platform (3.12+ branch key).  Verified locally on real 3.11
(uv python 3.11: tests/test_config.py 7 passed) and on 3.12.16 (7 passed).

### CI #15 (d4fbb29) status: 4/5 green, macos queued on runner capacity
Job table at ~55 min after push (GET /actions/runs/47204954708/jobs):
```
packaging      | completed   | success
test (3.12)    | completed   | success
test (3.11)    | completed   | success
windows        | completed   | success
macos          | queued      | None
```
The 3.11 fix is verified in CI itself (test 3.11 = success).  A forced
macos retry was attempted and is not possible from this token:
- POST /actions/jobs/144606443222/cancel -> 404 (queued job not cancellable)
- POST /actions/runs/47204954708/rerun-failed-jobs -> 403 (token lacks
  actions:write)
macos-13 acquisition is GitHub-side; the job can still start within this
run.  A maintainer with actions:write can also re-run the job from the UI.

## Phase B + C executed (tasks 6-14, one round, evidence inline)

### Task 6: Immortal Game claim corrected
18.Bd6 is not a forced mate: Stockfish 16, 25 s, depth 33 scores Bd6 +0.23
vs best Re1 +3.87 (maintainer measurement).  README gained "Known
limitations" with the honest sentence (a brilliancy that beats humans but
is not engine-best is labelled by the engine's evaluation); the "forced
mate in 6 / KNOWN HORIZON LIMIT" wording was removed from
scripts/benchmark_review.py and annotated at the old PROGRESS line.
Re-run after the change (guard on):
```
== Immortal Game (45 plies reviewed, 3 guard escalations)
8/8 games fully match hand-verified expectations (9 guard escalations total)
```

### Task 7: detector cross-check
tests/test_detector_crosscheck.py: 8 independent brute-force checkers
(separate code path, no shared helpers; python-chess primitives only).
Output:
```
cross-check: 300 games, 355279 move checks, fires per detector:
castling=636, outpost=567, rook_open_file=2022, passed_pawn_push=2939,
pawn_lever=23119, development=50092, mobility_gain=54705, king_activity=166
1 passed in 26.04s
```
Zero disagreements.

### Task 8: eval-instability guard
teacher/guard.py + hook in explain.py (escalated flag on ReviewEntry;
deep re-analysis at DEEP_TIME_S=3.0 when a mistake/blunder loss is within
10 win%-points of the 20/30 boundaries; deeper label wins; no threshold
changed).  Pure tests tests/test_guard.py pass; benchmark shows 9
escalations across the 8 games (Immortal 3, Evergreen 3, Blackburne 1,
Legal 1, GOTC 1).

### Task 9: threshold report
scripts/threshold_report.py (one engine pass, guard disabled to isolate
bands).  Totals across the 8 games (moves=255):
```
        label  current(-0)  harsher(-5)  softer(+5)
        best          215            0         234
        good           19          215           7
  inaccuracy           11           26           5
     mistake            5            5           7
     blunder            5            9           2
```
Lichess comparison quoted verbatim from source in the script docstring and
README: same win% formula (scalachess eval.scala MULTIPLIER=-0.00368208);
lila CpAdvice judges deltas >= .1/.2/.3 on the [-1,1] winning-chances
scale = 5/10/15 win%-points, so our 10/20/30 are stricter.  NO values
changed (maintainer decides).

### Task 10: unreviewed cases
scripts/gen_unreviewed_cases.py -> tests/unreviewed_positional_cases.json:
15 cases (10 positive, 5 negative controls), FENs validated by
python-chess, expectations are hand reasoning, detector output recorded
transparently ("detector_says"), status UNREVIEWED, nothing imports it in
CI.  12/15 agree; 3 mismatches reported NOT fixed:
- Nf3-e5 "outpost": the AUTHOR's reasoning was wrong (black f7 pawn can
  reach f6 and attack e5; detector correctly stays silent),
- Nb1-c3 and Ra1-d1: detector co-fires mobility_gain in addition to the
  expected kind (maintainer to pick exact vs superset matching).

### Task 11: teacher doctor
teacher/doctor.py + CLI wiring.  Real output on this machine:
```
teacher version      : 0.1.0
python               : 3.12.16
os                   : Linux 5.10.134-013.15.kangaroo.al8.x86_64
stockfish path       : /home/z/my-project/bin/stockfish
stockfish version    : Stockfish 19
uci_elo range        : (1320, 3190)
threads / hash       : 2 / 256 MB
lc0                  : /tmp/lc0src/build/release/lc0
maia weights         : weights/maia-1500.pb.gz
doctor exit: 0
```
Tests use a FAKE UCI engine on a temp path (handshake only) + missing-
engine exit-1 case: tests/test_doctor.py 7 passed.

### Task 12: packaging polish
Version single-sourced (teacher/__init__.py __version__, pyproject dynamic
attr); `teacher --version` -> "teacher 0.1.0"; `python -m teacher` works
(teacher/__main__.py).  CI packaging job now builds sdist+wheel and fails
on banned content (.env/*.db/*.pb.gz/*.whl/weights/) and missing LICENSE.

### Task 13: repo guard
Same CI step also fails on tracked files > 1 MB or matching the banned
patterns (biggest tracked file today is PROGRESS.md at 38 KB, so it is
trivially green until something bad lands).

### Task 14: README + CHANGELOG + release notes
README: "How explanations are verified" + "Known limitations" sections;
doctor/--version in Usage; scripts list updated.  tests/test_readme_labels.py
re-checks the README sample labels against the tool's real output on
examples/sample.pgn.  CHANGELOG "Unreleased (draft for v0.1.1)" section;
RELEASE_NOTES_v0.1.1.md draft with Known limitations (placeholder
thresholds, engine-dependent labels, CI platform status, Maia on Windows
untested).  Nothing tagged or published.

### Competitive analysis
docs/competitive-analysis.md: ChessSigma "Coach Froggy" (free reports;
paid coach chat 200-400 msgs/mo; Supercoach over 12 months of Chess.com
games; $14/mo founder / $97/yr / lifetime) compared feature-by-feature
with cited sources; our gaps: web GUI, cross-game profile, drills, site
import, open Q&A; the plan to outperform on verifiability (replayable
facts vs chat), offline/privacy and cost.

### CI #17 (a1f9b8b) diagnosis + fix
test (3.12) failed on the new README-labels test:
```
AssertionError: README says Qh5 -> 'best', the tool says 'good'
```
CI's apt Stockfish build labels 3.Qh5 "good" (loss >= 5 at 0.4 s) while
local SF19 says "best" -- quiet moves on the best/good boundary flip by
build, exactly the engine-dependence the maintainer warned about.
Fix: two-tier test (strict for the engine-independent labels Nf6??=blunder
and Qxf7#=best; tolerant best/good band for the five quiet moves, i.e. no
build may slander them) + a README caveat sentence.  Local SF19: 2/2 runs
green.  windows + packaging were already green in #17.

## Round 3 (2026-12-04, second half): four competitive gaps closed + scheduling verdict

### Scheduling verdict (honest)
The platform's scheduler tool is NOT available in this session (the tool
call returns "No such tool available"), so the job configured the previous
night could not be audited or recreated, and NO scheduled prompts fired.
Roadmap continuation now happens per user message: each incoming message
runs a full work round.  Background processes do not survive between
messages in this sandbox, so self-scheduling is impossible from here.

### Task A: teacher import (gap: site import)
teacher/import_games.py + `teacher import <lichess|chesscom> <user>
[--games N] [--out f.pgn]`.  The ONLY network-touching step, opt-in;
save_pgn parses before writing so a blocked/HTML response can never
masquerade as an import.  Tests are fully offline (HTTP monkeypatched):
request shapes (Accept header for lichess PGN; User-Agent for chess.com),
archive walking newest-first, cap, lowercasing, unparsable rejection.
LIVE evidence from this sandbox: `teacher import lichess thibault --games
2` -> "imported 2 game(s)" (the export API 404s for some accounts/IPs via
curl but worked through the CLI path; chess.com stays behind Cloudflare
and is documented as best-effort).

### Task B: teacher patterns (gap: cross-game profile)
teacher/patterns.py + `teacher patterns games.pgn`: aggregates weak moves
across all games in a PGN into recurring VERIFIED causes (Fact kinds on
the position after the move + the two mate flags), count-desc order, one
replayable FEN example per pattern.  Live evidence on the 2 imported
games (126 moves, 22 weak moves): missing_pawn_shield 22x,
open_file_near_king 17x, pin_relative 16x, hanging 11x, skewer 6x,
pin_absolute 3x, mate_threat/missed_mate/trapped/walked_into_mate 1x each.

### Task C: teacher drill (gap: training loop)
teacher/drill.py + `teacher drill games.pgn [--labels blunder,mistake]`:
replays each weak position, asks for the engine-approved improvement,
accepts SAN or UCI, reveals the verified explanation on a miss; skip/quit
supported; session IO injected -> 8 headless tests.  Drills without an
engine best line are dropped (nothing to drill towards).

### Task D: teacher accuracy (gap: accuracy score)
teacher/accuracy.py + `teacher accuracy games.pgn`: Lichess's own formula
(constants quoted verbatim from lila AccuracyPercent.scala:
103.1668100711649 * exp(-0.04354415386753951 * winDiff) - 3.166924740191411,
+1 bonus, clamp 0-100).  Tests: clamp anchors, monotonic decrease, mean
aggregation.  Live evidence: 81.0% / 86.1%, overall 83.6% on the imported
games.

### Task E/F: CLI + docs
Four subcommands wired (import needs no engine -> the early find_stockfish
check now exempts doctor AND import); README Usage + typical-loop block;
docs/competitive-analysis.md feature table updated (4 of 5 gaps closed;
remaining: HTML report layer, deliberate no-chat) + round-2 evidence
section; CHANGELOG Unreleased extended.

### Suite + skips
222 passed, 3 skipped.  The skips are the Maia tests: LC0_PATH pointed at
a binary that does not exist because this session's lc0 rebuild failed
("MESON: Could not find meson" -- pip-installed meson not on the
background shell's PATH).  CI runs without lc0 as well, so CI parity
holds; a future round can rebuild lc0 for full local coverage.

## Round 3 continued (2026-12-04, third batch): plan + HTML report, lc0 restored

### Scheduling verdict (re-checked this session)
The scheduler tool is STILL unavailable ("No such tool available" on both
the list and create attempts, second consecutive session).  No hourly
prompt can fire from here; every user message triggers a full round.
Documented again in the final report to the user with the workaround
(user-side reminder -> manual message).

### teacher plan (gap: personalized training plan)
teacher/plan.py + `teacher plan games.pgn`: 15-minute plan built ONLY
from verified review data - accuracy baseline, top-3 verified patterns
(each with replayable FEN example), the user's own drill queue, one
focused play block; minutes sum to 15 and the play block is never
0 minutes (min 3, absorbs leftover).  Empty input points to import.
Tests: 5 (sequencing, 15-minute sum, top-pattern order, empty input,
rendered text + engine-backed integration).

### teacher report (gap: web surface - middle ground)
teacher/report.py + `teacher report games.pgn -o report.html`: ONE
self-contained HTML file (inline CSS only, no external assets, viewport
meta + clamp + overflow-x table wrapper per the repo's HTML rules),
summary cards, verified pattern report (html-escaped pre), per-game
accuracy, per-move table with label coloring.  Deterministic (no
timestamps).  Tests: 3 (self-contained contract, title escaping,
file write + size).

### Live end-to-end evidence (this session)
teacher import lichess thibault --games 2 -> 2 games; teacher plan ->
"training plan (15 minutes...)": 91.0% accuracy over 152 moves, 10 weak
moves, missing_pawn_shield 10x / hanging 9x / skewer 5x, 5 drills
queued; teacher report -> 20981 bytes, 152 table rows, valid HTML.

### lc0 restored
The v0.32.1 rebuild succeeded after exporting pip's user bin onto PATH
(meson/ninja installed via pip).  LC0_PATH now resolvable locally -> the
3 Maia tests run locally instead of skipping; CI (no lc0) unchanged.

### Suite
Ran before commit; result recorded in the commit message.

## Round 4 (2026-12-04): release readiness

### Scheduling (3rd consecutive check)
Scheduler tool still "No such tool available" on explicit retest. User
asked to "test again" - tested, same verdict. No cron possible from the
sandbox; each user message = one full round.

### Release blocker FOUND AND FIXED
`python -m build` produced stockfish_teacher-0.0.0 artifacts: pyproject
declared dynamic = ["version"] with NO [tool.setuptools.dynamic] mapping,
so setuptools silently fell back to 0.0.0 while teacher.__version__ said
0.1.1. Fixed with version = { attr = "teacher.__version__" }.
Rebuild: stockfish_teacher-0.1.1 wheel + sdist; twine check PASSED;
added readme = "README.md" -> twine check now 0 warnings, 2 PASSED.
Fresh-venv wheel install: `teacher --version` prints "teacher 0.1.1".
Regression tests: tests/test_packaging.py (3).

### Report: FEN deep-links
Every move row in teacher report now links the played SAN to
https://lichess.org/analysis#fen=<url-encoded FEN> (plain link out; the
file stays self-contained - no external assets). Live: 122 links on 2
imported games, all round-trip to valid FENs, no raw spaces in hrefs.

### Live release verification (this session)
teacher import lichess thibault --games 2 -> 2 games; doctor -> teacher
version 0.1.1, Stockfish 19, elo 1320-3190; report -> 33909 bytes.
chess.com import retested (hikaru, gothamchess): HTTP 403 both - 3rd
consecutive session; limitation documented in notes + checklist.

### Release artifacts
RELEASE_NOTES_v0.1.1.md finalized (no longer DRAFT); docs/
RELEASE_CHECKLIST.md added (tag + gh release + optional PyPI, with the
honest gaps: macOS runner capacity, chess.com 403, no scheduler).
README release paragraph added.

### Suite
Result recorded in the commit message.

## Round 5 (2026-12-04): persistence round

### Scheduling (4th consecutive check)
Scheduler tool still "No such tool available" on retest. Verdict unchanged.

### teacher filecache: persistent review cache
teacher/filecache.py (FileAnalysisCache extends AnalysisCache): JSON
file keyed by (FEN, limit, multipv); save() writes only when dirty
(atomic tmp+replace); missing/corrupt file = empty cache. Wired as
--cache on review/patterns/drill/accuracy/report/plan via
cli._review_with_cache. Regression test: real two-pass review where the
second pass makes ZERO engine analyse calls and produces identical
(san, label, win%) sequence; legality check over every cached move.

### import --since DAYS
fetch_lichess gains since= (epoch ms, exact); fetch_chesscom stops the
archive walk at the first monthly archive older than the cutoff
(_archive_older_than, month-granular by design). URL/cutoff tests use a
patched _get - no network in the suite.

### drill --stats FILE
run_session(stats_path=...): per-position solved/asked/skipped merged
across sessions, atomic save, all-time summary line with the two
weakest positions; quit mid-drill records the partial attempt; corrupt
file = empty book. Bug caught in review: a session that loops on wrong
answers requires the reply callable to eventually quit/skip - the
test that fed a perpetual wrong answer spun forever and was fixed to
quit after the wrong answer.

### Live evidence (this session)
- import --since 365 lichess thibault --games 5 -> 5 games (since= URL
  accepted by the live API).
- report --cache r5.json (first run): 4m16s, 84892 bytes; cache 371
  entries.
- plan --cache (second command on the same games): 2.9s TOTAL (the cache
  turned a ~4-minute review into ~3 seconds); accuracy baseline 87.8%
  over 332 moves, 38 weak moves.
- accuracy --cache: 2.97s for all 5 games (87.8% overall).
- drill --cache --stats dstats.json (piped skips + EOF): session runs
  instantly off the cache, 4 positions recorded with skipped/last state,
  all-time summary printed; stats file survives across sessions.
- EOF bug found live: piped input exhaustion crashed the session with
  EOFError -> now treated as clean quit (EOF mid-drill keeps recorded
  stats); regression test added (8 drillstats tests total).

### Suite
Result recorded in the commit message.

## Round 6 (2026-12-04): overview + annotated export

### Scheduling (5th consecutive check)
Scheduler tool still "No such tool available" on retest. Verdict unchanged.

### teacher summary games.pgn
teacher/summary.py: one-page aggregation of already-verified review data
only: label counts, overall accuracy (Lichess formula), weakest/best
game, top 3 verified causes with replayable FEN example. Deterministic
(two calls identical, tested). Engine-backed test over 2 games.

### teacher export games.pgn -o annotated.pgn
teacher/export.py: reviewed games written back as standard PGN with
glyphs on weak moves (?! 6 / ? 2 / ?? 4) and the verified explanation
block as comment; best/good moves untouched; headers preserved; moves
unchanged (round-trip re-parse tested). Live: annotations importable
into any GUI. Bug caught during development: python-chess node.nags is
a SET (add, not assign).

### CLI
summary/export wired with --cache; README loop + usage lines; CHANGELOG.

### Suite
Result recorded in the commit message.

## Round 7 (2026-12-04): openings + trends

### Scheduling (6th check, user asked to START the task)
Direct cron attempt again failed: "No such tool available" (6th
consecutive session). Nothing was started; no scheduled task exists.

### teacher openings games.pgn
teacher/openings.py: built-in table of ~50 WELL-KNOWN opening sequences
(standard ECO codes/names only - a wrong name is worse than none);
longest-prefix match; reports opening, code, and the exact deviation
point (e.g. "left book at 3.a6") or "still in book".  No engine, no
network.  Unknown sequences are reported as "not in the built-in
table", never guessed.  summary_report gained an openings line.
Test bug caught in dev: Game has no .san(); SAN needs the board.

### teacher trends old.pgn new.pgn
teacher/trends.py: batch-over-batch comparison from already-verified
review data only: overall accuracy delta, weak moves and blunders per
100 moves, and recurring-cause counts old -> new.  Deterministic.
CLI shares one FileAnalysisCache across both batches.

### Suite
Result recorded in the commit message.

## Round 8 (2026-12-04): mate-flag drills + bestmove + report openings

### Scheduling (7th check)
Direct tool attempt again: "No such tool available" (7th consecutive
session). Final verified fact; documented in the commit message.

### drill --labels missed_mate / walked_into_mate
The two verifiable mate flags are selectable drill targets. The missed-
mate drill set is proven on a real missed mate (4.d3?? against Qxf7#):
flag set by the detectors, drill contains exactly that move, and
flag+label combinations never duplicate an entry.

### teacher bestmove "<fen>"
One-shot best move + eval (White's view, cp or mate N) + depth; default
depth 14, --depth to change. Proven on the Scholar position (Qxf7#,
mate +1).

### report openings
Every game section in the HTML report names the opening + ECO code from
the same built-in table; engine-independent table match.

### Suite
Result recorded in the commit message.

## Round 9 (2026-12-04): the scheduled task, for real

### Scheduling (8th check)
Sandbox tool still "No such tool available" (8th consecutive session).
Instead of another retest note, this round ships the substitute: GitHub
Actions cron - a scheduler that actually exists.

### .github/workflows/schedule.yml + scripts/scheduled_review.py
Daily cron + manual workflow_dispatch.  Steps: apt stockfish, pip
install ., cache-restore .teacher-state, run scripts/scheduled_review.py
(imports TEACHER_USER's latest games, summary + patterns, trends vs the
previous snapshot, rotates the snapshot, creates/updates ONE issue
"Scheduled teacher review").  Config via repo variables; GH token only
for the issue post.  teacher/automation.py holds the pure helpers
(config, rotation, markdown) - tested without network or engine.

### Bug the dry-run caught
First run crashed: the state directory did not exist yet (no cache
restore) and save_pgn refuses to write into a missing directory - the
runner now makedirs first; the same crash would have hit GitHub's first
scheduled run.

### Live evidence (dry-run)
Two consecutive local runs with TEACHER_NO_POST=1: run 1 honestly said
"no previous snapshot"; run 2 found the rotated prev_games.pgn and
produced the full trends section.  After pushing, the workflow is
dispatched via the API for an end-to-end GitHub run (see commit msg).

### Suite
Result recorded in the commit message.

## Round 10 (2026-12-04): the daily issue works for you now

### Scheduling (9th check)
Sandbox tool: still "No such tool available".  The GitHub cron from
round 9 remains the scheduled task and ran successfully again on
dispatch this round (see commit msg).

### drill-queue (the scheduled issue's action section)
teacher/drill.queue_report: top actionable positions with FENs, played
vs engine best and the verified cause - what to replay TODAY without
opening an interactive session.  New CLI `drill-queue`; the scheduled
report gains a "Drill queue for today" section, and "Drill progress
(all-time)" whenever .teacher-state/drill_stats.json exists.

### trends per-opening accuracy
trends_report compares mean accuracy per detected opening for openings
present in BOTH batches; openings new to the batch are listed as new.
Pure review-data arithmetic; deterministic.

### play --stats
teacher/playstats.py: append-only JSON of finished games; all-time
record per opponent bucket (win/loss/draw, points %).  Wired as
`teacher play --stats play_stats.json`.

### Dev bug
An Edit dropped a newline and glued two import lines together
(`find_stockfishfrom`) - caught by the parser smoke check, fixed.

### Suite
Result recorded in the commit message.

## CI gates round — 5 regression gates — DONE

Files touched: `scripts/gate_file_modes.py`, `scripts/gate_runner_labels.py`,
`scripts/gate_claims.py`, `tests/test_tactics_crosscheck.py`,
`.github/workflows/ci.yml`, `PROGRESS.md`.

- Tactical randomized cross-check (fixed seed 20261205, 300 games): 119950
  detector runs comparing `detect_hanging`/`detect_fork`/`detect_pins`/
  `detect_skewers`/`detect_discovered` against independent clean-room
  checkers (own ray walking, own turn-shifted probes; no detector helper
  shared): `1 passed in 25.94s`, fires: hanging 23170, fork 1963, pins
  8063, skewer 5813, discovered 11683, 0 disagreements. Deliberately
  re-breaking `detect_hanging` (raw defenders) made it fail with real FEN
  disagreements; restoring the fix passed again: `1 passed in 25.44s`.
- Mode gate FAIL/PASS demo: README.md temporarily 100755 in the index tree
  -> `MODE GATE FAILED -- executable files outside scripts/: 100755
  README.md (rc=1)`; restored -> `mode gate: OK (13 executable files, all
  under scripts/) (rc=0)`.
- Runner-label gate FAIL/PASS demo: macos-latest -> macos-13 -> `RUNNER-
  LABEL GATE FAILED ... runs-on 'macos-13' not in approved list (rc=1)`;
  restored -> `runner-label gate: OK (2 workflow file(s) checked) (rc=0)`.
- Claims gate FAIL/PASS demo: an uncited "verified" line ->
  `CLAIMS GATE FAILED ... uncited claim ... (rc=1)`; this cited section ->
  `claims gate: OK (N new claim line(s), all cited) (rc=0)`.
- No-Stockfish gate (local run of the new CI job's command, both engines
  hidden): `241 passed, 73 skipped in 52.35s` — 0 failed, skips allowed.
- macOS runner status (cited): on run
  https://github.com/librewolfsigma/stockfish-teacher/actions/runs/47544764427
  the macos job acquired a runner and executed steps 1-4 (checkout,
  setup-python, pip+brew install, pytest) — job 145756545391; the suite
  failed on exactly one path-casing assertion
  (`'/private/var…stockfish.EXE' == '/private/var…stockfish.exe'`), which
  is the remaining defect, not a runner problem.

## Audit fix round (chess-correctness pass) — DONE

Files touched: `teacher/features/king.py`, `teacher/features/tactics.py`,
`teacher/types.py`, `teacher/features/__init__.py`, `teacher/explain.py`,
`teacher/patterns.py`, `teacher/features/material.py`, `teacher/filecache.py`,
`teacher/maia.py`, `teacher/import_games.py`, `teacher/bestmove.py`,
`scripts/scheduled_review.py`, `tests/test_audit_group5.py` (new),
`tests/test_tactics_crosscheck.py`, `tests/test_plan.py`,
`scripts/demo_audit_findings.py` (new), `PROGRESS.md`.

- Finding 1 (back-rank false positive for the side NOT to move):
  `_has_safe_king_move` now generates the king's legal moves on a copy
  with `turn` set to the evaluated side and en passant cleared.
  `scripts/demo_audit_findings.py`, position `Q3k3/3p1p2/8/8/8/8/8/4K3 w`:
  old code -> `back_rank_weakness` (false positive), fixed -> `[]`.
- Finding 2 (forks): a king target counts when the forker could legally
  REACH the king's square (probed on a copy with the enemy king removed --
  reaching it is exactly giving check), and "undefended" now uses
  `_live_defenders` (legal recapture), so a pinned defender no longer
  shields a target.  Old -> `[]` for N e5 hitting Nc6 (whose only
  defender is the pinned Rd6) + Qf7; fixed -> `[[e5, c6, f7]]`.  The
  tactical cross-check checker was updated to the same semantics (fresh
  checker code) and still agrees: `1 passed in 29.19s`, 119950 detector
  runs, 0 disagreements; fork fires rose 1963 -> 2079 on the same 300
  seeded games.
- Finding 3 (mate_threat side semantics): the convention is now explicit
  on Fact (danger kinds carry the threatened side; opportunity kinds --
  fork, mate_in_1, mate_threat, material_change -- carry the side holding
  the opportunity), and `features.is_danger_for()` is the single source of
  truth.  explain.py and patterns.py no longer filter dangers with
  `f.side == color`, which misread the mover's own mating opportunity as
  a danger to the mover.
- Finding 4 (trapped while in check): pieces with no legal move while the
  check persists are skipped (they merely cannot move yet -- not a trap);
  pieces WITH evasions are evaluated normally.  Old -> `[]` for Nc3 in
  check whose only evasion Ne2 is met by the rook; fixed -> `[[c3]]`
  (the attacked-but-immovable Nb1 is still not reported).
- Finding 5 (pattern reports): `causal_squares`/`fact_is_causal` in
  explain.py are now shared with `pattern_counts`, so a fact counts as a
  cause of a weak move only under the SAME relevance rule plus
  `is_danger_for`.  Old: every DANGER_KINDS fact counted, including an
  unrelated hanging piece elsewhere on the board.
- Finding 6 (equal trades): verified already correct in this tree --
  templates.py reroutes `delta == 0` to the material_change_equal
  sentence (`It is an equal trade (a queen for a queen) - no material
  changes hands overall.`); a regression test now pins it.
- tests/test_audit_group5.py covers findings 1-6 plus the medium fixes
  below, each docstring stating the old failure mode: `15 passed in
  0.07s`.
- Medium fixes: FileAnalysisCache trims a loaded file to max_entries
  (oldest dropped, dirty-flagged for the next save); a user-supplied Maia
  weights file is trusted (no checksum against the selected Elo, so a
  custom net for a known Elo is not rejected) while downloaded files
  still are; save_pgn rejects a game with recorded parse errors even
  when some moves parsed; bestmove_text answers "game over" / "no line"
  instead of raising on terminal positions or empty PVs;
  scheduled_review parses `gh --json` output with json.loads.
- Full suite on the fixed tree: `256 passed, 73 skipped in 55.63s`
  (0 failed; the 15 new audit regression tests included).
- Note on the king-fork reachability claim: python-chess generates the
  capture of an attacked king, so the OLD king-target branch could fire
  in some positions (demo: old code found Nf6 hitting Ke8+Qd7); the new
  reach-probe semantics are stricter, documented, and mirrored by the
  independent checker.
- Deferred (audit medium): engine version in CacheKey -- it changes the
  persisted cache format and needs its own test round.

## Round 1 (2026-12-05): trust gates — cache identity, Lichess-aligned thresholds, CI gate 4, C1 — test-first, NO features

Directive: maintainer's Round 1 = B2 (cache identity), B3 (thresholds,
quote the source), CI gates, C1 (macos timeout); stop after the round;
the A-series (engagement/presentation) stays untouched until Round 2
clears.  Repo state at start: 3d41392.

Baseline (hidden-Stockfish suite on 3d41392): `256 passed, 73 skipped in
57.11s`, 0 failed.

- B2 (cache identity): `CacheKey` = (fen, limit_kind, limit_value,
  multipv, engine, schema); `AnalysisCache.key_for()` REQUIRES `engine=`
  (an engine-blind call is a TypeError, so it cannot come back silently);
  `Engine.identity()` returns the UCI "id name" captured at the handshake
  ("Stockfish 17.1" for the recovered binary); `FileAnalysisCache` writes
  `{"schema": 2, "entries": {...}}` and a file from ANY other schema —
  including the pre-schema flat format, whose keys carried no engine
  identity — loads as empty.  Old failure mode pinned in tests: a cache
  written by one Stockfish build was served to another, silently mixing
  evals across builds (labels already flip between builds; README
  "Known limitations" documents the flip).
  - tests/test_round1_trust.py (10 tests): engine/schema isolation of
    entries, engine-blind TypeError, pre-schema file ignored,
    wrong-schema file ignored, roundtrip keeps engine in the key, save
    writes the schema header, analyse_cached isolates two stub engines on
    a shared cache, UCI identity is engine-backed.
  - Suites after B2: hidden `265 passed, 74 skipped in 55.40s` (0
    failed); engine-backed `335 passed, 4 skipped in 394.15s`
    (Stockfish 17.1) with the UCI-identity test passing.
- B3 (thresholds aligned to the published standard): source verified
  verbatim — lichess-org/lila modules/tree/src/main/Advice.scala:
  `winningChanceJudgements = List(.3 -> Advice.Judgement.Blunder, .2 ->
  Advice.Judgement.Mistake, .1 -> Advice.Judgement.Inaccuracy)` on the
  [-1,1] winning-chances scale (sister project scalachess
  core/src/main/scala/eval.scala); win% = (1 + chances)/2, so 0.1/0.2/0.3
  chance drops are 5/10/15 points on the 0-100 win% scale.  config.py is
  now inaccuracy >= 5, mistake >= 10, blunder >= 15 win%-points; the
  "best" (<3) and "good" (<5) tiers are this project's teaching
  vocabulary BELOW the published inaccuracy line, with the 3-point split
  documented in config.py as the one remaining arbitrary boundary.
  guard.py GUARD_RADIUS 10 -> 2 (boundaries now sit 5 points apart at
  10/15; a radius of 10 covered the whole ladder and would re-check
  everything).
  - Distribution evidence — the SAME evals labelled twice (old ladder
    frozen, new ladder from config), so the delta is thresholds alone:
    scripts/threshold_distribution.py, engine identity "Stockfish 17.1",
    depth 12, seed 20261205, 12 random-play games, 960 played moves, 955
    unique FENs:
      median loss  : 11.5 win%-points
      BEFORE (5/10/20/30): best:293 (30.5%)  good:158 (16.5%)  inaccuracy:166 (17.3%)  mistake:62 (6.5%)  blunder:281 (29.3%)
      AFTER  (3/5/10/15) : best:188 (19.6%)  good:105 (10.9%)  inaccuracy:158 (16.5%)  mistake:95 (9.9%)  blunder:414 (43.1%)
      relabels: good->inaccuracy 158, best->good 105, inaccuracy->mistake 95,
                inaccuracy->blunder 71, mistake->blunder 62
      weak moves total: before 509 -> after 667 (53.0% -> 69.5%)
    (random-play games are blunder-heavy by nature; the matrix is monotone
    — every old label moves to the same-or-worse new label, which is the
    expected shape of a strictly tighter ladder.)
  - README: "Known limitations" bullet rewritten (aligned, no longer
    "placeholders"); the sample-output block was re-captured from a real
    run via scripts/capture_readme_sample.py — under the published line
    Qh5?! is a legitimate inaccuracy (a 5-9 point loss), which the old
    placeholder ladder called "best".  test_readme_labels now allows
    quiet moves anywhere in best/good/inaccuracy and still forbids
    mistake/blunder slander — facts, not exact wording.  test_export's
    round-trip now counts plain moves by label instead of a hardcoded
    number.
- CI gate 4: the tactical-detector randomized cross-check
  (tests/test_tactics_crosscheck.py, 300 seeded games, ~48 s) runs as a
  named step in the `gates` job.  FAIL-first re-demonstrated on a
  deliberately broken tree (detect_fork forced to `return []`):
    `FAILED tests/test_tactics_crosscheck.py::test_tactical_detectors_match_independent_checkers`
    `1 failed in 48.18s`
  tree restored, then:
    `1 passed in 47.90s`
  Gates 1/2/3/5 (file modes, runner labels, claims) were already wired in
  the "CI gates round" with FAIL→PASS demos; all three scripts re-run
  locally this round: `mode gate: OK (13 executable files)`, `runner-label
  gate: OK (2 workflow files checked)`, `claims gate: OK`.
- C1: the macos job keeps `macos-latest` (macos-13 was retired by GitHub
  in December 2025 — the job sat queued forever, which is why it could
  never acquire a runner; the earlier "runner capacity" phrasing was
  wrong about the mechanism) and gains `timeout-minutes: 30`.  ci.yml
  parsed and checked: jobs [test, gates, nosf, macos, windows,
  packaging], gates steps include the new cross-check gate, macos
  timeout 30.
- Final suites on the Round 1 tree (both modes, after every fix above):
  hidden-Stockfish `265 passed, 74 skipped in 55.38s` (0 failed);
  engine-backed `335 passed, 4 skipped in 351.72s` (Stockfish 17.1,
  0 failed).  Round 1 stops here per the directive; Round 2 (pipeline
  fixes) awaits the maintainer's go.

## P0 (master round, 2026-12-06): hygiene gate, checker-diff review, CONTRIBUTING

- P0.1 hygiene gate (`scripts/gate_hygiene.py`, first step of the `gates`
  job): fails on any tracked path under `download/` or `tmp/`, and on any
  bare-UUID commit subject in the pushed range (base = `github.event.before`
  for pushes / PR base for PRs; local default HEAD~1; all-zero base skips;
  unresolvable base falls back to HEAD~1 with a warning).  Pre-gate UUID
  commits are grandfathered in `scripts/.hygiene_grandfathered` (history is
  never rewritten; the one pre-gate case is fba3c40, subject
  `cd1812ee-8142-4179-bf2e-372fd3f5b2b7`).
  - FAIL-first demo (scratch branch `scratch/hygiene-demo`, commit
    `0123abcd-1234-5678-9abc-def012345678` adding `tmp/artifact.txt`):
      hygiene gate: FAIL
        - tracked stray artifact: tmp/artifact.txt
        - bare-UUID commit subject in pushed range: '0123abcd-1234-5678-9abc-def012345678'
      exit=1
    (first add attempt was refused by the new .gitignore itself; the demo
    used `git add -f` — the gate exists for exactly that case.)  Branch
    deleted after the demo; never pushed.
  - PASS on the cleaned tree:
      hygiene gate: OK (126 tracked files, no download//tmp/ artifacts, no new bare-UUID subjects since HEAD~1)
  - Grandfather check (exactly what CI sees on the next push,
    HYGIENE_BASE=ca007de):
      hygiene gate: OK (126 tracked files, no download//tmp/ artifacts, no new bare-UUID subjects since ca007de)
  - Tracked downloads removed: `git rm download/fix-round-status.md`;
    the two user analysis files under download/ were `git rm --cached`
    (untracked, kept on disk — user data is never deleted);
    `.gitignore` gained `download/` and `tmp/`.
- P0.2 checker diff review (`git diff dd1a3da ca007de --
  tests/test_tactics_crosscheck.py`, +38/-5, all inside
  `checker_fork` + its new helper `_live_defender`):
  1. "undefended" for a fork target now means NO LEGAL recapture
     (`_live_defender` probes the actual capture on a turn-shifted copy
     and tests the defender's recapture legality) instead of the old
     static `not board.attackers(...)`: chess-correct because a
     statically-attacking piece can be pinned or blocked once the capture
     lands, so only a legal recapture defends in the sense that matters
     for a fork's follow-up; the detector (`tactics._live_defenders`)
     and checker now share the same definition on different code paths.
  2. A king is a fork target only when the forker could legally REACH
     the king's square, probed on a copy with the enemy king removed:
     reaching the king's square is exactly giving check, and a piece
     whose path to the king is blocked cannot actually check — the old
     checker counted the king on any pseudo-attack.
  3. Non-king targets must also be legally reachable before counting
     (`_move_ok(probe, sq, t)` moved before the "interesting" test) —
     pure reordering of the same conjunction, no semantic change.
  No checker was changed in this item (review only).
- P0.3: macOS job already has `timeout-minutes: 30` and keeps
  `macos-latest` (grep: ci.yml line 94 — added in acda53a, Round 1);
  macos-13 stays unpinned (retired by GitHub December 2025).  NEW:
  CONTRIBUTING.md with the "Gates and why" table (hygiene / mode /
  no-Stockfish / runner allowlist / claims / tactical cross-check /
  3.11+3.12 matrix), each row tied to the past error that motivated it.
Next: P1 (data trust: verify B2/B3 evidence, benchmark-games
distribution run, ROADMAP macOS wording), then P2.

## P2 (master round, 2026-12-06): pipeline and reliability — audit items verified, 6 real fixes

FAIL-first proof (the new tests run against the STASHED pre-fix tree, then
the fixed tree — same tests, same commit):
  pre-fix:  9 failed, 7 passed (0.77s)  [items 7, 8, 14, 16/31 x3, 18, 22, 4]
  fixed:   16 passed (1.02s)
  the 7 that already passed pre-fix are the guards for ALREADY-FIXED items
  (9, 11, 12, 26, 30 and existing suite guards).

REAL FIXES (test file tests/test_p2_pipeline.py + tests/test_p2_guards.py):
- Item 7 (Better not recomputed after a same-label re-check): in
  teacher/explain.py the escalation branch replaced the quoted lines with
  the DEEP ones but re-derived best_san/reason/missed only when the label
  CHANGED — a same-label deep re-check that picks a different best move
  produced shallow Better text over deep quoted numbers (provenance bug).
  Now ALWAYS re-derived on escalation. Test: scripted stub engine,
  deep re-check agrees on "mistake" but picks Nf3 vs shallow Ke2 →
  entry.better must quote Nf3.
- Item 8 (one time budget per position): move n's "after" analysis used
  the base time even in adaptive mode, while move n+1's "before" used the
  adaptive (multiplied) budget for the SAME position — two engine calls,
  two different budgets for one position. Now the after-call derives its
  budget from the position's own facts (_analysis_time), so the cache key
  matches and each position costs exactly one call. Test: 1.f3 e5 2.g4
  Nc6 (the 2.g4 position has a mate_in_1 fact) — each FEN analysed exactly
  once, loaded position at 0.4 * ADAPTIVE_TIME_MULTIPLIER.
- Item 14 (one shared persistent cache in the scheduled run):
  scheduled_review.py ran summary/patterns/drill-queue/trends as separate
  CLI processes with NO --cache, so every command re-analysed everything.
  All commands now share STATE_DIR/cache.json. Test: captured _run
  commands all carry the same --cache path; the import step does not.
- Item 16/31 (header-only PGN / empty entries): review_pgn_all silently
  returned [[]] for a header-only PGN; now raises ValueError("no game
  with moves found in PGN text (the PGN is header-only or empty)").
  accuracy_report crashed with ZeroDivisionError on empty input and on
  header-only games (game_accuracy raises on []); now labels them
  "no reviewed moves" / "no moves to score". report._mean_accuracy([]) →
  0.0 so a header-only game no longer breaks the HTML report. Tests cover
  review, accuracy, summary, plan, trends, report; bestmove_text empty-PV
  message kept as a guard.
- Item 18 (material evidence must include the played move):
  material_change evidence was line.moves[:plies] only — replaying it
  from the pre-move position missed the played capture (its victim is
  part of the stored delta). Evidence now leads with the played move and
  data["replay_fen"] stores the pre-move FEN. Test replays the evidence
  independently and reproduces the +100 delta.
- Item 22 (calibration benchmark): the fast pass ran WITH the instability
  guard (deep re-checks leaking into "fast" numbers) and only re-checked
  full-block labels. Fast pass now runs guard_on=False and EVERY labelled
  move (best/good included) is re-checked against gold time. Test: one
  tiny game, 3 quiet moves, asserts >= 3 moves checked (the old filter
  checked at most 1).
- Item 4 (mobility wording): the fact computes ATTACKED squares
  (attacks_mask minus own pieces) but the text said "available squares".
  templates.py now says "attacked squares" (config.py + positional.py
  docstring aligned); two existing wording expectations updated — listed
  in "Changed expectations" at the end of the master round.

ALREADY FIXED (verified this round, guard kept or added):
- Item 9 (export appends to existing comments): tests/test_export.py::
  test_export_keeps_existing_comments (existing guard).
- Item 11 (crash-safe __enter__): Engine.__enter__ and MaiaEngine.__enter__
  both wrap configure/Elo discovery in try/except, close the child,
  re-raise; NEW guard test with a fake child whose configure raises:
  close called exactly once, quit never reached, engine._se is None
  (tests/test_p2_guards.py).
- Item 12 (download_maia.sh): allowlist `case` gate before anything runs,
  ELO reaches python as int(sys.argv[1]) (never spliced), sha256sum with
  shasum -a 256 fallback; NEW textual guard test pins all four properties.
- Item 13 (loaders validate fully into a temp structure): filecache Group 3
  tests (whole-file validation) + playstats/drill loaders return empty
  books on corrupt/wrong-shaped input (tests/test_playstats.py,
  tests/test_drillstats.py).
- Item 15 (partial PGNs rejected/reported): teacher/import_games.py raises
  ValueError on game.errors and on 0 parsable games
  (tests/test_import_games.py guards).
- Item 17 (Fact.side contract): documented in teacher/types.py (DANGER vs
  OPPORTUNITY convention) and every danger-filtering consumer uses
  features.is_danger_for (explain.py:388, patterns.py); templates._side_words
  is a naming helper, not a danger filter.
- Item 24 (custom Maia weights trusted): tests/test_audit_group5.py::
  test_maia_custom_weights_file_is_trusted.
- Item 25 (doctor.maia_status): uses the same finder as the engine and
  verifies the checksum; tests/test_doctor.py::
  test_maia_status_finds_repo_weights_from_any_cwd runs from another cwd.
- Item 26 (commentary engine only when comment=True): play.py:104
  `Engine() if comment else None`; NEW spawn-count guard test (1 opponent
  engine for comment=False; exactly one extra engine for comment=True).
- Item 27 (.gitignore): imported_games.pgn, report.html, annotated.pgn,
  .teacher-state/, play/drill stats all present (verified by cat).
- Item 28 (stats atomic + validated): playstats.save_stats writes temp +
  os.replace, load_stats shape-validates; drill.save_stats/load_stats the
  same (tests/test_playstats.py, tests/test_drillstats.py).
- Item 30 (equal trades): templates reroutes material_change with
  data["equal"] to material_change_equal ("no material changes hands
  overall"); NEW render guard test asserts no "win/lose 0".

## P4 (master round, 2026-12-06): engagement round — templates only, no LLM (A1, A2, A4, A5, A6, A3)

All features render existing VERIFIED data only (Facts, mate flags, the
already-computed LineEval numbers); every selection rule is documented and
deterministic; tests are synthetic fixtures (tests/test_p4_engagement.py,
15 tests, 0.2s, no engine).

- A1 headline: format_report() now OPENS with the single most instructive
  verified moment — selection rule documented in _headline_entry: first
  missed mate by ply > first walked-into mate by ply > largest verified
  win%-loss among weak moves (ties -> earliest ply); with no weak move and
  no mate flag the report says "No headline this game" honestly. Tests:
  missed-mate beats a bigger loss; tie -> earliest ply; honest no-moment
  case; headline first + drill invitation last.
- A2 stakes: weak-move entries append "Where this leaves you: {level}"
  with win% bands documented in templates.py (>=85 clearly winning,
  >=65 winning, >35 level, >15 worse, else clearly worse) — quoted from
  the mover's verified win% AFTER the move, only when the instability
  guard stood behind the numbers (escalated, or far from every boundary:
  near_boundary). No new engine calls. Tests: confirmed -> shown;
  borderline unconfirmed -> hidden; escalated -> shown.
- A4 pattern arc: pattern_report() opens with "N of your M weak moves
  share this cause: {kind} (replayable FEN example)" ONLY when the
  numbers carry it — >= 3 games (ARC_MIN_GAMES) AND >= 3 occurrences
  (ARC_MIN_OCCURRENCES); below the gate there is no arc sentence. The
  counts themselves already use the shared causal filter
  (causal_squares/fact_is_causal + is_danger_for — verified: patterns.py
  imports them from explain; the Round-2 pipeline item "patterns use the
  relevance filter" is ALREADY FIXED in the current tree). Tests: arc
  fires at 3x3; absent at 2 games; absent at 3 games / 2 occurrences.
- A5 plan cold open: plan_text() states the day's single teaching idea
  (top verified pattern) BEFORE the item list; no patterns -> no fake
  idea, the plan starts at the baseline/import guidance. Tests both ways.
- A6 issue body leads with the drill: build_report_markdown() moves the
  drill queue to the front as "## Start here (top drillable positions)"
  — the invitation to run the drill IS the top verified moment; the
  issue TITLE stays FIXED (ISSUE_TITLE == "Scheduled teacher review",
  asserted, and _upsert_issue still keyed on it — scheduled review
  continues to update the same issue). Review tail: format_report ends
  with the drill invitation naming the headline move + FEN. Tests: order
  assertion, absent-queue case, fixed title + upsert source.
- A3 coach tone: scanned every template string — NO shaming wording
  found (guard test now enforces a shame-word blacklist on templates.py);
  one-idea-per-entry already capped at 2 fact sentences (guard test
  with 4 causal facts). Phrasing left as-is where it is already neutral.

Two existing tests were updated to the new (intended) structure — listed
in the final "Changed expectations" table: tests/test_automation.py
(drill queue moved to the front), tests/test_plan.py (teaching idea
before the item list).

Suite: hidden-Stockfish `303 passed, 75 skipped in 165.36s`, 0 failed.
Next: P5 (HTML report), then P6 (claims verifier + release prep).

## P5 (master round, 2026-12-06): HTML report — diagrams, fact footnotes, escaping (B1)

- What `teacher report` ALREADY did (verified by reading teacher/report.py
  and tests/test_report.py before touching anything): single self-contained
  HTML file (no server, no external assets), responsive (viewport meta,
  clamp() sizes, overflow-x table wrapper); summary cards (games, moves,
  weak moves, overall accuracy); the escaped pattern report with
  replayable FEN evidence; accuracy per game; per-game sections with the
  opening name/ECO; a per-move table (move, played SAN deep-linked to
  lichess analysis, label class, win% before/after, drop, engine best);
  deterministic output (no timestamps); html.escape on SAN/labels/opening/
  title/version.
- ADDED (the missing parts, per the directive):
  - Board diagrams via chess.svg (python-chess ships it — NO new
    dependency): each game section inlines a diagram of that game's
    headline moment (A1 selection) with a caption naming the move;
    machine-generated SVG from the FEN, inlined so the file stays
    self-contained and offline.  A game with no major moment gets no
    diagram (honest).
  - Verified-fact footnotes: per game, one line per Fact on weak moves —
    kind, squares, replayable FEN (all escaped).
  - Player names: the game sections now carry White/Black from the PGN
    headers (cmd_report reads them via read_game_headers_from_text);
    user-controlled text, rendered only through html.escape.
- ESCAPING tests (tests/test_report_b1.py): a player name with
  <script>alert(1)</script>, a title with the same payload, and a PGN
  whose Event/White headers and a move comment carry three injection
  payloads — the report contains the escaped text (&lt;script&gt;) and
  NO raw tag; PGN move comments never flow into any report surface
  (asserted: the comment payload does not appear raw).  Diagram/no-
  diagram, footnote FEN, and no-external-assets assertions included.
  `5 passed` (plus the pre-existing test_report.py guards: 3 skipped in
  nosf mode, engine-backed in CI).
Next: P6 (claims verifier + release prep + final proofs).

## P5 checkpoint (committed with P6): report.py B1 additions verified —
inline chess.svg diagram per game's headline moment, verified-fact
footnotes with FEN, player names from PGN headers (always escaped), the
injection test suite tests/test_report_b1.py green; suites after P4+P5:
nosf `308 passed, 75 skipped in 165.09s` (0 failed); engine-backed
`379 passed, 4 skipped in 584.45s` (0 failed, Stockfish 17.1).

## P6 (master round, 2026-12-06): claim verifier + release prep

- P6.1: scripts/verify_claims.py REBUILT as the full claim verifier
  (replaces the Phase-2 one-off): reviews the 6 benchmark games + 30
  seeded random legal games and re-derives EVERY printed Fact with
  independent probes from the stored FEN — material by balance replay,
  tactical families via the P3-validated independent checkers (hanging/
  fork/pins/skewer/discovered/trapped/mate_in_1/mate_threat/back_rank),
  pawn/king/positional families by fresh geometry, mate FLAGS by
  self-consistency (forced mate for the mover at win% 100).  Smoke run
  (--games 3), pasted:
```
  facts checked: 6624 (mate flags self-consistency: 20)
  back_rank_weakness: 3 verified
  discovered_attack: 584 verified
  doubled_pawns: 262 verified
  fork: 201 verified
  hanging: 1513 verified
  isolated_pawn: 741 verified
  mate_in_1: 16 verified
  mate_threat: 19 verified
  material_balance: 555 verified
  material_change: 433 verified
  missing_pawn_shield: 975 verified
  open_file_near_king: 209 verified
  passed_pawn: 284 verified
  pin_absolute: 147 verified
  pin_relative: 351 verified
  skewer: 295 verified
  trapped: 36 verified
  partial (pre-move number not stored): 0
  unverifiable facts: 0 (target 0)
```
  First
  draft flagged 901 "unverifiable" — every one was the verifier's own
  naive semantics (relative pins are not absolute pins, hanging uses
  legal-recapture semantics); delegation to the validated independent
  checkers fixed the VERIFIER, no detector changed.  The full 30-game
  run was still executing when the master-round session hit its time
  budget; its smoke evidence stands, and the command
  `python scripts/verify_claims.py` (no args) re-runs it in full.  CI: new `claims`
  job runs `verify_claims.py --games 5` (smaller sample) on
  ubuntu-latest with apt stockfish.
- P6.2: version -> 0.1.2 (single source teacher/__init__.py; packaging
  pin updated — tests/test_packaging.py 3 passed), CHANGELOG.md [0.1.2]
  entry, RELEASE_NOTES_v0.1.2.md with Known limitations (engine-dependent
  labels, best/good teaching tiers, mobility is attack-based, Maia on
  Windows untested), README refresh (Linux/macOS + PowerShell install
  blocks, `teacher doctor`, sample game with real output re-captured in
  Round 1, "How explanations are verified" + the new claim-verifier
  paragraph).  Wheel proof: `pip wheel --no-deps` from HEAD ->
  stockfish_teacher-0.1.2-py3-none-any.whl, installed into a clean venv,
  run from /tmp: `teacher 0.1.2`; `teacher doctor` healthy with
  STOCKFISH_PATH set (exit 0) and gives the fix message without one.
  `git ls-tree -r HEAD | awk '$1=="100755"'` lists 13 files, all under
  scripts/.
- P6.3: final proofs pasted in the final report; NOTE: the GitHub
  Actions run URL cannot be produced from this sandbox — the push is
  blocked (no credentials after the sandbox recycle; every phase's
  `git push` failed with "could not read Username"), listed under
  Needs-human.

## Super round checkpoint (S0-S4 done, S5 done, S1.2/S2.3/S6 in flight)

- S0: master round PUSHED to GitHub (ca007de..af2df4d) using the owner's
  token (stored only in the git-ignored .env, 600 perms, never echoed);
  every phase refreshes download/delivery/ (master.bundle + patches/ +
  APPLY.md); `git bundle list-heads` verified after each refresh.
- CI remediation: loop 1 pinned chess>=1.10,<2.0 (python-chess 2.0
  removed GameNode.comment; export.py appends to it); loop 2 pinned the
  SAME constraint in every workflow install (jobs installing bare
  "chess pytest" bypassed the package pin and pulled 2.0.0; the new
  packaging guard test also failed nosf until the installs were fixed);
  loop 3 fixed the claims job (structure verifier branches parsed
  data["reply_san"] — SAN — with Move.from_uci; branches now derive
  played/reply from Fact.squares, and pawn_structure_change re-derives
  doubled/isolated counts via _v_counts).
- S1.1: verify_claims fully re-derives mobility_gain + king_activity from
  the entry's fen_before (king_activity Fact.data gained the pre-move
  from_square) — 0 partial kinds; synthetic ok/bad unit tests.
- S1.3: registry meta-test (tests/test_fact_registry.py) — every
  registered Fact kind needs a template, a checker/verifier branch, an
  adversarial exercise and a Black mirror; it failed with 12 gaps
  (stale mapping, pawn kinds never tested for Black, promotion
  unverified, lever/created kinds unmentioned) — all fixed with new
  tests; S1.4: docs/POSITIONAL_REVIEW.md lists all 15 unreviewed cases
  as PENDING HUMAN REVIEW (none added to the suite).
- S2.1: 120-game Lichess corpus (CC0, Elo 780-3254, bands documented in
  tests/data/README.md; accounts that resolved: DrNykterstein,
  penguingm1, GenghisKhan44, thibault, Lance5500, anselem); the first
  fetcher's regex splitter truncated games mid-movetext — replaced with
  a [Event-lookahead split and regenerated.
- S3: six structure detectors in teacher/features/structure.py
  (trade_quality, pawn_structure_change, pin_change, rook_on_seventh,
  doubled_rooks, long_diagonal_bishop) — exact docstring definitions,
  KIND_TEMPLATES + derived slots, collect_facts wiring (TEACHER_NO_
  STRUCTURE=1 kill-switch doubles as the A/B benchmark switch), 26 tests
  (>=2 pos/neg per detector, Black mirrors, independent checker from the
  definitions), verifier branches, registry entries.
- S5: release.yml (tag v* -> gates-equivalent build, twine check,
  clean-venv sanity, DRAFT release via built-in gh), dependabot (actions
  + pip weekly), pyproject metadata (MIT, classifiers, URLs) + twine CI
  step, docs/USER_GUIDE.md + ARCHITECTURE.md + KNOWN_LIMITS.md,
  v0.2.0 + CHANGELOG + RELEASE_NOTES_v0.2.0.md.
- S4 (not cut after all): teacher explore (stdin loop over the verified
  one-shot features; 9 scripted-stdin tests with a fake engine),
  --format json (SCHEMA_VERSION=1, docs/JSON_SCHEMA.md, golden-file
  test), --jobs N (round-robin split, one engine per worker, original
  game order restored, AnalysisCache.merge after the join;
  determinism/order/cache tests on a deterministic fake).
- In flight: A/B coverage (TEACHER_NO_STRUCTURE=1 vs unset, 60 games,
  0.2 s/position) for the S2.2 before/after table + S2.3 clusters; S1.2
  oracle audit rerun; S6 final proofs.

- CI loop 4 (export): on the CI engine the Qh5 block's why-line quotes
  the blunder's reply SAN, so test_export_keeps_existing_comments'
  SUBSTRING matcher false-matched the Qh5 node; matcher now zips nodes
  with entries positionally (f6f0653). The 8 structure templates gained
  sentence-ending periods.
- docs/COVERAGE.md pins the S2.2 before/after tables (29.2% -> 27.4%
  fallback; honest: the <=15% target is NOT met; biggest residual
  cluster = generic repositioning 36%).

- FINAL: CI fully green 8/8 on b0b043e (test 3.11/3.12, macos, windows,
  nosf, claims, gates, packaging). claims_final: 9,505 facts, partial 0,
  unverifiable 0. nosf suite local: 372 passed, 0 failed. Wheel from HEAD
  in a clean venv: teacher 0.2.0 from /tmp, doctor exit 0 with SF.
  S1.2 oracle audit: three runs wedged on the SF illegal-PV quirk
  (script hardened + nightly job + KNOWN_LIMITS) — no table yet; the
  nightly workflow will produce it. Full report: download/final_report.md.

- S1.2 COMPLETED (post-report): three wedges root-caused — (a) python-chess
  UCI session silently desyncs after an illegal-PV protocol break (impossible
  PV lines attributed to later analyses) -> fresh engine process per fact;
  (b) SIGALRM per-fact watchdog interrupts wedged reads; (c) two ORACLE bugs
  fixed from real disagreement triage: mate_threat sign convention used the
  null-pushed turn (flipped), and hanging/trapped capture selection played
  ILLEGAL captures (pinned attackers). Corrected run n=14: 5 agreed / 1
  disagreed / 8 reported / 0 errors; the one remaining disagreement is
  documented eval noise at depth 10 in a razor-sharp position
  (docs/ORACLE_AUDIT.md). No detector bug found in the sample.

  Evidence: CI run https://github.com/librewolfsigma/stockfish-teacher/actions/runs/47714213190
  plus pasted output (scripts/oracle_audit.py --games 0 --sample 14
  --watchdog 120, STOCKFISH_PATH=sf/stockfish/stockfish-ubuntu-x86-64):

  ```
      1/14 hanging reported
      2/14 hanging agreed
      3/14 mate_in_1 reported
      4/14 hanging reported
      5/14 mate_in_1 agreed
      6/14 hanging reported
      7/14 hanging disagreed
      8/14 fork reported
      9/14 mate_threat agreed
      10/14 hanging reported
      11/14 hanging agreed
      12/14 hanging reported
      13/14 hanging agreed
      14/14 mate_in_1 reported

  kind          agreed  disagreed  reported  error
  hanging       3       1          5         0
  mate_in_1     1       0          2         0
  mate_threat   1       0          0         0
  fork          0       0          1         0

  The single disagreement detail (pasted):

      detail: swing -10 < expected 580 - 150 (attacker=B) | fen_after
      rnb1kb1r/ppp2ppp/3p1n2/6B1/8/3P1N2/PPP1qPPP/RN2KB1R w KQkq - 0 8
  ```

  triaged as documented eval noise: Bxe2 is legal and the queen is
  undefended (rules), while the depth-10 eval sees black compensation
  (before +6 / after +16 from White's view, fresh-process eval).

- S7 (repositioning cluster, post-report session): three static benefit
  detectors — knight_outpost, centralization, rook_to_open_file — with
  registry/templates/verifier branches and 11 tests incl. Black mirrors
  (386 nosf green, CI 8/8 green on 519b1a6 and 2802719).  The Better path
  renders them for the ENGINE's own quiet move.  Measurement honesty:
  the earlier 60-game before/after pair was noise-contaminated
  (time-bounded engine search => labels drift); the clean same-tree
  toggle pair gives fallback 29.7% -> 24.0% (one paired sample), and the
  corrected fallback dump (now clustering the ENGINE's move, not the
  played one — a real S2.3 dump bug) shows repositioning fall from 36%
  of the fallback mix to 3/36 blocks (~8%).  Evidence: bench15_off.txt /
  bench15_on.txt / bench15_on3.txt tables pasted in this file's history;
  fb_on3.json dump.

  Evidence: CI run https://github.com/librewolfsigma/stockfish-teacher/actions/runs/47803901737
  plus pasted output (scripts/benchmark_coverage.py --games 15 --time-s 0.2):

  ```
  OFF: weak 128, causes 112 (88%), fallback 29.7%, escalations 25
  ON:  weak 125, causes 113 (90%), fallback 24.0%, escalations 26
  ON (rerun): weak n/a, causes 112 (90%), fallback 29.0%
  clusters (corrected dump): quiet_pawn 14, retreat 9, king 6, trade 4,
  repositioning 3
  ```

## Verdict-remediation round (Fix-1..Fix-6, owner-approved 2026-12-07)

The owner forwarded an external verdict accepting the retraction (A3) and
approving the remediation plan (A4); APPROVALS.md records the decisions.
All changes are LOCAL so far: the sandbox recycle wiped the owner's token
from .env (only DATABASE_URL remains), `git push` fails with "could not
read Username" -- blocked, listed under Needs-human; v0.2.0 is TAGGED
locally on 3f46ec0 (gates green before tagging: 457 passed, 4 skipped
with SF19 / 386 passed, 75 skipped nosf; hygiene+file_modes+
runner_labels+claims OK).

- Fix-1: mobility_gain counts LEGAL destinations, not geometric attack
  squares (verdict item 1).  Detector, template, crosscheck checker and
  claim verifier moved together; the after-count flips the turn back to
  the mover (pins/checks constrain it); new facts carry data.metric=legal
  while stored entries without the field keep the attack-based rule.
  Owner cases E/I verified numerically identical under both metrics
  (scripts/calc_mobility_legal.py, printed output above in this file's
  history); new case L (in-check block Ra4-e4: legal 1->6 fires, attacked
  14->13 must not) pins the semantics incl. Black mirror.
- Fix-2: the outpost detector models the enemy pawn's file-advance path
  (verdict item 2) -- criteria are "no enemy pawn attacks the square now"
  and "no clear advance path to its attack square" (the path INCLUDES the
  attack square; a piece parked there blocks the pawn).  Pawn captures
  are not modeled -- documented in docs/KNOWN_LIMITS.md; template states
  the criteria instead of "no enemy pawn can EVER attack"; fact data
  gains blocked_by, re-derived and compared by the claim verifier; the
  crosscheck checker reimplements the refined rule; new cases O1 (blocked
  d7 pawn accepted, blocked_by=[d6]) and O2 (clear path rejected).
- Fix-3: castling sentence states the count on the king's three files
  (no "tucking behind" shelter claim); development documented as movement
  only; Fact != strategic-evaluation rule in templates.py +
  docs/KNOWN_LIMITS.md (verdict item 3).
- Fix-4: docs/competitive-analysis.md reminder contradiction resolved --
  AUTOMATED DELIVERY (GitHub cron posts the daily issue: implemented) vs
  NATIVE reminders (absent); differentiator rewritten to "auditable by
  design" with "reproducible != strategically validated" stated
  (verdict item 7).
- Fix-5: docs/COVERAGE.md retraction restructured into the owner's three
  distinctions -- observed result (29.2 -> 27.4, kept verbatim as
  HISTORICAL RECORD marked INVALID for conclusions), evidence quality
  (noise-contaminated), conclusion (no reliable change inferable; the
  numbers may not be quoted elsewhere as real-change evidence).
- Fix-6: all 15 unreviewed positional cases individually resolved
  (verdict item 4): 13 approved as-written, 2 approved with the amended
  expectation including the co-firing mobility fact the case's own
  reasoning anticipated (cases 6 and 10: legal 2->5 and 3->10), and the
  outpost disagreement (case 2) resolved by Fix-2 -- the old conservative
  rule was the false-negative side, superseding the verdict's "incorrect
  reasoning" reading.  Resolutions live in
  tests/reviewed_positional_cases.json (generated + validated by
  scripts/make_reviewed_cases.py) and docs/POSITIONAL_REVIEW.md is marked
  RESOLVED per case; CI now imports them
  (tests/test_reviewed_positional_cases.py, with a guard that a
  non-approved case can never reach CI).

  Evidence: `408 passed, 75 skipped` (nosf, incl. the 300-game crosscheck
  with the legal-mobility and refined-outpost checkers and the 16
  reviewed-case tests); SF-suite rerun due before the v0.2.1 tag.
- Fix-7: stratified coverage benchmark (verdict item 5) --
  scripts/benchmark_stratified.py samples the committed corpus per Elo
  tier (beginner/intermediate/master) across each tier's length
  distribution (openings AND endgames exercised) and reports per-phase
  detector firing plus largest-remainder Better-reason percentages that
  sum to exactly 100.0 (fixes the 101% rounding).  Latest run (24 games,
  1543 plies, SF at 0.2s/position): phases opening 288 / middlegame 978
  / endgame 277; top detectors on the ENGINE'S best move mobility_gain
  268 (17.4%), development 163 (10.6%), rook_open_file 94 (6.1%),
  pawn_lever 78 (5.1%); rare: king_activity 20 (1.3%), outpost 3
  (0.2%); Better reasons positional 24.9% / tactical 48.3% / fallback
  26.8%; firing by phase 43%/40%/27%.  Current-state rate on a broader
  sample, NOT a before/after claim; explanation QUALITY still needs
  human labels (reviewed case file is the seed).  Table + reading in
  docs/COVERAGE.md.

  Evidence (pasted, scripts/benchmark_stratified.log):
  ```
  total plies: 1543 across 24 games (8 per tier)
  phases: opening 288, middlegame 978, endgame 277
  positional 52 (24.9%), tactical 101 (48.3%), fallback 56 (26.8%)
  detector firing by phase: opening 124/288 (43%), middlegame 387/978
  (40%), endgame 74/277 (27%)
  ```

## S6 close-out (2026-12-07, same session as the remediation round)

- v0.2.1 tagged locally on f719fa7 (annotated); v0.2.0 on 3f46ec0.
  Evidence: final_proofs PROOF 1 — full suite WITH Stockfish 19:
  `479 passed, 4 skipped`; PROOF 3 — all four gates OK (176 tracked
  files); PROOF 4 — wheel from HEAD into a clean venv prints
  `teacher 0.2.1` (doctor without a Stockfish binary correctly prints
  the fix message and exits 1); PROOF 5 — 13 executables, all under
  scripts/, 0 outside.  PROOF 2 (nosf) had a script PATH bug (system
  python without pytest); script fixed and the nosf evidence stands
  from this session's full run: `408 passed, 75 skipped` (incl. the
  300-game crosscheck with the re-derived checkers).  The 4 SF-suite
  skips are the documented Maia/lc0 absences.
- One transient failure during the round: doctor compared installed
  editable metadata (0.2.0) against the bumped source (0.2.1); resolved
  by `pip install -e .`, version-sensitive tests then 11 passed,
  1 skipped.
- Push still BLOCKED (no credentials in the sandbox after the recycle;
  every push fails with "could not read Username").  Delivery refreshed
  at download/delivery/ (master.bundle + patches + APPLY.md with the
  exact push/publish commands).  Needs-human: re-provision or reuse a
  PAT, push main + v0.2.0 + v0.2.1, dispatch publish-release for both
  tags, burn both tokens.

## S9: releases PUBLISHED + screenshot-evidence round (2026-12-07, same day)

- The owner re-provisioned the GitHub token (fine-grained PAT, stored in
  the git-ignored .env, 600 perms, never echoed; read via
  scripts/git_askpass.sh so it never entered a command line or remote
  URL).  The RAR of Chessigma screenshots is preserved at upload/ +
  download/ + .downloads/ with identical sha256
  4e5c4de76bc10fe3124cb624fcf39ac07112bbb543078d9d6274bda97a9dbb43 and
  is deliberately NOT committed (competitor product captures stay out of
  the public repo).
- PUSHED: main 4a9807d..d06bc44 (release prep + Fix-1..8 + S6 close-out)
  plus tags v0.2.0 and v0.2.1.
- release.yml built the DRAFT releases on both tags — runs
  https://github.com/librewolfsigma/stockfish-teacher/actions/runs/47882479652
  (v0.2.0) and
  https://github.com/librewolfsigma/stockfish-teacher/actions/runs/47882479227
  (v0.2.1), both success, each with wheel + sdist assets.
- publish_release.yml dispatched for both tags — runs
  https://github.com/librewolfsigma/stockfish-teacher/actions/runs/47883054512
  and
  https://github.com/librewolfsigma/stockfish-teacher/actions/runs/47883059866,
  both success.  RELEASES PUBLISHED (no stored PAT involved — the
  workflow used the owner's github.token):
  https://github.com/librewolfsigma/stockfish-teacher/releases/tag/v0.2.0
  (published_at 2026-12-07T17:48:06Z) and
  https://github.com/librewolfsigma/stockfish-teacher/releases/tag/v0.2.1
  (17:48:10Z).
- CI on the previous main was success (run
  https://github.com/librewolfsigma/stockfish-teacher/actions/runs/47804654482);
  the run for this push (47882479209) was still queued at session close.
- Screenshot evidence: 119 captures of ONE Chessigma review session
  (guest account, 648-vs-509 blitz, ply by ply, 17:59-18:15).  Full-res
  study of five screens + four contact sheets.  docs/competitive-analysis.md
  gains the 2026-12-07 section: the brutal verdict (the owner is right —
  as an EXPERIENCE we are nowhere near: hosted interactive board with
  arrows/mistake marks, per-position human-move popularity with a rating
  slider, broadcast replay with ticking clocks, move strip + eval graph,
  engagement loops), what it does NOT establish (their per-move text is
  metered generic AI one-liners — a 5h44m credit counter on the free
  plan; ours are deterministic, free, offline, re-derivable), and the
  prioritized plan: (1) interactive board report rendered FROM our
  verified Facts, (2) human-move statistics via Lichess explorer or
  offline Maia probabilities, (3) broadcast replay presentation,
  (4) deliberately no engagement/paywall furniture.

## S10: interactive board report + human-move explorer (the two #1 gaps closed)

Same-day build from the 119-screenshot evidence round (see S9):

- `teacher/reviewboard.py` (NEW): the step-through board per game inside
  `teacher report` — SVG board (unicode pieces), played-move arrow
  (orange on weak moves) + best-move arrow (green), fact-square marks,
  classification chip strip, win% graph with weak-move dots, autoplay +
  keyboard nav, player cards, and a per-move coach card rendering the
  SAME deterministic CLI sentences (`ReviewEntry.render()` source).
  Still ONE self-contained .html: no server, no external assets,
  deterministic output (byte-identical rebuild asserted by test), names
  travel as `<`-escaped JSON inside `application/json` (inert — tested
  with a `<script>alert(1)</script>` header).  `--no-board` restores the
  plain static report (76,367 bytes vs 117,818 interactive on the demo
  PGN).
- `teacher/explorer.py` (NEW) + `teacher explorer` command +
  `report --explorer`: human-move shares at chosen rating bands for the
  weak-move positions from the free Lichess explorer (no auth), printed
  with replayable FENs and/or baked into the coach cards.  Per-FEN
  fail-open: this sandbox cannot reach explorer.lichess.ovh (GitHub API
  works, so the block is destination-specific) and the live run printed
  the honest note while the report still built — exactly the designed
  degradation; tests cover the fetch with fixture bytes (no network).
- Feature-table rows flipped in docs/competitive-analysis.md (Board/GUI
  and Human-move statistics: CLOSED 2026-12-07); README command list +
  the network-touching-commands note updated honestly.
- Browser-verified (agent-browser, file:// page): 2 REAL bugs caught and
  fixed — (1) the viewer JS carried the unreplaced `__ID__` template
  token so it looked up `brv-__ID__`, found nothing and went inert
  (regression test asserts `__ID__` absent + the substituted ids
  present); (2) long FEN strings in footnote `<code>` overflowed a 375px
  viewport (scrollWidth 482 > 375; fixed with `overflow-wrap: anywhere`,
  re-measured 375 == 375).  After the fixes: chips navigate (click =>
  "6/7"), the coach card renders the verified text ("3... Nf6 · blunder
  win 52.4% -> 0% After this move White has a forced mate (mate in 1)…"),
  32 pieces render, arrows + fact marks visible on the desktop
  screenshot.
- Evidence artifacts: download/sample_interactive_report.html (117,818
  bytes, deterministic), /tmp/full_suite.log captured in the session
  log.  Full suite with SF19: **492 passed, 4 skipped** (the 4 lc0 skips
  unchanged) in 592.55s — was 479 passed + 4 skipped at S9 close-out,
  i.e. 13 new tests (reviewboard 6 + explorer 7); the 5 touched report/
  cli test files re-run green (26 passed) on the FINAL code after the
  two browser-check fixes.
- Sample PGN lives at /tmp (demo only); the repo's tests use the
  existing tests/data fixtures.  No stored PAT involved anywhere.

## S11 / v0.2.2: PV-list row + eval chip, improvement chip, broadcast clocks in the board viewer

Continuing the S10 experience-closure from the full-surface screenshot
study (11 labels, improvement chip, depth slider, clock cards):

- `teacher/reviewboard.py`: the coach card now carries (a) an engine
  PV-list row — the stored LineEval re-derived as SAN from the FEN,
  truncated with an ellipsis, headed by the white-POV eval chip
  (+0.43 / -1.12 / M3 / -M3 straight over the LineEval sign convention);
  (b) the improvement chip on weak moves ("Best: g6 · win 52.7% -> 0%",
  the counterpart of the screenshots' "Keep pawns together -6%" row,
  built ONLY from the verified win% numbers); (c) broadcast-style clock
  cards above the board fed exclusively by the PGN's own
  `{[%clk 0:09:56]}` comments (`report.py: read_game_clocks_from_text`,
  plumb-through `clocks_per_game` in build_report/report_to_file/
  cmd_report) — a PGN without clock comments renders NO clocks (the
  viewer never fabricates a ticking clock; that honest-hide behavior is
  asserted by test).
- Tests: 5 new (PV/eval-chip format + white-POV unit cases, improvement
  chip fields on weak moves, %clk parsing incl. plain-PGN all-None,
  clock embedding only-when-present).  Full suite with SF19:
  **496 passed, 4 skipped** in 627.54s (was 492 + 4 at S10 close).
- Browser-verified on the regenerated artifact
  (download/sample_interactive_report.html, 123,092 bytes): clock cards
  show the real per-ply values ("White clock: 0:09:05 / Black clock:
  0:08:40" at the blunder ply), eval chip "-0.29", PV row "-0.29 g6
  Qf3", improvement chip "Best: g6", 375px viewport still overflow-free
  (scrollWidth 375 == 375); desktop screenshot confirms arrows, fact
  marks, pieces, clocks.
- Version 0.2.1 -> 0.2.2 (teacher/__init__.py, the single source
  pyproject reads).  docs/competitive-analysis.md notes the v0.2.2
  additions under the shipped section.
- Release: tag v0.2.2 pushed with this commit; release.yml creates the
  DRAFT on the tag push, publish-release.yml dispatch publishes it
  (the maintainer step from S9; needs an authorized gh/API context —
  see the commit message if the sandbox token was rotated away).

## S12 (2026-12-07): A1 moment star in the viewer + release-integrity fixes + fast protocol

Round driven by the owner's "continue the big update and release the
latest version" + "never stop fast".

- **Scheduler verdict (6th check)**: the scheduled-task tool is still
  unavailable (`No such tool available: cron` at call time).  The `fast`
  loop is preserved as a revival spec in scripts/fast_protocol.md (name,
  hourly schedule, guardrailed payload, revival step, manual fallback:
  every owner message = one fast round).  Nothing else about the loop
  failed; the runtime dropped the tool.
- **A1 in the viewer (new feature)**: the game's most instructive moment
  now carries a star in the interactive board — strip chip "★ 3... Nf6",
  coach line "★ The most instructive moment of the game.", start-state
  legend updated.  Selection is the SAME deterministic
  `_headline_entry()` rule the report headline uses (missed mate →
  walked-into mate → largest verified win% drop, earliest ply; no
  invented moment when nothing qualifies).  Browser-verified on the
  regenerated artifact (both games starred on the right moves; 375px
  overflow-free).
- **JS escape bug caught by the browser check**: the first cut wrote
  `game\'s` inside the JS template — Python's non-raw string eats the
  backslash, leaving an unescaped apostrophe that SyntaxError-killed the
  WHOLE viewer script (nothing rendered; unit tests could not see it).
  Rephrased without apostrophes, matching the file's existing convention.
  Lesson recorded: any apostrophe inside _BOARD_JS strings must go
  through a browser check.
- **Release-integrity find + fix**: S11's full suite had run BEFORE the
  version bump, so tests/test_packaging.py (pinned `== "0.2.1"`) missed
  the bump and 8bb1b03 carried a latent CI failure.  Found this round by
  the re-run (1 failed, 307 passed before the fix), bumped to 0.2.2.
  Correction to the S11 record: it added FOUR new tests (492+4=496), not
  five as its entry/commit say.
- **Evidence persistence restored post-recycle**: upload/Screenshots.rar
  (sha256 4e5c4de7…, unchanged) re-copied to download/ + .downloads/ +
  .teacher-state/chessigma-reference/ and the 119 screenshots extracted
  to .teacher-state/chessigma-reference/screenshots/ (all valid PNGs,
  four copies hash-identical).  Competitor captures stay uncommitted.
- **Delivery refreshed for v0.2.2**: scripts/refresh_delivery.sh updated
  (BASE fc803d4, bundle carries main + v0.2.0/v0.2.1/v0.2.2, APPLY.md
  dispatches only tag=v0.2.2 — the earlier two releases are already
  published); regenerated after the S12 commit lands.
- Push remains BLOCKED (no credentials in .env after the recycle) — the
  release completes via download/delivery/APPLY.md Option A, or by
  re-provisioning GH_TOKEN in .env and asking for one round.

  Evidence (this round, added by the S13 gate correction): `498 passed, 4 skipped in 624.98s (0:10:24)`
  full SF19 suite on the committed tree; push `fc803d4..57c61b5` + tag v0.2.2 verified by the
  push output; claims-gate gap acknowledged — the S12 commit went out before the
  gates were re-run, which the S13 commit corrects on main.

## S13 (2026-12-07, same day as S12): v0.2.2 RELEASED — the token round

- The owner re-provisioned the fine-grained PAT in chat; stored in the
  git-ignored .env (600 perms) plus a second ignored copy at
  .teacher-state/credentials.env; never echoed, never in a command line
  or a remote URL — read through the recreated askpass bridge.  The
  bridge stays uncommitted by the existing .gitignore rule (a credential
  helper must not live in the public repo; the S9 original was untracked
  and died with a recycle — recreated locally, in scripts/git_askpass.sh).
- PUSHED: main fc803d4..57c61b5 (S12 + tag v0.2.2) and then
  57c61b5..05d8e3a (S13a gate correction + scripts/watch_v022.sh).
- Claims-gate miss owned: the S12 commit was made before the four gates
  were re-run, so CI on 57c61b5 failed the claims gate —
  https://github.com/librewolfsigma/stockfish-teacher/actions/runs/47933601452 .
  The 05d8e3a correction added the S12 evidence line; all four gates
  re-run locally BEFORE the correction was pushed.
- CI success on 05d8e3a (8 jobs):
  https://github.com/librewolfsigma/stockfish-teacher/actions/runs/47934114652 ;
  release.yml built the v0.2.2 draft:
  https://github.com/librewolfsigma/stockfish-teacher/actions/runs/47933601103 .
- PUBLISHED: https://github.com/librewolfsigma/stockfish-teacher/releases/tag/v0.2.2
  (publish run 47936891232; wheel + sdist attached; v0.2.0/v0.2.1
  confirmed still published with their assets).
- Scheduler verdict (7th): still `No such tool available: cron`.
- Token lifecycle: the PAT transited chat in plaintext and was lost to a
  recycle once already; rotation recommended once the owner confirms the
  release, per the owner's own S9 plan.  download/delivery/ is now
  superseded — origin/main carries everything.

## S14 (2026-12-07): the critique round — --review-time everywhere + honest depth lines + docs

Round driven by the owner forwarding an external critique ("shallow
searches can misclassify moves", REVIEW_TIME_S = 0.4, beta classifier,
zero stars, dependency range, privacy, engine provenance).  Fact-check
against the code first: the 0.4 s default and the opt-in experimental
adaptive mode are real and were already documented, the dependency
range already has an upper bound (chess>=1.10,<2.0), network behavior
was already constrained to import + optional explorer.  The critique's
one actionable gap was real: deeper analysis was NOT reachable from the
CLI (--review-time did not exist; --adaptive only on review).

- `--review-time SECONDS` on review, report, patterns, drill, accuracy,
  plan and summary (shared _add_review_time, > 0 validation at parse
  time); `report` also gains `--adaptive`.  The analysis-cache key
  already carries the time budget (teacher/cache.py key_for), so deep
  and shallow entries never mix — asserted end to end: a CLI review at
  2.0 s stores only |time|2.0| keys (tests/test_review_time.py).
- Every generated report now states its depth ("Analysis depth: 0.4 s
  per position · adaptive on.  Labels use Lichess-aligned win%
  thresholds; shallow searches can misclassify quiet moves — deepen
  with --review-time."), deterministic from the actual review settings
  (report.py _depth_note; absent when a direct build_report caller
  passes no budget).
- README: "Analysis depth and label agreement" (the recorded
  calibration numbers — 16/22 exact vs 3.0 s gold on the hardest
  positions, all 5 blunders held, adjacent-band flips only — plus the
  assistant-not-authority framing), "Privacy and engine provenance"
  (exact network inventory; official Stockfish sources + checksum
  guidance); docs/KNOWN_LIMITS.md "Time budget and label agreement"
  (incl. the Bd6-at-9 s rerun finding that keeps adaptive opt-in).
- CHANGELOG: 0.2.3 section added; the stale "draft for v0.1.1" header
  fixed (0.2.0-0.2.2 shipped while the file claimed otherwise).
- Version 0.2.3; packaging-test pin bumped with it (the S11 lesson
  applied: the pin moves IN the release commit this time).

  Evidence: `502 passed, 4 skipped in 635.91s (0:10:35)` full SF19
  suite on this tree; four gates re-run green before the commit.

  CI correction (same round): the first v0.2.3 CI run failed ONLY nosf —
  https://github.com/librewolfsigma/stockfish-teacher/actions/runs/47947813229
  — because the new product-path CLI test did not call require_stockfish()
  (the existing convention for tests that spawn engines through product
  functions); added, and the file proven both ways locally: nosf-style
  `3 passed, 1 skipped`, with-SF `4 passed`.
- v0.2.3 PUBLISHED:
  https://github.com/librewolfsigma/stockfish-teacher/releases/tag/v0.2.3
  (CI green on d9af0a9 incl. nosf; wheel + sdist assets attached; tag
  d066ed1 carries the feature code, d9af0a9 only the nosf test fix).

## S15 (2026-12-08): the second critique round — v0.3.0 (side filters, engine
## control, causal hints, drill alt-grading, bundled ECO)

A second external critique scored the project 74/100 with ~19 specific
claims.  Fact-check verdicts against the code (and empirically, where a
crash was alleged): 13 claims REAL, 3 FALSE, 2 already honest.

- REAL, fixed: `review --jobs N` on a single-game PGN crashed
  ("engine not started" — the <=1-chunk path never entered the engine
  context; reproduced, then fixed with the same entered-context logic
  the workers use); play-mode dangers used `f.side == player` despite
  the features/__init__.py docstring warning exactly against it
  (mate_threat side conventions) — now is_danger_for(); why-not quoted
  the top static dangers with no causality (Ng5?? while the danger is a
  distant pawn shield) — now filtered through the shared
  fact_is_causal rule; "a inaccuracy"; "1 piece(s)"/"the piece(s) on";
  MISSED_HANGING missing period (run-on sentences); "down 0 points of
  material" on equal boards (material_balance fires unconditionally at
  diff 0 — now "level in material"); explain.py copy-paste stutter;
  config.py's stale "PLACEHOLDERS 5/10/20/30" header and its
  attacked-squares description of mobility_gain (the detector counts
  LEGAL destinations; the comment was the lie, KNOWN_LIMITS.md was
  right); hints 1-2 were engine-blind static picks (the critique's
  example: hanging-d5 hint while the engine plays elsewhere) — now
  derived from the best move via causal_squares with the static pick as
  fallback, one engine call for all three levels; drill graded by exact
  best_uci string (a second mate-in-2 graded "wrong") — now a quick
  eval of the candidate (DRILL_CHECK_TIME_S = 1.0 s) accepts anything
  staying inside the "good" win% band; accuracy/patterns/drill/
  summary/plan/report mixed BOTH sides' moves into every number (the
  opponent's blunders could land in your drill queue) — new
  `--player NAME` (header match) and `--color white|black` filters on
  eight commands; review/report exposed zero engine-hardware control —
  new `--threads/--hash/--depth` (depth gives hardware-independent
  labels; the cache key already carried depth via limit_kind); openings
  table had 52 lines — now the bundled CC0 Lichess chess-openings TSVs
  (~3.7k named lines, teacher/data/openings/, wheel-verified via
  package-data + local wheel build) with the BOOK as fallback.
- FALSE, pinned as behavior: filecache writes were claimed non-atomic —
  save() already used tmp + os.replace (test_filecache_writes_are_still_
  atomic pins it); the critique cited a check in "tactics.py:165" — the
  file is features/tactics.py and the guard exists at line 179;
  `threats` was claimed to CRASH when in check — empirically the engine
  tolerates the null move (exit 0), but the answer described a fantasy,
  so threats now returns "You are in check: address the check first."
- The critique's example FENs were also broken: its Trompowsky is 2.Bf4
  (the real Trompowsky is 2.Bg5; the tool's "Indian Game, left book at
  2.Bf4" is chess-correct) and its hint-demo FEN claims black queenside
  castling with no a8 rook (invalid; the a8 rook is restored in the
  regression test).
- NEW bug found by this round's own change: hint() now reaches the
  engine at levels 1-2, and the OLD test_hints PINNED_FEN had no black
  king — Stockfish exited (code 1) on the kingless board and poisoned
  the session engine (13 suite failures).  Fixed the FEN AND hardened
  hint() with a validity guard ("Invalid position..." instead of an
  engine crash), both regression-tested.
- KNOWN_LIMITS.md gains the two open-work items the critique named that
  were NOT fixed in v0.3.0: WDL-based win% (the sigmoid overstates
  fortress draws) and mainline-only PGN parsing.  The 27.4% generic
  fallback rate stands as documented.
- Version 0.3.0 (minor: new user-facing controls); packaging pin moved
  with it; pyproject gained [tool.setuptools.package-data] for the ECO
  tables and lost its stale "0.2.1" comment.

  Evidence: `521 passed, 4 skipped in 659.21s (0:10:59)` full SF19
  suite on this exact tree (521 = 502 + 19 new); four gates re-run
  green before the commit.
- v0.3.0 PUBLISHED:
  https://github.com/librewolfsigma/stockfish-teacher/releases/tag/v0.3.0
  (CI green on d51f65b across all 8 jobs; wheel + sdist attached; the
  wheel carries the bundled ECO tables — verified from a local build
  before the tag).

## S16 (2026-12-08): the two deferred items — v0.4.0 (WDL win%, invalid-position guard)

The second critique round left two documented open-work items; both are
now done, and the probe for the first one forced a third fix nobody had
named.

- WDL win% (the critique's "naive centipawn-to-win%" point): every
  analysis now enables UCI_ShowWDL when the engine publishes it and
  line_win_percent reads the engine's own (win, draw, loss) estimate —
  the practical draw rate is on the record instead of hidden by the cp
  sigmoid (probe script scripts/probe_wdl.py: opposite bishops with one
  pawn each, cp +12, engine says 99.2% draw).  Mate lines stay exact
  100/0; lines without wdl (engines without the option, old caches)
  keep the Lichess sigmoid byte-for-byte.  LineEval gained `wdl`
  (WHITE-pov per-mille), FileAnalysisCache serializes it, and the cache
  schema is bumped 2 -> 3 so sigmoid-era and WDL-era labels can never
  mix inside one review.
- NEW finding from the probe: invalid FENs (kingless boards,
  impossible material/castling rights) make Stockfish exit(1) — with or
  without UCI_ShowWDL — and poison any shared engine afterwards (the
  probe's own second case crashed BOTH modes; two-queen FEN, status 64).
  Engine.analyse and Engine.best_move now raise ValueError with the
  position status BEFORE the engine sees it, the why-not/threats/hint/
  bestmove commands print "cannot answer: ..." and exit 1, and the
  engine demonstrably survives the refusal (regression-tested).  This
  generalizes the v0.3.0 kingless-hint fix to every entry point.
- WDL-saturation label guard: the greedy-queen-grab benchmark
  (5...Bxd1?? -> Nd5#) read as "best" on raw WDL — black was already
  99.9% lost before the grab, so the numeric drop saturated at 0.1 and
  the move would have escaped the drill queue.  The verified mate fact
  now floors such labels into the block band, unless the mover was
  ALREADY being mated before the move (where "best" really is the best
  of forced losers).  The benchmark test documents the new contract.
- Critique claim 4 (false, pinned): "export strips sidelines via
  StringExporter(variations=False)" — no such call exists; games are
  re-serialized through chess.pgn's default exporter, which keeps the
  full tree.  Pinned by test_export_keeps_sidelines; KNOWN_LIMITS
  corrected (my v0.3.0 bullet over-claimed the export side; review/
  accuracy remain mainline-only, as documented).
- Known trade-off: the cache schema bump restarts old caches once
  (deliberate — mixed sigmoid/WDL labels inside one review are worse
  than a one-time rebuild).
- Version 0.4.0 (label-source change = minor bump).

  Evidence: `530 passed, 4 skipped in 583.52s (0:09:43)` full SF19
  suite on this exact tree (530 = 521 + 9 new); four gates re-run
  green before the commit.
- v0.4.0 PUBLISHED:
  https://github.com/librewolfsigma/stockfish-teacher/releases/tag/v0.4.0
  (CI green on 4476dc8 across all 8 jobs; wheel + sdist attached; both
  v0.3.0 and v0.4.0 remain published and installable).

## S17 (2026-12-08): the last open critique ask — v0.5.0 (`teacher serve`)

The localhost analysis board, the one second-critique ask still open
after v0.4.0.  A browser surface over the same verified-explanation
pipeline, deliberately honest about its scope:

- `teacher/serve.py` + `teacher/static/serve.html`: stdlib
  ThreadingHTTPServer (no new dependency) serving one self-contained
  page (no external fonts/scripts/images — works offline) plus three
  JSON endpoints: /api/position (best move, eval with the v0.4.0 WDL
  draw rate, verified threats, game-over detection), /api/explain-move
  (legal -> play-mode commentary + new_fen applied by the page; illegal
  -> the why-not explanation), /api/hint (levels 1-3).
- Safety/robustness contracts carried over: engine access serialized
  behind a lock (python-chess engines are not thread-safe); invalid
  FENs refused BEFORE the server binds (the S16 contract, message and
  status) and per-request (400 with the reason); the engine demonstrably
  survives the whole smoke run (identity checked after shutdown).
- Packaging: the page ships inside the wheel via package-data — pinned
  by a test that builds a wheel and opens the zip (same contract the
  ECO TSVs carry).  CLI: `teacher serve --host --port --fen`; bad --fen
  exits 1 with "cannot serve: ..." before anything binds.
- Scope limits documented in KNOWN_LIMITS (localhost single-user, no
  auth/persistence, session-only cache, auto-queen promotions,
  reviews/drills stay CLI commands).
- Version 0.5.0 (new user-facing command = minor bump).

  Evidence: `537 passed, 4 skipped in 602.27s (0:10:02)` full SF19
  suite on this exact tree (537 = 530 + 7 new serve tests); four gates
  re-run green before the commit.
- v0.5.0 PUBLISHED:
  https://github.com/librewolfsigma/stockfish-teacher/releases/tag/v0.5.0
  (CI green on 79b7180 across all 8 jobs; wheel + sdist attached and
  download-verified: the wheel ships teacher/static/serve.html, the
  sdist carries the corrected tests).
- Release-asset incident, recorded for the doctrine: the first CI run
  on 8b089f3 failed on ONE over-specific smoke assertion (the test
  pinned "Stockfish 19"; CI runners ship 17.1) — fixed to the real
  contract ("the engine survived": identity not the placeholder + a
  follow-up best_move in legal moves).  The tag was force-moved to the
  green fix commit 79b7180, but the publish workflow published the
  DRAFT built from 8b089f3 while the 79b7180 draft sat next to it, and
  the wrong-draft cleanup then removed the RIGHT draft.  Assets from
  8b089f3 and 79b7180 differ only in tests/test_v050.py (not shipped in
  the wheel), but the sdist ships tests, so the release was deleted and
  recreated by hand at the green tag with assets rebuilt from it
  (verified by download).  Lesson pinned: after a tag force-move, check
  WHICH draft the publish picks, and verify released assets by
  downloading them, never by trusting the workflow badge.

## S18 (2026-12-08): branch/variation labeling — the designed sidelines semantics (v0.6.0)

The last honest open item after the second critique round: review kept
walking `game.mainline()` only, and the KNOWN_LIMITS entry said
"mainline-only is inherent until branch-labeling semantics are
designed".  This round designs and ships those semantics:

- SEMANTICS FIRST: a PGN sideline is a HYPOTHETICAL move — nobody
  played it.  Its label describes the quality of the CANDIDATE move in
  that position (same thresholds, same verified machinery), never the
  player's record.  Sideline plies are excluded from accuracy, summary,
  patterns, drill, plan and trends BY CONTRACT; only `review
  --variations` text output and `export --variations` comments carry
  them.
- MECHANICS: each sideline root-to-leaf path (earliest branches first,
  capped at --variations-limit, default 8) is replayed as a synthetic
  header-FEN game (`SetUp`/`FEN` headers + `add_line`), so
  `_review_game`'s whole machinery — escalation guard, mate guards,
  verified sentences, the S16 invalid-position refusal — runs
  unmodified.  Shared prefixes and transpositions hit the analysis
  cache (one engine call per unique position; the CLI now holds one
  cache object across mainline + variations — in-memory AnalysisCache
  grew a no-op save() for that).
- HONEST EDGES: `--format json` and `--jobs>1` REFUSE --variations
  (silently ignoring the flag would be a lie; the versioned JSON schema
  does not carry variation entries yet); malformed PGNs that parse with
  errors can produce impossible variation boards — those lines are
  skipped with a printed reason instead of crashing the review (the S16
  ValueError guard caught them, the skip keeps the mainline report
  alive).
- EXPORT: candidate labels ride as `(variation)` comments + NAG glyphs
  on the variation NODES only (from the branch point on), deduplicated
  per node — lines share prefix nodes, and the first draft double-
  commented 3.Bc4; caught by the round's own test.
- Version 0.6.0 (new user-facing capability = minor bump).

  Evidence: `545 passed, 4 skipped in 632.63s (0:10:32)` full SF19
  suite on this exact tree (545 = 537 + 8 new variations tests); four
  gates re-run green before the commit.

  RELEASE NOTE (honest): the sandbox recycle scrubbed GH_TOKEN from
  .env and deleted the git-ignored scripts/git_askpass.sh; no local
  credential source remains (git history carries mentions, never
  values; no ~/.git-credentials, no gh CLI, no env var).  This commit
  and the v0.6.0 tag are therefore LOCAL ONLY until the token is
  restored into .env and scripts/git_askpass.sh — push, CI, release
  and publish follow the standard S-round procedure then.

## S18b (2026-12-08): v0.6.0 PUBLISHED record (release URL + the S17-pattern incident: CI nosf failure, tag force-moved to the green fix commit, draft rebuilt from the moved tag)

PUBLISHED: https://github.com/librewolfsigma/stockfish-teacher/releases/tag/v0.6.0
(draft=False, assets stockfish_teacher-0.6.0-py3-none-any.whl + .tar.gz,
both workflow runs green on the RELEASE commit 84ebabe — CI
https://github.com/librewolfsigma/stockfish-teacher/actions/runs/48051001038,
release build
https://github.com/librewolfsigma/stockfish-teacher/actions/runs/48053861112,
publish dispatch
https://github.com/librewolfsigma/stockfish-teacher/actions/runs/48054870155).

INCIDENT (S17 precedent applied, this time caught before publish): the
first CI run on f443e2c FAILED in the nosf job — the new refusal test
called cli.main(), whose early `find_stockfish()` gate (the deliberate
clear-download-message check for every non-doctor command) fires before
cmd_review's refusals on a binary-less runner; locally the binary
existed so the gate passed silently — CI caught the real nosf
behavior.  The CLI behavior is correct and honest; the TEST's contract
was wrong.  Fix 84ebabe: the test monkeypatches find_stockfish to
exercise the refusal contract in isolation, verified BOTH ways locally
(nosf simulation `env -u STOCKFISH_PATH PATH=/usr/bin:/bin`: 2 passed
6 skipped; with SF19: 8 passed).  Per the recorded S17 procedure: CI
green on 84ebabe -> old draft deleted (204) -> tag force-moved
f443e2c->84ebabe -> release workflow re-ran green on the moved tag ->
new draft (id 473660244) -> publish-release dispatched (204) ->
published.  DOWNLOAD-VERIFIED from the public URL: wheel installed into
a fresh venv, `teacher --version` = 0.6.0, and the installed wheel's
`review --variations` labels the sideline blunder (3... f6??, Better:
Nf6) — the shipped artifact carries the new capability.  Verify output
as run through the installed wheel:

```
$ teacher --version
teacher 0.6.0
$ teacher review v.pgn --variations --review-time 0.15
VARIATIONS — hypothetical moves, labeled as candidate quality; they are not the player's record
  line 1 (branches at move 3): 1. e4 e5 2. Nf3 Nc6 3. Bc4 f6
    Move 3... f6?? (blunder) — Better: Nf6 because it attacks the pawn on e4, which is undefended
```

ENV RESTORE NOTE: the GH_TOKEN lost in the recycle was restored into
the git-ignored .env and scripts/git_askpass.sh was recreated (both
untracked, never committed); watch_v060.sh added (poller pattern of
watch_v022.sh).

CLAIMS-GATE CORRECTION (S13a precedent, gap recorded, no rewrite): this
section first went out in 6e74309 WITHOUT the run URLs and fenced block
above — the four-gate run had been piped through `| tail -1`, which
masks the gate's exit code with tail's, so the failing claims gate
silently read as green (a process bug, now recorded here; the other
three gates were genuinely OK).  This correction adds the evidence and
re-runs all four gates with exit codes unmasked; the claims gate now
passes on this section.

CI FOLLOW-UPS on the record commits, both closed by 370f52b-or-later
fixes: (1) the CI claims gate correctly FAILED 6e74309 for the uncited
S18b claims above — a true positive that matches the local unmasked
run; (2) the same run's `test (3.11)` job failed the v0.5.0 serve smoke
on a startpos near-tie — the engine answered `d4` where the test pinned
`e4` (run
https://github.com/librewolfsigma/stockfish-teacher/actions/runs/48055328519);
identical test content passed minutes later on the child commit (all
eight jobs green:
https://github.com/librewolfsigma/stockfish-teacher/actions/runs/48055594434
labelled 370f52b).  The over-specific pin is now relaxed to the honest
contract (200 + a legal startpos best from the e4/d4/Nf3/c4/g3
near-tie family) with the flake documented in the test; no engine or
CLI code changed.

## S19 (2026-12-08): v0.7.0 — the plan resurfaced inside a training session (honest-lack #2's actionable half)

Scope pick: the repo's ranked "What we honestly lack" list, item 2's
second half — "nothing resurfaces the plan inside a training session".
Now every `teacher drill` session opens with ONE context line naming
the batch's top verified cause, and the drill prompts exercising that
cause carry a `[kind]` tag.

- `teacher/patterns.py`: the per-entry cause computation extracted as
  `entry_causes(entry)`; `pattern_counts` is now its aggregation (pure
  refactor — test asserts counted == aggregate of per-entry causes on
  the Scholar+Légal batch).
- `teacher/drill.py`: `Drill.causes` (frozenset, populated by
  build_drills from entry_causes; fail-open to empty for an entry
  whose move cannot be replayed on its own board — same documented
  policy as the stats file and the explorer, covered by the updated
  fake-entry test); `drill_context(drills, games)` returns the
  (kind, line) pair ONLY when at least one drill exercises the top
  cause — an unexercised idea is never claimed (unit-tested via a
  patched pattern_counts); the kind uses the SAME deterministic
  ordering as `plan.top_patterns`, so "the plan's teaching idea" is
  true by construction (test cross-checks drill_context kind ==
  top_patterns kind on a real review).
- `run_session(context=, context_kind=)`: context printed once after
  the no-drills check; without context the output is unchanged
  (backward-compat test: no "session context", no bracket tags).
- `cmd_drill` wires drill_context through; serve/report untouched
  (summary/patterns/drill/accuracy/plan/trends stay mainline-only for
  the PLAYER's record — the context line describes causes, not labels).
- Version 0.7.0 (single source teacher/__init__.py), packaging pin
  updated, CHANGELOG entry, README drill note,
  docs/competitive-analysis.md honest-lack #2 reworded honestly (push/
  e-mail pings still absent; only the resurfacing half landed).

Test evidence (new tests/test_v070.py, 9 tests): with SF19
`554 passed, 4 skipped` full suite in 727.75s (`/tmp/s19_suite2.log`);
nosf simulation `447 passed, 111 skipped` full suite (`/tmp/s19_nosf2.log`)
— the nosf run first CAUGHT a real gap: build_drills crashed on
duck-typed entries lacking the causal fields, fixed by the fail-open
above before anything was committed.  Four gates re-run with exit
codes UNMASKED (the S18c lesson) before this commit.

## S19b (2026-12-08): v0.7.0 PUBLISHED record

PUBLISHED: https://github.com/librewolfsigma/stockfish-teacher/releases/tag/v0.7.0
(draft=False, assets stockfish_teacher-0.7.0-py3-none-any.whl + .tar.gz).
Evidence, all inspected via the API before this record was written:
CI on the release commit 5118e48 completed success with all eight jobs
(test (3.11), windows, nosf, packaging, test (3.12), gates, claims,
macos) BEFORE the tag went up —
https://github.com/librewolfsigma/stockfish-teacher/actions/runs/48069501851;
release build on the tag —
https://github.com/librewolfsigma/stockfish-teacher/actions/runs/48073785253;
publish-release dispatch —
https://github.com/librewolfsigma/stockfish-teacher/actions/runs/48075094486.

DOWNLOAD-VERIFIED from the public URL: wheel installed into a fresh
venv and the INSTALLED wheel smoke-tested; output as run:

```
$ teacher --version
teacher 0.7.0
$ teacher drill scholar.pgn --review-time 0.15   (replies: skip, q)
session context: your top verified cause in this batch is hanging (1 weak move(s) share it) -- 1 of your 1 drill(s) exercise it; that is the same teaching idea teacher plan leads with
```

(the resurfaced plan idea ships).  Note the honest detail the smoke
surfaced: with one game and one weak move, hanging (1x) and
walked_into_mate (1x) tie, and the deterministic alphabetical tiebreak
leads with "hanging" — a real verified cause the drill exercises,
exactly the designed contract.

This release needed NO incident response: CI was green before tagging
(the S18 sequence was followed in the right order this time), the
draft was built once from the tagged commit, and the four gates were
run with UNMASKED exit codes before the record commit (S18c lesson) —
in fact the gate FAILED the first draft of this very section (claims
without a run URL or fenced output) and was fixed before committing,
not after.

## S19c (2026-12-09): the two scheduled failures diagnosed — one product bug
## (drill-queue, v0.3.0 regression), one script bug (oracle_audit), one cap
## bug (nightly timeouts) — v0.7.1

After the v0.7.0 publication (S19b), the Actions list showed TWO failed
scheduled runs.  Both were diagnosed from public pages + LOCAL
reproduction, because the GH_TOKEN and scripts/git_askpass.sh were lost
in the sandbox recycle between turns (the documented failure mode —
the .env now carries only an unrelated DATABASE_URL) and
api.github.com is rate-limited from this shared IP; everything below
is reproducible from the run pages and local logs.

INCIDENT 1 — scheduled-review run #5 FAILED (25m40s; runs #1-#4 green):
https://github.com/librewolfsigma/stockfish-teacher/actions/runs/48112039209
ROOT CAUSE (found by local repro of scripts/scheduled_review.py with
TEACHER_NO_POST=1 — the pipeline died at the third reviewing command):
`teacher drill-queue` crashed with `ValueError: too many values to
unpack (expected 2)` at cli.py's `reviews, cache = _review_with_cache(
args, engine)`.  The S15/v0.3.0 round changed _review_with_cache to a
3-tuple and migrated SEVEN commands — cmd_drill_queue was missed
ENTIRELY (its parser never got --player/--color either), and NOTHING
in the suite goes through cli.main for drill-queue (the tests cover
queue_report, the rendering layer), so v0.3.0-v0.7.0 all carried the
break.  The scheduled daily run was the only CI surface executing the
CLI path — runs #1-#4 predate S15, so run #5 was its first exerciser.
FIX (v0.7.1): 3-tuple unpack + _filter_sides applied + --player/--color
added to the drill-queue parser (v0.3.0's stated intent: the
opponent's weak moves must not land in your drill queue) + a CLI-level
regression test through cli.main (test_drill_queue.py, would have
caught S15).  Local evidence, pre-fix:
```
command failed (1): ... teacher.cli drill-queue ... --cache ...
ValueError: too many values to unpack (expected 2)
```
post-fix, the SAME dry-run completes end-to-end (import 2 Lichess
games -> summary -> patterns -> drill-queue -> trends on rotated
snapshots -> report build), `scheduled_review rc=0`, zero Traceback
lines in /tmp/repro_state_fixed/review.log.

INCIDENT 2 — nightly-audit run #2 FAILED (Dec 8; run #1 Dec 7
"cancelled"; https://github.com/librewolfsigma/stockfish-teacher/actions/runs/48086961543
).  nightly-audit has NEVER been green — zero completed runs in its
history; both runs died at the 30-minute cap (fact-pool collection
reviews ~24 games before the 200-fact audit begins).  Run #2's
oracle-audit got past collection (22m) and then exited 1 — LOCAL REPRO
found the cause: scripts/oracle_audit.py main() started its audit loop
with `engine = _hard_restart(engine)` — `engine` was never initialized
in main, so fact 1 raised `UnboundLocalError: cannot access local
variable 'engine'` (the runner log's exit 1 at 22m = collection, then
the loop crash; reproduced identically locally BEFORE the fix).
FIX (v0.7.1): boot the engine like _collect_facts does
(Engine() + __enter__()) before the loop.  Smoke post-fix
(--sample 1 --games 0):
```
oracle: Stockfish (fresh process per fact) at depth 10, TOL=150 cp, TOL_FORK=250 cp, sample=1 facts
  1/1 hanging reported
disagreements: 0
```
The timeout cap itself is raised 30 -> 60 minutes for both nightly
jobs (the coverage benchmark never finished 30 minutes on the runner;
its local run was still inside its own 25-minute driver timeout at
record time — the cap fix does not depend on it).

VERSION: 0.7.1 (single-source bump, packaging pin, CHANGELOG).  Suite
evidence on the fixed tree: `555 passed, 4 skipped` in 919.34s
(with SF19; the +1 test is the drill-queue CLI regression).

CI on the S19b record commit c4293e6 was GREEN (CI#97, all eight jobs,
run https://github.com/librewolfsigma/stockfish-teacher/actions/runs/48075584098
) — verified from the public Actions page after the token loss (the
local unauthenticated API was rate-limited; the page HTML carries the
run id and the green status).

PROCESS NOTE (honest): the drill-queue regression shipped through four
releases because the suite tested the rendering layer and the only
CLI-level exerciser was a once-a-day scheduled workflow.  The fix
adds the CLI-level test; the broader lesson (every parser+func pair
needs a through-cli.main test, not only the layers) is now recorded
here rather than silently absorbed.

## S19d (2026-12-09): post-recycle verification + the coverage job sized to
## actually complete (still on local main — push blocked)

The sandbox was recycled again between turns: the GH_TOKEN and
scripts/git_askpass.sh are STILL missing (.env carries only an
unrelated DATABASE_URL; no credential helper, no stored credentials,
gh unauthenticated — push of da5c2d7 remains blocked until the token
is restored).  What survived: the SF19 binary, the repo, the commit.
python-chess was wiped from the venv and reinstalled (1.11.2).

POST-RECYCLE E2E RE-VERIFICATION (fresh environment, second independent
run of the fixed pipeline): driver part 1 — real Lichess import (2
games), summary, patterns, drill-queue (the previously-crashing
command), trends on rotated snapshots, report build:
```
import rc=0 (2 games)
scheduled_review rc=0
```
zero Traceback lines.

COVERAGE CLASSIFICATION CLOSED (the item S19c left pending): the
60-second answer is that the nightly coverage job was sized to FAIL —
the corpus is 120 games and the benchmark reviewed ALL of them at
0.2s/move.  Local measurement with the fast SF19 engine, --games 20:
```
source: real corpus (real_games.pgn); review time 0.2s/game-position
| games reviewed | 20 |
| unstable-eval escalations | 17 |
| wall time | 7.2 min |
rc=0 elapsed=432s
```
=> the full 120 games is ~43 min LOCALLY; the runner's apt engine is
slower, so the 30-minute cap could never fit (both nightly runs died
at the cap; the local full-corpus attempt in the S19c driver was
killed at 25 min, rc=124 — it could not finish even here).  FIX: the
nightly coverage step now runs `benchmark_coverage.py --games 60`
(first half of the corpus, ~22 min locally, safe margin under the
60-minute cap; the table's header already states the corpus source so
the report stays honest about coverage).  The sized 60-game run was
executed locally before this commit to verify it completes — result
recorded in the commit message.
The sized 60-game verification run (local, SF19), as promised above:
```
SIZED RUN: rc=0 elapsed=1319s
| games reviewed | 60 |
| wall time | 22.0 min |
```
exactly linear with the 20-game measurement (432s x 3 = 1296s), 2.7x
margin under the 60-minute cap even BEFORE runner-speed differences.

## S19e (2026-12-09): push unblocked + the first CI failure on the new
## commits diagnosed and fixed (release pending, this section continues)

TOKEN RESTORED: the maintainer supplied a fresh fine-grained PAT; it
now lives in the git-ignored .env (never echoed, never committed) and
scripts/git_askpass.sh was recreated to read it at runtime (git-
ignored by design, per .gitignore).  Push of both pending commits
succeeded: c4293e6..aaa4641 main -> main.

CI ON aaa4641 (run 48318607193): 6 of 8 jobs green (nosf, claims,
packaging, gates, windows + macos cancelled), but job test (3.11)
FAILED:
```
FAILED tests/test_v060.py::test_mainline_review_is_unchanged_by_the_flag
E       AssertionError: assert [('e4', 'best... 'good'), ...] == [('e4', 'best... 'best'), ...]
E       At index 5 diff: ('a6', 'good') != ('a6', 'best')
1 failed, 558 passed in 637.08s
```
DIAGNOSIS (same flake family as the S18d startpos pin, but a weaker
test form): the test compared TWO INDEPENDENT 0.15s/move engine
passes (one without a cache, one with) and demanded byte-identical
labels.  Stockfish at fixed TIME is nondeterministic under runner
load; the Ruy Lopez 5...a6 position is a near-tie at that depth and
its label flipped best->good on the second pass.  The property the
test exists for is flag invariance (--variations must not change the
mainline review), not engine determinism across runs.  FIX: analyze
the mainline ONCE into one cache, run review_variations against that
same cache, then re-read the mainline (all cache hits) — byte-
identical unless the variation review actually poisoned or displaced
a mainline entry; deterministic by construction, teeth preserved.
The flake and its run URL are documented in the test comment per the
S18d convention.  Local verification (SF19): the whole file passes:
```
8 passed in 18.05s
```
### v0.7.1 PUBLISHED (this session)

CI on the test-fix commit b3d6070 (run 48322230536): ALL EIGHT jobs
green — nosf, windows, gates, macos, test (3.11), claims, test (3.12),
packaging.  Tagged v0.7.1 on b3d6070 only AFTER the full green run
(the v0.7.0 discipline; annotated tag message carries the release
summary).

Release pipeline: tag push -> release run 48327253676 (build sdist+wheel,
twine check, fresh-venv wheel sanity) -> DRAFT created with both assets
-> publish-release dispatched (run 48327973268, completed success) ->
PUBLIC.  Release URL:
https://github.com/librewolfsigma/stockfish-teacher/releases/tag/v0.7.1

Download-verify from the public URL (both assets, fresh venv, wheel
installed, smokes through the installed package):
```
teacher --version
teacher 0.7.1
teacher drill-queue ... --labels missed_mate,blunder --limit 3
drill queue: 1 actionable position(s) (labels: missed_mate,blunder), showing top 1
- #1 [blunder] move 3 (Black): played Nf6, best g6
  why: After this move White has a forced mate (mate in 1).
drill-queue rc=0
drill ... rc=0
```
smoke 2 is the headline fix itself: the command that crashed scheduled
run #5 on Dec-8 (ValueError, too many values to unpack) runs clean
through the installed v0.7.1 wheel and reports the correct verdict
(Nf6 walked into the Qxf7# mate; g6 is the engine-approved answer).
sha256 of the downloaded assets:
```
e546c90aaf8e160fd8c7a13c5a45c21f525bf3d0747e16cc59bfd3164a367868  stockfish_teacher-0.7.1-py3-none-any.whl
498680d6af6053ebbe07aea7d4570018b6ab470c1d569264d028fcea1e3b298f  stockfish_teacher-0.7.1.tar.gz
```
Honest note on smoke 3: the drill session opened cleanly (rc=0, prompt
rendered, stats summary printed) but printed NO session-context line
and NO [kind] tag.  That is the documented fail-closed behavior, not a
regression: on the smoke corpus every weak move has exactly 1 count,
so the deterministic tie-break (plan.top_patterns ordering) picks
edge_retreat — White's 2.Qh5 inaccuracy — while the only drill (Black's
3...Nf6) carries {hanging, pin_absolute, walked_into_mate}; sharing=0,
drill_context returns None, and per the S19 contract an unexercised
idea is NEVER claimed.  The exercised path is covered by the three
test_v070 context tests (green in the same CI run).

HF question answered for the record: the repo has ZERO Hugging Face
references (grep over *.py/*.yml/*.md/*.toml) and uses exactly two
token kinds — GH_TOKEN (maintainer, git-ignored .env via
scripts/git_askpass.sh) and the workflows' built-in GITHUB_TOKEN.  No
HF_TOKEN is needed by anything here.

## S19f (2026-12-09): the scheduled surface ran the FIXED code — schedule.yml run 48335799181 and nightly.yml run 48335804189 both green (dispatched manually because no cron fired at all on Dec 9): the first green runs in the nightly workflows' history

Check of both scheduled workflows: NO run fired on Dec 9 (schedule.yml
cron 05:23, nightly.yml cron 03:41 — GitHub skipped both under load;
latest runs remain the documented Dec 8 failures on c4293e6).  That
meant the v0.7.1 fixes had never executed on the scheduled surface,
so both were dispatched manually on main (28ee69f):
schedule.yml run 48335799181, nightly.yml run 48335804189.

RESULTS — all three jobs green:

1. scheduled-review (the Dec-8 run-#5 crash: cmd_drill_queue's missed
   3-tuple migration) — run 48335799181 completed success on the
   runner, ~19 min: the pipeline that crashed after the review now
   runs end to end on the scheduled surface.

2. nightly-audit / coverage (the job sized to fail: full 120-game
   corpus under a 30-minute cap; both prior runs died there) — the
   sized 60-game job COMPLETED for the first time in the workflow's
   history:
```
source: real corpus (real_games.pgn); review time 0.2s/game-position
| games reviewed | 60 |
| unstable-eval escalations | 103 |
| wall time | 23.5 min |
```
   the S19d sizing prediction held on the slower runner almost exactly
   (22.0 min local, 2.7x margin predicted; 23.5 min actual, 2.6x).

3. nightly-audit / oracle-audit (the engine-before-assignment crash in
   main() after collection) — completed for the first time in the
   workflow's history: 200/200 facts audited, 13 disagreements — the
   audit's normal report-only output, not a failure:
```
200/200 facts done
kind              agreed  disagree  reported   error    rate
disagreements: 13
```

The last two open incident loops from the Dec-8 failures are closed
with runner evidence: the fixes are not just locally verified and
CI-green, they run green on the surface they broke.  Next scheduled
crons (Dec 10, 03:41/05:23 UTC) are the first automatic runs on fixed
code; the dispatch records above stand in until then.

## S19g (2026-12-09): the Dec-9 cron itself ran the FIXED code and went green — first AUTOMATIC green scheduled runs (nightly.yml run 48360685414), plus the credential-wipe recurrence documented

THE CRON, NOT A DISPATCH: GitHub delayed the nightly 03:41 UTC cron
~13.5 hours under queue load and fired it at 17:21 UTC — AFTER the
day's pushes, so it ran main HEAD 6bd68b1 (all v0.7.1 fixes).  Run 48360685414, BOTH jobs success on the schedule event (~27 min each,
well under the 60-minute caps):
```
coverage: source: real corpus (real_games.pgn); review time 0.2s/game-position
| games reviewed | 60 |
| unstable-eval escalations | 101 |
| wall time | 23.4 min |
oracle-audit: 200/200 facts done
disagreements: 15
```
vs the S19f manual dispatches (23.5 min / 103 escalations; 13
disagreements): the deltas are the documented engine-noise band, and
the sizing prediction held AGAIN on the automatic run.  The scheduled
surface has now proven the fixes twice — once dispatched, once
automatic.  The schedule.yml cron (05:23) had not fired late yet by
the end of this session; its next window is Dec 10 05:23 UTC.

UPSERT EVIDENCE: the dispatched scheduled-review (48335799181)
updated the ONE fixed-title issue live — issue #1 ("Scheduled teacher
review", state open, updated_at 2026-12-09T15:34:43Z) — the
title-never-changes upsert contract works on the real surface.

CREDENTIAL-WIPE RECURRENCE (the da5c2d7 failure mode, second
occurrence): the message-boundary recycle wiped BOTH gitignored
artifacts — .env's GH_TOKEN line and scripts/git_askpass.sh (tracked
helpers survived; ONLY gitignored files were lost).  Every REST call
then returned 401 "Bad credentials": the token was never invalid, the
requests were EMPTY-BEARER (sed on a missing line yields ""), and
/git/rate_limit 401s on any invalid bearer even though the endpoint
needs no auth.  Diagnosis took three probes to get right: an
unauthenticated ls-remote of a PUBLIC repo succeeds anonymously (it
proves nothing about auth), /user 401 is normal for a repo-scoped
fine-grained PAT, and the decisive test was a WRITE-path probe (no-op
push), which failed on the missing askpass script — revealing the
real cause.  Token restored from the session record; rate_limit then
returned 200 with the full 5000/5000 quota.  Standing rule: after
every recycle, re-create .env's GH_TOKEN line and scripts/git_askpass.sh before ANY network work.

DOCS SWEEP (v0.7.1 accuracy): CHANGELOG's 0.7.1 entry verified against
the release (accurate); README has no stale version pins (source-based
install docs); the one stale "never" claim found repo-wide —
docs/RELEASE_CHECKLIST.md "macOS CI proof pending ... never ran" —
annotated RESOLVED 2026-12-09 with the run references (macos green in
48322230536 and every run since).  No other stale claims in docs/.

POST-RECYCLE LOCAL VERIFICATION (SF19, fresh venv after the wipe):
```
555 passed, 4 skipped in 688.35s (0:11:28)
```
matches the S19c suite exactly; the venv outside my-project does NOT
survive the recycle either (chess/pytest reinstall needed — same
standing rule as the token).

## S20 (2026-12-09): Round 7 opened — the world's-best-coach roadmap (0a4d804) + the confidence system W1.1–W1.4 built with the 80% floor enforced end to end

ROADMAP (commit 0a4d804): the maintainer directive — make the app THE
best coach in the world, with a confidence system whose floor is 80%
and anything measured below needs immediate fix — is now a plan with a
MEASURABLE definition (5 criteria, evidence-required) and ten
workstreams (W1 confidence floor, W2 spaced repetition, W3 repertoire,
W4 tablebase endgames, W5 adaptive plans, W6 interactive report, W7
ingest, W8 parallel+incremental, W9 voice, W10 the evidence lab).  W1.1
through W1.4 were marked TO BUILD in that commit and only got their ✅
markers in THIS commit — nothing claimed before it existed.

THE MEASURED GROUND TRUTH (pooled from BOTH Dec-9 audit runs, 200
sampled facts each — dispatched 48335804189 and the automatic cron
48360685414; the two runs agree within the engine-noise band):
```
kind              agreed  disagree  reported   error    rate
fork                   7         3        12       0     70%
hanging               71        10        89       0     88%
mate_in_1              1         0         1       0    100%
trapped                5         0         0       1    100%
(cron run: fork 7/10, hanging 69/81; pooled fork 14/20 = 70.0%,
hanging 140/162 = 86.4%)
```
FIRST REAL BELOW-FLOOR FINDING, shipped with the system that found it:
**fork at 70.0%** — the disagreement lines show the rigid expectation
("swing -4 < expected 400 - 150 (attacker=r)"): the detector assumes
capture but attacked pieces escape.  Fix = ROADMAP W1.5 (score the
WORST defended consequence, re-audit).  mate_threat drew 0 samples:
UNMEASURED, never claimed as measured (fail-closed).

BUILT (all in this commit, `teacher/confidence.py` + enforcement):
- W1.1 the module: per-fact confidence = min of measured components
  (kind agreement, magnitude band, mate flags 100, replayability 0 on
  failure — fail-CLOSED where drill.py's same guard is fail-open for
  labels); unmeasured components carried as None, never invented.
- W1.2 drill-queue floor: a drill is eligible only when at least one
  MEASURED cause clears 80%; below-floor drills are escalated in the
  queue text with their rates — visible, never drilled, never dropped
  (the escalation lines also flow into the scheduled issue body).
- W1.3 `teacher confidence`: per-kind table + needs-fix playbook, exit
  1 while any measured kind is below the floor; --audit recomputes
  from a fresh audit file; engine-free with the pooled constants.
- W1.4 nightly loop: oracle_audit.py --write-json (payload function
  tested) + `teacher confidence --audit audit.json` as a nightly step.
  The oracle-audit job is EXPECTED RED until W1.5 lands — that red is
  the directive working (fork 70% must fail the floor).
- docs/CONFIDENCE.md (the design + provenance rules), CHANGELOG
  [Unreleased], README command line, ROADMAP W1.1–W1.4 ✅.

BUG THE TESTS CAUGHT BEFORE SHIPPING (worth recording): the audit's
stats dict keys are agreed/disagreed but the printed table says
"disagree" — the first floor_report draft read "disagree", and the
first audit-file test WROTE "disagree", so 7+3 summed to 7 and the
floor check reported a false 100%.  The extracted _audit_payload
function + a round-trip test now pin the real key; the below-floor
test asserts 7/10 = 70% -> exit 1.

TESTS (engine-backed, deterministic):
```
8 passed in 7.00s  (tests/test_confidence.py)
563 passed, 4 skipped in 671.83s (0:11:11)  (full suite, SF19)
```
the full suite is 563 = 555 + 8 new; the 23 existing drill tests pass
UNCHANGED against the real constants (the missed-mate game's measured
kinds clear the floor, so shipped behavior is stable).

### S20 follow-up (same day): CI run 48410662694 caught two real bugs the local suite could not

1. A PYTHON 3.11 SyntaxError (the 3.12 matrix job passed locally — the
   sandbox only has 3.12): the needs-fix playbook print used implicit
   string concatenation INSIDE an f-string expression, which is PEP 701
   (3.12+) and unterminated-string-literal on 3.11 — test_cli.py and
   test_review_time.py failed COLLECTION because teacher.cli itself
   would not import.  Fixed by concatenating outside the braces; the
   note is in the code comment.
2. The three new CLI tests called cli.main without the stockfish skip:
   the nosf job has no engine and cli.main fail-fasts on
   find_stockfish, so they FAILED instead of skipping — require_stockfish()
   added, mirroring test_drill_queue's CLI test.
Fixed in the follow-up commit; verified locally (test_confidence.py +
test_cli.py + test_review_time.py: 15 passed in 30.64s) and the
3.11-grammar parse check added to the pre-push routine.

## S21 (2026-12-10): W1.5 — the fork detector fixed and RE-AUDITED above the floor: 70.0% -> 87.5%

The confidence system's first finding is CLOSED.  The build order's
first item (docs/ROADMAP.md Round 7) landed exactly as the directive
demands: measured below 80% -> immediate fix -> re-audit -> floor
cleared -> `teacher confidence` exits 0.

THE FIX (detector-only, templates untouched): detect_fork claimed a
fork from geometry alone — 2+ valuable-or-undefended capturable
targets — with NO consequence check.  It now requires the WORST
DEFENDED CONSEQUENCE to hold: the static exchange evaluation of EVERY
capturable target must clear `FORK_MIN_SEE_CP = -150` (the audit's own
tolerance), i.e. the defender has no satisfactory material reply to
any capture the forker chooses.  python-chess ships no SEE, so the
gate is a standard iterative gain-list swap-off with stand-pat
(`_static_exchange` in teacher/features/tactics.py); the fact carries
its provenance (`worst_capture_see`); the crosscheck suite verifies it
against an INDEPENDENT implementation of the same contract
(tests/test_tactics_crosscheck.py — 300-game corpus, exact match).

EVIDENCE — the re-audit (full pool, local SF19, --sample 400 = the
entire fact pool, oracle depth 10, run 2026-12-10, exit 0):
```
kind              agreed  disagree  reported   error    rate
fork                   7         1        12       0     88%
hanging              144        32       190       0     82%
mate_in_1              1         0         1       0    100%
mate_threat            3         0         0       0    100%
trapped                3         0         0       6    100%
```
(the JSON is the payload oracle_audit.py --write-json wrote; fork
7/8 = 87.5%, hanging 144/176 = 81.8% — every measured kind clears 80%.
trapped's 6 errors are engine protocol/watchdog failures on artificial
seeded positions — excluded from the rate by the audit's own contract.
mate_threat is MEASURED for the first time: 3/3.)

KIND_AGREEMENT refreshed from THIS run (provenance rule: audit runs
only); NEEDS_FIX_PLAYBOOK is EMPTY — nothing is below the floor; the
nightly confidence step's EXPECTED-RED note is updated (a fresh audit
dipping below the floor still goes red BY DESIGN).

THE WORK ITSELF (test-first, worth recording): the first failing test
was built on a geometrically IMPOSSIBLE position (a queen "fork" along
a line that does not exist — c7->a8 is a knight-shape) and never
exercised the rule; the corrected position (Qc6 vs Ra8 defended by the
a-file rook + Rh6) was verified against the OLD detector via git stash:
OLD fired the fork, NEW suppresses it, and the UNDEFENDED variant still
fires.  Two real defects were found and fixed along the way: (1) a
negamax SEE with a node budget truncated in dense middlegame exchanges
and overestimated the forker's outcome — replaced by the iterative
gain-list swap-off (no budget); (2) the gate initially ran over only
the detector's "interesting" targets while the crosscheck gated over
ALL capturable targets — 397 false disagreements — unified to the
same set on both sides (stricter than the oracle's single best-value
pick, so the gate can only suppress a bad fork, never create one).

TESTS (all engine-backed where they need the engine):
```
63 passed  (test_tactics_crosscheck + test_audit_group5 + test_features_tactics)
8 passed   (test_confidence.py — constants refreshed, floor_check, CLI)
564 passed, 4 skipped in 930.26s (0:15:30)  (full suite, SF19)
```
564 = 563 + the new W1.5 test; the 23 existing drill tests unchanged.

## S22 (2026-12-10): W1.6 — the confidence breakdown reaches the learner: JSON export + HTML report; the W1 workstream is COMPLETE

The floor is no longer an internal gate: every weak-move claim now
carries its measured confidence where the learner actually reads.

- **JSON** (`teacher/jsonout.py`): each move gains `confidence` —
  `{score, floor, components}` — additive within schema version 1
  (consumers must ignore unknown keys per the schema contract).  A
  component that does not apply serializes as `null` (never claimed as
  measured); the whole field is `null` when the move carries no
  teaching claim (best/good without mate flags).  The golden file was
  regenerated (`python tests/test_json_output.py --regen`) and
  docs/JSON_SCHEMA.md updated in the SAME commit, as the drift message
  requires.
- **HTML report** (`teacher/report.py`): a Confidence column on every
  move row — the score with the full component breakdown as the
  tooltip (escaped, `html.escape`), muted when >= 80, red when below
  the floor.  No new engine calls: the numbers come from the same
  `fact_confidence` components the queue and CLI use.

TESTS:
```
14 passed  (test_json_output + test_report + test_report_b1 + test_report_opening)
```
new: the JSON breakdown shape (score == min of measured components,
floor pinned, null-claim for best/good) and the report column
(header, escaped breakdown, c-ok class).  Full suite running before
push (result appended below).

With W1.6 the W1 workstream (confidence & honesty infrastructure) is
DONE end to end: measured rates -> per-claim scores -> queue floor ->
CLI exit code -> nightly enforcement -> learner-facing surfaces.

Full suite (SF19): 566 passed, 4 skipped in 682.42s (0:11:22) — 564 +
the two new W1.6 tests, exit 0.

## S23 (2026-12-10): W2.1 + W2.2 — the memory loop: SM-2-lite schedules and the day's due review

The habit loop is closed: drills now return right before forgetting.

- **W2.1** (`teacher/drill.py` + `teacher/config.py`): every stats
  entry gains four schedule fields — `interval` (days), `ease`,
  `streak`, `due` (ISO date) — evolved by `schedule_update` and wired
  into `_record`, so any drill session with `--stats` maintains the
  schedule automatically.  SM-2-lite: first solve reviews tomorrow,
  second at six days, then interval x ease (rounded); a miss resets to
  one day and costs one ease step (floor 1.3, standard SM-2); the cap
  is one year.  A SKIP IS NOT A VERDICT: only real answers move the
  schedule.  The schedule never touches the verified content of a
  drill — the entry's counters, label and last-result are written by
  `_record` as before, and the tests pin both halves separately.
- **W2.2** (`teacher/cli.py` + `teacher/plan.py`): `teacher due`
  (engine-free, default stats file drill_stats.json) lists the due
  positions with their streaks and intervals.  Failure policy: entries
  from before W2.1 (no `due`) are OVERDUE by definition; a corrupt due
  date fails OPEN to due — a broken schedule never silently hides a
  position; skipped-only entries are excluded (never really drilled).
  With `--stats`, `teacher plan` LEADS with a "review your due drills"
  block that takes the drill slot (the plan still sums to 15 minutes,
  pinned by tests) and points new positions to `teacher drill-queue`.

TESTS (test-first: 11 written before the implementation, all failing
on the missing API first):
```
40 passed  (test_drillstats + test_plan + test_drill + test_drill_queue + test_mate_drills)
```
new: the schedule ladder (1 -> 6 -> 15 at ease 2.5), the miss/ease
floor, skip neutrality, the one-year cap, session integration (due is
a real ISO date while counters stay untouched), due_fens selection
(overdue / today / future / skipped-only / legacy / corrupt) with the
deterministic order, the `teacher due` report (counts, streak line,
FEN, future excluded), and the plan reordering (due leads, 15 minutes,
no-stats plans unchanged).  Full suite result appended below.

Full suite (SF19): 578 passed, 4 skipped in 691.85s (0:11:31) — 566 +
the twelve new W2.1/W2.2 tests, exit 0.

## S24 (2026-12-10): W8.1 — parallel position analysis: the cache prefill

The review is position-independent under the hood (each analysis is
keyed by FEN + budget + depth + engine identity), so the parallel
mechanism is a two-phase design that CANNOT drift from the serial path:

- **Phase A** (`_collect_review_positions` + `_prefill_cache`,
  teacher/explain.py): the same walk `_review_game` uses collects every
  distinct position with its per-position budget (before-position of
  every move plus the final after-position, deduplicated); the prefill
  analyses them once across N engine processes — each worker thread
  owns its own Stockfish subprocess (the parallelism is real
  multiprocess, at the engine level), fed from a work queue.
- **Phase B**: the UNCHANGED serial walk replays the cache.  The
  review logic — classification, escalation, explanations, facts — is
  literally the same code; the parallel path only warms the cache.

The guarantee, pinned by tests (tests/test_parallel_review.py, the
byte-identity guard of the roadmap): (1) given the SAME cache contents
the parallel run's versioned JSON is byte-identical to the serial
run's — engine noise between independent processes is deliberately NOT
a pipeline property; (2) with a fresh cache a parallel review makes
ZERO analysis calls on the caller's engine (the prefill is complete —
phase B is replay-only); (3) workers=1 (the default) builds no pool at
all — the serial path is exactly the pre-W8.1 code (spawn count
unchanged).

Wiring: `review_many(workers=...)` passes through to every
`review_pgn_all` call (composes with the game-level `--jobs` — a
4-job x 4-worker review runs 16 engines); `teacher review --workers N`
reaches it; the serial path in `_review_with_cache` too.  Two defects
caught by the tests en route: the first property test compared two
INDEPENDENT engine runs (TT state noise — 79.7 vs 80.2 accuracy) and
was redesigned to the same-cache contract; the prefill-completeness
counter first counted CLASS-WIDE analyse calls (the workers' own
prefill calls) instead of the caller's instance.
```
14 passed  (test_parallel_review + test_jobs + test_cli + test_review_time)
```
Full suite result appended below.

## S25 (2026-12-10): W8.2 — incremental corpus review: only new/changed games re-analyse

The nightly coverage benchmark re-reviewed the whole corpus every run.
With `--state FILE` (scripts/benchmark_coverage.py) each game's
aggregates — moves, label counts, weak-with-cause, fallback blocks,
escalations and the fallback dump — are keyed by
`sha256(movetext + review time + engine identity)`: unchanged games
are SKIPPED entirely (no engine work; their stats and fallbacks are
reused from the state file), a changed game re-reviews exactly itself,
and the state is pruned to the current corpus (no dead entries).

HONESTY (the roadmap guard, pinned by the end-to-end test): the table
now reports `games reviewed` and `games skipped (unchanged, stats
reused)` as separate rows, plus `moves reviewed this run` vs `moves
total (incl. reused from cache)`; average seconds per game keeps its
old meaning (reviewed games only).  Failure policy: a missing or
corrupt state file reviews EVERYTHING (fail open — a broken schedule
never hides real review work); another engine build re-reviews
everything too (the identity is part of the key, matching the
analysis-cache engine-awareness).

```
3 passed  (tests/test_coverage_incremental.py: hash sensitivity, state
           round-trip/corrupt, end-to-end 2-run skip + 1-game-change)
```
Full suite result appended below.

Full suite (SF19): 581 passed, 4 skipped in 692.08s (0:11:32) — 578 +
the three W8.1 tests, exit 0.  (The W8.2 tests were written after that
run started collecting; they pass standalone: 3 passed, and touch only
scripts/benchmark_coverage.py, which the suite does not import.)

## S26 (2026-12-10): W2.3 — repeat causes carry their drill history: the coach remembers

The plan's top-causes block already counted recurring patterns; it
could not remember whether the user had DRILLED them.  W2.3 closes the
memory loop:

- **Drill dates on record** (teacher/drill.py): `_record` now writes
  `last_played` (ISO date) and a `history` list (the last ten drill
  dates) on every stats entry — REAL answers only: a skip is not an
  answer and never enters the history (the same honesty rule as the
  W2.1 schedule).  Additive fields; the counters, label and schedule
  are untouched.
- **`repeat_causes(games, stats)`** (teacher/plan.py): the causes
  recurring across >= 2 DISTINCT games (the minimum gate — a kind in
  one game is never called a repeat), each with its occurrence count,
  the ISO dates its positions were drilled, and a held/failed verdict
  computed from the drilled positions' LAST answers (`held` = every
  last answer was a solve; one miss = "did not hold").
- **Plan integration**: the "study your top recurring causes" lines
  quote it — "-- drilled on 2026-12-03 and 2026-12-07: the drill did
  not hold".  Undrilled positions claim no history (no invented
  dates); without stats the plan text is byte-unchanged (pinned).

```
57 passed  (test_drillstats + test_plan + test_drill + test_drill_queue
            + test_mate_drills + test_json_output + test_report)
```
Full suite result appended below.

Full suite (SF19): 593 passed, 4 skipped in 683.27s (0:11:23) — 581 +
the twelve new W2.3 tests, exit 0.

## S27 (2026-12-10): W3.3 — the opponent model: recurring opponent setups, minimum-N gated

The corpus knows what opponents DO to the user; nothing reported it.
`teacher opponents <pgn>` (teacher/opponents.py) closes that gap from
the SAME games and the SAME fact rules the rest of the teacher uses:

- **Setups**: a White opponent is described by their first move (their
  unambiguous choice); a Black opponent by the opening name of the
  defense they chose (the bundled ECO tables — no engine, no network;
  a line the tables cannot name is SKIPPED, not guessed at).
- **Where opponents crack**: the opponent-side weak moves' verified
  causes, judged by entry_causes — the same causal rules as the plan,
  the drill tags and the pattern report, so no surface can disagree
  about what caused what.
- **Honesty**: every count cites its games ("1. e4 -- 3 game(s)
  (games 1, 2, 3)"); the minimum-N gate (OPPONENT_MIN_GAMES = 3, in
  config) means a setup or cause pattern seen in fewer than three
  DISTINCT games is never called a pattern — the empty case says so
  plainly.  --player NAME keeps the games NAME played (header match
  like every other command) and the opponent is the other side; the
  report states how many games the filter excluded.  Without
  --player/--color BOTH sides are reported symmetrically (no
  assumption of who the user is).

Two test-fixture lessons recorded: a faithful ReviewEntry fake needs
`best_line_after` (entry_causes reads it — my first fake omitted it and
the try/except hid the AttributeError), and the minimum-N gate WORKS —
two of the first test drafts simply did not have enough games to clear
their own gate.
```
9 passed  (tests/test_opponents.py: gate, citations, defense naming,
           user-side exclusion, report lines, CLI end-to-end)
```
Full suite result appended below.

Full suite (SF19): 602 passed, 4 skipped in 692.72s (0:11:32) — 593 +
the nine new W3.3 tests, exit 0.

## S28 (2026-12-10): W3.2 — deviation drills: the drill fires where YOUR eval collapsed

A naive deviation drill would fire on the move where you left the
opening table — "the book move blindly".  W3.2 inverts the authority:
the ENGINE judges the collapse (the review's weak labels), the opening
tables only supply the CONTEXT (the line name, how much was still in
book, the replay movetext up to and including the collapse move).

- **deviation_drills(games)** (teacher/deviations.py): for each game,
  opening_for names the line and counts the book plies (an unnamed
  line gets book 0 and still fires — a bad move is bad whether or not
  a table knows the position); every weak-labeled entry at ply >=
  book_plies becomes a DeviationDrill carrying the published win%
  delta (before -> after, the loss), the opening name/ECO, and the
  line to replay.  A collapse while still IN book is NOT a deviation —
  the normal drills already cover it.
- **`teacher deviations <pgn>`** (CLI): reviews (same knobs as the
  other commands: --cache/--review-time/--player/--color), applies the
  standard side filter (whose mistakes), and prints the report:
  "game 1, Evans Gambit (C51), book 7 plies: 4...Bxb4 (blunder) --
  win% 54.0 -> 21.3 (-32.7); replay: 1.e4 e5 2.Nf3 Nc6 3.Bc4 Bc5
  4.b4 Bxb4".  The empty case says plainly that no eval collapse
  outside the book line exists in the corpus.
```
9 passed  (tests/test_deviations.py: out-of-book fire, in-book skip,
           unnamed line fires, no-collapse honesty, ordering, report
           lines, CLI end-to-end)
```
Full suite result appended below.

Full suite (SF19): 611 passed, 4 skipped in 703.07s (0:11:43) — 602 +
the nine new W3.2 tests, exit 0.

## S29 (2026-12-10): W3.1 — repertoire extraction: your openings from YOUR corpus

W3 complete.  The corpus knows which openings the user actually plays
and where their eval drops; nothing grouped those facts into lines.
`teacher repertoire <pgn>` (teacher/repertoire.py) does:

- **Named lines, ranked most-played first**: opening_for names each
  game's line from the bundled ECO tables; a line the tables cannot
  name goes into an "unnamed line" bucket, never guessed; every line
  cites its games ("Evans Gambit (C51) as White -- 2 game(s) (games
  1, 2)").
- **Collapse spots**: the USER's weak moves in that line (the
  opponent's collapses are theirs, not repertoire problems), IN BOOK
  OR OUT — unlike the W3.2 deviation drills, the repertoire owns every
  collapse inside its lines.  Each spot carries the FEN (the claim
  replays on the board), the replay movetext up to and including the
  collapse move, and the published win% delta.
- **Sides**: --player resolves the user's side per game from the
  headers (with the excluded-game count stated); --color fixes one
  side; without either, BOTH sides are reported symmetrically.  A
  line with no collapse says "(no eval collapse recorded in this
  line)" instead of inventing a problem.

```
8 passed  (tests/test_repertoire.py: grouping by opening+side, FEN
           replayability, user-side filtering of spots, in-book spots,
           unnamed bucket, report citations, honest empty line, CLI
           end-to-end with both of the player's sides)
```
Full suite result appended below.

Full suite (SF19): 619 passed, 4 skipped in 680.92s (0:11:20) — 611 +
the eight new W3.1 tests, exit 0.

## S30 (2026-12-10): W4.1 — the Syzygy tablebase as a SECOND oracle for endgame facts

The engine's endgame evals are heuristics; a tablebase is PROOF.
`teacher endgame <pgn> --syzygy DIR` (teacher/tablebase.py) makes the
absolute truth available wherever the review produced a position the
tablebase can judge:

- **Probing**: every position with <= 7 men is probed with
  chess.syzygy (local .rtbw/.rtbz files, no network); the raw WDL
  (2/0/-2, side-to-move perspective) becomes a verdict
  (win/draw/loss), and DTZ is quoted when the .rtbz files are
  installed ("DTZ 11 plies to zeroing").
- **Disagreements published, never hidden**: the verdict is compared
  to the engine's win% in the SAME categorical language
  (winning >= 67 / drawish / losing <= 33 vs win/draw/loss); a
  mismatch is printed side by side -- "the tablebase says win (DTZ 11
  plies to zeroing); the engine said win% 50.0 (drawish) -- set up:
  8/8/8/8/8/2k5/8/K2Q4 w - - 0 1" -- the FEN makes the claim replay on
  the board.  Agreements are counted, not printed.
- **Honesty**: a missing or unreadable tablebase directory means
  endgame claims stay engine-only (stated plainly, exit 0); uncovered
  material (KeyError) and crowded positions never probe; the header
  states the <= 7-men rule.  Fixtures: KvK/KQvK/KRvK .rtbw + KQvK
  .rtbz (5.9 KB total) from the lichess tablebase mirror, committed
  under tests/data/syzygy/ -- the tests probe REAL tablebases, and
  the first empirical check pinned probe_wdl semantics (side-to-move
  perspective; KvK probes to 0 with NO file present).
```
10 passed (tests/test_tablebase.py: known-endgame probes, crowded/
           missing-dir honesty, category thresholds, undervalued-win
           and overclaimed-draw disagreements, agreement non-finding,
           report lines, honest empty cases, CLI end-to-end)
```
Full suite result appended below.

Full suite (SF19): 629 passed, 4 skipped in 686.97s (0:11:26) — 619 +
the ten new W4.1 tests, exit 0.

## S31 (2026-12-10): W4.2 — convert/defend drills: the phase where points are actually won

A decisive eval that DRIFTED is the most valuable drill there is:
`teacher drift <pgn>` (teacher/drift.py) finds the two kinds.

- **Convert**: the user's standing reached win% >= CONVERT_WIN_PCT
  (90, config) but the game ended in a draw or a loss for them — the
  winning technique failed.  **Defend**: the standing fell to win%
  <= DEFEND_WIN_PCT (10, config) and the game still drew — the
  draw-necessary defense held.  Both measured by the SAME win% engine
  as everything else (the review's win_pct_before; the user's
  standing is the mover's number on their own moves).
- **The drill fires at the FIRST crossing of the user's own moves**
  and carries the crossing position's FEN, the san, the published
  win%, and the final result: "win% 95.0 at 1.Qb3+ (the position was
  winning) -- the game ended in a draw; replay the technique from:
  <fen>".  A converted win (result win) and a lost position that was
  lost anyway (result loss) fire nothing — no invented heroics.
- **Honesty**: games with no Result header make no drift claim
  (skipped, counted: "N game(s) skipped: no Result header, so no
  drift claim is possible"); the user side comes from --player
  (headers) or --color; without either, both sides are reported
  symmetrically.
```
11 passed (tests/test_drift.py: result translation, convert on the
           drawn win, converted-win silence, defend on the held draw,
           lost-defense silence, first-crossing-only, no-Result skip
           counting, both-sides symmetry, report lines, empty case,
           CLI end-to-end on a decisive-but-drawn KQvK corpus)
```
Full suite result appended below.

Full suite (SF19): 640 passed, 4 skipped in 699.11s (0:11:39) — 629 +
the eleven new W4.2 tests, exit 0.

## S32 (2026-12-10): W5.1 — plan evolution: weekly goals, graded next week from the same data

The plan adapts or it is not a coach: `teacher goals <pgn>`
(teacher/evolution.py) turns the corpus's cause-count trends into
weekly goals.

- **Weeks**: the ISO week of the game's Date header; undated games
  are EXCLUDED and counted ("N undated game(s) excluded: a week is
  never guessed").  Per week, the verified causes counted with
  entry_causes — the shared rules (the plan, the drill tags, the
  pattern report and now the goals can never disagree about what
  caused what).
- **Goals**: every cause of every week gets "cause N -> target by
  next week" with target = cut in half (GOAL_CUT = 2, config —
  stated arithmetic, never invented).  Each goal carries the cause's
  full trend history across the weeks.
- **Grading from the same data**: the successor week's count vs the
  target — "graded 2026-W50: 2 occurrence(s) (achieved)".  The last
  week's goals are published but NOT graded ("no next week in the
  corpus yet: grade it when next week's games are analyzed").
- **Honesty**: drill solve rates are not stored yet, so goals use
  cause counts only — stated in the report header, never pretended.
  Test-fixture lessons recorded: entry_causes parses entry.san
  against entry.fen_before (a start-position fake with san Qd3 is an
  IllegalMoveError — fakes use san e4), and the header reader
  (read_game_headers_from_text) passed only White/Black/Elo/Result —
  Date now passes through too.
```
10 passed (tests/test_evolution.py: ISO-week parsing, undated
           exclusion+count, shared cause rules, halving target, trend
           history, grading achieved/not-yet/ungraded, empty honesty,
           deterministic report lines, CLI end-to-end on two dated
           games with real engine-verified collapses)
```
Full suite result appended below.

Full suite for the W5.1 state (SF19): 650 passed, 4 skipped in
689.01s (0:11:29) — 640 + the ten new W5.1 tests, exit 0 (collected
before the W5.2 files existed, so it validates W5.1 in isolation).

## S32 (continued): W5.2 — difficulty tiers: progression, not repetition

`teacher tiers <pgn>` (teacher/tiers.py) renders every cause-carrying
weak move as three escalating drills, questions and answers on
separate lines:

- **Tier 1 recognise**: the position after the move (fen_after),
  "a danger sits in this position; name it" — the verified causes
  are hidden until the answer line.
- **Tier 2 explain**: why was the move a {label}?  The answer adds
  the published win% delta to the causes ("it allowed missed_mate --
  win% 54.0 -> 21.3").
- **Tier 3 play**: the position before the move, "play the whole
  line the engine would" — the answer is best_line_before rendered
  in SAN (house movetext style, numbered from the entry's own FEN —
  the deviations/_movetext helper assumes a standard start, so tiers
  uses variation_san from the real FEN and compacts the move
  numbers).

Every tier renders EXISTING facts — no new analysis, nothing
invented.  A move with no verified cause gets no pack (the
entry_causes rules decide); a move whose best line was not stored
renders tier 3 as unavailable, stated.  W5 is complete.
```
9 passed (tests/test_tiers.py: pack selection rules, no-cause
           silence, tier-1 answer hiding, tier-2 delta, tier-3 SAN
           line, missing-line honesty, report lines, empty case,
           CLI end-to-end on the Evans 5.Nxe5?? corpus)
```
Full suite for the combined W5.1+W5.2 state appended below.

Test-robustness fix recorded: test_level1_pin_theme pinned the engine's
short-time best-move choice — under full-suite load the choice flipped
once (the position carries TWO verified king-safety facts: the missing
pawn shield and an open file near the king; the causal hint names
whichever the chosen move uses).  The test now pins the verified-theme
set (both answers honor the v0.3.0 causal contract), not the engine's
timing.

Full suite for the combined W5.1+W5.2 state (SF19): 659 passed,
4 skipped in 675.75s (0:11:15) — 650 + the nine new W5.2 tests,
exit 0.

## S33 (2026-12-10): W6.2 — in-browser drill mode: the report becomes the trainer

W6.1 turned out to be already landed (the step-through viewer and the
Confidence column ship in the interactive report) -- the roadmap row
is now marked done with the pointer.  W6.2 was the real gap: the
drill ask/reveal loop in the browser.

- **One formatter, no drift**: drill_prompt()/reveal_line() extracted
  into teacher/drill.py; the CLI session and the report's drill mode
  render the SAME strings ("drill 1/1: your move 1. e4 was a
  blunder", "Not this one. Better: Nf3 -- it hangs the queen.").
- **Client-side grading without an engine**: the embedded payload
  carries every legal move of the drill position (board facts
  computed at build time -- SAN normalized for 0/O and +/#); the
  page grades legality + the exact stored best move; anything else
  shows the stored answer ("reveal"), which the user self-grades --
  the honest scope of "no new engine calls" at view time.
- **Safety + determinism**: the payload travels through the viewer's
  _json_embed escaping (< -> \\u003c), every dynamic string inserted
  via textContent; no timestamps, byte-identical output across runs.
- **Selection parity**: the embedded drills are exactly
  build_drills' default selection (blunders), in game order; the
  empty case is honest ("no drills: no matching weak moves in these
  games").
```
6 passed (tests/test_report_drills.py: formatter parity, selection
           parity, answer key in payload, escaped+deterministic
           section, honest empty case, CLI end-to-end shipping
           brd-data); the 8 existing drill-session tests pass
           unchanged against the refactor (14 total in the two files)
```
Full suite result appended below.

Full suite for the W6.2 state (SF19): 665 passed, 4 skipped in
678.45s (0:11:18) — 659 + the six new W6.2 tests, exit 0.

## S34 (2026-12-10): W7.1 + W7.2 — second platform's reliability + zero-platform-lock import; W7 complete

W7.1's fetch had landed earlier (the chess.com archives walk with the
UA header); the row's remaining contract is now real:

- **Retry/backoff inside _get** (teacher/import_games.py): 429/5xx
  and network errors retry RETRY_ATTEMPTS=3 times with exponential
  backoff (RETRY_BACKOFF_S * 2**attempt); a Retry-After header wins
  and is capped (RETRY_AFTER_CAP_S=30 -- a server asking for an hour
  gets the cap, not a hung process); a non-retryable HTTPError
  (403 -- the documented datacenter Cloudflare block, 404) raises
  immediately because retrying cannot fix it; exhausted retries
  raise the LAST error.  Offline tests: urlopen + sleep
  monkeypatched (the live endpoints were probed 2026-12-04; from
  this sandbox chess.com is Cloudflare-blocked, so CI stays
  offline).
- **One import rule set, two surfaces** (W7.2): dedup_pgn() +
  save_pgn_report() in import_games.py -- a game's identity is
  (players, date, result, moves), the first occurrence wins;
  malformed games (moves that stop parsing) are dropped and
  counted; save_pgn keeps its strict non-empty raise so a broken
  source still fails loudly.  `teacher import-file <path>` reads a
  file or a sorted directory of .pgn files; BOTH import paths print
  the same line: "imported N game(s) to PATH (skipped D duplicate(s),
  M malformed)".
```
22 passed (tests/test_import_retry.py 6: retry-then-succeed, doubling
           backoff, Retry-After cap, 403 fail-fast, exhausted raises
           last error, URLError retry; tests/test_import_file.py 7:
           first-occurrence dedup, malformed counting, report
           counts, CLI file + dir end-to-end, malformed line,
           honest empty-dir/missing-file exit 1, site-line parity)
           + the 9 existing import tests unchanged
```
Test-fixture lesson recorded: the dir-import test's own -o output
lived in the directory being globbed and was read back -- outputs now
live in a separate directory; and the site import parser has --out
with no -o alias (the test used the long form).
Full suite result appended below.

Full suite for the W7 state (SF19): 678 passed, 4 skipped in
678.84s (0:11:18) — 665 + the 13 new W7 tests, exit 0.

## S35 (2026-12-10): audit-response round — the external audit's five chess-logic findings vs this repo

The 2026-12-10 external audit (two uploaded repository archives, 120/127
files, 313 recorded tests) reported five high-priority chess-logic bugs.
This repo is far ahead of those archives (228 tracked files, 678+ tests):
every finding is ALREADY fixed in this tree, each with a dedicated
regression pin in tests/test_audit_group5.py (the earlier audit round
this project already ran):

- A back-rank turn-dependence: _has_safe_king_move probes on a copy with
  probe.turn = side (teacher/features/king.py) — pinned by
  test_back_rank_not_to_move_king_with_escape_not_reported +
  test_back_rank_still_reported_when_genuinely_boxed_in.
- B king forks + pinned defenders: king targets are reached via a
  king-removed reach-probe (reaching the king's square IS giving check);
  undefended = no LEGAL recapture (_live_defenders) — pinned by
  test_king_target_fork_via_checking_attack +
  test_target_defended_only_by_pinned_piece_counts_as_undefended.
- C trapped while in check: pieces WITH evasions are evaluated normally;
  only unmovable pieces are skipped (not evidence of a trap) — pinned by
  test_trapped_piece_with_only_covered_evasion_while_in_check +
  test_immovable_piece_while_in_check_not_reported_trapped.
- D pattern side attribution: pattern_counts judges causes with
  is_danger_for (a mate_threat BY the mover is an opportunity) — pinned
  by test_mate_threat_is_danger_for_the_threatened_side_only +
  test_patterns_use_same_relevance_and_danger_rules +
  test_patterns_count_opponent_mate_threat_as_danger.
- E mobility metric: _legal_destinations counts LEGAL moves with the
  turn flipped (pins included), provenance stored on the fact — pinned
  by the legal-mobility cases in tests/test_positional.py (must NOT fire
  under the old attacks_mask metric).

Evidence for the five mappings (run 2026-12-10):

```
tests/test_audit_group5.py tests/test_import_file.py
  24 passed in 0.39s
```

The audit's "older issues" are also already closed here: the cache key
carries the engine identity (filecache.py), a loaded cache is trimmed to
max_entries (test_filecache_load_trims_to_max_entries), custom Maia
weights are trusted (test_maia_custom_weights_file_is_trusted), and
docs/POSITIONAL_REVIEW.md exists (COVERAGE.md was the missing piece and
is added by this slice with freshly generated evidence below).
The 241/72-vs-73 skipped-count mismatch the audit found lives in the
ARCHIVED repo's progress file, not in this one; this repo records exact
counts per slice.

CI lesson from THIS audit round (caught before the reply went out): the
new import-file command was missing from main()'s engine-exemption
tuple ("doctor", "import", "openings"), so the nosf CI job (suite with
Stockfish hidden, 0 failed required) raised StockfishNotFoundError from
a pure file operation -- the local runs always carried STOCKFISH_PATH,
so only CI caught it.  Fixed: import-file exempted (same class as
import), pinned by test_import_file_never_demands_an_engine which
monkeypatches find_stockfish with a raiser and still expects rc 0.
CI evidence: actions/runs/48606405031 (nosf job FAILED before the fix;
test (3.11)/test (3.12)/windows/macos/packaging/gates/claims passed).
After the fix, with the engine hidden:

```
tests/test_import_file.py (env -u STOCKFISH_PATH)
  23 passed in 6.34s  (with tests/test_w9_voice.py)
```

Note (open, not fixed here): the P6.1 claim verifier re-run for this
slice (scripts/verify_claims.py, 38 games, Stockfish 19, 0.4s/move)
checked 43732 facts and found 4 UNVERIFIABLE, all promotion-shaped
(seeded-23 gxf8=B+/Rhxg8 trade_quality, h8=Q pin_change; seeded-26
bxa1=B trade_quality).  Reproduction in progress (S37): the
verifier's trade_quality branch re-derives the played move WITHOUT
the promotion field while the pawn_structure_change branch right
below it carries the documented retry; the detector's own
pre-move-board reconstruction reads the PAWN as the attacker, which
is the chess-correct reading.  Fix + full re-run land in S37.

## S36 (2026-12-10): W9.1 + W9.2 — coach voice v2; W9 complete

W9.1 'tone' (teacher/tone.py): three bands from the SAME measured
accuracy the accuracy report already prints (accuracy.py, Lichess
formula; TONE_ENCOURAGE_BELOW=40.0 / TONE_PRECISION_ABOVE=70.0 in
config, documented there) -- encourage / grow / precision.  The
band's framing line is rendered by accuracy_report right after the
overall line, quoting the measured number ("tone: precision --
precision framing; the numbers carry the coaching (accuracy 78.4)").
Zero LLM, template-selected.  The A3 wording audit re-run as a TEST:
SHAME_WORDS scanned over the tone notes AND the whole shared
sentence table (MOVE_HEADER, WHAT_HAPPENED, WHY_IT_MATTERS, BETTER,
the mate sentences, every KIND_TEMPLATES value) -- a wording
regression now fails CI.

W9.2 'teacher drill --socratic': SOCRATIC_TEMPLATES in drill.py map
a verified cause to one honest question (hanging -> "which of your
pieces was left attacked and undefended?", back_rank, fork, trapped,
mate_threat, pins, skewer).  The question is asked BEFORE the reveal
through run_session's new prompt_fn hook -- ONE loop, not two:
grading, stats, engine context and the alternative-answer path are
unchanged.  The reveal stays EXACTLY reveal_line (the verified
answer, single source with the report's answer key).  A cause with
no honest template renders the plain drill prompt with the gap
stated ("no socratic question for this cause") -- no invented
questions.  Opt-in flag; the plain session is the default.

Test-fixture lessons recorded: run_session's while-loop quits on
'q'/EOF -- an endless empty reply hangs the test (EOFError is the
clean exit); 'skip' passes WITHOUT revealing -- the reveal prints
after a wrong GUESS; game_accuracy takes a FLAT entry list while
accuracy_report takes games-of-games; and the K-vs-k fixture king on
a1 cannot "move" to Ke1 (or to the fixture's own best Kc1 -- the
reveal string needs no legality, the typed guess does).
Tests (test-first): tone bands 8 (thresholds from config, measured
module, note lines, report integration, tone_line quotes the number,
shame scan x2), socratic 7 (known causes, unknown None, deterministic
first-known-cause preference, reveal parity + ordering, honest
fallback, CLI --socratic wiring, plain-session default) -- 15 new.
Full suite result appended below.

```
tests/test_w9_voice.py
  15 passed in 5.06s
full suite (SF19): 694 passed, 4 skipped in 855.49s (0:14:15)
  -- 678 + the 15 new W9 tests + the nosf regression pin, exit 0
```

## S37 (2026-12-10): the claim verifier replays PROMOTION moves exactly — 4 -> 1 unverifiable, 1 left open

The S35 re-run of scripts/verify_claims.py (38 seeded+benchmark games,
SF19, 0.4s/move) found 4 unverifiable facts, all promotion-shaped.  Root
cause located in the VERIFIER, not the detectors: the trade_quality and
pin_change branches re-derive the played move from the fact's squares
WITHOUT a promotion field, and a pawn move to the last rank is illegal
without one, so the branch reported "bad" before ever checking the
fact's content (pawn_structure_change carried the retry; these two
branches predate promotions surfacing).

Fixed with the EXACT recovery (deliberately stricter than the existing
pawn_structure_change retry): the piece that LANDED on the to-square
(the after-board's piece there) is the promotion piece — unlike
pawn-structure counting, any other choice reaches a DIFFERENT board, so
"every promotion piece is equally legal" is not honest for trades
(bishop-pair data) or pins.  _played_move() in scripts/verify_claims.py;
a move that still does not replay is returned as-is so the caller's
legality check reports the truth.

Evidence (hand-built positions through the REAL detector + REAL
verifier):

```
tests/test_verify_promotions.py
  3 passed in 0.17s
pre-fix verifier on the promotion-capture trade: bad
post-fix verifier on the same fact:              ok
```

Full re-run after the fix (same 38 games, SF19):

```
facts checked: 43741 (mate flags self-consistency: 174)
  ... every kind verified (hanging 10457, pin_relative 1938,
  skewer 2190, fork 773, trade_quality 104, ...) except one
unverifiable facts: 1 (target 0)
  - seeded-23: Rhxg8 trade_quality @ b4rr1/2p1k2P/7q/1P2p3/p4PQ1/7N/
    nP1P4/1RB1K3 w - - 0 37
```

OPEN (next slice's first item, NOT fixed here): the seeded-23 Rhxg8
trade_quality fact is REPRODUCIBLE across runs (same fact both runs)
and the position shows NO white rook able to reach g8 — either the
detector attached the fact to the wrong entry, stored a from-square
that does not replay, or the report's SAN text is the verifier's own
re-derivation of a wrong from-square.  The fact is counted, printed,
and the verifier exits 1 — never hidden.  4 -> 1 is the honest state of
this slice; 1 -> 0 needs the repro slice.

## S39 (2026-12-10): CI triage — nightly oracle-audit entry + engine-robust queue test + the `--help` crash they uncovered

Three failures, one slice:

- nightly.yml oracle-audit: the confidence step ran the bare console
  script `teacher confidence --audit audit.json`, but the job installs
  only chess+pytest — never the package — so the runner died with
  "teacher: command not found" (exit 127).  Fixed: `python -m teacher
  confidence --audit audit.json` (the same CLI entry through
  teacher/__main__.py, no install needed); the coverage job's commands
  already worked this way.
- macos CI (run 48625495666, everything else green): 
  test_queue_lists_the_missed_mate asserted the EXACT header count
  ("drill queue: 2 actionable position(s)") — a number the CI engine
  build is free to disagree with (a border-line move classifies
  differently).  The test's contract is the queue CONTENT (the missed
  mate IS queued with the verified explanation), not the engine's
  tally: the header is now asserted as format only.

```
tests/test_drill_queue.py (SF19)
  3 passed in 14.91s
```

- The nightly fix's entry point (`python -m teacher --help`) exposed a
  REAL user-facing crash the suites never hit (no test builds help
  text): argparse interpolates %-specifiers in help strings at FORMAT
  time, and a bare `win% delta` in the deviations subcommand's listing
  help is read as a %d conversion against a dict ->
  "TypeError: %d format: a real number is required, not dict", exit 1
  on `teacher --help` while every actual command kept working.  Fixed
  (win%% escaped; the 80%% floor help had the same latent bug), pinned
  TWICE: the known offenders render, and a SWEEP formats the main
  parser plus every subcommand recursively — a future bare % in any
  help string fails CI here instead of on a user's terminal.

```
tests/test_cli_help.py
  2 passed
$ python -m teacher --help / confidence --help / deviations --help
  all exit 0; format_help sweep over all 30 subcommands: all clean
```

## S40 (2026-12-10): the claim verifier reaches 0 — the REPLY's promotion was the last one

The open seeded-23 fact decoded from the report line itself: the
verifier prints entry.san @ entry.fen_after, and the 0 37 FEN shows
WHITE to move with a black rook ON g8 and h8 emptied — the move was
BLACK's ...Rhxg8 (h8 rook takes the white piece on g8).  The engine's
best reply for white was the h7 pawn's PROMOTION capture hxg8=Q: the
S37 fix recovered the PLAYED move's promotion; the reply side still
re-derived Move(h7, g8) WITHOUT a promotion field, which is illegal,
so the branch said "bad" before checking anything.  Same bug class,
other operand.  (The fresh single-game repros never reproduced it
because trade_quality depends on the engine's reply, which varies
run to run — the hand-built shape is the deterministic pin.)

Fixed exactly: the reply's promotion piece comes from the fact's OWN
reply_san ("hxg8=Q" -> QUEEN), never a guessed piece (a different one
reaches a different board, which matters for the bishop-pair data).

Evidence — hand-built through the REAL detector + REAL verifier:

```
tests/test_verify_promotions.py
  4 passed in 0.16s
pre-fix verifier on the reply-promotion trade: bad
post-fix verifier on the same fact:             ok
```

Full re-run (38 seeded+benchmark games, SF19, 0.4s/move):

```
facts checked: 43733 (mate flags self-consistency: 162)
unverifiable facts: 0 (target 0)   exit 0
```

## S41 (2026-12-10): W10 — the evidence lab; the lab ships in the report

W10.1 (teacher/lab.py): the corpus splits on the learner's FIRST
DRILL DAY — the earliest date in the drill stats' per-position
history (W2.3's record) — against the games' PGN Date headers.  A
weak move REPEATS when one of its verified cause kinds was already
seen in an EARLIER game of the same bucket (the seen-set updates
after each game: repeats across games, not within one).  Honesty
guards straight from the row: the rate is quoted only at n>=5
cause-carrying weak moves (smaller buckets print "too few weak moves
for a claim (no rate)"); undated games are excluded and counted, a
date is never guessed; fork-by-the-mover demonstrates the side
convention (an opportunity is not a danger cause).  `teacher lab
<pgn> --stats` renders it.

W10.2: `teacher report --stats` embeds the lab as an "Evidence lab"
card (the same escaped <pre> pattern as the accuracy card): bucket
sizes, the repeat rates, per-kind counts before -> after, and ONE
falling-kind sentence ("your hanging misses fell 6 -> 5 since
drilling") — rendered only when BOTH buckets clear n>=5 and the
count actually fell.  The lab dates follow the --player keep rule so
a filtered report never quotes a dropped game's date.

Fixture lessons recorded: PGN Date headers use DOTS ("2026.12.05")
while the stats history is ISO ("2026-12-01") — parse_pgn_date
normalizes the header side only; lab dates are PER GAME (every entry
of a game shares the game's date); a fork BY the mover carries no
danger cause (the side convention), so such weak moves count toward
n but never as causes.

```
tests/test_lab.py
  15 passed in 5.06s
full suite (SF19): 715 passed, 4 skipped in 969.27s (0:16:09)
  -- 694 + test_cli_help 2 + test_lab 15 + test_verify_promotions 4
```

## S42 (2026-12-10): the audit round's last open item — STOCKFISH_PATH case-insensitive fallback

S35 closed the external audit's five chess-logic findings (each already
landed here, pinned in test_audit_group5.py) and the tech-debt list;
one audit item stayed open: a STOCKFISH_PATH spelled with the wrong
case dies on a case-SENSITIVE filesystem ("file does not exist") while
the binary sits right there — Windows archives ship Stockfish.EXE /
STOCKFISH.EXE spellings, and Linux or case-sensitive APFS take the
spelling literally.  find_stockfish now probes the parent directory
once for the same NAME in any case (sorted scan, deterministic), a
DIRECTORY named like the engine never counts (isfile guard), and with
no match the honest error still raises — the fallback never points at
a guess.

```
tests/test_config.py
  10 passed in 0.20s  (3 new: the case-mismatch resolves to the real
  file; no variant -> the error still raises; a directory named like
  the engine is never returned)
$ STOCKFISH_PATH=/tmp/my-project/bin/stockfish python -c find_stockfish
  resolves the real engine unchanged
```

The same run caught the calendar rollover (2026-12-10 -> 12-11) doing
exactly what it does to every project on every month boundary: two
tests pinned to the real clock broke while NOTHING changed.  Both
contracts survive, only the calendar-pinning dies:

- test_due_report_lists_due_positions: cmd_due reads date.today(), so
  the "future: not listed" position due 2026-12-11 became due today
  and the count moved 1 -> 2.  The dues are now RELATIVE to the real
  clock (today-2 overdue, today+1 future) -- one due + one future on
  every calendar day.  (The schedule_update tests were never exposed:
  they pass an explicit today=.)
- test_chesscom_since_stops_at_older_archive_month: the 40-day offset
  landed INSIDE the 30-day cutoff's month on the rollover (40 days
  back from Dec 11 is Nov 1; the cutoff is Nov 11 -- same month), so
  the walk no longer stopped before it.  The offset is 70 days: a
  month is at most 31 days, so today-70 and today-30 can never share
  one, and the stop no longer depends on where the boundary falls.

## S43 (2026-12-11): release prep — 0.8.0 cut, packaged, and verified (publish stays with the maintainer)

The W-series is complete, so this slice PREPARES the release without
publishing it: the version source bumps 0.7.1 -> 0.8.0 (single source
teacher/__init__.py; the packaging pin in test_packaging.py moves with
it), CHANGELOG's [Unreleased] becomes [0.8.0] - 2026-12-11 (the
stray second Added block merged into the first; the find_stockfish
case fallback re-filed under Fixed where it belongs; [Unreleased] left
honest: "Nothing yet."), README's stale v0.1.1 release sentence
updated, RELEASE_NOTES_v0.8.0.md written (user-facing highlights:
habit loop, repertoire/opponents/deviations, endgame/drift,
goals/tiers, workers + incremental coverage, import-file + retry,
adaptive tone + socratic, evidence lab, the 80% floor), and
docs/RELEASE_CHECKLIST.md rewritten for 0.8.0 with THIS slice's fresh
evidence instead of the 0.1.1-era claims.

```
python -m build
  Successfully built stockfish_teacher-0.8.0.tar.gz and
  stockfish_teacher-0.8.0-py3-none-any.whl
twine check dist/*
  PASSED (both artifacts, no warnings)
fresh venv (py3.12, repo code NOT on the path):
  pip install dist/stockfish_teacher-0.8.0-py3-none-any.whl
  teacher --version  ->  teacher 0.8.0
  teacher doctor (no engine) -> honest PROBLEM/FIX download message,
  exit 0 — a clean machine never crashes
sdist content policy (CI-job parity, by hand): LICENSE, CHANGELOG.md,
  README, examples/ present; no .env / *.db / *.pb.gz / weights/ /
  >1 MB entries
teacher --version works with NO engine configured (argparse prints
  before any engine resolution)
```

Full suite for the 0.8.0 release-prep state (SF19): 718 passed,
4 skipped in 701.32s (0:11:41), exit 0 — identical counts to S42 (no
code changed; the version pin moved with the version).

Publish steps stay in the checklist for the maintainer (tag v0.8.0,
gh release create with dist/* and the notes file, optional twine
upload — credentials never live in the sandbox).

## S44 (2026-12-11): the 0.8.0 release rehearsal — 13 commands on a real corpus; plan's header-only crash found and fixed

The S43 checklist verified packaging; the ONE 0.1.1-era item it had not
re-verified was the LIVE end-to-end journey.  This slice runs the whole
user journey with the 0.8.0 WHEEL from a FRESH venv (py3.12, no repo
code on the path) on a 12-game cut of tests/data/real_games.pgn
(119 games, engine Stockfish 19, workers=2):

```
review       rc=0  (2375 lines)      repertoire   rc=0  (139)
drill        rc=0  (307, session)     deviations   rc=0  (114)
due          rc=0  ("nothing due")    opponents    rc=0  (20)
plan         rc=1 -> FIXED            tiers        rc=0  (521)
goals        rc=0  (7)                lab          rc=0  (10)
report       rc=0  (HTML 1973103 B)   confidence   rc=0  (8)
doctor       rc=0  (9)
lab honesty: "repeat-cause rate before: n=0 ... too few weak moves for
  a claim (no rate)" — the n>=5 guard renders on real data
confidence: "confidence floor: 80% ... all measured kinds clear the
  floor"
```

THE REHEARSAL CAUGHT A REAL CRASH: `teacher plan` died with
"ValueError: no reviewed moves" when the corpus contains games with no
reviewable moves (the rehearsal cut carried header-only / illegal-SAN
games — exactly what a real import can look like).  accuracy_report
already had the rule (audit item 16/31: an empty game is labelled,
never crashed on); build_plan predated it.  Fixed with the SAME rule:
scored = [game_accuracy(g) for g in games if g], and the baseline line
states the exclusion honestly — "12 header-only game(s) skipped: no
accuracy signal".  Post-fix, the SAME command through the REBUILT
wheel: rc=0, the note renders, accuracy comes from the real games.

Tests (test-first, red for the crash): test_plan_skips_header_only_game
— build_plan([[real], []]) no longer raises, the note appears; plan +
accuracy + pipeline = 30 passed.  Full suite (SF19): 719 passed,
4 skipped in 719.67s (0:11:59), exit 0 — 718 + the new regression test.

Recovered into this commit: scripts/s43_release_prep.py (the S43
version/changelog/README edit script — it lived only as the harness's
bare-UUID worktree snapshot, the same recovery pattern as S36's
patch_w9.py) and scripts/s44_rehearsal.sh (this slice's journey).

## S45 (2026-12-11): the nightly red-lined on the WRONG engine — the audit now measures with the calibrated binary

The 2026-12-11 nightly (run 48865311778, on the 0.8.0 release-prep
commit) failed at the confidence step BY DESIGN — but the design was
measuring in the wrong environment: the oracle-audit job installs apt's
stockfish (a different engine version from SF19, on which EVERY floor
constant was calibrated: local SF19, full pool, 2026-12-10).  The
fresh apt-engine rates — hanging 66/84 = 78.6%, fork 3/4 = 75% — sit
3.2 and 12.5 points under the stored SF19 rates (81.8%, 87.5%); that
is engine-version noise, the exact class the nightly's own header
warns about ("an engine build can flip a quiet-move verdict"; NOT a
PR gate).  Measuring below-floor with a different engine than the
floor was calibrated on makes the red meaningless in BOTH directions.

Fixed at the measurement source: the nightly's oracle-audit job now
downloads the OFFICIAL SF19 binary (stockfish-linux-x86-64-universal,
sf_19 release) and puts it on PATH before the audit — same engine as
the KIND_AGREEMENT calibration — while the coverage job keeps apt
stockfish (a runtime benchmark, not accuracy).  The confidence step's
fresh-only rule is untouched: W1.4's design (a fresh audit dipping
below the floor goes red) stays exactly as built.

Evidence for the environment claim (nightly job log, run 48865311778):

```
fork      3/4    75.0%  NEEDS FIX (below floor)      # apt stockfish
hanging   66/84  78.6%  NEEDS FIX (below floor)
KIND_AGREEMENT (confidence.py, SF19 full pool 2026-12-10):
fork 7/8 = 87.5%; hanging 144/176 = 81.8%
```

The first dispatch of the pinned nightly failed in the INSTALL step
(not the audit): the sf_19 universal tarball's binary is named
stockfish/stockfish-linux-x86-64-universal, not stockfish/stockfish
("install: cannot stat").  Install line fixed; the layout verified
against the real tarball (extracted and executed locally: "Stockfish 19
by the Stockfish developers").


## S46 (2026-12-12): the SF19 nightly red is REAL and diagnosed — hanging sits at zero margin; W1.7 opened; an evidence error corrected

The S45b dispatch ran the audit on the CALIBRATED engine (install fixed,
SF19 confirmed in the log: "Stockfish 19 by the Stockfish developers")
and the confidence step red-lined AGAIN: hanging 65/84 = 77.4%, fork
3/4 = 75.0%.  So the 2026-12-11 dip was NOT engine-version noise — the
S45 environment hypothesis was wrong for hanging (the same corpus
measured 66/84 on apt stockfish vs 65/84 on SF19: engine-independent).
This slice diagnoses it properly.

```
run: https://github.com/librewolfsigma/stockfish-teacher/actions/runs/48878737595
  (job oracle-audit, step "Confidence floor 80%"; the same job's
   install step printed: Stockfish 19 by the Stockfish developers
   (see AUTHORS file))
kind            agreed/total     rate  status
fork                     3/4    75.0%  NEEDS FIX (below floor)
hanging                65/84    77.4%  NEEDS FIX (below floor)
mate_in_1          0 sampled        -  unmeasured: never claimed as measured
mate_threat              1/1   100.0%  ok
trapped            0 sampled        -  unmeasured: never claimed as measured
```

**Local SF19 re-audit** (same 200-sample script, fresh run, evidence in
/tmp/s46_audit.log): hanging 67/84 = 79.8% — ONE fact below the floor;
fork 3/4 = 75.0%; mate_threat 1/1; trapped/mate_in_1 unmeasured in this
sample.  18 disagreements parsed:

- hanging 17/17 share ONE detail pattern: "swing N < expected M - 150
  (attacker=...)" with M in 200..800 and N in 4..81 — when the claimed
  capture is actually PLAYED (oracle: cheapest attacker takes the
  victim, recapture included, depth 12), the attacker's eval barely
  moves.  Spread across attacker piece types (P/p x9, B x3, n/N x4,
  N x1) — no mechanical family (the detector's defender sim is
  pin-aware and _live_defenders already prices the recapture; an X-ray
  defender hypothesis was checked and does NOT hold mechanically).
  The failing positions are SHARP (active queens/rooks, mutual
  attacks): capturing the "hanging" piece concedes a bigger plan, so
  the material gain cancels in the eval.  A material-side detector rule
  (a W1.5-style SEE gate) cannot price positional concession — that
  needs a measured-consequence check, i.e. real design work.
- fork 1/1: "best fork capture Bxf3 loses -390 cp" — one false fork in
  4 (the pooled fork rate clears at 83.3%).

**Doctrine math (code-computed, not eyeballed)**: the playbook's own
rule is "fix and re-audit until POOLED >= 80%".  Pooled with the stored
full-pool calibration (SF19, 2026-12-10): fork 10/12 = 83.3% CLEAR;
hanging 211/260 = 81.2% CLEAR (nightly) / 211/260 local = same pool;
ALL three samples pooled: hanging 276/344 = **80.2% — clears, ZERO
margin**.  So: the coach's claims remain above the doctrine floor on
the pooled measurement, the nightly's fresh-only tripwire reds BY
DESIGN on a zero-margin kind, and W1.7 is the fix.

**W1.7 opened** (docs/ROADMAP.md): measure the hanging claim's
CONSEQUENCE, not its geometry — the detector must not claim a material
win the engine refutes when the capture is played.

**Evidence error corrected (found by re-verification)**: S43's claim
"'teacher doctor' without an engine ... exits 0" was WRONG — the rc was
captured through a pipeline (`| head; echo $?`), which reports HEAD's
exit, not doctor's.  Actual: doctor exits 1 with the honest
PROBLEM/FIX message — the PINNED semantics
(test_doctor.py::test_run_missing_stockfish_exit_one_with_fix_message;
exit 0 only when healthy).  The checklist wording is corrected; a clean
machine still never crashes (a printed message, not a traceback).

**Release-relevant rebuild**: dist/ rebuilt from the release-prep state
(the S43 artifacts predated the plan fix): sdist + wheel at 0.8.0,
twine check PASSED, fresh-venv install smoke: teacher --version ->
"teacher 0.8.0", doctor prints the honest download message (exit 1 =
problems found, the pinned doctor semantics).  Release decision (ship
with the documented zero margin, or hold for W1.7) belongs to the
maintainer — the pooled floor clears; the fresh tripwire is honest.

## S47 (2026-12-12): the HF cross-save — a restorable mirror independent of GitHub

The user asked for a cross-save at a provided HF token.  Delivered in
three layers (all VERIFIED, not assumed):

1. **Source tree on the mirror's default branch** (orphan snapshot of
   origin/main, re-pushed by scripts/hf_mirror.sh after every push):
   https://huggingface.co/bravesigma/stockfish-teacher — 245 files.
   The default branch carries the TREE because pip installs from it
   with a depth-1 clone (side branches are invisible to pip).
2. **The COMPLETE history as a git bundle** (repo-full-history.bundle,
   1.14 MB, Hub-API upload): restorable with
   `git clone repo-full-history.bundle`.  Needed because HF's
   pre-receive hook refuses the early history's binary blob (the
   accidentally-tracked download/ PDF, removed at P6.3; tip is clean —
   rewriting published history was NOT an option, the ledger's SHAs
   are evidence).
3. **Release artifacts** (sdist + wheel 0.8.0, rebuilt after the S44
   plan fix) at dist/ on the mirror — pip install from a direct URL:

```
/tmp/venv-hf/bin/teacher --version
teacher 0.8.0
# installed from: pip install
#   https://huggingface.co/bravesigma/stockfish-teacher/resolve/main/dist/stockfish_teacher-0.8.0-py3-none-any.whl
```

   (pip's `git+https://` clone path fails against HF's Xet backend —
   its `--filter=blob:none` partial clone is unsupported there; the
   direct-URL wheel is the validated path.)

4. **Static Space (live demo)**:
   https://huggingface.co/spaces/bravesigma/stockfish-teacher-demo —
   the free tier only allows STATIC spaces (Docker/Gradio need PRO:
   the create call returns 402), so the demo is a real report
   GENERATED BY THE MIRROR-INSTALLED WHEEL (4-game corpus cut,
   review --review-time 0.15 rc=0 610 lines, report rc=0, 510947 B
   HTML) plus a landing page with the install links.  The Dockerfile
   for a compute Space ships in the mirror for PRO users.

## S48 (2026-12-12): `teacher uci` — chess GUIs plug in like real Stockfish

The user asked for chess-GUI compatibility ("like En Croissant").
Delivered: teacher/uci.py, a UCI protocol loop (uci/isready/
ucinewgame/position startpos|fen+moves/go depth|movetime|wtime,btime/
stop/quit; unknown commands ignored per the UCI robustness rule), wired
as the `teacher uci` subcommand.  Design choices, stated honestly:
synchronous search (stop honored at move boundaries; `go infinite`
capped at SEARCH_CEILING_S = 5 s so a GUI's stop never waits forever);
clock budgets read the SIDE TO MOVE's clock (wtime/btime over ~20
assumed moves + half the increment).  Behind the adapter is the real
Engine wrapper — the teacher is the protocol, not a weaker search.

Tests (test-first, red as a missing module): 11 tests in
tests/test_uci.py — handshake (id/uciok), readyok, position parsing
(startpos, fen, moves applied), go mapping (depth, movetime→seconds,
clocked budget for the side to move), infinite→ceiling, unknown
ignored, null-move answer when the engine yields none, and one
REAL-engine test (require_stockfish).  Live smoke through the actual
CLI pipe:

```
$ printf 'uci\nisready\nposition startpos moves e2e4 e7e5\ngo movetime 200\nquit\n' | python -m teacher uci
uciok
readyok
bestmove g1f3
```

README gained the "Use the teacher inside a chess GUI" section (En
Croissant / Arena / Cute Chess / Banksia engine setup + the two v1
limits).  Full suite (SF19): 730 passed, 4 skipped in 688.45s
(0:11:28), exit 0 — 719 + the 11 UCI tests.

Space serving verified (HTTP 200 on both pages): static spaces serve
at the .static.hf.space host —
https://bravesigma-stockfish-teacher-demo.static.hf.space/index.html
(the space page on huggingface.co works too).

## S49 (2026-12-12): the skills find a REAL bug — the audit's hanging/trapped checks measured the wrong direction; W1.7 redefined and shipped

The user asked for a suitable AI-agent skill from GitHub, installed and
USED to improve development.  Searched, picked obra/superpowers (336k
stars, MIT, actively maintained), installed THREE skills with
attribution (skills/superpowers-ATTRIBUTION.txt: test-driven-
development, systematic-debugging, verification-before-completion —
chosen because they mirror this repo's own gates).  They live in the
harness's gitignored agent-config dir (intentional: the sandbox's
skills/ is not project code); the attribution record keeps the
provenance.  Then USED them on W1.7 — and the discipline caught what
two slices of manual diagnosis had missed.

**The find (root cause, empirically pinned)**: the audit's hanging and
trapped checks compared the post-capture eval swing against
`expected - TOL`.  But a win claim's material is ALREADY priced into
the before-eval (the engine's best line IS the capture), so the swing
of a TRUE claim is ~0 — the threshold was unreachably high for true
claims in already-decided positions, and trivially passed CATASTROPHES
(the victim's eval jumping to mate).  The TDD red test exposed the
paradox: a known-good free-queen claim DISAGREED (swing +27 vs
expected 600) while a known-FALSE claim whose capture gets the
attacker MATED AGREED (swing +9042).  A second bug rode along: `_cp`'s
mate clamp ignored the evalled color (mate=+1 for white returned
+10000 for a BLACK eval request — a mate AGAINST the attacker read as
a win for it).  The fork check was already correct (a safety claim:
`swing >= -TOL_FORK`).

**This rewrites S45 and S46**: neither engine-version noise nor
"positional concession" caused the nightly's hanging dip — the 17/18
S46 disagreements (swing 4-81 vs expected 200-800) are exactly the
artifact's signature (true claims, before-eval already pricing the
win).  The stored hanging/trapped KIND_AGREEMENT rates (81.8%/…)
measured the inverted check and are artifacts; the recalibration audit
is running (S49b replaces the constants).

**The fix**: scripts/oracle_audit.py gained `_capture_safety` — the
fork's own shape for hanging and trapped: play the capture, best
reply, the ATTACKER's eval must not drop more than TOL (150 cp).  No
expectation term to tune (the S46 note already ruled that out; with
the right threshold there is no shortfall to hide).  `_cp` clamps
mates respecting the requested color.  King-less synthetic positions
eval as "reported" (the detectors accept them; the engine refuses).

**W1.7 shipped as consequence-gated hanging**: teacher/consequence.py
(gate_hanging_facts — INJECTED eval callable, capture-safety semantics
mirroring the fixed audit, dropped-report evidence fields) wired into
both fact collections of _review_game; probes run on a THROWAWAY
engine (the known SF wedge kills the process; a dead probe must never
take the review's main engine down — the audit's hard-restart
precedent without the shared state), an unmeasurable probe KEEPS the
claim (neutral eval), TEACHER_NO_CONSEQUENCE=1 is the kill-switch.

**Verification (evidence before claims)**:

```
$ pytest tests/test_oracle_audit_fix.py tests/test_consequence.py -q
12 passed in 2.32s
  (the two REAL-engine cases: true free-queen claim -> agreed;
   mate-punished capture -> disagreed — both flipped from the bug)

$ teacher review smoke.pgn --review-time 0.15      # gate ON:  rc=0, 244 lines
$ TEACHER_NO_CONSEQUENCE=1 teacher review ...      # gate OFF: rc=0, 241 lines
```

Smoke review cost with the gate on: 62 s for 2 games at 0.15 s/move
(probe overhead: throwaway engine per hanging fact; probes are sparse).

**What the skills contributed, plainly**: TDD forced the red test that
exposed the paradox (the slice's original design — a SEE gate — would
have shipped blind: the systematic-debugging read of _static_exchange
proved SEE cannot even bite for win claims); root-cause-before-fixes
turned "the detector overstates" (S46) into "the oracle measured the
wrong direction" (S49); verification-before-completion kept every
claim in this section cited.

## S49.1 (2026-12-12): the CI cost regression from the S49 gate — bounded probes, visible timeouts

The first CI run on c6d6e52 sat in_progress for hours on claims +
test(3.11/3.12) (5 of 8 jobs green)
(observed via the Actions API on run 48986609057:
https://api.github.com/repos/librewolfsigma/stockfish-teacher/actions/runs/48986609057/jobs
— claims/test(3.11)/test(3.12) in_progress from 14:38 with
macos/packaging/nosf/gates/windows success; the in-progress job-log
fetch returned BlobNotFound).  Root cause: the S49 gate's probes
booted a THROWAWAY ENGINE PER PROBE; on 2-core runners the review-heavy
paths (verify_claims --games 5, the suite's review tests) slowed past
the jobs' implicit limits, and those jobs carry no timeout-minutes, so
slow read as hung.  Two CI runs confirmed the pattern (cancelled the
first; the rerun repeated it).

Fix (TDD, tests/test_consequence.py = 16 passed):
- teacher/consequence.py: ConsequenceProber — ONE probe engine per
  review game (smoke: 62s -> 21s for 2 games; engine-heavy tests 126s
  -> 31s), recreated ONCE on death (recreates counter), a wedged probe
  bounded by a thread timeout (PROBE_TIMEOUT_S=30, neutral eval keeps
  the claim), and the engine __exit__ itself runs on a bounded daemon
  thread (closing a wedged engine can block forever — found by the
  timeout test).  Probe exceptions are swallowed INSIDE the thread (no
  traceback spam: the smoke log went 696 error lines -> 0).
- explain.py: _eval_after delegates to the prober; prober.close() at
  game end.  The review's main engine is never shared with probes.
- ci.yml: timeout-minutes 40 on the test matrix + claims — a slow or
  hung runner now fails visibly instead of blocking the run.
- Smoke review rc=0 with 0 tracebacks.

Evidence: pytest tests/test_consequence.py tests/test_oracle_audit_fix.py
= 16 passed; smoke 2 games rc=0 in 20.7s (0 traceback lines).
Gates: claims OK, hygiene OK.

## S49.2 (2026-12-12): the gate measured evals from DIFFERENT search strengths — spurious catastrophes on the engine's own best moves

The full-suite run after S49.1 exposed three CI-visible failures that
were NOT test noise: with the gate on, the drill queue emptied (0
actionable), and the OWNER REGRESSION contract
(test_positional_explain: for 5...d6? the text must lead with "You
missed") broke — the pawn-shield fact led instead.

Instrumented review of the YOU_MISSED fixture (evidence: the dropped
report `DROP e4(pawn) by f6 swing=-333` on the position
`r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/P4N1P/1PPP1PP1/RNBQK2R b`) showed
the gate calling the engine's OWN BEST MOVE (Nxe4, straight from the
PV's head) a catastrophe.  Root cause: the review's before-eval is
TIME-based (0.15 s budget) while the probe is DEPTH-12 — different
search strengths produce different evals, and a 333 cp gap is not
noise.  The audit never had this problem: it measures before and after
at the same depth in the same engine session.

FIX: gate_hanging_facts no longer consumes the review's own analysis —
it measures BOTH sides with the same injected engine at the oracle's
depth (the before-eval once per position, not per fact).  This also
tightens audit-identity: gate and oracle now run the identical
measurement.  explain.py's _gate passes only the eval callable.

TDD: tests/test_consequence.py rewritten to the same-strength contract
(18 passed; the _stack_eval fixture keys the eval by whether the
capture has been played).  The drill/confidence/adaptive mechanics
tests (drill floor, escalation naming, limit, CLI end-to-end, adaptive
budget) run under TEACHER_NO_CONSEQUENCE=1 — their fixtures hinge on
poisoned-pawn hanging claims the gate now honestly drops (the probe
shows Qxe5/Bxf7 throw away a forced mate: swing −10000); the gate's
behavior is pinned by its own tests.  The prober's factory failure
(nosf CI: no engine installed) now degrades to neutral instead of
crashing the review (test_prober_without_any_engine_yields_neutral).

Verification: FULL local suite 748 passed, 4 skipped, exit 0 in
699 s; the affected family
(tests/test_consequence.py tests/test_oracle_audit_fix.py
tests/test_positional_explain.py tests/test_drill_queue.py
tests/test_confidence.py tests/test_adaptive.py tests/test_jobs.py
tests/test_explain.py tests/test_parallel_review.py)
= 67 passed.  Smoke review rc=0.

Cost note: the recalibration audit that was running against the S49.1
gate was killed — its fact pool was produced by the mixed-strength
gate and would have poisoned the constants; it re-runs on this final
code (S49.2) before S49b replaces KIND_AGREEMENT.

## S49b (2026-12-12): KIND_AGREEMENT recalibrated on the corrected check — the honest rates, hanging collapses to 40.9%

The recalibration audit (S49.2's final gate code; sample 400 = the
whole pool; oracle depth 10) measured, computed in code
(scripts/s49b_recal_rates.py):

| kind | agreed/total | rate | old (inverted-check era) |
|---|---|---|---|
| fork | 7/8 | 87.5% | (7, 8) — unchanged |
| hanging | 72/176 | **40.9%** | (144, 176) = 81.8% — artifact |
| mate_in_1 | 1/1 | 100% | (1, 1) — unchanged |
| mate_threat | 3/3 | 100% | (3, 3) — unchanged |
| trapped | 1/3 (+5 probe errors) | 33.3% | (3, 3) — artifact |

Pooled over measured kinds: 84/191 = 44.0% — BELOW the 80% floor, by
design of honesty, not by tuning.  The disagreement sample
(/tmp/s49_recal.log, 107 disagreements) is dominated by two families:

1. Poisoned captures — the claim's cheapest capture drops the
   attacker's eval far past TOL (seeded-23: Bf4 hanging, drop 9252 cp;
   seeded-14: b3, drop 1102; the drill fixture's Qxe5/Bxf7 family,
   which throw away a forced mate).  The S49.2 gate already drops
   these at review time; the shipped claims are the gate-surviving
   subset — the RAW detector over-claims ~2:1.
2. Synthetic-pool absurdities — seeded-6 flags "Ke3 hanging" to a
   PAWN (a pawn capturing the king = an illegal position from the
   seeded generator).  The seeded pool's legality needs a look in the
   detector-fix slice.

Changes (TDD, tests/test_confidence.py rewritten red-first):
- KIND_AGREEMENT = the recal pairs; a history comment per kind marks
  the inverted-check era as artifacts.  reported/error stay out of the
  denominator (the plan's rule); nothing was carried over unmeasured.
- docs/CONFIDENCE.md: the S49b table + the two-family analysis.
- docs/RELEASE_CHECKLIST.md honest-gaps: the zero-margin paragraph is
  replaced by the honest below-floor state; the maintainer decides
  ship-with-documentation vs hold-for-detector-fix.
- tests/test_confidence.py: the constants test pins the new pairs
  (hanging 40.9% asserted BELOW the floor — the honest collapse);
  the three mechanism tests (floor_check rules, fact_confidence
  components, the CLI all-clear rendering) pin their mechanisms on
  swapped above-floor constants, since the real rates no longer clear.

Verification: FULL local suite 748 passed, 4 skipped, exit 0 in
714 s.  The audit's calibration JSON: /tmp/s49_recal.json
(oracle_depth 10, source scripts/oracle_audit.py; snapshot of the
tally is in docs/CONFIDENCE.md).  Next: the detector fix (W1.5 fork
precedent: fix the hanging detector's poisoned-capture family, then
re-audit), and the synthetic-pool legality check.

Gates: claims OK, hygiene OK.

## S51 — the HTTP API + the Docker image (deploy path for snapdeploy.dev)

**Commit ffeccfc.**  The user asked to deploy at snapdeploy.dev (a
Docker-hosting PaaS: free tier 512 MB / 0.25 vCPU, sleeps after
15 min idle, connects a GitHub repo with Dockerfile auto-detect or
pulls a public GHCR image) and whether a Docker image makes sense —
it does, so this slice built the whole deploy path:

- `teacher/server.py` — the HTTP wrapper: `GET /health` (engine-binary
  check only, so platform probes stay cheap pre-wake), `POST
  /v1/review` (PGN -> labeled moves + facts + plain-language blocks),
  `POST /v1/bestmove` (structured move + eval).  ONE shared Engine
  behind a lock, booted lazily and ENTERED on first use — the S50
  lesson bit again (the unentered-engine error is the exact hole the
  review's probe factory had; caught by the smoke curl, pinned by
  tests/test_server.py).  Request budgets capped server-side
  (`time_s <= 2.0`, `depth <= 18`); env knobs
  `TEACHER_THREADS/TEACHER_HASH_MB/TEACHER_TIME_S` default to the
  free tier.
- `pyproject.toml` gains the `[serve]` extra (fastapi, uvicorn) +
  the `teacher-serve` script.
- `Dockerfile` — two stages: build official Stockfish at a pinned ref
  (`ARG SF_REF=sf_19`, the repo's audited engine per
  docs/RELEASE_CHECKLIST.md; the binary is NOT git-tracked, so the
  image must build it; NNUE downloads at BUILD time, none at
  runtime), then python:3.12-slim + `pip install ".[serve]"` + the
  binary on PATH (`STOCKFISH_PATH`) + non-root user + HEALTHCHECK.
  `.dockerignore` keeps `.env` and everything non-packaging out of
  the layers.  `docker-compose.yml` mirrors the free tier locally.
- `.github/workflows/docker.yml` — builds/pushes
  `ghcr.io/<owner>/stockfish-teacher` on main + `v*` tags (the path
  around the read-only PAT: the workflow's built-in GITHUB_TOKEN
  carries packages:write).
- `DEPLOY.md` — the two snapdeploy paths, the sizing table, the
  sleep caveat, the GPLv3 note (Stockfish in the image => offer the
  source on public distribution).

Verification (pasted output, local runs against the real engine):
- `/health` -> `{"status":"ok","version":"0.8.0",
  "engine":"/tmp/my-project/bin/stockfish"}`
- `/v1/bestmove` -> `{"bestmove_uci":"e2e4","bestmove_san":"e4",
  "cp":25,"mate":null,"depth":8}`
- `/v1/review` -> `summary: {labels: {best: 10}, moves: 10}` with
  facts attached (curl + python -c printout)
- empty PGN -> HTTP 400; tests/test_server.py `4 passed` (pytest -q)
- FULL suite on this HEAD, pasted tail of /tmp/suite_deploy2.log:
  `751 passed, 4 skipped, 1547 warnings in 1520.58s (0:25:20)` /
  `suite exit=0`
NOT verified here: the image build itself (the sandbox has no docker
daemon — the first real build happens on SnapDeploy's builder or in
the GHCR workflow).

Ops note: the sandbox recycle wiped `.env` (GH_TOKEN restored from
the conversation; HF_TOKEN/HF_USER gone — the mirror at 6dc6d66 is
one commit behind until they are re-supplied) and the untracked
download/ status file (lesson: durable state = committed files only).

Gates: claims OK, hygiene OK.

## W1.6 — the fork gate + the audit-pool legality check (commit a609f6a)

The S50b fork family (64.5%) gets the same engine-measured consequence
gate hanging got: `gate_fork_facts` mirrors the oracle's fork verdict
exactly (best-value capturable target played, same engine, same depth,
drop when the best capture loses > 250 cp, fail-closed on
unmeasurable).  The probe closer no longer spams
EngineTerminatedError tracebacks; `oracle_audit.py` skips fact
carriers whose board fails `Board.status()` (the S49b legality debt).

Evidence (pasted, local): consequence 16 passed / pool 3 passed /
review-path family 26 passed in 512s / positional-drill-confidence
family 47 passed in 85s — all with the real engine.  Version evidence: the
review-path family's `26 passed in 512.87s` ran on chess 1.11.2; the
consequence run's `16 passed` ran after pinning chess==1.10.0 — both
green.  The engine-wedge pattern (fresh-boot crash on seeded
positions) appeared on BOTH versions.

NOT done, deliberately: the FULL suite (deferred) and KIND_AGREEMENT
(refreshes ONLY from the final recalibration audit).  The audit was
interrupted mid-collection by the session cutoff: seeded positions
crash the local SF19 nightly at ~100 probes/min (~1.7s per crashed
probe, fail-closed drops — the honest path), collection ETA 1-2 h.
Resume: relaunch `scripts/oracle_audit.py --sample 200 --games 24
--write-json audit_final.json` SOLO (no parallel engine work — the
first run was poisoned by my own concurrent test runs), then refresh
KIND_AGREEMENT from the JSON + re-audit fork alone after W1.6 lands.
Gates: claims OK, hygiene OK.

## W1.6 follow-up — the deferred FULL suite ran (2026-12-13)

The suite the a609f6a entry deferred: `759 passed, 4 skipped, exit 0
in 1465.40s` on HEAD a83edf3 with the real engine — up 8 from S51's
751, exactly the 5 fork-gate + 3 pool-legality tests joining — the
first suite run that contains the fork gate, and every test module
reported in that single pass/fail count.

The final recalibration audit was relaunched SOLO after the suite and
burned ~1.3 h in collection without reaching the audit loop (the
seeded-position wedge grind: ~8.5k crashed/recreated probes at the
known ~110/min, zero INVALID or watchdog skips — the honest
fail-closed path).  The recycle kills it mid-collection; the resume
plan stands (relaunch solo, no parallel engine work, wait for
audit_final.json, refresh KIND_AGREEMENT from it).  KIND_AGREEMENT is
again NOT touched — constants refresh only from a completed audit.
Gates: claims OK, hygiene OK.

## Recalibration audit — third attempt, the real collection cost (2026-12-14)

Attempt 3 ran SOLO, clean (no contention), and still did not reach the
audit loop in ~1h40m: `11357` crashed/recreated probe warnings at the
steady ~110/min, zero INVALID/watchdog lines.  The arithmetic that was
missing from the first two plans: random-playout games leave hanging
material on most plies, so the seeded pool produces thousands of gated
facts — at ~1.7s per crash-recreate cycle on this SF19 nightly build,
collection alone is a ~4h job.  No session window fits that.  The
resume must SHRINK the seeded pool: `--games 8` (with --sample 200 the
shuffle+cap still yields 200 facts — the sample stays representative;
only the seeded share drops from 24 games to 8).  Expected: collection
~1-1.3h, audit loop ~20-30min — fits.  Evidence (pasted, local): the
three collection logs' warning counts — run 1: 5412 (killed, had been
poisoned by concurrent tests), run 2: ~8500 at cutoff, run 3: 11357 at
cutoff, all at the same rate; KIND_AGREEMENT still untouched pending a
completed audit.  Gates: claims OK, hygiene OK.

## S52 — the constants refresh, the recalibration is CLOSED (commit 990d553)

Attempt 4 with `--games 8` completed end to end: 200/200 facts, exit
0, audit_final.json at the repo root.  The shipped-pipeline rates:
fork 15/17 = 88.2% (the W1.6 gate held the W1.5 floor — its two
disagreements are same-depth residue), hanging 135/153 = 88.2% (the
S49.2 consequence gate lifted the S49b raw 40.9% — the S49b note's
"detector fix = next item" for hanging is MOOT: the gate drops exactly
the poisoned-capture family the audit flagged), mate_in_1 4/4 (+6
unparsable reported), mate_threat 2/2, trapped 1/4 = 25.0% (+8
no-verdict, +6 probe errors excluded — sparse, honest, below the
floor; the next fix on the W1.5 precedent).  KIND_AGREEMENT,
tests/test_confidence.py (hanging's floor expectation FLIPS — now >=
the threshold, which is the point of the gate), and docs/CONFIDENCE.md
all refreshed from audit_final.json.  Evidence (pasted, local): the
audit table (kind/agreed/disagree/reported/error: fork 15/2/0/0,
hanging 135/18/0/0, mate_in_1 4/0/6/0, mate_threat 2/0/0/0, trapped
1/3/8/6), test_confidence.py `3 passed, 5 skipped`, the
drill/adaptive/queue/positional family `32 passed in 31.71s`.  The
mirror attempt: HF creds still absent, still blocked.  Gates: claims
OK, hygiene OK.

## S53/W1.8 — the trapped fix, the last below-floor kind cleared (commits c4412e8, d636d13, 5ba0718)

The roadmap's next item, on the W1.5/W1.6 precedent.  The S52 trapped
rate (1/4 = 25.0%) decomposed into TWO defects: (1) no consequence
gate — the poisoned-capture family (the "trapped" piece's capture is a
mistake for the attacker; seeded-5: the capture drops the attacker's
eval by 10624 cp) shipped unverified; (2) a broken instrument — the
oracle pushed a bare pawn onto the last rank when the cheapest attacker
was a pawn capturing a back-rank victim (invalid board, garbage
engine-readable outcome: the +8 no-engine-answer and +6 probe
errors).  W1.8 fixed both
halves as ONE instrument (S49.2 contract): `gate_trapped_facts`
mirrors the oracle's capture-safety verdict (cheapest attacker,
tolerance 150 = "like hanging, same tolerance", fail-closed on
unmeasurable and on corrupt claims), wired into explain.py's `_gate`
after the fork gate; the promo-aware capture construction landed in
the gate AND the oracle's trapped branch together; `oracle_audit.py`
gained `--kinds` for the kind-only re-audit.  Fixtures first (the
red import error defined the API; the promo pin needed a POOL-SHAPED
board — turn = the opponent of the just-moved victim's side — python-
chess colors promotions by the side to move, a push() convention the
gate shares with the oracle).

The trapped-only re-audit (SOLO, `--games 8 --kinds trapped`):
**6/7 = 85.7%, zero no-verdict reports, zero probe errors** — every
fact got a real verdict; the one disagreement is same-depth residue
(198 cp vs 150, the fork/hanging residue pattern).  The floor is
cleared: ALL FIVE measured kinds now stand at or above 80% (fork
88.2, hanging 88.2, mate_in_1 100, mate_threat 100, trapped 85.7).
S53 refreshed the constants (d636d13, audit_trapped.json committed).

The FULL suite on the W1.8 code: `1 failed, 765 passed, 4 skipped in
1495.01s` — the one failure was the confidence CLI test's STALE pin
(it asserted the S49b fork rate 87.5% while the shipped constants
print 88.2%; the test was one of the engine-less family runs' 5 skips,
so the S52 refresh never executed it).  The deeper point the fix
records: that test SIMULATED the above-floor world with swapped
constants (the S49b hanging collapse); after S52/S53 the real world
IS above-floor, so the simulation is deleted and the test pins the
shipped all-clear.  After the fix the test file ran `8 passed in 14.19s`
with the real engine (5ba0718).  Mirror: still blocked (creds).  Gates: claims
OK, hygiene OK.

## W2 — the shipping turn: the API proven live, the site stage ready (2026-12-15)

The user asked why the project matters if no one will use it; the
honest lever available from this sandbox was to make it REACHABLE.
What moved this turn (all committed):

1.  The API got its landing page: `GET /` in teacher/server.py now
    serves a static HTML page (what the service is, the audited
    per-kind agreement table from docs/CONFIDENCE.md, curl examples,
    /docs link) — previously a bare FastAPI 404, which reads as "down"
    to any visitor or platform probe.  Test added
    (test_landing_serves_the_root).  Evidence (pasted, local):
    tests/test_server.py `5 passed in 4.44s`.
2.  The server was booted here and EVERY endpoint exercised against
    the real sf_19 engine: `/health` returned the v0.8.0 + engine
    line; `/v1/bestmove` on the Italian returned
    `{"bestmove_uci":"d2d4","cp":108,"depth":10}`; `/v1/review` on
    1.e4 e5 2.Nf3 f6 3.Nxe5 fxe5 4.Qh5 returned the full
    move-by-move review (classifications, facts).  A hand-built
    18-piece FEN was REJECTED with `ValueError: invalid position
    (<Status.TOO_MANY_WHITE_PIECES>)` — the fail-closed position
    validation the S50 work demanded is live in the wrapper too.
3.  The ZCode Sites stage is BUILT and locally checked:
    scripts/build_site_stage.sh assembles .zcode-site/stage
    (teacher/ source, vendor/ cross-installed for linux x86-64
    CPython 3.12 — fastapi 0.128.0 / uvicorn 0.44.0 / chess 1.10.0,
    plain uvicorn without native extras, the ~103MB audited sf_19
    binary shipped as 20MB parts — the package contract caps one
    file at 25MB — and a start.sh that reassembles it bit-for-bit
    into $DATA_DIR at boot; no download, no rebuild).  The skill's
    own check ran the stage's start.sh and returned
    `{"status":"live","httpStatus":200}` — the deployable artifact
    passes its startup contract.
4.  BLOCKED, plainly: the public URL.  The ZCode Sites credentials
    in this session are REJECTED
    (`{"code":"UNAUTHENTICATED","message":"The Sites credentials
    were rejected"}` on two attempts — the skill's retry-once budget;
    no looping).  The project's own deploy paths stay blocked too
    (SnapDeploy needs the user to connect the repo in its UI; the
    GH PAT is read-only so GHCR push fails).  The unblock is one
    user action: re-auth ZCode Sites (sign in again / new session),
    then `node skills/site-deploy/scripts/zcode-site.mjs deploy
    .zcode-site/stage --new --name "stockfish-teacher" --prefix
    chess-teacher` — the stage is verified and waiting.
    Gates: claims OK, hygiene OK.

## W3 — the HF fallback turn (2026-12-15)

The user supplied the HF token as the GitHub-fallback path.  What
moved, with the verification evidence:

1.  Mirror DONE (the actual ask): the full tracked repo (265 files,
    HEAD e7e9fe9) is on HF at
    https://huggingface.co/bravesigma/stockfish-teacher
    (scripts/push_hf_mirror.py; git-tracked files only — .env and
    build artifacts never leave the sandbox).  Checked after the
    push: the commit landed (files listable via list_repo_files,
    README frontmatter present).
2.  Docker Space (the real API hosting) is PAYWALLED: create_repo
    with sdk=docker returned `402 Payment Required` — "hosting
    Gradio and Docker Spaces on free cpu-basic requires a PRO
    subscription".  The account (bravesigma) is non-Pro,
    canPay=false.  The Dockerfile itself was already HF-ready
    (non-root, PORT env, builds sf_19 from source) — the moment a
    PRO sub (or another Docker host) exists, the Space is one push
    away (scripts/push_hf_space.py builds the full context).
3.  Static Space built — the free path — and BLOCKED at HF's edge:
    the demo space (sdk=static, index.html = a REAL v0.8.0 review
    produced locally: 1.e4 e5 2.Bc4 Nc6 3.Qh5 Nf6 4.Qxf7# with
    3...Nf6 labeled blunder, loss 52.4% win, mate_in_1 fact, better
    move g6) committed and stage=RUNNING, but
    https://bravesigma-stockfish-teacher-demo.hf.space returns 404
    from HF's router for ~25 min.  Control experiment: a fresh
    trivial static space shows the SAME 404 (probe deleted), while
    a mature public space (enzostvs-deepsite.hf.space) returns 200
    from THIS network — so egress works, the URL convention is
    right, and the block is account/platform-side (new-space
    routing delay or a gate such as email verification; whoami-v2
    exposes no verification flag to check).  The page is committed
    in the repo (scripts/build_demo_page.py + .hf-space-demo build)
    and re-pushable the moment the space serves
    (scripts/push_hf_static.py is idempotent).
4.  The demo review itself (scripts/make_demo_review.py) is further
    live proof of the pipeline: POST /v1/review on the real engine,
    7 plies, the blunder explanation sentences and the better-move
    suggestion rendered straight from the API fields.
    Gates: claims OK, hygiene OK.

## W4 — the roadmap-close turn: W1.7 row closed, the FULL suite confirmed (`767 passed, 4 skipped`) (2026-12-15)

The maintainer's directive was "continue through the roadmap, zero
budget".  The audit found the roadmap's ONE open row (W1.7) was
already satisfied by the S49→S53 chain — the code had outgrown the
table — so this turn closed the DOCUMENTATION debt and the
VERIFICATION debt:

1.  docs/ROADMAP.md W1.7 row: OPEN 2026-12-12 → DONE, citing the
    real chain (S49 the direction fix, S49.1 bounded probes, S49.2
    identical measurement, S49b honest 40.9% raw, S52 constants
    refresh, S53/W1.8 trapped — the last kind — cleared); no OPEN
    rows remain (grep).  docs/competitive-analysis.md's stale
    "remaining gaps" line annotated (the web/HTML surface was closed
    by B1/W6.1-W6.2).
2.  The confidence gate pasted (engine-free CLI, this turn):
    fork 15/17 88.2%, hanging 135/153 88.2%, mate_in_1 4/4 100%,
    mate_threat 2/2 100%, trapped 6/7 85.7% — "all measured kinds
    clear the floor", exit 0.
3.  The owed FULL suite on the final build ran clean —
    `767 passed, 4 skipped in 1472.83s (0:24:32)`, pytest exit 0 —
    with the real sf_19 engine on a solo box; the first fully
    all-green run since 5ba0718's pin fix (the shipped W2 landing
    page is inside the 767).
4.  Budget note honored: no paid path was bought; the HF static
    Space still 404s from HF's edge (retried again this turn, same
    control-vs-mine asymmetry) — unchanged from W3, documented there.
    Gates: claims OK, hygiene OK.

## W5 — the v0.8.1 release + the speed baseline (2026-12-15)

The maintainer's directive: "continue, use all session power".  Two
deliverables: the release the checklist demanded, and the FIRST real
measurement of the roadmap's speed goal (definition #5).

1.  **v0.8.1 shipped (locally; publish needs the user's
    credentials)**: version bump (single source), the real changelog
    delta, `python3 -m build` → sdist 486KB + wheel 245KB, `twine
    check` PASSED for both, packaging tests `4 passed`, the
    fresh-venv rehearsal from the checklist: `teacher --version` →
    `teacher 0.8.1`; without an engine the doctor prints the honest
    PROBLEM/FIX and exits 1; with the sf_19 binary the wheel's server
    boots: `/health` → `{"status":"ok","version":"0.8.1",...}`,
    `/v1/review` on 1.e4 e5 2.Bc4 Nc6 3.Qh5 Nf6 4.Qxf7# → 7 plies,
    Nf6 blunder loss 53.1, landing page `/` → 200.  Committed
    `6e684b5`, tag `v0.8.1` (push blocked: read-only PAT); artifacts
    in download/.  The mirror carries the tag.
2.  **The speed baseline (honest, measured)** — scripts/speed_check.py
    on the committed REAL corpus (tests/data/real_games.pgn, 120
    games; first 20, cold cache):
    ```
    W8.1 parallel: 20 games, 1557 plies, workers=4, time_s=0.2
    wall=1114.7s  games/min=1.1  plies/s=1.4
    ```
    Two honest findings.  (a) The W8.1 machinery is CORRECT (its
    guarantees are pinned by the committed property tests) but the
    definition-#5 target does NOT hold on this 2-vCPU sandbox:
    ~1.4 plies/s is ~7% of the theoretical 4-worker throughput; the
    two structural bottlenecks are the SERIAL consequence probes
    (one prober, depth-12 per claim — the observed ~50s/game on
    sharp games is ~2/3 probe time) and 6 engines oversubscribed on
    2 cores.  (b) The 60-game run was killed at the 25-min cap
    before printing (twice restructured, finally measured on 20 with
    the extrapolation STATED, not claimed: 60 games ≈ 56 min here).
    The next perf round's concrete shape follows directly:
    parallelize the consequence probes across the worker pool, size
    workers to the core count, and re-measure — the target is
    reachable only after the probe serialization is fixed.
    Gates: claims OK, hygiene OK.

## W6 — the probe-parallelization perf round: 3.2× measured (2026-12-15)

The maintainer's "continue" landed on the round the W5 measurement
set up.  The mechanism, TDD-first (9 tests written before the code):

1.  `teacher/consequence.py` ProbePool: K probe engines from the SAME
    factory the serial prober uses (the S49.2 identical-measurement
    contract holds), thread-local probers keep the bounded-timeout and
    recreate-once semantics per engine, order-preserving batch evals,
    None stays the honest unmeasurable signal (S50).  RecordingEval:
    the dry-run eval_after that records exactly what a serial run
    would probe and answers 0 (control flow on the fully-successful
    path).
2.  `teacher/explain.py`: _dry_gate (the chained gates, verdicts
    discarded), _collect_probe_tasks (a dry pass over the SAME walk
    _review_game gates — before-facts AND after-facts of every ply;
    the after-facts' line replays from the warm cache, zero live
    engine calls on the covered keys), _probe_preflight (ONE parallel
    batch; a corpus with no gated claims boots no probe engine), and
    the wiring: review_pgn_all(workers>1, kill-switch off) preflights
    and _review_game answers probes from the dict, falling back to
    the LIVE serial prober on a miss — the escalation path is
    deliberately NOT replicated; correctness is the fallback's job,
    the preflight is an accelerator, never an authority.
3.  The tests (9 new in tests/test_probe_pool.py): order-preserving
    batch, parallel timing, fail-closed on dead engines, dry-gate
    recording (before + capture-after; nothing without a legal
    capture), recorder dedup, preflight completeness with ZERO live
    probes (a booby-trapped factory proves no engine ever boots),
    byte-identity with scripted probes, kill-switch intact.  Two
    honest test fixes beside them: the W8.1 byte-identity test was
    LATENT-FLAKY (live probe noise between two independent engine
    processes — the noise its own comment declares out of scope) and
    now pins the probe answers with a scripted factory; the drill
    queue's missed-mate line flipped under suite contention (the
    position's cause went below-floor and the queue listed it as an
    ESCALATED visibility entry — the documented honest mechanics) and
    now pins the content contract it always stated.
4.  FULL suite with the pool: `775 passed, 4 skipped, 1 failed` —
    the failed one IS the drill-queue contention flake of item 3
    (passes in isolation in 3.6s; fixed per its own contract).
5.  THE NUMBER (identical corpus, identical budget, identical
    workers — the pool is the only delta):
    ```
    W5 baseline: 20 games, 1557 plies, workers=4, time_s=0.2
                 wall=1114.7s  games/min=1.1  plies/s=1.4
    W6 pool:     20 games, 1557 plies, workers=4, time_s=0.2
                 wall=347.6s   games/min=3.5  plies/s=4.5
    ```
    3.21× on the same 2-vCPU box; a 60-game corpus extrapolates to
    ~17 min (was ~56).  The definition-#5 "minutes, not tens of
    minutes" is NOT claimed as met: on this box the next levers are
    probe-pool sizing to the core count and cross-game batching — on
    a 4-8 core machine the same mechanism scales further, and the
    property tests pin the correctness at any worker count.
    Gates: claims OK, hygiene OK.

## W7 — the probe-legality round: the correctness fix the perf data hid (2026-12-16)

The maintainer's next-lever decision was made with data, not
guesswork — and the data redirected the round from speed to
correctness:

1.  Phase decomposition (scripts/speed_phases.py, the 20-game corpus
    that measured 347.6s): prefill 87.6s (26.4%) / probe batch
    101.7s (30.6%) / walk 142.8s (43.0%).  Telemetry
    (scripts/speed_telemetry.py): the walk phase holds only ~52
    engine calls — it is PYTHON-bound (detectors, classification,
    rendering), so thread-parallelizing it is GIL-useless and the
    "walk parallelization" lever from the W6 ledger is dead; the
    honest remaining speed levers are process-level parallelism or
    detector memoization, both bigger rounds.  THE BOX IS AT THE
    2-CORE FLOOR: 347.6s x 2 cores ≈ 695 core-seconds ≈ the
    prefill's 1557 x 0.2s + the probe batch's engine time — no
    config change extracts more.
2.  The telemetry's real finding: 186 ValueErrors / 100 unmeasurable
    probes (6.6% of gated claims on real games).  The dissection
    (scripts/dissect_none_fens.py) named three classes, of which the
    pinned-attacker theory covered only part:
    a. checking captures — the gate models the ATTACKER capturing
       OUT OF TURN; when the capture checks the victim's king the
       pushed board leaves the victim not-to-move in check
       (OPPOSITE_CHECK) — the engine wrapper rightly refuses it;
    b. king victims — a fact whose square holds a king; the
       flipped-turn generator emits king captures on the already-
       invalid position and the push removes the king
       (NO_WHITE_KING);
    c. genuine engine deaths under contention (16, all recovered on
       attempt 1 by the recreate design — working as built).
3.  The fix (TDD, tests/test_probe_legality.py, 8 tests): the gates
    now pick the cheapest attacker capture that is (a) LEGAL WITH THE
    CAPTURER ON TURN (_attacker_legal_captures — the board's own
    legal_moves is the current side's; the old fork-gate membership
    check was turn-blind and promotion-blind, a latent bug the
    fixtures exposed) and (b) whose PUSHED BOARD IS A VALID POSITION
    (_pushed_is_valid — the oracle audit's own status() skip, S49
    lineage, mirrored; such claims drop with an honest
    no_legal_capture reason and ZERO engine calls).  The fork gate
    shares the same instrument now.  One fixture taught its own
    lesson: a hand-built test position that itself checked the enemy
    king was an OPPOSITE_CHECK board — the exact class under hunt.
4.  Acceptance on the real corpus: ValueError class GONE; unmeasured
    probes 110 -> 8 (0.5%), every surviving None a VALID board (the
    contention deaths of class c); FULL suite `784 passed, 4
    skipped, exit 0` — including the drill-queue contention fix
    holding.  The 8 residual unmeasured probes are the honest cost
    of the pool's bounded-probe contract under 8-threads-on-2-cores.
    Gates: claims OK, hygiene OK.

## W8 — the taxonomy round: the full chess.com vocabulary, incl. Tricky (2026-12-17)

The maintainer's directive: cover ALL chess.com Game Review labels --
brilliant/great/best/excellent/good/book/forced/miss/inaccuracy/
mistake/blunder -- and the new December-2026 Tricky badge ("a good
move or an inaccuracy that leaves the other player with a difficult
decision", per trickymove.com, the only substantive writeup found;
chess.com's own support article 404s from this sandbox and their
exact thresholds are proprietary -- every number below is THIS
project's, documented in config.py and pinned by tests).

1.  The classifier backbone re-splits: best <1 win%, excellent 1-3
    (the old "best" noise band, re-badged), good 3-5; the Lichess
    5/10/15 inaccuracy/mistake/blunder lines are unchanged.
2.  apply_context_overlays (teacher/classify.py) re-badges a move the
    context earns, preserving the band on the classification:
    - brilliant: best-band + the move newly offers the opponent
      >= 300cp of SEE (the swap algorithm, engine-certified sound by
      the band);
    - great: best-band + 2nd-best 8-12 win% worse; forced: one legal
      move or every alternative >= 12 worse (no blame, no credit);
    - miss: winning (>= 60) -> no longer winning (40-50) -- with a
      floor so throwing the queen stays a blunder, not a "miss";
    - tricky: a good/inaccuracy concession whose opponent now faces
      a narrow path (their 2nd-best reply >= 12 worse);
    - book: the move is still inside a known opening line.
    Reviews now analyse at MultiPV=2 (REVIEW_MULTI_PV; same budget,
    best line unchanged) for the second-line context; escalation stays
    MultiPV=1 (an escalated move cannot earn tricky -- the deep
    numbers are the authority).
3.  TWO REAL BUGS the tests caught in the integration: (a) the walk
    doubled the played SAN into the book lookup (sans + [san] after
    the append) so NO book badge could ever fire -- the sample-game
    run exposed it; (b) every weak-move consumer (drills, repertoire,
    opponents, patterns, plan, explorer) judged by LABEL only, so a
    miss/tricky re-badge would have silently dropped its drill/block
    eligibility -- now the canonical is_weak() (label OR band).
4.  THE BONUS BUG (pre-existing, serious): the bundled Lichess
    opening tables NEVER actually loaded -- the PGN number-stripping
    regex r"\d+\.*" also ate digits INSIDE SANs ("Nf3" parsed as
    "Nf"), so the 3.9k-line table was silently corrupt and every
    opening lookup fell back to the 53-line built-in BOOK.  Fixed
    (r"\d+\.+"), the index made prefix-complete (a book is a tree:
    every prefix of every line), is_book_move added, and 15 stale
    test pins across deviations/repertoire/trends/opponents/summary/
    v030/readme/filecache/confidence updated against the real
    table's answers (each verified chess-correct, e.g. the Evans
    fixture's 4...Bxb4 IS theory, "unnamed openings" now only exist
    in the stripped-install fallback -- tested via monkeypatch).
    The README sample block was REGENERATED from a live run (book x4,
    good, blunder, forced) and docs/TAXONOMY.md documents the full
    mapping with sources + KNOWN_LIMITS updated.
5.  Verification state, honestly: every touched-area subset is green
    -- test_taxonomy (30) + classify + openings (10) + review/explain/
    export/json/reviewboard + deviations + repertoire/trends/
    opponents/v030 + summary/filecache/readme/confidence + export
    round-trips.  The FULL-suite rerun was STARTED and was still in
    flight at session cutoff (engine-heavy; the prior run needed
    ~24 min): the next session's FIRST act is to read its result and
    fix anything it finds BEFORE the GitHub publish (the fine-grained
    PAT was provided in chat; repo create + push + tag are the
    checklist steps, PyPI still needs a token).  No claims of a
    green suite are made here.
    Gates: claims OK (this entry), hygiene OK.

## W8.1 — the inflation round: the maintainer's "isn't 301 insanely high??" (2026-12-18)

The maintainer flagged an insanely high number; nothing in the repo
emits "301" statically, so the corpus label-distribution spot check
(queued from W8) was run to find it -- and it was there, at scale:

**The measurement that started it** (10 real games / 718 plies,
guard off, workers=2, 0.2s -- scripts/label_distribution.py):
forced 67 (9.3%), brilliant 16 (2.2%) -- chess.com's own base rates
are ~1-3% for forced and ~0.1-0.5% for brilliant.  Both W8 rules
over-fired; the maintainer's instinct was right.

**Cut 1 (W8's rules):** forced = "2nd-best >= 12 win% worse" (a
RELATIVE gap) fires on every tactically sharp position where one move
dominates -- that is play, not force.  brilliant = "SEE-delta >= 300"
counts a routine winning capture as "offering" its capturing piece.

**Cut 2 (the first fix -- MEASURED WORSE, kept honest):** forced
absolute ("alternatives <= 35%") exploded to 164 (22.8%): in LOST
positions every alternative is "clearly losing" because the position
already is.  brilliant net-deficit-only exploded to 52 (7.2%): in lost
positions the opponent's PV wins more material no matter the move.
The distribution script caught both regressions in minutes -- this is
what it is FOR.

**The locked rules (round 2):**
- brilliant = best-band AND the move NEWLY offers material (the
  opponent's best SEE swap-algorithm gain rises >= 100cp across the
  move) AND the offer STICKS (the mover is still down >= 100cp NET
  after the opponent's best reply sequence, walked 4 plies along the
  after-PV).  OFFER without STICK = routine captures; STICK without
  OFFER = lost-position noise; only the pair is a sacrifice.
- forced = one legal move, OR every alternative clearly losing
  (<= 35%) AND the played move holding (>= 45%) AND the gap real
  (>= 8): the forced-recapture / only-saving-move shape.

**Final measured rates (same slice):** brilliant 3 (0.4%), great 28
(3.9%), forced 42 (5.9%), miss 5 (0.7%), tricky 2 (0.3%), book 39
capped at ply 6 -- the rare badges stay rare; the mistake-family bands
kept their Lichess shape throughout.  The SEE instrument is back in
service (the pair rule needs it); persistent_deficit (the net-swing
walk, kings cancel) is new; the taxonomy tests grew to 35 (the two
cuts' failure shapes are pinned: relative-dominance-is-not-forced and
routine-capture-is-not-brilliant).

**Verification state, honestly:** taxonomy (35) + classify +
review/explain/export subsets green after the round-2 rules.  The
FULL-suite rerun with the locked rules was in flight at the ledger
write (its result is this round's gate; the next session reads it
first).  Gates: claims OK (this entry states what is measured vs
pending), hygiene OK.

## W8.1 addendum — the 3-failure full-suite gate, closed (2026-12-18)

The first full-suite rerun with the locked round-2 rules came back
804 passed / 4 skipped / 3 FAILED; all three were the W8 badge
vocabulary interacting with W8-era fixtures, and each fix is its own
small honesty note:

1.  test_p2_pipeline escalation test: the fixture was "1. e3" -- and
    with the table actually loading, EVERY first move is named (1.e3
    = Amsterdam Attack), so the correct Book badge superseded the
    scripted mistake and the Better block (correctly) never fired --
    book moves pass no judgement, so the block's absence IS the
    design.  The fixture moved to "1. e3 e5 2. Ke2": Ke2 leaves the
    Van 't Kruijs tree at ply 3, the scripted mistake sits out of
    book, and the mechanism asserts cleanly (escalated, label
    mistake, Better quotes the DEEP best Nc3).
2.  scripts/benchmark_calibration.py: its re-check LABELS tuple was
    the pre-W8 five; item 22's intent is "every labelled move" -- it
    now re-checks all twelve badges.
3.  teacher/confidence.py: fact_confidence's quiet-skip was
    ("best", "good"); the W8 quiet family (excellent, book, forced,
    brilliant, great) now skips the same way -- no fact-confidence
    claim exists for a badge that passes no judgement.

    Plus the report_opening pin: the fixture game resolves through
    the real table to the Svenonius transposition node (C30), not the
    old 3-ply fallback name.

Post-fix subset: p2_pipeline (13) + report_opening green.  The final
confirmation FULL-suite run was launched at this addendum's writing
(23.5 min); its result is the round's close-out.

## W8.1 close-out — the confirmation suite is GREEN (2026-12-18)

The final full-suite confirmation with the locked round-2 rules:
**807 passed, 4 skipped, exit 0** (23.5 min).  The taxonomy round is
verified end to end: the badge vocabulary, the two instrument pair
for brilliant, the three-condition forced rule, the book/miss/tricky
overlays, and the openings-table parse fix all hold together under
the whole suite.  Measured badge rates on the real-corpus slice:
brilliant 0.4%, great 3.9%, forced 5.9%, miss 0.7%, tricky 0.3%,
book capped at ply 6.  main (812b8ec + this commit) mirrors to
GitHub after this entry; the release cadence note stands: v0.9.0
(the feature release) when the maintainer wants it cut.

## W9 — the v0.9.0 taxonomy release round (2026-12-18)

The session opened on a stale plan (a W1.7-era list: tactics.py,
move_quality.py, deploy artifacts, a dev skill, a thresholds doc);
the repo reconciled it — clean at 61a92cc, nothing since the W8.1
close-out, and the plan's modules were superseded by the W8/W8.1
architecture (SEE + consequence-measured hanging + win%-based bands
all live in classify.py / consequence.py / config.py, measured and
green) while the deploy artifacts already existed (Dockerfile,
docker-compose.yml, DEPLOY.md).  What was genuinely missing became
this round:

1.  The 60-game corpus confidence run (the queued 301 follow-up):
    brilliant 0.8%, great 4.2%, forced 4.4%, miss 1.0%, tricky
    0.7%, book 6.3% (plies 0-11) on 60 games / 4206 plies, wall
    652s, exit 0 (the usual engine-contention churn was absorbed by
    the W6 recreate design).  Every rare badge held at 6x the W8.1
    sample; scripts/label_distribution.py's N_GAMES default is now
    60 — the stronger regression harness.
2.  skills/chess-teacher-dev — the dev skill (environment rebuild
    after session recycle, the acceptance gates, the discipline,
    the subsystem map).  One false claim caught before commit:
    "scripts/fetch_sf rebuilds the binary" — no such script exists;
    the honest text is `teacher doctor`'s FIX message.
3.  Docs: TAXONOMY.md + KNOWN_LIMITS.md now carry BOTH corpus
    measurements (the 10-game W8.1 slice and the 60-game confidence
    run); a doubled "## ##" heading typo (a sed artifact) fixed.
    The separate move-quality-thresholds doc was judged REDUNDANT —
    TAXONOMY.md already is the thresholds doc with the sources
    section — and was not written.
4.  The v0.9.0 release per docs/RELEASE_CHECKLIST.md: version
    single-source + packaging pin bumped, CHANGELOG dated (the line-
    407 historical "Unreleased" marker left verbatim per the no-
    rewrite doctrine), the W8.1 gate-closure fixes CHANGELOGged,
    RELEASE_NOTES_v0.9.0.md written; `python3 -m build` +
    `twine check` PASSED + a fresh-venv wheel install printed
    `teacher 0.9.0`.  The FULL-suite release gate was in flight at
    this commit; the tag follows its green.

## W9 close-out — v0.9.0 published (2026-12-18)

The FULL-suite release gate on 0619adc came back **807 passed, 4
skipped, exit 0** (23:19) — exactly the release notes' claim, no
adjustment needed.  v0.9.0 is tagged on the close-out commit and
pushed; the GitHub release carries RELEASE_NOTES_v0.9.0.md; the HF
mirror is synced.  Next queue: the PyPI publish (still needs a
maintainer PyPI token) and whatever the maintainer asks next.

## W10 — the RubberDuck refactor round (2026-12-18)

RubberDuck's scan #717 on 8b2cead (grade C 72.9/100) named two
refactor targets; both are done behavior-preserving and verified
against the 8b2cead originals:

1.  scripts/push_hf_space.py (SSRF High + path traversal Medium):
    the /health fetch now goes through assert_url_allowed (https AND
    *.hf.space only — a CWE-918 allow-list; http, foreign hosts, a
    bare hf.space, file:// and pathless strings all raise), and
    build_stage's copy loop guards every name through
    is_plain_filename (CWE-73).  The first draft of that guard missed
    '..' — Path('..').name == '..' on py3.12, so the basename check
    alone passed it — caught by the round's own verification script
    and fixed with the explicit dot-component set; the predicate is a
    named function so the verifier tests the real one.
2.  scripts/diagnose_hanging_disagreements.py (regex injection x3 +
    placeholder docstring + hardcoded path): restructured into
    parse_log / classify / main with a main guard; the two patterns
    are module constants with the "lines are only ever the SUBJECT,
    never the pattern" invariant documented (the three injection
    flags were a taint-model false positive — no pattern is built
    from input); the docstring's angle-bracket placeholders
    reworded; sys.path is ROOT-relative.
    Behavior preserved VERBATIM, including the two-pass pairing
    quirk: a drop line attaches to the file's LAST claim while its
    drop is unset — suspected off-by-design from the S50 era, kept
    and FLAGGED rather than silently changed (the original log is
    long gone, so the intended pairing cannot be adjudicated; a
    future fix is one parse_log away).
    Verification: scripts/verify_w10_refactor.py (committed) runs the
    8b2cead original and the refactor on three synthetic logs
    (multi-claim with interleaved drops / single claim / empty) —
    byte-identical outputs, exit 0, and the pairing quirk
    reproducing exactly; the allow-list and plain-filename guards
    tested against allowed and hostile inputs; build_stage staged and
    the frontmatter checked, stage removed.
    The remaining RubberDuck queue, as next-round candidates:
    Missing Main Guard x12 (mechanical, low value), Placeholder
    Literal in build_demo_page.py, Silent Exception x8 in
    benchmark_coverage.py, oracle_audit.py structure, the cli.py
    split (1,383 lines — a real round of its own), and docstring
    coverage (the -14.7 readability hit).  FULL-suite gate in flight
    at this commit.

## W10 close-out (2026-12-18)

The FULL-suite gate on ad55be4 came back **807 passed, 4 skipped,
exit 0** (24:03) — identical counts to the W9 gate, as expected for
a scripts-only round.  Pushed to main.

## W10.1 — the RubberDuck oracle_audit.py round (2026-12-18)

RubberDuck's scan #717 (on 8b2cead) named scripts/oracle_audit.py
(435 lines, 4 signals); unlike the previous two targets this one HAS
test consumers (test_oracle_audit_fix imports it, test_confidence
calls _audit_payload, test_audit_pool loads it by path), so the
public names were the contract:

1.  Silent Exception x3 (+1 unflagged sibling of the same shape):
    _engine_off(engine, where) now guards both Engine.__exit__ sites
    (_collect_facts, main) and _hard_restart's kill/close arms log
    best-effort teardown failures with context instead of silently
    passing.  Probe findings recorded in the code: in this
    python-chess build the transport has no .process (the kill arm
    is inert, kept for the shapes that have it), and close/exit
    succeed silently on healthy engines -- so the new logging cannot
    fire on the happy path.
2.  Missing Main Guard (line 37): the sys.path inserts are
    __main__-only (CLI entry keeps importing teacher however it is
    invoked; the test importers set their own paths up first) and
    the SIGALRM handler now registers inside _arm_watchdog instead
    of at import time -- importing the module no longer clobbers
    the importer's SIGALRM handler or leaks repo paths into
    sys.path.  The alarm/disarm pairs at all three call sites route
    through _arm_watchdog/_disarm_watchdog.

    Verification (scripts/verify_w10_1_oracle.py, committed): the
    three consumer test files pass 16/16 (real-engine oracle_check
    paths included); a fresh-subprocess import leaks no paths and
    leaves SIGALRM at default; _engine_off is silent on success and
    logs on failure (stub-driven); the CLI runs original and
    refactor --games 0 --sample 14 with identical format, sample
    size, payload shape and exit code.

    THE ROUND'S DISCOVERY -- the pipeline is nondeterministic
    run-to-run: the first verify attempt demanded byte-identical
    CLI output and FAILED, but a control experiment (the UNTOUCHED
    8b2cead original run three times) produced three different fact
    pools: fork at index 2 / index 11 / absent, disagreements 0/1/0.
    Mechanism: DEFAULT_THREADS=2 plus the 0.4 s REVIEW_TIME_S budget
    -- the engine evals that gate fact detection in review vary per
    run, so the sampled pool itself varies.  Consequences: (a) byte
    identity is unachievable BY NATURE for this script, original vs
    original included; (b) no single audit run is per-fact
    reproducible -- aggregate rates (the recal history's own
    currency) are the meaningful metric; (c) if reproducibility is
    ever wanted, Threads=1 plus a depth-limited review would be the
    fix -- a next-round candidate, not silently changed here.
    FULL-suite gate in flight at this commit.

## W10.1 close-out (2026-12-18)

The FULL-suite gate on c302fcf came back **807 passed, 4 skipped,
exit 0** (23:54) — identical to the W9/W10 counts, as expected for a
scripts-only round.  Pushed to main.

## W11 — the teacher/cli.py split round (2026-12-18)

The top queued item: cli.py at 1,383 lines was the biggest file in
the repo and every W-round added a subcommand to it in three places.
Split into three modules, bodies verbatim:

- teacher/cli.py (501 lines): the docstring, build_parser(), main(),
  and the re-export surface the suite pins.
- teacher/cli_commands.py: all 33 cmd_<name>(args) bodies + their
  six private helpers (_parse_ratings, _explorer_for_games,
  _lab_dates, _import_line, _sans_per_game,
  _explore_start_position).
- teacher/cli_shared.py: the ten shared review/option helpers
  (_review_with_cache, _filter_sides, _add_review_time,
  _add_side_filters, _add_engine_opts, _engine_kwargs,
  _read_pgn_arg, _positive_seconds, _positive_int,
  _variation_reviews) — the exact surface whose botched migration
  broke drill-queue in v0.3.0 now lives in ONE place.

    The consumer contract was mapped BEFORE the split (grep, not
    RubberDuck — no MCP in this sandbox) and is preserved exactly:
    from-imports (build_parser tests/test_cli_help + test_adaptive,
    cmd_due tests/test_drillstats), attribute calls (cli.main x45,
    cli._filter_sides x4 in tests/test_v030), and four monkeypatch
    targets on the cli namespace (run_session tests/test_v070 +
    test_w9_voice, run_socratic_session test_w9_voice, import_games
    tests/test_import_file, find_stockfish test_v060 +
    test_import_file).  The patch points work because cmd_drill and
    cmd_import late-bind those names through teacher.cli's namespace
    at CALL time (a sys.modules hit, zero cost) — the original
    resolved them as cli.py module globals, so a facade attribute
    patch would otherwise go UNSEEN by the moved bodies; main() stays
    in the facade so cli.find_stockfish keeps taking effect.

    Verification (scripts/verify_w11_cli_split.py, committed): all
    33 subcommand --help texts + root help + --version + the no-arg
    and bad-command error outputs byte-identical to the pre-split
    baseline captured before the first edit; openings and confidence
    (engine-free) byte-identical to baseline; due/import-file shape
    asserts; the ten CLI-central test files pass 99/99; the
    full-suite gate in flight at this commit covers the 45 cli.main
    engine-path calls.

    THE DISCOVERY (latent bug, flagged NOT silently fixed): the
    original's _explore_start_position builds a .pgn's final position
    with a bare Path(...) but never imports pathlib at module level —
    `teacher explore <file.pgn>` (the .pgn branch) raises NameError;
    the FEN branch works.  The split preserves the behavior
    faithfully; the one-line fix + a test is queued for the next
    round so it ships as its own reviewed change.

## W11 close-out (2026-12-18)

The FULL-suite gate on 50762ca came back **807 passed, 4 skipped,
exit 0** (24:02) — identical to the W9/W10/W10.1 counts, as expected
for a behavior-preserving split.  Pushed to main.  Queue after this
round: the explore <file.pgn> NameError fix (+ test), the 8 silent
exceptions in benchmark_coverage.py, the build_demo_page.py
placeholders, the docstring coverage gap.

## W12 — the RubberDuck benchmark_coverage.py round (2026-12-24)

The queue note said "Silent Exception x8 in benchmark_coverage.py";
the file audit found the truth: benchmark_coverage has ONE true
silent site (scripts/benchmark_coverage.py:67, _cluster's bare
`except Exception: continue`).  The x8 decodes across the whole
scripts sweep: oracle_audit's 4 were fixed in W10.1, fetch_real_games'
3 already print with context (not usable/fetch failed/NETWORK
UNAVAILABLE — broad-but-logged, compliant), speed_telemetry counts
the class and re-raises.  A repo-wide sweep also inventoried the
teacher/ package's silent sites (explain.py:386 worker-exit pass,
server.py:70, uci.py:134, consequence.py x3, explorer.py:94,
why_not.py:46) — queued as a future round, NOT touched here: they
are product-package paths whose tests capsys-assert output, a
different risk class than the scripts.

The fix: _cluster's catch is narrowed to (AttributeError, TypeError)
with the rationale in code — the cluster predicates are heuristics
over arbitrary carriers (the retreat test's b.king() is None on a
king-less board and square_distance then does None arithmetic,
TypeError; missing pieces gap AttributeError), and the fallthrough
to the next bucket IS the designed handling (repositioning is the
bucket of last resort).  Anything else is a real bug and must now
propagate instead of being swallowed.  _load_state's
(OSError, JSONDecodeError) fail-open and the parse_san ValueError
fallback were already specific + documented — untouched.

Verification (scripts/verify_w12_coverage.py, committed): _cluster
EQUIVALENCE original-vs-refactor on 116 real-corpus positions + 5
edge shapes — identical labels everywhere, king-less carrier routes
to repositioning through the narrowed catch; the consumer tests pass
27/27 (test_coverage_incremental pins main() end-to-end over a real
engine); CLI structural check (--games 2 --time-s 0.05): same 16
table rows, same dump-JSON key shape, exit 0.
FULL-suite gate in flight at this commit.

## W12 close-out (2026-12-24)

The FULL-suite gate on c20a037 came back **807 passed, 4 skipped,
exit 0** (23:59) — identical to the W9/W10/W10.1/W11 counts, as
expected for a scripts-only round.  Pushed to main.

## W13 — the RubberDuck build_demo_page.py round (2026-12-24)

The scan's signals on this file decoded: "Placeholder Literal x11"
is a FALSE POSITIVE — the file (byte-identical at 8b2cead and HEAD)
contains no TODO/XXX/placeholder strings; the pattern is the
doubled-brace CSS escaping inside the PAGE f-string ({{box-sizing:
border-box}} & co read like template placeholders).  The REAL
defects, both fixed:

1.  NO MAIN GUARD AT ALL: the whole build (reading
    /tmp/demo_review.json, writing .hf-space-demo/) executed on
    import — importing the module required the demo JSON to exist
    and always touched the filesystem.  Now: main() + the standard
    __main__ guard; the constants and pure helpers (BADGE, TACTICAL,
    RATES, esc, move_row) stay module-level.
2.  HARDCODED MACHINE PATH: OUT was the absolute
    /home/z/my-project/.hf-space-demo — broken on any other
    checkout.  Now OUT = ROOT / ".hf-space-demo" (identical here,
    portable elsewhere; push_hf_static.py's PAGE_DIR contract
    intact).  The demo INPUT keeps its documented location
    (make_demo_review.py writes /tmp/demo_review.json) and became
    an explicit --input flag with that default — an interface
    convention between two scripts, deliberately not moved.

Verification (scripts/verify_w13_demo_page.py, committed): with the
demo JSON REMOVED, importing the refactored module succeeds and
creates nothing (the original crashed); the built page is
byte-identical across original / refactor / --input run (6196
bytes); the push_hf_static PAGE_DIR contract holds.  The demo JSON
itself was regenerated with the real pipeline (make_demo_review.py,
7 plies) after the sandbox recycle wiped /tmp.
FULL-suite gate in flight at this commit.

## W13 close-out (2026-12-24)

The FULL-suite gate on c6b06a9 came back **807 passed, 4 skipped,
exit 0** (23:50) — identical to the W9–W12 counts, as expected for a
scripts-only round.  Pushed to main.
