"""P2 master-round pipeline tests (audit items 7, 8, 14, 16/31, 18, 22, 26).

Engine-flow items use scripted stub engines (synthetic LineEval fixtures,
never a live Stockfish) so the tests cannot flip with an engine build.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import chess
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from teacher.config import (ADAPTIVE_TIME_MULTIPLIER, DEEP_TIME_S,  # noqa: E402
                            PIECE_VALUES)
from teacher.explain import review_pgn_all  # noqa: E402
from teacher.types import Analysis, LineEval  # noqa: E402


class ScriptedEngine:
    """analyse() answers from a (fen, deep?) script; records every call."""

    def __init__(self, script: dict[tuple[str, bool], Analysis]) -> None:
        self.script = script
        self.calls: list[tuple[str, float]] = []

    def identity(self) -> str:
        return "scripted-stub v1"

    def analyse(self, board, *, time_s=None, depth=None, multipv=1):
        deep = time_s is not None and abs(time_s - DEEP_TIME_S) < 1e-9
        self.calls.append((board.fen(), float(time_s or 0.0)))
        return self.script[(board.fen(), deep)]

    def best_move(self, board, **kwargs):  # unused by these tests
        raise NotImplementedError


def _line(moves: list[str], cp: int, depth: int = 12) -> LineEval:
    return LineEval(moves=[chess.Move.from_uci(u) for u in moves],
                    cp=cp, mate=None, depth=depth)


START = chess.Board().fen()


def _after_fen(*uci_moves: str) -> str:
    board = chess.Board()
    for u in uci_moves:
        board.push_uci(u)
    return board.fen()


# --- item 7: escalation ALWAYS re-derives the Better move -------------------

def test_escalation_always_recomputes_better_from_deep_line() -> None:
    # 2.Ke2 (after 1.e3 e5) is a scripted borderline mistake (loss 11.6,
    # inside the guard radius of the 10 boundary).  The deep re-check
    # AGREES on the label (mistake) but picks a different best move (Nc3,
    # not Nf3): the Better sentence must quote the DEEP best move, because
    # the entry quotes deep numbers.  Old code re-derived it only when the
    # label changed.
    # W8.1 shape note: the fixture must sit OUT of book -- every FIRST
    # move is named in the now-actually-loading opening table (the
    # original 1-ply "1. e3" fixture had its mistake badge superseded by
    # the correct Book badge), so the borderline mistake moved to the
    # third ply, where the table's Van 't Kruijs tree ends.
    fen1 = _after_fen("e2e3")
    fen2 = _after_fen("e2e3", "e7e5")
    fen3 = _after_fen("e2e3", "e7e5", "e1e2")
    script = {
        (START, False): Analysis(fen=START, lines=[_line(["e2e3"], 150)]),
        (START, True): Analysis(fen=START, lines=[_line(["e2e3"], 150)]),
        (fen1, False): Analysis(fen=fen1, lines=[_line(["e7e5"], 30)]),
        (fen1, True): Analysis(fen=fen1, lines=[_line(["e7e5"], 30)]),
        (fen2, False): Analysis(fen=fen2, lines=[_line(["g1f3"], 150)]),
        (fen2, True): Analysis(fen=fen2, lines=[_line(["b1c3"], 150)]),
        (fen3, False): Analysis(fen=fen3, lines=[_line(["b8c6"], 20)]),
        (fen3, True): Analysis(fen=fen3, lines=[_line(["b8c6"], 20)]),
    }
    engine = ScriptedEngine(script)
    entries = review_pgn_all(
        '[Event "t"]\n[Result "*"]\n\n1. e3 e5 2. Ke2\n',
        engine, time_s=0.4, guard_on=True)[0]
    entry = entries[2]
    assert entry.escalated is True
    assert entry.classification.label == "mistake"
    assert entry.better is not None
    assert "Nc3" in entry.better, (
        f"Better sentence quotes the shallow best move: {entry.better!r}")


# --- item 8: one shared time budget per position -----------------------------

def test_adaptive_time_budget_is_shared_per_position() -> None:
    # after 1. f3 e5 2. g4 the position is tactically loaded (Qh4# exists),
    # so move 2's "after" and move 3's "before" analyse the SAME position.
    # Both calls must use the same (adaptive) budget and hit the cache:
    # exactly ONE engine call per distinct position.
    pgn = '[Event "t"]\n[Result "*"]\n\n1. f3 e5 2. g4 Nc6\n'
    loaded = _after_fen("f2f3", "e7e5", "g2g4")
    p1 = _after_fen("f2f3")
    p2 = _after_fen("f2f3", "e7e5")
    p4 = _after_fen("f2f3", "e7e5", "g2g4", "b8c6")
    script = {(fen, False): Analysis(fen=fen, lines=[_line([], 10)])
              for fen in (START, p1, p2, loaded, p4)}
    engine = ScriptedEngine(script)
    review_pgn_all(pgn, engine, time_s=0.4, adaptive=True, guard_on=False)
    fens = [fen for fen, _ in engine.calls]
    assert len(fens) == len(set(fens)), (
        f"the same position was analysed twice: {engine.calls}")
    times = dict(engine.calls)
    assert abs(times[loaded] - 0.4 * ADAPTIVE_TIME_MULTIPLIER) < 1e-9, (
        f"loaded position did not get the adaptive budget: {times[loaded]}")
    assert times[p1] == 0.4 and times[p2] == 0.4


# --- item 14: one shared persistent cache across the scheduled run -----------

def test_scheduled_review_passes_one_shared_cache(monkeypatch, tmp_path) -> None:
    import scheduled_review as sr

    commands: list[list[str]] = []

    def fake_run(cmd):
        commands.append(cmd)
        return "canned output"

    monkeypatch.setattr(sr, "_run", fake_run)
    monkeypatch.setattr(sr, "STATE_DIR", str(tmp_path))
    monkeypatch.setenv("TEACHER_NO_POST", "1")
    monkeypatch.setattr(sr, "config_from_env", lambda: ("lichess", "user", 5))
    monkeypatch.setattr(sr, "old_snapshot_path", lambda state: None)
    monkeypatch.setattr(sr, "rotate_snapshot", lambda state, pgn: None)
    assert sr.main() == 0
    cli_cmds = [cmd for cmd in commands if "teacher.cli" in cmd]
    cached = [cmd for cmd in cli_cmds if cmd[3] != "import"]
    assert cached, "no reviewing commands were issued"
    cache_paths = set()
    for cmd in cached:
        i = cmd.index("--cache")
        cache_paths.add(cmd[i + 1])
    assert len(cache_paths) == 1, f"commands use different caches: {cache_paths}"
    assert cache_paths.pop().endswith("cache.json")
    import_cmd = next(cmd for cmd in cli_cmds if cmd[3] == "import")
    assert "--cache" not in import_cmd


# --- items 16/31: empty inputs give user-facing messages ---------------------

HEADER_ONLY = '[Event "empty"]\n[Result "*"]\n\n'


def test_header_only_pgn_gives_a_message_not_a_crash() -> None:
    engine = ScriptedEngine({})
    with pytest.raises(ValueError) as exc:
        review_pgn_all(HEADER_ONLY, engine)
    assert "no game with moves" in str(exc.value).lower()


def test_accuracy_report_handles_header_only_games() -> None:
    from teacher.accuracy import accuracy_report
    text = accuracy_report([[], []])
    assert "no reviewed moves" in text
    assert "no moves to score" in text
    text_one = accuracy_report([])
    assert "accuracy over 0 game(s)" in text_one
    assert "no moves to score" in text_one


def test_report_renders_header_only_game(tmp_path) -> None:
    from teacher.report import report_to_file
    out = tmp_path / "r.html"
    size = report_to_file([[]], str(out))
    assert size > 0 and out.exists()


def test_other_report_surfaces_handle_empty_input() -> None:
    from teacher.plan import plan_text
    from teacher.summary import summary_report
    from teacher.trends import trends_report
    assert "0 game(s)" in summary_report([])
    assert "import and review" in plan_text([])
    text = trends_report([], [])
    assert "0 game(s)" in text and "0.0" in text


def test_bestmove_empty_pv_gives_a_message() -> None:
    # already fixed (audit round); kept as a guard: no IndexError on an
    # empty PV
    from teacher.bestmove import bestmove_text
    board = chess.Board()
    engine = ScriptedEngine({(board.fen(), False):
                             Analysis(fen=board.fen(), lines=[])})
    text = bestmove_text(engine, board.fen())
    assert "no line" in text.lower()


# --- item 18: material evidence includes the played move ---------------------

def test_material_evidence_replays_the_delta_from_the_pre_move_fen() -> None:
    from teacher.features.material import detect
    from teacher.types import replay

    before = chess.Board("rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2")
    played = chess.Move.from_uci("e4d5")
    assert before.is_capture(played)
    after = before.copy()
    after.push(played)
    line = _line(["g8f6"], 0)
    facts = detect(after, line=line, before=before, played=played)
    change = [f for f in facts if f.kind == "material_change"]
    assert change and change[0].data["delta_white_minus_black"] == 100
    fact = change[0]
    assert fact.evidence[0] == played, "the played move must lead the evidence"
    # independent replay: from the stored pre-move FEN the evidence must be
    # legal and reproduce the stored delta
    board = replay(fact.data["replay_fen"], list(fact.evidence))
    from teacher.features.material import balance
    delta = (balance(board, chess.WHITE) - balance(board, chess.BLACK)) - \
            (balance(chess.Board(fact.data["replay_fen"]), chess.WHITE)
             - balance(chess.Board(fact.data["replay_fen"]), chess.BLACK))
    assert delta == fact.data["delta_white_minus_black"] == 100


# --- item 22: the calibration benchmark re-checks every label ----------------

def test_calibration_benchmark_rechecks_best_and_good_too(
        monkeypatch, capsys) -> None:
    import benchmark_calibration as bc
    from conftest import require_stockfish

    require_stockfish()
    tiny = '[Event "t"]\n[Result "*"]\n\n1. e4 e5 2. Nf3\n'
    monkeypatch.setattr(bc.benchmark_review, "GAMES",
                        [{"name": "tiny", "moves": tiny}])
    monkeypatch.setattr(bc, "GOLD_TIME_S", 0.05)
    monkeypatch.setattr(bc, "REVIEW_TIME_S", 0.05)
    assert bc.main() == 0
    out = capsys.readouterr().out
    assert "moves checked:" in out
    total = int(out.split("moves checked:")[1].split()[0])
    # a 3-ply game has 3 labelled moves; the old full-block-only filter
    # would check at most 1 (quiet e4/e5/Nf3 are best/good, not full-block)
    assert total >= 3, f"best/good moves were skipped: checked {total}"


# --- item 26: the commentary engine only spawns when comment=True ------------

def test_play_game_spawns_commentary_engine_only_when_asked(monkeypatch) -> None:
    import teacher.play as play

    spawned = {"opponent": 0, "commenter": 0}

    class FakeOpp:
        def __enter__(self):
            spawned["opponent"] += 1
            return self

        def __exit__(self, *exc):
            return False

        def best_move(self, board, **kwargs):
            return next(iter(board.legal_moves))

        def analyse(self, board, **kwargs):
            return Analysis(fen=board.fen(), lines=[_line([], 10)])

        def identity(self):
            return "fake-opponent"

    class FakeEngine(FakeOpp):
        def __enter__(self):
            spawned["commenter"] += 1
            return self

    monkeypatch.setattr(play, "make_opponent", lambda *a, **k: FakeOpp())
    monkeypatch.setattr(play, "Engine", FakeEngine)
    moves = {"n": 0}

    def scripted_player(board):
        moves["n"] += 1
        return next(iter(board.legal_moves))

    play.play_game(player_color=chess.WHITE, player_move=scripted_player,
                   max_plies=2, comment=False)
    assert spawned["opponent"] == 1 and spawned["commenter"] == 0
    play.play_game(player_color=chess.WHITE, player_move=scripted_player,
                   max_plies=2, comment=True)
    # counts are cumulative across the two runs: exactly one extra engine
    # (the commenter) was spawned for comment=True
    assert spawned["opponent"] == 2 and spawned["commenter"] == 1


def test_material_evidence_black_mirror() -> None:
    from teacher.features.material import detect, balance
    from teacher.types import replay
    # Black rook a5 captures the White knight on d5: mover = BLACK
    before = chess.Board("7k/8/8/r2N4/8/8/8/7K b - - 0 1")
    played = chess.Move.from_uci("a5d5")
    assert before.is_capture(played)
    after = before.copy()
    after.push(played)
    line = _line(["h1g1"], 0)
    facts = detect(after, line=line, before=before, played=played)
    change = [f for f in facts if f.kind == "material_change"]
    assert change and change[0].side == chess.BLACK
    knight = PIECE_VALUES[chess.KNIGHT]
    assert change[0].data["delta_white_minus_black"] == -knight
    fact = change[0]
    assert fact.evidence[0] == played
    board = replay(fact.data["replay_fen"], list(fact.evidence))
    delta = (balance(board, chess.WHITE) - balance(board, chess.BLACK)) - \
            (balance(chess.Board(fact.data["replay_fen"]), chess.WHITE)
             - balance(chess.Board(fact.data["replay_fen"]), chess.BLACK))
    assert delta == fact.data["delta_white_minus_black"] == -knight
