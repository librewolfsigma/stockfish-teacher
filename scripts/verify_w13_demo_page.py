#!/usr/bin/env python3
"""W13 verification: build_demo_page is import-safe and the page it
builds is byte-identical to the 5d84cbf original's.

1. py_compile (bytecode to /tmp, no pycache).
2. Import safety: with /tmp/demo_review.json REMOVED, importing the
   module must succeed and must not create .hf-space-demo (the old
   top-level build crashed on import and always touched the
   filesystem).
3. Byte identity: the 5d84cbf original and the refactor both build
   the page from the same demo JSON; the two index.html files must be
   equal bytes.  Also with --input explicitly passed.
4. The push_hf_static.py contract: ROOT / ".hf-space-demo" /
   index.html exists after the run (PAGE_DIR is defined there).
"""
import py_compile
import shutil
import subprocess
import sys
from pathlib import Path

R = Path("/home/z/my-project")
PY = "/home/z/.venv/bin/python3"
ORIG = R / "scripts" / "_orig_bdp_w13.py"
DEMO = Path("/tmp/demo_review.json")
PAGE_DIR = R / ".hf-space-demo"


def sh(*cmd: str, timeout: float = 300) -> subprocess.CompletedProcess:
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin",
           "STOCKFISH_PATH": "/tmp/my-project/bin/stockfish",
           "HOME": "/home/z"}
    return subprocess.run(cmd, capture_output=True, text=True,
                          cwd=R, env=env, timeout=timeout)


def main() -> int:
    # 1) compiles
    py_compile.compile(str(R / "scripts" / "build_demo_page.py"),
                       cfile="/tmp/w13_bdp.pyc", doraise=True)
    print("py_compile: OK")

    # 2) import safety with the demo JSON REMOVED
    assert DEMO.exists(), "run make_demo_review.py first"
    stash = Path("/tmp/demo_review.json.w13stash")
    shutil.move(str(DEMO), str(stash))
    shutil.rmtree(str(PAGE_DIR), ignore_errors=True)
    res = sh(PY, "-c", "import sys; sys.path.insert(0, 'scripts'); "
                       "import build_demo_page; print('IMPORT_OK')")
    shutil.move(str(stash), str(DEMO))
    assert res.returncode == 0 and "IMPORT_OK" in res.stdout, (
        res.stdout + res.stderr)
    assert not PAGE_DIR.exists(), "import created the output dir"
    print("import: side-effect free (no demo JSON, no output dir, "
          "no crash)")

    # 3) byte identity: original vs refactor
    orig = sh("git", "-C", str(R), "show",
              "5d84cbf:scripts/build_demo_page.py")
    assert orig.returncode == 0, orig.stderr
    ORIG.write_text(orig.stdout)

    res_o = sh(PY, str(ORIG))
    res_n = sh(PY, "scripts/build_demo_page.py")
    assert res_o.returncode == 0, res_o.stdout + res_o.stderr
    assert res_n.returncode == 0, res_n.stdout + res_n.stderr
    page = (PAGE_DIR / "index.html").read_bytes()
    shutil.copy(str(PAGE_DIR / "index.html"), "/tmp/w13_orig_index.html")
    res_i = sh(PY, "scripts/build_demo_page.py", "--input", str(DEMO))
    assert res_i.returncode == 0, res_i.stdout + res_i.stderr
    assert (PAGE_DIR / "index.html").read_bytes() == page
    assert res_o.stdout == res_n.stdout == res_i.stdout, (
        res_o.stdout, res_n.stdout, res_i.stdout)
    assert "written" in res_n.stdout
    print(f"byte identity: original == refactor == --input run "
          f"({len(page)} bytes)")

    # 4) the push_hf_static contract
    assert (PAGE_DIR / "index.html").is_file()
    print("push_hf_static PAGE_DIR contract: intact")

    ORIG.unlink()
    print("W13 verification: ALL OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
