#!/bin/bash
# Pack all built weapons. The first one alone fills the shared arm-texture cache (public/assets/tex), the rest then run in pairs.
p(){ work/venv/bin/python -I tools/pack.py work/weapons/$1.glb public/assets/weapons/$1.glb --max ${MAX:-4096}; }
set -- ${@:-pistol shotgun smg rifle}; p $1; shift
while [ $# -gt 0 ]; do p $1 & [ -n "$2" ] && p $2 & wait; shift; [ $# -gt 0 ] && shift; done
