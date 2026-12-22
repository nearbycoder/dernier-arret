# ZOMBIES — asset contract (owner: zombie-assets)

## Skeleton (FROZEN)
One humanoid, 36 joints, shared by every body, every LOD, `clips.glb` and `placeholder.glb`. `public/assets/zombies/skeleton.json` has rest positions, bone ends and suggested capsule radii.
- **Faces +Z**, up +Y, left = +X, feet on y=0, 1.78 m tall, metres. To face game yaw ψ (yaw 0 looks at −Z) rotate the instance by ψ+π about Y.
- **Every joint has an identity rest rotation and unit scale** – the local rest TRS is only a translation (child − parent). So a local rotation is expressed in *model axes*: +X rotation pitches forward, +Y turns to the character's left, +Z rolls. Inverse bind = translate(−restPos).
- **glTF node i (0..35) = joint i in every file, in this order.** Pose/local buffers made for one file fit all others; mesh nodes come after index 35.
```
0 root (ground, never animated)   1 hips  2 spine  3 spine1  4 spine2  5 neck  6 head  7 jaw
8 l_shoulder(clavicle) 9 l_arm 10 l_forearm 11 l_hand 12 l_thumb1 13 l_thumb2 14 l_index1 15 l_index2 16 l_mid1 17 l_mid2   (mid = middle+ring+pinky)
18..27 same with r_       28 l_upleg 29 l_leg 30 l_foot 31 l_toe     32..35 same with r_
```
Parents: root→hips→spine→spine1→spine2→{neck→head→jaw, shoulder→arm→forearm→hand→{thumb1→2,index1→2,mid1→2}}, hips→upleg→leg→foot→toe.
Rest pose = relaxed A-pose, elbows bent, hands forward. Jaw opens with **+X** rotation (0…0.55 rad; TMJ pivot). Elbow flex = bone toward front; knee flex = +X on `leg`.

## Files (public/assets/zombies/)
| file | what |
|---|---|
| `placeholder.glb` | nude base body on the skeleton (available now, for runtime dev) |
| `bodies.json` | list of bodies: `{id, kinds:[ZombieKind…], lod0, lod1, lod2, tris:{lod0,lod1,lod2}, scale:[min,max], girth, clips:{…preferred tags}, parts:{meshName: role}}` |
| `<id>.glb`, `<id>_lod1.glb`, `<id>_lod2.glb` | skinned bodies, all LODs share the same `.bct` textures; mesh nodes `body` (skin), `head_parts` (eyes/teeth/tongue/brows), `cloth` (all garments, one draw), `hair` (alpha-tested strands; LOD2 keeps it only on long-haired bodies; none on the burnt body), `stumps` (crawler thighs, LOD0/1) |
| `clips.glb` + `clips.json` | skeleton-only GLB with all clips, 30 fps, in place |
| `gore.json` + `gore/*.glb` | stump caps + rigid severed parts + gibs |

`clips.json`: `{ fps, clips: { name: { duration, loop, speed (m/s along +Z at playback 1.0), turn? (rad over clip), rootMotion?: [[t,x,y,z,yaw]…] (non-loop movers: climb/drop/lunge; add to instance), contacts:{l:[[t0,t1]…], r:[…]}, hit?: t, hits?: [t…], hand?: 'l'|'r'|'both'|'mouth', tags:[…] } } }`.
Clip names (stable): `shamble_1..7 walk_1..3 run_1..4 idle_1..3 sniff twitch turn_l turn_r attack_l attack_r attack_double attack_bite attack_lunge hit_head_l hit_head_r hit_head_b hit_chest hit_gut hit_shoulder_l hit_shoulder_r hit_leg_l hit_leg_r knockdown_back knockdown_front getup_back getup_front crawl_1 crawl_2 crawl_attack climb_ledge window_out drop_land scream feed death_1..4`.
Hit reacts start and end near the neutral hunched stance; play them as a masked/blended layer. Looping clips have frame N == frame 0.

`gore.json`: `{ caps: { <joint>: {url, offset:[x,y,z], scale} }, severed: {…}, gibs:[…] }`. Collapse the joint's matrix (scale≈0 at the joint origin) → attach the cap with `capModel = jointParentModelMatrix(…)`: caps are authored in model axes with the origin at the *joint rest position*, so `world = instance · pose[parent] · translate(jointRest − parentRest + offset)`.

## Bodies
| id | kind | read in the dark |
|---|---|---|
| `commuter` | walker | charcoal suit, torn shoulder, soaked shirt front |
| `worker` | walker | orange hi-vis with retro bands, biker boots |
| `medic` | walker | petrol scrubs, pale clogs, bob hair |
| `coat` | walker | long open coat, sweater, tight jeans, long hair |
| `teen` | runner, walker | young adult, hoodie, jeans, trainers |
| `brute` | brute | wide, ballistic vest without insignia, cropped hair |
| `runner` | runner | shirtless, starved, visible ribs, torn jeans |
| `burnt` | burning | carbon crust with raw cracks, no hair |
| `screamer` | screamer | pale torn dress, long wet hair, split mouth |
| `crawler` | crawler | no legs below mid-thigh, wound stumps; use only clips tagged `crawler` (`crawl_2`, `crawl_attack`); `crawl_1` is hands-and-knees and would leave the stumps hovering |

Occlusion/roughness maps ship at 1K (`publish.py`), colour and normal at 2K. LOD budget: LOD0 ≤22k tris, LOD1 ≤6.5k, LOD2 ≈2.4k (distance and shadow casting). Suggested switch: LOD1 past ~7 m, LOD2 past ~16 m.
Materials: `skin` (kind skin), `cloth` (kind cloth), `eyes_teeth`, `hair` (kind hair, MASK .38, double sided), `gore_flesh` (caps, gibs, stumps). `COLOR_0` = grime / wetness / damage / 1.
Extra clip fields: `height` (climb/drop height, m), `ledgeZ` (hand contact distance in front of root), `endYaw`, `land` (touch-down time).
`gore.json` `severed` holds only `ribs`; whole limbs are detached by the runtime from the live body.

## Rebuild
```
tools/zombies/fetch.sh <pack…>                                              # sources → work/zombies/src
cc -O3 -ffast-math -dynamiclib -o work/zombies/cache/fast.dylib tools/zombies/fast.c
tools/heavy.sh work/venv/bin/python tools/zombies/clips.py                   # then packclips.py
tools/heavy.sh work/venv/bin/python tools/zombies/gore.py
tools/heavy.sh work/venv/bin/python tools/zombies/bodies.py <id> --q 1 --nopack   # --q .5 = quick look
tools/heavy.sh work/venv/bin/python tools/zombies/publish.py <id>            # packs LODs, prunes replaced textures, rewrites bodies.json
work/venv/bin/python tools/zombies/soft.py work/zombies/build/<id>.glb out.png --views face,face34,torso,front,back --light torch
```
