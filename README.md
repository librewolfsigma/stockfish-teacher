# stockfish-teacher

[![CI](https://github.com/librewolfsigma/stockfish-teacher/actions/workflows/ci.yml/badge.svg)](https://github.com/librewolfsigma/stockfish-teacher/actions/workflows/ci.yml)

A chess teaching tool in Python. It reviews games with a full-strength
[Stockfish](https://stockfishchess.org/) engine and explains every move in
plain human language: why it was good, bad, or best — and answers follow-up
questions like "why not Nf3?".

Runs **fully offline**. No LLM, no internet inside the product: every
sentence is assembled from templates filled with *verified facts* (each fact
carries a move sequence that can be replayed to prove it).

## How it works

- **Stockfish** is an external, unmodified engine process (UCI). Python only
  sends commands and reads results, so Python speed never affects strength.
- **python-chess** provides all chess rules (attacks, pins, checkmate...);
  the project never invents chess logic.
- Feature detectors produce `Fact` objects (hanging piece, fork, pin,
  skewer, discovered attack, mate threat, back-rank weakness, pawn
  structure, plus eight positional detectors for quiet moves).
  `explain.py` turns facts + engine lines into text via `templates.py`.
  No free-form generation.

## Install

### 1. The Python package

From a virtual environment (recommended), which also installs the `teacher`
command:

Linux / macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install .          # installs the package + its dependencies
```

Windows PowerShell:

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
pip install .
```

For development (editable install + test runner):

```bash
git clone https://github.com/librewolfsigma/stockfish-teacher.git
cd stockfish-teacher
pip install -e ".[dev]"
```

### 2. The Stockfish engine

The tool needs the Stockfish binary on your machine (one per platform):

| Platform    | Easiest install                                                    |
| ----------- | ------------------------------------------------------------------ |
| Ubuntu      | `sudo apt-get install stockfish`                                   |
| macOS       | `brew install stockfish`                                           |
| Windows     | download the official Windows build from <https://stockfishchess.org/download/>, extract the zip, e.g. `Expand-Archive stockfish-windows-x86-64-avx2.zip` |
| any         | or build/download from <https://stockfishchess.org/download/>      |

The binary is located in this order:

1. `STOCKFISH_PATH` environment variable (absolute path to the binary),
2. `stockfish` on your `PATH`,
3. otherwise it fails with a clear message pointing to
   <https://stockfishchess.org/download/>.

Linux/macOS example: `export STOCKFISH_PATH=/opt/stockfish/stockfish`
Windows PowerShell example: `$env:STOCKFISH_PATH = "C:\stockfish\stockfish.exe"`

## Quick start — review your first game

Save a small game to `sample.pgn`:

```text
1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7#
```

Save or use the shipped example (`examples/sample.pgn` in the repository)
and run (either the installed command or the module form):

```bash
teacher review examples/sample.pgn
# or, without installing:  python -m teacher.cli review examples/sample.pgn
```

Real output of that exact game:

```text
Move 1. e4 (best)

Move 1... e5 (best)

Move 2. Bc4 (best)

Move 2... Nc6 (best)

Move 3. Qh5 (best)

Move 3... Nf6?? (blunder)
What happened: After this move White has a forced mate (mate in 1). Your pawn on f7 is pinned against the king by the piece on h5.
Why it matters: after 4. Qxf7# your win chance falls from 52% to 0%; You lose 1 point of material (a pawn)
Better: g6 because it stops Qxf7#

Move 4. Qxf7# (best)
```

## Usage

```bash
teacher review game.pgn          # label every move, explain mistakes
teacher review game.pgn --adaptive   # experimental: more time on tactical positions
teacher why-not <fen> <move>     # "why is Nf3 not best here?"
teacher threats <fen>            # what does the opponent threaten?
teacher hint <fen> 1             # 1 = theme, 2 = piece, 3 = move
teacher play                     # play a weakened engine (separate instance)
teacher play --opponent maia     # play Maia-1500 (human-like, needs lc0)
```

(All commands also work as `python -m teacher.cli ...`.)

Follow-up questions work too — real output of
`teacher why-not "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4" Nf3`
(Scholar's setup, black to move, asking about Nf3):

```text
Nf3 would be a blunder: your win chance falls from 100% to 3%. Nf3: it develops the knight from g1. Stockfish answers 4...Nxh5 5. Nc3 Nf4 6. d4. White threatens mate in one with Qxf7# (if you do nothing). Your pawn on e4 is attacked by the piece(s) on f6 and is undefended. You lose 9 points of material (a queen). You had a forced mate in 1 and would let it slip. Better: Qxf7# because it mates in one (Qxf7#)
```

## Play against Maia (optional, human-like opponent)

[Maia](https://github.com/CSSLab/maia-chess) is a neural network trained on
human games: with its search disabled (`go nodes 1`, per the Maia project's
own instructions) it plays the move a human at the target rating would most
likely make. It needs the [lc0](https://lczero.org/play/download/) binary
plus the weights file:

```bash
./scripts/download_maia.sh 1500        # downloads weights/maia-1500.pb.gz (~1.3 MB)
export LC0_PATH=/path/to/lc0           # or put lc0 on your PATH
teacher play --opponent maia --elo 1500
```

Move quality and per-move comments still come from the full-strength
Stockfish instance — the Maia process never analyses. Other ratings
(1100–1900) work the same way: `./scripts/download_maia.sh 1900` and
`--elo 1900`. If lc0 was built in a conda env, you may also need
`export LD_LIBRARY_PATH=/path/to/env/lib`.

## Development

```bash
python -m pytest          # from the project root
```

Engine-backed tests skip cleanly when no Stockfish is available, and the
Maia tests need lc0 + weights. Benchmarks live in `scripts/`:

- `benchmark_facts.py` — 20 hand-verified positions through the detectors,
- `benchmark_review.py` — 8 famous games through the review path,
- `benchmark_calibration.py` — fast labels vs a deeper search,
- `benchmark_positional_coverage.py` — which detectors fire on real games.

See `PROGRESS.md` for milestone status and real test output.
