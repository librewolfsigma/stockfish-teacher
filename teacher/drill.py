"""Blunder drills from YOUR reviewed games.

Replay the position right before your mistake, find the engine-approved
improvement yourself, and get the verified explanation when you miss it.
The interactive input/output is injected (reply/say callables) so the
session logic is testable headless and the CLI stays a thin wrapper.

Every drill's "better move" is the engine's own best move from the review
(that is why drilling runs on a reviewed PGN, not raw games).

With stats_path set, results are merged into a small JSON file keyed by
position FEN (solved/asked/skipped counts across sessions), and the
session ends with an all-time summary including your weakest positions.
"""
from __future__ import annotations

import json
import os
from datetime import date, timedelta

import chess
from dataclasses import dataclass

from .classify import line_win_percent
from .config import (DRILL_CHECK_TIME_S, SM2_EASE_INIT, SM2_EASE_MIN,
                     SM2_EASE_STEP, SM2_INTERVAL_SECOND,
                     SM2_INTERVAL_START, SM2_MAX_INTERVAL_DAYS,
                     WIN_PCT_THRESHOLDS)
from .confidence import THRESHOLD, floor_check, kind_rate
from .engine import Engine
from .cache import AnalysisCache
from .explain import ReviewEntry, analyse_cached
from typing import Callable

from .patterns import entry_causes, pattern_counts, weak_moves

QUIT_WORDS = {"q", "quit", "exit"}
SKIP_WORDS = {"s", "skip"}


@dataclass
class Drill:
    """One weak move to replay, plus the engine's improvement."""

    fen_before: str
    san: str
    label: str
    best_san: str | None
    best_uci: str | None
    explanation: str
    move_number: int
    is_black: bool
    best_win_pct: float | None = None  # the best line's win% for the mover
    causes: frozenset[str] = frozenset()  # verified causal kinds (patterns.py)


# --labels accepts these two special values: they select by the review's
# verifiable mate FLAGS instead of by move label (a missed mate is
# usually also a blunder, but the flag is the point worth drilling)
MATE_FLAG_LABELS = ("missed_mate", "walked_into_mate")


def _selected(entry: ReviewEntry, labels: tuple[str, ...]) -> bool:
    if entry.classification.label in labels:
        return True
    if "missed_mate" in labels and entry.classification.missed_mate:
        return True
    if "walked_into_mate" in labels and entry.classification.walked_into_mate:
        return True
    return False


def build_drills(
    entries: list[ReviewEntry],
    labels: tuple[str, ...] = ("blunder",),
) -> list[Drill]:
    """Drills for the weak moves with the requested labels (or mate
    flags), in game order."""
    drills: list[Drill] = []
    for entry in entries:
        if not _selected(entry, labels):
            continue
        if entry.classification.label in ("best", "good"):
            # the engine deemed the played move (eval-)equivalent to best:
            # a "find the better move" drill would contradict itself even
            # when a faster mate existed (it still carries the flag)
            continue
        board = chess.Board(entry.fen_before)
        best = (entry.best_line_before.moves[0]
                if entry.best_line_before and entry.best_line_before.moves
                else None)
        if best is None:
            continue  # nothing to drill towards: the review had no best line
        best_san = board.san(best)
        if best_san == entry.san:
            # the played move was already the engine's choice (it can
            # still carry a mate flag when a faster mate existed) - a
            # "find the better move" drill would be a contradiction
            continue
        try:
            causes = frozenset(entry_causes(entry))
        except (AttributeError, ValueError):
            # an entry whose move cannot be replayed on its own board
            # (malformed input) has no verifiable causes; the drill's
            # label/best/explanation machinery is unaffected (fail-open,
            # same policy as the stats file and the explorer)
            causes = frozenset()
        drills.append(Drill(
            fen_before=entry.fen_before,
            san=entry.san,
            label=entry.classification.label,
            best_san=best_san,
            best_uci=best.uci(),
            explanation=entry.what_happened[0] if entry.what_happened else "",
            move_number=entry.move_number,
            is_black=entry.is_black,
            best_win_pct=entry.classification.win_pct_before,
            causes=causes,
        ))
    return drills


def drill_prompt(drill: Drill, index: int, total: int,
                 context_kind: str | None = None) -> str:
    """The session prompt line -- the single source the CLI session and
    the in-browser drill mode (W6.2) both render."""
    dots = "..." if drill.is_black else "."
    tag = (f" [{context_kind}]"
           if context_kind and context_kind in drill.causes else "")
    return (f"drill {index}/{total}{tag}: your move "
            f"{drill.move_number}{dots} {drill.san} was a {drill.label}")


