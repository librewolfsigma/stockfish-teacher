"""W10.1 evidence lab: the repeat-cause rate before vs after the
learner's first drill exposure, computed over the SAME corpus with the
SAME engine -- split by dates, never guessed.

Definition (the efficacy NUMBER for definition #3): a weak move is a
REPEAT when one of its verified cause kinds was already seen in an
EARLIER game of the same time bucket (the seen-set updates after each
game: repeats across games, not within one).  The rate is quoted only
for buckets with n >= 5 cause-carrying weak moves (the row's honesty
guard); undated games are excluded and counted, never bucketed by
guess.

W10.2's sentence ("your X misses fell a -> b since drilling") renders
from the same measured counts, only when both buckets clear the guard
and the count actually fell.

The fixtures use the causal shape test_audit_group5 pins: a hanging
fact ON the played square of a blunder is a verified, danger-carrying
cause.  Fork facts are deliberately used as the no-cause case: a fork
BY the mover is an opportunity under the side convention, so such a
weak move carries no verified danger cause (it still counts toward n).
"""
from __future__ import annotations

import chess

from teacher.lab import (exposure_date, lab_report, parse_pgn_date,
                         repeat_stats)
from teacher.types import Fact

START = ("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")


def _entry(san: str = "e4", kinds: tuple[str, ...] = ("hanging",),
           color: chess.Color = chess.WHITE, fen: str = START):
    from teacher.classify import MoveClassification
    from teacher.explain import ReviewEntry
    from teacher.types import LineEval
    played = chess.Board(fen).parse_san(san)
    after = chess.Board(fen)
    after.push(played)
    return ReviewEntry(
        ply=5, move_number=3, is_black=color == chess.BLACK, san=san,
        color=color, fen_before=fen, fen_after=after.fen(),
        best_line_before=None,
        best_line_after=LineEval(moves=[], cp=None, mate=None, depth=1),
        classification=MoveClassification(label="blunder",
                                          win_pct_before=50.0,
                                          win_pct_after=20.0, loss=30.0),
        facts=[Fact(kind=k, side=color, squares=[played.to_square])
               for k in kinds],
    )


def _stats(first_day: str):
    return {"pos1": {"solved": 1, "asked": 1, "skipped": 0,
                     "history": [first_day]}}


# --- exposure + dates -------------------------------------------------


def test_exposure_is_the_earliest_drill_date() -> None:
    stats = {"a": {"history": ["2026-12-03", "2026-12-01"]},
             "b": {"history": ["2026-11-28"]}}
    assert exposure_date(stats) == "2026-11-28"


def test_exposure_none_without_history() -> None:
    assert exposure_date({}) is None
    assert exposure_date({"a": {"solved": 1}}) is None


def test_parse_pgn_date() -> None:
    assert parse_pgn_date("2026.11.30") == "2026-11-30"
    assert parse_pgn_date("????.????.??") is None
    assert parse_pgn_date(None) is None
    assert parse_pgn_date("not a date") is None


# --- bucketing + repeat rate ------------------------------------------


def test_repeat_rate_first_seen_vs_repeat() -> None:
    # game order: the first hanging is a first sight; every hanging in
    # a LATER game repeats
    games = [[_entry()], [_entry()], [_entry()]]
    stats = repeat_stats(games)
    assert stats["weak_causes"] == 3 and stats["repeats"] == 2
    assert stats["rate"] == 2 / 3


def test_repeat_respects_game_order() -> None:
    # neither repeats: the fork is first-seen in game 1 (and a fork by
    # the mover carries no danger cause anyway), the hanging is
    # first-seen in game 2
    games = [[_entry(kinds=("fork",))], [_entry()]]
    assert repeat_stats(games)["repeats"] == 0


def test_no_cause_weak_moves_do_not_enter_the_rate() -> None:
    # a weak move with no verified danger cause cannot repeat: the
    # rate's denominator is cause-carrying weak moves only
    games = [[_entry(kinds=("fork",))], [_entry(kinds=("fork",))]]
    stats = repeat_stats(games)
    assert stats["weak_causes"] == 0 and stats["rate"] is None


def test_buckets_split_on_exposure_and_exclude_undated() -> None:
    games = [[_entry()], [_entry()], [_entry()]]
    dates = ["2026.11.20", "2026.12.05", None]
    report = lab_report(games, dates, _stats("2026-12-01"))
    assert "drill exposure 2026-12-01" in report
    assert "undated game(s) excluded" in report


