# Roadmap — open, implementable items

Status: **planning document — every item below is now built.**  The
A-round (A1–A6) and B1 landed in the P4/P5 master rounds of 2026-12-06
(PROGRESS.md); statuses marked in the tables. Round 1 (B2, B3, CI gates, C1) was built
2026-12-05 per the maintainer's directive (see PROGRESS.md "Round 1");
the maintainer's re-order stands: Round 2 = pipeline fixes, Round 3 =
A1+A2 then A4, A5, A6, A3; B1 last.  The table below keeps the original
analysis; statuses updated where an item landed.

Repo state when compiled: `fba3c40` (2026-12-05). Absence of the
engagement items verified by grep over `teacher/*.py` on that commit.

## A. Engagement / presentation round (new — from
`Hooking-the-Learner_engagement-analysis.docx`)

Presentation-only changes: every sentence still renders an existing verified
Fact; the guards below are what keep the verified-fact contract intact.

| # | Item | Where (verified target) | Verified-fact guard | Size |
|---|------|--------------------------|---------------------|------|
| A1 | ✅ **DONE 2026-12-06** (P4) — **Headline / cold open** — the game summary leads with its single most instructive verified moment (missed mate, walked-into mate, largest eval collapse) instead of neutral counts | `teacher/explain.py` `render()` (game-section summary, line 135) | headline selected only from existing Facts + mate flags; deterministic tie-break, unit-tested | small-medium, highest leverage |
| A2 | ✅ **DONE 2026-12-06** (P4) — **Stakes sentences** — weak-move entries quantify what the engine line costs ("you lose the rook for nothing in 4 moves; level → −3.2") | `teacher/templates.py` fact sentence builders (e.g. `_material_change_extra`, `_mate_threat_extra`) | numbers quoted only from the already-computed `LineEval` / captured material | small |
| A3 | ✅ **DONE 2026-12-06** (P4, audit form) — **Coach tone pass** — every template string scanned; NO shaming wording found (see PROGRESS.md P4), so the voice was already error-normalising and no rewrite was needed | `teacher/templates.py` wording | no new claims; only phrasing; existing template tests updated | small |
| A4 | ✅ **DONE 2026-12-06** (P4) — **Pattern-report arc** — counts open as a narrative ("3 of your 5 losses start the same way: the back-rank pattern") | `teacher/patterns.py` `pattern_report()` (line 67) | every claim still carries its replayable FEN example | small |
| A5 | ✅ **DONE 2026-12-06** (P4) — **Plan cold open** — the day's single teaching idea stated before the item list (today it opens with "training plan (N minutes…)") | `teacher/plan.py` `plan_text()` (line 79) | idea = top verified pattern from the same data | small |
| A6 | ✅ **DONE 2026-12-06** (P4) — **Closing loop + issue body** — review tail and the scheduled issue body lead with the top verified moment as an invitation to run the drill | review render tail; `scripts/scheduled_review.py` body | issue **title stays fixed** (`_upsert_issue` depends on it); body-only change | tiny |

Proposed order if built: A1 → A2 → A3 → A4 → A5 → A6 (each lands green on its own).

## B. Carried over from the previous roadmap

| # | Item | Source | Notes | Size |
|---|------|--------|-------|------|
| B1 | ✅ **DONE 2026-12-06** (P5) — **Static HTML report** — single-file, no-server rendering of review / patterns / plan with board diagrams and verified-fact footnotes | `docs/competitive-analysis.md` line 67: "Remaining gaps … the web/HTML report surface (planned)"; gap plan item 5 | the one remaining planned gap; "a rendering layer, not a new brain"; synergy: A1–A6 feed it directly | large |
| B2 | ✅ **DONE 2026-12-05** — engine identity + schema version in `CacheKey`; pre-schema caches ignored | `PROGRESS.md` line 1250, "Deferred (audit medium)" | committed 2a96476 (round 1); `AnalysisCache.key_for()` requires `engine=`; file format `{schema, entries}` | done |
| B3 | ✅ **DONE 2026-12-05** — thresholds aligned to Lichess 5/10/15 win%-points, source quoted verbatim; distribution before/after pasted in PROGRESS.md | `README.md` "Known limitations" | committed in round 1; guard re-check radius 10→2; best/good stay as teaching tiers below the published line | done |

