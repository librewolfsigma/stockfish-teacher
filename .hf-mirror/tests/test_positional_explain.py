"""Phase 2 tests: positional reasons in the Better line, missed-opportunity
wording, tactical priority unchanged.

The Better sentences are the spec's, verbatim.  The pipeline tests run the
REAL _best_move_reason (with collect_facts on the before-board) so they
lock both the new positional slot AND the priority of the tactical steps.
"""
from __future__ import annotations

import chess
import pytest

from teacher.classify import MoveClassification, line_win_percent
from teacher.engine import Engine
from teacher.explain import (
    ReviewEntry,
    _best_move_reason,
    _fill_block,
    _missed_opportunity,
    review_pgn,
)
from teacher.features import collect_facts
from teacher.features.positional import positional_reasons
from teacher.templates import MISSED_HANGING, render_positional_reason
from teacher.types import Analysis, Fact, LineEval

STUB_LINE = LineEval(moves=[], cp=0, mate=None, depth=20)


def _pipeline_reason(fen: str, uci: str) -> str:
    """_best_move_reason exactly as production calls it."""
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    return _best_move_reason(board, move, board.turn, collect_facts(board), STUB_LINE)


# owner cases A..I, through the real pipeline
PIPELINE_CASES = {
    "A": ("r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
          "f1b5", "it develops the bishop from f1"),
    "B": ("r1bqk1nr/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
          "e1g1",
          "it castles kingside -- 3 of your pawns stand on the three files "
          "around the king"),
    "D": ("4k3/pp3ppp/8/8/4P3/2N5/PPP2PPP/4K3 w - - 0 1",
          "c3d5",
          "it puts the knight on d5, an outpost: protected by a pawn, and "
          "no enemy pawn attacks it now or can advance to attack it"),
    "E": ("4k3/pp3ppp/8/8/8/8/PP3PPP/R3K3 w - - 0 1",
          "a1d1",
          "it puts the rook on the open d-file and it improves the rook: "
          "from 3 to 10 legal squares"),
    "G": ("8/5k2/8/3P4/8/8/4K3/8 w - - 0 1",
          "d5d6", "it advances your passed pawn to d6"),
    "H": ("8/5pk1/6p1/8/8/6P1/5PK1/8 w - - 0 1",
          "g2f3", "it brings the king closer to the centre (from 2 to 1 squares away)"),
    "I": ("4k3/pp3ppp/8/8/8/N7/PPP2PPP/4K3 w - - 0 1",
          "a3c4", "it improves the knight: from 3 to 7 legal squares"),
}

# tactical priority preserved: these quiet best moves hit an existing
# tactical step BEFORE the positional slot
TACTICAL_PRIORITY_CASES = {
    "C": ("r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2P2N2/PP1P1PPP/RNBQK2R w KQkq - 1 5",
          "d2d4", "it attacks the bishop on c5, which is undefended"),
}


@pytest.mark.parametrize("case_id", sorted(PIPELINE_CASES))
def test_better_uses_positional_reason(case_id: str) -> None:
    fen, uci, sentence = PIPELINE_CASES[case_id]
    assert _pipeline_reason(fen, uci) == sentence, f"case {case_id}"


@pytest.mark.parametrize("case_id", sorted(TACTICAL_PRIORITY_CASES))
def test_tactical_reasons_keep_priority(case_id: str) -> None:
    fen, uci, sentence = TACTICAL_PRIORITY_CASES[case_id]
    assert _pipeline_reason(fen, uci) == sentence, f"case {case_id}"


def test_fallback_unchanged_when_nothing_verified() -> None:
    # N2: own pawn on d2 blocks the open-file claim, mobility 3->3, no
    # tactical fact either => today's fallback, word for word
    reason = _pipeline_reason("4k3/pp3ppp/8/8/8/8/PP1P1PPP/R3K3 w - - 0 1", "a1d1")
    expected = "it is the engine's top choice (win chance {pct:.0f}%)"
    board = chess.Board("4k3/pp3ppp/8/8/8/8/PP1P1PPP/R3K3 w - - 0 1")
    pct = line_win_percent(STUB_LINE, board.turn)
    assert reason == expected.format(pct=pct)
    assert "engine's top choice" in reason


# --- template renderings, incl. the two derived variants ------------------

