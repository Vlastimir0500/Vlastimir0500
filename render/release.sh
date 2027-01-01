#!/usr/bin/env bash
# release.sh TARGET_BRANCH   Puts the tree of this checkout, without the temporary cloud-render files, on TARGET_BRANCH as one commit.
set -euo pipefail
target=$1
for i in 1 2 3; do
  git fetch -q origin "$target" && base=$(git rev-parse FETCH_HEAD)
  # only the old generators may have committed since this work began
  others=$(git log --format='%an' 07fbaada90da83f98867178b3db565df2e34e060.."$base" | grep -vxF 'github-actions[bot]' || true)
  [ -z "$others" ] || { echo "::error::$target has new commits by someone else; not overwriting them."; exit 1; }
  export GIT_INDEX_FILE=$PWD/.git/release-index; rm -f "$GIT_INDEX_FILE"; git read-tree HEAD
  git rm -rq --cached --ignore-unmatch render/cache render/cloud_render.sh render/plan_frames.py render/unpack_terrain.py render/wait_for_renders.sh render/collect_frames.sh render/release.sh \
    .github/workflows/render-frames.yml .github/workflows/finish.yml .github/actions
  tree=$(git write-tree); unset GIT_INDEX_FILE
  export GIT_AUTHOR_NAME=Vlastimir GIT_AUTHOR_EMAIL=308704130+Vlastimir0500@users.noreply.github.com GIT_COMMITTER_NAME='github-actions[bot]' GIT_COMMITTER_EMAIL='41898282+github-actions[bot]@users.noreply.github.com'
  new=$(git commit-tree "$tree" -p "$base" -m "Rebuild the profile as a research terminal")
  git push -q origin "$new:refs/heads/$target" && { echo "$target is now $new"; git diff --stat "$base" "$new" | tail -1; exit 0; }
  sleep 15
done
exit 1
