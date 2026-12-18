"""Global configuration for the Stockfish teacher.

Everything a user may want to tune lives here: how to find the Stockfish
binary, default engine limits, and the win%-loss thresholds used to label
moves.  Since round 1 (item B3) the weak-move thresholds are Lichess-
aligned (3 / 5 / 10 / 15 win%-points); the split inside the "best/good"
band (3 vs 5) is the one remaining arbitrary boundary.
"""
from __future__ import annotations

import os
import shutil

STOCKFISH_DOWNLOAD_URL = "https://stockfishchess.org/download/"

# --- Maia weights integrity ---
# sha256 of the official CSSLab/maia-chess v1.0 release files (the same
# files scripts/download_maia.sh fetches); scripts/download_maia.sh and
# teacher.maia.verify_maia_weights both check against this table so a
# corrupted or swapped download fails loudly instead of breaking lc0.
MAIA_WEIGHTS_SHA256: dict[int, str] = {
    1100: "e1cf1cd0c96b8a4fa6a275f4b9fd54ed1ffebf9fe44641b9fceded310e9619c4",
    1200: "ead4ba953f233ae732999ebc1e2b675378148527ebcfad2f0acbc5e4c224d98e",
    1300: "36195f87bf4761834baa0bf87472b18509a7261a9d7d6f1a8443261369a733f2",
    1400: "d5353ea6766356dad2d28920c6692f37a5f30963767f1a3105d33b4d0af011e8",
    1500: "35ab6f20421d59e1df3b17c5a5016947af4c6761368ef84044a9a9c7619a9a00",
    1600: "d2c9e5948581acf4b9fc0b1e720c5dc0fe64ce80cfc4a239d3f8a42e1176c876",
    1700: "d277eacd792d340a30abb464dc65127254e65cac57abca17facc469889b96478",
    1800: "0031ad7c4256b1fd09fbebd28418d644d68b26cd2a45df4967ccf5c7ec9c4965",
    1900: "e2f565f42d7cd9f122557e6dc4eb84e5bbaedceda1d404dc485d3611c7c97a12",
}

# --- engine defaults (the analysis engine is NEVER weakened) ---
DEFAULT_THREADS = 2
DEFAULT_HASH_MB = 256

# --- analysis limits ---
REVIEW_TIME_S = 0.4   # per position in full-game review (spec: 0.3-0.5 s)
DEEP_TIME_S = 3.0     # single-question mode (why-not / threats / hints)
DEEP_MULTI_PV = 3
# W8 taxonomy round: the review analyses at MultiPV=2 -- the second
# line is the context for chess.com's Great ("the only good move"),
# Forced ("the only reasonable move") and Tricky ("leaves the other
# player with a difficult decision").  Same search budget; the best
# line is unchanged, the second line is new information.
REVIEW_MULTI_PV = 2
PLAY_TIME_S = 0.5     # opponent thinking time in play mode
HINT_TIME_S = 1.5     # level-3 hint reveals the engine's move
DRILL_CHECK_TIME_S = 1.0  # quick eval of a drill answer that is not the
                      # stored best move: accepts alternatives that stay
                      # inside the "good" band (drop < LABELS["good"])

# --- W2.1 spaced repetition (SM-2-lite, teacher/drill.py schedule_update) ---
# The standard SM-2 defaults, lite: one ease step per miss, a 1-6-N ladder
# for consecutive solves.  These shape WHEN a drill returns; they never
# touch a drill's verified content (label/best move/explanation).
SM2_EASE_INIT = 2.5
SM2_EASE_MIN = 1.3        # ease floor (standard SM-2)
SM2_EASE_STEP = 0.2       # ease lost per missed answer
SM2_INTERVAL_START = 1    # first solve: review tomorrow
SM2_INTERVAL_SECOND = 6   # second consecutive solve: six days
SM2_MAX_INTERVAL_DAYS = 365

# --- W3.3 opponent-model notes (teacher/opponents.py) ------------------------
# No invented trends from thin data: a setup or a weak-cause pattern is
# only claimed when it appears in at least this many DISTINCT games.
# W4.2 convert/defend drills: "decisive" for the drift check.  A win
# the review scored at/above CONVERT_WIN_PCT that did not end in a win
# drifted; a position at/below DEFEND_WIN_PCT that still drew held.
CONVERT_WIN_PCT = 90.0
DEFEND_WIN_PCT = 10.0

# W9.1 adaptive tone: the coach voice adapts to the learner's
# MEASURED accuracy (accuracy.py, Lichess formula).  Below the low
# bound the framing leads with encouragement; above the high bound it
# leads with precision; between, concrete next steps.
TONE_ENCOURAGE_BELOW = 40.0
TONE_PRECISION_ABOVE = 70.0

