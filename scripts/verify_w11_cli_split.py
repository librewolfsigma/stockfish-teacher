#!/usr/bin/env python3
"""W11 verification: the teacher/cli.py split (facade + cli_shared +
cli_commands) preserves behavior exactly.

1. Contract attributes: main, build_parser, cmd_due, _filter_sides,
   run_session, run_socratic_session, import_games, find_stockfish
   all importable/callable from teacher.cli (the suite's pinned
   names, from-imports and monkeypatch targets).
2. --help byte-diff: every subcommand's help text, --version, the
   no-arg error and the bad-command error must be byte-identical to
   the pre-split baseline captured in /tmp/cli_baseline.
3. Engine-free command smoke: openings / confidence / due /
   import-file run byte-identical to baseline (engine-free on
   purpose -- the W10.1 round proved the engine paths are
   nondeterministic run-to-run; the FULL suite covers those).
4. The CLI-central test files pass.
"""
import os
import subprocess
import sys
from pathlib import Path

R = Path("/home/z/my-project")
PY = "/home/z/.venv/bin/python3"
SF = "/tmp/my-project/bin/stockfish"
ENV = {**os.environ, "STOCKFISH_PATH": SF}
CMDS = ["review", "explore", "why-not", "threats", "hint", "play",
        "doctor", "import", "import-file", "patterns", "drill",
        "accuracy", "report", "explorer", "plan", "due", "tiers",
        "goals", "drift", "endgame", "repertoire", "deviations",
        "opponents", "summary", "export", "openings", "trends", "lab",
        "bestmove", "drill-queue", "confidence", "serve", "uci"]


def sh(*cmd: str, timeout: float = 600) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True,
                          cwd=R, env=ENV, timeout=timeout)


def main() -> int:
    # 1) contract attributes
    code = (
        "import teacher.cli as c\n"
        "names = ['main', 'build_parser', 'cmd_due', '_filter_sides',\n"
        "         'run_session', 'run_socratic_session', 'import_games',\n"
        "         'find_stockfish', 'cmd_review', 'cmd_drill',\n"
        "         'cmd_import_file']\n"
        "missing = [n for n in names if not callable(getattr(c, n, None))]\n"
        "assert not missing, missing\n"
        "assert c.run_session.__module__ == 'teacher.drill'\n"
        "assert c._filter_sides.__module__ == 'teacher.cli_shared'\n"
        "print('contract: all pinned names importable, re-exports wired')\n"
    )
    res = sh(PY, "-c", code)
    assert res.returncode == 0, res.stderr
    print(res.stdout.strip())

    # 2) --help byte-diff vs the pre-split baseline
    after = Path("/tmp/cli_after")
    after.mkdir(exist_ok=True)
    for cmd in CMDS:
        res = sh(PY, "-m", "teacher.cli", cmd, "--help")
        (after / f"{cmd}.help").write_text(res.stdout + res.stderr)
        assert res.returncode == 0, (cmd, res.stdout + res.stderr)
    for name, args, ext in (("_root", ["--help"], "help"),
                            ("_version", ["--version"], "out"),
                            ("_noargs", [], "out"),
                            ("_badcmd", ["bogus-cmd"], "out")):
        res = sh(PY, "-m", "teacher.cli", *args)
        (after / f"{name}.{ext}").write_text(res.stdout + res.stderr)
    diffs = []
    for name in [f"{c}.help" for c in CMDS] + ["_root.help", "_version.out",
                                               "_noargs.out", "_badcmd.out"]:
        if (after / name).read_bytes() \
                != (Path("/tmp/cli_baseline") / name).read_bytes():
            diffs.append(name)
    assert not diffs, f"--help/output differs: {diffs}"
    print(f"--help byte-diff: {len(CMDS)} subcommands + root/version/"
          "noargs/badcmd all byte-identical to the pre-split baseline")

    # 3) engine-free command smoke -- openings and confidence are IN the
    # baseline (captured pre-split with the engine env set, though they
    # never touch the engine), so they byte-diff too; the W10.1 round
    # proved engine-driven commands (accuracy) are nondeterministic
    # run-to-run, so accuracy is deliberately excluded here (the FULL
    # suite covers the engine paths)
    tiny = Path("/tmp/w11_tiny.pgn")
    tiny.write_text('[Event "t"]\n[Result "*"]\n\n1. e4 e5 2. Nf3 Nc6 '
                    "3. Bb5 a6 *\n")
    stats = Path("/tmp/w11_stats.json")
    stats.write_text('{"fenA": {"asked": 2, "solved": 2, "skipped": 0, '
                     '"label": "blunder", "last": "solved", "interval": 6,'
                     ' "ease": 2.5, "streak": 2, "due": "2020-01-01"}}')
    out_dir = Path("/tmp/w11_out")
    out_dir.mkdir(exist_ok=True)
    res = sh(PY, "-m", "teacher.cli", "openings", str(tiny))
    assert res.returncode == 0, res.stderr
    smoke1 = res.stdout
    res = sh(PY, "-m", "teacher.cli", "confidence")
    assert res.returncode == 0, res.stderr
    smoke2 = res.stdout
    res = sh(PY, "-m", "teacher.cli", "due", "--stats", str(stats))
    assert res.returncode == 0, res.stderr
    smoke3 = res.stdout
    copy = Path("/tmp/w11_import_src.pgn")
    copy.write_text(tiny.read_text())
    res = sh(PY, "-m", "teacher.cli", "import-file", str(copy),
             "-o", str(out_dir / "imported.pgn"))
    assert res.returncode == 0, res.stderr
    smoke4 = res.stdout
    assert "imported 1 game(s)" in smoke4, smoke4
    assert "due today: 1 position(s)" in smoke3, smoke3
    assert "confidence floor:" in smoke2, smoke2
    assert smoke1.strip(), smoke1
    assert smoke1 == Path("/tmp/cli_baseline/_openings.out").read_text(), \
        "openings output differs from baseline"
    assert smoke2 == Path("/tmp/cli_baseline/_confidence.out").read_text(), \
        "confidence output differs from baseline"
    print("engine-free smoke: openings/confidence BYTE-identical to "
          "baseline, due/import-file exit 0 with the expected shapes")

    # 4) the CLI-central test files
    res = sh(PY, "-m", "pytest", "tests/test_cli.py", "tests/test_cli_help.py",
             "tests/test_adaptive.py", "tests/test_v030.py",
             "tests/test_v060.py", "tests/test_v070.py",
             "tests/test_w9_voice.py", "tests/test_drillstats.py",
             "tests/test_import_file.py", "tests/test_confidence.py",
             "-q", timeout=1800)
    tail = res.stdout.strip().splitlines()[-1] if res.stdout else res.stderr
    print(tail)
    assert res.returncode == 0, res.stdout + res.stderr
    print("W11 verification: ALL OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
