# Release notes — v0.9.0

**stockfish-teacher 0.9.0** — the taxonomy round. Every move now
carries the full chess.com Game Review vocabulary, every badge is an
engine-derived rule with a measured base rate, and the bundled
opening book finally works. Built under the project's one hard rule —
every sentence the coach says renders a replayable, engine-verified
Fact — plus one this round earned: a badge rate that feels high
probably is, so measure it on real games before shipping it.

## What's new

### The Game Review badge vocabulary

- The win% bands split: best / **excellent** (1–3 win% lost — the
  old "best" noise band) / good / inaccuracy / mistake / blunder.
- Six context overlays, each an engine-derived rule pinned by 35
  taxonomy tests (full rules: docs/TAXONOMY.md):
  - **brilliant** — the move newly OFFERS material (SEE swap-delta
    ≥ 100cp) AND the deficit STICKS (still ≥ 100cp down after the
    opponent's best reply sequence, walked along the PV).
  - **great** — the second-best move is ≥ 8 win% worse ("the only
    good move").
  - **forced** — one legal move, or every alternative clearly losing
    while the played move holds (the forced-recapture /
    only-saving-move shape).
  - **book** — still inside a known opening line (no judgement on
    theory).
  - **miss** — was ≥ 60% winning, no longer winning (with a floor:
    throwing the game stays a blunder, not a missed win).
  - **tricky** (December 2026) — a real concession that leaves the
    opponent one narrow path.
- Reviews analyse at MultiPV=2 for the context lines: the same
  budget, the best line unchanged.

### The openings table actually loads now

The bundled Lichess opening tables (~3.9k named lines, CC0) were
silently corrupted by the PGN number-stripping regex — "Nf3" parsed
as "Nf" — so every lookup had been falling back to a 53-line
built-in table. Opening detection, book badges, deviation drills,
repertoire and trends now resolve against the real table;
`teacher.openings.is_book_move` is prefix-exact.

### The measured honesty story

The maintainer's "isn't 301 insanely high???" was right. Two
over-firing rules were measured on real games and kept visible in
the ledger — forced 9.3% → 22.8% → 4.4%, brilliant 2.2% → 7.2% →
0.8% — because lost positions defeat single-signal rules: only the
OFFER+STICK pair (brilliant) and the saving-move triple (forced)
hold. The release-confidence run on 60 real games (4206 plies):
brilliant 0.8%, great 4.2%, forced 4.4%, miss 1.0%, tricky 0.7%,
book 6.3%.

### Development

- `skills/chess-teacher-dev` — the dev skill: sandbox rebuild,
  acceptance gates, ledger discipline, subsystem map.
- `scripts/label_distribution.py` — the badge-rate regression
  harness (N_GAMES=60; it caught both over-firing cuts in minutes).

## Verification

- Full test suite: **807 passed, 4 skipped, exit 0** (Stockfish 19,
  ~23.5 min), including the taxonomy (35), packaging and packaging
  pin guards.
- Badge rates measured on the 60-game real corpus slice (above);
  every rare badge stays rare at 6× the W8.1 sample.
- `python3 -m build` + `twine check` + a fresh-venv wheel install:
  `teacher --version` → 0.9.0.
