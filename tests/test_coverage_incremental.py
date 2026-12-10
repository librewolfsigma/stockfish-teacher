"""W8.2 incremental corpus review: only new/changed games re-analyse.

The per-game state file keys each game's stored aggregates by the hash
of its movetext + review time + engine identity (engine-aware: another
engine build re-reviews everything).  The coverage table must state
reviewed vs skipped counts HONESTLY (the roadmap guard): the metrics
rows separate this run's reviewed games from the reused cached stats.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_SCRIPT = (Path(__file__).resolve().parent.parent / "scripts"
           / "benchmark_coverage.py")


def _load():
    spec = importlib.util.spec_from_file_location("benchmark_coverage",
                                                  _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MODULE = _load()

TWO_GAMES = """[Event "Scholar"]
[Result "1-0"]

1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0

[Event "Legal"]
[Result "1-0"]

1. e4 e5 2. Bc4 d6 3. Nf3 Bg4 4. Nc3 g6 5. Nxe5 Bxd1 6. Bxf7+ Ke7 7. Nd5# 1-0
"""


def test_game_hash_is_content_and_params_sensitive() -> None:
    h = MODULE._game_hash("1. e4 e5 *", 0.2, "Stockfish 17.1")
    assert h == MODULE._game_hash("1. e4 e5 *", 0.2, "Stockfish 17.1")
    assert h != MODULE._game_hash("1. e4 e6 *", 0.2, "Stockfish 17.1")
    assert h != MODULE._game_hash("1. e4 e5 *", 0.3, "Stockfish 17.1")
    assert h != MODULE._game_hash("1. e4 e5 *", 0.2, "Stockfish 16")


def test_state_round_trip_and_corrupt(tmp_path) -> None:
    path = str(tmp_path / "state.json")
    assert MODULE._load_state(path) == {}       # missing file: empty
    MODULE._save_state(path, {"a": {"moves": 3}})
    assert MODULE._load_state(path) == {"a": {"moves": 3}}
    broken = tmp_path / "broken.json"
    broken.write_text("{{{", encoding="utf-8")
    assert MODULE._load_state(str(broken)) == {}  # corrupt: re-review all


def test_incremental_end_to_end(tmp_path, capsys, monkeypatch) -> None:
    from conftest import require_stockfish
    require_stockfish()
    corpus = tmp_path / "corpus.pgn"
    corpus.write_text(TWO_GAMES, encoding="utf-8")
    monkeypatch.setattr(MODULE, "CORPUS", corpus)
    state = str(tmp_path / "state.json")
    dump = str(tmp_path / "fb.json")
    argv = ["benchmark_coverage.py", "--time-s", "0.05",
            "--state", state, "--dump", dump]
    monkeypatch.setattr(sys, "argv", argv)

    assert MODULE.main() == 0
    out1 = capsys.readouterr().out
    assert "| games reviewed | 2 |" in out1
    assert "| games skipped (unchanged, stats reused) | 0 |" in out1
    assert "| moves reviewed this run |" in out1
    assert "| moves total (incl. reused from cache) |" in out1
    first_dump = Path(dump).read_text(encoding="utf-8")

    # nothing changed: everything skipped, the same aggregates, no new
    # engine review (the fallback dump is served from the state too)
    assert MODULE.main() == 0
    out2 = capsys.readouterr().out
    assert "| games reviewed | 0 |" in out2
    assert "| games skipped (unchanged, stats reused) | 2 |" in out2
    for metric in ("best / good", "weak moves |",
                   "unstable-eval escalations"):
        assert metric in out2
    assert Path(dump).read_text(encoding="utf-8") == first_dump

    # one game changed: exactly it is re-reviewed, the other is skipped
    changed = TWO_GAMES.replace("3. Qh5", "3. Qf3")
    corpus.write_text(changed, encoding="utf-8")
    assert MODULE.main() == 0
    out3 = capsys.readouterr().out
    assert "| games reviewed | 1 |" in out3
    assert "| games skipped (unchanged, stats reused) | 1 |" in out3
    # the state file now holds two entries again (the changed game refreshed)
    saved = json.loads(Path(state).read_text(encoding="utf-8"))
    assert len(saved) == 2
