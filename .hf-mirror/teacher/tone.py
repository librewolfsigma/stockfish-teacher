"""W9.1 adaptive tone: bands from the MEASURED accuracy.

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
