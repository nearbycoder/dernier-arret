# DERNIER ARRÊT

**[▶ Play it in your browser](https://nearbycoder.github.io/dernier-arret/)** — free, nothing to install. [Straight to the game](https://nearbycoder.github.io/dernier-arret/play.html).

![Croix-Noire station, seen through the bodycam](docs/media/hero.jpg)

A first-person zombie shooter set in Croix-Noire, an abandoned station on the Paris métro's (invented) Ligne 0. Hold the platforms, keep the combo alive, get further down the line than last time. It runs on its own WebGPU engine, written for this game: no Three.js, no Unity.

The game is written in [Blood](https://blood-lang.org) and compiled to WebAssembly: see [`blood/`](blood/). The first version, in TypeScript, is still here in [`src/`](src/); the tests compare the two.

| | |
|---|---|
| ![](docs/media/shot1.jpg) | ![](docs/media/shot2.jpg) |
| ![](docs/media/shot3.jpg) | ![](docs/media/shot4.jpg) |

## What you need
- A desktop computer with a mouse, and a current version of **Chrome or Edge**. Other browsers with WebGPU may work but have not been tested. Phones and tablets are not supported.
- A reasonably recent graphics card with about 2 GB of free video memory. It was developed on an Apple M5; on weaker machines the game lowers its quality by itself, and you can choose in **Réglages → Quality**.
- The first visit downloads about 510 MB (430 MB on Low or Medium, 680 MB on Ultra). Your browser keeps the files for next time.
- Headphones, if you have them: you can hear where they come from.

This is a game with blood, dismemberment and jump scares.

## Controls
| | |
|---|---|
| Move / sprint | WASD (ZQSD on French keyboards) / Shift |
| Fire / aim | Left / right mouse button |
| Reload, or check a full weapon | R |
| Melee | V or middle mouse button |
| Grenade | G |
| Torch | F |
| Jump, climb | Space |
| Crouch | C (toggle) or Ctrl (hold) |
| Weapons | 1–4 or mouse wheel |
| Pause | Esc or P |

Gamepads work too.

## Scoring
Kills build a combo that multiplies everything (up to ×25). Headshots, melee kills and variety build it faster; getting hurt drops it a step, and waiting too long ends it. Special kills earn punched tickets. Each wave is a stop on the line, and every fifth one is an interchange, where something bigger gets off.

The leaderboard on the hosted version is yours alone: it is stored in your browser. Run the game locally and everyone on that computer shares one.

## Run it yourself
You need Blood 0.0.19, a clang that can target wasm32 and wasm-ld ([details](blood/README.md)).

```sh
git clone --depth 1 https://github.com/nearbycoder/dernier-arret
cd dernier-arret
blood/build.sh
blood/out/server   # opens http://localhost:4173
```

Without a Blood compiler you can run the TypeScript version, which plays the same. It needs [Node.js](https://nodejs.org) 22.18 or newer:

```sh
npm install
npm run build
npm start
```

On a Mac you can also double-click `Play.command`: it starts the Blood build if there is one, otherwise the TypeScript version.

## How it is built
Folders of the Blood version are listed in [`blood/README.md`](blood/README.md). The TypeScript version has the same parts:

| Folder | |
|---|---|
| `src/engine` | The renderer: deferred shading, clustered lights, baked lightmaps and light probes, ray-marched fog, reflections, temporal upscaling, GPU particles |
| `src/zombies` | Animation, active ragdolls, wounds, crowd behaviour |
| `src/weapons` | View models, reload animation, recoil, bodycam motion |
| `src/physics` | Collision and the navigation grid |
| `src/game` | Waves, scoring, pickups, input |
| `src/audio` | Positional audio, acoustics, adaptive music |
| `src/ui` | Everything drawn over the picture |
| `tools` | The Python and Blender scripts that made the assets |
| `docs` | Notes on each part |
| `site` | The front page of the website |

`npm run dev` starts a development server on port 5173 · `npm test` · `npm run typecheck`.

The files in `public/assets` are the published ones: compressed, with details nobody can see removed (`tools/publish/shrink.py`, then `split.py`). The downloaded source material the scripts in `tools` work from is not in this repository; `credits/` says where each piece came from.

To publish your own copy, run `blood/build.sh --release` and put `blood/out/game` on any static host. It works from any folder. `tools/publish/pages.sh` adds the front page and puts both on the `gh-pages` branch of your fork.

## Licence
The code is under the [MIT licence](LICENSE). Models, textures, sounds and fonts have their own open licences: see [ASSETS-LICENSE.md](ASSETS-LICENSE.md) and [`credits/`](credits/). Thank you to every author listed there.

Made with [Claude Code](https://claude.com/claude-code). The station, the line and every brand in it are invented; the game is not connected to any transport company.
