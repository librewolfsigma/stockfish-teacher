"""Shared pytest fixtures.

The engine fixture resolves Stockfish exactly like the product does:
STOCKFISH_PATH environment variable first, then PATH.  Tests skip with a
clear message when no binary is installed, so the suite still passes on a
machine that only exercises pure-chess logic.
"""
from __future__ import annotations

import os

import pytest

from teacher.config import find_stockfish
from teacher.engine import Engine


@pytest.fixture(scope="session")
def stockfish_path() -> str:
    try:
        return find_stockfish()
    except FileNotFoundError as exc:
        pytest.skip(f"Stockfish not available: {exc}")


@pytest.fixture(scope="session")
def engine(stockfish_path: str) -> Engine:
    """One engine process shared by the whole test session (spec rule: reuse)."""
    with Engine(stockfish_path) as eng:
        yield eng
