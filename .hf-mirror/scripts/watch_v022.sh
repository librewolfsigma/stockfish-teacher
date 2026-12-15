#!/bin/bash
# Polls the two v0.2.2 runs (CI on main + release on the tag) until both
# complete; then prints the draft-release info.  Token is read from the
# git-ignored .env, never echoed.
cd /home/z/my-project
export GH_TOKEN=$(grep -E '^GH_TOKEN=' .env | head -1 | cut -d= -f2-)
REPO=librewolfsigma/stockfish-teacher
CI_RUN=47933601452
REL_RUN=47933601103
PY=/home/z/.venv/bin/python3

while :; do
  CI_STATUS=$(curl -s -H "Authorization: Bearer $GH_TOKEN" \
    "https://api.github.com/repos/$REPO/actions/runs/$CI_RUN" \
    | $PY -c "import json,sys; r=json.load(sys.stdin); print(r['status'], r['conclusion'])")
  REL_STATUS=$(curl -s -H "Authorization: Bearer $GH_TOKEN" \
    "https://api.github.com/repos/$REPO/actions/runs/$REL_RUN" \
    | $PY -c "import json,sys; r=json.load(sys.stdin); print(r['status'], r['conclusion'])")
  echo "$(date +%H:%M:%S) CI: $CI_STATUS | release: $REL_STATUS"
  case "$CI_STATUS $REL_STATUS" in
    *completed*completed*) break ;;
  esac
  sleep 60
done

echo "=== final ==="
echo "CI run: $CI_STATUS"
echo "release run: $REL_STATUS"
if [[ "$REL_STATUS" == *success* ]]; then
  curl -s -H "Authorization: Bearer $GH_TOKEN" \
    "https://api.github.com/repos/$REPO/releases" | $PY -c "
import json,sys
for r in json.load(sys.stdin):
    print(r['tag_name'], 'draft' if r['draft'] else 'published', repr(r['name'])[:50],
          [a['name'] for a in r.get('assets', [])])"
fi