Previous gap list status (for the record): site import, cross-game verified
pattern report, blunder drills, Lichess-compatible accuracy — **built and
verified** in rounds 7–10 + audit rounds ("four of five gaps closed",
competitive-analysis.md line 46). Open-ended LLM chat stays **deliberately
excluded** (strategy note: our invariant is provable claims; chat is
unprovable text).

## C. CI hygiene (small, decision needed)

| # | Item | Source | Options |
|---|------|--------|---------|
| C1 | ✅ **DONE 2026-12-05** — keep `macos-latest` (macos-13 retired by GitHub December 2025; the "arm64 capacity" theory was never proven and the pin option was wrong), add `timeout-minutes: 30` | maintainer's Round 1 directive | done — ci.yml updated, yaml-parsed and locally verified | done |

## Round rules (unchanged)

Test-first, one item per commit, claims gate applies (new PROGRESS.md claims
cite a run URL or pasted output), NO features smuggled into fix rounds.
Nothing here starts without the maintainer's explicit "build".

---

# Round 7 (opened 2026-12-09): the world's-best-coach roadmap

Maintainer directive: "make our app THE best coach in the entire world",
with a confidence system whose floor is **80%** — anything measured below
it needs an immediate fix until it clears the threshold.  Everything in
this round keeps the repo's founding invariant: **every sentence the
coach says renders a replayable, engine-verified Fact** — the best coach
in the world is first the most HONEST coach in the world; the confidence
system exists to prove that honesty quantitatively, not to decorate it.

## The measurable definition of "best coach in the world"

The title is claimed only when ALL of these hold, each with runner or
pasted evidence:

1. **Claim floor**: >= 80% oracle-audit agreement for EVERY fact kind the
   coach teaches (measured by `scripts/oracle_audit.py`, enforced by the
   confidence system); no kind below the floor stays unfixed.
2. **Coverage**: every imported game fully reviewed (0 unstable-eval
   escalations on the mainline at the published budget is the target;
   escalations are reported, never taught).
3. **Efficacy**: the W10 evidence lab shows repeated-cause rate FALLING
   across a user's corpus after drills (the coach measurably teaches).
4. **Reach**: import from every major source (lichess, chess.com, PGN
   files) with reliable reliability numbers, and a report a stranger can
   open and learn from in one click.
5. **Speed**: a 60-game corpus reviews in minutes, not tens of minutes
   (parallel analysis + incremental review), so coaching is daily-habit
   sized.

## W1 — Confidence & honesty infrastructure (the 80% floor) — FIRST