def reveal_line(drill: Drill) -> str:
    """The stored answer ("Not this one. Better: ...") -- also the
    report's answer key (W6.2); one source, no drift."""
    return (f"Not this one. Better: {drill.best_san} -- "
            f"{drill.explanation}".rstrip())


# W9.2 Socratic templates: one honest question per verified cause,
# asked BEFORE the reveal.  A cause with no template here renders the
# plain drill prompt with the gap stated -- no invented questions.
SOCRATIC_TEMPLATES = {
    "hanging": "which of your pieces was left attacked and undefended?",
    "back_rank": "what was guarding your king's back rank?",
    "fork": "which two of your pieces could the enemy hit at once?",
    "trapped": "which escape square had your piece lost?",
    "mate_threat": "which square was the mating attack closing on?",
    "pin_absolute": "which piece was pinned to something it cannot "
                    "afford to lose?",
    "pin_relative": "which piece was pinned to something it cannot "
                    "afford to lose?",
    "skewer": "which piece was skewered through to the one behind it?",
}


def socratic_prompt(drill: Drill) -> str | None:
    """The Socratic question for this drill's verified causes (the
    first known cause in deterministic order), or None when no honest
    template exists for any of them."""
    for cause in sorted(drill.causes):
        template = SOCRATIC_TEMPLATES.get(cause)
        if template is not None:
            return template
    return None


def run_socratic_session(
    drills: list[Drill],
    reply=input,
    say=print,
    stats_path: str | None = None,
    engine: Engine | None = None,
    cache: AnalysisCache | None = None,
    context: str | None = None,
    context_kind: str | None = None,
) -> str:
    """W9.2: run_session with the prompt leading on a Socratic
    question; the reveal is EXACTLY the same verified answer line as
    the plain session.  Grading, stats and the engine context are
    unchanged (one loop, not two)."""
    def prompt_fn(drill: Drill, index: int, total: int) -> str:
        base = drill_prompt(drill, index, total, context_kind)
        question = socratic_prompt(drill)
        if question is None:
            return f"{base} (no socratic question for this cause)"
        return f"{base} -- {question}"

    return run_session(drills, reply=reply, say=say,
                       stats_path=stats_path, engine=engine,
                       cache=cache, context=context,
                       context_kind=context_kind, prompt_fn=prompt_fn)


def drill_context(drills: list[Drill],
                  games: list[list[ReviewEntry]]) -> tuple[str, str] | None:
    """(kind, one-line context) tying the session to the plan's teaching
    idea, or None.

    The kind is the batch's top verified cause with the SAME deterministic
    ordering plan.top_patterns uses, so the line is true by construction;
    it is returned only when at least one drill exercises that cause --
    nothing is claimed the drills do not carry."""
    counted = pattern_counts(weak_moves(games))
    if not counted:
        return None
    kind, (count, _example) = sorted(
        counted.items(), key=lambda item: (-item[1][0], item[0]))[0]
    sharing = sum(1 for d in drills if kind in d.causes)
    if not sharing:
        return None
    return kind, (f"session context: your top verified cause in this batch "
                  f"is {kind} ({count} weak move(s) share it) -- {sharing} "
                  f"of your {len(drills)} drill(s) exercise it; that is the "
                  f"same teaching idea teacher plan leads with")


def queue_report(games: list[list[ReviewEntry]],
                 labels: tuple[str, ...] = ("missed_mate", "blunder"),
                 limit: int = 5) -> str:
    """The actionable drill queue for a batch: what to replay today.

    Confidence floor (2026-12-09 directive): a drill is eligible only
    when at least one of its MEASURED causes clears the 80% floor;
    below-floor drills are escalated in the text — visible, never
    silently dropped, never drilled."""
    entries = [entry for game in games for entry in game]
    drills = build_drills(entries, labels=labels)
    eligible: list[Drill] = []
    escalated: list[tuple[Drill, frozenset[str]]] = []
    for drill in drills:
        ok, below = floor_check(drill.causes)
        if ok:
            eligible.append(drill)
        else:
            escalated.append((drill, below))
    lines = [f"drill queue: {len(eligible)} actionable position(s) "
             f"(labels: {','.join(labels)}), showing top {min(limit, len(eligible))}"]
    for index, drill in enumerate(eligible[:limit], start=1):
        side = "Black" if drill.is_black else "White"
        lines.append(f"- #{index} [{drill.label}] move {drill.move_number} "
                     f"({side}): played {drill.san}, best {drill.best_san}")
        lines.append(f"  FEN: {drill.fen_before}")
        if drill.explanation:
            lines.append(f"  why: {drill.explanation}")
    if not drills:
        lines.append("- nothing to drill: no weak move with a better engine "
                     "move in this batch")
    if escalated:
        lines.append(f"escalated below the {THRESHOLD}% confidence floor: "
                     f"{len(escalated)} position(s), shown for visibility, "
                     f"never drilled:")
        for drill, below in escalated:
            named = ", ".join(
                f"{kind} {kind_rate(kind):.0f}%" if kind_rate(kind) is not None
                else f"{kind} unmeasured"
                for kind in sorted(below)) or "unmeasured cause(s)"
            lines.append(f"- escalated [{named}] move {drill.move_number}: "
                         f"played {drill.san}, best {drill.best_san}")
    return "\n".join(lines)


