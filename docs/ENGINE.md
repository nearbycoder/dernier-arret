# ENGINE — renderer internals (owner: engine-core)

Custom deferred WebGPU renderer. Entry: `createEngine(canvas, opts)` in `src/engine/index.ts`. Everything a pass needs is in `src/engine/frame.ts` (types) and `src/engine/shaders/common.wgsl` (`#include <common>`).

## Frame order
| # | pass (timer name) | output |
|---|---|---|
| 1 | CPU: flicker, culling, uploads; `probes` compute (sums 4 GI groups) | scene buffers |
| 2 | `skin` compute → skinned vertex buffers (cur + prev pos) | |
| 3 | `shadow` hero map + array layers (static cached → copy → dynamic casters) | `heroShadow`, `shadowMaps` |
| 4 | `cluster` 16×10×24, 128-bit light masks | `clusters` |
| 5 | `gbuffer` world then viewmodel (depth remapped to 0.9..1) | GBuffer, depth, velocity |
| 6 | `decals` | GBuffer |
| 7 | `bounce` flashlight VPLs | `vpls` |
| 8 | `ao` GTAO half-res, `ssr` half-res trace + denoise (reads `prevLit`) | |
| 9 | `light` full-res compute | `hdr` |
| 10 | `water` + glass forward | `hdr` |
| — | *(hdr is copied to `prevLit` + mips here: pre-fog, pre-particles)* | |
| 11 | **`fog`** (fx) builds froxels, composites on `frame.color` | `frame.color`, `frame.fogVolume` |
| 12 | **`particles`** (fx) draws into `frame.color` | |
| 13 | **`taa`** (fx) → sets `frame.color` to an OUTPUT-res rgba16float | |
| 14 | **`exposure`** (fx) → `frame.exposureBuffer` | |
| 15 | **`bloom`** (fx) → `frame.bloom` | |
| 16 | **`lens`** (fx) → writes `frame.swapView` (format `ctx.swapFormat`) | screen |

## Pass interface (`src/engine/frame.ts`)
```ts
export interface Pass {
  readonly name: string;
  init(ctx: PassContext): void | Promise<void>;   // once; create pipelines (use ctx.device.create*PipelineAsync)
  resize(ctx: PassContext): void;                 // after init and whenever render/output size or quality changes
  encode(enc: GPUCommandEncoder, frame: FrameInfo): void;
}
```
engine-fx: put one file per pass in `src/engine/passes/`: `fog.ts bloom.ts taa.ts exposure.ts lens.ts particles.ts`, each with a **default export class with a zero-arg constructor** implementing `Pass`. The engine discovers them through `import.meta.glob`, so they plug in as soon as the file exists; a missing file, or an exception in init, falls back to my stub (`passes/stubs.ts`) with one console.error. Extra methods:
* `particles`: `emit(name,pos,opts)`, `addEmitter(name,pos,opts): EmitterHandle`, optional `update(dt, frame)`; `clear?()`.
* `lens`: `distort(ndc:[x,y]): [x,y]` = where an undistorted NDC point ends up on screen (for `worldToScreen`).
* `taa`: optional `reset()` (camera cut); the engine calls it on teleports > 3 m.

`ctx.timer.pass('name')` returns `timestampWrites` for a render/compute pass descriptor (or undefined): `enc.beginComputePass({ timestampWrites: ctx.timer.pass('fog') })`. Several passes with the same name accumulate.

`ctx.shader(code, label)` → `GPUShaderModule`: resolves `#include <common>` / `<brdf>` / `<yourfile>` (any `src/engine/**/*.wgsl`, by basename), adds the f16/subgroup prelude, reports compile errors once. Import your shaders with `?raw`.

## Shared resources (`frame.res`, all `GPUTexture`; `.view(name)` caches default views)
W×H = **allocated** render size, OW×OH = canvas px. Dynamic resolution draws into the top-left part only: `frame.renderSize` / `FrameInfo.width,height` = drawn this frame, `PassContext.width,height` = allocated. In shaders sample with `curUv(uv)` (this frame's targets) and `histUv(uv)` (last frame's), size with `frame.renderSize`, never `textureDimensions`; render passes must set a viewport.
| name | format | size | content |
|---|---|---|---|
| `depth` | depth32float | W×H | **reverse-Z infinite**, 1 near, 0 sky. `linearZ(d)` handles the viewmodel remap (d>0.9) |
| `albedo` | rgba8unorm-srgb | W×H | base colour, a = unused |
| `normal` | rgba16float | W×H | **world normal xyz, NOT octahedral, not normalised** (so decals can alpha-blend; normalise on read). w = aux + (dynamic object ? 2 : 0) |
| `orm` | rgba8unorm | W×H | AO, roughness, metallic, a = material id/255: 0 default 1 skin 2 cloth 3 hair 4 emissive 5 arch, +128 = has lightmap |
| `velocity` | rg16float | W×H | `uv_now − uv_prev`, un-jittered, y down. prevUv = uv − v |
| `gi` | rg11b10ufloat (rgba16float fallback) | W×H | lightmap ("outgoing for albedo 1") or, for id 4, emissive radiance |
| `hdr` / `hdr2` | rgba16float | W×H | scene-linear colour; storage + render + sampled + copy |
| `prevLit` | rgba16float, mips | W/2×H/2 | last frame's lit colour (no fog) |
| `prevDepth` | r32float | W×H | last frame's **linear Z** |
| `linZ` | r32float, 5 mips | W×H | linear Z (mip = nearest) |
Shadow data are in the scene bind group.

