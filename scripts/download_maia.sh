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
echo "OK: $DEST/maia-${ELO}.pb.gz ($(du -h "$DEST/maia-${ELO}.pb.gz" | cut -f1))"
echo "Run the engine with:  export MAIA_WEIGHTS=\"$DEST/maia-${ELO}.pb.gz\"  (or keep the file in weights/)"
