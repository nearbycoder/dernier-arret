#!/bin/zsh
# Double-click to play DERNIER ARRÊT. Close this window to stop the game server.
cd "$(dirname "$0")" || exit 1
if [ -x blood/out/server ] && [ -d blood/out/game ]; then exec blood/out/server; fi
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"
if ! command -v node >/dev/null; then echo "Node.js 22.18 or newer is needed: https://nodejs.org"; read -k1 "?Press any key to close."; exit 1; fi
if [ ! -f dist/index.html ]; then
  echo "First start: building the game (about a minute)…"
  [ -d node_modules ] || npm install || { read -k1 "?Install failed. Press any key to close."; exit 1; }
  npm run build || { read -k1 "?Build failed. Press any key to close."; exit 1; }
fi
exec node server/serve.mjs
