#!/usr/bin/env bash
# Upload one post's media to the post-images branch (served by GitHub Pages).
#   scripts/upload_media.sh <stamp> <dir with post.jpg, caption.txt, reel.mp4> <mode>
# Prints raw_url=, view_url=, video_url=, video_view_url=, story_url=, story2_url=, carousel_urls= lines.
set -euo pipefail
STAMP="$1"; SRC="$(cd "$2" && pwd)"; MODE="$3"
WT="$(mktemp -d)/imgs"

git config user.name "github-actions[bot]"
git config user.email "41898283+github-actions[bot]@users.noreply.github.com"
if git ls-remote --exit-code --heads origin post-images >/dev/null; then
  git fetch -q --depth=1 origin post-images
  git worktree add -q "$WT" FETCH_HEAD
else
  git worktree add -q --orphan -b post-images "$WT"
fi
(
  cd "$WT"
  mkdir -p posts
  # Keep only the last 14 days (GitHub Pages sites are capped at 1 GB).
  cutoff=$(TZ=America/Toronto date -d '14 days ago' +%F)
  for f in posts/*; do
    [ -e "$f" ] || continue
    n=$(basename "$f")
    if [[ "${n:0:10}" < "$cutoff" ]]; then rm -f "$f"; fi
  done
  cp "$SRC/post.jpg" "posts/$STAMP.jpg"
  cp "$SRC/caption.txt" "posts/$STAMP.txt"
  if [ -f "$SRC/reel.mp4" ]; then cp "$SRC/reel.mp4" "posts/$STAMP.mp4"; fi
  if [ -f "$SRC/story.jpg" ]; then cp "$SRC/story.jpg" "posts/$STAMP-story.jpg"; fi
  if [ -f "$SRC/story2.jpg" ]; then cp "$SRC/story2.jpg" "posts/$STAMP-story2.jpg"; fi
  if [ -d "$SRC/slides" ]; then
    for f in "$SRC"/slides/*.jpg; do cp "$f" "posts/$STAMP-slide$(basename "$f")"; done
  fi
  touch .nojekyll
  # One fresh commit each time, so old videos don't pile up in history.
  git checkout -q --orphan "fresh-$STAMP"
  git add -A
  git commit -q -m "Post media $STAMP ($MODE)"
  git push -q -f origin "HEAD:post-images"
) >&2
git worktree remove --force "$WT" >&2

owner="$(echo "$GITHUB_REPOSITORY_OWNER" | tr "[:upper:]" "[:lower:]")"
repo="${GITHUB_REPOSITORY#*/}"
echo "raw_url=https://raw.githubusercontent.com/$GITHUB_REPOSITORY/post-images/posts/$STAMP.jpg"
echo "view_url=https://github.com/$GITHUB_REPOSITORY/blob/post-images/posts/$STAMP.jpg?raw=true"
base="https://raw.githubusercontent.com/$GITHUB_REPOSITORY/post-images/posts"
if [ -f "$SRC/story2.jpg" ]; then echo "story2_url=$base/$STAMP-story2.jpg"; fi
if [ -d "$SRC/slides" ]; then
  urls=""
  for f in "$SRC"/slides/*.jpg; do urls="$urls,$base/$STAMP-slide$(basename "$f")"; done
  echo "carousel_urls=${urls#,}"
fi
if [ -f "$SRC/story.jpg" ]; then
  echo "story_url=https://raw.githubusercontent.com/$GITHUB_REPOSITORY/post-images/posts/$STAMP-story.jpg"
fi
if [ -f "$SRC/reel.mp4" ]; then
  echo "video_url=https://$owner.github.io/$repo/posts/$STAMP.mp4"
  echo "video_view_url=https://github.com/$GITHUB_REPOSITORY/blob/post-images/posts/$STAMP.mp4"
fi
