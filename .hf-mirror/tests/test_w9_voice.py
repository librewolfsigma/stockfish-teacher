"""W9.1 tone bands + W9.2 Socratic drill templates (test-first).

W9.1: the coach voice adapts to the learner's MEASURED accuracy —
the band comes from the same Lichess-formula accuracy module that
renders the accuracy report (accuracy.py), never from a separate
estimate.  Three bands (encourage < TONE_ENCOURAGE_BELOW,
precision >= TONE_PRECISION_ABOVE, grow between); the band picks a
framing line printed with the accuracy report.  The A3 shame-scan
is re-run as a TEST: every learner-facing template — the tone notes
AND the existing sentence table — is scanned for shame words, so a
wording regression fails CI.

W9.2: Socratic drill prompts — a question template keyed by the
drill's verified cause, asked BEFORE the reveal; the reveal stays
exactly the existing verified answer line (reveal_line).  A cause
with no honest question template falls back to the plain drill
prompt with the gap STATED (no invented questions); --socratic is
opt-in and off by default.
"""
from __future__ import annotations

import chess

from teacher.accuracy import game_accuracy
from teacher.classify import MoveClassification
from teacher.explain import ReviewEntry
from teacher.tone import (SHAME_WORDS, TONE_NOTES, tone_band, tone_line,
                          tone_note)


def _entry(before: float, after: float) -> ReviewEntry:
    """A minimal real ReviewEntry: accuracy reads only the
    classification's win% pair."""
    return ReviewEntry(
        ply=1, move_number=1, is_black=False, san="Kb1",
        color=chess.WHITE,
        fen_before="8/8/8/8/8/8/8/K6k w - - 0 1",
        fen_after="8/8/8/8/8/8/8/1K5k w - - 0 1",
        best_line_before=None, best_line_after=None,
        classification=MoveClassification(
            label="inaccuracy", win_pct_before=before,
            win_pct_after=after, loss=max(0.0, before - after)))


# --- W9.1: bands from the same accuracy module -----------------------


def test_band_thresholds_match_config() -> None:
    from teacher import config
    assert tone_band(config.TONE_ENCOURAGE_BELOW - 0.1) == "encourage"
    assert tone_band(config.TONE_PRECISION_ABOVE + 0.1) == "precision"
    middle = (config.TONE_ENCOURAGE_BELOW + config.TONE_PRECISION_ABOVE) / 2
    assert tone_band(middle) == "grow"


def test_band_is_measured_accuracy_from_the_same_module() -> None:
    acc = game_accuracy([_entry(90.0, 50.0)])
    assert 0.0 <= acc <= 100.0
    assert tone_band(acc) == tone_band(acc)          # deterministic
    assert tone_band(acc) in ("encourage", "grow", "precision")


def test_tone_note_lines_per_band() -> None:
    assert set(TONE_NOTES) == {"encourage", "grow", "precision"}
    for band in TONE_NOTES:
        note = tone_note(band)
        assert note.startswith("tone: ")
        assert band in note


def test_accuracy_report_carries_the_tone_line() -> None:
    from teacher.accuracy import accuracy_report
    report = accuracy_report([[_entry(50.0, 50.0)]])
    assert "accuracy" in report
    assert "tone: " in report                        # the band is published
    band = tone_band(game_accuracy([_entry(50.0, 50.0)]))
    assert band in report                            # the same band


def test_tone_line_quotes_the_measured_accuracy() -> None:
    line = tone_line(78.4)
    assert line.startswith("tone: ") and "78.4" in line


def test_no_shame_words_in_any_tone_template() -> None:
    for band, note in TONE_NOTES.items():
        for word in SHAME_WORDS:
            assert word not in note.lower(), (band, word)


def test_shame_scan_covers_the_shared_sentence_table() -> None:
    # the A3 re-run: the scan must cover the templates the learner
    # actually sees next to the tone line, not just the new ones
    from teacher.templates import (BETTER, KIND_TEMPLATES,
                                   MISSED_MATE_SENTENCE, MOVE_HEADER,
                                   WHAT_HAPPENED, WHY_IT_MATTERS,
                                   WALKED_INTO_MATE_SENTENCE)
    texts = [MOVE_HEADER, WHAT_HAPPENED, WHY_IT_MATTERS, BETTER,
             MISSED_MATE_SENTENCE, WALKED_INTO_MATE_SENTENCE,
             *KIND_TEMPLATES.values()]
    assert len(texts) > 10
    for text in texts:
        for word in SHAME_WORDS:
            assert word not in text.lower(), word


