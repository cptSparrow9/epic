#!/usr/bin/env bash
# Mark a post as done (published, or draft opened) so it isn't posted again today.
#   scripts/mark_done.sh <stamp> <what was done, e.g. "image reel story">
set -euo pipefail
STAMP="$1"; WHAT="${2:-done}"
WT="$(mktemp -d)/imgs"
git config user.name "github-actions[bot]"
git config user.email "41898283+github-actions[bot]@users.noreply.github.com"
for attempt in 1 2 3; do
  git fetch -q --depth=1 origin post-images
  git worktree add -q "$WT" FETCH_HEAD
  (
    cd "$WT"
    echo "$WHAT" > "posts/$STAMP.done"
    git checkout -q --orphan "done-$STAMP-$attempt"
    git add -A
    git commit -q -m "Done: $STAMP ($WHAT)"
    git push -q -f origin "HEAD:post-images"
  ) && { git worktree remove --force "$WT"; exit 0; }
  git worktree remove --force "$WT" || true
  sleep 5
done
exit 1
