#!/usr/bin/env bash
# Download the Maia weights (default: maia-1500) into weights/ next to the
# repo.  After this one-time step the product runs fully offline.
#
#   ./scripts/download_maia.sh [elo]
#
# Elo options: 1100 1200 1300 1400 1500 1600 1700 1800 1900
set -euo pipefail

ALLOWED_ELO="1100 1200 1300 1400 1500 1600 1700 1800 1900"
ELO="${1:-1500}"

# numeric + allowlist ONLY, before anything else runs: the argument is
# passed to python as argv (never spliced into code) and lands in URLs
# and filenames, so anything outside the list is rejected outright
case " $ALLOWED_ELO " in
  *" $ELO "*) ;;
  *) echo "ERROR: ELO must be one of: $ALLOWED_ELO (got: $ELO)" >&2; exit 2 ;;
esac

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/weights"
FILE="$DEST/maia-${ELO}.pb.gz"
URL="https://github.com/CSSLab/maia-chess/releases/download/v1.0/maia-${ELO}.pb.gz"

mkdir -p "$DEST"
echo "Downloading maia-${ELO}.pb.gz ..."
curl -L --fail "$URL" -o "$FILE"
gzip -t "$FILE"

# verify against the sha256 table in teacher/config.py (single source of
# truth shared with teacher.maia.verify_maia_weights); the Elo goes to
# python as ARGV, never spliced into the code
EXPECTED="$(PYTHONPATH="$ROOT" python3 -c "from teacher.config import MAIA_WEIGHTS_SHA256; import sys; print(MAIA_WEIGHTS_SHA256.get(int(sys.argv[1]), ''))" "$ELO")"
# sha256sum is a coreutils tool; macOS only ships shasum -a 256
if command -v sha256sum >/dev/null 2>&1; then
  ACTUAL="$(sha256sum "$FILE" | cut -d' ' -f1)"
else
  ACTUAL="$(shasum -a 256 "$FILE" | cut -d' ' -f1)"
fi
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

echo "OK: $FILE ($(du -h "$FILE" | cut -f1))"
echo "Run the engine with:  export MAIA_WEIGHTS=\"$FILE\"  (or keep the file in weights/)"
