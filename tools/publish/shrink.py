#!/usr/bin/env python3
"""shrink.py — turns full-size runtime assets into the published ones. Reads SRC, writes DST (same names):
  .bct   mips nobody can resolve dropped (density.py), blocks rate-distortion optimised (shrink.cpp), textures over 1024 px split into name.bct (1024 px and down)
         + name.top.bct (largest mip, only fetched by the High/Ultra presets), then gzip.   .glb/.bin gzip.   everything else copied.
The loaders recognise gzip by its magic number, so uncompressed files work too.
build:  git clone https://github.com/richgel999/bc7enc_rdo; clang++ -O3 -std=c++17 -w -Ibc7enc_rdo tools/publish/shrink.cpp bc7enc_rdo/{ert,bc7decomp,rgbcx}.cpp -o shrink
usage:  python -I tools/publish/shrink.py SRC DST density.json path/to/shrink [--jobs N] [--only glob]"""
import sys,os,json,glob,zlib,struct,subprocess,shutil,fnmatch,tempfile
from concurrent.futures import ThreadPoolExecutor,as_completed
SRC,DST,DEN,EXE=sys.argv[1:5]; opt=lambda k,d: sys.argv[sys.argv.index(k)+1] if k in sys.argv else d; J=int(opt('--jobs','8')); ONLY=opt('--only','*'); T=json.load(open(DEN)); KEEP=600
def gz(b): c=zlib.compressobj(9,8,31,9); return c.compress(b)+c.flush()
def put(rel,b): p=f'{DST}/{rel}'; os.makedirs(os.path.dirname(p),exist_ok=True); open(p+'.part','wb').write(b); os.replace(p+'.part',p); return len(b)
def one(rel):
    s=f'{SRC}/{rel}'; n=os.path.getsize(s)
    if rel.endswith(('.glb','.bin')): return rel,n,put(rel,gz(open(s,'rb').read())),''
    if not rel.endswith('.bct'): return rel,n,put(rel,open(s,'rb').read()),''
    with open(s,'rb') as f: h=struct.unpack('<5I',f.read(20))
    fmt,w,hh,mips=h[1:]; skip=0; lam=0; t=T.get(os.path.basename(rel)) if rel.startswith('tex/') else None
    if fmt<=3: lam=.6 if rel.startswith('fx/') else 1. if fmt==0 else 2.
    if t and 'weapons' not in t['dirs']:
        d,e=t['dens'],max(w,hh)
        while d/2>=KEEP and e>256: d/=2; e//=2; skip+=1
        if e>=2048 and not {'color','normal','emis'}&set(t['roles']): skip+=1
    elif t: lam*=.6
    if lam:
        o=tempfile.mktemp(dir=os.environ.get('TMPDIR')); r=subprocess.run(['nice',EXE,s,o,str(lam),str(skip)],capture_output=True,text=True)
        if r.returncode: raise RuntimeError(rel+r.stderr)
        b=open(o,'rb').read(); os.remove(o); note=r.stdout.strip()
    else: b=open(s,'rb').read(); note=''
    fmt,w,hh,mips=struct.unpack('<4I',b[4:20]); out=0; top=rel[:-4]+'.top.bct'
    if rel.startswith('tex/') and fmt<=3 and max(w,hh)>1024 and mips>1:
        k=((w+3)//4)*((hh+3)//4)*(8 if fmt==3 else 16); out+=put(top,gz(b[20:20+k])); b=b[:4]+struct.pack('<I',fmt|0x100)+b[8:20]+b[20+k:]
    return rel,n,out+put(rel,gz(b)),note
F=[os.path.relpath(p,SRC) for p in glob.glob(SRC+'/**/*',recursive=True) if os.path.isfile(p) and not os.path.basename(p).startswith('.')]; F=sorted((f for f in F if fnmatch.fnmatch(f,ONLY) and not f.endswith('.top.bct')),key=lambda f:-os.path.getsize(f'{SRC}/{f}'))
A=B=0; G={}; low=[]
with ThreadPoolExecutor(J) as ex:
    for i,x in enumerate(as_completed([ex.submit(one,f) for f in F]),1):
        rel,n,m,note=x.result(); A+=n; B+=m; g=G.setdefault(rel.split('/')[0],[0,0]); g[0]+=n; g[1]+=m
        if note and float(note.split()[-1])<39: low.append((rel,note))
        if i%50==0: print(i,len(F),round(A/1e6),'→',round(B/1e6),flush=True)
print('total',round(A/1e6),'→',round(B/1e6),'MB',{k:(round(a/1e6),round(b/1e6)) for k,(a,b) in G.items()}); print('lowest quality:',sorted(low,key=lambda x:float(x[1].split()[-1]))[:12],len(low))
