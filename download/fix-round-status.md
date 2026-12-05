# Fix round status — Groups 1–4 (false facts + reliability, NO features)

All work is on `main` at commit `374e0ee` (github.com/librewolfsigma/stockfish-teacher).
Local suite: **313 passed, 0 skipped** with Stockfish + lc0; **241 passed, 72 skipped, 0 failed** with engines hidden.

## What is done (verified, test-first: failing output captured before every fix)

### Group 1 — false statements shown to learners (commit 334fc4c)
- `back_rank` fires only when the king has NO legal move to a safe square (audit FEN `6k1/8/8/8/8/8/5PPP/r4RK1 w` verified not to fire); old no_luft test was rebuilt (it had encoded the bug).
- `promotion`: `a8=Q` emits a promotion fact + "it promotes your pawn to a queen on a8"; never a passed-pawn push; cross-check gained an independent promotion checker.
- Opening dots fixed (White `n.`, Black `n...`); "still in book after 4 plies" wording.
- Equal trade renders "It is an equal trade …", never "win/lose 0 points".

### Group 2 — detector legality (commit 57ab262; 5 bugs fixed, all pinned by new tests)
- hanging: a defender counts only if its recapture is LEGAL after the capture lands (pinned Be3 no longer "defends" Nd4).
- skewers / relative pins: attacker's capture must be legal (pinned Rd8 threatens nothing). Absolute pins kept geometric (control test passes with a pinned pinner).
- discovered: a pinned masker can never move → no fact.
- trapped: a landing square is "met" only if some enemy piece can LEGALLY capture there.
- Old `test_hanging_negative_defended_against_equal_attacker` updated to the true verdict, engine-verified: `bestmove d4d8` +15.46 pv `d4d8 e8f7 d1d7`.
- Fork detector untouched per audit.

### Group 3 — reliability and data (re-applied in 374e0ee — see incident note)
- filecache: whole-file validation, all-or-nothing; `[]`/`null`/one-bad-entry start empty, never raise.
- playstats: load never raises; save is temp+`os.replace` (failed dump keeps the old file). drill: wrong-shaped stats → `{}`.
- Engine/MaiaEngine `__enter__`: configure/Elo failures terminate the child (no process leak; proven with fake engines writing their pid).
- `play_game`: commentary engine only when `comment=True` (1 vs 2 entered, counting test).
- `doctor.maia_status`: engine finder (env var → project-root `weights/`, never cwd), any known Elo, checksum verified; tested from a foreign cwd.
- export: product comments are APPENDED to existing PGN comments.
- `download_maia.sh`: Elo allowlist 1100–1900 (exit 2), `sys.argv[1]` instead of code splicing, `shasum -a 256` fallback; offline stub-curl test proves CHECKSUM MISMATCH fails loudly.
- `.gitignore`: imported_games.pgn, report.html, annotated.pgn, play_stats.json, drill_stats.json, `.teacher-state/`.

### Group 4 — CI and repo hygiene
- Skip-not-fail: conftest `make_engine()`/`require_stockfish()`; all direct `Engine()` call sites swapped; play/CLI internal spawns carry guards. Proof: **no-engine run = 241 passed / 72 skipped / 0 failed** (audit baseline was 31 failed).
- ci.yml macos: `macos-13` → `macos-latest`; "capacity constraints" comment removed as wrong.
- File modes: only `scripts/*.py` + `scripts/download_maia.sh` are 100755 (13 files); everything else 100644; `git config core.fileMode false` set locally to stop the sandbox re-flipping modes.

## Incident to know about
During the Group 3 commit I ran `git checkout -- .` (to clear sandbox mode-flip noise) which reverted the uncommitted Group 3 edits before staging: commit `4f0f190` shipped OLD sources with only the new download test. Caught via the download-script source assertions; everything was re-applied and verified in `374e0ee`. Nothing else was reverted.

## CI evidence (run 47544764427 — https://github.com/librewolfsigma/stockfish-teacher/actions/runs/47544764427)
- linux test 3.11 ✓, 3.12 ✓, windows ✓, packaging ✓, wheel-import ✓
- **macos: was cancelled at exactly 15:00 with zero steps** (runner acquired — the macos-13 "queued forever" problem is gone) then, after a token-triggered re-run (HTTP 201, the token CAN re-run), it ran 5.5 min and failed on exactly ONE test:
  `AssertionError: assert '/private/var…stockfish.EXE' == '/private/var…stockfish.exe'`
  → a path case-sensitivity bug (Homebrew `shutil.which` on macOS's case-insensitive FS). Everything else in the macOS suite passed. This is the one remaining defect; next step: make `find_stockfish()` normalize the resolved path's case (or compare case-insensitively) + a macOS-targeted test, then push and watch the run.

## Suggested next steps
1. Fix the macOS `stockfish.EXE`/`.exe` casing (config.find_stockfish or the asserting test), verify on the macos CI job.
2. Re-run the full local matrix after any change: `STOCKFISH_PATH=…/bin/stockfish LC0_PATH=… python3 -m pytest -q` and the no-engine variant.
3. After OK from the reviewer: the audited-but-untested claims (#3–#8, #14–#19, #22–#24, #28, #31) are NOT covered by these groups and remain open.
