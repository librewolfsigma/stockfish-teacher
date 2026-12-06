"""S4.3 tests: --jobs N must be deterministic (identical output to
--jobs 1 on a deterministic engine), preserve the input game order, and
merge worker caches without corruption."""
from __future__ import annotations

import chess

from teacher.cache import AnalysisCache
from teacher.jsonout import dumps, review_json
from teacher.parallel import review_many
from teacher.types import Analysis, LineEval

THREE_GAMES = """
[Event "j1"]
[Result "*"]

1. e4 e5 2. Nf3 Nc6 *

[Event "j2"]
[Result "*"]

1. d4 d5 *

[Event "j3"]
[Result "*"]

1. c4 *
"""


class DeterministicEngine:
    """Engine stand-in: PV = the board's first legal move (per board)."""

    def analyse(self, board, *, depth=None, time_s=None, multipv=1):
        move = next(iter(board.legal_moves))
        return Analysis(fen=board.fen(),
                        lines=[LineEval(moves=[move], cp=20, mate=None,
                                        depth=10)])

    def identity(self) -> str:
        return "deterministic-fake 1.0"


def test_jobs_output_is_identical_and_ordered() -> None:
    one = review_many(THREE_GAMES, DeterministicEngine, jobs=1)
    many = review_many(THREE_GAMES, DeterministicEngine, jobs=3)
    assert dumps(review_json(one)) == dumps(review_json(many))
    # game order preserved: the first move of game 1 is e4, game 2 d4,
    # game 3 c4
    firsts = [entries[0].san for entries in many]
    assert firsts == ["e4", "d4", "c4"]
    assert [len(entries) for entries in many] == [4, 2, 1]


def test_worker_caches_merge_into_the_callers_cache() -> None:
    cache = AnalysisCache()
    review_many(THREE_GAMES, DeterministicEngine, jobs=3, cache=cache)
    # every analysed position must be reachable from the merged cache
    # (key construction is the cache's business; assert on the fens;
    # the three games share their start position, so uniques < 7)
    assert len(cache._store) >= 5
    fens = {key.fen for key in cache._store}
    for fen in ("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
                "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
                "rnbqkbnr/pppppppp/8/8/3P4/8/PPP1PPPP/RNBQKBNR b KQkq - 0 1",
                "rnbqkbnr/pppppppp/8/8/2P5/8/PP1PPPPP/RNBQKBNR b KQkq - 0 1"):
        assert fen in fens, fen


def test_jobs_beyond_game_count_degrades_gracefully() -> None:
    many = review_many(THREE_GAMES, DeterministicEngine, jobs=8)
    assert [entries[0].san for entries in many] == ["e4", "d4", "c4"]


def test_split_round_robin_preserves_the_game_set() -> None:
    from teacher.parallel import _split_games
    chunks = _split_games(THREE_GAMES, 2)
    # 2 workers: w0 gets games 0 and 2, w1 gets game 1
    joined = "\n\n".join(chunks)
    for tag in ("j1", "j2", "j3"):
        assert tag in joined
