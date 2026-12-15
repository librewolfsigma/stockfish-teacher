"""Sentence templates for verified facts.

Templates only, with slots filled from Fact.data — no free-form generation.
Derived slots (e.g. "the piece on c5", "undefended") are computed from
Fact.data by small helpers, so a fact renders naturally from either player's
perspective: "Your queen on d4 is attacked..." vs "Black's queen ...".
"""
from __future__ import annotations

import chess

from .types import Fact

COLOR_NAMES = {chess.WHITE: "White", chess.BLACK: "Black"}


def _join(names: list[str]) -> str:
    if len(names) <= 1:
        return "".join(names) if names else "?"
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + f" and {names[-1]}"


def _side_words(fact: Fact, perspective: chess.Color) -> tuple[str, str]:
    """(possessive, subject) wording: ("Your", "you") for own facts."""
    if fact.side == perspective:
        return "Your", "you"
    name = COLOR_NAMES[fact.side]
    return f"{name}'s", name


def _hanging_extra(fact: Fact, perspective: chess.Color) -> dict:
    n = fact.data["defender_count"]
    defended = ("undefended" if n == 0
                else f"defended by only {n} piece{'s' if n != 1 else ''}")
    attackers = fact.data["attacker_squares"]
    return {
        "attackers": _join(attackers),
        "piece_word": "piece" if len(attackers) == 1 else "pieces",
        "defended_state": defended,
    }


def _mate_threat_extra(fact: Fact, perspective: chess.Color) -> dict:
    return {}


_COUNT_WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}


def _summary(symbols: list[str]) -> str:
    '"a queen and two pawns": counts by type, most valuable first.'
    order = [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN]
    counts: dict[int, int] = {}
    for symbol in symbols:
        ptype = chess.Piece.from_symbol(symbol).piece_type
        counts[ptype] = counts.get(ptype, 0) + 1
    parts = []
    for ptype in order:
        n = counts.get(ptype, 0)
        if n:
            name = chess.piece_name(ptype)
            parts.append(f"a {name}" if n == 1
                         else f"{_COUNT_WORDS.get(n, n)} {name}s")
    return _join(parts)


def _material_change_extra(fact: Fact, perspective: chess.Color) -> dict:
    points = abs(fact.data["delta_white_minus_black"]) / 100
    points_str = f"{points:g}"
    symbols = fact.data["captured"]
    if len(symbols) >= 5:
        # a long engine line can chain nine captures for a net of half a
        # point; itemising every piece buries the number
        detail = " in the sequence of captures"
    else:
        # captured symbols keep their case, so ownership is known: name the
        # trade ("a queen for a pawn") instead of an ambiguous flat list
        reader_is_white = perspective == chess.WHITE
        lost = [s for s in symbols if s.isupper() == reader_is_white]
        gained = [s for s in symbols if s.isupper() != reader_is_white]
        if lost and gained:
            detail = f" ({_summary(lost)} for {_summary(gained)})"
        elif lost or gained:
            detail = f" ({_summary(lost or gained)})"
        else:
            detail = ""
    # fact.side is the WINNER; the sentence is always about the reader
    reader_wins = fact.side == perspective
    return {"side_name": "You", "verb": "win" if reader_wins else "lose",
            "points": points_str, "unit": "point" if points == 1 else "points",
            "detail": detail}


def _material_balance_extra(fact: Fact, perspective: chess.Color) -> dict:
    diff = fact.data["white_minus_black"]
    if perspective == chess.BLACK:
        diff = -diff
    points = abs(diff) / 100
    unit = "point" if points == 1 else "points"
    # the balance fact is about the reviewing side, whoever that is
    if diff == 0:
        # "down 0 points of material" on an equal board was nonsense
        return {"side_name": COLOR_NAMES[perspective],
                "material_clause": "level in material"}
    verb = "up" if diff > 0 else "down"
    return {"side_name": COLOR_NAMES[perspective],
            "material_clause": f"{verb} {points:g} {unit} of material"}


