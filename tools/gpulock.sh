#!/bin/bash
# Usage: tools/gpulock.sh <cmd...>  — serialises heavy GPU/CPU jobs (Cycles renders/bakes > ~20 s) across agents.
L=/tmp/dernier-arret-gpu.lock.d
while ! mkdir "$L" 2>/dev/null; do
  p=$(cat "$L/pid" 2>/dev/null); if [ -n "$p" ] && ! kill -0 "$p" 2>/dev/null; then rm -rf "$L"; continue; fi; sleep 1; done
echo $$ > "$L/pid"; trap 'rm -rf "$L"' EXIT INT TERM
"$@"
