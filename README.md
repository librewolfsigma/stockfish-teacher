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
  structure, material balance...). `explain.py` turns facts + engine lines
  into text via `templates.py`. No free-form generation.

## Install

```bash
pip install chess pytest        # the only dependency is python-chess
```

## Locate Stockfish

The tool looks for the engine in this order:

1. `STOCKFISH_PATH` environment variable (absolute path to the binary),
2. `stockfish` on your `PATH`,
3. otherwise it fails with a clear message pointing to
   <https://stockfishchess.org/download/>.

Example: `export STOCKFISH_PATH=/opt/stockfish/stockfish`

## Usage

```bash
python -m teacher.cli review game.pgn      # label every move, explain mistakes
python -m teacher.cli why-not <fen> <move> # "why is Nf3 not best here?"
python -m teacher.cli threats <fen>        # what does the opponent threaten?
python -m teacher.cli hint <fen> 1         # 1 = theme, 2 = piece, 3 = move
python -m teacher.cli play                 # play a weakened engine (separate instance)
python -m teacher.cli play --opponent maia # play Maia-1500 (human-like, needs lc0)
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
python -m teacher.cli play --opponent maia --elo 1500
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

See `PROGRESS.md` for milestone status and real test output.
