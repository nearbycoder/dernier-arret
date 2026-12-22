# LEVEL — station CROIX-NOIRE (owner: level)

All in game coords (metres, +Y up). `public/assets/level/level.json` = `LevelData`. URLs are absolute (`/assets/...`). `shots[].fov` = **vertical degrees**; yaw/pitch radians (yaw 0 → −Z, + = left; pitch + = up).

## Rebuild
```
P=work/venv/bin/python
$P tools/level/textures.py                 # procedural tiles/mortar/strip → work/level/tex       (~25 s)
$P tools/level/scans.py                    # only if work/level/glb_inst/rub_*.glb are missing: CC-BY rubble scans → low-poly
tools/heavy.sh $P tools/level/build.py     # architecture, AO, masks, lightmap UV2 → work/level/glb, geo.pkl (25–100 s)
tools/gpulock.sh $P tools/level/bake.py --size 2048 --spp 16    # iterate; FINAL: --size 4096 --spp 48, once
tools/heavy.sh $P tools/level/probes.py    # SH volume + 15 reflection probes from the baked state (~50 s)
$P tools/level/dress.py                    # cables, seats, fixtures, plates, rubble: probe-lit instances (~5 s)
tools/heavy.sh $P tools/level/assemble.py  # merge + pack + collision + nav + level.json (~15 s, ANYONE may re-run)
```
Or everything in order, with all checks: `tools/level/all.sh [size] [spp] [nobuild]` (log `work/level/all.log`, last line `EXIT 0`).

Checks (seconds each): `check_facing.py` (culled faces / sky leaks, ray-traced from walkable cells), `check_lm.py` (shipped UV2 + lightmaps = the baked ones), `check.py` (lane widths ≥ 1.4 m on the shipped nav), `src/game/__tests__/{level,nav}.test.ts` (spawns, pickups).

**Baked state.** UV2 changes with every `build.py`, so statics and lightmaps are published together: `bake.py` snapshots geometry when it starts (`glb_next`) and publishes `glb_baked` + `geo_baked.pkl` + `lm_baked/` (with a UV2 fingerprint per chunk) at the end, all inside `work/`. `assemble.py` ships statics **and** lightmaps to `public/` together and refuses to run if they don't match; `--unbaked` ships the newest `glb` without lightmaps. Until the next bake, architecture edits are **not** visible in the game. Props, train, decals, lights and pickups are picked up by `assemble.py` alone (their occlusion/bounce arrives with the next bake).

`assemble.py` picks up whatever exists: `public/assets/train/car_{a,b}.glb` (+`_collision.glb`), `work/props/layout.json` (`{instances:[LevelInstance], collision:[{pos,size,yaw|rot,surface}], pickups, emitters, lights, decals}`; `pos` = box centre, `size` = full extents), `work/art2d/placements.json` (`{decals:[LevelDecal]}`). `pickups` replace the built-in ones of the same kind. A pickup without ≥ 4 standing cells within 1.05 m slides ≤ 0.3 m along its surface, else goes to the nearest free floor (logged). Props bigger than 6 m (wrong units) are skipped with their collider (logged). `public/assets/train/train_lights.json` (car A local) is added to the lights, so run bake + probes after it changes. Only changed GLBs are packed again.

`level.json.sky` = radiance seen through the vault hole and stair grille (nothing else is open; both tunnels curve into black end caps).
28 lights. North hall: tubes on the mains, dark in the blackout: `tube_e_broken` 390, `tube_e_north` 90 (failing, z −19), `tube_w_mid` 195, `tube_n_far` 90; plus `daylight_shaft` 3900 (`volumetric` .36), which stays on. Raising `tube_e_north` further does not help silhouettes: auto-exposure takes it back (measured at 150).
Final bake 2026-12-22: 4096 / 48 spp, 364 s; `lm_g0` 4096² = 89.1 MB, `lm_g1..3` 2048² = 22.3 MB each (156 MB BC6H on disk and in VRAM).
A black `hull` group encloses the station outside its walls so no gap shows sky; the probe pass ignores it.
Fluorescent fixtures are one GLB per lamp (`fx_tube_<name>.glb`); emissive material `extras.light` = level light name, so the tube follows its light's flicker and the blackout.

## Compare
`tools/gpulock.sh $P tools/level/blend.py <shot,…|all> [--spp 64] [--w 960] [--baked] [--lm] [--out prefix]` renders `level.json` `shots` in Cycles: default = path-traced reference, `--lm` = what the runtime should show (albedo × lightmap + direct light).

## collision.glb
World-space triangles, one primitive per material, material name = `SurfaceKind`. Stairs are ramps. Two-sided use recommended. Steps never exceed 0.35 m.

## nav.json + nav.bin
`nav.json`: `{version, cell:0.25, origin:[x0,z0], dims:[nx,nz], url, blocked:-999, links:[{kind,a:[x,y,z],b:[x,y,z],cost}]}`

`nav.bin` (little endian, back to back), index `i = iz*nx + ix`, cell centre = `origin + (ix+.5, iz+.5)*cell`:
1. `f32 height[nx*nz]` — floor height, `-999` = blocked. Already eroded by 0.27 m body radius and checked for 1.65 m headroom.
2. `u8 clearance[nx*nz]` — distance to the nearest blocked cell in 0.1 m units (steer away from walls: add cost when < 5).
3. `u8 region[nz*nx]` — seed region id (debug / zone queries), 0 = blocked.

Neighbour cells are connected when |Δheight| ≤ 0.36. Everything else goes through `links`, which are **directed** (a→b), cost in metres-equivalent on top of distance:
`climb` (up a platform edge 0.4–1.5 m, play climb anim) · `drop` (down) · `vault` (over the tunnel barriers, enemies only) · `gate` (through the bent stair grilles, enemies only) · `window` (through the booth window, enemies only).

For the flow field run Dijkstra from the player's cell over cells + reversed links.

## Units (verified in Blender 5.3)
point/spot: **`W = 4π·I`** (measured: 10 cd at 2 m → bake 0.796 = I/(d²π) exactly); rect: `W = π·L·area` (measured 0.1588 vs 0.1592). A rect emits only along `dir` (one-sided, Lambertian): `E = L·∫cosθcosθ'/d² dA`.
