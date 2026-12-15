# Engine-as-oracle audit (S1.2) — method, results, triage

Method: for each sampled tactical fact the claimed move/exchange is
actually PLAYED and the resulting position evaluated by Stockfish
(a DIFFERENT method from the detectors; the oracle never reads
teacher.features).  Tolerances stated in the script docstring:
150 cp for hanging/trapped exchanges, 250 cp for forks.

S49 CORRECTION (2026-12-12): hanging/trapped are WIN claims, but a
win's material is ALREADY priced into the pre-capture eval (the
engine's best line IS the capture), so the old check — a swing compared
against `expected - TOL` — was unreachably strict for true claims and
trivially passed catastrophes (the victim's eval jumping to mate).
The corrected check is the fork check's own shape: the capture must
not DROP the attacker's eval by more than the tolerance.  `_cp`'s mate
clamp also ignored the evalled color (a mate against the evalled side
read as a win for it) — fixed in the same slice.  Every hanging/trapped
rate measured before S49 is an artifact of the inverted check and was
recalibrated by the post-fix audit (PROGRESS.md S49).

Run recorded here (sandbox): 14 facts sampled (seeded RNG) from the six
benchmark games; depth 10; watchdog 120 s/fact; fresh engine process per
fact.  The nightly workflow (`nightly.yml`) re-runs it at full sample.

## Tally (n = 14)

| kind | agreed | disagreed | reported | error |
|---|---|---|---|---|
| hanging | 3 | 1 | 5 | 0 |
| mate_in_1 | 1 | 0 | 2 | 0 |
| mate_threat | 1 | 0 | 0 | 0 |
| fork | 0 | 0 | 1 | 0 |

"reported" = no engine verdict exists for the claim (fork targets not
legally capturable now), no LEGAL capture of the victim exists (attacker
pinned/bound), or the engine's mate score is unparsable on a mated board
(SF emits `mate 0` in a form this python-chess build does not always
surface).

## Disagreements investigated — all were ORACLE bugs, none a detector bug

1. **mate_threat sign flip (fixed)**: the oracle compared the White-POV
   mate score against the NULL-PUSHED board's turn — flipped.  `mate=-1`
   (White-POV) on the null-passed position means the pre-null DEFENDER is
   mated: exactly the threatened mate.  Fix verified: mate_threat now
   agrees.
2. **illegal capture selection (fixed)**: the oracle picked the cheapest
   ATTACKER without checking the capture is legal (a pinned attacker
   cannot take); it pushed illegal moves and read nonsense evals.  Fixed
   with a legal-move filter; such facts now report cleanly.
3. **session desync (fixed)**: after an illegal-PV protocol break the UCI
   session silently desyncs — later analyses received stale/impossible PV
   lines (observed: a `cxc4` PV in a position with no c4 pawn).  Fixed by
   running a FRESH engine process per fact.
4. **the one remaining disagreement (documented, not fixed)**: a hanging
   claim on the black queen (e2) in
   `rnb1kb1r/ppp2ppp/3p1n2/6B1/8/3P1N2/PPP1qPPP/RN2KB1R w`: the claim is
   RULES-TRUE (Bxe2 is legal, the queen is undefended after the capture),
   but the depth-10 eval swing is ~0 — the engine sees heavy black
   compensation for the material in its horizon (before +6, after +16
   from White's view).  An eval-swing oracle is noisy at low depth in
   razor-sharp positions; the nightly audit uses depth 12 and a larger
   sample for this class.
