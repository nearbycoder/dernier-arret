#!/bin/bash
# Builds everything: the game (WebAssembly) into blood/out/game and its server (a native program) next to it.
#   blood/build.sh            game + server, assets linked: for playing here
#   blood/build.sh --release  the same with assets copied and indexed: a folder any static host can serve
# Then: blood/out/server
# Needs Blood 0.0.24 (`BL`, default `blood`), a clang with the wasm32 target (`WASM_CC`) and wasm-ld (`WASM_LD`).
set -euo pipefail; cd "$(dirname "$0")"; [[ -z "${BL:-}" && -f ../work/blood/env.sh ]] && . ../work/blood/env.sh
# server and pack are packages of their own, outside the workspace: they get its compiler version from here
export BLOOD_TOOLCHAIN=${BLOOD_TOOLCHAIN:-$(sed -n 's/.*toolchain: "\(.*\)".*/\1/p' workspace.blood)}
BL=${BL:-blood} WASM_CC=${WASM_CC:-clang}; export BLOOD_WASM_LD=${BLOOD_WASM_LD:-$PWD/tools/wasm-ld.sh}; mkdir -p out
BLOOD_CC="$WASM_CC" "$BL" build app --cdylib --target wasm32-unknown-unknown -o "$PWD/out/app.wasm" & a=$!
(cd server; "$BL" build server.main -o ../out/server) & b=$!
(cd pack; "$BL" build pack.main -o ../out/pack) & c=$!
wait $a; wait $b; wait $c; out/pack "$(cd ..; pwd)" out/app.wasm out/game "$@"; echo "play: $PWD/out/server"
