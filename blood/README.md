# DERNIER ARRÊT in Blood

The game of [`src/`](../src) (TypeScript), rewritten in [Blood](https://blood-lang.org) 0.0.28 and compiled to one WebAssembly file. Same assets, same rules, same picture, less work for the graphics chip.

```sh
blood/build.sh          # game + server, about 10 s
blood/out/server        # opens http://localhost:4173
```

You need Blood 0.0.28 (`BL`), a clang that can target wasm32 (`WASM_CC`) and wasm-ld (`WASM_LD`). `blood/build.sh --release` makes `blood/out/game` a folder that any static host can serve.

| folder | what |
|---|---|
| `core` `model` `physics` | maths, level and glTF files, collision, navigation |
| `gfx` `fx` `engine` | the WebGPU renderer |
| `zbody` `zombies` `weapons` `game` | the simulation and the rules |
| `audio` `ui` | sound, menus and HUD |
| `host` + `web/host.js` | the bridge: everything the game asks of the browser |
| `app` | owns it all: start-up, frame order, events |
| `server` `pack` | native programs: local server with leaderboard, and the packer |
| `parity` | tests that run the TypeScript and the Blood code side by side and compare numbers, sounds and pictures |

**Not in Blood,** because a browser cannot run it there or because it is no code of the game: the bridge, the worker threads that load textures and simplify meshes, the audio-thread worklet, the WGSL shaders, HTML and CSS, and the scripts that made the assets.

## Frame rate

The game follows the display. Above about 100 Hz it aims at 120 frames a second: ambient occlusion, reflections, fog, bloom and the torch's shadow map are then renewed every other frame (as often per second as at 60), and the internal resolution may drop to about two thirds of the preset's. On a 60 Hz display the same savings start only when frames come late, before any resolution is given up. `?hz=120` or `?hz=60` in the address forces one or the other. The logic is in `gfx/dynres.blood`; fog and anti-aliasing were rewritten for this, so `parity/fx` leaves those two out.

How it is put together, and what to know about Blood when changing it: [PORTING.md](PORTING.md).

From `blood/`, run `blood test PACKAGE` for each of `core`, `physics`, `zbody`, `weapons`, and `game`. Run `(cd server && blood test .)` for the server tests. Each folder in `parity/` has its own `run.mjs` or `build.sh`.

Blood is a pre-alpha language: `workspace.blood` pins the compiler version on purpose.
