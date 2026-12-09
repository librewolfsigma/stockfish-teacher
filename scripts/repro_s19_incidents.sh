#!/bin/bash
# S19 incident repro driver: exercise the three CI surfaces that failed
# on Dec 8, locally, on the v0.7.0 code (commit c4293e6).
#   1. scheduled-review pipeline, dry-run (import -> summary -> patterns
#      -> drill-queue -> trends -> report build; no issue posted)
#   2. oracle-audit (S1.2) --sample 200
#   3. coverage benchmark (S2.2)
# Usage: repro_s19_incidents.sh [all|1|2|3]  (per-part state dirs: a
# rerun must never wipe another part's logs)
set -u
cd /home/z/my-project
PY=/home/z/.venv/bin/python3
export STOCKFISH_PATH=/tmp/my-project/bin/stockfish
PART="${1:-all}"
case "$PART" in
    all) STATE=/tmp/repro_state ;;
    1)   STATE=/tmp/repro_state_fixed ;;
    *)   STATE=/tmp/repro_state_$PART ;;
esac
rm -rf "$STATE" && mkdir -p "$STATE"

if [ "$PART" = "all" ] || [ "$PART" = "1" ]; then
    echo "=== 1. scheduled-review dry-run (TEACHER_NO_POST=1) ==="
    DEMO_USER=$("$PY" -c "from teacher.automation import DEFAULT_USER; print(DEFAULT_USER)")
    "$PY" -m teacher.cli import lichess "$DEMO_USER" --games 2 \
        --out "$STATE/seed.pgn" > "$STATE/import.log" 2>&1
    IMPORT_RC=$?
    echo "import rc=$IMPORT_RC ($(grep -c '\[Event' "$STATE/seed.pgn" 2>/dev/null || echo 0) games)"
    if [ "$IMPORT_RC" -eq 0 ] && [ -s "$STATE/seed.pgn" ]; then
        cp "$STATE/seed.pgn" "$STATE/prev_games.pgn"  # so trends has an old batch
        TEACHER_NO_POST=1 TEACHER_GAMES=2 TEACHER_STATE_DIR="$STATE" \
            "$PY" scripts/scheduled_review.py > "$STATE/review.log" 2>&1
        echo "scheduled_review rc=$?"
        grep -E "^\+|error|Error|Traceback" "$STATE/review.log" | head -8
        tail -2 "$STATE/review.log"
    else
        echo "import failed - see $STATE/import.log"; tail -5 "$STATE/import.log"
    fi
fi

if [ "$PART" = "all" ] || [ "$PART" = "2" ]; then
    echo "=== 2. oracle-audit (sample 200) ==="
    timeout 1500 "$PY" scripts/oracle_audit.py --sample 200 > "$STATE/audit.log" 2>&1
    echo "oracle_audit rc=$?"
    tail -8 "$STATE/audit.log"
fi

if [ "$PART" = "all" ] || [ "$PART" = "3" ]; then
    echo "=== 3. coverage benchmark ==="
    timeout 1500 "$PY" scripts/benchmark_coverage.py > "$STATE/coverage.log" 2>&1
    echo "benchmark_coverage rc=$?"
    tail -6 "$STATE/coverage.log"
fi
