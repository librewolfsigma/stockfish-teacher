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

## AFTER (all eight structure detectors) — HISTORICAL RECORD, INVALID for conclusions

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

## BEFORE (structure detectors off) — HISTORICAL RECORD, INVALID for conclusions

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

RETRACTED as performance evidence (owner-accepted retraction, 2026-12-07)
— the three distinctions, kept separate:

1. **Observed result:** the 60-game pair WAS measured — generic-fallback
   rate 29.2% (structure OFF) -> 27.4% (structure ON).  Both tables above
   stay in the file verbatim as the historical record; the numbers are
   NOT erased.
2. **Evidence quality:** the comparison is NOISE-CONTAMINATED.  The
   engine's search is time-bounded, so labels are not bit-identical
   between runs (weak-move totals moved 780 -> 787 on identical engine
   settings), and single-run rates carry roughly +/-3-4 points.
3. **Conclusion:** NO reliable performance change can be inferred from
   that pair.  Neither 29.2% nor 27.4% may be quoted anywhere else as
   evidence of a real change.

The clean measurement is the SAME-TREE toggle pair (TEACHER_NO_STRUCTURE=1 vs 0,
15 games, identical engine inputs within the pair):

| metric | structure OFF | structure ON |
|---|---|---|
| weak moves | 128 | 125 |
| weak moves with >=1 verified cause | 112 (88%) | 113 (90%) |
| Better generic-fallback rate | 29.7% | **24.0%** |

One paired sample: the structure layer cuts the generic-fallback rate by
about 6 points and lifts the verified-cause fraction by 2 (directionally
consistent with the 60-game pair, but treat the magnitude as +/- noise
until the nightly job averages several pairs).  The <= 15% fallback
target is still NOT met.

The fallback dump had a second defect, now fixed: it clustered the
PLAYED move while the generic fallback explains the ENGINE's move
(`scripts/benchmark_coverage.py` parses best_san out of the rendered
Better line since this revision).  With the corrected clustering, the
fallback MIX changed shape (36 fallback blocks, one ON run):
quiet_pawn_move 14, retreat 9, king_move 6, trade_capture 4,
repositioning 3 (was 36% of the mix before the S7 work — now the
SMALLEST bucket at ~8%; the residual is rook-to-flank/queen-regroup
moves like Ra4/R3c4/Qd7).  The three new static benefit kinds
(knight_outpost, centralization, rook_to_open_file) plus
development/mobility_gain convert the majority of quiet piece
maneuvers; the remaining buckets (quiet pawn moves, retreats) are the
new top of the fallback mix and stay open work in docs/KNOWN_LIMITS.md.

## Stratified corpus benchmark (Fix-7, verdict item 5)

24 corpus games (8 per Elo tier: beginner <1500, intermediate 1500-2200,
master >=2200), spread across each tier's length distribution so openings
AND endgames are exercised; 1543 plies.  Reproduce deterministically:

```bash
STOCKFISH_PATH=... python scripts/benchmark_stratified.py --per-tier 8 \
    --time-s 0.2
```

| metric | value |
|---|---|
| plies | 1543 across 24 games (8 per tier) |
| phases (plies) | opening 288 / middlegame 978 / endgame 277 |
| top detectors on the ENGINE'S best move | mobility_gain 268 (17.4%), development 163 (10.6%), rook_open_file 94 (6.1%), pawn_lever 78 (5.1%) |
| rare detectors | passed_pawn_push 32 (2.1%), castling 29 (1.9%), king_activity 20 (1.3%), promotion 4 (0.3%), outpost 3 (0.2%) |
| full-block Better reasons | positional 52 (24.9%), tactical 101 (48.3%), fallback 56 (26.8%) -- largest-remainder, sums to exactly 100.0 |
| firing by phase | opening 43%, middlegame 40%, endgame 27% of plies have >=1 fact |

Honest reading: this is a CURRENT-STATE rate on a broader, stratified
sample -- NOT a before/after claim (the A/B caveats above still apply);
the fallback rate lands in the same 24-29% band the same-tree pair
measured.  The breadth settles the FREQUENCY question the 8-game
benchmark could not: outpost (0.2%) and king_activity (1.3%) are rare in
real corpus play, while mobility_gain, development and rook_open_file do
most of the positional explaining.  Explanation QUALITY (is the sentence
accurate and useful to a human?) still needs human labels -- the
reviewed case file (tests/reviewed_positional_cases.json) is the seed of
that benchmark, not its replacement.
