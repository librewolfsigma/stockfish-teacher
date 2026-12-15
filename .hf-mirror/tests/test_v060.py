"""v0.6.0 (S18): branch/variation labeling — the designed semantics.

A PGN sideline is a HYPOTHETICAL move: it gets the candidate-move
label from the same verified machinery, but never enters the player's
record (summary/patterns/drill/accuracy/report stay mainline-only by
contract).  These tests pin: mainline reviews are byte-identical with
and without --variations, every sideline ply is labeled, the cap holds,
shared prefixes hit the cache once, export comments land on the
variation nodes exactly once per node, and the honest refusals fire."""

from __future__ import annotations

import io

import chess
import chess.pgn
import pytest

import teacher.cli as cli
from teacher.cache import AnalysisCache
from teacher.export import export_annotated
from teacher.variations import (
    enumerate_lines,
    format_variation_reviews,
    review_line,
    review_variations,
)

SIDELINE_PGN = """[Event "S18 test"]
[White "Tester"]
[Black "Tester"]

1. e4 e5 2. Nf3 Nc6 3. Bb5 (3. Bc4 f6 (3... Nf6)) 3... a6 4. Ba4 Nf6 5. O-O *
"""


def _parse(pgn_text: str) -> chess.pgn.Game:
    return chess.pgn.read_game(io.StringIO(pgn_text))


@pytest.fixture()
def engine():
    from tests.conftest import require_stockfish
    from teacher.engine import Engine
    require_stockfish()
    with Engine() as eng:
        yield eng


def test_enumerate_lines_finds_sidelines_and_cap() -> None:
    game = _parse(SIDELINE_PGN)
    mainline = list(game.mainline_moves())
    lines = enumerate_lines(game)
    assert len(lines) == 2  # Bc4-f6 line and the nested Bc4-Nf6 line
    for bp, path in lines:
        assert bp == 4  # 1.e4 e5 2.Nf3 Nc6 is shared; Bc4 departs
        assert path[bp] != mainline[bp]
    assert enumerate_lines(game, cap=1) == lines[:1]
    plain = chess.pgn.Game()
    plain.add_line([chess.Move.from_uci("e2e4"),
                    chess.Move.from_uci("e7e5")])
    assert enumerate_lines(plain) == []  # no sidelines, no lines


def test_mainline_review_is_unchanged_by_the_flag(engine) -> None:
    from teacher.explain import review_pgn_all
    # CI failure (run 48318607193, job test (3.11), 1 failed / 558 passed):
    # the old form compared TWO INDEPENDENT 0.15s/move engine passes and
    # demanded byte-identical labels — stockfish at fixed TIME is
    # nondeterministic under runner load, and the Ruy Lopez 5...a6
    # near-tie flipped best->good on the second pass (same flake family
    # as the S18d startpos pin).  The property under test is that the
    # --variations flow must not change the mainline review, so the
    # honest form analyzes the mainline ONCE into a cache, runs the
    # variation review against that same cache, then re-reads the
    # mainline (all cache hits): byte-identical unless the variation
    # review poisoned or displaced a mainline entry.
    cache = AnalysisCache()
    plain = review_pgn_all(SIDELINE_PGN, engine, cache=cache, time_s=0.15)
    game = _parse(SIDELINE_PGN)
    vrs = review_variations(game, engine, cache, time_s=0.15)
    with_var = review_pgn_all(SIDELINE_PGN, engine, cache=cache, time_s=0.15)
    # mainline entries identical after the variation review
    assert [(e.san, e.classification.label) for e in with_var[0]] == \
           [(e.san, e.classification.label) for e in plain[0]]
    # every sideline ply labeled, count matches the path
    assert len(vrs) == 2
    for vr in vrs:
        assert len(vr.entries) == len(vr.path)
        assert vr.branch_ply == 4
        assert all(e.san for e in vr.entries)