| # | Item | Target | Verified-fact guard | Size |
|---|------|--------|---------------------|------|
| W1.1 | ✅ **DONE 2026-12-09** — `teacher/confidence.py`: per-fact confidence = min(measured kind-agreement, magnitude band, replayability), threshold 80; pooled Dec-9 audit rates as measured constants with provenance | the floor is real data, not vibes | rates come ONLY from oracle-audit tables (run IDs cited); unmeasured kinds are marked "unmeasured", never invented | medium |
| W1.2 | ✅ **DONE 2026-12-09** — drill-queue enforcement: a drill is eligible only if at least one of its causes clears the floor; below-floor causes are escalated in the queue text, never silently dropped | low-confidence causes never become drills | escalation lines state the measured rate; queue stays deterministic | small |
| W1.3 | ✅ **DONE 2026-12-09** — `teacher confidence` CLI: per-kind table, needs-fix list with fix playbook, exit 1 while any measured kind < 80 | immediate-fix signal | engine-free (pooled constants by default); `--audit audit.json` recomputes from a fresh audit file | small |
| W1.4 | ✅ **DONE 2026-12-09** — nightly enforcement loop: `oracle_audit.py --write-json` + a `teacher confidence --audit` step in nightly.yml so the AUTOMATIC audit fails while any kind < 80 | the scheduled surface enforces the floor | the audit JSON carries the run's own table; confidence recomputes from it | small |
| W1.5 | ✅ **DONE 2026-12-10** — FIXED THE FORK DETECTOR (the first below-threshold finding: 70% pooled, 14/20): the detector claimed forks from geometry alone; now every capturable target must clear a static-exchange gate (WORST defended consequence, `FORK_MIN_SEE_CP = -150`, detector-only, templates untouched) — re-audited 7/8 = **87.5%**, floor cleared (`teacher confidence` exit 0; table in PROGRESS.md S21) | floor cleared by audit | fix is detector-only (templates untouched); audit re-run decides — no self-graded pass | medium |
| W1.6 | ✅ **DONE 2026-12-10** — per-fact confidence in the JSON export (`confidence`: score + floor + component breakdown, null components = unmeasured, null field = no claim; additive within schema v1) + HTML report (Confidence column, escaped breakdown tooltip, below-floor red) | the learner sees how sure the coach is | numbers only from the same components; report escaping unchanged (golden regenerated + schema doc in the same commit) | small |
| W1.7 | ✅ **DONE 2026-12-12 → recalibration CLOSED 2026-12-14** — the hanging claim's CONSEQUENCE is now measured, not counted, and the fix chain ran the full W1.7 contract: the ORIGINAL check was found to measure the wrong direction (S49: the oracle's capture-safety semantics — capture played on a copy, engine answers, the ATTACKER's eval must not collapse — became the gate's definition; `teacher/consequence.py` `gate_hanging_facts`, engine injected, TEACHER_NO_CONSEQUENCE=1 kill-switch), the gate's cost bounded (S49.1: one probe engine per game, thread-timeout, fail-closed on unmeasurable per S50), the gate's measurement made IDENTICAL to the audit's (S49.2: both evals from the same engine at the same depth — the mixed-strength spurious catastrophes gone), then the honest recalibration: raw 40.9% (S49b) lifted by the gate to **135/153 = 88.2% shipped** (S52 constants refresh; CONFIDENCE.md), and the last below-floor kind, trapped, cleared by the same capture-safety gate (S53/W1.8: 6/7 = 85.7%) — ALL FIVE measured kinds >= 80%, `teacher confidence` exits 0 | fresh full-pool audit >= 80% (not pooled) — MET: the S52/S53 recalibration audits, shipped constants above the floor | detector-only (templates untouched); no TOL tuning — honored: the gate is detector-side, the audit's tolerance was NOT tuned, the rates moved because the check was fixed | large |

## W2 — Memory & retention: spaced-repetition drills

| # | Item | Target | Verified-fact guard | Size |
|---|------|--------|---------------------|------|
| W2.1 | ✅ **DONE 2026-12-10** — SM-2-lite retention on drills: interval/ease/streak/due live on the SAME stats entry (`schedule_update`), wired into `_record` (a skip is not a verdict); ladder 1 -> 6 -> interval*ease, miss resets to 1 day and costs one ease step (floor 1.3, cap 365d) | drills return right before forgetting | schedule changes NEVER alter the verified content of a drill (only the four schedule fields; the drill's verified content is untouched — tests pin both) | medium |
| W2.2 | ✅ **DONE 2026-12-10** — `teacher due` (engine-free, default stats drill_stats.json; lists due/overdue/corrupt-due fail-open, skipped-only excluded) + plan integration: with --stats the plan LEADS with the due-drill block (takes the drill slot, total stays 15 minutes) | a daily habit, not a chore | due counts are facts from the stats file (pre-W2.1 entries are overdue by definition; a corrupt due date never hides a position) | small |
| W2.3 | ✅ **DONE 2026-12-10** — repeat-cause detector: `repeat_causes(games, stats)` flags causes recurring across >= 2 DISTINCT games (the minimum gate: a kind in one game is never called a repeat), attaching the drill history the stats file now records (`last_played` + a ten-entry `history` of ISO dates written by `_record` on REAL answers only — a skip is not an answer); the plan's pattern lines quote it: "-- drilled on 2026-12-03 and 2026-12-07: the drill did not hold" (or "held" when every drilled position's last answer was a solve) | the coach remembers | recurrence counts and drill dates replayable from the corpus + stats; undrilled positions claim no history | medium |

## W3 — Opening repertoire trainer

