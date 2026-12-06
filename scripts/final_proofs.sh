#!/bin/bash
# S6 final proofs — every proof prints its own fenced evidence.
set -u
cd /home/z/my-project
SF=/home/z/my-project/sf/stockfish/stockfish-ubuntu-x86-64

echo "=== PROOF 1: full suite WITH Stockfish ==="
STOCKFISH_PATH=$SF python -m pytest tests/ -q 2>&1 | tail -3

echo "=== PROOF 2: suite with Stockfish HIDDEN (0 failed) ==="
env -u STOCKFISH_PATH PATH="/usr/bin:/bin:$PATH" \
    STOCKFISH_PATH= python -m pytest tests/ -q 2>&1 | tail -3

echo "=== PROOF 3: every gate script ==="
for g in gate_hygiene gate_file_modes gate_claims gate_runner_labels; do
    python3 scripts/$g.py
done

echo "=== PROOF 4: wheel from HEAD, clean venv, run from another dir ==="
rm -rf /tmp/s6wheel /tmp/s6venv && mkdir -p /tmp/s6wheel
pip wheel --no-deps --quiet -w /tmp/s6wheel .
python -m venv /tmp/s6venv
/tmp/s6venv/bin/pip install --quiet /tmp/s6wheel/*.whl
cd /tmp && /tmp/s6venv/bin/teacher --version && /tmp/s6venv/bin/teacher doctor; echo "doctor exit=$?"

cd /home/z/my-project
echo "=== PROOF 5: scripts-only 100755 ==="
git ls-tree -r HEAD | awk '$1=="100755" {print $4}'
count=$(git ls-tree -r HEAD | awk '$1=="100755"' | grep -cv "	scripts/")
echo "non-scripts executables: $count (must be 0)"

echo "=== PROOF 6: delivery bundle freshness ==="
git bundle create download/delivery/master.bundle origin/main..main --quiet 2>/dev/null
git bundle list-heads download/delivery/master.bundle
git rev-parse --short HEAD