def test_sideline_candidate_gets_an_honest_label(engine) -> None:
    game = _parse(SIDELINE_PGN)
    cache = AnalysisCache()
    vrs = review_variations(game, engine, cache, time_s=0.15)
    f6_line = next(vr for vr in vrs
                   if vr.path[-1] == chess.Move.from_uci("f7f6"))
    f6_entry = f6_line.entries[-1]
    assert f6_entry.san == "f6"
    # 3.Bc4 f6?? loses to the Qh5 family: no engine at any depth calls
    # this the best move; the label is a real weak-move label
    assert f6_entry.classification.label in ("inaccuracy", "mistake",
                                             "blunder")
    # an honest improvement is named (which one is the engine's call —
    # Bc5 (development) and Nf6 (the Qh5 family) are both defensible)
    assert (f6_entry.better or "").startswith("Better:")


def test_shared_prefix_hits_the_cache(engine) -> None:
    game = _parse(SIDELINE_PGN)
    cache = AnalysisCache()
    vrs = review_variations(game, engine, cache, time_s=0.15)
    total_plies = sum(len(vr.entries) for vr in vrs)
    # the two lines share 1.e4 e5 2.Nf3 Nc6 3.Bc4: those plies must be
    # cache hits, so unique analyses stay below the ply count
    assert cache.hits > 0
    assert cache.misses < total_plies


def test_export_comments_land_once_per_variation_node(engine) -> None:
    game = _parse(SIDELINE_PGN)
    cache = AnalysisCache()
    vrs = review_variations(game, engine, cache, time_s=0.15)
    out = export_annotated([[]], SIDELINE_PGN, [vrs])
    exported = _parse(out)
    # walk to the shared branch node 3.Bc4 (sits on BOTH lines)
    node = exported
    for uci in ("e2e4", "e7e5", "g1f3", "b8c6"):
        node = next(c for c in node.variations if c.move.uci() == uci)
    c6_node = node
    bc4_node = next(c for c in node.variations if c.move.uci() == "f1c4")
    assert bc4_node.comment.count("(variation)") == 1
    f6_node = next(c for c in bc4_node.variations if c.move.uci() == "f7f6")
    assert "(variation)" in f6_node.comment
    assert f6_node.comment  # the blunder explanation rides along
    # mainline untouched: 3.Bb5 (best) carries no comment
    bb5 = next(c for c in c6_node.variations if c.move.uci() == "f1b5")
    assert bb5.comment == ""


def test_format_variation_reviews_renders_and_skips_empty(engine) -> None:
    game = _parse(SIDELINE_PGN)
    cache = AnalysisCache()
    vrs = review_variations(game, engine, cache, time_s=0.15)
    text = format_variation_reviews(vrs)
    assert "VARIATIONS" in text
    assert "branches at move 3" in text
    assert format_variation_reviews([]) == ""


def test_cli_review_json_and_parallel_refuse_variations(
        capsys, tmp_path, monkeypatch) -> None:
    # cli.main() runs find_stockfish() early for every non-doctor command
    # (the clear download-message gate) — without a binary that gate fires
    # before cmd_review's refusals, which is correct CLI behavior but
    # untestable through main().  Patch the gate to exercise the refusal
    # contract in isolation (this test must pass in the nosf CI job too).
    monkeypatch.setattr(cli, "find_stockfish", lambda *a, **k: "/bin/true")
    pgn = tmp_path / "g.pgn"
    pgn.write_text(SIDELINE_PGN)
    # refusal happens BEFORE any engine work
    assert cli.main(["review", str(pgn), "--variations",
                     "--format", "json"]) == 1
    assert "JSON schema" in capsys.readouterr().err
    assert cli.main(["review", str(pgn), "--variations", "--jobs", "2"]) == 1
    assert "--jobs" in capsys.readouterr().err


def test_cli_export_roundtrip(tmp_path) -> None:
    from tests.conftest import require_stockfish
    require_stockfish()
    pgn = tmp_path / "g.pgn"
    pgn.write_text(SIDELINE_PGN)
    out = tmp_path / "out.pgn"
    assert cli.main(["export", str(pgn), "--variations",
                     "-o", str(out)]) == 0
    text = out.read_text()
    assert text.count("(variation)") >= 2  # branch node once + f6 + nested
    # the re-parsed output keeps its tree structure
    assert _parse(text).variations[0].variations
