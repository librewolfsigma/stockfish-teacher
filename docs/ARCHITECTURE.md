# Architecture

## Module map

```
teacher/
  cli.py            the `teacher` command: subcommands -> cmd_* handlers
  config.py         constants: thresholds (Lichess-quoted), times, values
  engine.py         Stockfish wrapper (analyse/play, Elo-limited mode)
  maia.py           lc0/Maia weights (finder, checksums, engine wrapper)
  cache.py          in-memory analysis cache keyed by fen+limit+multipv
  filecache.py      persistent JSON cache; whole-file validation
  classify.py       win% math + move labels from engine lines
  guard.py          instability guard: deep re-check of borderline labels
  features/         DETECTORS: pure functions of a position -> Facts
    __init__.py     collect_facts, FACT_ORDER, DANGER_KINDS, is_danger_for
    tactics.py      hanging, fork, mate_in_1, mate_threat, trapped
    lines.py        pins, skewers, discovered attacks
    material.py     material balance and material_change along a line
    pawns.py        passed/isolated/doubled pawns
    king.py         back-rank weakness, pawn shield, open files
    positional.py   quiet-move reasons (castling .. king_activity)
    structure.py    S3: trade/structure/pin/rook/bishop placement facts
  explain.py        review loop: labels, escalation, Better move, blocks
  templates.py      every sentence the product prints (spec-fixed)
  summary/plan.py   cross-game reports
  accuracy.py       Lichess-formula accuracy
  patterns.py       recurring verified causes (shared causal filter)
  trends.py         run-over-run comparison
  drill.py          drill queue + per-position solve stats
  play.py           interactive play vs Stockfish/Maia
  export.py         annotated PGN writer
  report.py         self-contained HTML report (chess.svg diagrams)
  automation.py     scheduled-review issue body
scripts/            benchmarks, gates, verifiers, fetchers
tests/              unit + cross-check + adversarial + registry meta-tests
```

## The Fact contract

A Fact is a verified claim about ONE position: `kind`, `side` (see below),
`squares`, `pieces`, `evidence` (a move sequence that proves it when
replayed from `data["replay_fen"]` where applicable) and `data` (template
slots + raw numbers).  Nothing anywhere in the product prints a chess
claim that is not backed by a Fact or a mate flag.

`side` convention: DANGER kinds (hanging, trapped, ...) carry the owner
of the pieces at risk; OPPORTUNITY kinds (fork, mate_in_1, ...) carry the
side holding the opportunity.  Consumers ask `features.is_danger_for(fact,
color)` — never filter with `fact.side == color` directly (that misreads
mate_threat).

## How to add a detector (the S1.3 checklist)

1. Write the exact definition as the docstring (pure function of the
   position; no engine calls unless the review already computed the
   numbers you quote).
2. Emit a Fact with side set by the DANGER/OPPORTUNITY convention above,
   carrying every number you will want to re-derive later.
3. Add a template in templates.py (+ a _DERIVED slot builder if the
   sentence needs computed fragments).
4. Add an independent checker (different code path, no import of your
   detector) to tests/test_tactics_crosscheck.py or crosscheck2.py, and
   make the seeded cross-check run it for BOTH colors.
5. Add >=2 positive and >=2 negative FENs, one adversarial case and a
   Black mirror test.
6. Add a re-derivation branch in scripts/verify_claims.py.
7. Extend the registry in tests/test_fact_registry.py — the meta-test
   fails until every item above exists.
8. Add the kind to FACT_ORDER (priority) and, if it can be a danger, to
   DANGER_KINDS.
