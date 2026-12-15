"""S4.2 golden-file tests: the JSON schema is pinned by a golden file and
the schema_version contract is enforced.  Rebuild the golden with
`python tests/test_json_output.py --regen` (then READ the diff)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from teacher.jsonout import SCHEMA_VERSION, dumps, review_json, summary_json  # noqa: E402
from teacher.types import Fact, LineEval  # noqa: E402

GOLDEN = ROOT / "tests" / "data" / "golden_review.json"


def _entry(**over):
    """A minimal deterministic ReviewEntry built by hand."""
    from teacher.classify import MoveClassification
    from teacher.explain import ReviewEntry

    entry = ReviewEntry(
        ply=4,
        move_number=3,
        is_black=False,
        san="Bc4",
        color=chess.WHITE,
        fen_before="r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/"
                   "RNBQKB1R w KQkq - 4 4",
        fen_after="r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/"
                  "RNBQK2R b KQkq - 5 4",
        best_line_before=LineEval(moves=[chess.Move.from_uci("g1f3")],
                                  cp=30, mate=None, depth=12),
        best_line_after=LineEval(moves=[chess.Move.from_uci("g8f6")],
                                 cp=10, mate=None, depth=12),
        classification=MoveClassification(label="inaccuracy",
                                          win_pct_before=53.0,
                                          win_pct_after=47.0, loss=6.0),
        facts=[Fact(kind="hanging", side=chess.BLACK, squares=[chess.F7],
                    data={"square": "f7"})],
        what_happened=["Your pawn on f7 is attacked and is undefended."],
        why_it_matters="after 3...g6 your win chance falls from 53% to 47%",
        better="Nf3 because it develops the knight from g1",
        escalated=False,
    )
    for key, value in over.items():
        setattr(entry, key, value)
    return entry


def test_golden_review_json() -> None:
    payload = review_json([[_entry()]])
    text = dumps(payload)
    if "--regen" in sys.argv:
        GOLDEN.write_text(text + "\n", encoding="utf-8")
        print(f"regenerated {GOLDEN}")
        return
    assert GOLDEN.exists(), "golden file missing — run with --regen once"
    assert text + "\n" == GOLDEN.read_text(encoding="utf-8"), (
        "JSON output drifted from the golden file; if the change is "
        "intended, bump SCHEMA_VERSION, update docs/JSON_SCHEMA.md and "
        "regenerate with --regen")


def test_schema_version_is_present_and_pinned() -> None:
    payload = review_json([[_entry()]])
    assert payload["schema_version"] == SCHEMA_VERSION == 1
    summary = summary_json([[_entry()]])
    assert summary["schema_version"] == 1
    assert summary["games"] == 1 and summary["moves"] == 1
    assert summary["labels"] == {"inaccuracy": 1}


def test_facts_serialize_squares_and_data() -> None:
    text = dumps(review_json([[_entry()]]))
    parsed = json.loads(text)
    move = parsed["games"][0]["moves"][0]
    assert move["facts"][0]["kind"] == "hanging"
    assert move["facts"][0]["side"] == "black"
    assert move["facts"][0]["squares"] == ["f7"]
    assert move["facts"][0]["data"] == {"square": "f7"}
    assert move["mover"] == "white"


if __name__ == "__main__":
    test_golden_review_json()
    test_schema_version_is_present_and_pinned()
    test_facts_serialize_squares_and_data()
    print("json output tests passed")


def test_confidence_breakdown_is_serialized() -> None:
    # W1.6: the confidence field carries the measured components and the
    # floor; the score is the weakest measured component (min semantics)
    from teacher.classify import MoveClassification
    payload = review_json([[_entry()]])
    conf = payload["games"][0]["moves"][0]["confidence"]
    assert conf["floor"] == 80
    assert conf["components"]["replayable"] == 100
    measured = [v for v in conf["components"].values() if v is not None]
    assert conf["score"] == min(measured)
    # a best/good move without mate flags carries NO claim at all
    good = _entry(classification=MoveClassification(label="good",
                                                    win_pct_before=53.0,
                                                    win_pct_after=52.0,
                                                    loss=1.0))
    assert review_json([[good]])["games"][0]["moves"][0]["confidence"] is None
