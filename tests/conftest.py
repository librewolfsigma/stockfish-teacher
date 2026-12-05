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


def make_engine(**kwargs) -> Engine:
    """An unstarted Engine resolved like the product does, for tests that
    call ``with make_engine() as eng`` instead of ``with Engine() as eng``:
    without Stockfish the test SKIPS (with a clear message) instead of
    failing inside Engine.__enter__."""
    try:
        return Engine(find_stockfish(), **kwargs)
    except FileNotFoundError as exc:
        pytest.skip(f"Stockfish not available: {exc}")


def require_stockfish() -> None:
    """Skip the calling test when no Stockfish binary is available (for
    tests that spawn engines through product functions, not fixtures)."""
    try:
        find_stockfish()
    except FileNotFoundError as exc:
        pytest.skip(f"Stockfish not available: {exc}")
