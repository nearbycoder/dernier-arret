#!/bin/bash
# Headless Chrome with the real GPU, a throwaway profile and no sound.   blood/tools/chrome.sh PORT      stop: pkill -f remote-debugging-port=PORT
P=${1:?port}; B=${CHROME:-$(ls -d "$HOME"/.t3/tools/chrome-headless-shell/*/*/chrome-headless-shell 2>/dev/null | tail -1)}
exec "$B" --remote-debugging-port="$P" --user-data-dir="${TMPDIR:-/tmp}/da-chrome-$P" --window-size=1280,800 --no-first-run --disable-background-networking --disable-component-update --disable-background-timer-throttling --disable-renderer-backgrounding --disable-backgrounding-occluded-windows --enable-unsafe-webgpu --enable-gpu --use-angle=metal --enable-logging=stderr --mute-audio --autoplay-policy=no-user-gesture-required about:blank
