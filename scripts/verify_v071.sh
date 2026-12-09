#!/bin/bash
# v0.7.1 release download-verify (the v0.7.0 discipline, applied to this tag):
# download BOTH assets from the PUBLIC URL, install the wheel in a fresh
# venv, then run the v0.7.1-specific smokes through the installed package:
#   1. teacher --version          -> 0.7.1
#   2. teacher drill-queue        -> rc=0 (the command that crashed the
#                                    Dec-8 scheduled run; the headline fix)
#   3. teacher drill (EOF stdin)  -> session opens with the context line
#                                    (v0.7.0 feature) + [kind] tag on the
#                                    exercising prompt, rc=0
set -euo pipefail
DL=/tmp/dl_v071
rm -rf "$DL" && mkdir -p "$DL"
BASE="https://github.com/librewolfsigma/stockfish-teacher/releases/download/v0.7.1"

echo "=== download from the public URL ==="
curl -sL -o "$DL/stockfish_teacher-0.7.1-py3-none-any.whl" \
  "$BASE/stockfish_teacher-0.7.1-py3-none-any.whl"
curl -sL -o "$DL/stockfish_teacher-0.7.1.tar.gz" \
  "$BASE/stockfish_teacher-0.7.1.tar.gz"
ls -la "$DL"
python3 -m zipfile -t "$DL/stockfish_teacher-0.7.1-py3-none-any.whl" \
  && echo "wheel zip OK"

echo "=== fresh venv, install the DOWNLOADED wheel ==="
rm -rf /tmp/venv071
python3 -m venv /tmp/venv071
/tmp/venv071/bin/pip install --quiet "$DL/stockfish_teacher-0.7.1-py3-none-any.whl"

export STOCKFISH_PATH=/tmp/my-project/bin/stockfish
export TEACHER_NO_POST=1

echo "=== smoke 1: version ==="
/tmp/venv071/bin/teacher --version

echo "=== smoke 2: drill-queue (the Dec-8 crash) ==="
cat > "$DL/blunder.pgn" <<'PGN'
[Event "smoke"]
[White "Tester"]
[Black "Tester"]

1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# 1-0
PGN
/tmp/venv071/bin/teacher drill-queue "$DL/blunder.pgn" \
  --labels missed_mate,blunder --limit 3
echo "drill-queue rc=$?"

echo "=== smoke 3: drill session context (v0.7.0 feature) ==="
/tmp/venv071/bin/teacher drill "$DL/blunder.pgn" --labels blunder \
  --stats "$DL/stats.json" < /dev/null > "$DL/drill_out.txt" 2>&1 \
  && echo "drill rc=0"
grep -cE "\[kind\]" "$DL/drill_out.txt" || true
head -20 "$DL/drill_out.txt"
