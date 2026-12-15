"""S1.3 meta-test: every registered Fact kind must have the full kit.

(a) a render template, (b) a cross-check checker or a verify_claims
branch, (c) an adversarial/cross-check exercise, (d) a Black-mirror
exercise (the kind is checked for both colors somewhere).  The registry
below is the checklist; when S3 adds a kind it MUST extend this dict, and
this test FAILS listing every kind that is registered anywhere
(teacher.features.FACT_ORDER + POSITIONAL_TEMPLATES + the structure
kinds) but misses an entry or whose referenced artifact is missing.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "teacher"
SCRIPTS = ROOT / "scripts"
TESTS = ROOT / "tests"

# kind -> test file (relative to tests/) that exercises it for BOTH colors
# (the file content must mention the kind and `chess.BLACK`)
POSITIONAL_TEST = "test_positional.py"

REGISTRY: dict[str, str] = {
    "castling": POSITIONAL_TEST,
    "promotion": POSITIONAL_TEST,
    "outpost": POSITIONAL_TEST,
    "rook_open_file": POSITIONAL_TEST,
    "passed_pawn_push": POSITIONAL_TEST,
    "passed_pawn_push_created": POSITIONAL_TEST,
    "pawn_lever_one": POSITIONAL_TEST,
    "pawn_lever_many": POSITIONAL_TEST,
    "development": POSITIONAL_TEST,
    "mobility_gain": POSITIONAL_TEST,
    "king_activity": POSITIONAL_TEST,
    "material_change": "test_p2_pipeline.py",
    "trade_quality": "test_structure.py",
    "pawn_structure_change": "test_structure.py",
    "pin_change": "test_structure.py",
    "rook_on_seventh": "test_structure.py",
    "doubled_rooks": "test_structure.py",
    "long_diagonal_bishop": "test_structure.py",
    "blocked_own_bishop": "test_structure.py",
    "edge_retreat": "test_structure.py",
    "knight_outpost": "test_structure.py",
    "centralization": "test_structure.py",
    "rook_to_open_file": "test_structure.py",
    "back_rank_weakness": "test_features_king.py",
    "missing_pawn_shield": "test_features_king.py",
    "open_file_near_king": "test_features_king.py",
    "material_balance": "test_features_material.py",
    "passed_pawn": "test_features_pawns.py",
    "isolated_pawn": "test_features_pawns.py",
    "doubled_pawns": "test_features_pawns.py",
}

CROSSCHECKED = {  # kinds exercised against independent checkers for both colors
    "hanging", "fork", "pin_absolute", "pin_relative", "skewer",
    "discovered_attack", "mate_in_1", "mate_threat", "trapped",
    "back_rank_weakness",
}


def _registered_kinds() -> set[str]:
    from teacher.features import FACT_ORDER
    from teacher.templates import POSITIONAL_TEMPLATES
    kinds = set(FACT_ORDER) | set(POSITIONAL_TEMPLATES)
    structure = SRC / "features" / "structure.py"
    if structure.exists():
        kinds |= set(re.findall(r'kind="([a-z_]+)"', structure.read_text()))
    return kinds


def test_every_registered_kind_has_the_full_kit() -> None:
    kinds = _registered_kinds()
    assert kinds, "no kinds found — registry broken"
    missing: list[str] = []
    templates_src = (SRC / "templates.py").read_text(encoding="utf-8")
    verifier_src = (SCRIPTS / "verify_claims.py").read_text(encoding="utf-8")
    for kind in sorted(kinds):
        # (a) a render template
        has_template = (f'"{kind}":' in templates_src)
        # (b) verification: cross-check checker or a verify_claims branch
        # (the branch may be a single-kind == check or a tuple membership)
        verified = (f'"{kind}"' in verifier_src or kind in CROSSCHECKED)
        # (c)+(d) adversarial + black mirror: cross-check loops run both
        # colors against independent checkers; other kinds need a registry
        # test file that mentions the kind AND chess.BLACK
        exercised = kind in CROSSCHECKED
        if not exercised:
            test_file = REGISTRY.get(kind)
            if test_file is None:
                missing.append(f"{kind}: no registry entry (add one)")
                continue
            path = TESTS / test_file
            if not path.exists():
                missing.append(f"{kind}: test file {test_file} missing")
                continue
            content = path.read_text(encoding="utf-8")
            if kind not in content:
                missing.append(f"{kind}: {test_file} does not mention it")
            elif "chess.BLACK" not in content:
                missing.append(f"{kind}: {test_file} never tests Black")
            exercised = True
        if not has_template:
            missing.append(f"{kind}: no template in templates.py")
        if not verified:
            missing.append(f"{kind}: no checker or verify_claims branch")
    assert not missing, (
        f"{len(missing)} gap(s) in the fact kit:\n  " + "\n  ".join(missing))


def test_registry_kinds_actually_exist() -> None:
    # the registry must not drift ahead of the code either
    from teacher.templates import KIND_TEMPLATES, POSITIONAL_TEMPLATES
    for kind in REGISTRY:
        assert kind in KIND_TEMPLATES or kind in POSITIONAL_TEMPLATES, \
            f"registry lists {kind} but no template exists"
