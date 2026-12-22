# DECALS (owner: art2d)

`public/assets/decals/atlas.json` — 250 decals, 10 layers of 2048² (albedo+opacity BC7, normal BC5, **normal and ORM at half resolution**, a = normal/roughness opacity). Names are stable.

- `kind:'blood_splat'` (family base) → random variant. `blood_splat_0` → exactly the first one, `_1…` the others.
- `size` in atlas.json = real-world size in metres of the whole image. Keep the aspect. Bullet craters fill ~⅓ of it: spawn `bullet_tile` at .24–.34 m, `_concrete` ≈.20, `_wood` ≈.16, `_metal` ≈.12, `_glass` ≈.42.
- `rot` 0: wall → texture up = world up, u = viewer's right; floor → u = +X, texture up = −Z.
- Directional: drips/streaks run towards −v (down); smear, drag and cast-off travel along +u; footprints point to +v; `grime_edge`, `base_moss`, `dust_pile_0/_2` have their bottom edge on the junction.
- `normalStrength:-1` (plates, puddles, fresh pools, oil) = rigid/liquid surface: the shader uses the box axis as base normal, so tile joints and concrete bumps do not show through.
- Curved vault: box depth ≥ .14 + h²/19 (what `place.py` does) so tall posters reach the wall top and bottom.
- Bigger stand-alone versions (posters, bays, notices, plates, maps): `public/assets/art/index.json` → `{name:{size,albedo,normal,orm}}`.

## Rebuild
```
tools/art2d/bg.sh <bullets|blood|grime|signs|graffiti|prints> '<job regex>'   # → work/art2d/out
tools/art2d/bg.sh pack_atlas ; tools/art2d/bg.sh pack_art                      # only changed layers are encoded
work/venv/bin/python tools/art2d/place.py                                      # → work/art2d/placements.json (then tools/level/assemble.py, or --apply = swap our decals inside level.json)
work/venv/bin/python tools/art2d/docs.py                                       # this file + credits
```
`place.py` prints an overdraw estimate, names missing from the atlas and placements dropped because they would hang over an opening.

## Bullet impacts
| name | variants | size m (first) | notes |
|---|---|---|---|
| `bullet_concrete` | 6 | 0.20×0.20 | impact craters, chipped cement |
| `bullet_glass` | 5 | 0.42×0.42 | hole + radial/concentric fractures |
| `bullet_metal` | 6 | 0.12×0.12 | dent, bare metal ring, burnt halo |
| `bullet_tile` | 6 | 0.24×0.24 | broken faïence, crazed glaze, exposed render |
| `bullet_wood` | 4 | 0.16×0.16 | splintered hole |

## Blood
| name | variants | size m (first) | notes |
|---|---|---|---|
| `blood_castoff` | 2 | 1.60×0.80 | weapon cast-off arcs, travel = +u |
| `blood_drag_dry` | 1 | 2.40×0.75 | old brown drag trail |
| `blood_drag_end` | 1 | 2.40×0.75 | fading end |
| `blood_drag_mid` | 2 | 2.40×0.75 | tileable-ish middle |
| `blood_drag_start` | 1 | 2.40×0.75 | drag trail, travel = +u; chain start→mid(s)→end with ~22 % overlap |
| `blood_drip` | 4 | 0.75×1.50 | wall runs, gravity = −v |
| `blood_dry` | 2 | 0.71×0.71 | old brown stains |
| `blood_foot` | 4 | 0.15×0.34 | bloody soles, toe = +v |
| `blood_hand` | 6 | 0.26×0.30 | handprints; _2 _3 _5 slide downwards |
| `blood_pool` | 4 | 1.00×1.00 | pool with serum rim; scales well (growTime); _3 dried |
| `blood_smear` | 4 | 1.50×0.56 | wipe, travel = +u |
| `blood_splat` | 12 | 0.91×0.91 | spatter with tails (0–3, 9 large; 4–8, 10, 11 small) |

## Grime, water, floor
| name | variants | size m (first) | notes |
|---|---|---|---|
| `base_moss` | 3 | 2.00×0.50 | moss at wall foot |
| `crack` | 4 | 1.20×1.60 | structural cracks with relief |
| `damp` | 2 | 1.80×1.80 | dark wet halo |
| `dust_pile` | 3 | 1.60×0.80 | plaster dust & grit; 0/2 lie against a wall (bottom edge = wall) |
| `grime_edge` | 2 | 2.40×0.60 | dirt against a junction (bottom edge = junction) |
| `grime_scuff` | 2 | 1.80×0.90 | traffic dirt |
| `gum` | 2 | 1.00×1.00 | flattened gum |
| `leak_grime` | 1 | 2.00×1.00 | dark leak band |
| `leak_hole` | 2 | 0.80×0.80 | leaking hole |
| `leak_moss` | 2 | 2.00×1.00 | mossy leak band |
| `leaves` | 3 | 1.10×1.10 | wet dead leaves |
| `limescale` | 3 | 1.20×1.80 | calcite runs with relief |
| `mould` | 2 | 1.10×1.10 | colonies |
| `oil` | 2 | 1.20×1.20 | oil stain, glossy |
| `puddle` | 6 | 2.20×2.20 | roughness ≈.04, slightly dark, flat normal; use on floors |
| `rust_run` | 1 | 0.28×1.12 | single thin rust run |
| `rust_streak` | 3 | 0.80×1.20 | rust runs |
| `scorch` | 3 | 1.80×1.80 | burnt floor |
| `soot` | 3 | 2.60×2.60 | plume/blot/ceiling lick (_2: source at top edge) |
| `tactile_wear` | 2 | 2.00×0.42 | podotactile strip, .42 m, domes worn/missing |
| `tiles_missing` | 4 | 1.05×0.75 | missing faïence patch: render + adhesive ridges + broken rims (align rot to 0/π) |
| `wet_streak` | 3 | 1.10×2.20 | shiny water runs |

