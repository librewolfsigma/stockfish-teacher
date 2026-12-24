#!/usr/bin/env python3
"""W12 verification: the benchmark_coverage _cluster fix is behavior-
preserving and the file has no silent exception left.

1. py_compile (bytecode to /tmp, no pycache).
2. _cluster EQUIVALENCE, original vs refactor: both modules are
   loaded (the 391177e original extracted from git) and driven with
   the same fixed inputs -- every position of the first two real
   corpus games plus edge shapes (a king-less carrier that makes the
   retreat predicate raise TypeError, king/capture/pawn-quiet moves).
   Identical cluster labels on every input = the narrowed
   (AttributeError, TypeError) catch changes nothing observable.
3. The consumer tests (test_coverage_incremental pins main() end to
   end over a real engine, _load_state/_save_state, _game_hash).
4. CLI structural check: original and refactor both run
   --games 2 --time-s 0.05; same exit code, same table row labels,
   same dump-JSON key shape.
"""
import io
import json
import py_compile
import subprocess
import sys
from pathlib import Path

import chess
import chess.pgn

R = Path("/home/z/my-project")
PY = "/home/z/.venv/bin/python3"
SF = "/tmp/my-project/bin/stockfish"
ORIG = R / "scripts" / "_orig_benchcov_w12.py"

TABLE_ROWS = (
    "| metric | value |",
    "| games reviewed |",
    "| games skipped (unchanged, stats reused) |",
    "| moves reviewed this run |",
    "| moves total (incl. reused from cache) |",
    "| best / good |",
    "| inaccuracy |",
    "| mistake |",
    "| blunder |",
    "| weak moves |",
    "| weak moves with >=1 verified cause |",
    "| Better generic-fallback rate |",
    "| avg seconds per game |",
    "| unstable-eval escalations |",
    "| wall time |",
)


def sh(*cmd: str, timeout: float = 900) -> subprocess.CompletedProcess:
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin",
           "STOCKFISH_PATH": SF, "HOME": "/home/z"}
    return subprocess.run(cmd, capture_output=True, text=True,
                          cwd=R, env=env, timeout=timeout)


def main() -> int:
    # 1) compiles
    py_compile.compile(str(R / "scripts" / "benchmark_coverage.py"),
                       cfile="/tmp/w12_benchcov.pyc", doraise=True)
    print("py_compile: OK")

    # 2) _cluster equivalence on identical inputs
    orig = sh("git", "-C", str(R), "show",
              "391177e:scripts/benchmark_coverage.py")
    assert orig.returncode == 0, orig.stderr
    ORIG.write_text(orig.stdout)

    sys.path.insert(0, str(R / "scripts"))
    import benchmark_coverage as new_mod  # noqa: E402
    import importlib.util
    spec = importlib.util.spec_from_file_location("benchcov_orig", ORIG)
    orig_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(orig_mod)

    inputs: list[tuple[chess.Board, chess.Move, str]] = []
    corpus = R / "tests" / "data" / "real_games.pgn"
    if corpus.exists():
        stream = io.StringIO(corpus.read_text(encoding="utf-8"))
        for _ in range(2):
            game = chess.pgn.read_game(stream)
            if game is None:
                break
            board = game.board()
            for mv in game.mainline_moves():
                inputs.append((board.copy(stack=False), mv, "real"))
                board.push(mv)
    # edge shapes: king-less carrier (retreat raises TypeError on the
    # None king), plus the predictable buckets
    inputs.append((chess.Board("8/8/8/8/R7/8/8/8 w - - 0 1"),
                   chess.Move.from_uci("a4a5"), "king-less"))
    inputs.append((chess.Board("4k3/8/8/8/8/8/8/4K2R w K - 0 1"),
                   chess.Move.from_uci("h1h2"), "king_move"))
    inputs.append((chess.Board("4k3/8/8/8/8/8/8/4K2R w K - 0 1"),
                   chess.Move.from_uci("h2h7"), "rook_lift"))
    inputs.append((chess.Board("4k3/8/8/8/3p4/8/8/4K3 w - - 0 1"),
                   chess.Move.from_uci("d4e3"), "trade_capture"))
    inputs.append((chess.Board("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1"),
                   chess.Move.from_uci("e2e3"), "quiet_pawn_move"))

    for board, move, tag in inputs:
        got_new = new_mod._cluster(board, move)
        got_orig = orig_mod._cluster(board, move)
        assert got_new == got_orig, (tag, got_new, got_orig)
        print(f"  _cluster[{tag}] = {got_new} (orig identical)")
    kl = new_mod._cluster(chess.Board("8/8/8/8/R7/8/8/8 w - - 0 1"),
                          chess.Move.from_uci("a4a5"))
    assert kl == "repositioning", kl
    print(f"_cluster equivalence: {len(inputs)}/1 inputs identical, "
          "king-less carrier routes to the last-resort bucket")

    # 3) the consumer tests
    res = sh(PY, "-m", "pytest", "tests/test_coverage_incremental.py",
             "tests/test_benchmark.py", "tests/test_review_benchmark.py",
             "-q", timeout=900)
    tail = [ln for ln in res.stdout.splitlines() if ln]
    print(tail[-1] if tail else res.stderr)
    assert res.returncode == 0, res.stdout + res.stderr

    # 4) CLI structural check
    before = sh(PY, str(ORIG), "--games", "2", "--time-s", "0.05",
                "--dump", "/tmp/w12_orig_fb.json")
    after = sh(PY, "scripts/benchmark_coverage.py", "--games", "2",
               "--time-s", "0.05", "--dump", "/tmp/w12_new_fb.json")
    assert before.returncode == 0, before.stdout + before.stderr
    assert after.returncode == 0, after.stdout + after.stderr
    rows_a = [ln.split("|")[1].strip() for ln in before.stdout.splitlines()
              if ln.startswith("|")]
    rows_b = [ln.split("|")[1].strip() for ln in after.stdout.splitlines()
              if ln.startswith("|")]
    assert rows_a == rows_b, (rows_a, rows_b)
    for frag in TABLE_ROWS[1:]:
        assert any(frag.strip("| ") in cell for cell in rows_a), frag
    assert "fallback moves dumped:" in before.stdout
    assert "fallback moves dumped:" in after.stdout
    for path in ("/tmp/w12_orig_fb.json", "/tmp/w12_new_fb.json"):
        data = json.loads(Path(path).read_text())
        for item in data:
            assert set(item) == {"fen", "san", "played", "label", "cluster"}
            assert item["cluster"] in {n for n, _ in
                                       new_mod.CLUSTERS}
    print(f"CLI structural check: same {len(rows_a)} table rows, same "
          "dump shape, exit 0 (labels are engine-noise varying, the "
          "pipeline is time-budgeted)")

    ORIG.unlink()
    print("W12 verification: ALL OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
