"""Flipbook layers for GPU particles from Unity Labs' CC0 Houdini sequences.
usage: work/venv/bin/python tools/fx/build_flip.py <seqdir> [name ...]     → public/assets/fx/<name>.bct (2048², BC7 linear, one array layer each)
Texel layouts:  fire: R=G=B=sqrt(T/Tmax) A=same   smoke: R detail luma, GB normal.xy, A density   blast: R log fire, GB normal.xy, A density
"""
import sys,os,glob,numpy as np,cv2
from PIL import Image
sys.path.insert(0,os.path.dirname(__file__)); sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..'))
import exr,pack
from concurrent.futures import ProcessPoolExecutor
S=2048; OUT='public/assets/fx'; SEQ=sys.argv[1]
def frames(d,start,step,n,loop=0):
    f=sorted(glob.glob(f'{SEQ}/{d}/*.exr')); idx=[start+i*step for i in range(n)]; get=lambda i: exr.read(f[min(i,len(f)-1)])[0]
    out=[get(i) for i in idx]
    for k in range(loop):   # crossfade the tail into the frames just before `start` so the loop closes
        w=(k+1)/(loop+1); out[n-loop+k]=out[n-loop+k]*(1-w)+get(start-(loop-k)*step)*w
    return out
def book(d,cols,rows,n=None):   # Unity's pre-assembled flipbook (used where the sequence download is unavailable)
    a=exr.read(glob.glob(f'{SEQ}/../x_{d}/*.exr')[0])[0]; h,w=a.shape[0]//rows,a.shape[1]//cols; return [a[i//cols*h:i//cols*h+h,i%cols*w:i%cols*w+w] for i in range(n or cols*rows)]
def resample(f,n): k=len(f)/n; return [f[int(i*k)]*(1-i*k%1)+f[(int(i*k)+1)%len(f)]*(i*k%1) for i in range(n)]
def crop(fr,thr=.03):   # common tight box over the whole sequence (kept horizontally centred on the source)
    m=np.max([a[...,:3].max(-1)/(a[...,:3].max()+1e-6) for a in fr],0)>thr; ys=np.where(m.any(1))[0]; xs=np.where(m.any(0))[0]; H,W=m.shape
    y0=max(0,ys[0]-4); y1=min(H,ys[-1]+3); c=W/2; r=min(W/2,max(c-xs[0],xs[-1]-c)+4); print('crop aspect h/w',(y1-y0)/(2*r),fr[0].shape,flush=True); return [a[y0:y1,int(c-r):int(c+r)] for a in fr]
def lum(a): return a[...,0]*.35+a[...,1]*.4+a[...,2]*.25
def fit(a,w,h): return cv2.resize(a,(w,h),interpolation=cv2.INTER_AREA if a.shape[0]>h else cv2.INTER_CUBIC)
def edge(w,h,m=.06):   # fade the cell border: sims that touch their box must not show a hard cut
    x=np.clip(np.minimum(np.arange(w)+.5,w-np.arange(w)-.5)/(m*w),0,1); y=np.clip((np.arange(h)+.5)/(m*h),0,1); return (x*x*(3-2*x))[None]*(y*y*(3-2*y))[:,None]
def normals(d):
    n=np.zeros(d.shape+(2,),np.float32)
    for s,k in((1.5,.9),(4,1.6),(11,3.2),(24,5.)):
        b=cv2.GaussianBlur(d,(0,0),s*d.shape[1]/256); n[...,0]-=cv2.Sobel(b,-1,1,0)*k; n[...,1]+=cv2.Sobel(b,-1,0,1)*k
    n*=1.1; return n/np.sqrt(1+(n**2).sum(-1,keepdims=True))
def fire(fr,cols,rows,tmax,thr=.02):
    w,h=S//cols,S//rows; o=np.zeros((S,S,4),np.float32)
    for i,a in enumerate(fr):
        t=np.clip((a[...,0] if a.shape[-1]<3 else a[...,:3].max(-1))/tmax-thr,0,1); t=fit(t,w,h)*edge(w,h); t=np.sqrt(np.clip(t,0,1)); y,x=i//cols*h,i%cols*w; o[y:y+h,x:x+w]=t[...,None]
    return o
def smoke(fr,cols,rows,dens=1.):
    w,h=S//cols,S//rows; o=np.zeros((S,S,4),np.float32); o[...,1:3]=.5; o[...,0]=.5
    for i,a in enumerate(fr):
        al=np.clip(a[...,3],0,1); m=al>.02; l=np.where(m,np.clip(a[...,0],0,1.5),0); W=cv2.GaussianBlur(m.astype(np.float32),(0,0),3)+1e-4; l=np.where(m,l,cv2.GaussianBlur(l,(0,0),3)/W); med=np.median(l[al>.15]) if (al>.15).any() else .3
        al=fit(al,w,h)*edge(w,h); al=np.clip(al*dens,0,1); l=np.clip(fit(l,w,h)/med*.5,0,1); n=normals(al); y,x=i//cols*h,i%cols*w
        o[y:y+h,x:x+w,0]=l; o[y:y+h,x:x+w,1:3]=n*.5+.5; o[y:y+h,x:x+w,3]=al
    return o
def blast(fr,cols,rows,fmax=60.):
    o=smoke(fr,cols,rows); w,h=S//cols,S//rows
    for i,a in enumerate(fr):
        f=np.clip(a[...,:3].max(-1)*np.where(a[...,0]>a[...,2]*1.15,1,0)-.02,0,None); f=fit(np.log1p(f*8)/np.log1p(fmax*8),w,h)*edge(w,h); y,x=i//cols*h,i%cols*w; o[y:y+h,x:x+w,0]=np.clip(f,0,1)
    return o
def save(name,o):
    im=Image.fromarray((np.clip(o,0,1)*255+.5).astype(np.uint8),'RGBA'); d=pack.encode_mips(im,'linear',S)
    open(f'{OUT}/{name}.bct','wb').write(d); im.convert('RGBA').resize((1024,1024)).save(f'work/fx/{name}.png'); print(name,len(d),flush=True)
J={
 'flame_a':lambda:save('flame_a',fire(crop(resample(book('Flame02-temperature',16,5),64)),8,8,2.4)),
 'flame_b':lambda:save('flame_b',fire(crop(LOOP('SmallFlame01-mini-temperature')),8,8,1.7)),
 'flame_c':lambda:save('flame_c',fire(crop(LOOP('SmallFlame01-temperature')),8,8,1.1)),
 'fireball':lambda:save('fireball',fire(crop(frames('FireBall01',60,2,64,12)),8,8,22.)),
 'smoke_a':lambda:save('smoke_a',smoke(book('WispySmoke01',8,8),8,8,1.05)),
 'smoke_b':lambda:save('smoke_b',smoke(book('WispySmoke03',8,8),8,8,1.05)),
 'smoke_col':lambda:save('smoke_col',smoke(LOOP('DiscSmoke01'),8,8,1.1)),
 'wisp':lambda:save('wisp',smoke(LOOP('CandleSmoke01'),8,8,1.6)),
 'blast':lambda:save('blast',blast(book('Explosion02HD',5,5),5,5)),
 'blast_b':lambda:save('blast_b',blast(frames('Explosion00',0,4,25),5,5,12.)),
}
def LOOP(d): return frames(d,120,2,64,14)
def run(k): J[k]()
if __name__=='__main__':
    with ProcessPoolExecutor(4) as ex: list(ex.map(run,sys.argv[2:] or list(J)))