def _open_file_extra(fact: Fact, perspective: chess.Color) -> dict:
    return {"openness": "open" if fact.data["open"] else "semi-open",
            "heavy": _join(fact.data["heavy"])}


def _discovered_extra(fact: Fact, perspective: chess.Color) -> dict:
    return {"check_note": " — a discovered check" if fact.data["target_is_king"] else ""}


def _doubled_extra(fact: Fact, perspective: chess.Color) -> dict:
    return {"squares": _join(fact.data["squares"])}


def _back_rank_extra(fact: Fact, perspective: chess.Color) -> dict:
    return {
        "escape_squares": _join(fact.data["escape_squares"]),
        "enemy_heavy": _join(fact.data["enemy_heavy"]),
    }


def _pawn_shield_extra(fact: Fact, perspective: chess.Color) -> dict:
    return {"missing": _join(fact.data["missing"])}


KIND_TEMPLATES: dict[str, str] = {
    "hanging": "{side_poss} {piece} on {square} is attacked by the {piece_word} on {attackers} and is {defended_state}.",
    # --- S3 structure facts (teacher.features.structure) ---------------------
    "trade_quality": ("it trades the {attacker} for the {victim} "
                      "({reply_san})."),
    "pawn_structure_change": ("it damages your pawn structure: "
                              "{structure_detail}"),
    "pin_change": "{pin_change_detail}.",
    "rook_on_seventh": ("your rook reaches the seventh rank: "
                        "{seventh_detail}."),
    "doubled_rooks": "your rooks are doubled on the {line} {line_kind}.",
    "long_diagonal_bishop": ("your bishop controls the {diagonal} diagonal "
                             "({attacked} squares along it)."),
    "blocked_own_bishop": ("it blocks your own bishop on {bishop} with the "
                           "pawn on {pawn}."),
    "edge_retreat": ("it retreats the {piece} from {from} to the rim ({to}) "
                     "although it was not attacked."),
    "knight_outpost": ("it plants the {piece} on the {to} outpost - shielded by "
                "an own pawn and beyond any enemy pawn's reach"),
    "centralization": ("it brings the {piece} from {from} to the centre "
                       "({to})"),
    "rook_to_open_file": ("it stations the rook on the open {file}-file "
                          "({from} to {to})"),
    "fork": "{side_name} has a fork: the {piece} on {square} attacks {targets}.",
    "pin_absolute": "{side_poss} {pinned} is pinned against the king by the piece on {pinner}.",
    "pin_relative": "{side_poss} {pinned} is pinned to the {shield} by the piece on {pinner}.",
    "skewer": "{side_name} is skewered: the piece on {attacker} attacks the {front}, and the {back} stands behind it.",
    "discovered_attack": "The {slider} is ready to hit the {target} as soon as the piece on {masker} moves{check_note}.",
    "mate_in_1": "{side_name} can deliver mate in one: {san}.",
    "mate_threat": "{side_name} threatens mate in one with {san} (if you do nothing).",
    "trapped": "{side_poss} {piece} on {square} is trapped: {escape_count} legal move(s) and none of them is safe.",
    "material_change": "{side_name} {verb} {points} {unit} of material{detail}.",
    "material_change_equal": "It is an equal trade{detail} - no material changes hands overall.",
    "material_balance": "{side_name} is {material_clause}.",
    "back_rank_weakness": "{side_poss} king has no safe square to escape to while the enemy rook or queen on {enemy_heavy} eyes the back rank.",
    "missing_pawn_shield": "{side_poss} king is missing its pawn shield on {missing}.",
    "open_file_near_king": "The {file}-file is {openness} near {side_poss} king, and the enemy rook or queen on {heavy} is on it.",
    "passed_pawn": "{side_name} has a passed pawn on {square}.",
    "isolated_pawn": "{side_poss} pawn on {square} is isolated.",
    "doubled_pawns": "{side_poss} pawns are doubled on the {file}-file ({squares}).",
}

