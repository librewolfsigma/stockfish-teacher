"""v0.7.0: the plan resurfaced inside a training session.

drill_context() ties a drill session to the batch's top verified cause
(the SAME deterministic computation plan.top_patterns leads with), and
run_session(context=...) prints it once at session start and tags the
drill prompts that exercise it.  Every claim is derived from the same
causal-fact machinery as the pattern report; nothing is invented.
"""
from __future__ import annotations

import teacher.drill as drillmod
from teacher.config import find_stockfish
from teacher.drill import (Drill, build_drills, drill_context, run_session)
from teacher.patterns import entry_causes, pattern_counts, weak_moves
from teacher.plan import top_patterns
from conftest import require_stockfish

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

# same pair as the pattern-report test: black's 3...Nf6?? (walks into
# Qxf7#) and 5...Bxd1?? (loses to Nd5#) are deterministic blunders that
# both carry the walked_into_mate flag, so a batch with a shared cause
# exists without depending on a particular engine build's evals
TWO_GAMES = """[Event "Scholar"]
[Result "1-0"]

1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0

[Event "Legal"]
[Result "1-0"]

1. e4 e5 2. Bc4 d6 3. Nf3 Bg4 4. Nc3 g6 5. Nxe5 Bxd1 6. Bxf7+ Ke7 7. Nd5# 1-0
"""


def fake_drill(**overrides) -> Drill:
    base = dict(fen_before=START, san="f3", label="blunder",
                best_san="e4", best_uci="e2e4",
                explanation="opens the king's diagonal", move_number=1,
                is_black=False)
    base.update(overrides)
    return Drill(**base)


CONTEXT = ("session context: your top verified cause in this batch is "
           "walked_into_mate (2 weak move(s) share it) -- 1 of your "
           "2 drill(s) exercise it; that is the same teaching idea "
           "teacher plan leads with")


# -- pure, headless (run in the nosf job too) --

def test_context_printed_once_at_start(capsys) -> None:
    drills = [fake_drill(causes=frozenset({"walked_into_mate"})),
              fake_drill(san="f6")]
    replies = iter(["e4", "e4"])
    summary = run_session(drills, reply=lambda: next(replies),
                          context=CONTEXT, context_kind="walked_into_mate")
    out = capsys.readouterr().out
    assert summary == "2/2"
    assert out.count("session context") == 1
    assert "walked_into_mate" in out
    # only the drill carrying the cause is tagged
    assert "drill 1/2 [walked_into_mate]:" in out
    assert "drill 2/2 [" not in out


def test_no_context_output_unchanged(capsys) -> None:
    drills = [fake_drill(causes=frozenset({"walked_into_mate"}))]
    replies = iter(["e4"])
    assert run_session(drills, reply=lambda: next(replies)) == "1/1"
    out = capsys.readouterr().out
    assert "session context" not in out
    assert "drill 1/1 [" not in out  # backward compatible prompt line


def test_context_with_kind_but_no_matching_drill(capsys) -> None:
    # a context whose kind no drill carries would be an invented claim:
    # the tag must never appear (drill_context itself refuses to build
    # such a context; run_session only tags real causes)
    drills = [fake_drill()]
    replies = iter(["e4"])
    run_session(drills, reply=lambda: next(replies),
                context=CONTEXT, context_kind="walked_into_mate")
    out = capsys.readouterr().out
    assert "drill 1/1 [" not in out


def test_drill_context_none_for_empty_batch() -> None:
    assert drill_context([], []) is None
    assert drill_context([fake_drill()], []) is None


def test_drill_context_refuses_unexercised_claim(monkeypatch) -> None:
    # the batch HAS a top cause, but no drill carries it: the honest
    # output is None, not a line about an idea the session won't exercise
    monkeypatch.setattr(drillmod, "pattern_counts",
                        lambda weak: {"hanging": (2, (0, None))})
    # an empty game list: weak_moves yields nothing, the patched
    # pattern_counts supplies the batch's "top cause"
    assert drill_context([fake_drill()], [[]]) is None


# -- engine-backed (skip without a binary) --

def _reviewed(require_engine=None):
    require_stockfish()
    from teacher.config import REVIEW_TIME_S
    from teacher.explain import review_pgn_all
    return review_pgn_all(TWO_GAMES, require_engine, time_s=REVIEW_TIME_S)


def test_entry_causes_match_pattern_counts(engine) -> None:
    reviews = _reviewed(engine)
    weak = weak_moves(reviews)
    assert weak  # both games carry deterministic blunders
    counted = pattern_counts(weak)
    aggregated: dict[str, int] = {}
    for _index, entry in weak:
        for kind in entry_causes(entry):
            aggregated[kind] = aggregated.get(kind, 0) + 1
    assert {k: v for k, (v, _ex) in counted.items()} == aggregated


def test_build_drills_carry_verified_causes(engine) -> None:
    reviews = _reviewed(engine)
    entries = [e for game in reviews for e in game]
    drills = build_drills(entries, labels=("blunder",))
    assert drills
    by_key = {(e.fen_before, e.san): e for e in entries}
    for d in drills:
        source = by_key[(d.fen_before, d.san)]
        # build_drills must record EXACTLY entry_causes: no more, no less
        assert d.causes == frozenset(entry_causes(source))
    # the two mate-flag blunders are deterministic across builds
    assert any("walked_into_mate" in d.causes for d in drills)


def test_drill_context_matches_plan_teaching_idea(engine) -> None:
    reviews = _reviewed(engine)
    entries = [e for game in reviews for e in game]
    drills = build_drills(entries, labels=("blunder",))
    context = drill_context(drills, reviews)
    assert context is not None
    kind, text = context
    # the SAME ordering plan.top_patterns uses -> same leading kind
    plan_top = top_patterns(reviews, count=1)
    assert plan_top and kind == plan_top[0][0]
    assert kind in text and "teacher plan" in text
    sharing = sum(1 for d in drills if kind in d.causes)
    assert str(sharing) in text and str(len(drills)) in text


def test_cli_drill_resurfaces_context(engine, capsys, tmp_path,
                                      monkeypatch) -> None:
    require_stockfish()
    import teacher.cli as cli
    monkeypatch.setenv("STOCKFISH_PATH", find_stockfish())
    # script the REPLIES around the REAL run_session (stdin is captured):
    # the context wiring in cmd_drill still flows through unmodified
    real = cli.run_session
    answers = iter(["skip", "q"])

    def scripted(drills, **kwargs):
        return real(drills, reply=lambda: next(answers), **kwargs)

    monkeypatch.setattr(cli, "run_session", scripted)
    pgn = tmp_path / "scholar.pgn"
    pgn.write_text(TWO_GAMES.split("\n\n", 1)[1])
    stats = tmp_path / "stats.json"
    rc = cli.main(["drill", str(pgn), "--stats", str(stats),
                   "--review-time", "0.15"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "session context" in out          # the plan resurfaced in-session
    assert "all-time" in out                 # stats path honored
    assert stats.exists()
