#!/usr/bin/env python3
"""S35/S36 patch: W9.1 tone bands + W9.2 Socratic drill prompts.

Patches (surgical, idempotent-guarded):
  teacher/config.py        -- TONE_ENCOURAGE_BELOW / TONE_PRECISION_ABOVE
  teacher/tone.py          -- NEW: bands, notes, shame-word list
  teacher/accuracy.py      -- accuracy_report carries the tone line
  teacher/drill.py         -- socratic_prompt + run_session prompt_fn +
                              run_socratic_session
  teacher/cli.py           -- drill --socratic flag + session branch
"""
import pathlib

ROOT = pathlib.Path("/home/z/my-project")


def patch(path: str, old: str, new: str, label: str) -> None:
    p = ROOT / path
    text = p.read_text()
    if new in text:
        print(f"  {label}: already applied")
        return
    assert old in text, f"{label}: anchor not found in {path}"
    p.write_text(text.replace(old, new, 1))
    print(f"  {label}: OK")


# --- config.py -------------------------------------------------------
patch("teacher/config.py",
      "# W7.1 measured reliability:",
      """# W9.1 adaptive tone: the coach voice adapts to the learner's
# MEASURED accuracy (accuracy.py, Lichess formula).  Below the low
# bound the framing leads with encouragement; above the high bound it
# leads with precision; between, concrete next steps.
TONE_ENCOURAGE_BELOW = 40.0
TONE_PRECISION_ABOVE = 70.0

# W7.1 measured reliability:""",
      "config tone constants")

# --- tone.py (new) ---------------------------------------------------
tone = ROOT / "teacher" / "tone.py"
if not tone.exists():
    tone.write_text('''"""W9.1 adaptive tone: bands from the MEASURED accuracy.

The band is computed from the same accuracy module that renders the
accuracy report (accuracy.py, Lichess formula) -- never from a
separate estimate.  Three bands: below TONE_ENCOURAGE_BELOW the
framing leads with encouragement; at/above TONE_PRECISION_ABOVE it
leads with precision; between, concrete next steps.

SHAME_WORDS is the A3 wording audit, re-run as a TEST: every
learner-facing template (the tone notes AND the shared sentence
table in templates.py) is scanned for these words, so a wording
regression fails CI instead of reaching a learner.
"""
from __future__ import annotations

from .config import TONE_ENCOURAGE_BELOW, TONE_PRECISION_ABOVE

BANDS = ("encourage", "grow", "precision")

SHAME_WORDS = (
    "shame", "stupid", "idiot", "awful", "terrible", "hopeless",
    "careless", "lazy", "garbage", "embarrassing", "useless", "dumb",
)


def tone_band(accuracy: float) -> str:
    """encourage / grow / precision from the measured accuracy."""
    if accuracy < TONE_ENCOURAGE_BELOW:
        return "encourage"
    if accuracy >= TONE_PRECISION_ABOVE:
        return "precision"
    return "grow"


TONE_NOTES = {
    "encourage": "tone: encourage -- encouragement-first framing; "
                 "the moves you get right already show the pattern",
    "grow": "tone: grow -- concrete next steps first",
    "precision": "tone: precision -- precision framing; the numbers "
                 "carry the coaching",
}


def tone_note(band: str) -> str:
    """The band's framing line (no numbers; see tone_line)."""
    return TONE_NOTES[band]


def tone_line(accuracy: float) -> str:
    """The framing line with the measured accuracy quoted on it."""
    return f"{tone_note(tone_band(accuracy))} (accuracy {accuracy:.1f})"
''')
    print("  tone.py: written")

# --- accuracy.py -----------------------------------------------------
patch("teacher/accuracy.py",
      """    if scored:
        lines.append(f"  overall: {sum(scored) / len(scored):.1f}%")
    else:
        lines.append("  overall: no moves to score")
    return "\\n".join(lines)""",
      """    if scored:
        overall = sum(scored) / len(scored)
        lines.append(f"  overall: {overall:.1f}%")
        # W9.1: the band comes from THIS module's measured accuracy --
        # one number, one formula, no separate estimate
        lines.append(f"  {tone_line(overall)}")
    else:
        lines.append("  overall: no moves to score")
    return "\\n".join(lines)""",
      "accuracy_report tone line")
patch("teacher/accuracy.py",
      "from .explain import ReviewEntry",
      "from .explain import ReviewEntry\nfrom .tone import tone_line",
      "accuracy imports tone",
      )

# --- drill.py --------------------------------------------------------
patch("teacher/drill.py",
      '''def drill_context(drills: list[Drill],''',
      '''# W9.2 Socratic templates: one honest question per verified cause,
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


def drill_context(drills: list[Drill],''',
      "drill socratic templates + session")

patch("teacher/drill.py",
      """    context: str | None = None,
    context_kind: str | None = None,
) -> str:
    \"\"\"Run the drills interactively; returns "correct/asked".  With""",
      """    context: str | None = None,
    context_kind: str | None = None,
    prompt_fn: Callable[[Drill, int, int], str] | None = None,
) -> str:
    \"\"\"Run the drills interactively; returns "correct/asked".  With""",
      "run_session prompt_fn param")

patch("teacher/drill.py",
      """        say(drill_prompt(drill, index, len(drills), context_kind))""",
      """        say(prompt_fn(drill, index, len(drills))
            if prompt_fn is not None
            else drill_prompt(drill, index, len(drills), context_kind))""",
      "run_session prompt render")

patch("teacher/drill.py",
      "from .patterns import entry_causes, pattern_counts, weak_moves",
      """from typing import Callable

from .patterns import entry_causes, pattern_counts, weak_moves""",
      "drill Callable import")

# --- cli.py ----------------------------------------------------------
patch("teacher/cli.py",
      "load_stats, queue_report, run_session)",
      "load_stats, queue_report, run_socratic_session, run_session)",
      "cli imports run_socratic_session")

patch("teacher/cli.py",
      """        run_session(drills, stats_path=args.stats, engine=engine,
                    cache=cache,
                    context=context[1] if context else None,
                    context_kind=context[0] if context else None)""",
      """        # W9.2: --socratic leads each prompt with the cause's
        # question; the reveal and the grading are unchanged
        (run_socratic_session if args.socratic else run_session)(
            drills, stats_path=args.stats, engine=engine,
            cache=cache,
            context=context[1] if context else None,
            context_kind=context[0] if context else None)""",
      "cmd_drill socratic branch")

patch("teacher/cli.py",
      '''    p.add_argument("--stats", default=None, metavar="FILE",
                   help="persist solve rates per position and print an "
                        "all-time summary (e.g. drill_stats.json)")
    _add_review_time(p)
    _add_side_filters(p)
    p.set_defaults(func=cmd_drill)''',
      '''    p.add_argument("--stats", default=None, metavar="FILE",
                   help="persist solve rates per position and print an "
                        "all-time summary (e.g. drill_stats.json)")
    p.add_argument("--socratic", action="store_true",
                   help="lead each prompt with the cause's Socratic "
                        "question; the reveal stays the verified answer")
    _add_review_time(p)
    _add_side_filters(p)
    p.set_defaults(func=cmd_drill)''',
      "drill parser --socratic")

print("all patches applied")
