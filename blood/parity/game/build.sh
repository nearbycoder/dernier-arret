#!/bin/bash
# Builds the comparison module with headless zombies, guns and renderer, then runs it: blood/parity/game/build.sh [run.mjs options]
set -euo pipefail
R=$(cd "$(dirname "$0")/../../.." && pwd); . "$R/work/blood/env.sh"; D="$R/work/blood/game"; mkdir -p "$D"
"$R/blood/tools/w.sh" game,parity/game check game
rsync -a --delete --exclude .blood "$R/work/blood/ws/game_parity_game/" "$D/ws/"
for p in zombies weapons engine; do find "$D/ws/$p" -name '*.blood' ! -name package.blood -delete; cp "$R/blood/parity/game/$p.txt" "$D/ws/$p/api.blood"; done
# the `test` blocks of game_tests.blood run here as exported functions: a native test of a package that uses `host` does not link
python3 - "$D/ws" <<'P'
import re, sys
w = sys.argv[1]; p = w + '/game/game_tests.blood'; names = []
def f(m): names.append(m[1]); return f'pub fn check_{len(names) - 1}() {{'
s = re.sub(r'^test "([^"]+)" \{', f, open(p).read(), flags=re.M); __import__('os').remove(p); open(w + '/game/checks.blood', 'w').write(s)
with open(w + '/parity/game/parity.blood', 'a') as o:
    for i, n in enumerate(names): o.write(f'\n@export("pg_check_{i}")\npub fn pg_check_{i}() {{ game.check_{i}() }}\n')
open(w + '/../checks.json', 'w').write(__import__('json').dumps(names))
P
(cd "$D/ws"; BLOOD_CC="$WASM_CC" "$BL" build parity/game --cdylib --target wasm32-unknown-unknown -o "$D/pg.wasm")
run() { node --experimental-transform-types --no-warnings "$R/blood/parity/game/run.mjs" "$D/pg.wasm" "$@" 2>&1 | grep -v 'not loaded:'; }
if [[ $# -gt 0 ]]; then run "$@"; else
  for i in 0 1 2 3; do run script $i/4 & run bot $i/4 & done; run rules & run board & run waves; wait; fi
