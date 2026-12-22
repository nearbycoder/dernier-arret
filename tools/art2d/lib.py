"""art2d shared library: noise, SDF raster, decal container, preview renderer. Albedo is LINEAR float; heights in metres."""
import sys,os,json,glob
R=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(R+'/work/art2d/pylib'); sys.path.append(R+'/tools')
os.environ.setdefault('NUMBA_CACHE_DIR',R+'/work/art2d/cache/numba')
import numpy as np, cv2, numba as nb
from scipy import ndimage as ndi
cv2.setNumThreads(1)
OUT=R+'/work/art2d/out'; DL=R+'/work/art2d/dl'; os.makedirs(OUT,exist_ok=True)
f32=np.float32
def s2l(x): x=np.asarray(x,f32); return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4).astype(f32)
def l2s(x): x=np.clip(x,0,1); return np.where(x<=.0031308,x*12.92,1.055*x**(1/2.4)-.055).astype(f32)
def hexl(h): h=h.lstrip('#'); return s2l(np.array([int(h[i:i+2],16) for i in(0,2,4)],f32)/255)
def sm(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def mix(a,b,t):
    if getattr(t,'ndim',0)==2 and (getattr(a,'ndim',0)in(1,3) or getattr(b,'ndim',0)in(1,3)): t=t[...,None]
    return a*(1-t)+b*t
def blur(x,s): return cv2.GaussianBlur(np.asarray(x,f32),(0,0),max(s,.01),borderType=cv2.BORDER_REPLICATE)
def grid(h,w,ppm=1.0): # centred metric coords, y DOWN
    y,x=np.mgrid[0:h,0:w].astype(f32); return (x-w/2+.5)/ppm,(y-h/2+.5)/ppm
def fbm(r,h,w,cell,octs=5,gain=.5,aspect=(1,1),ridged=False):
    """value-noise fbm ~N(0,1)-ish normalised to mean 0, std 1. cell = px of largest feature; aspect stretches (x,y)."""
    o=np.zeros((h,w),f32); a=1.
    for i in range(octs):
        cx=max(1.,cell*aspect[0]/2**i); cy=max(1.,cell*aspect[1]/2**i)
        gw,gh=int(w/cx)+4,int(h/cy)+4; g=r.standard_normal((gh,gw)).astype(f32)
        ox,oy=r.random(2)
        M=np.array([[1/cx,0,1+ox],[0,1/cy,1+oy]],f32)
        n=cv2.warpAffine(g,M,(w,h),flags=cv2.INTER_CUBIC|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT)
        if ridged: n=1-np.abs(n)*1.3
        o+=a*n; a*=gain
        if min(cx,cy)<=1: break
    return (o-o.mean())/(o.std()+1e-6)
def ang_noise(r,th,k=6,octs=4,gain=.6):
    """smooth periodic noise of angle"""
    o=np.zeros_like(th); a=1.;s=0
    for i in range(octs):
        n=k*2**i; v=r.standard_normal(n).astype(f32); t=(th/(2*np.pi)%1)*n; j=np.floor(t).astype(int); f=(t-j); f=f*f*(3-2*f)
        o+=a*(v[j%n]*(1-f)+v[(j+1)%n]*f); s+=a*a; a*=gain
    return o/np.sqrt(s)
def voronoi(r,h,w,pts):
    """returns nearest index, d1, d2 (px)"""
    from scipy.spatial import cKDTree
    y,x=np.mgrid[0:h,0:w]; d,i=cKDTree(pts).query(np.c_[x.ravel(),y.ravel()],k=2,workers=1)
    return i[:,0].reshape(h,w),d[:,0].reshape(h,w).astype(f32),d[:,1].reshape(h,w).astype(f32)
def lines(h,w,segs,ss=1):
    """segs: list of (pts Nx2 px, width0, width1). AA coverage mask."""
    m=np.zeros((h,w),np.uint8)
    for p,w0,w1 in segs:
        p=np.asarray(p,np.float64); n=len(p)-1
        for i in range(n):
            ww=w0+(w1-w0)*i/max(1,n-1); t=np.zeros_like(m) if ww<1 else m
            if ww<1:
                q=(p[i:i+2]*16).round().astype(np.int32); lo=np.maximum(q.min(0)//16-3,0); hi=np.minimum(q.max(0)//16+4,[w,h])
                if (hi<=lo).any(): continue
                sub=np.zeros((hi[1]-lo[1],hi[0]-lo[0]),np.uint8); cv2.line(sub,tuple(int(v) for v in q[0]-lo*16),tuple(int(v) for v in q[1]-lo*16),int(255*max(ww,0)),1,cv2.LINE_AA,4)
                s=m[lo[1]:hi[1],lo[0]:hi[0]]; np.maximum(s,sub,out=s)
            else: cv2.line(m,tuple(int(v) for v in (p[i]*16).round()),tuple(int(v) for v in (p[i+1]*16).round()),255,max(1,int(round(ww))),cv2.LINE_AA,4)
    return m.astype(f32)/255
def normal_from_h(h,ppm,k=1.):
    h=np.asarray(h,f32)
    gx=cv2.Sobel(h,cv2.CV_32F,1,0,ksize=3,scale=1/8,borderType=cv2.BORDER_REPLICATE)*ppm*k; gy=cv2.Sobel(h,cv2.CV_32F,0,1,ksize=3,scale=1/8,borderType=cv2.BORDER_REPLICATE)*ppm*k
    n=np.dstack([-gx,gy,np.ones_like(gx)]); return n/np.linalg.norm(n,axis=2,keepdims=True)
def ao_from_h(h,ppm,rad=.006,k=1.):
    o=np.ones_like(h)
    for s in(.35,1.,2.): o*=1-np.clip((blur(h,rad*s*ppm)-h)/(rad*s)*k*.8,0,.6)
    return o
def crop_sq(size,a,arrs,frac=.996,sq=True,mult=8,pad=.04):
    """crop to bbox holding `frac` of alpha energy (per axis marginals); keeps ppm. returns new size, cropped arrays"""
    H,W=a.shape; ppm=W/size[0]; o=[]
    for m in(a.sum(0),a.sum(1)): c=np.cumsum(m)/m.sum(); o.append((np.searchsorted(c,(1-frac)/2),np.searchsorted(c,1-(1-frac)/2)))
    (x0,x1),(y0,y1)=o; px=int(pad*max(x1-x0,y1-y0)); x0-=px;x1+=px;y0-=px;y1+=px
    if sq: L=max(x1-x0,y1-y0); cx,cy=(x0+x1)//2,(y0+y1)//2; x0,x1,y0,y1=cx-L//2,cx+L//2,cy-L//2,cy+L//2
    x0,y0=max(0,x0),max(0,y0); x1,y1=min(W,x1),min(H,y1); w=(x1-x0)//mult*mult; h=(y1-y0)//mult*mult
    return (w/ppm,h/ppm),[q[y0:y0+h,x0:x0+w].copy() for q in arrs]
def pullpush(rgb,a):
    """extend colour into transparent texels so mips/bilinear don't fringe"""
    ls=[(rgb*a[...,None],a)]
    while min(ls[-1][1].shape)>2:
        c,b=ls[-1]; s=(max(1,b.shape[1]//2),max(1,b.shape[0]//2)); ls.append((cv2.resize(c,s,interpolation=cv2.INTER_AREA),cv2.resize(b,s,interpolation=cv2.INTER_AREA)))
    c,b=ls[-1]; cur=c/np.maximum(b,1e-4)[...,None]
    for c,b in reversed(ls[:-1]):
        up=cv2.resize(cur,b.shape[::-1],interpolation=cv2.INTER_LINEAR); t=np.clip(b*4,0,1)[...,None]; cur=(c/np.maximum(b,1e-4)[...,None])*t+up*(1-t)
    return cur
def _ds(x,s): return x if s==1 else cv2.resize(x,(x.shape[1]//s,x.shape[0]//s),interpolation=cv2.INTER_AREA)
def bc(x,h,w,c=None):
    x=np.asarray(x,f32)
    if c: return np.ascontiguousarray(np.broadcast_to(x if x.ndim!=2 else x[...,None],(h,w,c)))
    return np.ascontiguousarray(np.broadcast_to(x,(h,w)))
def save(name,size,rgb,a,h=None,n=None,ao=1.,rough=.8,metal=0.,na=None,ss=1,edge=2,ns=None,outdir=OUT,emissive=None,pack=True):
    H,W=a.shape; ppm=W/size[0]
    rgb=bc(rgb,H,W,3); a=np.clip(bc(a,H,W),0,1)
    if n is None: n=normal_from_h(np.asarray(h,f32),ppm) if h is not None else bc(np.array([0,0,1.]),H,W,3)
    ao=bc(ao,H,W); rough=bc(rough,H,W); metal=bc(metal,H,W); na=a if na is None else np.clip(bc(na,H,W),0,1)
    if ss>1:
        pa=_ds(rgb*a[...,None],ss); a2=_ds(a,ss); w=na+1e-4
        o=[_ds(v*w,ss)/_ds(w,ss) for v in(ao,rough,metal)]; n=_ds(n*w[...,None],ss); rgb=pa/np.maximum(a2,1e-4)[...,None]; a=a2; na=_ds(na,ss); ao,rough,metal=o
        n/=np.maximum(1e-4,np.linalg.norm(n,axis=2,keepdims=True))
    H,W=a.shape
    if H%4 or W%4: # atlas needs multiples of 4
        q=(W//4*4,H//4*4); rgb,a,n,ao,rough,metal,na=[cv2.resize(np.ascontiguousarray(v),q,interpolation=cv2.INTER_LINEAR) for v in(rgb,a,n,ao,rough,metal,na)]; H,W=a.shape
    if edge: # guarantee a transparent AA border
        m=np.ones((H,W),f32)
        for i in range(edge): v=i/edge; m[i,:]=np.minimum(m[i,:],v); m[-1-i,:]=np.minimum(m[-1-i,:],v); m[:,i]=np.minimum(m[:,i],v); m[:,-1-i]=np.minimum(m[:,-1-i],v)
        a=a*m; na=na*m
    rgb=pullpush(rgb,np.maximum(a,1e-3*(a>0)))
    o=np.dstack([ao,rough,metal]); o=pullpush(o,np.maximum(na,1e-3*(na>0)))
    u=lambda x:(np.clip(x,0,1)*255+.5).astype(np.uint8)
    os.makedirs(outdir,exist_ok=True); p=f'{outdir}/{name}'
    cv2.imwrite(p+'.a.png',u(np.dstack([l2s(rgb)[...,::-1],a])),[16,1]); cv2.imwrite(p+'.n.png',u(n[...,::-1]*.5+.5),[16,1]); cv2.imwrite(p+'.o.png',u(np.dstack([o[...,::-1],na])),[16,1])
    m={'size':[round(float(size[0]),4),round(float(size[1]),4)],'px':[W,H],'pack':pack}
    if ns: m['normalStrength']=ns
    if emissive: m['emissive']=emissive
    json.dump(m,open(p+'.json','w'))
def load(name,d=OUT):
    p=f'{d}/{name}'; A=cv2.imread(p+'.a.png',-1).astype(f32)/255; N=cv2.imread(p+'.n.png').astype(f32)/255; O=cv2.imread(p+'.o.png',-1).astype(f32)/255
    return dict(rgb=s2l(A[...,2::-1]),a=A[...,3],n=N[...,::-1]*2-1,o=O[...,2::-1],na=O[...,3],**json.load(open(p+'.json')))
def tex(d,k,size=None,crop=None):
    f=[x for x in glob.glob(f'{DL}/{d}/*') if k.lower() in os.path.basename(x).lower() and not x.endswith(d+'.png')][0]
    im=cv2.imread(f,cv2.IMREAD_UNCHANGED)
    if im.dtype==np.uint16: im=(im/257).astype(np.uint8)
    if im.ndim==3: im=im[...,2::-1]
    im=im.astype(f32)/255
    if crop: y0,x0,h,w=crop; im=im[y0:y0+h,x0:x0+w]
    if size: im=cv2.resize(im,size,interpolation=cv2.INTER_AREA)
    return im
def tile_tex(d,k,h,w,ppm,span,r=None):
    """photo texture resampled at ppm where the full image spans `span` metres, wrapped with random offset"""
    im=tex(d,k); s=im.shape[1]/(span*ppm); ox,oy=(r.random(2)*im.shape[1] if r is not None else (0,0))
    if s>1: im=cv2.resize(im,None,fx=1/s,fy=1/s,interpolation=cv2.INTER_AREA); ox/=s; oy/=s; s=1
    M=np.array([[s,0,ox],[0,s,oy]],f32); return cv2.warpAffine(im,M,(w,h),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_WRAP)
# ───────── preview renderer (numpy GGX) ─────────
def wall(kind,wm,hm,ppm,seed=1):
    """background dict rgb,n,rough,ao of physical size"""
    r=np.random.default_rng(seed); w,h=int(wm*ppm),int(hm*ppm)
    if kind=='tile':
        y,x=np.mgrid[0:h,0:w].astype(f32); x/=ppm; y/=ppm; tw,th=.15,.075; row=np.floor(y/th); xo=x+(row%2)*tw/2; col=np.floor(xo/tw)
        fx=np.minimum(xo%tw,tw-xo%tw); fy=np.minimum(y%th,th-y%th); d=np.minimum(fx,fy)-.0012
        hh=np.clip(d,0,.011)*.36; hh=blur(hh,.0008*ppm)
        idx=((row*131+col*71)%997).astype(int); rnd=r.random((997,3)).astype(f32); t=rnd[idx]
        hh=hh+(x%tw)*(t[...,0]-.5)*.012+(y%th)*(t[...,1]-.5)*.012
        g=sm(0,.0009,d); st=fbm(r,h,w,ppm*.25,6)
        c=mix(hexl('d9d2bd')*(.82+.3*t[...,2:3]),hexl('a89a72'),np.clip(.25+.2*st,0,.8)); c=mix(hexl('4a443a'),c,g); rough=mix(.85,.13+.06*np.clip(st,0,2),g)
        n=normal_from_h(hh+fbm(r,h,w,ppm*.03,3)*.00006,ppm); ao=mix(.55,1.,g)
    else:
        T={'concrete':('concrete_floor_worn_001',2.),'plaster':('damaged_plaster',2.),'wallc':('concrete_wall_007',2.),'metal':('blue_metal_plate',2.),'wood':('plywood',1.5)}[kind]
        c=s2l(tile_tex(T[0],'Diffuse',h,w,ppm,T[1])); n=tile_tex(T[0],'nor_gl',h,w,ppm,T[1])*2-1; arm=tile_tex(T[0],'arm',h,w,ppm,T[1]); ao,rough=arm[...,0],arm[...,1]
    return dict(rgb=c.astype(f32).copy(),n=n.copy(),rough=np.array(rough,f32).copy(),metal=np.zeros((h,w),f32),ao=np.array(ao,f32).copy(),ppm=ppm)
def stamp(bg,name,x,y,size=None,rot=0,opacity=1.,d=OUT):
    """place decal centre at metres (x from left,y from top)"""
    D=load(name,d) if isinstance(name,str) else name; ppm=bg['ppm']; w,h=size or D['size']; H,W=D['a'].shape
    kx,ky=w*ppm/W,h*ppm/H; k=min(1,max(kx,ky)*1.)
    if k<.7:
        s=(max(4,int(W*kx)),max(4,int(H*ky))); D={**D,**{q:cv2.resize(D[q],s,interpolation=cv2.INTER_AREA) for q in('rgb','a','n','o','na')}}; H,W=D['a'].shape; kx,ky=w*ppm/W,h*ppm/H
    c,s=np.cos(rot),np.sin(rot); M=np.array([[c*kx,s*ky,0],[-s*kx,c*ky,0]],np.float64); M[:,2]=np.array([x*ppm,y*ppm])-M[:,:2]@np.array([W/2,H/2])
    sz=bg['rough'].shape[::-1]; wp=lambda q:cv2.warpAffine(q,M,sz,flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
    a=wp(D['a'])*opacity; na=wp(D['na'])*opacity; o=wp(D['o']*D['na'][...,None])/np.maximum(wp(D['na']),1e-3)[...,None]; n=wp(D['n']); n=np.dstack([c*n[...,0]-s*n[...,1],s*n[...,0]+c*n[...,1],n[...,2]])
    rgb=wp(D['rgb']); bg['rgb'][:]=mix(bg['rgb'],rgb,a); m=mix(bg['n'],n,na); bg['n'][:]=m/np.maximum(1e-3,np.linalg.norm(m,axis=2,keepdims=True)); bg['rough'][:]=mix(bg['rough'],o[...,1],na); bg['metal'][:]=mix(bg['metal'],o[...,2],na); bg['ao'][:]=mix(bg['ao'],o[...,0],na)
def shade(bg,lights,cam=None,amb=.06,env=.25,exposure=1.):
    """lights: [(x,y,z,intensity,(r,g,b))] metres, wall plane z=0, camera at cam. env: procedural strip-light environment for speculars"""
    h,w=bg['rough'].shape; ppm=bg['ppm']; y,x=np.mgrid[0:h,0:w].astype(f32)/ppm; P=np.dstack([x,-y,np.zeros_like(x)]); cam=np.array(cam or (w/ppm/2,-h/ppm/2,1.6),f32)
    V=cam-P; V/=np.linalg.norm(V,axis=2,keepdims=True); N=bg['n']; al=np.clip(bg['rough'],.03,1)**2; met=bg['metal'][...,None]; F0=.04*(1-met)+bg['rgb']*met; dif=bg['rgb']*(1-met); nv=np.clip((N*V).sum(2),.02,1)
    out=dif*amb*bg['ao'][...,None]
    for lx,ly,lz,I,c in lights:
        L=np.array([lx,-ly,lz],f32)-P; d2=(L**2).sum(2); L/=np.sqrt(d2)[...,None]; nl=np.clip((N*L).sum(2),0,1); H_=L+V; H_/=np.linalg.norm(H_,axis=2,keepdims=True); nh=np.clip((N*H_).sum(2),0,1); vh=np.clip((V*H_).sum(2),0,1)
        a2=np.maximum(al,.004)**2; Dg=a2/(np.pi*(nh*nh*(a2-1)+1)**2+1e-7); k=(bg['rough']+1)**2/8; G=1/(4*(nl*(1-k)+k)*(nv*(1-k)+k)); F=F0+(1-F0)*((1-vh)**5)[...,None]
        out+=((dif/np.pi+F*(np.minimum(Dg,400)*G)[...,None])*(nl*I/d2)[...,None])*np.array(c,f32)*bg['ao'][...,None]
    if env: # fake environment: dark ceiling with bright strips, roughness-blurred
        Rf=2*(N*V).sum(2,keepdims=True)*N-V; f=F0+(1-F0)*((1-nv)**5)[...,None]*(1-bg['rough'][...,None])
        s=.02+.05*bg['rough']; e=np.exp(-((Rf[...,1]-.35)**2)/(2*(s+.02)**2))*(.06/(s+.02))+np.exp(-((Rf[...,0]+.3)**2)/(2*(s+.03)**2))*(.03/(s+.03))+.04
        out+=f*e[...,None]*env*4*bg['ao'][...,None]
    out*=exposure; t=out*(out*2.51+.03)/(out*(out*2.43+.59)+.14); return (l2s(t)[...,::-1]*255).astype(np.uint8)
RAKE=lambda w,h:[(-.35,h*.2,.45,2.6*max(w,h),(1,.93,.82)),(w*.6,h*1.3,1.6,1.5*max(w,h),(.55,.7,1.))]
# ───────── job registry ─────────
JOBS={}
def job(*names,tags=()):
    def d(f): JOBS[f.__name__]=(f,names,tags); return f
    return d
def _run(a):
    m,k=a; import importlib,time,traceback; t=time.time()
    try: getattr(importlib.import_module(m),k)(); return k,round(time.time()-t,1)
    except Exception: return k,traceback.format_exc()
def main(mod):
    import multiprocessing as mp,re,time
    pat=re.compile(sys.argv[1] if len(sys.argv)>1 else '.'); M=sys.modules['__main__']; own=lambda k:JOBS[k][0] is M.__dict__.get(k); js=[(mod,k) for k in JOBS if pat.search(k) and own(k)]; t=time.time()
    with mp.get_context('spawn').Pool(min(2,max(1,len(js))),maxtasksperchild=8) as p:
        for k,s in p.imap_unordered(_run,js,chunksize=1): print(k,s,flush=True)
    print('total',round(time.time()-t,1))
def rgen(s): 
    import zlib; return np.random.default_rng(zlib.crc32(str(s).encode()))
