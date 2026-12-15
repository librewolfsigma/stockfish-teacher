#!/bin/bash
# S44 release rehearsal: the 0.8.0 wheel from a FRESH venv runs the whole
# user journey on a real 12-game corpus — every headline command, rc +
# output captured, honest outputs quoted into PROGRESS afterwards.
set -u
R=/tmp/rehearsal
rm -rf "$R" && mkdir -p "$R"
T=/tmp/venv-rel/bin/teacher
export STOCKFISH_PATH=/tmp/my-project/bin/stockfish
export TEACHER_NO_POST=1

# 1. a 12-game rehearsal corpus (real_games.pgn holds 120; the rehearsal
#    exercises every command, it does not re-run the coverage round)
/home/z/.venv/bin/python3 - <<'PYEOF'
import pathlib
text = pathlib.Path("/home/z/my-project/tests/data/real_games.pgn").read_text()
games = ("[Event " + text).split("\n\n[Event ")[1:]
out = "\n\n".join(g.strip() for g in games[:12]) + "\n"
pathlib.Path("/tmp/rehearsal/corpus.pgn").write_text(out)
print(f"corpus: {min(12, len(games))} of {len(games)} games")
PYEOF

run() {  # run NAME ARGS...
  local name="$1"; shift
  timeout 900 "$@" > "$R/$name.log" 2>&1
  local rc=$?
  local lines=$(wc -l < "$R/$name.log")
  printf "%-12s rc=%-3s %5s lines\n" "$name" "$rc" "$lines"
}

run review     $T review "$R/corpus.pgn" --workers 2 --cache "$R/cache.json"
run drill      bash -c "for i in \$(seq 1 300); do echo b; done | $T drill '$R/corpus.pgn' --cache '$R/cache.json' --stats '$R/stats.json'"
run due        $T due --stats "$R/stats.json"
run plan       $T plan "$R/corpus.pgn" --stats "$R/stats.json" --cache "$R/cache.json"
run repertoire $T repertoire "$R/corpus.pgn" --cache "$R/cache.json"
run deviations $T deviations "$R/corpus.pgn" --cache "$R/cache.json"
run opponents  $T opponents "$R/corpus.pgn" --cache "$R/cache.json"
run tiers      $T tiers "$R/corpus.pgn" --cache "$R/cache.json"
run goals      $T goals "$R/corpus.pgn" --cache "$R/cache.json"
run lab        $T lab "$R/corpus.pgn" --stats "$R/stats.json"
run report     $T report "$R/corpus.pgn" --stats "$R/stats.json" --cache "$R/cache.json" -o "$R/report.html"
run confidence $T confidence
run doctor     $T doctor
echo "=== key honest-output lines:"
grep -m2 "too few weak moves\|no rate" "$R/lab.log" 2>/dev/null
grep -m3 "floor\|PASS\|FAIL" "$R/confidence.log" 2>/dev/null | head -3
grep -m1 "imported\|drill queue\|Evidence" "$R/plan.log" "$R/drill.log" "$R/report.log" 2>/dev/null | head -4
ls -la "$R/report.html" 2>/dev/null | awk '{print "report bytes:", $5}'
