#!/bin/bash
# Poll a GitHub Actions run's job statuses (token from git-ignored .env, never printed).
# usage: ci_poll.sh <run_id>
set -u
REPO="librewolfsigma/stockfish-teacher"
T=$(sed -n 's/^GH_TOKEN=//p' /home/z/my-project/.env)
[ -n "$T" ] || { echo "no GH_TOKEN in .env"; exit 2; }
curl -s -H "Authorization: Bearer $T" \
  "https://api.github.com/repos/$REPO/actions/runs/$1/jobs?per_page=100" \
| /home/z/.venv/bin/python3 -c "
import json, sys
d = json.load(sys.stdin)
jobs = d.get('jobs', [])
done = all(j['status'] == 'completed' for j in jobs)
for j in jobs:
    print(f\"{j['name'][:44]:44} | {j['status']:9} | {j.get('conclusion')}\")
print('ALL_COMPLETED' if done and jobs else 'RUNNING')
"
