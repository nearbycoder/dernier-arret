#!/usr/bin/env python3
"""python3 tools/objaverse_get.py <uid> [<uid>...]  → downloads to work/src/objaverse/<uid>/<uid>.glb and prints licence + attribution. Only use licences: by, cc0, by-sa."""
import sys,json,gzip,os,urllib.request
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P=json.load(gzip.open(R+'/work/objaverse/object-paths.json.gz')); M=json.load(open(R+'/work/obja.json'))
for u in sys.argv[1:]:
    d=f'{R}/work/src/objaverse/{u}'; os.makedirs(d,exist_ok=True); f=f'{d}/{u}.glb'
    if not os.path.exists(f): urllib.request.urlretrieve('https://huggingface.co/datasets/allenai/objaverse/resolve/main/'+P[u],f)
    m=M[u]; print(f, f'{os.path.getsize(f)/1e6:.1f}MB', '| licence', m['l'], '|', m['n'], 'by', m['u'], '|', m['uri'])
