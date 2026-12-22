#!/bin/bash
# Publishes dist/ to the gh-pages branch as a single commit without touching the working tree. Run after `npm run build`.
set -e; cd "$(dirname "$0")/../.."; [ -f dist/index.html ] || { echo "run npm run build first"; exit 1; }
export GIT_DIR="$PWD/.git" GIT_WORK_TREE="$PWD/dist" GIT_INDEX_FILE="$PWD/.git/pages-index"; rm -f "$GIT_INDEX_FILE"; cd dist; touch .nojekyll
git add -A -f .
commit=$(git commit-tree "$(git write-tree)" -m "${1:-Publish the game}"); rm -f "$GIT_INDEX_FILE"
git push -f origin "$commit:refs/heads/gh-pages"
