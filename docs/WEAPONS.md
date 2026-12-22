# Weapons (src/weapons, public/assets/weapons)

`createWeaponSystem(): WeaponSystem` from `src/weapons/index.ts`. Call `init(ctx)` once after `ctx.engine` exists, then `update(dt)` every frame. It writes `engine.camera` only while `ctx.phase` is `playing` or `dying`; in any other phase the viewmodel is hidden and the camera is left alone.

| id | clip | rpm | notes |
|---|---|---|---|
| pistol | own `reload_tac` / `reload_full` | semi | slide locks back on empty |
| shotgun | `shell_start/loop/end`, `pump` | pump | reload one shell at a time; fire interrupts it |
| smg | `reload_tac` / `reload_full` | auto | red dot (parallax-correct, `viewmodel.aimDot`) |
| rifle | `reload_tac` / `reload_full` | auto | iron sights |

R with a full magazine = press-check (clip `check`): pistol slide 11 mm back, SMG/rifle bolt ~30 mm, shotgun pump ~45 mm, look, close. It no longer swaps a full magazine to gain one round. A tactical reload of a partly used magazine still keeps the chambered round (+1).

Clips: `idle fire reload_tac reload_full check draw raise hide melee` (shotgun: `shell_start shell_loop shell_end pump` instead of the reloads). `draw` plays the first time a weapon is taken out, `raise` afterwards.
Events: `magOut magDrop magIn bolt shellIn pump checkOpen checkClose`. `magDrop` turns the empty magazine into a rigid body (pistol: both reloads; SMG/rifle: empty reload only; last three are kept).
The pistol's empty reload ends with the support thumb on the slide stop. An overhand rack was authored too, but from a chest camera the forearm hides the gun and passes through the lens.

## Files
- `tunables.ts`: every number. `DEFS[weapon]`: damage, falloff, penetration, spread, kick, pattern, springs, ADS, hip pose (`hip`, `hipRot`), `sprint`, `retractLen`. `MOTION`: body-camera and light values. `ctx.settings.motion` scales sway.
- `bodycam.ts`: dead-zone aim, camera lag/overshoot, breathing, footfalls, landing, wall retraction, delayed recoil shock, death fall.
- Mantle: `plantHand()` in `index.ts` puts the free hand on the ledge while the body climbs (idle and press-check states only); `viewmodel.left.at` pins that shoulder to the chest instead of the lowered gun.
- `viewmodel.ts`: clip playback and cross-fades, two-bone arm IK, slide/bolt, fingers, left-hand override (`left`), `palm` = hand frame derived from the skeleton.
- `rigid.ts`: casings, magazines, grenade, dropped gun: two-sphere capsules with bounce, friction, sleep.
- `springs.ts`: exact damped spring; `snap()` = fast out (`up`), slow home (`w`).
- `index.ts`: state machine, ballistics, impacts, casings, grenade, light, melee.

## Recoil
Per weapon in `DEFS`: `kick` (peak deg / m), `spring` (`up` snap, `w` return, `z` damping, `push` shove along the bore), `pivot` (wrists for the pistol, butt in the shoulder for long guns), `cam` (what the chest feels, one frame later).
Pistol: sharp flip about the wrists, back in ~0.2 s. SMG: small fast chatter. Rifle: push and climb. Shotgun: 7 cm shove, slow settle into the pump stroke.

## Behaviour other systems rely on
- `player.yaw/pitch` react to the mouse on the same frame. The gun leads, the camera follows. Bullets go where the barrel points, not to the screen centre.
- `player.recoilKick` = `[yaw, pitch]` in radians, visual only. Permanent climb is written to `player.yaw/pitch`.
- `hipRot` is presentation only; it is removed again for shots and for the light direction.
- Weapon light: `spot`, `shadow: 'dynamic'`, 900 cd peak, inner .05 / outer .6 rad, range 45, volumetric 1. A weak shadowless `fill` point (`MOTION.fill`, .08 cd) keeps hands readable; auto-exposure amplifies it in dark rooms, so raise it carefully or the gloves turn flat grey.
- Bullet decals: `DECAL_SIZE` in `index.ts`, sizes from docs/DECALS.md (tile .28, concrete .20, wood .16, metal .12, glass .42), ×1.15 rifle, ×.95 pistol/SMG, ×.7 per shotgun pellet.
- Muzzle light comes from the engine `muzzle` effect. `MOTION.flashLight` (0) can add more.