def ask_once(drill: Drill, reply_text: str,
             engine: Engine | None = None,
             cache: AnalysisCache | None = None) -> tuple[bool, str]:
    """Check one answer; (correct, feedback).  Unparsable input is a retry,
    not a verdict.  With an engine, a non-best answer is graded by its own
    quick evaluation: an alternative winning move counts as correct."""
    board = chess.Board(drill.fen_before)
    move: chess.Move | None = None
    try:
        move = board.parse_san(reply_text)
    except ValueError:
        try:
            candidate = chess.Move.from_uci(reply_text)
            if board.is_legal(candidate):
                move = candidate
        except ValueError:
            move = None
    if move is None:
        return False, (f"could not parse {reply_text!r} as a legal move in "
                       "this position; enter SAN like Nf3 (or 'skip')")
    if drill.best_uci is None:
        return False, "no engine best move was stored for this drill"
    if move.uci() == drill.best_uci:
        return True, f"Correct -- {drill.best_san} is what the engine prefers."
    if engine is not None and drill.best_win_pct is not None:
        # the candidate differs from the stored best move: a quick eval of
        # the position AFTER it decides (exact-string grading wrongly
        # failed equally winning alternatives -- a second mate in 2, an
        # equally winning trade)
        mover = board.turn
        candidate_san = board.san(move)
        board.push(move)
        after = analyse_cached(engine, cache, board,
                               time_s=DRILL_CHECK_TIME_S)
        try:
            candidate_pct = line_win_percent(after.lines[0], mover)
        except (ZeroDivisionError, ValueError):
            candidate_pct = None
        if candidate_pct is not None \
                and drill.best_win_pct - candidate_pct < WIN_PCT_THRESHOLDS["good"]:
            return True, (f"Correct -- {candidate_san} also stays "
                          f"winning (win chance {candidate_pct:.0f}% vs "
                          f"the best line's {drill.best_win_pct:.0f}%), "
                          "accepted.")
    return False, reveal_line(drill)


