"""Static packaging guards that run fast (no build step in the suite).

The 0.0.0 release blocker: pyproject declared dynamic = ["version"] but
never told setuptools where to read it, so the wheel shipped as 0.0.0
while teacher.__version__ said 0.1.1.  These tests pin the wiring.
"""
from __future__ import annotations

import pathlib
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_dynamic_version_is_wired_to_the_single_source() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert "version" in pyproject["project"]["dynamic"]
    attr = pyproject["tool"]["setuptools"]["dynamic"]["version"]["attr"]
    assert attr == "teacher.__version__"


def test_declared_version_matches_teacher_dunder() -> None:
    # after the fix, building with setuptools resolves exactly this value;
    # full build+twine runs in the CI packaging job and docs/RELEASE_CHECKLIST
    import sys
    sys.path.insert(0, str(ROOT))
    import teacher
    assert teacher.__version__ == "0.1.2"


def test_packages_list_covers_the_real_modules() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    packages = set(pyproject["tool"]["setuptools"]["packages"])
    top = {p.name for p in (ROOT / "teacher").glob("*.py")}
    assert "teacher" in packages
    # every top-level module lives in a listed package
    assert top, "teacher package missing"
    features = {p.name for p in (ROOT / "teacher" / "features").glob("*.py")}
    assert "teacher.features" in packages or not features


def test_python_chess_major_is_1() -> None:
    # python-chess 2.0 removed GameNode.comment (export.py appends to it);
    # the dependency pin is chess>=1.10,<2.0 — fail loudly if that pin is
    # ever loosened before the 2.x migration
    import chess
    major = int(chess.__version__.split(".")[0])
    assert major < 2, (
        f"python-chess {chess.__version__} breaks teacher/export.py "
        "(GameNode.comment removed in 2.0); migrate the export path first")