## Signage
| name | variants | size m (first) | notes |
|---|---|---|---|
| `clock_face` | 1 | 0.52×0.52 | clock stopped at 23:47 |
| `door_number` | 1 | 0.30×0.14 |  |
| `line_map` | 1 | 2.56×0.24 | train strip map, 22 stops |
| `line_map_platform` | 1 | 2.40×0.56 | platform map |
| `plate_station` | 2 | 1.28×0.32 | CROIX-NOIRE enamel, small |
| `plate_station_large` | 2 | 3.20×0.80 | CROIX-NOIRE enamel, bays |
| `sign_direction` | 4 | 1.60×0.30 | direction plates (Porte des Cendres / Val-des-Ormes) |
| `sign_extincteur` | 1 | 0.20×0.30 | extinguisher |
| `sign_line0` | 1 | 0.36×0.36 | line 0 bullet |
| `sign_notice` | 5 | 0.60×0.15 | small enamel notices |
| `sign_ria` | 1 | 0.28×0.28 | fire hose |
| `sign_secours` | 1 | 0.50×0.25 | first aid / triage |
| `sign_sortie` | 3 | 0.96×0.24 | SORTIE plates (0 none, 1 →, 2 ←) |
| `sign_voie` | 2 | 0.24×0.24 | track numbers 1/2 |
| `sticker_alarme` | 1 | 0.22×0.07 |  |
| `sticker_mains` | 1 | 0.16×0.22 |  |
| `sticker_nosmoking` | 1 | 0.18×0.18 |  |
| `sticker_places` | 1 | 0.34×0.11 |  |
| `sticker_portes` | 1 | 0.42×0.09 |  |
| `warn_danger_mort` | 2 | 0.30×0.42 | third-rail warning (0 tall, 1 wide) |

## Printed matter
| name | variants | size m (first) | notes |
|---|---|---|---|
| `bay` | 4 | 4.00×3.00 | 4×3 m décollage bays (opaque) |
| `flyer` | 8 | 0.21×0.30 | missing persons, silhouettes only |
| `flyer_child` | 1 | 0.30×0.21 | missing persons, silhouettes only |
| `notice` | 6 | 0.30×0.21 | 0 travellers · 1 disinfection · 2 triage · 3 ration · 4 curfew · 5 timetable |
| `paper_litter` | 4 | 1.20×1.20 | loose sheets/newspaper on floor |
| `poster_ambreline` | 1 | 0.80×1.20 |  |
| `poster_blandor` | 1 | 0.80×1.20 |  |
| `poster_boxe` | 1 | 0.60×0.90 |  |
| `poster_cap_morgane` | 1 | 0.80×1.20 |  |
| `poster_cirque` | 1 | 0.80×1.20 |  |
| `poster_corbeaux` | 1 | 0.60×0.90 |  |
| `poster_derniere_rame` | 1 | 0.80×1.20 |  |
| `poster_evacuation` | 1 | 0.60×0.90 |  |
| `poster_hibou` | 1 | 0.80×1.20 |  |
| `poster_jazz` | 1 | 0.60×0.90 |  |
| `poster_mains` | 1 | 0.60×0.90 |  |
| `poster_marquisette` | 1 | 0.80×1.20 |  |
| `poster_meridienne` | 1 | 0.80×1.20 |  |
| `poster_miroir` | 1 | 0.60×0.90 |  |
| `poster_morsure` | 1 | 0.60×0.90 |  |
| `poster_orages` | 1 | 0.80×1.20 |  |
| `poster_vesta` | 1 | 0.80×1.20 |  |
| `poster_zone_contaminee` | 1 | 0.60×0.90 |  |
| `tape_cordon` | 1 | 1.60×0.07 | cordon tape |
| `tickets` | 1 | 0.35×0.35 | métro tickets |

## Graffiti
| name | variants | size m (first) | notes |
|---|---|---|---|
| `marker` | 5 | 0.34×0.16 | ballpoint/marker scribbles |
| `msg_arrow` | 2 | 1.19×0.66 | arrows (0 red, 1 white) |
| `msg_cross` | 1 | 0.90×0.97 |  |
| `msg_dernier_train` | 1 | 2.25×0.74 |  |
| `msg_eau_non` | 1 | 1.01×0.49 |  |
| `msg_ils_entendent` | 1 | 2.21×0.94 |  |
| `msg_jour_9` | 1 | 0.98×0.35 |  |
| `msg_lucie` | 1 | 2.53×0.38 |  |
| `msg_morts_ici` | 1 | 1.57×0.36 |  |
| `msg_ne_montez_pas` | 1 | 2.81×1.35 |  |
| `msg_pas_seuls` | 1 | 1.03×0.38 |  |
| `msg_priez` | 1 | 1.57×0.77 |  |
| `msg_search_mark` | 1 | 0.89×0.81 |  |
| `msg_silence` | 1 | 1.73×0.66 |  |
| `msg_sortie_barree` | 1 | 2.25×0.66 |  |
| `msg_trop_longtemps` | 1 | 1.93×0.68 |  |
| `piece` | 2 | 3.09×1.37 | large pieces |
| `stencil` | 5 | 0.97×0.68 | 0 ZONE INTERDITE · 1 skull · 2 LIGNE 0 PK · 3 PAS DE LUMIÈRE PAS DE BRUIT · 4 eye |
| `tag` | 12 | 1.25×0.44 | marker/spray tags |
| `tally` | 2 | 0.42×0.30 | tally marks (0 scratched, 1 pencil) |
| `throwup` | 4 | 1.86×1.19 | two-colour throw-ups |