def _structure_extra(fact: Fact, perspective: chess.Color) -> dict:
    parts = []
    if fact.data.get("new_isolated"):
        parts.append("it leaves an isolated pawn on "
                     + " and ".join(fact.data["new_isolated"]))
    if fact.data.get("new_doubled"):
        parts.append("it doubles your pawns on "
                     + " and ".join(fact.data["new_doubled"]))
    if not parts:
        parts.append("your pawn structure got worse")
    return {"structure_detail": "; ".join(parts)}


def _pin_change_extra(fact: Fact, perspective: chess.Color) -> dict:
    parts = []
    if fact.data.get("freed"):
        parts.append("it frees your pinned piece on "
                     + " and ".join(fact.data["freed"]))
    if fact.data.get("newly_pinned"):
        parts.append("it pins the enemy piece on "
                     + " and ".join(fact.data["newly_pinned"]))
    return {"pin_change_detail": "; ".join(parts) or "the pin changed"}


def _seventh_extra(fact: Fact, perspective: chess.Color) -> dict:
    parts = []
    n = fact.data.get("pawns", 0)
    if n:
        parts.append(f"it attacks {n} enemy pawn(s) on that rank")
    if fact.data.get("king_on_eighth"):
        parts.append("the enemy king is on the eighth rank")
    return {"seventh_detail": " and ".join(parts) or "a strong square"}


_DERIVED = {
    "hanging": _hanging_extra,
    "material_change": _material_change_extra,
    "material_change_equal": _material_change_extra,
    "material_balance": _material_balance_extra,
    "open_file_near_king": _open_file_extra,
    "discovered_attack": _discovered_extra,
    "doubled_pawns": _doubled_extra,
    "back_rank_weakness": _back_rank_extra,
    "missing_pawn_shield": _pawn_shield_extra,
    "mate_threat": _mate_threat_extra,
    "pawn_structure_change": _structure_extra,
    "pin_change": _pin_change_extra,
    "rook_on_seventh": _seventh_extra,
}


def render_fact(fact: Fact, perspective: chess.Color) -> str:
    """Render one Fact as a sentence from `perspective`'s point of view."""
    kind = fact.kind
    if kind == "material_change" and fact.data.get("equal"):
        kind = "material_change_equal"  # never "win/lose 0 points"
    slots = dict(fact.data)
    poss, _subj = _side_words(fact, perspective)
    slots.setdefault("side_poss", poss)
    slots.setdefault("side_name", COLOR_NAMES[fact.side])
    derive = _DERIVED.get(kind)
    if derive is not None:
        slots.update(derive(fact, perspective))
    template = KIND_TEMPLATES[kind]
    return template.format(**slots)


# --- templates for a reviewed move (spec output format) -------------------
LABEL_MARKS = {"blunder": "??", "mistake": "?", "inaccuracy": "?!"}

MOVE_HEADER = "Move {number}{dots} {san} ({label})"
WHAT_HAPPENED = "What happened: {summary}"
WHY_IT_MATTERS = "Why it matters: {consequence}"
BETTER = "Better: {best_san} because {reason}"

MISSED_MATE_SENTENCE = "{side_name} had a forced mate ({san}) and let it slip."
WALKED_INTO_MATE_SENTENCE = "After this move {opponent_name} has a forced mate ({san})."

# --- A2 stake levels ---------------------------------------------------------
# The quoted number is the mover's VERIFIED win% AFTER the move (already
# computed by the review; the instability guard stood behind it -- see
# explain.py).  Thresholds are documented here on purpose, 0-100 win%:
#   >= 85 "clearly winning", >= 65 "winning", > 35 "level",
#   > 15 "worse", else "clearly worse".
LEVEL_BANDS = ((85.0, "clearly winning"), (65.0, "winning"),
               (35.0, "level"), (15.0, "worse"), (0.0, "clearly worse"))
LEVEL_STAKE = "Where this leaves you: {level}."


def eval_level(win_pct_after: float) -> str:
    """The A2 stake word for a verified win% (documented bands above)."""
    for floor, name in LEVEL_BANDS:
        if win_pct_after >= floor:
            return name
    return LEVEL_BANDS[-1][1]


