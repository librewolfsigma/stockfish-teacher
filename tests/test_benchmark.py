"""The fact benchmark runs as part of the suite: each of the 20 famous
positions (scripts/benchmark_facts.py) carries hand-verified expectations,
and every detector change must keep matching them."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "benchmark_facts.py"


def _load_benchmark():
    spec = importlib.util.spec_from_file_location("benchmark_facts", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_benchmark = _load_benchmark()


@pytest.mark.parametrize("entry", _benchmark.ENTRIES, ids=lambda entry: entry["name"])
def test_benchmark_position(entry) -> None:
    board = _benchmark.build_board(entry)
    facts = _benchmark.collect_facts(board)
    for exp in entry["expect"]:
        matches = [f for f in facts if _benchmark.fact_matches(f, exp)]
        if exp.get("absent"):
            assert not matches, (
                f"unexpected {exp['kind']} ({exp['side']}) in {entry['name']} "
                f"[{board.fen()}]"
            )
        else:
            assert matches, (
                f"missing {exp['kind']} ({exp['side']}, squares {exp.get('squares')}, "
                f"uci {exp.get('uci')}) in {entry['name']} [{board.fen()}]"
            )
