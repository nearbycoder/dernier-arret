#!/bin/bash
# Usage: tools/heavy.sh <cmd...> — at most 2 heavy CPU/RAM jobs (texture packing, multi-process bakes, Blender builds > ~15 s) machine-wide.
while true; do for n in 1 2; do L=/tmp/dernier-arret-heavy.$n.d
  if mkdir "$L" 2>/dev/null; then echo $$ > "$L/pid"; trap 'rm -rf "$L"' EXIT INT TERM; nice -n 10 "$@"; exit $?; fi
  p=$(cat "$L/pid" 2>/dev/null); [ -n "$p" ] && ! kill -0 "$p" 2>/dev/null && rm -rf "$L"; done; sleep 1; done
