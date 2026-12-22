#!/usr/bin/env python3
"""python3 tools/polyhaven_get.py model|texture <id> [res=2k]  → work/src/polyhaven/<id>/ (gltf + textures, or diff/nor_gl/arm png|jpg). CC0."""
import sys,json,os,urllib.request
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); kind,i=sys.argv[1:3]; res=sys.argv[3] if len(sys.argv)>3 else '2k'
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'asset-fetch/1.0'})).read()
j=json.loads(get(f'https://api.polyhaven.com/files/{i}')); d=f'{R}/work/src/polyhaven/{i}'; os.makedirs(d,exist_ok=True)
def save(u,p):
    p=os.path.join(d,p); os.makedirs(os.path.dirname(p),exist_ok=True)
    if not os.path.exists(p): open(p,'wb').write(get(u))
    print(p)
if kind=='model':
    g=j['gltf'].get(res) or j['gltf'][sorted(j['gltf'])[0]]; g=g['gltf']; save(g['url'],os.path.basename(g['url']))
    for k,v in g['include'].items(): save(v['url'],k)
else:
    for k in ('Diffuse','nor_gl','arm','AO','Rough','Metal','Displacement'):
        if k in j and res in j[k]: f=j[k][res].get('jpg') or j[k][res].get('png'); save(f['url'],os.path.basename(f['url']))