## Bench
`/src/weapons/test.html` on the dev server: real engine, box room. Click to lock; WASD, Shift, C, Space, LMB, RMB, R, V, G, F, 1-4. Reload the page after edits (HMR is off).
From the console: `__b.equip('rifle')`, `__b.step(n, dt, input)`, `__b.strip(name, [[frame, input]], [frames])`. Strips are posted to `tools/weapons/recv.py` (127.0.0.1:5207) and saved as `work/shots/weapon_<name>.png`. Run one strip at a time: overlapping strips mix their frames.
`weapons.debug`: `defs`, `motion`, `vm()`, `cam()`, `state()`, `force(clip)`, `slot(id)`, `bits()` (loose casings and magazines).
`__b.suite(tag, weapons, 'pose fire tac full check')` = standard contact sheets. `__b.views(name, 'left right top …')` = inspection cameras with even light. `__b.probe(script, frames)` = numbers without rendering: worst frame-to-frame jump of gun, hand and camera, and arm reach. Start long runs with `__b.run(fn)` and poll `__b.busy`.

## Asset pipeline
```
tools/heavy.sh work/venv/bin/python tools/weapons/arms.py 4096   # arms mesh + maps, ~90 s CPU (2048 for drafts)
work/venv/bin/python tools/weapons/gun.py                        # gun maps 1K -> 2K, markings, wear
tools/heavy.sh work/venv/bin/python tools/weapons/build.py       # -> work/weapons/raw/<id>.glb/.json
work/venv/bin/python tools/weapons/anim.py [id]                  # hand poses, authored clips, sleeve ends -> work/weapons/<id>.glb + public JSON
tools/heavy.sh env MAX=2048 tools/weapons/pack.sh [id]           # -> public/assets/weapons/<id>.glb
tools/heavy.sh work/venv/bin/python tools/weapons/misc.py        # casings, grenade
```
- All four weapons share one arm mesh and one 2K arm texture set.
- JSON and GLB belong together: always run `anim.py` and `pack.sh` for the same weapon.
- `hand.py` = offline hand lab: skinning, signed distance field of the gun, contact solver for finger poses, clay renders. Solved grips are in `grips.json` (`pistol`, `pistol_front`, `pistol_grab`).
- Glove and sleeve colours are real cloth values (knit .030, ripstop .05, leather .08 linear). Below that, hands become black blobs in any light.
- Root space: origin = trigger centre on the bore axis, barrel -Z, up +Y, metres.
- GLBs carry explicit TANGENTs, w chosen for OpenGL (green-up) normal maps. Keep them.
- Held props (magazine, shell) are split where the source animation teleports, so they never glide through the air.
- Sources and licences: `credits/weapons.json` (all CC-BY 4.0). The non-commercial set was not used.

## References
Real handling: index finger along the magazine front (gundigest.com, trex-arms.com), seating with the palm heel (shootingillustrated.com, americanrifleman.org), overhand rack vs slide release ([luckygunner.com](https://www.luckygunner.com/lounge/reload-semi-automatic-pistol/)). Thumbs-forward grip: [shootingillustrated.com](https://www.shootingillustrated.com/articles/2011/11/18/thumbs-forward-handgun-grip), [outdoorlife.com](https://outdoorlife.com/guns/how-to-hold-a-pistol), [ssusa.org](https://www.ssusa.org/articles/2018/7/17/our-guide-to-finding-your-best-pistol-grip-stance). Gun high in the workspace, palm drives the magazine: [shootingillustrated.com](https://www.shootingillustrated.com/articles/2020/2/5/handgun-reloads-how-to-expert-tips/). Muzzle rise comes mostly after the bullet has left: [luckygunner.com](https://www.luckygunner.com/lounge/how-recoil-affects-handgun-accuracy/). Weapon framing in body-cam games: [rifleconfigurator.com](https://www.rifleconfigurator.com/articles/bodycam-game-guns). Body-cam feel: dead-zone aim plus wobble (80.lv UE5 body-cam tutorial, Unrecord Steam discussions). No developer breakdown of Unrecord's camera was found.
