# JSON schema — `teacher review --format json` and `teacher summary --format json`

Stable, versioned output for scripts and dashboards.  The top-level
`schema_version` field is the contract:

- **schema_version 1** (current).  Additive fields may appear within a
  version; consumers MUST ignore unknown keys.  Breaking changes bump
  the version and are listed here.
- Numbers are rounded to 1 decimal place (win percentages, accuracy).
- `dumps` output is sorted-key JSON with 1-space indent, so byte-identical
  input produces byte-identical output (golden-file tested in
  tests/test_json_output.py).

## review --format json

```json
{
 "schema_version": 1,
 "command": "review",
 "games": [
  {
   "index": 1,
   "accuracy": 91.4,
   "moves": [
    {
     "move_number": 3,
     "san": "Qh5",
     "mover": "white",
     "fen_before": "...",
     "fen_after": "...",
     "label": "inaccuracy",
     "win_pct_before": 53.0,
     "win_pct_after": 47.0,
     "loss": 6.0,
     "missed_mate": false,
     "walked_into_mate": false,
     "confidence": {
      "score": 80,
      "floor": 80,
      "components": {
       "kind:hanging": 82,
       "magnitude": 80,
       "replayable": 100,
       "kind:pin_absolute": null
      }
     },
     "escalated": false,
     "what_happened": ["...verified facts, one string each..."],
     "why_it_matters": "after 3...g6 your win chance falls from 53% to 47%",
     "better": "Nf3 because it develops the knight from g1",
     "facts": [
      {
       "kind": "hanging",
       "side": "black",
       "squares": ["f7"],
       "data": {"square": "f7", "...": "detector-specific slots"}
      }
     ]
    }
   ]
  }
 ]
}
```

- `label`: one of `best | good | inaccuracy | mistake | blunder`.
- `facts[].kind`: the Fact registry (see docs/ARCHITECTURE.md); `side` is
  the DANGER/OPPORTUNITY convention side, `squares` are algebraic names,
  `data` is the detector's slot dictionary (verbatim, no normalization).
- `escalated`: the instability guard re-checked this move at a deeper
  time budget.
- `confidence`: the measured claim quality for this weak move (W1.6,
  the 80% floor — see docs/CONFIDENCE.md).  `score` is the weakest of
  the measured `components` (a component that does not apply — e.g. an
  unmeasured fact kind — serializes as `null` and is never claimed as
  measured); `confidence` itself is `null` when the move carries no
  teaching claim (best/good without mate flags).  Additive within
  schema version 1.
- `why_it_matters`/`better` may be null (never invented when the engine
  has nothing verified to say).

## summary --format json

```json
{
 "schema_version": 1,
 "command": "summary",
 "games": 3,
 "moves": 84,
 "labels": {"best": 41, "good": 30, "inaccuracy": 8, "mistake": 4,
            "blunder": 1},
 "accuracy_per_game": [91.4, 88.0, 93.2],
 "accuracy_overall": 90.9,
 "text": "the same text the plain-text summary prints"
}
```

`labels` contains only labels that occurred (absent key = zero).
