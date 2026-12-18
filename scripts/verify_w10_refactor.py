#!/usr/bin/env python3
"""W10 verification: the two RubberDuck refactors are behavior-
preserving and their guards work.

1. py_compile both refactored scripts (bytecode to /tmp, no pycache).
2. diagnose_hanging_disagreements.py: run the 8b2cead original and the
   refactor on three synthetic logs (multi-claim with interleaved drop
   lines, single claim, empty) -- outputs must be identical bytes and
   exit 0.  Log A also pins the preserved pairing quirk: the first
   drop line attaches to the file's LAST claim (gamma), not the
   adjacent one.
3. push_hf_space.py: assert_url_allowed passes the real Space URL and
   blocks http://, a foreign host, a bare hf.space host, file:// and a
   pathless string; the plain-filename guard condition rejects
   traversal shapes; build_stage() still stages the expected file set
   with the HF frontmatter (stage removed afterwards).
"""
import importlib.util
import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

R = Path("/home/z/my-project")
PY = "/home/z/.venv/bin/python3"

DIAG = R / "scripts" / "diagnose_hanging_disagreements.py"
PHS = R / "scripts" / "push_hf_space.py"

LOG_A = """audit recal s49
- src_alpha: e4 hanging @ rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1
  drops the attacker's eval by 55 cp
- src_beta: d5 hanging @ rnbqkbnr/pppppppp/8/8/3P4/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1
  drops the attacker's eval by 120 cp
- src_gamma: Ne4 hanging @ r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4
noise line that matches nothing
"""
LOG_B = ("- only_src: h7 hanging @ "
         "rnbq1bnr/pppp1ppp/8/5p2/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 3\n"
         "drops the attacker's eval by 88 cp\n")
LOG_C = ""

BLOCKED_URLS = [
    "http://bravesigma-stockfish-teacher.hf.space/health",
    "https://evil.example.com/health",
    "https://hf.space/health",
    "file:///etc/passwd",
    "/etc/passwd",
]


def sh(*cmd: str) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def main() -> int:
    # 1) both scripts compile (bytecode parked in /tmp)
    for f in (DIAG, PHS):
        py_compile.compile(str(f), cfile=f"/tmp/w10_{f.stem}.pyc",
                           doraise=True)
    print("py_compile: both OK")

    # 2) diagnose: original vs refactor, identical output on 3 logs
    orig = sh("git", "-C", str(R), "show",
              "8b2cead:scripts/diagnose_hanging_disagreements.py")
    assert orig.returncode == 0, orig.stderr
    Path("/tmp/orig_diag_w10.py").write_text(orig.stdout)
    outputs: dict[str, str] = {}
    for name, text in (("A", LOG_A), ("B", LOG_B), ("C", LOG_C)):
        log = Path(f"/tmp/w10_diag_{name}.log")
        log.write_text(text)
        before = sh(PY, "/tmp/orig_diag_w10.py", str(log))
        after = sh(PY, str(DIAG), str(log))
        assert after.returncode == 0, after.stderr
        assert before.returncode == 0, before.stderr
        assert before.stdout == after.stdout, (
            f"behavior changed on log {name}:\n--\n{before.stdout}\n"
            f"++\n{after.stdout}")
        outputs[name] = after.stdout
        print(f"diagnose log {name}: outputs identical "
              f"({len(after.stdout)} bytes)")
    assert "src_gamma Ne4 drop=55" in outputs["A"], (
        "the preserved pairing quirk did not reproduce: "
        + outputs["A"])
    assert "src_alpha e4 drop=0" in outputs["A"]
    print("pairing quirk reproduced verbatim: the first drop line "
          "lands on the file's LAST claim (gamma), not alpha")

    # 3) push_hf_space: the URL allow-list guard
    spec = importlib.util.spec_from_file_location("phs_w10", PHS)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.assert_url_allowed("https://bravesigma-stockfish-teacher.hf.space/health")
    print("allow-list: the real Space /health URL passes")
    for bad in BLOCKED_URLS:
        try:
            mod.assert_url_allowed(bad)
            raise AssertionError(f"not blocked: {bad}")
        except ValueError:
            print("blocked:", bad)

    # the plain-filename guard (CWE-73 shape check), via the real
    # function -- including the '..' case whose pathlib .name is
    # itself (the hole the first draft of this guard had)
    for bad in ("../pyproject.toml", "/etc/passwd", "..", ".", "a/b", ""):
        assert not mod.is_plain_filename(bad), bad
    for good in ("Dockerfile", "pyproject.toml", "MANIFEST.in"):
        assert mod.is_plain_filename(good), good
    print("plain-filename guard: traversal shapes rejected, "
          "plain names pass")

    # build_stage still stages the same content
    stage = mod.build_stage()
    for rel in ("Dockerfile", "pyproject.toml", "MANIFEST.in",
                "README.md", "teacher/__init__.py"):
        assert (stage / rel).is_file(), f"missing {rel}"
    readme = (stage / "README.md").read_text(encoding="utf-8")
    assert readme.startswith("---\n") and "sdk: docker" in readme
    print("build_stage: Dockerfile + pyproject + MANIFEST + teacher/ "
          "staged, README carries the HF frontmatter")
    shutil.rmtree(stage)

    print("W10 verification: ALL OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
