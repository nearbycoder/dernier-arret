# UI — `src/ui`

`createUI(): UISystem` from `src/ui/index.ts`. DOM, SVG and 2D canvas over the WebGPU canvas; no framework, no per-frame layout reads.
Everything mounts into the element given to `init` (`#ui`).

## Lifecycle
- `init` only stores `ctx` and builds DOM. `ctx.engine`, `player`, `weapons` are read later, never during `init`.
- `bootProgress(0..1, label)`: train moves along the line; `label` is shown as given.
- `bootError('WEBGPU_UNSUPPORTED')`: unsupported screen. `bootError('device lost …')`: graphics-card screen; safe to call mid-run. Any other string: error screen with that string.
- `update(realDt)` every frame. HUD timers use `ctx.time.dt` (so they slow in slow-mo); screens use `realDt`.
- Screens follow `phase` events: menu, paused, dying, results. A run started from any phase except `paused` resets the HUD; so does `restart()` from pause.

## Sound hooks
`window` CustomEvents. The UI plays nothing itself.

| Event | When | `detail` |
|---|---|---|
| `ui:hover`, `ui:click` | menu focus or pointer, activation | `{}` |
| `ui:flap` | split-flap movement (score roll, board, rank) | `{ intensity: 0..1 }` |
| `ui:print` | ticket feeding in; receipt line printing | `{ tier }` or `{ line, total }` |
| `ui:punch` | ticket punched; start pressed | `{ tier }` or `{ ui: true }` |
| `ui:stamp` | COMPOSTÉ, rank stamp, name signed | `{ tier: 1..3 }` |
| `ui:comboUp` | multiplier rises | `{ mult, tier: 0..11 }` |
| `ui:comboBreak` | chain lost; `partial` = a hit cost one step | `{ chain, partial? }` |
| `ui:waveSlam` | station plate lands (175 ms after `waveStart`) | `{ wave, special }` |
| `ui:tick` | combo about to lapse; intermission countdown; slider step | `{ left, mult }`, `{ left }` or `{ ui: true }` |

`ui:flap` can fire often: rate-limit it (about 25/s).

## Raising a prompt from gameplay
    window.dispatchEvent(new CustomEvent('hud:prompt', { detail: { key: 'E', text: 'Take the carbine', sub: 'Carabine · 1 500 points' } }));
    window.dispatchEvent(new CustomEvent('hud:prompt', { detail: null })); // hide
Low-ammo and reload prompts are automatic.

## Keys while a screen is open
The UI listens on `window` in the capture phase and stops the keys it uses. Results: letters type the name, Enter signs, Tab replays, Esc skips. Board after a run: R or Enter replays.

## Preferences
`localStorage['da.ui'] = { dot, calm }`: centre dot, reduced motion. `calm` starts from `prefers-reduced-motion`. Name: `da.name` (written on signing).

## Adding things
- Stations: `STATIONS` in `src/ui/line.ts`. Beyond the list: "Au-delà". Every 5th is an interchange.
- Combo colours `TIERS`, power-up stubs `POWER`, weapon names `WEAPON`, end-of-run ranks `GRADES`: same file.
- Scale: `.z` layers use CSS `zoom: var(--z)`, 1 at 1600×900. World-anchored items live in `.fx`, which is not zoomed.

## Tools
- `node tools/ui/credits.mjs` merges `credits/*.json` into `public/assets/ui/credits.json`. **Run it again before the final build**, once every area's credits are in.
- `work/venv/bin/python -I tools/ui/bake.py` regenerates the enamel, chip, card, gold and tile textures.

## Bench (dev only)
`/src/ui/test.html?s=<state>&clean&bg=<url>`: mock context with event buttons (`clean` hides them). States: boot, unsupported, error, menu, play, fight, wave, special, clear, gold, low, combo, breakc, pause, settings, controls, credits, death, results, board. `perf()` in the console gives the JS cost of `ui.update`.
Layout audit (off-screen, clipped, overlapping, tiny text): `tools/ui/audit.js`, usage in its first line.
`/src/ui/sheet.html?w=1280&h=720&s=fight,menu&bg=<url>`: the same states framed at an exact viewport size.

## Fonts
Luciole (CC BY 4.0), Sofia Sans Extra Condensed (OFL), B612 Mono (OFL), self-hosted in `public/assets/ui/fonts`. Credits in `credits/ui.json`.
