#!/usr/bin/env bash
# Build the ZCode Sites stage for the stockfish-teacher API
# (skills/site-deploy workflow, Python-server layout).
#
# Layout: teacher/ source + vendor/ (linux x86-64 wheels, Py3.12) +
# the audited Stockfish binary shipped as <=20MB parts (the package
# contract caps one file at 25MB; the official sf_19 build is ~103MB
# with its embedded NNUE net) + start.sh that reassembles it into
# $DATA_DIR at boot (bit-for-bit the same binary the repo's audits
# measured — no rebuild, no download at runtime).
set -euo pipefail
cd "$(dirname "$0")/.."

STAGE=.zcode-site/stage
BIN="${TEACHER_SF_BIN:-/tmp/my-project/bin/stockfish}"

rm -rf "$STAGE"
mkdir -p "$STAGE"

# -- application code (allow-list copy: source only, no caches)
cp -r teacher "$STAGE/teacher"
find "$STAGE/teacher" -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true

# -- dependencies, cross-installed for linux x86-64 / CPython 3.12
#    (fastapi + uvicorn + chess are pinned to the versions the test
#    suite runs on; uvicorn WITHOUT [standard]: uvloop/httptools are
#    native extras the API does not need)
python3 -m pip install --no-compile --upgrade \
    --target "$STAGE/vendor" \
    --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 \
    --python-version 3.12 --implementation cp --only-binary=:all: \
    "fastapi==0.128.0" "uvicorn==0.44.0" "chess==1.10.0" \
    > /tmp/stage_pip.log 2>&1
tail -1 /tmp/stage_pip.log

# -- the audited engine, split to respect the per-file cap
mkdir -p "$STAGE/engine"
split -b 20m -d "$BIN" "$STAGE/engine/stockfish.part-"

# -- start.sh (from the skill's templates/python.sh, ADJUST lines set)
cat > "$STAGE/start.sh" <<'EOF'
#!/usr/bin/env bash
# ZCode Sites start.sh for the stockfish-teacher API.
# Dependencies are already in ./vendor (linux x86-64, Py3.12); the
# engine ships in ./engine/stockfish.part-* and is reassembled here.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

export PYTHONPATH="$PWD/vendor${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
export PORT="${PORT:-3000}"
# Writable but temporary storage (lost when the instance is recycled).
export DATA_DIR="${DATA_DIR:-/tmp/teacher-data}"
mkdir -p "$DATA_DIR"

# the audited sf_19 binary, reassembled bit-for-bit (the package
# contract caps one file at 25MB; ~103MB ships in 20MB parts)
ENGINE="$DATA_DIR/stockfish"
if [ ! -x "$ENGINE" ]; then
    cat engine/stockfish.part-* > "$ENGINE"
    chmod +x "$ENGINE"
fi
export STOCKFISH_PATH="$ENGINE"
export TEACHER_THREADS="${TEACHER_THREADS:-1}"
export TEACHER_HASH_MB="${TEACHER_HASH_MB:-64}"

exec python3 -m uvicorn teacher.server:app --host 0.0.0.0 --port "$PORT"
EOF
chmod +x "$STAGE/start.sh"

echo "--- stage built:"
du -sh "$STAGE" | cut -f1
find "$STAGE" -type f -size +25M | head -3
echo "(no +25M files listed above = package contract satisfied)"
