# Real-game coverage benchmark — before/after the S3 structure detectors

Run per the S2.2 spec: 60 games from the committed 120-game Lichess
corpus (`tests/data/real_games.pgn`), 0.2 s per position, instability
guard ON, A/B on the identical tree with only the structure detectors
toggled (`TEACHER_NO_STRUCTURE=1` = BEFORE).  Reproduce with:

```bash
TEACHER_NO_STRUCTURE=1 python scripts/benchmark_coverage.py --games 60 \
    --dump /tmp/fb_before.json
python scripts/benchmark_coverage.py --games 60 --dump /tmp/fb_after.json
```

## AFTER (all eight structure detectors)

| metric | value |
|---|---|
| games reviewed | 60 |
| moves reviewed | 4024 |
| best / good | 2838 / 399 |
| inaccuracy | 450 |
| mistake | 113 |
| blunder | 224 |
| weak moves | 787 |
| weak moves with >=1 verified cause | 731 (93% of weak) |
| Better generic-fallback rate | 27.4% of weak moves |
| avg seconds per game | 32.2s (at 0.2s/position) |
| unstable-eval escalations | 167 |

## BEFORE (structure detectors off)

| metric | value |
|---|---|
| games reviewed | 60 |
| moves reviewed | 4024 |
| best / good | 2828 / 416 |
| inaccuracy | 437 |
| mistake | 122 |
| blunder | 221 |
| weak moves | 780 |
| weak moves with >=1 verified cause | 718 (92% of weak) |
| Better generic-fallback rate | 29.2% of weak moves |
| avg seconds per game | 31.3s (at 0.2s/position) |
| unstable-eval escalations | 161 |

## Honest reading

The fallback rate dropped 29.2% -> 27.4% (228 -> 216 fallback weak-move
blocks on the identical corpus) and the verified-cause fraction rose
92% -> 93%.  That is a REAL but MODEST improvement — the fallback target
of <= 15% is NOT met yet.  The remaining fallbacks cluster as
repositioning 36%, quiet pawn moves 28%, trades 11%, rook lifts 10%,
retreats 10%, king moves 7% (228 before-fallbacks,
`scripts/cluster_fallbacks.py`); the eight S3 structure detectors cover
the trade and pawn-structure slices, and explaining general
repositioning in verified, non-generic terms remains open work (tracked
in docs/KNOWN_LIMITS.md).