# W7.1 measured reliability: the import HTTP layer retries transient
# failures (429/5xx/network) with exponential backoff; Retry-After is
# honored and capped (a server asking for an hour gets the cap, not
# a hung process).
RETRY_ATTEMPTS = 3
RETRY_BACKOFF_S = 1.0
RETRY_AFTER_CAP_S = 30.0

# W5.1 plan evolution: the weekly goal target is "cut the cause count
# in half" -- GOAL_CUT is the divisor (2 = halve, rounded down; a
# single occurrence targets 0).
GOAL_CUT = 2

OPPONENT_MIN_GAMES = 3

# --- adaptive analysis time (opt-in, experimental) ---------------------------
# When enabled (review_pgn(..., adaptive=True) or `review --adaptive`),
# tactically loaded positions get ADAPTIVE_TIME_MULTIPLIER times the review
# time -- that is where a shallow search is most dangerous.  Default OFF:
# the hand-adjudicated review benchmark was measured at the fixed review
# time, and multithreaded Stockfish at a fixed wall time is not perfectly
# reproducible anyway.
ADAPTIVE_TIME_MULTIPLIER = 3.0

# --- classification thresholds: win%-points lost by the mover ---
# Aligned (round 1, item B3) with Lichess's published judgement cutoffs:
#   lichess-org/lila modules/tree/src/main/Advice.scala:
#     winningChanceJudgements = List(
#       .3 -> Advice.Judgement.Blunder,
#       .2 -> Advice.Judgement.Mistake,
#       .1 -> Advice.Judgement.Inaccuracy)
# on the [-1,1] winning-chances scale (sister project scalachess
# core/.../eval.scala).  win% = (1 + chances) / 2, so 0.1/0.2/0.3 chance
# drops are 5/10/15 points on the 0-100 win% scale used here:
#   inaccuracy >= 5, mistake >= 10, blunder >= 15 win%-points.
# The two tiers BELOW the published inaccuracy line ("best", "good") are
# this project's teaching vocabulary, not Lichess's; the split at 3 win%
# is the one remaining arbitrary boundary (moves losing less than 5 win%
# can never be an inaccuracy, so they are never drill candidates).
# best < best_cutoff <= good < good_cutoff <= inaccuracy < ...
WIN_PCT_THRESHOLDS = {
    "best": 1.0,        # effectively the engine's own move
    "excellent": 3.0,   # near-best: chess.com's Excellent (the old
                        # "best" noise band, re-badged W8)
    "good": 5.0,        # below Lichess's inaccuracy line
    "inaccuracy": 10.0,
    "mistake": 15.0,
    # 15 or more => "blunder" (Lichess's published line)
}

# --- W8 taxonomy overlays (chess.com Game Review alignment) -------------------
# chess.com's published definitions are prose (Brilliant = "a great
# move that involves a sacrifice", Great = "the only good move",
# Forced = "the only reasonable move", Miss = "you missed a win",
# Tricky (Dec 2026) = "a good move or an inaccuracy that leaves the
# other player with a difficult decision"); their exact numeric
# thresholds are proprietary.  These are THIS project's teaching
# vocabulary, documented and pinned by tests/test_taxonomy.py:
GREAT_MARGIN_WIN_PCT = 8.0     # 2nd-best ≥ this much worse => Great
                               # (a RELATIVE gap: great credits the
                               # only-clearly-best move; measured 0.3%
                               # on the real corpus -- stays rare)
FORCED_ALTERNATIVE_WIN_PCT = 35.0
                               # Forced = one legal move, OR every
                               # alternative leaves the mover CLEARLY
                               # LOSING (≤ this) while the played move
                               # holds (>= FORCED_PLAYED_FLOOR) and is
                               # meaningfully better (>=
                               # GREAT_MARGIN): the forced-recapture /
                               # only-saving-move shape.  Relative
                               # dominance alone (cut 1: 9.3% of real
                               # corpus plies) or absolute alternatives
                               # alone (cut 2: 22.8% -- on LOST
                               # positions every alternative "loses")
                               # both over-fire; the three together
                               # are chess.com's "only reasonable
                               # move".
FORCED_PLAYED_FLOOR = 45.0
                               # the played move must actually HOLD
                               # the balance to be Forced (>= this
                               # win%): cut 2's 22.8% came from firing
                               # on losing positions' every move.