`frame.color` = the current image; read it, write to the other of `hdr`/`hdr2` (`frame.otherHdr()`), then assign `frame.color`. Rendering with blending straight onto `frame.color` is fine too.

## Scene bind group (group 0)
`ctx.sceneBGL` + `frame.sceneBG`: put it at group 0 of your pipeline layouts and `#include <common>`; put your own resources in group 1+. Everything is visible to VERTEX|FRAGMENT|COMPUTE and read-only. It can be bound from step 5 onwards. Uniform `frame`, `lights[]`, `clusters[]`, `shadowViews[]`, shadow maps, samplers, `noise3d` (64³ tileable), `blueNoiseTex` (64²), SH probes, reflection cube array, BRDF LUT, VPLs.

Light helpers for fog/particles: `lightAt(light, P)` → `{L, E}` un-shadowed perpendicular irradiance; `lightShadowFast(light, P)` 1 tap; `probeIrradiance(P, vec3f(0))` ambient; `clusterIndex(uv, z)`. In-scattered radiance = `E * phase * scattering`. Multiply by `light.volumetric` in the fog. Emissive particles: a surface near a fluorescent has radiance ≈ 1.

## Hero light
The brightest enabled `spot` with `shadow:'dynamic'` is the weapon light: own 2048² map, PCSS, beam-profile cookie (`intensity` = peak candela; the wide spill is ≈5 % of the peak), contact shadows, one-bounce VPLs. Typical: `inner .05, outer .62, intensity 2200, range 45` (2000–3000 cd looks right against the level's 190–360 nit tubes). Its near field is softened (`E = I/(d²+18)`) so walls at arm's length do not clip to white; the muzzle/gun should sit *behind* the light position or it catches the full beam.

## Geometry cost
* **Static world** (`world.ts`): every static, opaque level instance is merged by material into shared buffers, cut into ~4 m cells, and drawn from one vertex buffer with ranges per cell. Shadows use their own index buffer that ignores materials. Models are packed to 12-byte positions + 24-byte attributes (oct normal and tangent, float uv, unorm16 lightmap uv, unorm8 mask).
* **LODs** (`lods.ts`, `lod.worker.ts`, meshoptimizer 1.3.0 in `vendor/`): index-only levels at 1.5 / 5 / 16 / 50 / 150 mm error, built by a worker pool during the loading screen; `prepare()` waits for them. Texture and lightmap coordinates count as deviation (a texture may slip 4× as far as the surface may move; without that, large triangles showed foreign parts of the paint atlas on the trains). A worker that says nothing for 30 s is dropped and its model stays at full detail. A level is used while its error is under `scene().lodPx` = 1.25 render pixels, or shadow texel; moving casters in shadow maps get 2.5×, on screen 1.4×. The viewmodel always draws at full detail.
* **Size culling**: skipped under 0.8 px radius (camera), 3.5 px (torch shadow), 1.2 texels (other shadows).
* **Occlusion** (`occlusion.ts`): farthest depth per 16×16 tile, read back a few frames late, tested on the CPU.
* **Shadows**: one array of 24 + 12 layers. The 24 hold static casters and are redrawn only when a lamp changes; a lamp face with moving casters in it borrows one of the 12 (copy of the static layer + movers, every 2nd frame, every 4th beyond 14 m). In a wave-8 fight all 12 are in use: the faintest lamps then get no zombie shadows.
* **Who gets the 24 layers** (`lights.ts`): lamps that need one layer first, then point lamps (six in a row) by score. The level wants about 42, so two or three far point lamps are always unshadowed. The choice depends on the view only; it used to depend on where the player came from, and a train or booth lamp then shone through walls.
* **Skinning** is skipped for instances whose pose did not change; skin buffers of hidden instances are released.

## Dynamic resolution (`dynres.ts`, `engine.dyn`)
On by default. `scale` of the preset (× `renderScale`) is the most, `min` in `QUAL` the least (high 0.77 → 0.67). Targets are allocated once; a step only changes the drawn part (16 px grid), so nothing is reallocated and the output-size TAA history survives.
It follows **missed frames, not GPU milliseconds**. A laptop GPU clocks down until a frame just fits its slot: the same view reads 9 ms flat out, 13.5 ms at 60 fps, and still 13.5 ms with half the pixels. Four frames later than 22.5 ms among the last 45 → −5 %; 150 calm frames → +2.6 %, and that wait doubles (up to 1800) when a step up fails. Frames explained by the main thread (≥ 11 ms) or by an idle GPU do not count; a hidden tab, loading, a resize or a gap > 200 ms pauses it. Without `timestamp-query` it works from frame times alone. Set `dyn.enabled = false` for measurements and reference shots.

## Loading and warm-up
Pipelines for every variant compile asynchronously from engine creation. `prepare(onProgress)` (called once by `main.ts` before the menu) waits for them (≤ 20 s) and for the LODs (≤ 40 s), then draws every loaded model and emits every particle effect behind the loading screen, so a first spawn or first shot compiles nothing. All engine fetches go through `retry()` (25 s abort, 3 tries); `main.ts` puts a limit on each other boot step and shows an error instead of waiting for ever. Test: `work/perf/stall.mjs` lets one model request hang; the load finishes after 27.6 s.

## Measured
Apple M5, 2026-12-22, `high`, 1624×1016 output, 12 zombies at 6 m, `work/perf/clean.js`: GPU flat out, only samples with an otherwise idle GPU, reference job 1.5 ms for both engines; median (10–90 %):

| view | GPU ms before | GPU ms now | triangles | draws before → now |
|---|---|---|---|---|
| spawn | 10.3 (9.3–11.4) | 8.6 (8.3–9.8) | 1.13–1.22M | 1453 → 618 |
| hall_wide | 10.4 (10.1–11.2) | 9.0 (8.7–10.3) | 1.23–1.31M | 2018 → 795 |
| corridor | 9.2 (8.4–10.2) | 8.6 (7.6–9.3) | 0.96M | 1143 → 583 |

After ten minutes of tests back to back the GPU ran a third slower (reference job 2.3–2.4 ms, back to 1.5 after a minute's rest): then now 13.4 / 14.0 / 13.0, before 13.7 / 15.5 / 13.7. Always compare within one session and look at `ref`. `medium` 7.8 / 7.8 / 6.9 ms and 0.86 GB, `low` 5.6 / 5.2 / 4.5 ms and 0.57 GB.

Live loop (`series.js`, no zombies): 60 fps, 0–1 late frames in 270 per view with a cool GPU; 52–60 fps on the slowed one. Wave-8 bot fight in real time (`bot.js`, 60 s), before → now: 42 → 57–60 fps, frame p99 50 → 17–33 ms, worst 83 → 33 ms, CPU median / p95 7.3 / 15.1 → 1.7–2.1 / 2.4–4.7 ms, triangles median 0.7–0.8M, p95 1.2–1.3M, peak 1.4–2.0M, draws at most 770–897, VRAM 1738 → 1510 MB. The late frames that remain all come in the slowed state; dynamic resolution then steps down to 1104 px.

Tried and dropped, no measurable gain: 6 instead of 10 taps in the reflection filter, contact shadows only for lights that matter, coarser torch-shadow LODs.

## Limits
128 lights in view, 24 + 12 shadow layers of 1024² (medium 768², low 512²) + hero, 512 dynamic decals, 12 wounds per instance.

## Level loading
`loadLevel` reads `level.json`, then the bake sidecars next to it: `lightmaps.json` / `reflections.json` win when they list more entries, `probes.json` is used when `probes.bin` does not match the dims in `level.json` (a mismatch with both is reported and the volume is skipped). Without reflection probes, specular falls back to the SH volume. Stalled transfers are aborted after 25 s and retried (3 tries). Decal layers of mixed size share the smallest size; low/medium presets cap the atlas at 1024².
`post.hdrOutput` can be toggled at any time; the switch lands a few frames later, when the lens pipeline for the new format has compiled.

## Viewer (`viewer.html`) — available to everyone
* `?model=/assets/….glb[&clip=name|none][&t=sec][&light=studio|tunnel|flash][&orbit=yaw,pitch,dist][&target=x,y,z][&fov=deg][&layer=viewmodel][&ground=0]`
* `?level=/assets/level/level.json[&shot=name | &cam=x,y,z,yaw,pitch][&flash=0]`, `?scene=test` (dev only: its CC0 textures live in `work/engine/test_tex/`, not in the shipped assets)
* common: `&q=low|medium|high|ultra &ev=±stops &hud=0 &clean=0` (keep bodycam look) `&nofx=bloom,taa,…` `&debug=n` — 1 albedo 2 normal 3 AO/rough/metal 4 SSAO 5 SSR 6 indirect 7 diffuse light 8 specular 9 light count 10 raw lightmap/emissive.
* `window.__viewer`: `ready` (promise), `engine`, `model`, `inst`, `clips`, `pose(clip,t)`, `orbit(yawDeg,pitchDeg,dist)`, `cam([x,y,z],yaw,pitch,fovDeg)`, `step(n,dt)` (manual stepping), `shot(): Promise<Blob>`, `errors[]`.
* helpers: `tour(shotNames, prefix)`, `save(name, settleFrames)` (→ `work/shots/<name>.png`, needs `node work/engine/recv.mjs` running), `crowd(glbUrl, n, [x,y,z], clip?)`, `bench(ms)` → best-of-window GPU ms per pass + `total`. Per-pass numbers are inflated when other processes use the GPU; `total` is the most reliable.
* `engine.capture(): Promise<Blob>` renders one zero-dt frame and returns a PNG of the final output (works without rAF).

## Cloth, skin and the torch
The torch sits beside the lens, so any gloss mirrors straight back. Kind `cloth`: roughness floor 0.85 (0.70 when soaked), F0 0.02, fuzz proportional to albedo. Kind `skin`: roughness floor 0.40. Blood is an absorbing film (`pow(filter, thickness)`), so thin blood on light cloth stays red instead of pink.
Characters get wrapped, stronger probe light plus torch bounce (`BODY_AMB`, `BODY_FILL` in lighting.wgsl) so they never drop to black silhouettes. Viewmodel: gets an isotropic share of the torch bounce (`VM_FILL`) and its lit colour is soft-limited, so gloves stay readable in the dark and do not bleach under daylight or the flash.

## Material extras understood by the renderer (besides the contract)
`detailScale` (tiling of the micro normal, default 14/uv), `translucency` 0..1 (skin back-light), `light: "<level light name>"` or `group: 0..3` on an emissive material → its emission follows that light's flicker/gain. Vertex colours that are all white are treated as absent.
`level.json` may also carry `sky: [r,g,b]` = overcast radiance seen through openings (default 2.2,2.5,2.85).

## Texture sharpness
Largest texture edge kept per preset, fixed when the engine is created: low 512, medium 1024, high 2048, ultra unlimited (lightmaps included). Normal maps stop at 1024 on high (512 low), roughness/AO at half of that: the tiling detail map carries the close-up. Props are capped by real size (≈ 1400 texels per metre, 256..half the preset size) with normal maps one step smaller; zombies and trains keep full colour with half-size normal maps; identical files share one texture. **Use `?q=low` in viewer tabs** when you do not need full textures: preview tabs share one GPU process.

Material textures use LOD bias `log2(render/output) + engine.mipBias` (−0.35) and 4× anisotropy (16× on ultra). Materials with `detail` get a second, finer octave within ~4 m.

## Testing in the real game
`await import('/work/engine/g.js')` on `/?seed=1` gives `G.at(shotName)`, `G.save(name)`, `G.amp(passes)` and `G.ab(off, on)`. It forces preset `high` (the saved setting in localStorage may be lower: check `engine.quality` before judging sharpness) and refuses to shoot while paused, because the pause screen adds depth-of-field blur. **Timestamps include time the GPU spends on other processes.** `work/engine/ab.js` switches passes off one at a time (`engine.skip.add('ssr')`) and scales by a fixed reference job; `work/engine/rt.js` measures the live rAF loop with 12 zombies; `clean.js` reports GPU ms only from samples taken while the GPU was otherwise idle (use this one for budgets); `brk2.js` lists triangles per model and pass. Run them with `tools/gpulock.sh work/engine/session.sh work/engine/<script>.js`.

## Extra engine API (`EngineX`)
`stats.{vramMB, trisBy.shadow, quality, scale, culled}` (`scale` = drawn / output size right now), `dyn` (dynamic resolution), `prepare()`, `lampFaces` (borrowed shadow layers), `scenePending()`, `scene()`, `skip` (Set of passes to leave out, profiling), `timer.best` (passes of the quickest recent frame), `capture()`, `lost` (promise: resolves when the GPU device is lost → offer a reload), `memoryMB`, `debugView`, `setEnvironment('studio'|'dark'|'overcast')`, `lightByName(name)`, `rain {pos,radius,intensity}` (ripple rings), `wetness`, `giScale`, `bounceGain`, `groupGains` (Float32Array 4), `fog`, `addWater()`, `gi` (probe/reflection state, debug), `attachFx({raycast, onBloodDrop})` (forwards to the particle system), `loadModelData(model)` for procedural `GltfModel`s.
`linZ`/`prevDepth` swap every frame: don't cache bind groups on them without keying on the texture.
