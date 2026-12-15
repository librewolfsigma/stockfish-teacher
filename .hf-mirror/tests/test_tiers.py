"""W5.2 difficulty tiers: the same cause drilled at escalating depth
-- recognise the danger, explain the mistake, play the full best line.

Progression, not repetition: tier 1 asks WHAT is wrong (the answer is
the verified causes, hidden until the answer line), tier 2 asks WHY
(the answer adds the published win% delta), tier 3 asks the user to
PLAY the line the engine would have (the answer is the stored best
line before the move, rendered in SAN).  Every tier renders EXISTING
facts: fen_after, entry_causes, the classification delta and
best_line_before -- no new analysis, nothing invented.

Honesty pinned here: a move with no verified cause gets no tier pack
(the drill rules decide, entry_causes); a move whose best line was
not stored (shallower analysis) renders tier 3 as unavailable,
stated; the empty case is honest.
"""
from __future__ import annotations

import chess

from teacher.tiers import tiers_report


def _line(moves_uci, board_fen):
    board = chess.Board(board_fen)
    moves = [chess.Move.from_uci(u) for u in moves_uci]
    for move in moves:
        assert move in board.legal_moves, f"{move} illegal in {board_fen}"
        board.push(move)
    from teacher.types import LineEval
    return LineEval(moves=moves, cp=30, mate=None, depth=12)


START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


def _entry(label="blunder", missed_mate=False, walked=False,
           line=None, san="e4"):
    cls = type("C", (), {"label": label, "win_pct_before": 54.0,
                         "win_pct_after": 21.3,
                         "missed_mate": missed_mate,
                         "walked_into_mate": walked})
    board = chess.Board(START)
    board.push_san(san)
    return type("E", (), {"classification": cls, "color": chess.WHITE,
                          "facts": [], "san": san,
                          "fen_before": START, "fen_after": board.fen(),
                          "best_line_before": line,
                          "best_line_after": None,
                          "ply": 0, "move_number": 1,
                          "is_black": False})()


def _packs(label="blunder", missed_mate=False, walked=False, line=None):
    import teacher.tiers as tiers
    games = [[_entry(label=label, missed_mate=missed_mate,
                     walked=walked, line=line)]]
    return tiers.tier_packs(games)


def test_weak_move_with_a_cause_gets_a_pack() -> None:
    packs = _packs(missed_mate=True)
    assert len(packs) == 1 and packs[0].causes == ["missed_mate"]


def test_move_without_a_cause_gets_nothing() -> None:
    # a "best" move is not weak, a weak move with no cause is not a drill
    assert _packs(label="best") == []
    assert _packs() == []          # blunder, but entry_causes is empty


def test_tier_1_recognise_hides_the_answer() -> None:
    pack = _packs(missed_mate=True)[0]
    assert "recognise" in pack.tier1
    assert pack.fen_after in pack.tier1
    assert "missed_mate" not in pack.tier1          # hidden
    assert "missed_mate" in pack.answer1            # published separately


def test_tier_2_explain_publishes_the_delta() -> None:
    pack = _packs(missed_mate=True, walked=True)[0]
    assert "explain" in pack.tier2 and "1.e4" in pack.tier2
    assert "blunder" in pack.tier2
    assert "missed_mate, walked_into_mate" in pack.answer2
    assert "win% 54.0 -> 21.3" in pack.answer2


def test_tier_3_play_the_full_line() -> None:
    line = _line(["e2e4", "e7e5"], START)
    pack = _packs(missed_mate=True, line=line)[0]
    assert "play the full best line" in pack.tier3
    assert START in pack.tier3
    assert "1.e4 e5" in pack.answer3                # SAN, house style


def test_tier_3_without_a_stored_line_is_stated() -> None:
    pack = _packs(missed_mate=True, line=None)[0]
    assert "no best line stored" in pack.tier3
    assert pack.answer3 == ""


def test_report_lines_deterministic() -> None:
    line = _line(["e2e4", "e7e5"], START)
    games = [[_entry(missed_mate=True, line=line)]]
    text = tiers_report(games)
    assert "difficulty tiers (recognise -> explain -> play" in text
    assert "- game 1, ply 1, 1.e4 (blunder); causes: missed_mate" in text
    assert "tier 1 recognise:" in text and "tier 2 explain:" in text
    assert "tier 3 play the full best line:" in text
    assert "answer:" in text


def test_report_empty_case() -> None:
    games = [[_entry(label="best")]]
    assert "no tier drills in this corpus" in tiers_report(games)


def test_cli_end_to_end(tmp_path, capsys) -> None:
    from conftest import require_stockfish
    require_stockfish()
    from teacher import cli
    pgn = tmp_path / "tiers.pgn"
    # a real (engine-verified) collapse: 5.Nxe5?? loses the knight
    pgn.write_text(
        '[Event "a"]\n[White "A"]\n[Black "B"]\n[Result "1-0"]\n\n'
        "1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. b4 Bxb4 5. Nxe5 Nxe5 1-0\n",
        encoding="utf-8")
    rc = cli.main(["tiers", str(pgn), "--review-time", "0.05"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "difficulty tiers" in out
    assert "tier 1 recognise:" in out
    assert "tier 3 play the full best line:" in out