def load_stats(path: str) -> dict:
    """The persisted per-position stats; a missing, corrupt or
    wrong-shaped file is an empty book (stats must never break a drill
    session, so "[]"/"null" load as {} too, not as a list)."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def save_stats(stats: dict, path: str) -> int:
    """Write the stats atomically; returns the number of positions."""
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as handle:
        json.dump(stats, handle, indent=1)
    os.replace(tmp_path, path)
    return len(stats)


def _record(stats: dict, drill: Drill, asked: int, solved: bool,
            skipped: bool, today: date | None = None) -> None:
    entry = stats.setdefault(
        drill.fen_before, {"solved": 0, "asked": 0, "skipped": 0})
    entry["asked"] += asked
    entry["solved"] += 1 if solved else 0
    entry["skipped"] += 1 if skipped else 0
    entry["label"] = drill.label
    entry["last"] = ("skipped" if skipped else
                     "solved" if solved else "missed")
    if asked:  # a real answer: the memory records WHEN it happened
        # (W2.3: last_played + the drill-date history the repeat-cause
        # report quotes; skips are not answers and never enter it)
        when = (today or date.today()).isoformat()
        entry["last_played"] = when
        history = entry.setdefault("history", [])
        history.append(when)
        del history[:-10]  # keep the last ten drill dates
    # W2.1: the memory schedule reacts to the verdict (skips do not
    # move it); schedule fields ride on the same entry
    schedule_update(entry, solved, skipped, today=today)


def schedule_update(entry: dict, solved: bool, skipped: bool,
                    today: date | None = None) -> dict:
    """SM-2-lite (W2.1): evolve one stats entry's SCHEDULE fields in
    place -- interval (days), ease, streak and due (ISO date).

    A skip is not a verdict: only real answers move the schedule.  A
    solve climbs the ladder 1 -> 6 -> interval * ease (rounded); a miss
    resets to one day and costs one ease step (floored).  Schedule
    changes never touch a drill's verified content -- the counters and
    label belong to _record; this writes only the four schedule fields."""
    if today is None:
        today = date.today()
    interval = int(entry.get("interval", 0))
    ease = float(entry.get("ease", SM2_EASE_INIT))
    streak = int(entry.get("streak", 0))
    if skipped:
        entry.setdefault("interval", interval)
        entry.setdefault("ease", ease)
        entry.setdefault("streak", streak)
        return entry
    if solved:
        streak += 1
        if interval <= 0:
            interval = SM2_INTERVAL_START
        elif interval < SM2_INTERVAL_SECOND:
            interval = SM2_INTERVAL_SECOND
        else:
            interval = round(interval * ease)
    else:
        streak = 0
        interval = SM2_INTERVAL_START
        ease = max(SM2_EASE_MIN, ease - SM2_EASE_STEP)
    interval = min(interval, SM2_MAX_INTERVAL_DAYS)
    entry["interval"] = interval
    entry["ease"] = round(ease, 2)
    entry["streak"] = streak
    entry["due"] = (today + timedelta(days=interval)).isoformat()
    return entry


def due_fens(stats: dict, today: date | None = None) -> list[str]:
    """The FENs whose schedule says review today or earlier (W2.2),
    oldest first.  Entries from before W2.1 have no due date: they are
    OVERDUE by definition (the schedule never existed for them); a
    corrupt due date fails open to due -- a broken schedule never
    silently hides a position.  Skipped-only entries (never really
    drilled) are not scheduled and not listed."""
    if today is None:
        today = date.today()
    out: list[str] = []
    for fen, entry in stats.items():
        if not entry.get("asked"):
            continue
        due = entry.get("due")
        try:
            is_due = (due is None
                      or date.fromisoformat(str(due)) <= today)
        except ValueError:
            is_due = True
        if is_due:
            out.append(fen)
    return sorted(out, key=lambda f: (str(stats[f].get("due") or ""), f))


def stats_summary(stats: dict) -> str:
    """One-line all-time summary with the weakest positions named."""
    asked = sum(e["asked"] for e in stats.values())
    solved = sum(e["solved"] for e in stats.values())
    rate = (100.0 * solved / asked) if asked else 0.0
    line = (f"all-time: {solved}/{asked} solved ({rate:.0f}%) "
            f"over {len(stats)} drilled positions")
    scored = [(e["solved"] / e["asked"], fen, e) for fen, e in stats.items()
              if e["asked"]]
    if scored:
        weakest = sorted(scored)[:2]
        parts = [f"{fen.split()[0][:24]}... {e['solved']}/{e['asked']}"
                 for _, fen, e in weakest]
        line += "; weakest: " + ", ".join(parts)
    return line


def run_session(
    drills: list[Drill],
    reply=input,
    say=print,
    stats_path: str | None = None,
    engine: Engine | None = None,
    cache: AnalysisCache | None = None,
    context: str | None = None,
    context_kind: str | None = None,
    prompt_fn: Callable[[Drill, int, int], str] | None = None,
) -> str:
    """Run the drills interactively; returns "correct/asked".  With
    stats_path, per-position results are merged into that file and an
    all-time summary is printed at the end.  With context (from
    drill_context), the plan's teaching idea is resurfaced once at
    session start and drills exercising that cause are tagged in their
    prompt line."""
    stats = load_stats(stats_path) if stats_path else {}

    def finish() -> str:
        if stats_path:
            save_stats(stats, stats_path)
            say(stats_summary(stats))
        return f"{correct}/{asked}"

    if not drills:
        say("no drills: no matching weak moves in these games")
        return finish() if stats_path is not None else "0/0"
    if context:
        say(context)
    correct = asked = 0
    for index, drill in enumerate(drills, start=1):
        say(prompt_fn(drill, index, len(drills))
            if prompt_fn is not None
            else drill_prompt(drill, index, len(drills), context_kind))
        say(f"  position (FEN): {drill.fen_before}")
        say("  find the better move (SAN), 'skip' to pass, 'q' to quit:")
        drill_asked = 0
        skipped = False
        solved = False
        while True:
            try:
                text = reply().strip()
            except EOFError:
                # piped input exhausted or Ctrl-D: quit cleanly, keep the
                # stats recorded so far
                text = "q"
            if text.lower() in QUIT_WORDS:
                _record(stats, drill, drill_asked, solved=False, skipped=False)
                return finish()
            if text.lower() in SKIP_WORDS:
                skipped = True
                _record(stats, drill, 0, solved=False, skipped=True)
                break
            drill_asked += 1
            asked += 1
            is_correct, feedback = ask_once(drill, text, engine=engine,
                                            cache=cache)
            say(feedback)
            if is_correct:
                correct += 1
                solved = True
                break
        if not skipped:
            _record(stats, drill, drill_asked, solved, skipped=False)
    return finish()
