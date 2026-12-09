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
