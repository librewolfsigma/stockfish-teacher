#!/bin/bash
# Refresh download/delivery/ (S6): master bundle + patches for everything
# not on origin + APPLY instructions with the exact push commands.
set -eu
cd /home/z/my-project

BASE=fc803d4        # last commit pushed to origin/main
rm -rf download/delivery
mkdir -p download/delivery/patches

git bundle create download/delivery/master.bundle main v0.2.0 v0.2.1 v0.2.2
git format-patch "$BASE"..HEAD -o download/delivery/patches/ >/dev/null

cat > download/delivery/APPLY.md <<EOF
# Applying this delivery (sandbox has no GitHub credentials)

The sandbox's git push is blocked ("could not read Username") because the
owner's PAT was wiped by the sandbox recycle (.env holds only DATABASE_URL).
Two equivalent ways to get this work onto GitHub:

## Option A — bundle (recommended)

    git clone git@github.com:librewolfsigma/stockfish-teacher.git tmp-clone
    cd tmp-clone
    git fetch /path/to/delivery/master.bundle main:delivered-main
    git merge --ff-only delivered-main   # or rebase/merge as preferred
    git push origin main
    git push origin v0.2.0 v0.2.1 v0.2.2   # v0.2.0/.1 are already published; re-push is a no-op

## Option B — patches

    git am /path/to/delivery/patches/*.patch   # $(ls download/delivery/patches | wc -l) patches on top of $BASE

    git push origin main
    git push origin v0.2.0 v0.2.1 v0.2.2

## What happens after the push

1. CI runs on main (ci.yml, 8 jobs).
2. release.yml builds the wheel/sdist for each pushed v* tag and creates
   a DRAFT release with the artifacts (v0.2.2 is the new draft; the
   v0.2.0/v0.2.1 releases were already published in the S9 round).
3. Publish the new draft (owner-approved auto-release):

       gh workflow run publish-release -f tag=v0.2.2

   (or edit the draft to published state in the Releases UI).
4. Burn the PAT + HF token afterwards, as the owner planned.

## Contents

- master.bundle: full main history incl. tags v0.2.0, v0.2.1 and v0.2.2
- patches/: format-patch series since $BASE
EOF

echo "--- bundle heads:"
git bundle list-heads download/delivery/master.bundle
echo "--- patch count:"
ls download/delivery/patches/ | wc -l
