#!/usr/bin/env python3
"""split.py — run after shrink.py. Splits every texture by who needs it, mirroring the size limits in src/engine/scene.ts (materials):
  name.bct      header + mips up to min(what High uses, 1024 px)
  name.top.bct  the larger mips, down to what Ultra (or High, for 2048 px colour) can show; anything larger is dropped
The number of mips in the second file is in bits 8–15 of the format field. Lossless for every preset, safe to repeat.
usage: python -I tools/publish/split.py ASSETS"""
import sys,os,json,glob,gzip,zlib,struct,math,itertools
from concurrent.futures import ThreadPoolExecutor
import numpy as np
R=sys.argv[1]; rd=lambda p:(lambda b:gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b)(open(p,'rb').read())
def gz(b): c=zlib.compressobj(9,8,31,9); return c.compress(b)+c.flush()
def quat(q): x,y,z,w=q; return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def need(p):
    b=rd(p); j=json.loads(b[20:20+struct.unpack('<I',b[12:16])[0]]); lo=np.full(3,1e9); hi=-lo; out=[]
    def go(i,M):
        n=j['nodes'][i]; L=np.eye(4)
        if 'matrix' in n: L=np.array(n['matrix'],float).reshape(4,4).T
        else: L[:3,:3]=quat(n.get('rotation',(0,0,0,1)))@np.diag(n.get('scale',(1,1,1))); L[:3,3]=n.get('translation',(0,0,0))
        W=M@L
        if 'mesh' in n:
            for q in j['meshes'][n['mesh']]['primitives']:
                a=j['accessors'][q['attributes']['POSITION']]
                if 'min' not in a: lo[:]=-1e3; hi[:]=1e3; continue
                d={5120:127,5121:255,5122:32767,5123:65535}.get(a['componentType'],1) if a.get('normalized') else 1
                for c in itertools.product(*zip(a['min'],a['max'])): v=np.array(c)/d; v=v if 'skin' in n else (W@np.append(v,1))[:3]; lo[:]=np.minimum(lo,v); hi[:]=np.maximum(hi,v)
        for c in n.get('children',[]): go(c,W)
    kid={c for n in j.get('nodes',[]) for c in n.get('children',[])}; [go(i,np.eye(4)) for i in range(len(j.get('nodes',[]))) if i not in kid]
    size=max(hi-lo); prop='/props/' in p; half=1 if prop or '/zombies/' in p or '/train/' in p else 0; name=lambda t:os.path.basename(j['images'][j['textures'][t['index']]['source']]['uri'])
    for m in j.get('materials',[]):
        pb=m.get('pbrMetallicRoughness',{}); T=[(pb.get('baseColorTexture'),'b'),(m.get('normalTexture'),'n'),(pb.get('metallicRoughnessTexture'),'r'),(m.get('occlusionTexture'),'r'),(m.get('emissiveTexture'),'b')]
        for t,k in T:
            if not t: continue
            v=[]
            for M,N in ((2048,1024),(8192,8192)): # High, Ultra
                cap=min(M>>1,max(256,2**math.ceil(math.log2(max(size,.01)*1400)-.25))) if prop else M
                v.append(int(cap if k=='b' else max(256,min(cap>>half,N)) if k=='n' else max(256,min(cap>>1+half,N>>1))))
            out.append((name(t),*v))
    return out
with ThreadPoolExecutor(8) as ex: L=[x for r in ex.map(need,glob.glob(R+'/**/*.glb',recursive=True)) for x in r]
H={};U={}
for n,h,u in L: H[n]=max(H.get(n,0),h); U[n]=max(U.get(n,0),u)
def one(n):
    p=f'{R}/tex/{n}'; q=p[:-4]+'.top.bct'; was=os.path.getsize(p)+(os.path.getsize(q) if os.path.exists(q) else 0); b=rd(p); f,w,h,m=struct.unpack('<4I',b[4:20]); body=b[20:]
    if f>>8: body=rd(q)+body
    f&=255; s=[]; W,Z=w,h
    for _ in range(m): s.append(((W+3)//4)*((Z+3)//4)*(8 if f==3 else 16)); W=max(1,W>>1); Z=max(1,Z>>1)
    e=max(w,h); drop=0
    while e>>drop>U[n] and drop<m-1: drop+=1
    body=body[sum(s[:drop]):]; s=s[drop:]; w=max(1,w>>drop); h=max(1,h>>drop); m-=drop; k=0
    while max(w,h)>>k>min(H[n],1024) and k<m-1: k+=1
    c=sum(s[:k]); assert len(body)==sum(s),n
    open(p+'.part','wb').write(gz(b'BCT1'+struct.pack('<4I',f|k<<8,w,h,m)+body[c:]))
    if k: open(q+'.part','wb').write(gz(body[:c])); os.replace(q+'.part',q)
    elif os.path.exists(q): os.remove(q)
    os.replace(p+'.part',p); a=os.path.getsize(p); t=os.path.getsize(q) if k else 0; return was,a,t if H[n]>1024 else 0,0 if H[n]>1024 else t
F=[os.path.basename(p) for p in glob.glob(R+'/tex/*.bct') if not p.endswith('.top.bct')]
with ThreadPoolExecutor(8) as ex: r=np.array(list(ex.map(one,F)))/1e6
print('textures: %.0f MB → every preset %.0f, plus High %.0f, plus Ultra %.0f'%tuple(r.sum(0)))
def lightmap(p): # only mip 0 is ever sampled
    b=rd(p); f,w,h,m=struct.unpack('<4I',b[4:20])
    if m>1 and f==4: open(p+'.part','wb').write(gz(b[:16]+struct.pack('<I',1)+b[20:20+w*h*4])); os.replace(p+'.part',p)
    return os.path.getsize(p)/1e6
with ThreadPoolExecutor(4) as ex: print('lightmaps: %.0f MB'%sum(ex.map(lightmap,glob.glob(R+'/level/lm_*.bct'))))