BRILLIANT_OFFER_MIN_CP = 100.0
                               # W8.1 (second cut): Brilliant needs the
                               # MOVE to newly OFFER material -- the
                               # opponent's best static exchange gain
                               # increases by ≥ this across the played
                               # move (the SEE swap algorithm).  The
                               # first cut (SEE-delta ≥ 300) fired
                               # 2.2% (routine winning captures count
                               # as "offers"); the second cut (net
                               # deficit alone) fired 7.2% -- in LOST
                               # positions the opponent's PV wins more
                               # material regardless of the move.
                               # OFFER (newly capturable) AND STICK
                               # (the deficit below) together are the
                               # sacrifice shape.
BRILLIANT_MIN_DEFICIT_CP = 100
                               # the offer must STICK: the mover is
                               # still down ≥ this much net material
                               # after the opponent's best reply
                               # sequence (walked along the after-PV).
                               # A capture that regains its material
                               # inside the PV has no deficit.
MISS_WIN_FLOOR = 60.0          # mover clearly winning before ...
MISS_AFTER_CEILING = 50.0      # ... and no longer winning after ...
MISS_AFTER_FLOOR = 40.0        # ... but not clearly WORSE (below
                               # this the blunder/mistake band keeps
                               # its label: throwing the queen is a
                               # blunder, not a missed win) => Miss
TRICKY_MIN_LOSS = 1.5          # a real concession (not noise) ...
TRICKY_REPLY_GAP = 12.0        # ... and the opponent's 2nd-best reply
                               # ≥ this much worse than their best =>
                               # they face a difficult decision

# Standard teaching piece values (centipawns).  Used only to describe facts
# like "a pawn attacks the queen" or "White is up a knight"; engine strength
# never depends on these.
PIECE_VALUES: dict[int, int] = {
    1: 100,   # pawn
    2: 300,   # knight
    3: 320,   # bishop
    4: 500,   # rook
    5: 900,   # queen
    6: 20000, # king (can never be captured; used only in comparisons)
}

# --- positional reasons for quiet moves -------------------------------------
# MOBILITY_GAIN_MIN is a PLACEHOLDER chosen as a starting point: a piece is
# quoted as "improving" only when it gains this many LEGAL destination
# squares (pins and checks constrain the count; features/positional.py
# _legal_destinations is the single implementation, KNOWN_LIMITS.md
# documents the rule).
# The rank constants are the spec-fixed detector definitions (outposts live
# on relative rank 5-7; passed-pawn pushes are quoted from relative rank 5)
# and are kept here so they are easy to find and tune later.
MOBILITY_GAIN_MIN = 3
OUTPOST_MIN_RELATIVE_RANK = 5
PASSED_PAWN_MIN_RELATIVE_RANK = 5
KING_ACTIVITY_CENTRE_SQUARES = ("d4", "e4", "d5", "e5")


class StockfishNotFoundError(FileNotFoundError):
    """Raised when no Stockfish binary can be located."""


def find_stockfish() -> str:
    """Locate the Stockfish binary.

    Priority:
      1. the STOCKFISH_PATH environment variable (absolute path; when the
         spelled file is missing, the parent directory is probed once for
         a case-insensitive match -- Windows archives ship Stockfish.EXE
         spellings that die on case-sensitive filesystems),
      2. whatever "stockfish" resolves to on PATH,
      3. otherwise raise StockfishNotFoundError with a clear fix.
    """
    env_path = os.environ.get("STOCKFISH_PATH")
    if env_path:
        if os.path.isfile(env_path):
            return env_path
        # S42: a case-SENSITIVE filesystem (Linux, case-sensitive APFS)
        # fails the spelling, not the existence -- probe the parent
        # directory for the same NAME in any case; a directory named like
        # the engine never counts (isfile guard), and with no match the
        # honest error below still raises (never point at a guess).
        parent = os.path.dirname(os.path.abspath(env_path))
        wanted = os.path.basename(env_path).lower()
        try:
            entries = sorted(os.listdir(parent))
        except OSError:
            entries = []
        for name in entries:
            candidate = os.path.join(parent, name)
            if name.lower() == wanted and os.path.isfile(candidate):
                return candidate
        raise StockfishNotFoundError(
            f"STOCKFISH_PATH is set to {env_path!r} but that file does not exist. "
            f"Download Stockfish from {STOCKFISH_DOWNLOAD_URL} and point the "
            "variable at the binary."
        )
    on_path = shutil.which("stockfish")
    if on_path:
        return on_path
    raise StockfishNotFoundError(
        "Stockfish binary not found. Download it from "
        f"{STOCKFISH_DOWNLOAD_URL}, then either put it on your PATH or run "
        "`export STOCKFISH_PATH=/path/to/stockfish` before starting the teacher."
    )