# --- the honesty guards + the W10.2 sentence --------------------------


def test_no_claim_under_n5() -> None:
    before = [_entry() for _ in range(3)]
    after = [_entry() for _ in range(9)]
    dates = ["2026.11.20", "2026.12.05"]  # one per GAME
    report = lab_report([before, after], dates, _stats("2026-12-01"))
    assert "n=3" in report and "too few weak moves" in report


def test_sentence_renders_when_the_count_falls() -> None:
    # both buckets clear n>=5; hanging 6 -> 5 fell
    before = [_entry() for _ in range(6)]
    after = [_entry() for _ in range(5)]
    dates = ["2026.11.20", "2026.12.05"]  # one per GAME
    report = lab_report([before, after], dates, _stats("2026-12-01"))
    assert "hanging: 6 -> 5" in report
    assert "since drilling" in report


def test_no_sentence_when_the_count_did_not_fall() -> None:
    before = [_entry() for _ in range(6)]
    after = [_entry() for _ in range(9)]
    dates = ["2026.11.20", "2026.12.05"]  # one per GAME
    report = lab_report([before, after], dates, _stats("2026-12-01"))
    assert "since drilling" not in report


def test_no_sentence_when_a_bucket_is_under_n5() -> None:
    before = [_entry() for _ in range(6)]
    after = [_entry() for _ in range(3)]
    dates = ["2026.11.20", "2026.12.05"]  # one per GAME
    report = lab_report([before, after], dates, _stats("2026-12-01"))
    assert "since drilling" not in report
    assert "n=3" in report


def test_no_split_without_drill_history() -> None:
    report = lab_report([[_entry()]], ["2026-12-05"], {})
    assert "no drill history" in report


# --- CLI wiring -------------------------------------------------------


def test_cli_lab_end_to_end(tmp_path, capsys, monkeypatch) -> None:
    from teacher import cli
    from tests.conftest import require_stockfish
    require_stockfish()  # the engine resolves from the environment
    stats = tmp_path / "drill_stats.json"
    stats.write_text('{"pos": {"solved": 1, "asked": 1, "skipped": 0,'
                     ' "history": ["2026-12-01"]}}', encoding="utf-8")
    pgn = tmp_path / "g.pgn"
    pgn.write_text('[Event "e"]\n[Date "2026.12.05"]\n[White "W"]\n'
                   '[Black "B"]\n[Result "1-0"]\n\n'
                   "1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0\n",
                   encoding="utf-8")
    rc = cli.main(["lab", str(pgn), "--stats", str(stats),
                   "--review-time", "0.2"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "evidence lab" in out
    assert "drill exposure 2026-12-01" in out


# --- W10.2: the lab ships inside the HTML report ----------------------


def test_build_report_carries_the_lab_card() -> None:
    from teacher.report import build_report
    html = build_report([[_entry()]], "t",
                        lab_text="evidence lab (drill exposure 2026-12-01)")
    assert "Evidence lab" in html
    assert "drill exposure 2026-12-01" in html
    plain = build_report([[_entry()]], "t")
    assert "Evidence lab" not in plain


def test_cli_report_stats_flag_end_to_end(tmp_path, capsys,
                                          monkeypatch) -> None:
    from teacher import cli
    from tests.conftest import require_stockfish
    require_stockfish()
    stats = tmp_path / "drill_stats.json"
    stats.write_text('{"pos": {"solved": 1, "asked": 1, "skipped": 0,'
                     ' "history": ["2026-12-01"]}}', encoding="utf-8")
    pgn = tmp_path / "g.pgn"
    pgn.write_text('[Event "e"]\n[Date "2026.12.05"]\n[White "W"]\n'
                   '[Black "B"]\n[Result "1-0"]\n\n'
                   "1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0\n",
                   encoding="utf-8")
    out = tmp_path / "r.html"
    rc = cli.main(["report", str(pgn), "-o", str(out),
                   "--stats", str(stats), "--review-time", "0.2"])
    html = out.read_text(encoding="utf-8")
    assert rc == 0
    assert "Evidence lab" in html
    assert "drill exposure 2026-12-01" in html
