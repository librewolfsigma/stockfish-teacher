"""Regression tests for the audit fix round (chess-correctness pass).

Each test names the audit finding it pins down and uses a position where
the OLD code produced a wrong answer; the old failure is stated in the
docstring.  Positions are constructed, minimal, and verified against
python-chess ground truth (not engine output).
"""
from __future__ import annotations

import chess
import pytest

from teacher.classify import MoveClassification
from teacher.explain import ReviewEntry, LineEval  # noqa: F401 (LineEval re-export)
from teacher.features import DANGER_KINDS, is_danger_for
from teacher.features.king import detect_back_rank
from teacher.features.tactics import detect_fork, detect_trapped
from teacher.filecache import FileAnalysisCache, _analysis_to_json, _key_str
from teacher.import_games import save_pgn
from teacher.maia import MaiaEngine
from teacher.patterns import pattern_counts
from teacher.templates import render_fact
from teacher.types import Analysis, Fact, LineEval


# ---------------------------------------------------------------------------
# finding 1: back-rank weakness for the side NOT to move


def test_back_rank_not_to_move_king_with_escape_not_reported() -> None:
    # Black king e8 with pawns d7/f7 and an open e-file escape: Ke7 is safe.
    # OLD BUG: _has_safe_king_move iterated board.legal_moves, which belong
    # to White here, so Black's escape was never seen -> false positive.
    board = chess.Board("Q3k3/3p1p2/8/8/8/8/8/4K3 w - - 0 1")
    assert board.turn == chess.WHITE
    assert detect_back_rank(board, chess.BLACK) == []
    # control: the same position with Black to move must also stay quiet
    board_btm = chess.Board("Q3k3/3p1p2/8/8/8/8/8/4K3 b - - 0 1")
    assert detect_back_rank(board_btm, chess.BLACK) == []


def test_back_rank_still_reported_when_genuinely_boxed_in() -> None:
    # pawns on d7/e7/f7: no escape exists, the fact MUST still fire
    board = chess.Board("Q3k3/3ppp2/8/8/8/8/8/4K3 w - - 0 1")
    facts = detect_back_rank(board, chess.BLACK)
    assert len(facts) == 1
    assert facts[0].kind == "back_rank_weakness"
    assert facts[0].side == chess.BLACK


# ---------------------------------------------------------------------------
# finding 2: king forks and legally-recapture-checked targets


def test_king_target_fork_via_checking_attack() -> None:
    # Knight f6 attacks the queen on d7 AND the king on e8 (a royal fork).
    # OLD BUG: a king target required a legal CAPTURE of the king, which
    # no move can be, so the fork was missed.
    board = chess.Board("4k3/3q4/5N2/8/8/8/8/4K3 w - - 0 1")
    facts = detect_fork(board, chess.WHITE)
    assert [f.squares for f in facts] == [
        [chess.F6, chess.D7, chess.E8]]  # forker, then sorted targets


def test_target_defended_only_by_pinned_piece_counts_as_undefended() -> None:
    # White knight e5 hits the black queen f7 (valuable) and the knight on
    # c6, whose only defender is the rook d6 -- pinned by R d1 against the
    # king d8, so it cannot legally recapture.  OLD BUG: any geometric
    # defender suppressed the "undefended" flag, and the knight target
    # (not valuable) was dropped -> no fork.
    board = chess.Board("3k4/5q2/2nr4/4N3/8/8/8/K2R4 w - - 0 1")
    assert board.is_pinned(chess.BLACK, chess.D6)
    facts = detect_fork(board, chess.WHITE)
    assert [f.squares for f in facts] == [
        [chess.E5, chess.C6, chess.F7]]  # forker, then sorted targets


# ---------------------------------------------------------------------------
# finding 3: mate_threat side semantics / danger filters


def test_mate_threat_is_danger_for_the_threatened_side_only() -> None:
    # side convention: mate_threat.side = the side DELIVERING the mate
    threat_by_white = Fact(kind="mate_threat", side=chess.WHITE)
    assert not is_danger_for(threat_by_white, chess.WHITE)
    assert is_danger_for(threat_by_white, chess.BLACK)
    # ordinary danger kinds keep side = threatened side
    own_hanging = Fact(kind="hanging", side=chess.WHITE)
    assert is_danger_for(own_hanging, chess.WHITE)
    assert not is_danger_for(own_hanging, chess.BLACK)


def _entry(color: chess.Color, fen_before: str, san: str, facts: list[Fact],
           label: str = "blunder") -> ReviewEntry:
    played = chess.Board(fen_before).parse_san(san)
    after = chess.Board(fen_before)
    after.push(played)
    return ReviewEntry(
        ply=5, move_number=3, is_black=color == chess.BLACK, san=san,
        color=color, fen_before=fen_before, fen_after=after.fen(),
        best_line_before=None,
        best_line_after=LineEval(moves=[], cp=None, mate=None, depth=1),
        classification=MoveClassification(label=label, win_pct_before=50.0,
                                          win_pct_after=20.0, loss=30.0),
        facts=facts,
    )


