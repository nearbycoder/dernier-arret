# GAMEPLAY — conventions other agents need (owner: gameplay)
*(tuned tables are at the end; conventions first because they are what you integrate against)*

- **Damaging the player**: call `ctx.hurtPlayer?.(damage, dir, zombieId)` — never touch `player.hp`. Gameplay applies god mode/i-frames, subtracts, then emits `playerHit`. `dir` = unit vector from the attacker towards the player.
- **`zombies.spawn(kind, at, opts)`**: `opts.health`, `opts.speed`, `opts.damage` are **multipliers** on the kind's base values (1 = base).
- **`zombies.explode()` / `zombies.damage()`** must emit `zombieHit`/`zombieKill` synchronously, so gameplay can attribute chain explosions, nukes, etc.
- **`zombieKill`** fires exactly once per zombie; `dismember` = zone severed by the killing blow; `airborne` = the zombie was off the ground (climbing, dropping, thrown).
- **Shotgun**: one `shot` event per trigger pull, any number of `zombieHit`. Gameplay groups hits by the last `shot`.
- **Player look**: gameplay integrates mouse → `player.yaw/pitch` (sensitivity, ADS slowdown from `player.adsT`, which weapons write). `player.recoilKick` = `[yaw, pitch]` radians, a *visual* offset owned by weapons, never folded into yaw/pitch by gameplay. For permanent climb (muzzle rise), weapons add to `player.yaw/pitch` directly.
- **`player.eye`** has crouch, stair smoothing, mantle and death drop applied, but **no** head-bob: weapons add bob/sway/lean/roll.
- **Grenades**: weapons own count, throw, physics and blast (calls `zombies.explode` + emits `explosion`). Gameplay reacts to `explosion` (self damage, canister chains, rewards).
- **`mods.damage` ≥ 50** means instakill. `mods.fireRate` 1.6 during `rapid`, `mods.infiniteAmmo` = no magazine drain.
- **`time.scale`** covers slow-mo; everything simulated uses `ctx.time.dt`.
- **`reward`** always comes with a `score` event carrying the same points with no `pos` (medal + ledger line; don't add them twice).
- **`combo`** is re-emitted at ~10 Hz while a chain is alive (the timer runs at a variable rate).
- **`lightsFlicker {strength, seconds}`**: strength 1 = blackout for that long, < 1 = stutter. `src/game/power.ts` applies it to the electric lights. In a blackout they go fully off, outside light (daylight/leak names) fades to 20 %, `post.exposureBias` goes to -0.8, the red lamps (group 2) brighten ×1.7; fire, tunnel glow and the torch are untouched. Weaker flickers never interrupt a blackout; `waveClear` ends it. Gameplay owns `gain` on these lights and `post.exposureBias`; audio only needs to add sound.
- **Nav**: `nav.sample(p)` → `{dir, dist, link?}`. When `link` is present the next leg is a traversal: go to `link.from`, play climb/drop, land on `link.to`.

## Files
| file | what |
|---|---|
| `src/physics/index.ts` | `createPhysics(url)`: BVH rays, cylinder slide-and-step, dilated grid for spheres. Extras over the contract: `fits()`, `headroom()`, `bounds` |
| `src/physics/nav.ts` | `createNav(url)`: LEVEL.md grid → flow field. Extras: `pathDist(p)`, `randomPoint(rng)`, `work(n)`. `link.via` = `vault`/`gate`/`window` (enemy-only links) |
| `src/physics/blueprint.ts` | synthetic level; only loaded when the real files are missing |
| `src/game/{game,player,scoring,waves,items,input,leaderboard,bot,debug}.ts` | run/phases, body, points, director, pickups, devices, boards, autoplay, `window.__game` |
| `server/serve.mjs` | `npm run build && npm start`. Flags `--port N`, `--no-open`, `--dir dist`. Data in `server/data/leaderboard.json` |

`createGame()` also returns (beyond `GameActions`): `markers()` (weapon drops + power-ups with world position and label, for the HUD), `board('all'|'day')`, `slowmo(scale, s)`, `player`, `director`, `scoring`, `items`.
Post parameters written by gameplay each frame: `damage`, `glitch`, `slowmo`, `focusBlur`. Paused keeps the last gameplay camera, blurred; menu/results drift over `level.shots`.
Pickup kinds read from `level.json.pickups`: `shotgun smg rifle ammo medkit grenade gas_canister` (any missing kind falls back to positions in `items.ts`). Canisters are not in the collision mesh.

## Controls (physical keys, so WASD = ZQSD on AZERTY)
Move WASD · Shift sprint · C crouch (toggle) or Ctrl (hold) · Space jump/mantle · LMB fire · RMB aim · R reload · V / middle mouse melee · G grenade · F light · E interact · 1-4 / wheel weapons · Esc or P pause. Standard gamepads work.

## Tuning (source of truth is the code; table names in brackets)
**Movement** [`MOVE`]: walk 3.7, sprint 5.7, crouch 1.9 m/s; ADS ×0.62; back ×0.8; water ×0.86; auto-mantle 0.40–1.45 m in 0.30–0.6 s (platform edge ≈ 0.53 s).
**Health** [`HEALTH`]: 100 hp, regen 24/s after 4.2 s, 0.36 s i-frames against zombies, one hit never kills from above 30 hp.

**Points**: kill = zone (head 100, neck 80, torso 50, gut 45, limb 30) + kind (runner 30, crawler 20, burning 50, screamer 80, brute 400) + 2.5/m beyond 8 m + 25 if dismembered. Non-lethal hit: head 20, neck 15, torso 10, gut 8, limb 5. All × combo × 2 with DOUBLE TARIF.
**Combo**: heat per kill 1, +0.9 headshot, +0.6 melee, +3 brute, +0.35 × tier per reward, 0.12 per hit.
| ×1 | ×2 | ×3 | ×4 | ×5 | ×6 | ×7 | ×8 | ×9 | ×10 | then |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 3 | 7 | 12 | 18 | 25 | 33 | 42 | 52 | 63 | +16 per tier, max ×25 |

Window 5.2 s at ×1, −0.27 s per tier, floor 2.8 s. The clock runs at 45 % when the nearest zombie is > 11 m of path away, 12 % beyond 20 m or in a wave's first 3 s, and stops in intermission. A kill refills it, a hit adds 0.35 s, being hurt costs one tier.
**Wave bonus**: (250 + 150·wave) × (0.5 + accuracy), ×2 on specials, × combo.
**Rewards**: 34, in `REWARDS` (`scoring.ts`); milestone ones (combo, flawless, accuracy, untouched) are not multiplied.

**Waves** [`waveSpec(n)`] — hp/dmg are multipliers on `KINDS`; speed is for shamblers (runners, crawlers, burning: ×0.86 → ×1.22).
| wave | title | count | max alive | speed | hp | dmg | special / guaranteed |
|---|---|---|---|---|---|---|---|
| 1 | PREMIER MÉTRO | 8 | 6 | 1.08 | 1.00 | 0.72 |  |
| 2 | VOYAGEURS PRESSÉS | 11 | 8 | 1.16 | 1.07 | 0.80 | 2× runner |
| 3 | TRAFIC PERTURBÉ | 14 | 11 | 1.23 | 1.15 | 0.89 |  |
| 4 | ANNONCE SONORE | 17 | 13 | 1.31 | 1.25 | 0.97 | 2× screamer |
| 5 | HEURE DE POINTE | 28 | 20 | 1.38 | 0.82 | 1.06 | rush |
| 6 | OBJET ENCOMBRANT | 19 | 16 | 1.46 | 1.50 | 1.15 | 1× screamer, 1× brute |
| 7 | TÊTE DE TRAIN | 22 | 18 | 1.53 | 1.65 | 1.23 | 1× screamer |
| 8 | RETARD INDÉTERMINÉ | 25 | 20 | 1.60 | 1.81 | 1.31 | 1× screamer, 1× brute |
| 9 | SERVICE MINIMUM | 28 | 21 | 1.68 | 1.99 | 1.40 | 1× screamer |
| 10 | PANNE DE COURANT | 24 | 18 | 1.51 | 2.19 | 1.48 | blackout, 2× screamer |
| 12 | VOIE OCCUPÉE | 30 | 22 | 1.91 | 2.63 | 1.66 | 2× screamer, 1× brute |
| 15 | CONVOI EXCEPTIONNEL | 25 | 14 | 2.00 | 3.41 | 1.91 | brutes, 4× brute |
| 18 | SANS RETOUR | 44 | 25 | 2.00 | 4.33 | 2.17 | 3× screamer, 2× brute |
| 20 | VOIE EN FEU | 48 | 26 | 2.00 | 5.03 | 2.33 | fire, 3× screamer, 3× brute |
| 25 | HEURE DE POINTE | 58 | 23 | 2.00 | 4.23 | 2.40 | rush |
| 30 | PANNE DE COURANT | 60 | 26 | 1.72 | 9.47 | 2.40 | blackout, 2× screamer |

Specials cycle every 5th wave: rush → blackout → brutes → fire.
**Spawning**: packs from one spawn point; never in view under 12 m, nor within 6.5 m; prefers ~19 m of path (13 m for the opening pack), empty zones, unused points and, from wave 3, your back. The first two zombies of wave 1 are placed in view at ~11 m. Stress (damage taken, zombies within 4.5 m) above 1 for 2.5 s triggers a 2.5-5 s lull, except in rush waves. The last 3 stragglers speed up ×1.35, the very last ×1.8. A zombie that has not moved 0.8 m in 9 s, unseen, is respawned.
**Unlocks**: shotgun after wave 1, SMG after 3, rifle after 5. The pistol reserve never runs out. Ammo crates refill everything (40 s cooldown, reset between waves).
**Power-ups**: one every 11-19 kills, at least 13 s apart, on the ground for 24 s. COUP UNIQUE 14 s, DOUBLE TARIF 20 s, CADENCE EXPRESS 14 s, PLEIN DE MUNITIONS, ÉVACUATION (from wave 3), SECOURS (favoured when hurt).
**Canisters**: 4.6 m, 900 damage, chain, restock every 2 waves. The player takes 6-45 from any blast.

## Balance (headless bots, real collision/nav/KINDS/weapon stats, stub animation)
`sh src/game/__tests__/sim.sh 9` — 9 runs each, medians. Runs are capped at 14 minutes.
| bot | wave | minutes | score | best run | best combo | accuracy | headshot kills |
|---|---|---|---|---|---|---|---|
| novice | 5 | 3.2 | 139 k | 352 k | ×7 | 66 % | 20 % |
| average | 9 | 5.3 | 389 k | 1.43 M | ×9 | 68 % | 27 % |
| good | 13 | 7.9 | 1.03 M | 1.25 M | ×11 | 81 % | 34 % |
| pro | 15 | 8.7 | 1.74 M | 2.46 M | ×15 | 82 % | 59 % |

Bots are not people: treat this as a relative curve until someone plays. Levers, in order: `waveSpec().damage`, `.speed`, `HEALTH.regenDelay`, `comboWindow`.
House rivals (always labelled «MAISON», `house: true`): 25 k, 100 k, 350 k, 1 M, 2.5 M.

## QA API — `window.__game`
`start() menu() state() perf(sec) god(b) give('all'|weapon) power(kind) kill()` · `wave(n)` (0 = empty sandbox) · `spawn(kind, n, dist=7)` in front of the player · `teleport(x,y,z,yaw,pitch) look(yaw,pitch) shot(name|index)` · `freeze(b) timescale(x)` · `press(action, frames)` with InputState names or `forward/back/left/right` · `bot(true|'novice'|'average'|'good'|'pro'|false)`.
Deterministic: `step(n, dt=1/60)` stops rAF driving and runs n frames; `await stepAsync(n, dt)` also waits for the GPU; `resume()` returns to real time. Use `?seed=N` for repeatable runs.
A hidden tab gets no rAF: use `stepAsync` there.

## Tests
`node --experimental-strip-types --test src/game/__tests__/*.test.ts` (physics, nav, real level, game rules, server). `navperf.ts`, `trace.ts <skill> <seed> <min>` and `sim.sh` are tools.
