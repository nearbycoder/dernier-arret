#!/bin/bash
# Supervised dev server: restarts vite if it dies.
cd "$(dirname "$0")/.."
while true; do node_modules/.bin/vite --port 5173 --strictPort >> work/vite.log 2>&1; echo "[$(date)] vite exited code $?" >> work/vite.log; sleep 2; done