def test_patterns_use_same_relevance_and_danger_rules() -> None:
    # a blunder with (a) a hanging piece ON the played square (relevant),
    # (b) a hanging piece elsewhere (irrelevant -- OLD BUG: still counted),
    # (c) the mover's own mate_threat (an opportunity -- OLD BUG: counted
    # as a danger of the mover's own mistake)
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    played = chess.Move.from_uci("e2e4")
    entry = _entry(chess.WHITE, fen, "e4", [
        Fact(kind="hanging", side=chess.WHITE, squares=[chess.E4]),
        Fact(kind="hanging", side=chess.WHITE, squares=[chess.A8]),
        Fact(kind="mate_threat", side=chess.WHITE),
    ])
    counts = pattern_counts([(0, entry)])
    assert counts == {"hanging": (1, (0, entry))}


def test_patterns_count_opponent_mate_threat_as_danger() -> None:
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    entry = _entry(chess.WHITE, fen, "e4", [
        Fact(kind="mate_threat", side=chess.BLACK),
    ])
    counts = pattern_counts([(0, entry)])
    assert counts == {"mate_threat": (1, (0, entry))}


# ---------------------------------------------------------------------------
# finding 4: trapped-piece detection while in check


def test_trapped_piece_with_only_covered_evasion_while_in_check() -> None:
    # White to move, in check from the rook e8.  The knight c3 (attacked by
    # the pawn b4) has exactly one legal move, Ne2, which the rook can
    # recapture: the knight IS trapped.  OLD BUG: the whole position was
    # discarded with `if probe.is_check(): return []`.
    board = chess.Board("1r2r3/8/8/8/1p6/2N5/8/1N2K3 w - - 0 1")
    assert board.is_check()
    facts = detect_trapped(board, chess.WHITE)
    assert [f.squares for f in facts] == [[chess.C3]]


def test_immovable_piece_while_in_check_not_reported_trapped() -> None:
    # the knight b1 is attacked but has NO legal move while the check
    # persists: it merely cannot move this turn -- not evidence of a trap
    board = chess.Board("1r2r3/8/8/8/1p6/2N5/8/1N2K3 w - - 0 1")
    facts = detect_trapped(board, chess.WHITE)
    assert chess.B1 not in [f.squares[0] for f in facts]


# ---------------------------------------------------------------------------
# finding 6: equal trades never render win/lose


def test_equal_trade_renders_neutral_sentence() -> None:
    fact = Fact(
        kind="material_change", side=chess.BLACK,
        pieces=["Q", "q"], data={
            "delta_white_minus_black": 0, "captured": ["Q", "q"],
            "quiet": True, "plies": 2, "equal": True,
        },
    )
    for perspective in (chess.WHITE, chess.BLACK):
        text = render_fact(fact, perspective)
        assert "equal trade" in text
        assert "win" not in text and "lose" not in text


# ---------------------------------------------------------------------------
# medium fixes


def test_filecache_load_trims_to_max_entries(tmp_path) -> None:
    path = str(tmp_path / "cache.json")
    writer = FileAnalysisCache(path, max_entries=64)
    keys = [AnalysisCacheKey(i) for i in range(4)]
    for i, key in enumerate(keys):
        writer.put(key, Analysis(fen=f"f{i}",
                                 lines=[LineEval(moves=[], cp=i, mate=None,
                                                 depth=1)]))
    writer.save()
    loaded = FileAnalysisCache(path, max_entries=2)
    assert len(loaded._store) == 2
    # the two NEWEST entries survive the trim
    assert [k.fen for k in loaded._store] == ["f2", "f3"]
    assert loaded._dirty  # the trimmed state is persisted on save()


class AnalysisCacheKey:
    """Stand-in cache key: fen-tagged, limit fields constant."""

    def __init__(self, i: int) -> None:
        from teacher.cache import CacheKey
        self._key = CacheKey(fen=f"f{i}", limit_kind="depth",
                             limit_value=10.0, multipv=1)

    def __getattr__(self, name: str):
        return getattr(self._key, name)


