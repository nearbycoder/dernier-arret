#!/bin/bash
# full pipeline with checks; usage: tools/level/all.sh [size=2048] [spp=16] [nobuild]   (log: work/level/all.log)
cd "$(dirname "$0")/../.." || exit 1; P=work/venv/bin/python; S=${1:-2048}; N=${2:-16}; L=work/level/all.log; exec >"$L" 2>&1; set -e; trap 'echo "EXIT $?"' EXIT
[ "$3" = nobuild ] || tools/heavy.sh $P tools/level/build.py
$P tools/level/check_facing.py | sed -n '1,2p;/LEAKS/p'
tools/gpulock.sh $P -W ignore tools/level/bake.py --size "$S" --spp "$N"
tools/heavy.sh bash -c "$P tools/level/probes.py && $P tools/level/dress.py && $P tools/level/assemble.py"
$P tools/level/check_lm.py | grep -E 'BAD|DIFF|mismatched'; $P tools/level/check.py | tail -16
