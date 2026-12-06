# Contributing to stockfish-teacher

## Gates and why

CI fails fast on the mistakes that actually happened in this repo, before
any expensive job runs.  Each row is a real past error; the gate enforces
the fix.

| Past error | Gate (where) | What it enforces |
|---|---|---|
| Stray files committed (`.env`, sandbox output under `download/`, commit subjects that are bare UUIDs like `cd1812ee-…`) | **Hygiene gate** (`gates` job, `scripts/gate_hygiene.py`) | No tracked path under `download/` or `tmp/`; no bare-UUID commit subject in the pushed range (pre-gate history is grandfathered in `scripts/.hygiene_grandfathered`, because history is never rewritten) |
| Executable-bit flips on non-script files | **Mode gate** (`scripts/gate_file_modes.py`) | Only paths under `scripts/` may be mode `100755` |
| Suite failed (31 tests) when Stockfish was absent, breaking contributor runs | **No-Stockfish job** (`nosf` job) | The whole suite must SKIP, not fail, with `STOCKFISH_PATH`/`LC0_PATH` unset — 0 failures required |
| `macos-13` runner retired by GitHub (December 2025); job queued forever | **Runner allowlist** (`scripts/gate_runner_labels.py`) | Every `runs-on:` label must be `ubuntu-latest` / `macos-latest` / `windows-latest`; the macOS job also runs on `macos-latest` with `timeout-minutes: 30` — do not pin `macos-13` |
| PROGRESS.md claims without evidence | **Claims gate** (`scripts/gate_claims.py`) | New claims must cite a run URL, commit hash or pasted output |
| Pinned-piece false facts caught by the external audit | **Tactical cross-check** (`tests/test_tactics_crosscheck.py` as a `gates` step) | Every tactical detector must agree with an independent brute-force checker on 300 seeded games — the detector is fixed, never the checker |
| Python 3.11 vs 3.12 behaviour drift (e.g. `_winapi` attribute availability) | **Test matrix** (`test` job, Python 3.11 + 3.12) | The suite must pass on both versions |

## Test rules

- Test-first: write the test, show it FAIL, fix, show it PASS.  If a test
  already passes, keep it as a guard and record "already fixed".
- Never edit an expected value, checker or fixture just to make a test
  pass; if the chess semantics genuinely changed, list it under
  "Changed expectations" with a justification.
- Engine-dependent tests must assert engine-independent properties
  (labels flip between Stockfish builds); rendering tests use synthetic
  `LineEval` fixtures, never a live engine.
- History is never rewritten; tags and Releases are maintainer actions.
