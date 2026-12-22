#!/usr/bin/env python3
"""pack.py — standard GLB (embedded or external PNG/JPG) → runtime GLB + shared BC-compressed .bct textures.
usage: work/venv/bin/python -I tools/pack.py in.glb out.glb [--max 2048] [--tex-dir public/assets/tex] [--roles name=max,...]
       work/venv/bin/python -I tools/pack.py --image in.png out.bct --role color|normal|linear|mask|alpha [--max N]
.bct: 'BCT1' u32 format,u32 w,u32 h,u32 mips, then tightly packed mips.  format: 0 BC7 sRGB, 1 BC7 linear, 2 BC5 (normal XY, reconstruct Z), 3 BC4 (R), 4 RGB9E5, 5 RGBA16F, 6 RGBA8 sRGB, 7 RGBA8 linear
"""
import sys,json,struct,io,hashlib,os,argparse
import numpy as np, etcpak
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
Image.MAX_IMAGE_PIXELS=None
FMT={'color':0,'alpha':0,'linear':1,'normal':2,'mask':3}
def s2l(x): return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
def l2s(x): x=np.clip(x,0,1); return np.where(x<=.0031308,x*12.92,1.055*x**(1/2.4)-.055)
def encode_mips(im,role,mx):
    im=im.convert('RGBA'); w,h=im.size; s=min(1,mx/max(w,h)); w2=max(4,int(round(w*s/4))*4); h2=max(4,int(round(h*s/4))*4)
    if (w2,h2)!=(w,h): im=im.resize((w2,h2),Image.LANCZOS)
    a=np.asarray(im).astype(np.float32)/255
    if role in('color','alpha'): a=np.concatenate([s2l(a[...,:3]),a[...,3:]],-1)
    if role=='normal': n=a[...,:3]*2-1; a=np.concatenate([n/np.maximum(1e-4,np.linalg.norm(n,axis=-1,keepdims=True)),a[...,3:]],-1)
    cov=(a[...,3]>.5).mean() if role=='alpha' else 0
    out=[]; mips=0
    while True:
        H,W=a.shape[:2]; b=a
        if role=='alpha' and mips and cov>0:  # preserve alpha-test coverage
            lo,hi=.2,6.
            for _ in range(12):
                m=(lo+hi)/2
                if (b[...,3]*m>.5).mean()<cov: lo=m
                else: hi=m
            b=b.copy(); b[...,3]=np.clip(b[...,3]*hi,0,1)
        if role in('color','alpha'): b=np.concatenate([l2s(b[...,:3]),b[...,3:]],-1)
        if role=='normal': n=b[...,:3]; b=np.concatenate([n/np.maximum(1e-4,np.linalg.norm(n,axis=-1,keepdims=True))*.5+.5,b[...,3:]],-1)
        q=(np.clip(b,0,1)*255+.5).astype(np.uint8)
        pw,ph=(-W)%4,(-H)%4
        if pw or ph: q=np.pad(q,((0,ph),(0,pw),(0,0)),'edge')
        q=np.ascontiguousarray(q); hh,ww=q.shape[:2]; d=q.tobytes()   # RGBA
        bgra=np.ascontiguousarray(q[...,[2,1,0,3]]).tobytes()
        f=FMT[role]
        if f in(0,1): out.append(etcpak.compress_bc7(d,ww,hh,None) if BC7_RGBA else etcpak.compress_bc7(bgra,ww,hh,None))
        elif f==2: out.append(etcpak.compress_bc5(d if BC7_RGBA else bgra,ww,hh))
        else: out.append(etcpak.compress_bc4(d if BC7_RGBA else bgra,ww,hh))
        mips+=1
        if W==1 and H==1: break
        nW,nH=max(1,W//2),max(1,H//2); a=a[:nH*2 if H>1 else 1,:nW*2 if W>1 else 1]
        if H>1: a=(a[0::2]+a[1::2])/2
        if W>1: a=(a[:,0::2]+a[:,1::2])/2
    return struct.pack('<4s4I',b'BCT1',FMT[role],w2,h2,mips)+b''.join(out)
def _probe():  # detect channel order expected by this etcpak build
    px=np.zeros((4,4,4),np.uint8); px[...,0]=255; px[...,3]=255
    try:
        dec=np.frombuffer(etcpak.decompress_bc7(etcpak.compress_bc7(px.tobytes(),4,4,None),4,4),np.uint8)[:4]
        c5=np.frombuffer(etcpak.decompress_bc5(etcpak.compress_bc5(px.tobytes(),4,4),4,4),np.uint8)[:4]
        return tuple(dec),tuple(c5)
    except Exception as e: return str(e)
BC7_RGBA=True
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('inp'); ap.add_argument('out'); ap.add_argument('--image',action='store_true'); ap.add_argument('--role',default='color'); ap.add_argument('--max',type=int,default=2048); ap.add_argument('--tex-dir',default='public/assets/tex'); A=ap.parse_args()
    if A.image: open(A.out,'wb').write(encode_mips(Image.open(A.inp),A.role,A.max)); print(A.out,os.path.getsize(A.out)); return
    b=open(A.inp,'rb').read(); jl=struct.unpack_from('<I',b,12)[0]; j=json.loads(b[20:20+jl]); binc=b[20+jl+8:]
    roles={}
    def mark(ti,r):
        if ti is not None: s=j['textures'][ti['index']]; s=s.get('source',s.get('extensions',{}).get('EXT_texture_webp',{}).get('source')); j['textures'][ti['index']]={'source':s}; roles.setdefault(s,r)
    for m in j.get('materials',[]):
        p=m.get('pbrMetallicRoughness',{}); mark(p.get('baseColorTexture'),'alpha' if m.get('alphaMode','OPAQUE')!='OPAQUE' else 'color'); mark(m.get('normalTexture'),'normal'); mark(m.get('emissiveTexture'),'color'); mark(p.get('metallicRoughnessTexture'),'linear'); mark(m.get('occlusionTexture'),'linear')
    os.makedirs(A.tex_dir,exist_ok=True); rel=os.path.relpath(A.tex_dir,os.path.dirname(os.path.abspath(A.out)))
    dropbv=set()
    def do(i):
        im=j['images'][i]
        if 'bufferView' in im: bv=j['bufferViews'][im['bufferView']]; o=bv.get('byteOffset',0); raw=binc[o:o+bv['byteLength']]
        else: raw=open(os.path.join(os.path.dirname(A.inp),im['uri']),'rb').read()
        r=roles.get(i); 
        if r is None: return i,None
        k=hashlib.sha1(raw+r.encode()+str(A.max).encode()+b'v1').hexdigest()[:16]+'.bct'; f=os.path.join(A.tex_dir,k)
        if not os.path.exists(f):
            t=f+f'.{os.getpid()}.tmp'; open(t,'wb').write(encode_mips(Image.open(io.BytesIO(raw)),r,A.max)); os.rename(t,f)
        return i,{'uri':f'{rel}/{k}','name':im.get('name','')}
    with ThreadPoolExecutor(4) as ex:
        for i,n in ex.map(do,range(len(j.get('images',[])))):
            if 'bufferView' in j['images'][i]: dropbv.add(j['images'][i]['bufferView'])
            j['images'][i]=n or {'uri':'','name':'unused'}
    nb=bytearray(); mp={}; views=[]
    for i,bv in enumerate(j.get('bufferViews',[])):
        if i in dropbv: continue
        o=bv.get('byteOffset',0); nb+=b'\0'*((-len(nb))%4); mp[i]=len(views); bv=dict(bv,byteOffset=len(nb),buffer=0); nb+=binc[o:o+bv['byteLength']]; views.append(bv)
    j['bufferViews']=views; nb+=b'\0'*((-len(nb))%4); j['buffers']=[{'byteLength':len(nb)}]
    for a in j.get('accessors',[]):
        if 'bufferView' in a: a['bufferView']=mp[a['bufferView']]
    js=json.dumps(j,separators=(',',':')).encode(); js+=b' '*((-len(js))%4)
    os.makedirs(os.path.dirname(os.path.abspath(A.out)),exist_ok=True)
    open(A.out,'wb').write(struct.pack('<4sII',b'glTF',2,28+len(js)+len(nb))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(nb),b'BIN\0')+nb)
    tris=sum((j['accessors'][p['indices']]['count']//3 if 'indices' in p else 0) for m in j.get('meshes',[]) for p in m['primitives'])
    print(A.out,f'{os.path.getsize(A.out)/1e6:.2f}MB',f'{tris} tris',len(j.get('images',[])),'images')
if __name__=='__main__': main()