def test_maia_custom_weights_file_is_trusted(monkeypatch, tmp_path) -> None:
    # a user-supplied weights file must NOT be checksum-verified against
    # the selected Elo (a custom net for a known Elo was rejected)
    calls: list[tuple[str, int]] = []
    monkeypatch.setattr("teacher.maia.verify_maia_weights",
                        lambda w, elo: calls.append((w, elo)))
    monkeypatch.setattr("teacher.maia.find_maia_weights",
                        lambda elo: f"/discovered-{elo}.pb.gz")
    monkeypatch.setattr("teacher.maia.find_lc0", lambda: "/bin/true")

    class StubEngine:
        def configure(self, cfg):
            pass

        def quit(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr(chess.engine.SimpleEngine, "popen_uci",
                        lambda argv: StubEngine())
    custom = str(tmp_path / "custom-net.pb.gz")
    with MaiaEngine(elo=1500, weights_path=custom):
        pass
    assert calls == []  # user-supplied: trusted, never checksummed
    with MaiaEngine(elo=1500):
        pass
    assert calls == [("/discovered-1500.pb.gz", 1500)]  # download: verified


def test_save_pgn_rejects_partially_parsed_game(tmp_path) -> None:
    # the game parses 12 plies, then an illegal move records an error:
    # OLD BUG: count>0 and plies>0 -> the broken game was accepted
    broken = ('[Event "broken"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 '
              'Nf6 5. O-O Be7 6. Re1 O-O 7. Rxe8\n\n')
    with pytest.raises(ValueError, match="does not parse completely"):
        save_pgn(broken, str(tmp_path / "out.pgn"))
    clean = '[Event "ok"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 a6\n\n'
    assert save_pgn(clean, str(tmp_path / "out.pgn")) == 1


class _FakeEngine:
    """Engine stand-in that returns a chosen Analysis."""

    def __init__(self, analysis: Analysis) -> None:
        self._analysis = analysis

    def analyse(self, board, *, depth=None, time_s=None, multipv=1):
        return self._analysis


def test_bestmove_terminal_position_and_empty_line() -> None:
    from teacher.bestmove import bestmove_text
    # white is checkmated: no engine call may happen at all
    mated = _FakeEngine(Analysis(fen="x", lines=[]))
    text = bestmove_text(mated,
                         "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3")
    assert "game is over (checkmate)" in text
    # a non-terminal position with an empty engine reply: reported, no IndexError
    empty = _FakeEngine(Analysis(fen="x", lines=[]))
    quiet = bestmove_text(empty,
                          "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
    assert "no line" in quiet


def test_scheduled_review_uses_json_parser(monkeypatch) -> None:
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "scheduled_review", "scripts/scheduled_review.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    commands: list[list[str]] = []

    def fake_run(cmd):
        commands.append(cmd)
        if cmd[:2] == ["gh", "issue"] and cmd[2] == "list":
            return '[{"number": 7}]\n'
        return ""

    monkeypatch.setattr(mod, "_run", fake_run)
    mod._upsert_issue("body")
    assert commands[1][1] == "issue" and commands[1][2] == "edit"
    assert commands[1][3] == "7"  # parsed from JSON, not string-split
    commands.clear()

    def fake_run2(cmd):
        commands.append(cmd)
        return '[{"number": 3}]\n' if cmd[2] == "list" else ""

    monkeypatch.setattr(mod, "_run", fake_run2)
    mod._upsert_issue("body2")
    assert commands[1][2] == "edit" and commands[1][3] == "3"


# ---------------------------------------------------------------------------
# W1.5 (confidence floor, 2026-12-10): the fork claim must survive the
# WORST DEFENDED consequence


def test_fork_with_losing_best_capture_is_not_claimed() -> None:
    # White queen c6 forks the rooks a8 and h6 -- both "valuable" with
    # legal captures, so the OLD detector claimed a fork.  But a8 is
    # defended along the a-file by the rook a5: the best capture Qxa8
    # runs into Rxa8 and loses queen for rook (SEE -400).  The oracle
    # audit measured exactly this class as disagreements (rigid
    # expectation vs the deep engine's negative swing when the
    # recapture refutes the fork), which held fork at 70% -- below the
    # 80% floor.  NEW RULE: the fork is claimed only if EVERY
    # capturable target's static exchange evaluation clears the floor
    # (the defender has no satisfactory material reply to any capture
    # the forker chooses).
    board = chess.Board("r3k3/8/2Q4r/r7/8/8/8/6K1 w - - 0 1")
    # pin the SEE helper on the known case (queen for rook)
    from teacher.features.tactics import _static_exchange
    assert _static_exchange(board, chess.Move(chess.C6, chess.A8)) == -400
    assert _static_exchange(board, chess.Move(chess.C6, chess.H6)) == 500
    assert detect_fork(board, chess.WHITE) == []
    # contrast: the same fork with a8 UNDEFENDED wins material on
    # every capture and must still fire
    winning = chess.Board("r3k3/8/2Q4r/8/8/8/8/6K1 w - - 0 1")
    facts = detect_fork(winning, chess.WHITE)
    assert [f.squares for f in facts] == [
        [chess.C6, chess.H6, chess.A8, chess.E8]]  # forker, sorted targets
    # the claim carries its worst-exchange provenance
    assert facts[0].data["worst_capture_see"] == 500
