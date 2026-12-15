#!/bin/bash
# Polls the two v0.6.0 runs (CI on main + release on the tag) until both
# complete; then prints the draft-release info.  Token is read from the
# git-ignored .env, never echoed.
cd /home/z/my-project
export GH_TOKEN=$(grep -E '^GH_TOKEN=' .env | head -1 | cut -d= -f2-)
REPO=librewolfsigma/stockfish-teacher
SHA=f443e2c
PY=/home/z/.venv/bin/python3

ci_id=$($PY - "$REPO" "$SHA" <<'PYEOF'
import json, os, sys, urllib.request
repo, sha = sys.argv[1], sys.argv[2]
req = urllib.request.Request(
    f"https://api.github.com/repos/{repo}/actions/runs?head_sha={sha}",
    headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}",
             "Accept": "application/vnd.github+json"})
data = json.load(urllib.request.urlopen(req))
runs = [r for r in data.get("workflow_runs", []) if r["name"] != "Publish release"]
print(runs[0]["id"] if runs else "")
PYEOF
)
rel_id=$($PY - "$REPO" <<'PYEOF'
import json, os, sys, urllib.request
repo = sys.argv[1]
req = urllib.request.Request(
    f"https://api.github.com/repos/{repo}/actions/runs?event=push&per_page=15",
    headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}",
             "Accept": "application/vnd.github+json"})
data = json.load(urllib.request.urlopen(req))
for r in data.get("workflow_runs", []):
    if r.get("head_branch") == "v0.6.0":
        print(r["id"])
        break
PYEOF
)
echo "CI_RUN=$ci_id REL_RUN=$rel_id"

poll() { # poll <run_id> <label>
  while :; do
    st=$($PY - "$REPO" "$1" <<'PYEOF'
import json, os, sys, urllib.request
repo, rid = sys.argv[1], sys.argv[2]
req = urllib.request.Request(
    f"https://api.github.com/repos/{repo}/actions/runs/{rid}",
    headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}",
             "Accept": "application/vnd.github+json"})
d = json.load(urllib.request.urlopen(req))
print(d["status"], d["conclusion"] or "-")
PYEOF
)
    case "$st" in completed*) echo "$2: $st"; break ;; esac
    sleep 30
  done
}
poll "$ci_id" CI & c=$!
poll "$rel_id" RELEASE & r=$!
wait $c $r
$PY - "$REPO" <<'PYEOF'
import json, os, sys, urllib.request
repo = sys.argv[1]
req = urllib.request.Request(
    f"https://api.github.com/repos/{repo}/releases",
    headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}",
             "Accept": "application/vnd.github+json"})
for rel in json.load(urllib.request.urlopen(req)):
    if rel.get("draft"):
        print(f"DRAFT: id={rel['id']} name={rel['name']!r} "
              f"tag={rel.get('tag_name')} assets={[a['name'] for a in rel.get('assets', [])]}")
PYEOF
