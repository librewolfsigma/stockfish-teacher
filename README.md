# stockfish-teacher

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
```

## Development

```bash
python -m pytest          # from the project root
```

See `PROGRESS.md` for milestone status and real test output.
