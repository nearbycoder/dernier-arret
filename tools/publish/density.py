#!/usr/bin/env python3
"""density.py — texels per metre of every shared texture as placed in the level (lowest useful density over all its uses).
usage: work/venv/bin/python -I tools/publish/density.py assets_dir out.json"""
import json,struct,glob,sys,os,collections
import numpy as np
from concurrent.futures import ThreadPoolExecutor
R=sys.argv[1]; CT={5120:np.int8,5121:np.uint8,5122:np.int16,5123:np.uint16,5125:np.uint32,5126:np.float32}; N={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
def glb(p):
    b=open(p,'rb').read()
    if b[:2]==b'\x1f\x8b': import gzip; b=gzip.decompress(b)
    n=struct.unpack('<I',b[12:16])[0]; return json.loads(b[20:20+n]),b[28+n:]
def acc(j,b,i):
    a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; t=CT[a['componentType']]; n=N[a['type']]; o=v.get('byteOffset',0)+a.get('byteOffset',0); s=v.get('byteStride') or n*np.dtype(t).itemsize
    if s==n*np.dtype(t).itemsize: x=np.frombuffer(b,t,a['count']*n,o).reshape(-1,n)
    else: x=np.stack([np.frombuffer(b,t,n,o+k*s) for k in range(a['count'])])
    x=x.astype(np.float64)
    return x/{np.int8:127,np.uint8:255,np.int16:32767,np.uint16:65535}.get(t,1) if a.get('normalized') else x
def quat(q): x,y,z,w=q; return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
L=json.load(open(f'{R}/level/level.json')); scale=collections.defaultdict(float)
def key(u): return os.path.relpath(u.split('?')[0].lstrip('/').removeprefix('assets/'),'.')
def walk(o):
    if isinstance(o,dict):
        u=next((o[k] for k in('url','glb','model','src') if isinstance(o.get(k),str) and o[k].endswith('.glb')),None)
        if u:
            s=o.get('scale',o.get('s',1)); s=max(map(abs,s)) if isinstance(s,list) else s
            if isinstance(o.get('matrix'),list): m=np.array(o['matrix']).reshape(4,4); s=np.linalg.norm(m[:3,:3],axis=1).max()
            u=u if u.startswith('/') else '/assets/level/'+u; scale[key(u)]=max(scale[key(u)],float(s))
        for v in o.values(): walk(v)
    elif isinstance(o,list):
        for v in o: walk(v)
walk(L)
def one(p):
    k=os.path.relpath(p,R); j,b=glb(p); S=scale.get(k,1) or 1; out=[]; W=[None]*len(j.get('nodes',[]))
    def go(i,M):
        n=j['nodes'][i]; m=np.array(n['matrix']).reshape(4,4).T[:3,:3] if 'matrix' in n else quat(n.get('rotation',(0,0,0,1)))@np.diag(n.get('scale',(1,1,1))); M=M@m
        if 'mesh' in n: W[i]=(n['mesh'],np.eye(3) if 'skin' in n else M)
        for c in n.get('children',[]): go(c,M)
    ch={c for n in j.get('nodes',[]) for c in n.get('children',[])}
    for i in range(len(j.get('nodes',[]))):
        if i not in ch: go(i,np.eye(3))
    for w in W:
        if not w: continue
        for pr in j['meshes'][w[0]]['primitives']:
            A=pr['attributes']; mi=pr.get('material')
            if mi is None or 'TEXCOORD_0' not in A: continue
            m=j['materials'][mi]; pb=m.get('pbrMetallicRoughness',{}); refs=[(r,t) for r,t in(('color',pb.get('baseColorTexture')),('mr',pb.get('metallicRoughnessTexture')),('normal',m.get('normalTexture')),('occ',m.get('occlusionTexture')),('emis',m.get('emissiveTexture'))) if t]
            if not refs: continue
            P=acc(j,b,A['POSITION'])@w[1].T*S; T=acc(j,b,A['TEXCOORD_0'])*np.array((pb.get('baseColorTexture') or {}).get('extensions',{}).get('KHR_texture_transform',{}).get('scale',[1,1]))
            I=acc(j,b,pr['indices']).astype(int).reshape(-1,3) if 'indices' in pr else np.arange(len(P)//3*3).reshape(-1,3)
            a=np.linalg.norm(np.cross(P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]]),axis=1); e1=T[I[:,1]]-T[I[:,0]]; e2=T[I[:,2]]-T[I[:,0]]; u=np.abs(e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0])
            ok=(a>1e-9)&(u>1e-12)
            if not ok.any(): continue
            d=np.sqrt(u[ok]/a[ok]); o=np.argsort(d); c=np.cumsum(a[ok][o]); q=d[o][np.searchsorted(c,c[-1]*.2)]
            for r,t in refs: out.append((os.path.basename(j['images'][j['textures'][t['index']]['source']].get('uri','')),r,float(q),k,m.get('name',''),float(c[-1]/2)))
    return out
F=[p for p in glob.glob(f'{R}/**/*.glb',recursive=True)]
with ThreadPoolExecutor(8) as ex: res=[x for r in ex.map(one,F) for x in r]
T={}
for n,r,q,k,mn,ar in res:
    if not n: continue
    t=T.setdefault(n,{'uv':1e9,'roles':[],'by':'','mat':'','dirs':[],'area':0}); t['area']+=ar
    if r not in t['roles']: t['roles'].append(r)
    d=k.split('/')[0]
    if d not in t['dirs']: t['dirs'].append(d)
    if q<t['uv']: t.update(uv=q,by=k,mat=mn)
for n,t in T.items():
    p=f'{R}/tex/{n}'
    if not os.path.exists(p): t['missing']=1; continue
    with open(p,'rb') as f: h=f.read(20)
    if h[:2]==b'\x1f\x8b': import gzip; h=gzip.open(p).read(20)
    f,w,hh,mp=struct.unpack('<4I',h[4:20]); t.update(fmt=f,w=w,h=hh,mips=mp,size=os.path.getsize(p),dens=t['uv']*(w*hh)**.5)
json.dump(T,open(sys.argv[2],'w'),indent=0)
tot=sum(t.get('size',0) for t in T.values()); print(len(T),'textures',round(tot/1e6),'MB; missing',sum('missing' in t for t in T.values()))
for D in (500,600,700,900):
    s=0
    for t in T.values():
        if 'size' not in t: continue
        z=t['size']; d=t['dens']; e=max(t['w'],t['h'])
        while 'weapons' not in t['dirs'] and d/2>=D and e>256: z/=4; d/=2; e//=2
        s+=z
    print('keep ≥',D,'texel/m →',round(s/1e6),'MB')
g=collections.defaultdict(lambda:[0,0,[]])
for t in T.values():
    if 'size' in t: k=(t['dirs'][0],max(t['w'],t['h'])); g[k][0]+=1; g[k][1]+=t['size']; g[k][2].append(t['dens'])
for k,(n,s,d) in sorted(g.items(),key=lambda x:-x[1][1])[:16]: print(k,n,round(s/1e6),'MB density p10/50/90',np.percentile(d,[10,50,90]).round())
