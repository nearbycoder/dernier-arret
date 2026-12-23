#!/bin/bash
# Builds the comparison module with dummy zombies, then runs it: blood/parity/weapons/build.sh [run.mjs options]
set -euo pipefail
R=$(cd "$(dirname "$0")/../../.." && pwd); . "$R/work/blood/env.sh"; D="$R/work/blood/weapons"; mkdir -p "$D"
"$R/blood/tools/w.sh" weapons,parity/weapons check weapons
rsync -a --delete --exclude .blood "$R/work/blood/ws/weapons_parity_weapons/" "$D/ws/"
find "$D/ws/zombies" -name '*.blood' ! -name package.blood -delete; cp "$R/blood/parity/weapons/dummies.txt" "$D/ws/zombies/api.blood"
# only what the module needs: the dummies would not satisfy the game
(cd "$D/ws"; for d in *; do case $d in host|core|model|physics|gfx|fx|engine|sim|zombies|weapons|zbody|parity|workspace.blood) ;; *) rm -rf "$d" ;; esac; done; for d in parity/*; do [[ $d = parity/weapons ]] || rm -rf "$d"; done
 printf 'Workspace { members: ["host", "core", "model", "physics", "gfx", "fx", "engine", "sim", "zbody", "zombies", "weapons", "parity/weapons"] }\n' > workspace.blood; BLOOD_CC="$WASM_CC" "$BL" build parity/weapons --cdylib --target wasm32-unknown-unknown -o "$D/pw.wasm")
node --experimental-transform-types --no-warnings "$R/blood/parity/weapons/run.mjs" "$D/pw.wasm" "$@"
