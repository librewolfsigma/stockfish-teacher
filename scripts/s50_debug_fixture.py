"""S50 debug: run the YOU_MISSED fixture review and dump entry 9's
classification + facts + what_happened, to see why the missed-mate
sentence no longer leads the block."""
import sys

sys.path.insert(0, "/home/z/my-project")
import chess  # noqa: E402
sys.path.insert(0, "/home/z/my-project/tests")
from conftest import require_stockfish  # noqa: E402

require_stockfish()
from teacher.engine import Engine, find_stockfish  # noqa: E402
from teacher.explain import review_pgn  # noqa: E402
import tests.test_positional_explain as tpe  # noqa: E402

with Engine(find_stockfish()) as eng:
    entries = review_pgn(tpe.YOU_MISSED_PGN, eng)
e = entries[9]
print("san:", e.san, "| label:", e.classification.label,
      "| missed_mate:", e.classification.missed_mate,
      "| walked_into:", e.classification.walked_into_mate,
      "| escalated:", e.escalated)
print("best_line_before mate:",
      e.best_line_before.mate if e.best_line_before else None)
print("best_line_after mate:",
      e.best_line_after.mate if e.best_line_after else None)
print("facts:")
for f in e.facts:
    print("  ", f.kind, f.side, f.data.get("square"), "-",
          f.data.get("reason"))
print("what_happened:")
for s in e.what_happened:
    print("  ", s[:90])
