"""credits.py → credits/props.json : every third-party asset behind a prop that is really in public/assets/props"""
import json,glob,os,re
os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
A=json.load(open('work/obja.json')); P=json.load(open('work/ph_models.json')); L={'by':'CC-BY-4.0','cc0':'CC0-1.0','by-sa':'CC-BY-SA-4.0'}; R={}; bad=[]; own=[]
for f in sorted(glob.glob('work/props/meta/*.json')):
    m=json.load(open(f)); n=m['name']; s=m.get('src') or ''
    if not os.path.exists(f'public/assets/props/{n}.glb'): continue
    ss=s if isinstance(s,list) else [s]
    hit=False
    for s in ss:
        if s.startswith('ph:'):
            i=s[3:]; q=P[i]; R.setdefault(s,dict(title=q['name'],author=', '.join(q['authors']),licence='CC0-1.0',source='https://polyhaven.com/a/'+i,u=[]))['u'].append(n); hit=True
        elif s.startswith('ob:'):
            i=s[3:]; i=i if i in A else next(k for k in A if k.startswith(i)); q=A[i]
            if q['l'] not in L: bad.append((n,q['l']))
            R.setdefault(s,dict(title=q['n'],author=q['u'],licence=L.get(q['l'],q['l']),source=q['uri'],u=[]))['u'].append(n); hit=True
    if not hit: own.append((n,m.get('src')))
TX='rusty_metal_02 worn_planks rough_linen concrete_debris granular_concrete green_metal_rust red_brick_plaster_patch_02 terry_cloth plywood white_plaster_rough_01 clay_plaster'.split()
src=open('tools/props/proc.py').read()
out=[dict(title=v['title'],author=v['author'],licence=v['licence'],source=v['source'],usedFor='prop: '+', '.join(v['u'])+' (decimated, re-baked, weathered)') for v in R.values()]
pt=json.load(open('work/ph_tex.json')) if os.path.exists('work/ph_tex.json') else {}
for t in TX:
    if t in src: out.append(dict(title=pt.get(t,{}).get('name',t.replace('_',' ').title()),author=', '.join(pt.get(t,{}).get('authors',{})) or 'Poly Haven',licence='CC0-1.0',source='https://polyhaven.com/a/'+t,usedFor='material of modelled props'))
json.dump(out,open('credits/props.json','w'),indent=1,ensure_ascii=False); print(len(out),'credits; bad licences',bad); print('own-made',[o[0] for o in own])
