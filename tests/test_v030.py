"""v0.3.0 (the second critique round): regressions for every externally
reported bug that proved real, plus the new user-facing controls.

Claims proven FALSE are asserted here as behavior: the analysis cache was
ALREADY written atomically (drill.py's os.replace pattern), the engine
tolerates null-move threat analysis, and features/tactics.py already had
the in-check guard the critique attributed to a nonexistent file."""

from __future__ import annotations

import json
from types import SimpleNamespace

import chess
import pytest

import teacher.cli as cli
from teacher.cache import AnalysisCache
from teacher.drill import Drill, ask_once
from teacher.hints import _fact_for_best_move, hint
from teacher.openings import _tsv_index, opening_for
from teacher.templates import MISSED_HANGING, render_fact
from teacher.types import Analysis, Fact, LineEval
from teacher.why_not import _article, _danger_sentences, threats

TINY_PGN = ('[Event "t"]\n[Result "1-0"]\n[White "Alice"]\n'
            '[Black "Bob"]\n\n1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0\n')

# the critique's own example position (hanging d5 vs an engine move
# elsewhere) -- their FEN claimed black queenside castling with no a8
# rook, which is an invalid position; the a8 rook is restored here.
CRITIQUE_FEN = ("r1bqkb1r/pp1pp2p/2p2pp1/3P4/1PN3n1/1P2P1PN/P2B1P1P/"
                "R2QKB1R b KQkq - 0 12")

IN_CHECK_FEN = "3r4/8/8/3K4/8/8/8/7R w - - 0 1"  # Rd8 checks Kd4, material aplenty


# --- batch A: the verified bugs ---------------------------------------------

def test_threats_in_check_is_honest_not_null_move() -> None:
    # the critique claimed a crash; empirically the engine tolerated the
    # null move but the answer described a fantasy -- now the guard fires
    assert "You are in check" in threats(IN_CHECK_FEN, None)


def test_article_before_vowel_labels() -> None:
    assert _article("inaccuracy") == "an "
    assert _article("blunder") == "a "


def test_material_balance_zero_is_level_not_down_zero() -> None:
    fact = Fact(kind="material_balance", side=chess.WHITE,
                data={"white_minus_black": 0})
    text = render_fact(fact, chess.WHITE)
    assert "level in material" in text
    assert "0 points" not in text


def test_hanging_singular_defender_pluralizes() -> None:
    fact = Fact(kind="hanging", side=chess.WHITE, squares=[chess.E5],
                data={"piece": "pawn", "defender_count": 1,
                      "square": "e5", "attacker_squares": ["d4"]})
    assert "1 piece and" in render_fact(fact, chess.WHITE) or \
        "1 piece," in render_fact(fact, chess.WHITE) or \
        "1 piece." in render_fact(fact, chess.WHITE)


def test_missed_hanging_sentence_is_terminated() -> None:
    assert MISSED_HANGING.rstrip().endswith(".")


def test_danger_sentences_respect_causality() -> None:
    shield = Fact(kind="missing_pawn_shield", side=chess.WHITE,
                  squares=[chess.D2, chess.E2],
                  data={"missing": ["d2", "e2"]})
    elsewhere = chess.H5
    # without a relevance set (threats flow): board-wide dangers stay
    assert _danger_sentences([shield], chess.WHITE)
    # with one (why-not flow): an untouched danger is not a cause
    assert not _danger_sentences([shield], chess.WHITE,
                                 relevant={elsewhere})


def test_review_many_single_game_starts_the_engine() -> None:
    # regression: `review --jobs 4` on a one-game PGN crashed with
    # "engine not started" (engine_factory() was never entered)
    from tests.conftest import require_stockfish
    from teacher.engine import Engine
    from teacher.parallel import review_many
    require_stockfish()
    reviews = review_many(TINY_PGN, Engine, jobs=4)
    assert len(reviews) == 1 and reviews[0]


def test_hint_rejects_invalid_position_without_killing_the_engine() -> None:
    # a kingless FEN made Stockfish exit(1) once hint() went engine-backed
    from tests.conftest import require_stockfish
    from teacher.engine import Engine
    from teacher.config import HINT_TIME_S
    require_stockfish()
    kingless = "2r5/8/8/8/8/2N5/1P6/2K5 w - - 0 1"
    with Engine() as engine:
        assert "Invalid position" in hint(kingless, 1, engine)
        # the same engine is still alive afterwards
        assert "Theme:" in hint(
            "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR "
            "w KQkq - 4 4", 1, engine)


def test_hints_name_the_best_moves_motif() -> None:
    # the critique's point: hint 1/2 named a static shiny object (hanging
    # d5) while the engine played elsewhere.  Now the hint fact, when one
    # exists, MUST touch the best move or its refutation.
    from tests.conftest import require_stockfish
    from teacher.explain import analyse_cached, causal_squares
    from teacher.engine import Engine
    from teacher.config import HINT_TIME_S
    require_stockfish()
    board = chess.Board(CRITIQUE_FEN)
    with Engine() as engine:
        line = analyse_cached(engine, None, board,
                              time_s=HINT_TIME_S).lines[0]
        fact = _fact_for_best_move(board, line)
        if fact is not None:  # None = honest fallback to the static pick
            relevant = causal_squares(line.moves[0],
                                      line.moves[1] if len(line.moves) > 1
                                      else None)
            assert relevant.intersection(fact.squares), (
                f"hint fact {fact.kind} ignores the best move")
        text = hint(CRITIQUE_FEN, 1, engine)
        assert text.startswith("Theme: ")


