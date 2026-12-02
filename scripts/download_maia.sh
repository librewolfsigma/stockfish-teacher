#!/usr/bin/env bash
# Download the Maia weights (default: maia-1500) into weights/ next to the
# repo.  After this one-time step the product runs fully offline.
#
#   ./scripts/download_maia.sh [elo]
#
# Elo options: 1100 1200 1300 1400 1500 1600 1700 1800 1900
set -euo pipefail
ELO="${1:-1500}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/weights"
URL="https://github.com/CSSLab/maia-chess/releases/download/v1.0/maia-${ELO}.pb.gz"

mkdir -p "$DEST"
echo "Downloading maia-${ELO}.pb.gz ..."
curl -L --fail "$URL" -o "$DEST/maia-${ELO}.pb.gz"
gzip -t "$DEST/maia-${ELO}.pb.gz"

# verify against the sha256 table in teacher/config.py (single source of
# truth shared with teacher.maia.verify_maia_weights)
EXPECTED="$(PYTHONPATH="$ROOT" python3 -c "from teacher.config import MAIA_WEIGHTS_SHA256; print(MAIA_WEIGHTS_SHA256.get(${ELO}, ''))")"
ACTUAL="$(sha256sum "$DEST/maia-${ELO}.pb.gz" | cut -d' ' -f1)"
if [ -z "$EXPECTED" ]; then
  echo "No known checksum for maia-${ELO}.pb.gz; skipping verification." >&2
elif [ "$ACTUAL" != "$EXPECTED" ]; then
  echo "CHECKSUM MISMATCH for maia-${ELO}.pb.gz:" >&2
  echo "  got:      $ACTUAL" >&2
  echo "  expected: $EXPECTED" >&2
  echo "The download is corrupted or the upstream release changed; delete the file and retry." >&2
  exit 1
else
  echo "Checksum ok: ${ACTUAL:0:16}..."
fi

echo "OK: $DEST/maia-${ELO}.pb.gz ($(du -h "$DEST/maia-${ELO}.pb.gz" | cut -f1))"
echo "Run the engine with:  export MAIA_WEIGHTS=\"$DEST/maia-${ELO}.pb.gz\"  (or keep the file in weights/)"
