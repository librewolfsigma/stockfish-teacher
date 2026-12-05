# Roadmap — open, implementable items

Status: **planning only — nothing built.** Per the maintainer's instruction,
no item below is implemented until explicitly told to "build". Each item is
independently shippable, test-first, and covered by the existing claims gate.

Repo state when compiled: `fba3c40` (2026-12-05). Absence of the
engagement items verified by grep over `teacher/*.py` on that commit.

## A. Engagement / presentation round (new — from
`Hooking-the-Learner_engagement-analysis.docx`)

Presentation-only changes: every sentence still renders an existing verified
Fact; the guards below are what keep the verified-fact contract intact.

| # | Item | Where (verified target) | Verified-fact guard | Size |
|---|------|--------------------------|---------------------|------|
| A1 | **Headline / cold open** — the game summary leads with its single most instructive verified moment (missed mate, walked-into mate, largest eval collapse) instead of neutral counts | `teacher/explain.py` `render()` (game-section summary, line 135) | headline selected only from existing Facts + mate flags; deterministic tie-break, unit-tested | small-medium, highest leverage |
| A2 | **Stakes sentences** — weak-move entries quantify what the engine line costs ("you lose the rook for nothing in 4 moves; level → −3.2") | `teacher/templates.py` fact sentence builders (e.g. `_material_change_extra`, `_mate_threat_extra`) | numbers quoted only from the already-computed `LineEval` / captured material | small |
| A3 | **Coach tone pass** — error-normalising voice ("everyone hangs pieces; here is the guard"), one idea per entry, no shame wording | `teacher/templates.py` wording | no new claims; only phrasing; existing template tests updated | small |
| A4 | **Pattern-report arc** — counts open as a narrative ("3 of your 5 losses start the same way: the back-rank pattern") | `teacher/patterns.py` `pattern_report()` (line 67) | every claim still carries its replayable FEN example | small |
| A5 | **Plan cold open** — the day's single teaching idea stated before the item list (today it opens with "training plan (N minutes…)") | `teacher/plan.py` `plan_text()` (line 79) | idea = top verified pattern from the same data | small |
| A6 | **Closing loop + issue body** — review tail and the scheduled issue body lead with the top verified moment as an invitation to run the drill | review render tail; `scripts/scheduled_review.py` body | issue **title stays fixed** (`_upsert_issue` depends on it); body-only change | tiny |

Proposed order if built: A1 → A2 → A3 → A4 → A5 → A6 (each lands green on its own).

## B. Carried over from the previous roadmap

| # | Item | Source | Notes | Size |
|---|------|--------|-------|------|
| B1 | **Static HTML report** — single-file, no-server rendering of review / patterns / plan with board diagrams and verified-fact footnotes | `docs/competitive-analysis.md` line 67: "Remaining gaps … the web/HTML report surface (planned)"; gap plan item 5 | the one remaining planned gap; "a rendering layer, not a new brain"; synergy: A1–A6 feed it directly | large |
| B2 | **Engine version in `CacheKey`** | `PROGRESS.md` line 1250, "Deferred (audit medium)" | changes the persisted cache format; needs invalidation/migration decision + its own test round | small-medium, touching |
| B3 | **Label-threshold tuning study** — win% cutoffs (5/10/20/30) are documented placeholders, stricter than Lichess 5/10/15 | `README.md` "Known limitations" | distribution study over seeded games, then a documented decision: keep-stricter (current stance) or align with Lichess | medium |

Previous gap list status (for the record): site import, cross-game verified
pattern report, blunder drills, Lichess-compatible accuracy — **built and
verified** in rounds 7–10 + audit rounds ("four of five gaps closed",
competitive-analysis.md line 46). Open-ended LLM chat stays **deliberately
excluded** (strategy note: our invariant is provable claims; chat is
unprovable text).

## C. CI hygiene (small, decision needed)

| # | Item | Source | Options |
|---|------|--------|---------|
| C1 | **macOS job vs GitHub arm64 runner capacity** | `PROGRESS.md` line 592 + CI #12: macos fails on runner acquisition / arm64 capacity — **infrastructure, not our code** (this corrects an earlier note that called it a "casing defect"; the casing bug was the long-fixed Windows `shutil.which()` issue) | pin a more available label (e.g. `macos-13`), add a rerun/continue-on-error policy, or accept and document — maintainer's call |

## Round rules (unchanged)

Test-first, one item per commit, claims gate applies (new PROGRESS.md claims
cite a run URL or pasted output), NO features smuggled into fix rounds.
Nothing here starts without the maintainer's explicit "build".
