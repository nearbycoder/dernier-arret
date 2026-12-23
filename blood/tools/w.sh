#!/bin/bash
# Private build space, so that packages being edited in parallel never break each other.
#   blood/tools/w.sh MINE CMD [args]     MINE = the packages you own, comma separated (paths under blood/, e.g. physics,parity/physics)
# Your packages come live from blood/, every other one from the last published state in work/blood/good.
#   check [pkg]            type-check (default: all of MINE)
#   test [pkg] [flags]     native tests
#   wasm PKG OUT.wasm      build a WebAssembly module
#   play OUTDIR            build `app` and pack a playable folder
#   publish                if the whole game still checks with your version, make it the published one
set -euo pipefail
R=$(cd "$(dirname "$0")/../.." && pwd); . "$R/work/blood/env.sh"; mine=$1 cmd=${2:-check}; shift; shift || true
G="$R/work/blood/good" W="$R/work/blood/ws/${mine//[,\/]/_}"; mkdir -p "$W"
sync() {
  rsync -a --delete --exclude .blood --exclude web "$G/" "$W/"; IFS=, read -ra P <<<"$mine"; for p in "${P[@]}"; do mkdir -p "$W/$p"; rsync -a --delete "$R/blood/$p/" "$W/$p/"; done
  (cd "$W"; m=""; while read -r f; do d=$(dirname "$f"); m="$m\"${d#./}\", "; done < <(find . -name package.blood -not -path './.blood/*' | sort); printf 'Workspace { members: [%s] }\n' "${m%, }" > workspace.blood); }
# WebAssembly builds use every core: one after the other each takes half a minute, side by side they take minutes.
wasm() { mkdir -p "$(dirname "$2")"; BLOOD_CC="$WASM_CC" /usr/bin/lockf -k -t 900 "$R/work/blood/build.lock" "$BL" build "$1" --cdylib --target wasm32-unknown-unknown -o "$2"; }
case $cmd in
  check) sync; cd "$W"; if [[ $# -gt 0 ]]; then "$BL" check "$@"; else IFS=, read -ra P <<<"$mine"; for p in "${P[@]}"; do echo "== $p"; "$BL" check "$p"; done; fi ;;
  test) sync; cd "$W"; [[ $# -gt 0 ]] || set -- "${mine%%,*}"; "$BL" test "$@" ;;
  wasm) sync; o=$2; [[ $o = /* ]] || o="$PWD/$o"; cd "$W"; wasm "$1" "$o" ;;
  play) sync; o=$1; [[ $o = /* ]] || o="$PWD/$o"; cd "$W"; wasm app "$W/app.wasm"; node "$R/blood/tools/pack.mjs" "$W/app.wasm" "$o" ;;
  publish) exec /usr/bin/lockf -t 120 "$R/work/blood/good.lock" "$0" "$mine" publish-locked ;;
  publish-locked) sync; (cd "$W"; "$BL" check app); IFS=, read -ra P <<<"$mine"; for p in "${P[@]}"; do mkdir -p "$G/$p"; rsync -a --delete "$W/$p/" "$G/$p/"; done; echo "published $mine" ;;
  *) echo "unknown: $cmd"; exit 2 ;;
esac
