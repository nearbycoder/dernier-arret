"""docs/DECALS.md + credits/art2d.json from atlas.json"""
import json,os,re
R=os.path.abspath(os.path.dirname(__file__)+'/../..'); J=json.load(open(R+'/public/assets/decals/atlas.json')); E,F=J['entries'],J['families']
D=dict(bullet_concrete='impact craters, chipped cement',bullet_tile='broken faïence, crazed glaze, exposed render',bullet_metal='dent, bare metal ring, burnt halo',bullet_glass='hole + radial/concentric fractures',bullet_wood='splintered hole',
 blood_splat='spatter with tails (0–3, 9 large; 4–8, 10, 11 small)',blood_castoff='weapon cast-off arcs, travel = +u',blood_drip='wall runs, gravity = −v',blood_pool='pool with serum rim; scales well (growTime); _3 dried',blood_smear='wipe, travel = +u',blood_drag_start='drag trail, travel = +u; chain start→mid(s)→end with ~22 % overlap',blood_drag_mid='tileable-ish middle',blood_drag_end='fading end',blood_drag_dry='old brown drag trail',blood_hand='handprints; _2 _3 _5 slide downwards',blood_foot='bloody soles, toe = +v',blood_dry='old brown stains',
 puddle='roughness ≈.04, slightly dark, flat normal; use on floors',damp='dark wet halo',soot='plume/blot/ceiling lick (_2: source at top edge)',scorch='burnt floor',limescale='calcite runs with relief',wet_streak='shiny water runs',rust_streak='rust runs',rust_run='single thin rust run',mould='colonies',oil='oil stain, glossy',crack='structural cracks with relief',tiles_missing='missing faïence patch: render + adhesive ridges + broken rims (align rot to 0/π)',dust_pile='plaster dust & grit; 0/2 lie against a wall (bottom edge = wall)',leaves='wet dead leaves',grime_scuff='traffic dirt',grime_edge='dirt against a junction (bottom edge = junction)',leak_moss='mossy leak band',leak_grime='dark leak band',leak_hole='leaking hole',base_moss='moss at wall foot',gum='flattened gum',tactile_wear='podotactile strip, .42 m, domes worn/missing',
 plate_station_large='CROIX-NOIRE enamel, bays',plate_station='CROIX-NOIRE enamel, small',sign_sortie='SORTIE plates (0 none, 1 →, 2 ←)',sign_direction='direction plates (Porte des Cendres / Val-des-Ormes)',sign_line0='line 0 bullet',line_map='train strip map, 22 stops',line_map_platform='platform map',clock_face='clock stopped at 23:47',warn_danger_mort='third-rail warning (0 tall, 1 wide)',sign_ria='fire hose',sign_extincteur='extinguisher',sign_secours='first aid / triage',sign_notice='small enamel notices',sign_voie='track numbers 1/2',
 poster='',bay='4×3 m décollage bays (opaque)',notice='0 travellers · 1 disinfection · 2 triage · 3 ration · 4 curfew · 5 timetable',flyer='missing persons, silhouettes only',paper_litter='loose sheets/newspaper on floor',tickets='métro tickets',tape_cordon='cordon tape',tag='marker/spray tags',throwup='two-colour throw-ups',piece='large pieces',stencil='0 ZONE INTERDITE · 1 skull · 2 LIGNE 0 PK · 3 PAS DE LUMIÈRE PAS DE BRUIT · 4 eye',marker='ballpoint/marker scribbles',tally='tally marks (0 scratched, 1 pencil)',msg_arrow='arrows (0 red, 1 white)')
rows=[]; seen=set()
for n in sorted(E):
    b=next((b for b,v in F.items() if n in v or n==b+'_0'),n)
    if b in seen: continue
    seen.add(b); v=F.get(b,[b]); s=E[b]['size']; d=D.get(b,next((D[k] for k in sorted(D,key=len,reverse=True) if b.startswith(k) and D[k]),'')); rows.append((b,len(v),s,d))