# --- W9.2: Socratic drill prompts ------------------------------------


def _drill(causes):
    from teacher.drill import Drill
    return Drill(
        fen_before="8/8/8/8/8/8/8/K6k w - - 0 1", san="Kb1", label="blunder",
        best_san="Kc1", best_uci="a1c1",
        explanation="it hangs the queen", move_number=1, is_black=False,
        causes=frozenset(causes))


def test_socratic_prompt_for_known_causes() -> None:
    from teacher.drill import socratic_prompt
    for cause in ("hanging", "back_rank", "fork", "trapped"):
        question = socratic_prompt(_drill([cause]))
        assert question is not None and question.endswith("?")
        assert "answer" not in question.lower()      # no leak


def test_socratic_prompt_none_for_unknown_cause() -> None:
    from teacher.drill import socratic_prompt
    assert socratic_prompt(_drill(["cause_without_template"])) is None


def test_socratic_prompt_prefers_the_first_known_cause() -> None:
    from teacher.drill import socratic_prompt
    drill = _drill(["cause_without_template", "hanging"])
    assert socratic_prompt(drill) == socratic_prompt(_drill(["hanging"]))


def _reply_then_eof(*answers: str):
    """reply() that hands out `answers`, then EOF (run_session quits
    cleanly on EOF -- an endless empty reply would loop forever)."""
    queue = iter(answers)

    def reply(prompt: str = "") -> str:
        try:
            return next(queue)
        except StopIteration:
            raise EOFError from None

    return reply


def test_socratic_session_reveal_is_the_verified_answer(capsys) -> None:
    from teacher import drill
    out_lines = []
    drill.run_socratic_session([_drill(["hanging"])],
                               reply=_reply_then_eof("Ka2"),
                               say=out_lines.append)
    text = "\n".join(out_lines)
    assert "?" in text                          # the question was asked
    assert "it hangs the queen" in text         # the verified answer
    assert text.index("?") < text.index("it hangs the queen")


def test_socratic_session_falls_back_honestly(capsys) -> None:
    from teacher import drill
    out_lines = []
    drill.run_socratic_session([_drill(["cause_without_template"])],
                               reply=_reply_then_eof("Ka2"),
                               say=out_lines.append)
    text = "\n".join(out_lines)
    assert "no socratic question for this cause" in text
    assert "it hangs the queen" in text         # the reveal still lands


def test_socratic_prompt_deterministic() -> None:
    from teacher.drill import socratic_prompt
    assert socratic_prompt(_drill(["hanging"])) == \
        socratic_prompt(_drill(["hanging"]))


def test_cli_drill_socratic_flag_end_to_end(tmp_path, capsys,
                                            monkeypatch) -> None:
    from teacher import cli
    from tests.conftest import require_stockfish
    require_stockfish()  # the engine resolves from the environment;
    # a hardcoded sandbox path fails on CI where the binary lives
    # elsewhere (S38 lesson)
    called: dict[str, bool] = {}
    monkeypatch.setattr(cli, "run_session", lambda *a, **k: "0/0")

    def fake_socratic(*a, **k):
        called["socratic"] = True
        return "0/0"

    monkeypatch.setattr(cli, "run_socratic_session", fake_socratic)
    pgn = tmp_path / "g.pgn"
    pgn.write_text(
        '[Event "e"]\n[White "W"]\n[Black "B"]\n[Result "1-0"]\n\n'
        "1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0\n",
        encoding="utf-8")
    rc = cli.main(["drill", str(pgn), "--socratic",
                   "--review-time", "0.2"])
    assert rc == 0 and called.get("socratic") is True


def test_cli_drill_without_socratic_keeps_the_plain_session(
        tmp_path, capsys, monkeypatch) -> None:
    from teacher import cli
    from tests.conftest import require_stockfish
    require_stockfish()
    called: dict[str, bool] = {}
    monkeypatch.setattr(cli, "run_socratic_session",
                        lambda *a, **k: called.setdefault("socratic", True))
    monkeypatch.setattr(cli, "run_session",
                        lambda *a, **k: called.setdefault("plain", True))
    pgn = tmp_path / "g.pgn"
    pgn.write_text(
        '[Event "e"]\n[White "W"]\n[Black "B"]\n[Result "1-0"]\n\n'
        "1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0\n",
        encoding="utf-8")
    rc = cli.main(["drill", str(pgn), "--review-time", "0.2"])
    assert rc == 0
    assert called.get("plain") is True and "socratic" not in called