| # | Item | Target | Verified-fact guard | Size |
|---|------|--------|---------------------|------|
| W3.1 | ✅ **DONE 2026-12-10** — repertoire extraction (teacher/repertoire.py + `teacher repertoire <pgn>`): the corpus grouped into the user's NAMED lines (bundled ECO tables; an unnamed line gets an "unnamed line" bucket, never guessed), ranked most-played first, every count citing its games; each line lists the collapse spots — where YOUR eval dropped (the review's weak labels, in book or out: an opening problem is a repertoire problem either way) — each carrying the FEN, the replay movetext up to the collapse, and the published win% delta so every claim replays on the board; user side from --player (headers) or --color, both sides symmetric without them; a line with no collapse says so instead of inventing a problem | train YOUR openings, not generic ones | every "you deviated here" claim replays on the board | large |
| W3.2 | ✅ **DONE 2026-12-10** — deviation drills (teacher/deviations.py + `teacher deviations <pgn>`): the drill fires on the move where YOUR eval collapsed — judged by the ENGINE (the review's weak labels), never by the book; the opening tables only supply context (line name, book plies, the replay movetext up to and including the collapse); a collapse while still IN book is not a deviation (the normal drills cover it); an opening the tables cannot name still fires (book 0, unnamed line); the collapse is the published win% delta ("win% 54.0 -> 21.3 (-32.7)") | deviations judged by engine, not by book | the collapse is the published win% delta | medium |
| W3.3 | ✅ **DONE 2026-12-10** — `teacher opponents` (teacher/opponents.py): recurring opponent setups from the SAME games and the SAME fact rules — first moves (their choice as White), defense names (their choice as Black, bundled ECO tables, unnamed lines skipped not guessed), and where opponents crack (their weak moves' verified causes via entry_causes); every count CITES its games ("- e4 -- 3 game(s) (games 1, 2, 3)"); the minimum-N gate (OPPONENT_MIN_GAMES=3, config) means nothing below it is called a pattern; --player/--color place the opponent (the other side), no flags report BOTH sides symmetrically | prepare for the positions you actually face | counts cite games; no invented trends from thin data (gate pinned by tests: 2 games -> nothing claimed, 3 -> listed) | medium |

## W4 — Endgame technique module (tablebase-verified)

| # | Item | Target | Verified-fact guard | Size |
|---|------|--------|---------------------|------|
| W4.1 | ✅ **DONE 2026-12-10** — Syzygy tablebase as a SECOND oracle (teacher/tablebase.py + `teacher endgame <pgn> --syzygy DIR`): every position with <= 7 men in the reviewed corpus is probed against the local .rtbw/.rtbz files (chess.syzygy, no network); the WDL verdict is compared to the engine's win% in the same categorical language (winning/drawish/losing vs win/draw/loss) and DISAGREEMENTS are published side by side — "the tablebase says win (DTZ 11 plies to zeroing); the engine said win% 50.0 (drawish) -- set up: <FEN>" — so the claim replays on the board; a missing or broken tablebase dir means endgame claims stay engine-only (stated plainly); uncovered material and crowded positions are never probed; test fixtures: KvK/KQvK/KRvK .rtbw + KQvK .rtbz committed under tests/data/syzygy/ | endgame sentences carry absolute truth | a tablebase fact cites the exact position; out-of-tablebase positions never claim | large |
| W4.2 | ✅ **DONE 2026-12-10** — convert/defend drills (teacher/drift.py + `teacher drift <pgn>`): the phase where points are actually won — a decisive eval that DRIFTED is the drill: the winning technique that failed (standing win% >= 90, result not a win) and the draw-necessary defense that held (win% <= 10, result a draw); drift measured by the SAME win% engine as everything else; the drill fires at the FIRST crossing of the user's own moves and carries the crossing position's FEN + the published win% + the final result ("win% 95.0 at 1.Qb3+ (the position was winning) -- the game ended in a draw; replay the technique from: <FEN>"); games with no Result header make no drift claim (skipped and counted); a converted win and a lost position lost anyway fire nothing; user side from --player/--color, both sides symmetric without | teach the phase where points are actually won | drift measured by the same win% engine | medium |

## W5 — Adaptive weekly plan

| # | Item | Target | Verified-fact guard | Size |
|---|------|--------|---------------------|------|
| W5.1 | ✅ **DONE 2026-12-10** — plan evolution (teacher/evolution.py + `teacher goals <pgn>`): weekly goals from the cause-count trends — a week is the ISO week of the game's Date header (undated games EXCLUDED and counted, never guessed); every week gets a goal per verified cause (entry_causes, the shared rules): "cause N -> target by next week" with target = cut in half (GOAL_CUT = 2, config); each goal is GRADED NEXT WEEK from the SAME data (the successor week's count vs the target: achieved / not yet) and carries the full trend history per cause; the last week's goals state "grade it when next week's games are analyzed"; drill solve rates are not stored yet, so goals use cause counts only (stated in the header, never pretended) | the plan adapts or it is not a coach | goal progress computed from stored stats, replayable | medium |
| W5.2 | ✅ **DONE 2026-12-10** — difficulty tiers (teacher/tiers.py + `teacher tiers <pgn>`): the same cause drilled at escalating depth, progression not repetition — tier 1 RECOGNISE (the position after the move, "name the danger"; the verified causes hidden until the answer line), tier 2 EXPLAIN (why was the move a {label}; the answer adds the published win% delta), tier 3 PLAY (the position before the move; the answer is the stored best line BEFORE the move in SAN, house movetext style numbered from the entry's own FEN); every tier renders EXISTING facts (fen_after/fen_before, entry_causes, the classification delta, best_line_before) — no new analysis; a move with no verified cause gets no pack; a move whose best line was not stored renders tier 3 as unavailable, stated | progression, not repetition | tier content all renders existing facts | medium |

## W6 — Report v2: interactive single-file HTML

| # | Item | Target | Verified-fact guard | Size |
|---|------|--------|---------------------|------|
| W6.1 | ✅ **DONE (verified 2026-12-10)** — landed with the interactive report: the per-game step-through board viewer (teacher/reviewboard.py: classification chips, win% graph, best/played arrows, danger marks, coach card whose every sentence is the CLI's own render()) and the Confidence column in the per-move table (fact_confidence, W1.6) | a report you can STUDY in | interaction renders only the stored lines; no new engine calls | medium |
| W6.2 | ✅ **DONE 2026-12-10** — in-browser drill mode (drills_section in teacher/reviewboard.py + drill_prompt/reveal_line extracted into teacher/drill.py as the single source): the report ships the drill ask/reveal loop client-side — exactly build_drills' default selection (blunders), each with the CLI's own prompt line; the client grades legality + the exact stored best move (legal moves embedded as board facts, NOT engine calls; SAN normalized for 0/O and +/#), anything else shows the stored answer for self-grading; the answer key ships in the file BY DESIGN (the reveal is the stored explanation); payload escaped with the viewer's \u003c rule, textContent only, byte-deterministic | the report becomes the trainer | the drill's answer key ships in the file (already offline) | medium |

## W7 — Ingest expansion

| # | Item | Target | Verified-fact guard | Size |
|---|------|--------|---------------------|------|
| W7.1 | ✅ **DONE 2026-12-10** — the chess.com fetch (archives walk, monthly, UA-set) landed earlier; this slice completed the row's contract: retry/backoff inside _get (RETRY_ATTEMPTS=3, exponential RETRY_BACKOFF_S, Retry-After honored and capped at RETRY_AFTER_CAP_S) on 429/5xx and network errors — a non-retryable HTTPError (403 datacenter Cloudflare block, 404) raises immediately because retrying cannot fix it; exhausted retries raise the LAST error, never a swallowed one; the import line counts successes AND skips (duplicates, malformed) | second platform, measured reliability | import success/failure counts pasted like lichess | medium |
| W7.2 | ✅ **DONE 2026-12-10** — `teacher import-file <path>`: a .pgn file or a directory of them (sorted, deterministic), through the SAME dedup + validity rules as the site imports — dedup_pgn/save_pgn_report in import_games.py are the one rule set: a game's identity is (players, date, result, moves), the first occurrence wins, malformed games are dropped and counted, the strict non-empty rule still fails loudly | zero-platform-lock coaching | same dedup + validity rules as site imports | small |

## W8 — Performance: parallel + incremental

| # | Item | Target | Verified-fact guard | Size |
|---|------|--------|---------------------|------|
| W8.1 | ✅ **DONE 2026-12-10** — parallel POSITION analysis: `review_pgn_all(workers=N)` pre-fills the cache — every distinct position analysed once across N engine processes (threads over separate Stockfish subprocesses) — then runs the UNCHANGED serial walk replaying the cache; wired through `review_many` and `teacher review --workers` (composes with the game-level `--jobs`) | 60 games in minutes | byte-identical reviews vs the serial path: given the SAME cache the outputs are byte-identical (property test) AND with a fresh cache a parallel review makes ZERO analysis calls on the caller's engine (prefill-completeness test) | medium |
| W8.2 | ✅ **DONE 2026-12-10** — incremental corpus review: `benchmark_coverage.py --state FILE` keys each game's stored aggregates by sha256(movetext + review time + engine identity); unchanged games are SKIPPED (stats and fallbacks reused from the state), the state is pruned to the current corpus, and the table states `games reviewed` vs `games skipped (unchanged, stats reused)` and `moves reviewed this run` vs `moves total` honestly; missing/corrupt state reviews everything (fail open) | nightly coverage of the FULL corpus inside the cap | coverage table states reviewed vs skipped counts honestly (test: 2-run skip + 1-game-change run, all counts pinned) | medium |

## W9 — Coach voice v2

| # | Item | Target | Verified-fact guard | Size |
|---|------|--------|---------------------|------|
| W9.1 | ✅ **DONE 2026-12-10** — teacher/tone.py: three bands from the SAME measured accuracy the report prints (accuracy.py, Lichess formula; TONE_ENCOURAGE_BELOW=40 / TONE_PRECISION_ABOVE=70, config) — encourage / grow / precision framing lines rendered with the accuracy report's overall line (tone_line quotes the measured number); zero LLM, template-selected; the A3 shame scan re-run as a TEST covering the tone notes AND the whole shared sentence table (KIND_TEMPLATES etc.) | every learner met where they are | bands computed from the same accuracy module; wording scanned for shame (the A3 audit re-run) | small |
| W9.2 | ✅ **DONE 2026-12-10** — SOCRATIC_TEMPLATES keyed by the drill's verified cause, asked BEFORE the reveal via run_session's new prompt_fn hook (one loop, not two — grading, stats and the engine context unchanged); the reveal stays exactly reveal_line (the verified answer); a cause with no honest template renders the plain prompt with the gap STATED, never an invented question; opt-in `teacher drill --socratic` | thinking, not clicking | the reveal is the existing explanation text | small |

## W10 — Evidence lab: prove the coach works

| # | Item | Target | Verified-fact guard | Size |
|---|------|--------|---------------------|------|
| W10.1 | ✅ **DONE 2026-12-10** — teacher/lab.py: the corpus splits on the learner's FIRST DRILL DAY (the earliest date in the stats' W2.3 per-position history) vs the games' PGN Date headers; a weak move REPEATS when its verified cause kind was already seen in an earlier game of the same bucket; the rate is quoted only at n>=5 cause-carrying weak moves (the row's guard), undated games are excluded and counted, never guessed; `teacher lab <pgn> --stats` renders it | the efficacy NUMBER for definition #3 | same-corpus, same-engine comparison; n stated; no claim under n=5 | medium |
| W10.2 | ✅ **DONE 2026-12-10** — `teacher report --stats` embeds the lab as an 'Evidence lab' card (the same <pre> pattern as the accuracy card): the repeat-cause rates, per-kind counts before/after, and one falling-kind sentence ('your hanging misses fell 6 -> 5 since drilling') rendered only when BOTH buckets clear n>=5 and the count actually fell | motivation from truth | counts from the stored stats + corpus only | small |

## Build order (dependency-driven)

W1.5 (fork floor) -> W1.6 -> W2.1 -> W2.2 (the habit loop) -> W8.1/W8.2
(speed enables everything) -> W3/W4 (content depth) -> W6 (surface) ->
W7 (reach) -> W5/W9/W10 (adaptation + proof).  Each item lands green on
its own commit with its claims-gate citation; the round rules above are
unchanged.