# --- A1 headline (game summary opener) ---------------------------------------
# The game summary leads with its single most instructive VERIFIED moment;
# the selection rule lives in explain._headline_entry (missed mate >
# walked-into mate > largest verified win%-loss, ties by earliest ply).
HEADLINE = "Headline: move {number}{dots} {san} ({label}) -- {moment}"
MISSED_MATE_MOMENT = "a forced mate was on the board and it slipped away"
WALKED_MATE_MOMENT = "this move allowed a forced mate against you"
BIGGEST_DROP_MOMENT = ("the biggest verified drop: win chance "
                       "{before:.0f}% -> {after:.0f}%")
HEADLINE_NONE = ("No headline this game: no missed or walked-into mate "
                 "and no weak move to point at.")
REVIEW_TAIL = ("Next step: run `teacher drill imported_games.pgn --labels "
               "blunder` and replay the headline position (move {number}, "
               "FEN {fen}) until you can name the better move without "
               "the engine.")

# The played move was not the best move, and the best move mates or wins
# hanging material (both verified by facts the detectors already produce).
# This sentence leads "What happened", before any structural fact.
MISSED_BEST_MATE = "You missed that you had mate in one ({san})"
MISSED_HANGING = "You missed that you could win the {piece} on {square}, which is hanging."

# --- positional reasons for quiet best moves ------------------------------
# Fact kinds produced by features.positional; sentences are spec-fixed.
# The Better line shows at most two, joined with " and ", in the detector's
# fixed priority order (castling .. king_activity).
POSITIONAL_TEMPLATES: dict[str, str] = {
    # Fact != strategic evaluation (verdict remediation item 3): every
    # sentence states a reproducible count or movement only.  The strategic
    # value comes from the CONTEXT (the move is the engine's best choice),
    # never from the detector sentence itself.
    "castling": ("it castles {side} -- {shield_pawns} of your pawns stand "
                 "on the three files around the king"),
    "promotion": "it promotes your pawn to a {piece} on {square}",
    # verdict remediation item 2: the wording states the detector's criteria
    # ("attacks now" / "clear file-advance path") instead of claiming the
    # square can never be attacked by an enemy pawn; pawn captures are not
    # modeled -- documented limitation, docs/KNOWN_LIMITS.md
    "outpost": ("it puts the knight on {square}, an outpost: protected by a "
                "pawn, and no enemy pawn attacks it now or can advance to "
                "attack it"),
    "rook_open_file": "it puts the rook on the {openness} {file}-file",
    "passed_pawn_push": "it advances your passed pawn to {square}",
    "passed_pawn_push_created": "it creates a passed pawn on {square}",
    "pawn_lever_one": "it attacks the pawn on {targets} with a pawn",
    "pawn_lever_many": "it attacks the pawns on {targets} with a pawn",
    # "develops" names the movement itself (minor piece off its home
    # square, not staying on the back rank); it carries no judgement about
    # the destination square's quality
    "development": "it develops the {piece} from {from_square}",
    # the numbers are LEGAL destination squares for the mover (after-count
    # generated with the turn flipped back to the mover) — verdict
    # remediation item 1 replaced the attack-based metric; entries stored
    # before the change carry no "metric" field and keep the old rule
    "mobility_gain": "it improves the {piece}: from {before} to {after} legal squares",
    "king_activity": ("it brings the king closer to the centre "
                      "(from {before} to {after} squares away)"),
}


def render_positional_reason(fact: Fact) -> str:
    """One positional reason sentence, from the mover's point of view."""
    data = dict(fact.data)
    if fact.kind == "rook_open_file":
        data["openness"] = "open" if data["state"] == "open" else "semi-open"
    elif fact.kind == "passed_pawn_push":
        key = "passed_pawn_push" if data["was_passed"] else "passed_pawn_push_created"
        return POSITIONAL_TEMPLATES[key].format(**data)
    elif fact.kind == "pawn_lever":
        key = "pawn_lever_one" if len(data["target_squares"]) == 1 else "pawn_lever_many"
        data["targets"] = _join(data["target_squares"])
        return POSITIONAL_TEMPLATES[key].format(**data)
    return POSITIONAL_TEMPLATES[fact.kind].format(**data)