def cat(b): return next((c for c,p in (('Bullet impacts','bullet'),('Blood','blood'),('Printed matter','poster|bay|notice|flyer|paper|tickets|tape'),('Signage','plate|sign|line|clock|warn|sticker|door'),('Graffiti','msg|tag|throw|piece|stencil|marker|tally')) if re.match(p,b)),'Grime, water, floor')
o=f"""# DECALS (owner: art2d)

`public/assets/decals/atlas.json` — {len([1 for n in E if not (n.endswith('_0'))])} decals, {J['layers']} layers of {J['size']}² (albedo+opacity BC7, normal BC5, **normal and ORM at half resolution**, a = normal/roughness opacity). Names are stable.

- `kind:'blood_splat'` (family base) → random variant. `blood_splat_0` → exactly the first one, `_1…` the others.
- `size` in atlas.json = real-world size in metres of the whole image. Keep the aspect. Bullet craters fill ~⅓ of it: spawn `bullet_tile` at .24–.34 m, `_concrete` ≈.20, `_wood` ≈.16, `_metal` ≈.12, `_glass` ≈.42.
- `rot` 0: wall → texture up = world up, u = viewer's right; floor → u = +X, texture up = −Z.
- Directional: drips/streaks run towards −v (down); smear, drag and cast-off travel along +u; footprints point to +v; `grime_edge`, `base_moss`, `dust_pile_0/_2` have their bottom edge on the junction.
- `normalStrength:-1` (plates, puddles, fresh pools, oil) = rigid/liquid surface: the shader uses the box axis as base normal, so tile joints and concrete bumps do not show through.
- Curved vault: box depth ≥ .14 + h²/19 (what `place.py` does) so tall posters reach the wall top and bottom.
- Bigger stand-alone versions (posters, bays, notices, plates, maps): `public/assets/art/index.json` → `{{name:{{size,albedo,normal,orm}}}}`.

## Rebuild
```
tools/art2d/bg.sh <bullets|blood|grime|signs|graffiti|prints> '<job regex>'   # → work/art2d/out
tools/art2d/bg.sh pack_atlas ; tools/art2d/bg.sh pack_art                      # only changed layers are encoded
work/venv/bin/python tools/art2d/place.py                                      # → work/art2d/placements.json (then tools/level/assemble.py, or --apply = swap our decals inside level.json)
work/venv/bin/python tools/art2d/docs.py                                       # this file + credits
```
`place.py` prints an overdraw estimate, names missing from the atlas and placements dropped because they would hang over an opening.
"""
for c in('Bullet impacts','Blood','Grime, water, floor','Signage','Printed matter','Graffiti'):
    o+=f'\n## {c}\n| name | variants | size m (first) | notes |\n|---|---|---|---|\n'+''.join(f'| `{b}` | {k} | {s[0]:.2f}×{s[1]:.2f} | {d} |\n' for b,k,s,d in rows if cat(b)==c)
open(R+'/docs/DECALS.md','w').write(o)
C=[dict(title=f'{a} (ambientCG)',author='Lennart Demes / ambientCG',licence='CC0-1.0',source=f'https://ambientcg.com/a/{a}',usedFor=u) for a,u in [('Leaking001','decal leak_moss_0'),('Leaking003','decal leak_moss_1'),('Leaking005','decal leak_grime'),('Leaking006','decal rust_run'),('Leaking007','decal base_moss_0'),('Leaking008','decal base_moss_1'),('Leaking009','decal base_moss_2'),('Leaking010A','decal leak_hole_0'),('Leaking011B','decal leak_hole_1'),('ChewingGum001','decal gum_0'),('ChewingGum002','decal gum_1'),('LeafSet005','decals leaves'),('LeafSet010','decals leaves'),('LeafSet024','decals leaves')]]
src=''.join(open(f'{R}/tools/art2d/{p}.py').read() for p in('signs','prints','graffiti')); fl=sorted(os.listdir(R+'/work/art2d/fonts')); used=set()
for q in set(re.findall(r"'([a-z][a-z0-9\[\-]{4,40})'",src)):
    m=[x for x in fl if x.lower().startswith(q)]
    if m: used.add(re.split(r'[-\[.]',min(m,key=len))[0])
AP={'PermanentMarker','RockSalt','CoveredByYourGrace','SpecialElite','Ultra'}
META=json.load(open(R+'/work/art2d/fonts/meta.json')) if os.path.exists(R+'/work/art2d/fonts/meta.json') else {}
for f in sorted(used): C.append(dict(title=f'{f} (font)',author=META.get(f,{}).get('designer','see google/fonts METADATA'),licence=META.get(f,{}).get('licence','Apache-2.0' if f in AP else 'OFL-1.1'),source='https://github.com/google/fonts',usedFor='lettering rasterised into signs, posters and graffiti (font files are not shipped)'))
json.dump(C,open(R+'/credits/art2d.json','w'),indent=1,ensure_ascii=False); print(len(rows),'families',len(C),'credits',sorted(used-set(META)) if META else 'no font meta')
