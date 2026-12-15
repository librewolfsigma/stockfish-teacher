# User guide

A 15-minute tour of `stockfish-teacher`: install it, review a game, read
the review, drill your mistakes, and generate a report.  Everything runs
offline once Stockfish is installed; every sentence the tool prints is a
verified Fact you can replay on a board.

## 1. Install

From a virtual environment (Linux/macOS):

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install .
```

Windows PowerShell:

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
pip install .
```

Install Stockfish (Ubuntu: `sudo apt-get install stockfish`; otherwise
download from stockfishchess.org) and check everything:

```bash
teacher doctor
```

Doctor prints the versions it found and a FIX line for anything missing.

## 2. Review a game

Use the shipped example (`examples/sample.pgn`):

```bash
teacher review examples/sample.pgn
```

Real output of that exact game (Scholar's mate attempts, reviewed by
Stockfish 17.1):

```text
Move 3. Qh5?! (inaccuracy)
Why it matters: after 3...g6 your win chance falls from 53% to 47%
Better: Nf3 because it develops the knight from g1

Move 3... Nf6?? (blunder)
What happened: After this move White has a forced mate (mate in 1). Your pawn on f7 is attacked by the piece(s) on c4 and h5 and is undefended. Your pawn on f7 is pinned against the king by the piece on h5.
Why it matters: after 4. Qxf7# your win chance falls from 53% to 0%; You lose 1 point of material (a pawn)
```

How to read it:

- **The label** (`best` … `blunder`) is the engine's verdict on the move.
- **What happened** lists the verified facts the move produced — each one
  names squares you can look at on the board.
- **Why it matters** quotes the win% drop (the Lichess win% formula) and
  the material at stake.
- **Better** names the engine's best move plus a verified reason.

Weak-move blocks additionally carry a stake line ("Where this leaves
you: level") when the instability guard stood behind the numbers, and the
whole review opens with its headline: the single most instructive
verified moment (a missed mate, a walked-into mate, or the biggest
verified win%-loss).  If a game has no such moment, the review says so
instead of inventing one.

## 3. Drill the mistakes

```bash
teacher drill imported_games.pgn --labels blunder
```

The drill replays YOUR blunder positions, asks for your move, and shows
the engine-approved improvement.  Solve rates persist per position
(`drill_stats.json`).

## 4. Look across many games

```bash
teacher summary imported_games.pgn     # label counts + accuracy
teacher patterns imported_games.pgn    # recurring verified causes
teacher plan imported_games.pgn        # a 15-minute training plan
teacher accuracy imported_games.pgn    # per-game accuracy (Lichess formula)
```

`teacher patterns` only claims a pattern arc ("N of your M weak moves
share this cause") when at least 3 games and 3 occurrences back it up;
every counted cause carries a replayable example FEN.

## 5. The HTML report

```bash
teacher report imported_games.pgn -o report.html
```

One self-contained file: summary cards, the pattern report, per-game
sections with player names, an inline board diagram of each game's
headline moment (python-chess's chess.svg — no external assets), a
per-move table (each played move deep-links to lichess.org's analysis
board) and verified-fact footnotes with the FEN to replay.

## 6. Reviewing your own games

```bash
teacher import lichess <username> --games 20   # fetch from lichess.org
teacher review imported_games.pgn --cache cache.json
```

`--cache` makes re-reviews free: the analysis cache is persistent JSON
keyed by position, time limit, multipv, engine identity and schema.

## 7. Ask follow-up questions

```bash
python -m teacher.cli bestmove "FEN"          # engine best move + eval
python -m teacher.cli threats "FEN"           # what does the opponent threaten?
python -m teacher.cli hint "FEN"              # 1 theme, 2 piece, 3 move
python -m teacher.cli why-not "FEN" "san"     # why is THIS move not best?
```

## 8. Play the engine

```bash
teacher play --opponent stockfish --elo 1500
teacher play --opponent maia --elo 1500       # needs scripts/download_maia.sh
```

Every player move gets a one-line verified comment; play stats persist to
`play_stats.json`.  Use `--no-comment` for bulk games (no second engine
process spawned).

## 9. Schedule it

`scripts/scheduled_review.py` (GitHub Actions cron) imports your latest
games, reviews them with one shared cache, and posts ONE issue whose body
leads with the drill queue — the issue title never changes, so every run
updates the same issue.
