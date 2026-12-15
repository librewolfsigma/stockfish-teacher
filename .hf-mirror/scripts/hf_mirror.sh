#!/bin/bash
# S47: the HF cross-save mirror. Idempotent, run after every push to origin.
#   - main (and snapshot) = orphan root commit of the current main tip,
#     pushed via git.  main carries the code tree because pip installs
#     from the DEFAULT branch with a depth-1 clone (side branches are
#     invisible to `pip install git+...@branch`).
#   - the COMPLETE history travels as a git bundle uploaded through the
#     Hub API (the pre-receive hook refuses the early history's PDF
#     blob; restorable: `git clone repo-full-history.bundle`).
set -eu
cd /home/z/my-project
USER=$(sed -n 's/^HF_USER=//p' .env | head -1)
TOKEN=$(sed -n 's/^HF_TOKEN=//p' .env | head -1)
[ -n "$USER" ] && [ -n "$TOKEN" ] || { echo "HF creds missing in .env"; exit 1; }

TIP=$(git rev-parse main)
git checkout -q --orphan hf-snapshot-src
git add -A
git commit -q -m "S47 snapshot: tree of origin/main ${TIP} — full history travels in repo-full-history.bundle (uploaded via the Hub API; restorable with: git clone full.bundle)"
git push -q "https://${USER}:${TOKEN}@huggingface.co/${USER}/stockfish-teacher" \
    hf-snapshot-src:main hf-snapshot-src:snapshot --force
git checkout -q main
git branch -q -D hf-snapshot-src

mkdir -p /tmp/hf-mirror
git bundle create /tmp/hf-mirror/repo-full-history.bundle main
python3 - "$USER" "$TOKEN" <<'PYEOF'
import sys
from huggingface_hub import HfApi
user, token = sys.argv[1], sys.argv[2]
api = HfApi(token=token)
api.upload_file(
    path_or_fileobj="/tmp/hf-mirror/repo-full-history.bundle",
    path_in_repo="repo-full-history.bundle",
    repo_id=f"{user}/stockfish-teacher", repo_type="model",
    commit_message="S47: full-history bundle (restorable git backup)")
files = api.list_repo_files(f"{user}/stockfish-teacher", repo_type="model")
print(f"mirror verified: {len(files)} file(s) on main; bundle present: "
      f"{'repo-full-history.bundle' in files}")
PYEOF
echo "mirror done: main+snapshot=${TIP} + full-history bundle"