def test_render_each_positional_kind() -> None:
    board = chess.Board("4k3/8/4p3/3P4/8/8/8/4K3 w - - 0 1")
    (fact,) = positional_reasons(board, chess.Move.from_uci("d5e6"))
    assert fact.data["was_passed"] is False
    assert render_positional_reason(fact) == "it creates a passed pawn on e6"

    board = chess.Board("4k3/8/2p1p3/8/3P4/8/8/4K3 w - - 0 1")
    (fact,) = positional_reasons(board, chess.Move.from_uci("d4d5"))
    assert fact.kind == "pawn_lever"
    assert render_positional_reason(fact) == "it attacks the pawns on c6 and e6 with a pawn"

    board = chess.Board("r1bqk1nr/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
    (fact,) = positional_reasons(board, chess.Move.from_uci("e1g1"))
    assert render_positional_reason(fact) == (
        "it castles kingside -- 3 of your pawns stand on the three files "
        "around the king")

    board = chess.Board("4k3/pp3ppp/8/8/8/8/PP3PPP/R3K3 w - - 0 1")
    reasons = positional_reasons(board, chess.Move.from_uci("a1d1"))
    assert [r.kind for r in reasons] == ["rook_open_file", "mobility_gain"]
    assert render_positional_reason(reasons[0]) == "it puts the rook on the open d-file"


# --- missed opportunity ----------------------------------------------------

def _italian_before_d6() -> chess.Board:
    board = chess.Board()
    for uci in ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5", "a2a3", "g8f6", "h2h3"):
        board.push_uci(uci)
    return board


def test_missed_hanging_capture_sentence() -> None:
    board = _italian_before_d6()
    facts = collect_facts(board)
    played = chess.Move.from_uci("d7d6")
    best = chess.Move.from_uci("f6e4")
    sentence = _missed_opportunity(board, played, best, chess.BLACK, facts)
    assert sentence == "You missed that you could win the pawn on e4, which is hanging."


def test_no_missed_sentence_when_played_is_best() -> None:
    board = _italian_before_d6()
    best = chess.Move.from_uci("f6e4")
    assert _missed_opportunity(board, best, best, chess.BLACK, collect_facts(board)) is None


def _review_entry(board_after: chess.Board, facts: list[Fact]) -> ReviewEntry:
    return ReviewEntry(
        ply=9, move_number=5, is_black=True, san="d6", color=chess.BLACK,
        fen_before="?", fen_after=board_after.fen(),
        best_line_before=None, best_line_after=None,
        classification=MoveClassification(label="mistake", win_pct_before=58.0,
                                          win_pct_after=48.0, loss=10.0),
        facts=facts,
    )


def test_missed_sentence_leads_and_caps_at_two() -> None:
    board_after = _italian_before_d6()
    board_after.push_uci("d7d6")
    shield = Fact(kind="missing_pawn_shield", side=chess.BLACK, squares=[],
                  pieces=[], data={"missing": ["f7"]})
    entry = _review_entry(board_after, [shield])
    reply = chess.Move.from_uci("d2d3")
    assert reply in board_after.legal_moves
    after = Analysis(fen=board_after.fen(),
                     lines=[LineEval(moves=[reply], cp=0, mate=None, depth=20)])
    missed = MISSED_HANGING.format(piece="pawn", square="e4")
    _fill_block(entry, board_after, after, best_san="Nxe4",
                reason="it wins the pawn on e4, which is hanging",
                played=chess.Move.from_uci("d7d6"), missed=missed)
    assert entry.what_happened[0] == missed
    assert len(entry.what_happened) <= 2
    # the pawn-shield fact must not lead
    assert "pawn shield" not in entry.what_happened[0]
    assert entry.better == "Better: Nxe4 because it wins the pawn on e4, which is hanging"


YOU_MISSED_PGN = "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. a3 Nf6 5. h3 d6"


def test_review_you_missed_regression(engine: Engine) -> None:
    """Owner regression: for 5...d6? the text must start with 'You missed',
    mention e4, and not lead with the pawn-shield fact."""
    entries = review_pgn(YOU_MISSED_PGN, engine)
    d6 = entries[9]
    assert d6.san == "d6"
    assert d6.what_happened, "5...d6 must get a full block"
    assert d6.what_happened[0].startswith("You missed that")
    assert "e4" in d6.what_happened[0]
    assert "pawn shield" not in d6.what_happened[0]
    assert len(d6.what_happened) <= 2
    assert d6.better is not None and d6.better.startswith("Better: Nxe4 because")

def test_structure_facts_double_as_better_reasons() -> None:
    # the engine's own quiet move gets a verified structure reason (the
    # static benefit kinds) when the mobility gain is under the
    # improvement threshold -- not the generic fallback
    reason = _pipeline_reason(
        "rnbqkb1r/pppppppp/8/8/8/8/PPPPNPPP/RNBQKB1R w KQkq - 0 1",
        "e2d4")
    assert reason == "it brings the knight from e2 to the centre (d4)", reason


def test_structure_better_rook_open_file() -> None:
    reason = _pipeline_reason(
        "4k2r/8/8/8/8/8/PPP5/3RK3 w - - 0 1", "d1d2")
    assert reason == "it stations the rook on the open d-file (d1 to d2)", reason
