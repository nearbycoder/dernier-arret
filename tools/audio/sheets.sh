#!/bin/bash
# sheets.sh name ids... -> work/audio/sheets/name.png
cd "$(dirname "$0")/../../work/audio/sheets"; n=$1; c=$2; m=$3; shift 3; OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 ../pyenv/bin/python ../../../tools/audio/sheet.py $n.png $c $m "$@"
