#!/bin/sh
# balance table, two skills at a time: sh src/game/__tests__/sim.sh [runs]
cd "$(dirname "$0")/../../.." || exit 1
r() { node --no-warnings --experimental-strip-types src/game/__tests__/sim.ts "$1" "$2" $3; }
(r "${1:-4}" novice "$2"; r "${1:-4}" good "$2") & (r "${1:-4}" average "$2"; r "${1:-4}" pro "$2") & wait
