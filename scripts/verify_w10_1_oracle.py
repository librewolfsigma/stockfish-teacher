#!/usr/bin/env python3
"""W10.1 verification: the oracle_audit refactor is behavior-
preserving and its four RubberDuck signals are actually fixed.

1. py_compile the refactored script (bytecode to /tmp, no pycache).
2. Import side effects (the MISSING_MAIN_GUARD fix): importing the
   module in a fresh subprocess must NOT add repo paths to sys.path
   and must NOT touch the SIGALRM handler.
3. _engine_off: a healthy stub teardown stays silent; a raising stub
   logs the failure with context (the SILENT_EXCEPTION fix).
4. The three consumer test files (test_oracle_audit_fix,
   test_audit_pool, test_confidence) pass against the refactored
   module -- these pin the public names the tests import.
5. CLI structural comparison: the audit pipeline is nondeterministic
   run-to-run (DEFAULT_THREADS=2 plus the 0.4 s review budget vary
   the engine evals that gate fact detection -- this round's control
   experiment ran the UNTOUCHED 8b2cead original three times and got
   three different fact pools: fork at index 2 / index 11 / absent,
   disagreements 0 / 1 / 0).  A byte-diff is therefore unachievable
   BY NATURE for this script, original vs original included; the
   check is structural: same review games, same sample size, same
   output format, same JSON payload shape, exit 0.
"""
import contextlib
import io
import json
import os
import py_compile
import subprocess
import sys
from pathlib import Path

R = Path("/home/z/my-project")
PY = "/home/z/.venv/bin/python3"
SF = "/tmp/my-project/bin/stockfish"
ORIG = R / "scripts" / "_orig_oracle_w10_1.py"

ENV = {**os.environ, "STOCKFISH_PATH": SF}


def sh(*cmd: str, timeout: float = 1800) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True,
                          cwd=R, env=ENV, timeout=timeout)


def main() -> int:
    # 1) compiles
    py_compile.compile(str(R / "scripts" / "oracle_audit.py"),
                       cfile="/tmp/w10_1_oracle.pyc", doraise=True)
    print("py_compile: OK")

    # 2) import side effects -- fresh subprocess, module imported the
    # way the tests import it (scripts/ on the path)
    code = (
        "import sys, signal\n"
        "sys.path.insert(0, 'scripts')\n"
        "import oracle_audit\n"
        "leaked = [p for p in sys.path"
        " if p.startswith('/home/z/my-project')]\n"
        "print('leaked_paths=', leaked)\n"
        "print('sigalm_default=',"
        " signal.getsignal(signal.SIGALRM) is signal.SIG_DFL)\n"
    )
    res = sh(PY, "-c", code)
    assert res.returncode == 0, res.stderr
    assert "leaked_paths= []" in res.stdout, res.stdout
    assert "sigalm_default= True" in res.stdout, res.stdout
    print("import: no sys.path leak, no SIGALRM clobber")

    # 3) _engine_off: silent on success, logged context on failure
    sys.path.insert(0, str(R / "scripts"))
    import oracle_audit  # noqa: E402

    class _HealthyEngine:
        def __exit__(self, *exc):
            return None

    class _BrokenEngine:
        def __exit__(self, *exc):
            raise RuntimeError("boom")

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        oracle_audit._engine_off(_HealthyEngine(), "collect")
    assert buf.getvalue() == "", buf.getvalue()
    with contextlib.redirect_stdout(buf):
        oracle_audit._engine_off(_BrokenEngine(), "collect")
    assert ("collect: closing the engine failed "
            "(RuntimeError: boom)") in buf.getvalue(), buf.getvalue()
    print("_engine_off: healthy teardown silent, failure logged "
          "with context")

    # 4) the consumer test files
    res = sh(PY, "-m", "pytest",
             "tests/test_oracle_audit_fix.py", "tests/test_audit_pool.py",
             "tests/test_confidence.py", "-q", timeout=900)
    print(res.stdout.strip().splitlines()[-1] if res.stdout else res.stderr)
    assert res.returncode == 0, res.stdout + res.stderr

    # 5) CLI structural comparison (nondeterministic pipeline -- see
    # the module docstring; byte-identity was ruled out by the control
    # experiment, not by the refactor)
    orig = sh("git", "-C", str(R), "show",
              "8b2cead:scripts/oracle_audit.py")
    assert orig.returncode == 0, orig.stderr
    ORIG.write_text(orig.stdout)

    import re

    before = sh(PY, str(ORIG), "--games", "0", "--sample", "14",
                "--write-json", "/tmp/w10_1_orig.json")
    after = sh(PY, "scripts/oracle_audit.py", "--games", "0",
               "--sample", "14", "--write-json", "/tmp/w10_1_new.json")
    assert before.returncode == 0, before.stdout + before.stderr
    assert after.returncode == 0, after.stdout + after.stderr

    def _shape(out: str) -> tuple:
        lines = out.splitlines()
        facts = [ln for ln in lines if re.match(r"  \d+/14 ", ln)]
        return (
            next(ln for ln in lines if ln.startswith("oracle:"))
            .rsplit(", sample=", 1)[0],
            next(ln for ln in lines if ln.startswith("kind ")),
            next(ln for ln in lines if ln.startswith("disagreements:"))
            .split(":")[0],
            sorted(ln.split()[1] for ln in facts),
            len(facts),
        )

    hdr_a, tab_a, dis_a, kinds_a, n_a = _shape(before.stdout)
    hdr_b, tab_b, dis_b, kinds_b, n_b = _shape(after.stdout)
    assert (hdr_a, tab_a, dis_a) == (hdr_b, tab_b, dis_b)
    assert n_a == n_b == 14, (n_a, n_b)
    assert set(kinds_a) <= set(oracle_audit.KINDS_ALL)
    assert set(kinds_b) <= set(oracle_audit.KINDS_ALL)

    for path in ("/tmp/w10_1_orig.json", "/tmp/w10_1_new.json"):
        payload = json.loads(Path(path).read_text())
        assert set(payload) == {"source", "oracle_depth", "per_kind"}
        assert payload["source"] == "scripts/oracle_audit.py"
        assert payload["oracle_depth"] == oracle_audit.ORACLE_DEPTH
        assert sum(sum(v.values()) for v in payload["per_kind"].values()) == 14
        for v in payload["per_kind"].values():
            assert set(v) == {"agreed", "disagreed", "reported", "error"}
    print(f"CLI structural check: same header/table/disagreements-line "
          f"format, 14+14 facts, payload shapes equal "
          f"(original kinds {kinds_a} vs refactor kinds {kinds_b} -- "
          f"pool variance is the pipeline's own, see the control "
          f"experiment)")

    ORIG.unlink()
    print("W10.1 verification: ALL OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