def _drill(best_win_pct: float) -> Drill:
    return Drill(
        fen_before="r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/8/PPPP1PPP/RNBQK1NR "
                   "w KQkq - 4 4",
        san="Nc3", label="mistake", best_san="Nf3", best_uci="g1f3",
        explanation="Better: Nf3.", move_number=4, is_black=False,
        best_win_pct=best_win_pct)


class FakeEngine:
    """Deterministic stand-in: every after-move eval is the same cp."""

    def __init__(self, cp: int) -> None:
        self._cp = cp

    def identity(self) -> str:
        return "fake-engine"

    def analyse(self, board, time_s=None, depth=None, multipv=1):
        return Analysis(fen=board.fen(),
                        lines=[LineEval(moves=[], cp=self._cp, mate=None,
                                        depth=20)])


def test_drill_accepts_an_equally_winning_alternative() -> None:
    # candidate d3 differs from the stored best (Nf3); +1200cp after it:
    # far inside the good band vs 90%
    correct, text = ask_once(_drill(90.0), "d3",
                             engine=FakeEngine(1200))
    assert correct and "also stays winning" in text


def test_drill_still_rejects_a_genuine_loss() -> None:
    correct, text = ask_once(_drill(90.0), "d3",
                             engine=FakeEngine(-300))
    assert not correct and text.startswith("Not this one.")


# --- batch B: the new controls ----------------------------------------------

def test_side_filter_color_and_player() -> None:
    white = SimpleNamespace(color=chess.WHITE)
    black = SimpleNamespace(color=chess.BLACK)
    args = SimpleNamespace(player=None, color="white")
    assert cli._filter_sides([[white, black]], args, "") == [[white]]
    args.color = "black"
    assert cli._filter_sides([[white, black]], args, "") == [[black]]

    args2 = SimpleNamespace(player="Alice", color=None)
    reviews = [[white, black], [white]]
    kept = cli._filter_sides(reviews, args2, TINY_PGN)
    assert len(kept) == 1  # Alice played the only TINY_PGN game


def test_player_match_failure_is_a_clean_error() -> None:
    args = SimpleNamespace(player="Nobody", color=None)
    with pytest.raises(SystemExit):
        cli._filter_sides([[SimpleNamespace(color=chess.WHITE)]], args,
                          TINY_PGN)


def test_depth_flag_flows_into_cache_keys(tmp_path) -> None:
    from tests.conftest import require_stockfish
    require_stockfish()
    pgn = tmp_path / "t.pgn"
    pgn.write_text(TINY_PGN, encoding="utf-8")
    cache_path = tmp_path / "c.json"
    assert cli.main(["review", str(pgn), "--depth", "1",
                     "--cache", str(cache_path)]) == 0
    keys = json.loads(cache_path.read_text(encoding="utf-8"))["entries"]
    assert keys and any("|depth|1.0|" in k for k in keys)
    assert not any("|time|" in k for k in keys)


def test_engine_opt_validation_rejects_garbage() -> None:
    for bad in (["--threads", "0"], ["--hash", "-5"], ["--depth", "x"]):
        with pytest.raises(SystemExit) as exc:
            cli.main(["review", "whatever.pgn", *bad])
        assert exc.value.code == 2


def test_review_threads_hash_depth_smoke(tmp_path) -> None:
    # full wiring: options reach the spawned engine and the review still
    # works end to end
    from tests.conftest import require_stockfish
    require_stockfish()
    pgn = tmp_path / "t.pgn"
    pgn.write_text(TINY_PGN, encoding="utf-8")
    assert cli.main(["review", str(pgn), "--threads", "1", "--hash", "16",
                     "--depth", "1"]) == 0


# --- openings: the bundled CC0 tables ---------------------------------------

def test_bundled_eco_tables_are_loaded() -> None:
    assert len(_tsv_index()) > 3000  # ~3.7k named lines


def test_critique_opening_gaps_now_resolve() -> None:
    # the critique played 2.Bf4 vs d4 Nf6 and called it a Trompowsky; the
    # table correctly names that Indian Game (Trompowsky is 2.Bg5) -- the
    # point is: these are no longer "not in table"
    # W8: the bundled table actually loads now (the parse bug that
    # made every lookup fall back to the tiny built-in BOOK is fixed),
    # so these pins are the REAL table's answers -- deeper coverage,
    # transposition names where several lines share a node
    cases = {
        ("d4", "Nf6", "Bf4"): ("A45", 3, None),   # Accelerated London
        ("d4", "d5", "c4", "c6", "Nf3", "Nf6"): ("D11", 6, None),  # Slav tree
        ("Nf3", "Nf6"): ("A05", 2, None),          # King's Indian Attack
        ("d4", "d5", "c4", "e6"): ("D24", 4, None),  # transposition name
    }
    for sans, (eco, plies, dev) in cases.items():
        info = opening_for(list(sans))
        assert info is not None and info.eco == eco
        assert info.book_plies == plies and info.deviation_san == dev


def test_filecache_writes_are_still_atomic() -> None:
    # the critique claimed non-atomic cache writes; they already use
    # tmp+os.replace -- pin it so it never regresses
    from teacher.filecache import FileAnalysisCache
    import inspect
    source = inspect.getsource(FileAnalysisCache.save)
    assert "os.replace" in source
