# FX: fog, TAAU, exposure, bloom, lens, particles (built by engine-fx, now owned by engine-core)

Passes live in `src/engine/passes/{fog,particles,taa,exposure,bloom,lens}.{ts,wgsl}`, shared code in `src/engine/fx/`. Order per frame: fog → particles → taa → exposure → bloom → lens.
Every pass has a live `tune` object, reachable at runtime through `fx.dbg.<pass>` (`import { fx } from '/src/engine/fx/shared.ts'`).

## Using it
- `engine.emit(name, pos, opts)` / `engine.addEmitter(name, pos, opts)`: all `FxName` and `EmitterName` values exist (recipes in `fx/effects.ts`).
- **`emit('muzzle')`, `explosion`, `sparks_burst`, `impact_metal`, `electric_arc`, `powerup_burst` already add their own transient light. Do not add a second one.** `fire*` emitters add no light: the level places the fire lights.
- `opts.dir` = travel direction of the bullet / spray axis, `opts.normal` = surface normal, `opts.velocity` = shooter velocity (muzzle), `opts.end` = tracer / arc end point.
- `engine.attachFx({ raycast, onBloodDrop })` once physics exists (main.ts does it for `raycast`). Without a raycast, drops only find flat station floors. Without `onBloodDrop(pos, normal, size, dir)` blood drops call `engine.spawnDecal` with `blood_splat` / `blood_drip`.
- `transientLight(engine, pos, color, intensity, range, decay, hold?, volumetric?, radius?, muzzle?)` in `fx/shared.ts`. intensity in cd, decay in 1/s, `radius` softens the near field to 1/(d²+r²), `muzzle` = 8 % on the viewmodel and 40 % on smoke (the light has no shadow).
- Follow-up shots add less smoke: `muzzle` keeps a heat counter in simulated time. Its light sits 0.55 m along the shot, less when a wall is closer.
- `fx.dbg.particles.clear()` drops all live particles and transient lights, `clearEmitters()` drops emitters.
- `lens.distort(ndc)` maps un-distorted NDC to the screen; `engine.worldToScreen` uses it.

## Look
- **Lens**: division model. TAAU resolves straight into lens space, so the barrel costs no second resampling. Corners map to themselves. `post.fisheye` 0..1 scales it. A ~105° horizontal look needs `fovY ≈ 78°`.
- **Post inputs**: `damage` (>0.45 brings out-of-focus drops on the glass, tunnel vision, desaturation), `glitch` (macroblocks, line tearing; nothing at 0), `flash` (sensor clips to warm white, squared response), `slowmo`, `focusBlur` (menu DoF focused around 7 m), `grain` (sensor noise), `chroma`, `bodycam:false` (clean image), `hdrOutput`.
- **Exposure**: centre-weighted histogram, damped-spring lag, follows only ~54 % of scene darkness so dark places stay dark. Highlight guard: when the brightest 4.5 % would clip it closes by up to 1.9 EV (same when 12 % is merely very bright). `tune.key` is the overall brightness.
- **Fog**: 144×90×60 exponential froxels at `high` (0.25–90 m), 3D-noise wisps, height falloff, all lights with `volumetric > 0`, reprojected. Froxels hidden behind geometry skip lighting. `addPuff(pos, radius, density, decay, grow, rise)` adds local haze.
- **TAAU**: YCoCg variance clip, Catmull-Rom history, reactive mask from particles, separate history class for the viewmodel. The jitter sequence is lengthened with the upscale ratio (`jitterPhases`).
- **Particles**: 4096 depth-sorted + 12288 small, GPU simulated, depth-buffer collision, 6-axis lighting from lights + probes + fog.

- **White balance / reds** (`lens.tune.wb`, `deepRed`): the station is lit by warm lamps on cream tile, so the camera balances it to near neutral (mid-tone R/G ≈ 1.02). `deepRed` keeps strongly saturated reds (blood, emergency lamps) deep instead of letting AgX bleach them to pink; it lets go when they are bright, so hi-vis cloth keeps its folds.
- **Muzzle flash**: small star and jet for 1–2 frames; a fireball only appears on large calibres (`scale` > 1.1).
- **Standing in a light shaft**: its in-scatter fades in between 2 and 14 m, and very bright ambient haze is compressed, so daylight at the vault hole does not wash the frame out.
- **Weapon light in fog** (`fog.tune.hero` 0.13): its in-scatter only starts 1.2 m from the lamp and is full at 6 m, so the beam never veils the target. Uncovered depth shows sky only through the vault hole (`skyOpen` in common.wgsl); elsewhere it is black plus 9 m of haze.
- **Grain** is a hash per output pixel and frame (no lattice, no fixed pattern). The TAA sharpener fades out where history is short, so motion does not stair-step.

## Assets
`tools/fx/build_flip.py` (flipbooks from Unity Labs CC0 image sequences, see `credits/fx.json`) and `tools/fx/build_sprites.py` (procedural muzzle, blood, misc, lens dirt) write `public/assets/fx/*.bct`.

## Test bench
- `/src/engine/fx/test.html?job=bursts|blood|more|emit|boom`: passes on a ray-traced mini station (`fx/jobs.ts`).
- In `viewer.html?level=…`: `await (await import('/src/engine/fx/live.js')).default()` gives `X.step/save/strip/sheet/expo/amp`. `X.amp()` measures ms per pass by encoding it 17× in one frame (timestamp queries overlap on this GPU and are not additive).
- Shots need `python3 tools/fx/shotd.py` (local receiver, writes `work/shots/fx_*.png`).

## Measured
See `docs/ENGINE.md` → Measured. Fx passes together are ≈ 3.0 ms at `high` (fog 0.7, particles 0.3, TAAU 1.1, exposure 0.07, bloom 0.15, lens 0.65).

## Known weak spots
- The small-particle pool (12288) fills up when the rain shaft, an explosion and gibs coincide; extra small particles are then dropped.
- Fog beyond ~2.6 m refreshes on alternate frames: 1–2 frames of extra lag on far beams.
- Particles do not cast shadows. Depth collision only knows what is on screen.
