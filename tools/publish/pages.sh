#!/bin/bash
# Publishes the website to the gh-pages branch as a single commit without touching the working tree: site/ as the front page, the game as play.html next to it.
#   blood/build.sh --release && tools/publish/pages.sh            `--only-build` stops after putting work/pages together
set -euo pipefail; cd "$(dirname "$0")/../.."; R=$PWD G=blood/out/game P=work/pages
[[ -f $G/app.wasm && -d $G/assets && ! -L $G/assets ]] || { echo "run blood/build.sh --release first"; exit 1; }
rm -rf "$P"; mkdir -p work; cp -R "$G" "$P"; mv "$P/index.html" "$P/play.html"; cp public/*.* site/*.* "$P/"; cp -R site/media "$P/"; touch "$P/.nojekyll"; find "$P" -name .DS_Store -delete
[[ "${1:-}" == --only-build ]] && { echo "ready: $P"; exit 0; }
export GIT_DIR="$R/.git" GIT_WORK_TREE="$R/$P" GIT_INDEX_FILE="$R/.git/pages-index"; rm -f "$GIT_INDEX_FILE"; cd "$P"; git add -A -f .
commit=$(git commit-tree "$(git write-tree)" -m "${1:-Publish the game}"); rm -f "$GIT_INDEX_FILE"
git push -f origin "$commit:refs/heads/gh-pages"
