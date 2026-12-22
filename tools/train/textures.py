#!/usr/bin/env python3
"""Paints the train atlases from scanned PBR sources (ambientCG / Poly Haven, CC0) + metric layout knowledge.
work/venv/bin/python tools/train/textures.py [ext int floor seat trim glass tiles]"""
import numpy as np,os,sys,math
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from scipy import ndimage as ND
from functools import lru_cache
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H); os.chdir(os.path.dirname(os.path.dirname(H)))
from layout import R as LR,SIZE
K=float(os.environ.get('TEX_SCALE','1'))  # <1 = quick look-dev preview into work/train/tex_lo
if K<1:
    LR={k:(a,int(x*K),int(y*K),w,h,p*K) for k,(a,x,y,w,h,p) in LR.items()}; SIZE={k:int(v*K) for k,v in SIZE.items()}
Image.MAX_IMAGE_PIXELS=None; T='work/train/tex/' if K==1 else 'work/train/tex_lo/'; os.makedirs(T,exist_ok=True); A=np.array; f32=np.float32
ACG=lambda i,s:f'work/src/ambientcg/{i}/{i}_2K-JPG_{s}.jpg'
PH=lambda i,s:f'work/src/polyhaven/{i}/{i}_{s}_2k.jpg'
rng=np.random.default_rng(5)
@lru_cache(64)
def load(p,w,grey=False):
    im=Image.open(p).convert('L' if grey else 'RGB'); im=im.resize((w,w),Image.LANCZOS); return np.asarray(im).astype(f32)/255
def tile(p,h,w,ppm,metres,grey=False,off=None,rot=0):
    """scan covering `metres` tiled over an h×w px canvas"""
    n=max(8,int(round(metres*ppm))); t=load(p,n,grey);
    if rot: t=np.rot90(t,rot)
    oy,ox=(rng.integers(0,n,2) if off is None else off); iy=(np.arange(h)+oy)%n; ix=(np.arange(w)+ox)%n; return t[iy][:,ix]
def fbm(h,w,s,octv=5,an=1.,seed=None,gain=.55):
    """0..1 noise; s=feature px (x), an=vertical stretch. Coarse octaves are built at 1/4 resolution."""
    r=rng if seed is None else np.random.default_rng(seed); lo,fi=None,None; a=1.; hq,wq=h//4+2,w//4+2
    def lay(H,W,sx,sy):
        gh,gw=int(H/sy)+4,int(W/sx)+4; im=Image.fromarray(r.random((gh,gw)).astype(f32)).resize((max(W+1,int(gw*sx)),max(H+1,int(gh*sy))),Image.BICUBIC); q=np.asarray(im); oy,ox=min(int(sy*r.random()),q.shape[0]-H),min(int(sx*r.random()),q.shape[1]-W); return q[oy:oy+H,ox:ox+W]
    for k in range(octv):
        sx=max(1.,s/2**k); sy=max(1.,s*an/2**k)
        if min(sx,sy)>=12: q=lay(hq,wq,sx/4,sy/4)*a; lo=q if lo is None else lo+q
        else: q=lay(h,w,sx,sy)*a; fi=q if fi is None else fi+q
        a*=gain
    if lo is not None:
        lo=np.asarray(Image.fromarray(np.ascontiguousarray(lo)).resize((wq*4,hq*4),Image.BICUBIC))[:h,:w]; fi=lo if fi is None else fi+lo
    a0,a1=np.percentile(fi[::9,::9],[2,98]); return np.clip((fi-a0)/(a1-a0),0,1).astype(f32)
ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
blur=lambda a,s:ND.gaussian_filter(a,s)
def mix(a,b,t): t=t[...,None] if np.ndim(t)==2 and (np.ndim(a)!=2 or np.ndim(b)==3) else t; return a*(1-t)+b*t
lum=lambda c:c@A([.3,.59,.11],f32)
class Reg:
    """paint surface: c sRGB, r rough, m metal, h height (mm)"""
    def __init__(s,name=None,w=None,h=None,ppm=None):
        if name: _,_,_,w,h,ppm=LR[name]
        s.ppm=ppm; s.W,s.H=int(round(w*ppm)),int(round(h*ppm)); s.x=((np.arange(s.W)+.5)/ppm).astype(f32)[None]; s.y=(h-(np.arange(s.H)+.5)/ppm).astype(f32)[:,None]; s.w,s.h_=w,h
        s.c=np.zeros((s.H,s.W,3),f32); s.r=np.full((s.H,s.W),.6,f32); s.m=np.zeros((s.H,s.W),f32); s.h=np.zeros((s.H,s.W),f32); s.ao=np.ones((s.H,s.W),f32)
    def n(s,m,o=5,an=1.): return fbm(s.H,s.W,m*s.ppm,o,an)
    def scan(s,p,metres,grey=False,rot=0): return tile(p,s.H,s.W,s.ppm,metres,grey,rot=rot)
    def lay(s,t,c=None,r=None,m=None,h=None):
        if c is not None: s.c=mix(s.c,A(c,f32) if np.ndim(c)<3 else c,t)
        if r is not None: s.r=s.r*(1-t)+r*t
        if m is not None: s.m=s.m*(1-t)+m*t
        if h is not None: s.h=s.h+h*t
    def rectd(s,x0,y0,x1,y1,r=0.):
        """signed distance (m) to rounded rect, negative inside"""
        cx,cy,hx,hy=(x0+x1)/2,(y0+y1)/2,(x1-x0)/2-r,(y1-y0)/2-r; dx=np.abs(s.x-cx)-hx; dy=np.abs(s.y-cy)-hy; return np.hypot(np.maximum(dx,0),np.maximum(dy,0))+np.minimum(np.maximum(dx,dy),0)-r
    def drips(s,pts,col,length=(.1,.6),width=(.003,.012),op=.6,rough=None,seed=0):
        """vertical runs from (x,y) metres"""
        r=np.random.default_rng(seed); al=np.zeros((s.H,s.W),f32)
        for x,y in pts:
            L=r.uniform(*length)*r.uniform(.4,1); w=max(1.2,r.uniform(*width)*s.ppm); n=int(L*s.ppm); y0=int((s.h_-y)*s.ppm);
            if n<3: continue
            ys=np.arange(max(0,y0),min(s.H,y0+n));
            if not len(ys): continue
            t=(ys-y0)/n; wob=np.cumsum(r.normal(0,.05,len(ys)))*.6; k=int(w*3)+2; xi=int(x*s.ppm); xs=np.arange(max(0,xi-k),min(s.W,xi+k))
            if not len(xs): continue
            a=np.exp(-((xs[None]-xi-wob[:,None])/(w*(1-.5*t[:,None])))**2)*((1-t)**1.3*ss(0,.03,t))[:,None]*r.uniform(.4,1); al[ys[0]:ys[-1]+1,xs[0]:xs[-1]+1]=np.maximum(al[ys[0]:ys[-1]+1,xs[0]:xs[-1]+1],a)
        al*=.55+.45*s.n(.02,4,6.); s.lay(al*op,col,rough); return al
    def rivets(s,pts,r=.0045,h=.7):
        k=int(r*s.ppm*1.6)+2
        for x,y in pts:
            xi,yi=x*s.ppm,(s.h_-y)*s.ppm; x0,y0=int(xi)-k,int(yi)-k
            if x0<0 or y0<0 or x0+2*k>=s.W or y0+2*k>=s.H: continue
            yy,xx=np.mgrid[y0:y0+2*k,x0:x0+2*k]; d=np.hypot(xx+.5-xi,yy+.5-yi)/(r*s.ppm); b=np.sqrt(np.clip(1-d*d,0,1)); sl=np.s_[y0:y0+2*k,x0:x0+2*k]; s.h[sl]+=h*b; ring=np.exp(-((d-1.05)/.22)**2); s.c[sl]*=(1-.45*ring)[...,None]; s.ao[sl]*=1-.4*ring
    def groove(s,d,w=.003,dep=1.2,dark=.65):
        """d: |distance| field m"""
        g=np.exp(-(d/w)**2); s.h-=dep*g; s.c*=(1-dark*np.exp(-(d/(w*1.3))**2))[...,None]; s.ao*=1-.6*g; s.r=s.r*(1-g)+.9*g
    def normal(s):
        gx=np.gradient(s.h,axis=1)*s.ppm*1e-3; gy=np.gradient(s.h,axis=0)*s.ppm*1e-3; n=np.stack([-gx,gy,np.ones_like(gx)],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True); return n
class Atlas:
    def __init__(s,name): s.n=name; S=SIZE[name]; s.S=S; s.c=np.full((S,S,3),.3,f32); s.o=np.zeros((S,S,3),f32); s.o[...,0]=1; s.o[...,1]=.7; s.N=np.zeros((S,S,3),f32); s.N[...,2]=1; s.a=None
    def put(s,name,g,extra=None,pad=6):
        pad=1 if K<1 else pad; _,x,y,w,h,p=LR[name]; n=g.normal();
        if extra is not None: n=np.stack([n[...,0]+extra[...,0],n[...,1]+extra[...,1],n[...,2]],-1); n/=np.linalg.norm(n,axis=-1,keepdims=True)
        def pd(a): return np.pad(a,((pad,pad),(pad,pad))+((0,0),)*(a.ndim-2),'edge')
        sl=np.s_[y-pad:y+g.H+pad,x-pad:x+g.W+pad]; q=s.c[sl]; sh=q.shape; s.c[sl]=pd(g.c)[:sh[0],:sh[1]]; s.N[sl]=pd(n)[:sh[0],:sh[1]]; s.o[sl]=pd(np.stack([g.ao,g.r,g.m],-1))[:sh[0],:sh[1]]
        if s.a is not None: s.a[sl]=pd(g.a)[:sh[0],:sh[1]]
    def save(s,ormscale=2): save(s.n,s.c,s.N,s.o,s.a,ormscale)
def u8(a): return (np.clip(a,0,1)*255+.5).astype(np.uint8)
def save(n,c,N,o,a=None,ormscale=1):
    if a is not None: Image.fromarray(np.dstack([u8(c),u8(a)])).save(T+n+'_c.png',compress_level=3)
    else: Image.fromarray(u8(c)).save(T+n+'_c.jpg',quality=95,subsampling=0)
    im=Image.fromarray(u8(o));
    if ormscale>1: im=im.resize((im.width//ormscale,im.height//ormscale),Image.BOX)
    im.save(T+n+'_orm.jpg',quality=94,subsampling=0); Image.fromarray(u8(N*.5+.5)).save(T+n+'_n.jpg',quality=96,subsampling=0); print('tex',n,c.shape)
def nscan(p,g,metres,k=1.):
    n=g.scan(p,metres)*2-1; return n*k
def font(n,s):
    return ImageFont.truetype('work/train/fonts/'+n+'.ttf',s)
# ------------------------------------------------ shared weathering
@lru_cache(8)
def chipsoft(i,n): # soft field: >.5 where the scan has flaked
    c=load(ACG(i,'Color'),n); d=(c[...,1]-c[...,0]) if i=='PaintedMetal006' else (c[...,1]-c[...,0]*.62-.12); m=(d<.0).astype(f32); m=ND.gaussian_filter(m,1.,mode='wrap'); s=sum(ND.gaussian_filter(m,q,mode='wrap') for q in(0,n/170,n/60,n/25))/4; return s
def chips(g,pot,metres=1.1,i='PaintedMetal006'):
    """pot 0..1 potential → chip mask. Two rotated scales of scanned flake outlines, thinned by broad patches so nothing repeats"""
    F=[]
    for k,(sc,ro,src) in enumerate(((1.13,0,'PaintedMetal006'),(.71,1,'PaintedMetal009'),(.37,2,'PaintedMetal006'))):
        n=int(metres*sc*g.ppm); t=np.rot90(chipsoft(src,n),ro); oy,ox=rng.integers(0,n,2); F.append(t[(np.arange(g.H)+oy)%n][:,(np.arange(g.W)+ox)%n])
    w=g.n(.55,3)[...,]; w2=g.n(.33,3); f=np.where(w>.5,F[0],F[1]*.92); q=ss(.42,.58,w); f=F[0]*q+F[1]*.92*(1-q); f=np.maximum(f*(.72+.36*w2),F[2]*.80*(1.12-.4*w2)); f=f+.16*(g.n(.014,4)-.5)+.05*(g.n(.004,2)-.5); th=1.10-pot*1.05; return ss(th-.025,th+.025,f)
def paint_weather(g,pot,seed=0,rust=True,primer=(.42,.40,.36)):
    """layered: topcoat → grey primer rim → rusty steel, raised edges in height"""
    pot=pot*(.60+.62*g.n(.6,3)); c1=chips(g,pot); c2=chips(g,pot*.82) if False else ss(.35,1.,blur(c1,2.2)*c1); rc=g.scan(ACG('Rust004','Color'),.9); rc2=g.scan(ACG('Rust006','Color'),1.3); rust=mix(rc*1.35,rc2*.85,g.n(.15)); rust=mix(rust,lum(rust)[...,None]*A([1.12,.98,.84],f32),.42)*(.42+.42*g.n(.05,4))[...,None]
    halo=blur(c1,g.ppm*.006)*(1-c1); g.lay(np.clip(halo*1.1,0,.7),mix(g.c,A([.27,.18,.115],f32),.75),.75)
    g.lay(c1,primer,.85,0.); g.lay(c2,rust,.88,.25); g.h-=.22*c1; g.h+=c2*.35*(lum(rc)-.2)*2; edge=np.clip(blur(c1,1.2)-c1,0,1); g.h+=edge*.12; g.c*=(1-.25*np.clip(c1-blur(c1,2.5),0,1))[...,None]; return c1,c2
def scratches(g,amt,col=None,metres=1.2,dep=.06):
    a=g.scan(ACG('Scratches002','Opacity'),metres,True)*ss(.35,.8,g.n(.3)); a=np.clip(a*amt,0,1); g.lay(a,col if col is not None else np.clip(g.c*1.35+.05,0,1),.5); g.h-=dep*a
def runs(g,tops,op=.6,col=(.175,.105,.066),seed=0,rough=.85):
    """gravity streaks: (x0,x1,ytop,length) lines shed fine vertical runs, dense and short + a few long ones, fading downward"""
    c1=g.n(.011,4,42.); c2=g.n(.035,3,30.); c3=g.n(.16,3,1.); t=np.zeros((g.H,g.W),f32)
    for x0,x1,yt,L in tops:
        d=yt-g.y-.035*c3; q=ss(0,.03+.05*c3,d)*np.exp(-np.maximum(d,0)/(L*(.12+.88*c2**1.6)))*ss(-.004,.012,g.x-x0)*ss(-.004,.012,x1-g.x); t=np.maximum(t,q*ss(.42,.85,c1*.62+c2*.48)*(.25+.75*c3))
    t=blur(t,(2.2*K+.3,.5))*(.45+.55*g.n(.05,3,2.)); g.lay(np.clip(t*op*.9,0,.92),A(col,f32),rough,None); return t
def dirt(g,t,col=(.10,.088,.07),rough=.92): g.lay(np.clip(t,0,.97),col,rough,0.)
def streaks(g,metres=1.6): return g.scan(ACG('SurfaceImperfections003','Opacity'),metres,True)
# stroke tags -----------------------------------------------------------------
GL={'K':[[(0,1),(0,0)],[(.75,1),(.05,.45),(.8,-.05)]],'R':[[(0,0),(0,1),(.6,.95),(.65,.6),(0,.5),(.75,-.05)]],'O':[[(.4,1),(0,.6),(.15,.05),(.6,.05),(.8,.55),(.45,1.02),(.2,.9)]],'Z':[[(0,.95),(.75,1),(.0,0),(.85,.05)]],'E':[[(.75,1),(.05,.9),(.45,.55),(.0,.15),(.75,-.05)]],'V':[[(0,1),(.35,0),(.8,1.1)]],'X':[[(0,1),(.75,0)],[(.75,1.05),(0,-.05)]],'S':[[(.7,.95),(.1,.9),(.15,.6),(.65,.45),(.6,.05),(0,.0)]],'N':[[(0,0),(.05,1),(.6,0),(.7,1.1)]],'A':[[(0,0),(.4,1.05),(.75,0)],[(.1,.35),(.85,.4)]],'7':[[(0,1),(.7,1),(.25,0)],[(.15,.5),(.6,.52)]],'I':[[(.1,1),(.1,0)]],'M':[[(0,0),(.1,1),(.45,.3),(.8,1),(.9,0)]],'0':[[(.4,1),(0,.5),(.4,0),(.75,.5),(.4,1)]]}
def spline(p,n=14):
    p=A(p,float); q=np.r_[p[:1]*2-p[1:2],p,p[-1:]*2-p[-2:-1]]; o=[]
    for i in range(1,len(q)-2):
        for t in np.linspace(0,1,n,endpoint=False): o.append(.5*(2*q[i]+(q[i+1]-q[i-1])*t+(2*q[i-1]-5*q[i]+4*q[i+1]-q[i+2])*t*t+(3*q[i]-q[i-1]-3*q[i+1]+q[i+2])*t**3))
    o.append(q[-2]); return A(o)
def tagmask(g,word,x,y,h,w,slant=.25,soft=.5,seed=0,fill=False):
    r=np.random.default_rng(seed); S=1; im=Image.new('L',(g.W,g.H)); d=ImageDraw.Draw(im); cx=x
    for ch in word:
        for st in GL[ch]:
            p=spline(A(st)+r.normal(0,.045,(len(st),2))); q=np.c_[cx+(p[:,0]*.8+p[:,1]*slant)*h,y+p[:,1]*h]*g.ppm; q[:,1]=g.H-q[:,1]
            for i in range(len(q)-1):
                ww=w*g.ppm*(.82+.25*math.sin(i*.12+cx*9)); d.line([tuple(q[i]),tuple(q[i+1])],fill=255,width=max(1,int(ww))); rr=ww/2; d.ellipse([q[i][0]-rr,q[i][1]-rr,q[i][0]+rr,q[i][1]+rr],fill=255)
        cx+=h*r.uniform(.72,.88)
    if seed%5==0: d.line([((x-.02)*g.ppm,g.H-(y-.12*h)*g.ppm),((cx+.1)*g.ppm,g.H-(y-.02*h)*g.ppm)],fill=255,width=max(1,int(w*g.ppm*.6)))
    m=np.asarray(im).astype(f32)/255; m=blur(m,max(.6,soft*w*g.ppm*.35)); return m
def spray(g,m,col,op=.9,seed=0):
    ov=blur(m,.02*g.ppm)*.25*(g.n(.004,2)>.72); g.lay(np.clip(ss(.25,.7,m)*op+ov,0,1),col,.45,0.,.03)
def text(g,s_,x,y,h,col,fnt='BarlowCondensed-Medium',anchor='lm',op=.9,wear=True):
    im=Image.new('L',(g.W,g.H)); ImageDraw.Draw(im).text((x*g.ppm,g.H-y*g.ppm),s_,font=font(fnt,int(h*g.ppm)),fill=255,anchor=anchor); m=np.asarray(im).astype(f32)/255
    if wear: m=m*ss(.12,.4,g.n(.03,4)*.7+g.n(.006,2)*.4)
    g.lay(m*op,col,.5,0.,.02)
# ------------------------------------------------ EXT
WHITE=A([.735,.725,.665],f32); TEAL=A([.125,.315,.315],f32); CHAR=A([.052,.055,.06],f32)
def ext_side(k):
    g=Reg(f'side{k}'); z=g.y-.2; ds=[2.]; ws=[.64,3.36]; one=np.ones((g.H,g.W),f32)
    fade=g.n(.9,4); tint=1+.10*(g.n(.5,5)-.5)+.05*(g.n(.05,3)-.5); teal=mix(TEAL,A([.27,.42,.40],f32),(.2+.5*fade)*one); g.c=mix(np.broadcast_to(WHITE,g.c.shape),teal,ss(.925,.929,z)*(1-ss(1.93,1.934,z))*one)*tint[...,None]; g.r=.40+.18*g.n(.3)
    g.lay(ss(.900,.902,z)*(1-ss(.915,.917,z))*one,A([.60,.42,.13]),.45); g.lay((1-ss(-.075,-.07,z))*one,A([.12,.12,.12]),.7); h0=nscan(ACG('PaintedMetal009','NormalGL'),g,1.4,.06)
    g.h+=.10*(g.n(.006,2)-.5)+1.7*(g.n(.45,3)-.5)
    for x in(.0,.65,1.30,2.70,3.35,4.): 
        if x in(.65,3.35): g.groove(np.where(z<.95,np.abs(g.x-x),9)*one,.0018,.8,.5)
        else: g.groove(np.abs(g.x-x)*one,.0018,1.)
        g.rivets([(x+e*.02,y) for e in(-1,1) for y in np.arange(.12,1.10 if x in(.65,3.35) else 2.15,.055)],.0042,.6)
    for zz in(.0,.955): g.groove(np.abs(z-zz)*one,.0016,.8,.5)
    g.rivets([(x,y+.2) for x in np.arange(.03,3.98,.062) for y in(.02,-.02,1.90)],.0042,.6)
    ed=np.minimum(np.full((g.H,g.W),9.,f32),np.abs(g.rectd(1.35,.18,2.65,2.15,.05)))
    for w in ws: ed=np.minimum(ed,np.abs(g.rectd(w-.56,WZ_(0),w+.56,WZ_(1),.10)))
    for hx,hy,hw,hh in(((.42,.44,.44,.34),) if k==0 else ((3.35-.33,.43,.5,.30),(.95,.40,.36,.24))):
        q=g.rectd(hx-hw/2,hy-hh/2,hx+hw/2,hy+hh/2,.02); g.groove(np.abs(q),.0018,1.2); g.h+=.8*(q<0)*1.; g.rivets([(hx+a*(hw/2-.025),hy+b*(hh/2-.025)) for a in(-1,1) for b in(-1,1)],.006,1.); ed=np.minimum(ed,np.abs(q)*1.6)
    text(g,'LEVAGE',3.1 if k==0 else .3,.235,.035,A([.10,.10,.11])); r=np.random.default_rng(40+k)
    sm=np.minimum(np.minimum(np.abs(g.x-1.30),np.abs(g.x-2.70)),np.minimum(g.x,4-g.x)); pot=.015+.50*np.exp(-ed/.020)*(.35+.65*g.n(.09,4))+.50*np.exp(-np.abs(z+.03)/.055)+.34*np.exp(-sm/.012)*ss(.3,.8,g.n(.12,4))+.30*np.exp(-np.abs(z-1.95)/.02)+.26*(g.n(.42)>.93); c1,c2=paint_weather(g,np.clip(pot,0,.8)); scratches(g,.55,mix(g.c,A([.6,.6,.57],f32),.5)); lin=np.zeros_like(tint)
    for _ in range(16): y0=r.uniform(.25,1.2); x0=r.uniform(-.3,3.6); L=r.uniform(.2,1.4); yy=y0+(g.x-x0)*r.normal(0,.03)+.004*np.sin(g.x*r.uniform(3,9)); lin=np.maximum(lin,np.exp(-((g.y-yy)/(r.uniform(.0008,.003)))**2)*ss(0,.05,g.x-x0)*(1-ss(L-.2,L,g.x-x0))*r.uniform(.3,.9))
    lin*=ss(.3,.6,g.n(.03,3)); g.lay(lin,A([.40,.37,.33]),.6,.2,-.12); P=[]
    for w in ws: P+=[(w+e*(.50+r.uniform(-.06,.06)),WZ_(0)-.01) for e in(-1,-1,-1,1,1,1)]+[(w+r.uniform(-.5,.5),WZ_(0)-.01) for _ in range(9)]
    runs(g,[(w-.56,w+.56,WZ_(0)+.01,.55) for w in ws]+[(0,4,2.17,.45),(0,4,1.155,.22),(1.30,1.36,2.1,1.2),(2.64,2.70,2.1,1.2)],.62); runs(g,[(w-.60,w+.60,WZ_(0),.85) for w in ws]+[(0,4,2.2,.9)],.62,(.075,.065,.052)); g.drips(P,A([.085,.07,.05]),(.15,.9),(.003,.013),.6,.8,seed=k); g.drips([(r.uniform(0,4),2.19) for _ in range(66)],A([.11,.095,.075]),(.1,1.1),(.002,.012),.55,.85,seed=3+k)
    ys,xs=np.nonzero(c2[::9,::9]>.8); q=r.choice(len(ys),min(len(ys),100),replace=False) if len(ys) else []; g.drips([(xs[i]*9/g.ppm,g.h_-ys[i]*9/g.ppm) for i in q],A([.24,.125,.06]),(.03,.35),(.002,.008),.75,.85,seed=5+k)
    dirt(g,(streaks(g)*.55*(.35+.65*g.n(.8))+ss(.75,.0,z)*.55*(.45+.55*g.n(.12,5))+ss(.42,-.05,z)*.38+ss(1.55,2.0,z)*.42*(.5+.5*g.n(.2))+.45*np.exp(-ed/.012)*g.n(.05))*1.05,A([.115,.098,.075])); g.lay(ss(.45,.8,g.n(.6))*.16,A([.42,.38,.32]),.95); g.ao*=1-.35*np.exp(-ed/.015); return g,h0
def WZ_(i): return (1.36+(.45 if i else -.45))+.2
def ext_door(i,inner=False):
    g=Reg(f'doorin{i}' if inner else f'door{i}'); z=g.y-.01; one=np.ones((g.H,g.W),f32); tint=1+.10*(g.n(.3,5)-.5)
    if inner: g.c=np.broadcast_to(A([.62,.60,.52],f32),g.c.shape)*tint[...,None]; g.r=.42+.15*g.n(.2)
    else: fade=g.n(.5); g.c=mix(np.broadcast_to(WHITE,g.c.shape),mix(TEAL,A([.27,.45,.43],f32),.2+.5*fade),ss(.925,.929,z)*one)*tint[...,None]; g.r=.42+.18*g.n(.2); g.lay(ss(.900,.902,z)*(1-ss(.915,.917,z))*one,A([.60,.42,.13]),.45)
    g.h+=.10*(g.n(.006,2)-.5)+1.0*(g.n(.3,3)-.5); ed=np.abs(g.rectd(.125,.94+.01,.545,1.78+.01,.08)); eb=-g.rectd(0,0,.65,1.98); g.groove(np.abs(g.rectd(.05,.08,.60,.86,.02)),.002,1.3,.5); g.rivets([(x,y) for x in(.022,.628) for y in np.arange(.06,1.94,.075)],.0045,.6)
    if not inner: text(g,'0',.335,.60,.16,A([.08,.09,.1]),'BarlowCondensed-Bold','mm',.0)
    hand=np.exp(-((g.x-.09)/.07)**2-((g.y-1.05)/.28)**2); pot=.015+.46*np.exp(-ed/.018)*(.4+.6*g.n(.07))+.46*np.exp(-eb/.012)*(.4+.6*g.n(.08))+.48*np.exp(-z/.05)+.22*hand*g.n(.03); paint_weather(g,np.clip(pot,0,.8)); scratches(g,.7)
    runs(g,[(.12,.55,.93,.5),(0,.65,1.97,.5)],.5); runs(g,[(.10,.57,.93,.7)],.55,(.075,.065,.052))
    if inner:
        r=np.random.default_rng(i+70); spray(g,tagmask(g,['NEZ','ROK'][i],.10,.34,.17,.007,seed=i+20,soft=.2),A([.05,.05,.09]),.8); spray(g,tagmask(g,['X0','AVE'][i],.30,.62,.10,.005,seed=i+22,soft=.2),A([.35,.05,.05]),.7)
    r=np.random.default_rng(i+90); g.drips([(r.uniform(.1,.56),.93) for _ in range(18)],A([.085,.07,.05]),(.1,.7),(.002,.009),.7,.8,seed=i)
    st=streaks(g,1.1); dirt(g,st*.5*(.4+.6*g.n(.4))+ss(.5,0,z)*.6*(.4+.6*g.n(.08))+.5*np.exp(-ed/.012)*g.n(.04)+.35*np.exp(-eb/.012)+hand*.55*g.n(.05,4),A([.10,.085,.066])); g.ao*=1-.4*np.exp(-ed/.012); return g
def ext_front(end=False):
    g=Reg('end' if end else 'front'); z=g.y-.22; x=np.abs(g.x-1.21); one=np.ones((g.H,g.W),f32); tint=1+.10*(g.n(.4,5)-.5)
    if end: g.c=mix(np.broadcast_to(WHITE,g.c.shape),TEAL*1.1+.04,ss(.925,.929,z)*(1-ss(1.93,1.934,z))*one)*tint[...,None]
    else:
        d=g.rectd(.10,.44+.22,2.32,2.20+.22,.22); g.c=mix(np.broadcast_to(WHITE,g.c.shape),CHAR,(1-ss(-.002,.002,d)))*tint[...,None]; g.lay(np.exp(-((d-.018)/.007)**4),A([.60,.42,.13]),.45)
    g.r=.42+.18*g.n(.3); g.h+=.10*(g.n(.008,2)-.5)+1.4*(g.n(.4,3)-.5); ed=np.abs(g.rectd(1.21-1.03,.99+.22,1.21+1.03,2.08+.22,.17)) if not end else np.minimum(np.abs(g.rectd(1.21-.42,0.2,1.21+.42,2.17,.05)),np.abs(np.hypot((x-.80)*1.9,z-1.36)-.43))
    zs=[.40] if not end else [.955]; [g.groove(np.abs(z-q)*one,.0025,1.2,.5) for q in zs]
    for xx in(.62,) if not end else(.52,1.05): g.groove(np.abs(x-xx)*np.where(z<.42 if not end else z<9,1,9)*one,.0025,1.2,.5)
    g.rivets([(1.21+s*q,y) for s in(-1,1) for q in(1.12,) for y in np.arange(.1,2.2,.07)],.005,.7)
    if not end: text(g,'0417',1.21-.34,.79,.15,A([.72,.71,.66]),'BarlowCondensed-Bold','mm'); rd=np.hypot(g.x-1.21-.20,g.y-.80); g.lay((1-ss(.082,.085,rd))*ss(.1,.3,g.n(.04,4)),A([.62,.43,.12]),.45); text(g,'0',1.41,.803,.16,A([.05,.05,.055]),'BarlowCondensed-Bold','mm')
    eb=np.abs(z+.05); pot=.02+.48*np.exp(-ed/.022)*(.35+.65*g.n(.1))+.48*np.exp(-eb/.07)+.28*np.exp(-np.abs(x-1.12)/.02)*g.n(.1); c1,c2=paint_weather(g,np.clip(pot,0,.8)); scratches(g,.5); runs(g,[(.18,2.24,1.21,.5),(.1,2.3,2.42,.6),(.25,.75,.72,.4),(1.67,2.17,.72,.4)],.6); runs(g,[(.18,2.24,1.21,.8)],.55,(.07,.06,.05))
    r=np.random.default_rng(7+end); g.drips([(r.uniform(.2,2.2),r.choice([1.2,2.4,.66])) for _ in range(90)],A([.09,.075,.055]),(.1,.8),(.003,.012),.6,.8,seed=2)
    dirt(g,streaks(g)*.55*(.4+.6*g.n(.6))+ss(.7,-.1,z)*.62*(.4+.6*g.n(.1))+.45*np.exp(-ed/.015)*g.n(.05),A([.105,.09,.07])); return g
# ------------------------------------------------ INT
CREAM=A([.715,.69,.60],f32)
def int_wall(k):
    g=Reg(f'wall{k}'); ws=[.64,3.36]; one=np.ones((g.H,g.W),f32); z=g.y
    g.c=np.broadcast_to(CREAM,g.c.shape)*(1+.07*(g.n(.6,5)-.5)+.035*(g.n(.008,2)-.5))[...,None]; g.r=.32+.2*g.n(.25); g.h+=.05*(g.n(.004,2)-.5)+.8*(g.n(.5,3)-.5); lower=(1-ss(.86,.862,z))*one; g.lay(lower,A([.30,.385,.37]),.42)
    ed=np.abs(g.rectd(1.35,-.2,2.65,1.95)); 
    for w in ws: ed=np.minimum(ed,np.abs(g.rectd(w-.54,.93,w+.54,1.79,.09)))
    g.groove(np.abs(z-.862)*one,.002,1.,.5)
    for x in(0.,1.21,2.79,4.): g.groove(np.abs(g.x-x)*one,.0016,.9,.6); g.rivets([(x+e*.018,y) for e in(-1,1) for y in np.arange(.2,1.9,.2)],.005,.5)
    g.rivets([(w+a*.62,y) for w in ws for a in(-1,1) for y in(.95,1.36,1.77)],.005,.5); yel=ss(.25,1.,z/1.95*.7+.5*g.n(.5)-.1); g.c*=mix(np.ones_like(g.c),A([.93,.83,.62],f32)*np.ones_like(g.c),yel*.34*(1-lower))
    pot=.01+.44*np.exp(-ed/.014)*(.3+.7*g.n(.07))+.48*np.exp(-z/.045)+.24*(g.n(.4)>.94); paint_weather(g,np.clip(pot,0,.75),primer=(.50,.46,.38)); scratches(g,.75,np.clip(g.c*1.15+.06,0,1)); scratches(g,.5,g.c*.45,.8)
    r=np.random.default_rng(k+30); inks=[A([.05,.05,.10]),A([.04,.04,.045]),A([.36,.05,.05]),A([.05,.14,.30])]; words=['KRO','NEZ','ZAK','VX7','SOA','ROK','IXE','AMO','EVA','NO','0X','RIZ']
    for q in range(7): spray(g,tagmask(g,words[(q*5+k*3)%12],r.choice([r.uniform(.05,1.0),r.uniform(2.7,3.6)]),r.choice([r.uniform(.25,.7),r.uniform(1.82,1.88)]),r.uniform(.045,.13),r.uniform(.003,.007),seed=int(r.integers(999)),soft=.15),inks[int(r.integers(4))],r.uniform(.5,.9))
    g.drips([(w+r.uniform(-.5,.5),.92) for w in ws for _ in range(12)]+[(r.uniform(0,4),1.97) for _ in range(34)],A([.17,.125,.06]),(.08,.8),(.002,.011),.6,.6,seed=k)
    runs(g,[(w-.54,w+.54,.935,.5) for w in ws]+[(0,4,1.97,.35)],.5,(.19,.125,.07)); runs(g,[(w-.54,w+.54,.935,.6) for w in ws],.5,(.085,.07,.05))
    hand=np.exp(-((ed-.06)/.07)**2)*np.exp(-((z-1.15)/.35)**2)*g.n(.06,4); dirt(g,streaks(g,1.3)*.42*(.3+.7*g.n(.7))+.55*ss(.4,0,z)*(.4+.6*g.n(.07))+.5*np.exp(-ed/.010)*g.n(.04)+.40*hand,A([.105,.085,.058]),.85); g.ao*=1-.35*np.exp(-ed/.015); return g
def blood(g,x,y,r,size,op=.92,drip=True):
    al=np.zeros((g.H,g.W),f32); a0=r.uniform(0,6.28)
    for _ in range(int(140*size/.35)):
        d=abs(r.normal(0,size*.6)); a=a0+r.normal(0,.7); px,py=x+d*math.cos(a),y+d*math.sin(a); rr=max(.0012,.012*math.exp(-d/size*1.2)*r.uniform(.2,1.4)); k=int(rr*g.ppm*2.5)+2; xi,yi=px*g.ppm,(g.h_-py)*g.ppm; x0,y0=int(xi)-k,int(yi)-k
        if x0<0 or y0<0 or x0+2*k>g.W or y0+2*k>g.H: continue
        yy,xx=np.mgrid[y0:y0+2*k,x0:x0+2*k]; u=(xx-xi)*math.cos(a)+(yi-yy)*math.sin(a); v=-(xx-xi)*math.sin(a)+(yi-yy)*math.cos(a); m=np.exp(-((u/(rr*g.ppm*1.7))**2+(v/(rr*g.ppm*.8))**2)**2); sl=np.s_[y0:y0+2*k,x0:x0+2*k]; al[sl]=np.maximum(al[sl],m)
    g.lay(al*op,A([.105,.014,.010]),.30,0.,.05)
    if drip: ys,xs=np.nonzero(al[::4,::4]>.8); k=r.choice(len(ys),min(14,len(ys)),replace=False) if len(ys) else []; g.drips([(xs[i]*4/g.ppm,g.h_-ys[i]*4/g.ppm) for i in k],A([.10,.013,.010]),(.05,.5),(.002,.005),.9,.3,seed=int(r.integers(999)))
def int_ceil():
    g=Reg('ceil'); one=np.ones((g.H,g.W),f32); g.c=np.broadcast_to(A([.72,.70,.62],f32),g.c.shape)*(1+.07*(g.n(.6)-.5))[...,None]; g.r=.4+.2*g.n(.2); g.h+=.9*(g.n(.4,3)-.5); t=g.h_-g.y; t=g.y
    for x in (0.,1.,2.,3.,4.): g.groove(np.abs(g.x-x)*one,.002,1.2,.6); g.rivets([(x+e*.02,y) for e in(-1,1) for y in np.arange(.06,1.2,.11)],.005,.5)
    lamp=np.exp(-((g.y-.37)/.13)**2); stain=ss(.55,.75,g.n(.35,6)); ring=np.exp(-((g.n(.35,6)-.55)/.03)**2); yel=.35+.4*g.n(.5); g.c*=mix(np.ones_like(g.c),A([.90,.80,.60],f32)*np.ones_like(g.c),yel); g.lay(stain*.35+ring*.3*ss(.4,.7,g.n(.8)),A([.33,.22,.10]),.6); paint_weather(g,np.clip(.01+.50*stain*g.n(.1)*ss(.6,.95,g.n(.5))+.34*np.exp(-np.minimum(np.mod(g.x,1.),1-np.mod(g.x,1.))/.012)*g.n(.1),0,.7),primer=(.5,.48,.42)); scratches(g,.3); dirt(g,.28*g.n(.3)+.25*lamp*g.n(.06)+.3*np.exp(-g.y/.02),A([.13,.11,.085])); return g
def floor_(k):
    g=Reg(f'floor{k}'); x=np.abs(g.y-1.12); one=np.ones((g.H,g.W),f32); L=lum(g.scan(PH('linoleum_brown','diff'),.9)); L=L/L.mean(); n1=nscan(PH('linoleum_brown','nor_gl'),g,.9,.8)
    sp=(g.n(.0035,2)>.80)*.5+(g.n(.005,2)<.13)*-.45; g.c=np.broadcast_to(A([.225,.245,.235],f32),g.c.shape)*(L*(1+.45*sp)*(1+.18*(g.n(.4)-.5)))[...,None]; g.r=.55+.15*g.n(.15); ds=[2.]
    path=np.exp(-(x/.42)**4)*.75;
    for d in ds: path=np.maximum(path,np.exp(-((g.x-d)/.6)**4)*(.55+.45*ss(.3,1.1,x)))
    wear=np.clip(path*(.4+.9*g.n(.35,6))-.15,0,1); g.lay(wear*.55,g.c*1.28+A([.035,.030,.02],f32),.42)
    # worn right through: jute backing → plywood → steel
    pot=path*(.38+.75*g.n(.5,6))-.12; f=.62*g.n(.16,6)+.38*g.n(.02,4); t1=ss(.80,.815,pot+f*.45); t2=ss(.925,.94,pot+f*.45); ply=g.scan('work/src/polyhaven/linoleum_brown/linoleum_brown_diff_2k.jpg',.6); jute=A([.23,.165,.095],f32)*(.75+.6*g.n(.0035,2))[...,None]; steelc=g.scan(ACG('Rust006','Color'),1.2); steelc=mix(steelc,lum(steelc)[...,None]*A([1.05,1.,.95],f32),.62)
    lip=np.clip(blur(t1,1.6)*2,0,1)*(1-t1); g.lay(lip*.7,A([.40,.38,.33]),.7); g.lay(t1,jute,.92,0.,-1.3); g.lay(t2,steelc*.75,.8,.3,-.8); g.h+=t1*.25*(g.n(.0035,2)-.5); g.ao*=1-.5*np.clip(blur(t1,3)-t1*.0,0,1)*(1-t1)-.35*t1*np.clip(1-blur(t1,4),0,1)*2*.7
    for xx in(0.,2.02,4.): g.groove(np.abs(g.x-xx)*one,.002,1.0,.6)
    scr=g.scan(ACG('Scratches002','Opacity'),1.0,True); g.lay(np.clip(scr*.7,0,1)*path,g.c*1.5+.04,.6,None,-.05); r=np.random.default_rng(k+50)
    for _ in range(24): # shoe scuffs
        cx,cy,a,LL=r.uniform(0,4.),r.uniform(.3,1.9),r.uniform(0,6.28),r.uniform(.04,.16); u=(g.x-cx)*math.cos(a)+(g.y-cy)*math.sin(a); v=-(g.x-cx)*math.sin(a)+(g.y-cy)*math.cos(a)-u*u*2; g.lay(np.exp(-(u/LL)**4-(v/.006)**2)*.6*ss(.3,.6,g.n(.01,2)),A([.03,.03,.03]),.5)
    dirt(g,.18+.42*g.n(.3,6)*ss(.0,1.,g.n(.9))+.55*np.exp(-(1.10-x)/.10)*(.5+.5*g.n(.05))+.2*np.exp(-np.abs(x-.55)/.05)*g.n(.1),A([.088,.074,.056]),.93)
    # damp footprints / dried spill gloss
    q5=g.n(.5,5); sp=ss(.62,.66,q5); rim=np.exp(-((q5-.64)/.012)**2); g.lay(sp*.22,g.c*.7,.32); g.lay(rim*.25,A([.30,.26,.20]),.8)
    return g,n1*A([1,1,0])*.5*(1-.6*t1)[...,None]
def drag(g,pts,r,op=1.):
    """hand/body drag: parallel broken smear lanes along a spline, drying out along its length"""
    p=spline(pts,60); u=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; from scipy.spatial import cKDTree
    s=4; gy,gx=np.mgrid[0:g.H:s,0:g.W:s]; Q=np.c_[(gx.ravel()+.5)/g.ppm,g.h_-(gy.ravel()+.5)/g.ppm]; d,i=cKDTree(p).query(Q,distance_upper_bound=.4); ok=np.isfinite(d); i=np.minimum(i,len(p)-1); tn=np.gradient(p,axis=0); tn/=np.linalg.norm(tn,axis=1,keepdims=True); off=(Q[:,0]-p[i,0])*-tn[i,1]+(Q[:,1]-p[i,1])*tn[i,0]; off=np.where(ok,off,9).reshape(gx.shape).astype(f32); al=u[i].reshape(gx.shape).astype(f32)
    Z=lambda a:np.asarray(Image.fromarray(a).resize((g.W,g.H),Image.BILINEAR)) ; OFF,AL=Z(np.clip(off,-1,1)),Z(al)
    N=np.random.default_rng(3).random((400,900)).astype(f32); N=ND.gaussian_filter(N,(1.2,14)); N=(N-N.min())/(N.max()-N.min()); lane=ND.map_coordinates(N,[np.clip((OFF+.4)*480,0,399),np.mod(AL*70,899)],order=1)
    w=.17+.05*np.sin(AL*5.); body=(1-ss(w*.75,w,np.abs(OFF))); dry=np.clip(1.05-AL/u[-1]*.55,.35,1); m=body*ss(.62-.42*dry,.80-.30*dry,lane+.12*(g.n(.008,3)-.5)); edge=np.exp(-((np.abs(OFF)-w*.86)/.012)**2)*.6*ss(.4,.7,g.n(.05)); m=np.clip(m*.93+edge,0,1)*op
    film=body*.45*dry*op; g.lay(film,mix(g.c*.6,A([.13,.03,.018],f32),.6),.42); g.lay(m,A([.095,.011,.008],f32),.27+.25*(1-dry)+.1*g.n(.05),0.,.10)
def pool(g,x,y,rad,r):
    a=np.arctan2(g.y-y,g.x-x); d=np.hypot(g.x-x,(g.y-y)*1.15)/rad; e=d+.35*(g.n(.22,5)-.5); m=1-ss(.72,.745,e); rim=np.exp(-((e-.71)/.03)**2)*(e<.76); core=1-ss(.2,.7,e); g.lay(m*.97,mix(np.broadcast_to(A([.085,.008,.006],f32),g.c.shape),A([.05,.004,.004],f32),core),.12+.16*(1-core)+.2*(g.n(.05,4)>.72),0.,.35); g.lay(rim*.5,A([.05,.008,.006]),.5,None,.15); blood(g,x,y,r,rad*1.6,.9,False)
# ------------------------------------------------ DEC (alpha-masked overlays)
class Ov(Reg):
    """transparent sheet: paint calls accumulate coverage in .a"""
    def __init__(s,nm,base): super().__init__(nm); s.c[:]=A(base,f32); s.a=np.zeros((s.H,s.W),f32); s.r[:]=.5
    def lay(s,t,c=None,r=None,m=None,h=None): super().lay(t,c,r,m,h); s.a=np.maximum(s.a,np.broadcast_to(np.asarray(t,f32),s.a.shape))
def dec():
    a=Atlas('dec'); a.a=np.zeros((SIZE['dec'],)*2,f32); BL=[.25,.032,.024]
    def dith(g,gain=1.): e=np.minimum(np.minimum(g.x,g.w-g.x),np.minimum(g.y,g.h_-g.y))*np.ones_like(g.a); g.a=np.clip(g.a*gain*ss(0,.012,e)+.30*(g.n(.004,2)-.5)*(g.a>.03),0,1)
    for k in(0,1): g=Ov(f'drag{k}',BL); r=np.random.default_rng(k+5); drag(g,[(.05,.36+.1*k),(.9,.44),(2.,.28),(3.1,.42),(4.1,.33+.1*k),(4.97,.38)],r); en=g.n(.014,3,.25); g.a*=ss(.10,.13,g.y)*ss(.02,.05,g.h_-g.y)*ss(.02,.10,g.x-.34*en)*ss(.02,.12,g.w-g.x-.6*en); g.r=np.maximum(g.r,.52+.2*g.n(.05)); dith(g,1.); g.c*=A([1.45,1.1,1.0],f32); a.put(f'drag{k}',g)
    for k in(0,1): g=Ov(f'pool{k}',BL); r=np.random.default_rng(k+15); pool(g,.6,.475,.33+.06*k,r); dith(g); g.c*=A([1.9,1.7,1.6],f32); a.put(f'pool{k}',g)
    for k in(0,1): # palm prints and drags of fingers
        g=Ov(f'hand{k}',BL); r=np.random.default_rng(k+25)
        for q in range(3 if k==0 else 2):
            cx,cy=(.12+q*.17,.28+r.uniform(-.05,.06)) if k==0 else (.14+q*.2,.31); t=r.uniform(-.35,.35); co,si=math.cos(t),math.sin(t); u=(g.x-cx)*co+(g.y-cy)*si; v=-(g.x-cx)*si+(g.y-cy)*co; m=np.exp(-((u/.040)**2+(v/.044)**2)**3)
            for f,(fx,L) in enumerate(((-.036,.072),(-.013,.085),(.011,.080),(.034,.062))): lean=fx*.5; m=np.maximum(m,np.exp(-(((u-fx-lean*(v/.08))/.0095)**4))*ss(.030,.04,v)*(1-ss(.045+L-.012,.045+L,v)))
            uu=(u+.045)*.75+(v+.005)*.66; vv=-(u+.045)*.66+(v+.005)*.75; m=np.maximum(m,np.exp(-((uu)/.036)**4-((vv-.004)/.012)**4)*(u<0)); sm=0
            if k or q==1: # smeared downwards
                for f in(-.034,-.012,.012,.034): sm=np.maximum(sm,np.exp(-((u-f)/.008)**4)*ss(.05,.0,v)*ss(-.30,-.02,v)*(.9-.6*g.n(.006,3,14.)))
            m=np.maximum(m*ss(.22,.5,g.n(.012,3)*.75+.35*g.n(.004,2)),sm); g.lay(np.clip(m,0,1)*.97,A([.29,.036,.026]),.45)
        g.drips([(r.uniform(.08,g.w-.08),r.uniform(.2,.3)) for _ in range(9)],A(BL),(.05,.24),(.002,.004),.95,.3,seed=k); dith(g,1.15); a.put(f'hand{k}',g)
    for k in(0,1): g=Ov(f'splat{k}',BL); r=np.random.default_rng(k+45); blood(g,.21,.24,r,.20+.06*k); dith(g,1.2); g.c*=A([1.9,1.7,1.6],f32); a.put(f'splat{k}',g)
    def hand(g,w,x,y,h,seed,sk=.22,grow=0.,rot=0.): # marker lettering: jittered, sheared glyphs
        r=np.random.default_rng(seed); im=Image.new('L',(g.W,g.H)); cx=x*g.ppm; f=font('PermanentMarker-Regular',int(h*g.ppm*1.25))
        for ch in w:
            bb=f.getbbox(ch); q=int(h*g.ppm*2.2); t=Image.new('L',(q,q)); ImageDraw.Draw(t).text((q//3,q*.72),ch,font=f,fill=255,anchor='ls'); a=rot+r.uniform(-.07,.07); k=r.uniform(.9,1.18); t=t.transform((q,q),Image.AFFINE,(1/k,sk+a,-sk*q*.7,a*.5,1/r.uniform(.92,1.12),0),Image.BICUBIC); im.paste(255,(int(cx-q//3),int(g.H-(y+r.uniform(-.03,.05)*h)*g.ppm-q*.72)),t); cx+=(bb[2]-bb[0])*k*r.uniform(.80,.93)
        m=np.asarray(im).astype(f32)/255; return m if not grow else ss(.0,.35,blur(m,grow*g.ppm))
    for nm,L in(('graf0',[('KRONA',.10,.24,.40,0,3,(.05,.05,.07))]),('graf1',[('VOX',.16,.20,.46,.022,8,(.05,.055,.09)),('VOX',.16,.20,.46,.007,8,(.66,.67,.69)),('ZE7',1.42,.30,.22,0,5,(.42,.07,.06))]),('graf2',[('SAK',.10,.18,.30,0,9,(.36,.06,.06))]),('graf3',[('NEZ',.08,.16,.30,0,12,(.075,.13,.20))])):
        g=Ov(nm,L[0][6]); r=np.random.default_rng(1)
        for w,x,y,h,gr,sd,c in L: m=hand(g,w,x,y,h,sd,grow=gr); spray(g,m,A(c),.95); ys,xs=np.nonzero(m[::6,::6]>.9); q=r.choice(len(ys),min(len(ys),9),replace=False); g.drips([(xs[i]*6/g.ppm,g.h_-ys[i]*6/g.ppm) for i in q],A(c),(.04,.22),(.002,.004),.9,.5,seed=sd)
        g.a*=ss(.10,.30,g.n(.05,5)*.75+.3*g.n(.006,2)); g.c*=(.75+.4*g.n(.1))[...,None]; dith(g); a.put(nm,g)
    g=Ov('roundel',[.62,.43,.12]); rd=np.hypot(g.x-.12,g.y-.12); g.lay(1-ss(.098,.101,rd),A([.60,.42,.12]),.45); text(g,'0',.12,.124,.19,A([.06,.06,.065]),'BarlowCondensed-Bold','mm',1.,False); w=ss(.13,.3,g.n(.04,4)); g.c*=(.8+.3*g.n(.05))[...,None]; g.a*=w; a.put('roundel',g)
    g=Ov('cnum',[.07,.08,.09]); g.c[:]=A([.07,.08,.09],f32); text(g,'M 0417',.2,.065,.115,A([.07,.08,.09]),'BarlowCondensed-Bold','mm',1.); g.a*=ss(.1,.3,g.n(.03,4)); a.put('cnum',g)
    a.save(2)
# ------------------------------------------------ SEATS
def seat():
    a=Atlas('seat')
    for back in(0,1):
        for i in range(4):
            g=Reg(f'{"back" if back else "cush"}{i}'); one=np.ones((g.H,g.W),f32); X=g.x*one; Y=g.y*one; wv=nscan(ACG('Fabric030','NormalGL'),g,.13,1.2); wl=lum(g.scan(ACG('Fabric030','Color'),.13)); wl=wl/wl.mean()
            # moquette: fictional herringbone of slate / petrol / ochre pile
            u=np.mod(X*26,1); v=np.mod(Y*26+np.abs(u-.5)*1.1,1); band=np.floor(X*26).astype(int)%4; c=np.broadcast_to(A([.085,.115,.165],f32),g.c.shape).copy(); c=mix(c,A([.10,.235,.24],f32),((v<.42)&(band!=3))*1.); c=mix(c,A([.40,.255,.075],f32),((v>.80)&(band%2==0))*1.); c=mix(c,A([.27,.06,.055],f32),((v>.62)&(v<.72)&(band==1))*1.); c=np.stack([blur(c[...,q],.9) for q in range(3)],-1); g.c=c*(wl*(.75+.5*g.n(.004,2)))[...,None]; g.r=.88+.08*g.n(.02); g.h+=.35*(g.n(.0022,2)-.5)+.5*(g.n(.05)-.5)
            d=np.hypot((X-.25)/.21,(Y-(.25 if back else .28))/.19); wr=ss(1.25,.1,d+.5*(g.n(.10,5)-.5)); g.lay(wr*.62,(lum(g.c)[...,None]*.6+A([.10,.088,.07],f32))*A([1.15,1.0,.82],f32),.8,None,-.25) # bald pile, grey backing
            r=np.random.default_rng(10*back+i+4); eb=-g.rectd(0,0,.5,.5,.03);
            hole=np.zeros_like(one)
            for q in range([1,2,3,1][i]): # torn: foam shows
                cx,cy,an=r.uniform(.1,.4),r.uniform(.1,.4),r.uniform(0,3.1); uu=(X-cx)*math.cos(an)+(Y-cy)*math.sin(an); vv=-(X-cx)*math.sin(an)+(Y-cy)*math.cos(an); L,W=r.uniform(.05,.12),r.uniform(.012,.04)*(1+.8*(i==2)); e=np.abs(vv)/(W*np.sqrt(np.clip(1-(uu/L)**2,1e-4,1)))+.9*(g.n(.02,4)-.5)+9*(np.abs(uu)>L); hole=np.maximum(hole,1-ss(.80,.92,e))
            foam=A([.50,.36,.155],f32)*(.62+.55*g.n(.006,3)*g.n(.0025,2)**.5)[...,None]; rim=np.clip(blur(hole,3.)*2,0,1)*(1-hole); g.lay(rim*.8,A([.30,.27,.21]),.95,None,.5); g.lay(hole,foam*(1-.5*np.clip(blur(1-hole,7)*1.6,0,1))[...,None],.95,None,-2.2); g.h+=hole*1.2*(g.n(.006,3)-.5); g.ao*=1-.55*hole*np.clip(blur(1-hole,6)*2,0,1)
            st=ss(.60,.72,g.n(.16,5)); rg=np.exp(-((g.n(.16,5)-.6)/.02)**2); g.lay(st*.5,g.c*.45,.75); g.lay(rg*.35,A([.16,.12,.075]),.85)
            if i==3: pool(g,.27,.22,.12,r)
            dirt(g,.16+.5*g.n(.12)*g.n(.3)+.6*np.exp(-eb/.018)*g.n(.05),A([.085,.072,.055]),.95); g.ao*=1-.45*np.exp(-eb/.012); a.put(f'{"back" if back else "cush"}{i}',g,wv*A([1,1,0])*.7*(1-hole)[...,None])
    for nm,col in(('shell',A([.62,.60,.52])),('vinyl',A([.10,.155,.19]))):
        g=Reg(nm); n=nscan(PH('leather_white','nor_gl'),g,.35,.9) if nm=='vinyl' else None; g.c=np.broadcast_to(A(col,f32),g.c.shape)*(1+.09*(g.n(.25)-.5))[...,None]; g.r=.36+.22*g.n(.1); g.h+=.06*(g.n(.004,2)-.5)+.5*(g.n(.2,3)-.5); g.c*=mix(np.ones_like(g.c),A([.92,.80,.58],f32)*np.ones_like(g.c),.6*g.n(.35)); scratches(g,.9,np.clip(g.c*1.2+.05,0,1),.7); scratches(g,.8,g.c*.4,.6)
        r=np.random.default_rng(3); [spray(g,tagmask(g,w,r.uniform(.05,.7),r.uniform(.08,.85),r.uniform(.04,.09),.004,seed=q,soft=.15),A([.05,.05,.09]),.75) for q,w in enumerate(['KRO','NEZ','0X','EVA','SAK','RIZ'])]
        b=[(r.random(),r.random(),r.uniform(.004,.011)) for _ in range(9)]
        for x,y,q in b: d=np.hypot(g.x-x,g.y-y)/q; m=1-ss(.7,1.1,d+.4*(g.n(.008,2)-.5)); g.lay(np.exp(-(d/1.7)**2)*.6,A([.10,.07,.04]),.8); g.lay(m,A([.02,.017,.014]),.8,None,-.6)
        dirt(g,.12+.62*g.n(.12,6)*g.n(.35)+.15*streaks(g,.7),A([.10,.08,.055]),.85); a.put(nm,g,None if n is None else n*A([1,1,0]))
    a.save(1)
# ------------------------------------------------ TRIM (graphics)
def age(g,k=1.,yel=.5):
    g.c*=mix(np.ones_like(g.c),A([.90,.80,.58],f32)*np.ones_like(g.c),yel*(.5+.5*g.n(.12))); scratches(g,.8*k,np.clip(g.c*1.15+.08,0,1),.45,.03); ed=np.exp(g.rectd(0,0,g.w,g.h_)/.018); c=ss(.86,.885,g.n(.022,5)*.72+.22*g.n(.005,2)+.16*ed); g.lay(c*min(k,.85),A([.55,.51,.42]),.8,None,-.1); dirt(g,k*(.10+.42*g.n(.1,5)*g.n(.3)+.5*np.exp(g.rectd(0,0,g.w,g.h_)/.008)),A([.10,.08,.055]),.8)
def canvas(g,col): return Image.new('RGB',(g.W*2,g.H*2),tuple(int(x*255) for x in col))
def setimg(g,im): g.c=np.asarray(im.resize((g.W,g.H),Image.LANCZOS)).astype(f32)/255; g.r=np.full((g.H,g.W),.35,f32)
STN=['Porte des Tanneurs','Quai Sorel','Halle aux Suifs','Croix-Noire','Vieux-Fossé','Saint-Alban','Cour des Forges','Pont-Rouge','Les Ormeaux','Fort Mazière','Belle-Étoile','Haute-Borne']
def trim():
    a=Atlas('trim'); cc=lambda *q:tuple(int(x*255) for x in q)
    for k in(0,1): # fictional line map
        g=Reg(f'map{k}'); im=canvas(g,(.80,.79,.73)); d=ImageDraw.Draw(im); P=g.ppm*2; B=lambda s:font('BarlowCondensed-Bold',int(s*P)); M=lambda s:font('BarlowCondensed-Medium',int(s*P)); y0=.150*P; d.rectangle([0,0,.105*P,g.H*2],fill=cc(.10,.20,.25)); d.ellipse([.0225*P,.05*P,.0825*P,.11*P],fill=cc(.76,.52,.14)); d.text((.0525*P,.081*P),'0',font=B(.056),fill=cc(.06,.06,.06),anchor='mm'); d.text((.0525*P,.150*P),'LIGNE',font=M(.022),fill=(225,220,205),anchor='mm')
        xs=np.linspace(.16,1.22,12)*P; d.line([(xs[0],y0),(xs[-1],y0)],fill=cc(.76,.52,.14),width=int(.011*P))
        for i,(x,s) in enumerate(zip(xs,STN)):
            r=.0075*P*(1.45 if i in(0,3,7,11) else 1); d.ellipse([x-r,y0-r,x+r,y0+r],fill=(240,238,230),outline=(25,25,25),width=int(.0022*P)); t=Image.new('L',(int(.30*P),int(.034*P))); ImageDraw.Draw(t).text((0,int(.017*P)),s,font=(B if i in(0,11) else M)(.0235),fill=255,anchor='lm'); t=t.rotate(35,expand=True,resample=Image.BICUBIC); im.paste((20,24,30),(int(x-.006*P),int(y0-.012*P-t.height+.012*P)),t)
        for i,n in((3,'corresp. A'),(7,'corresp. C')): d.text((xs[i],y0+.026*P),n,font=M(.016),fill=(70,40,40),anchor='mm')
        if k: # hand-scrawled over croix-noire
            q=xs[3]; [d.line([(q-.026*P*e,y0-.026*P),(q+.026*P*e,y0+.026*P)],fill=(150,15,12),width=int(.005*P)) for e in(-1,1)]; d.text((q+.05*P,y0+.032*P),"n'y allez pas",font=font('PermanentMarker-Regular',int(.026*P)),fill=(150,15,12),anchor='lm')
        setimg(g,im); age(g,.8,.8); a.put(f'map{k}',g)
    g=Reg('console'); im=canvas(g,(.085,.095,.10)); d=ImageDraw.Draw(im); P=2000; r=np.random.default_rng(1); lab=['ÉCLAIRAGE','PORTES G','PORTES D','COMPR.','VENTIL.','PHARES','ESSUIE-GL.','ALARME']
    for i,l in enumerate(lab): x=(.07+i*.118)*P; d.rounded_rectangle([x-.045*P,.03*P,x+.045*P,.13*P],8,outline=(150,150,140),width=3); d.text((x,.045*P),l,font=font('BarlowCondensed-Medium',int(.0155*P)),fill=(205,200,180),anchor='mm'); d.ellipse([x-.018*P,.068*P,x+.018*P,.104*P],fill=[(120,20,15),(30,30,32),(30,30,32),(25,80,40),(30,30,32),(190,180,150),(30,30,32),(150,25,15)][i],outline=(10,10,10),width=6); d.text((x,.118*P),'0    I',font=font('BarlowCondensed-Medium',int(.0125*P)),fill=(190,185,170),anchor='mm')
    d.rounded_rectangle([.05*P,.17*P,.60*P,.33*P],10,fill=(33,37,39),outline=(120,120,112),width=3); d.text((.07*P,.19*P),'MANIPULATEUR  —  FREINAGE',font=font('BarlowCondensed-Medium',int(.018*P)),fill=(200,195,175),anchor='lm'); [d.line([((.09+k*.05)*P,.23*P),((.09+k*.05)*P,(.25+(k%5==0)*.02)*P)],fill=(215,210,190),width=4) for k in range(11)]; d.rounded_rectangle([.66*P,.17*P,.94*P,.33*P],10,fill=(180,175,155)); d.text((.80*P,.20*P),'CONSIGNE',font=font('BarlowCondensed-Bold',int(.022*P)),fill=(120,15,12),anchor='mm'); [d.text((.80*P,(.232+q*.026)*P),t,font=font('BarlowCondensed-Medium',int(.0165*P)),fill=(25,25,25),anchor='mm') for q,t in enumerate(['NE PAS QUITTER LA LOGE','SANS RETIRER LA CLÉ','VITESSE MAX. 40 KM/H'])]
    setimg(g,im); g.h+=.0; age(g,.45,.3); a.put('console',g)
    g=Reg('panelbox'); g.c[:]=A([.33,.35,.33]); g.groove(np.abs(g.rectd(.02,.02,.40,.88,.015)),.003,1.5); g.rivets([(x,y) for x in(.035,.385) for y in(.04,.45,.86)],.006,1.); text(g,'DANGER 750 V',.21,.70,.05,A([.5,.08,.05]),'BarlowCondensed-Bold','mm'); paint_weather(g,.22+.25*g.n(.1)**2); dirt(g,.4*g.n(.1)); a.put('panelbox',g)
    g=Reg('dest'); im=canvas(g,(.02,.02,.02)); d=ImageDraw.Draw(im); P=3000; d.text((.31*P,.082*P),'CROIX-NOIRE',font=font('BarlowCondensed-Bold',int(.10*P)),fill=(236,226,190),anchor='mm'); setimg(g,im); age(g,.4,.3); a.put('dest',g)
    def sign(nm,bg,f,**k):
        g=Reg(nm); im=canvas(g,bg); f(ImageDraw.Draw(im),g.ppm*2,im); setimg(g,im); age(g,k.get('k',.8),k.get('y',.6)); a.put(nm,g)
    F=lambda s:font('BarlowCondensed-Bold',s); G=lambda s:font('BarlowCondensed-Medium',s)
    def s0(d,P,im): c=.08*P; d.ellipse([.008*P,.008*P,.152*P,.152*P],fill=(222,215,195),outline=(150,25,20),width=int(.014*P)); d.rounded_rectangle([.045*P,.066*P,.105*P,.080*P],4,fill=(25,25,25)); d.rectangle([.107*P,.066*P,.113*P,.080*P],fill=(25,25,25)); d.line([(.034*P,.034*P),(.126*P,.126*P)],fill=(150,25,20),width=int(.013*P)); d.text((c,.112*P),'DÉFENSE',font=F(int(.018*P)),fill=(25,25,25),anchor='mm'); d.text((c,.128*P),'DE FUMER',font=G(int(.014*P)),fill=(25,25,25),anchor='mm')
    def s1(d,P,im): d.rectangle([0,0,.16*P,.16*P],fill=(202,150,35)); d.polygon([(.08*P,.012*P),(.146*P,.112*P),(.014*P,.112*P)],outline=(20,20,20),width=int(.006*P)); d.text((.08*P,.080*P),'!',font=F(int(.075*P)),fill=(20,20,20),anchor='mm'); d.text((.08*P,.126*P),'ATTENTION',font=F(int(.022*P)),fill=(20,20,20),anchor='mm'); d.text((.08*P,.145*P),'AUX DOIGTS',font=G(int(.018*P)),fill=(20,20,20),anchor='mm')
    def s2(d,P,im): d.text((.15*P,.028*P),'PLACES RÉSERVÉES',font=F(int(.030*P)),fill=(230,225,205),anchor='mm'); d.text((.15*P,.056*P),'1° aux mutilés  2° aux personnes âgées',font=G(int(.0165*P)),fill=(230,225,205),anchor='mm'); d.text((.15*P,.076*P),'3° aux femmes enceintes',font=G(int(.0165*P)),fill=(230,225,205),anchor='mm')
    def s3(d,P,im): d.text((.15*P,.034*P),'NE PAS GÊNER LA',font=F(int(.028*P)),fill=(30,30,30),anchor='mm'); d.text((.15*P,.066*P),'FERMETURE DES PORTES',font=F(int(.028*P)),fill=(30,30,30),anchor='mm')
    def al(d,P,im): d.rectangle([0,0,.14*P,.2*P],fill=(142,24,18)); d.text((.07*P,.026*P),'SIGNAL',font=F(int(.026*P)),fill=(235,230,215),anchor='mm'); d.text((.07*P,.050*P),"D'ALARME",font=F(int(.026*P)),fill=(235,230,215),anchor='mm'); d.rounded_rectangle([.028*P,.07*P,.112*P,.148*P],12,fill=(40,8,6)); d.rounded_rectangle([.04*P,.095*P,.10*P,.112*P],8,fill=(205,200,185)); d.text((.07*P,.165*P),'TIRER LA POIGNÉE',font=G(int(.0135*P)),fill=(235,230,215),anchor='mm'); d.text((.07*P,.182*P),'Tout abus sera puni',font=G(int(.0115*P)),fill=(235,230,215),anchor='mm')
    def nu(d,P,im): d.text((.18*P,.05*P),'N° 0417',font=F(int(.075*P)),fill=(30,32,36),anchor='mm')
    sign('sticker0',(.70,.67,.58),s0); sign('sticker1',(.7,.6,.2),s1); sign('sticker2',(.08,.20,.26),s2); sign('sticker3',(.74,.72,.64),s3); sign('alarm',(.5,.08,.06),al); sign('num',(.72,.70,.62),nu)
    for nm in('grille','grille2'):
        g=Reg(nm); one=np.ones((g.H,g.W),f32); g.c[:]=A([.50,.49,.44]); g.r[:]=.5; P=np.mod(g.y*one,.020)/.020; slot=ss(.45,.5,P)*(1-ss(.93,.98,P)); ins=1-ss(-.022,-.018,g.rectd(0,0,g.w,g.h_,.01)); bar=np.minimum(np.abs(np.mod(g.x*one,.15)-.075),9); slot=slot*ins*ss(.004,.006,bar); dirt(g,.45*g.n(.08)+.45*np.exp(-np.abs(P-.42)/.08)*ins,A([.12,.10,.08])); g.lay(slot,A([.008,.008,.008]),.95,0.,-4.); g.h+=2.*P*ins*(1-slot); g.ao*=1-.8*slot; a.put(nm,g)
    ART=[('BRÛLERIE DU PONT','le café du dimanche',(.44,.16,.08),(232,214,170)),('SAVON MARÉCHAL','lave tout, même la suie',(.10,.27,.31),(236,225,195))]
    for i,(t,s,bg,fg) in enumerate(ART):
        def po(d,P,im,t=t,s=s,fg=fg,i=i): d.ellipse([.20*P,.03*P,.34*P,.17*P],fill=tuple(int(x*.75) for x in fg)); d.ellipse([.235*P,.055*P,.325*P,.145*P],fill=(40,22,14) if i==0 else (120,160,160)); d.text((.02*P,.20*P),t,font=F(int(.052*P)),fill=fg,anchor='lm'); d.text((.02*P,.05*P),s.split(',')[0],font=G(int(.022*P)),fill=fg,anchor='lm')
        sign(f'poster{i}',bg,po,k=1.)
    g=Reg('news'); im=canvas(g,(.66,.62,.52)); d=ImageDraw.Draw(im); P=2400; r=np.random.default_rng(2); d.text((.19*P,.022*P),'LE COURRIER DU SOIR',font=F(int(.030*P)),fill=(25,24,22),anchor='mm'); d.line([(.01*P,.04*P),(.37*P,.04*P)],fill=(30,30,30),width=3); d.text((.19*P,.062*P),'LES STATIONS FERMÉES',font=F(int(.036*P)),fill=(20,20,18),anchor='mm'); d.text((.19*P,.090*P),'« Restez chez vous »',font=F(int(.026*P)),fill=(20,20,18),anchor='mm'); d.rectangle([.135*P,.11*P,.245*P,.18*P],fill=(105,100,88))
    for c in range(3):
        for l in range(26):
            y=(.112+l*.0063)*P; x=(.012+c*.125)*P
            if c==1 and y<.186*P: continue
            d.line([(x,y),(x+r.uniform(.07,.108)*P,y)],fill=(80,76,66),width=4)
    setimg(g,im); g.r[:]=.9; age(g,.7,.9); a.put('news',g)
    g=Reg('panelsq'); g.c[:]=A([.3,.3,.29]); paint_weather(g,.3+.2*g.n(.05)); a.put('panelsq',g); a.save(2)
# ------------------------------------------------ GLASS
def glass():
    a=Atlas('glass'); a.a=np.zeros((2048,2048),f32)
    for i in range(5):
        g=Reg(f'pane{i}' if i<4 else 'pside'); one=np.ones((g.H,g.W),f32); r=np.random.default_rng(i+2); eb=np.clip(-g.rectd(.03,.02,g.w-.03,g.h_-.02,.1),0,9); g.c[:]=A([.30,.29,.25]); fp=g.scan(ACG('Fingerprints002','Opacity'),.55,True); st=streaks(g,.9); sc=g.scan(ACG('Scratches002','Opacity'),.6,True); cl=g.n(.3,6)
        film=.05+.10*cl+.30*st*ss(.3,.8,g.n(.4))+.18*fp*g.n(.3)+.55*np.exp(-eb/.03)*(.5+.5*g.n(.05)); film+=(.33*cl+.10) if i==3 else 0; al=np.clip(film,0,.93); g.r=np.clip(.05+.55*film+.25*fp,0,1)
        k=np.clip(sc*.75*ss(.3,.6,g.n(.2)),0,1); g.c=mix(g.c,A([.62,.64,.60],f32),k); al=np.maximum(al,k*.75)
        tg=tagmask(g,['ZAK','KRO','NO','VOX','X'][i],g.w*.18,g.h_*.42,g.h_*.15,.0028,seed=i+60,soft=.1)*ss(.02,.3,g.n(.012,2))*.8; g.c=mix(g.c,A([.66,.68,.64],f32),tg); al=np.maximum(al,tg*.7); g.r=np.maximum(g.r,tg*.7); g.h-=.05*tg
        if i==2: # impact star
            cx,cy=.68,.52; rd=np.hypot(g.x-cx,g.y-cy); im=Image.new('L',(g.W,g.H)); d=ImageDraw.Draw(im); P=g.ppm; ang=np.sort(r.uniform(0,6.28,26)); rays=[]
            for t in ang:
                p=[(cx*P,g.H-cy*P)]; q=t; L=r.uniform(.25,.8)
                for s in range(14): q+=r.normal(0,.07); p.append((p[-1][0]+math.cos(q)*L*P/14,p[-1][1]+math.sin(q)*L*P/14))
                d.line(p,fill=int(r.uniform(130,255)),width=int(r.choice([1,1,2]))); rays.append(p)
            for s in(1,2,3,5,7,10):
                for j in range(26):
                    if r.random()<.75/(1+.12*s): d.line([rays[j][s],rays[(j+1)%26][s]],fill=int(r.uniform(110,230)),width=1)
            m=np.asarray(im).astype(f32)/255; m=np.maximum(m,blur(m,1.)*1.3); cr=(1-ss(.010,.05,rd))*g.n(.006,2); m=np.clip(np.maximum(m,cr),0,1); g.c=mix(g.c,A([.72,.76,.73],f32),m); al=np.maximum(al,m*.9); g.r=np.maximum(g.r,m*.5); g.h+=.3*m
        if i in(1,3): r2=np.random.default_rng(i); g.a=al;
        P0=[(r.uniform(.05,g.w-.05),r.uniform(.3,g.h_)) for _ in range(26)]; dr=g.drips(P0,A([.24,.20,.14]),(.1,.6),(.002,.006),.5,.5,seed=i); al=np.maximum(al,dr*.45)
        g.a=al; g.h+=.02*(g.n(.05)-.5); a.put(f'pane{i}' if i<4 else 'pside',g)
    a.save(2)
# ------------------------------------------------ tiling 1K
def seamless(a,b=.18):
    """cross-blend borders so procedural layers tile"""
    n=a.shape[0]; k=int(n*b); w=np.ones(n,f32); w[:k]=np.linspace(0,1,k); w=w*w*(3-2*w); r=np.roll(a,n//2,0); W=np.minimum(w,w[::-1]);
    def bl(x,ax): s=np.roll(x,n//2,ax); sh=[1]*x.ndim; sh[ax]=n; q=W.reshape(sh); return x*q+s*(1-q)
    return bl(bl(a,0),1)
def tiles():
    def out(n,g,ex=None):
        N=g.normal();
        if ex is not None: N=np.stack([N[...,0]+ex[...,0],N[...,1]+ex[...,1],N[...,2]],-1)
        o=np.stack([g.ao,g.r,g.m],-1); c=seamless(g.c); N=seamless(N); N/=np.linalg.norm(N,axis=-1,keepdims=True); save(n,c,N,seamless(o))
    # worn stainless: brushed, greasy, scratched
    g=Reg(None,.6,.6,1706.7); br=fbm(g.H,g.W,220,5,.012); g.c=np.broadcast_to(A([.60,.59,.565],f32),g.c.shape)*(1+.12*(br-.5)+.10*(g.n(.12)-.5))[...,None]; g.m[:]=1; g.r=.24+.12*br+.22*g.n(.08,5)**2; g.h+=.012*(br-.5); fp=g.scan(ACG('Fingerprints002','Opacity'),.3,True); g.r+=.18*fp; scratches(g,.8,A([.72,.71,.68],f32),.3,.03); d=ss(.55,.9,g.n(.05,6)*.6+.4*g.n(.2)); dirt(g,.55*d,A([.13,.10,.07]),.8); p=ss(.80,.86,g.n(.0035,3)*.62+.42*g.n(.05,4)); g.lay(blur(p,5)*.5,A([.20,.155,.12]),.8,.5); g.lay(p,A([.13,.085,.06]),.85,.2,-.03); out('steel',g)
    g=Reg(None,.4,.4,1280); g.c=np.broadcast_to(A([.036,.035,.034],f32),g.c.shape)*(1+.5*(g.n(.05)-.5))[...,None]; g.r=.62+.25*g.n(.04); cr=np.exp(-((g.n(.03,4)-.5)/.012)**2)*ss(.5,.7,g.n(.1)); g.h-=.3*cr; g.c*=(1-.5*cr)[...,None]; dirt(g,.55*ss(.45,.95,g.n(.06,6)),A([.16,.135,.10]),.95); out('rubber',g,nscan(ACG('Rubber004','NormalGL'),g,.2,.7)*A([1,1,0]))
    g=Reg(None,1.,1.,1024); rc=g.scan(PH('rusty_metal_04','diff'),1.); L=lum(rc); g.c=np.broadcast_to(A([.075,.072,.068],f32),g.c.shape)*(.7+.9*L)[...,None]; rr=g.scan(ACG('Rust006','Color'),1.)*.62; t=ss(.45,.75,g.n(.12,6)); g.lay(t*.8,rr,.9); g.r=.62+.3*g.n(.1); g.m=.15*(1-t); g.h+=.5*(g.n(.05,5)-.5); dirt(g,.35+.5*g.n(.15,6),A([.075,.063,.050]),.95); o=ss(.78,.86,g.n(.12,5)); g.lay(o*.8,A([.02,.018,.015]),.30); out('under',g,nscan(PH('rusty_metal_04','nor_gl'),g,1.,.6)*A([1,1,0]))
    g=Reg(None,1.,1.,1024); a1=g.scan(ACG('Rust004','Color'),1.)*1.35; b1=g.scan(ACG('Rust006','Color'),1.); g.c=mix(a1,b1,g.n(.2)); g.c=mix(g.c,lum(g.c)[...,None]*A([1.12,.98,.86],f32),.55)*.60; g.r=.78+.15*g.n(.05); g.m[:]=.35; br=ss(.62,.8,g.n(.1,6)); g.lay(br*.8,A([.42,.40,.37]),.45,.9); out('rust',g,nscan(ACG('Rust004','NormalGL'),g,1.,.9)*A([1,1,0]))
    g=Reg(None,1.,1.,1024); g.c=np.broadcast_to(A([.12,.10,.085],f32),g.c.shape)*(1+.5*(g.n(.06)-.5))[...,None]; g.r=.7+.2*g.n(.05); g.m[:]=.4; g.lay(ss(.5,.8,g.n(.1))*.6,g.scan(ACG('Rust006','Color'),1.)*.7,.85,.2); out('wheel',g,nscan(ACG('Rust004','NormalGL'),g,.6,.5)*A([1,1,0]))
    g=Reg(None,.8,.8,1280); g.c=np.broadcast_to(A([.60,.58,.49],f32),g.c.shape)*(1+.08*(g.n(.2)-.5))[...,None]; g.c*=mix(np.ones_like(g.c),A([.92,.81,.60],f32)*np.ones_like(g.c),.6*g.n(.3)); g.r=.36+.24*g.n(.1); g.h+=.05*(g.n(.004,2)-.5); scratches(g,.9,None,.6); scratches(g,.8,g.c*.42,.5); paint_weather(g,.02+.30*(g.n(.2)>.90),primer=(.45,.42,.34)); r=np.random.default_rng(12)
    for q in range(6): spray(g,tagmask(g,['KRO','NEZ','ZAK','VX7','EVA','RIZ'][q],r.uniform(.08,.55),r.uniform(.1,.62),r.uniform(.05,.11),.0045,seed=q+80,soft=.15),[A([.05,.05,.1]),A([.35,.05,.05]),A([.04,.04,.04])][q%3],.75)
    dirt(g,.10+.6*g.n(.12,6)*g.n(.3)+.32*streaks(g,.8)*g.n(.3),A([.105,.085,.058]),.85); out('grp',g)
    g=Reg(None,.6,.6,1706.7); g.c=np.broadcast_to(A([.10,.155,.19],f32),g.c.shape)*(1+.15*(g.n(.1)-.5))[...,None]; g.r=.42+.2*g.n(.08); cr=np.exp(-((g.n(.05,5)-.5)/.010)**2)*ss(.45,.7,g.n(.15)); g.h-=.5*cr; g.lay(cr*.6,A([.33,.30,.24]),.9); scratches(g,.8,np.clip(g.c*1.5+.05,0,1),.4); dirt(g,.12+.5*g.n(.1)*g.n(.25),A([.10,.085,.06])); out('vinyl',g,nscan(PH('leather_white','nor_gl'),g,.3,.9)*A([1,1,0]))
    g=Reg(None,.5,.5,1024); cl=g.n(.09,5); fb=np.zeros((g.H,g.W),f32); r=np.random.default_rng(9)
    for k in range(14): # matted fibres: line-integrated noise along many swirling directions
        n=r.random((g.H,g.W)).astype(f32); an=r.uniform(0,180); n=ND.gaussian_filter1d(n,9,axis=1); n=ND.rotate(np.pad(n,g.H//2,'wrap'),an,reshape=False,order=1)[g.H//2:-g.H//2,g.W//2:-g.W//2]; n=(n-n.mean())/n.std(); fb=np.maximum(fb,n*(.5+.5*g.n(.05,3)))
    fb=np.clip(fb/3.2,0,1); g.c=mix(np.broadcast_to(A([.40,.33,.20],f32),g.c.shape),A([.66,.58,.40],f32),fb)*(.45+.65*cl)[...,None]; g.r[:]=.97; g.h+=4*(cl-.5)+1.4*(fb-.5); g.ao=.5+.5*cl; dirt(g,.25+.6*ss(.4,.9,g.n(.12)),A([.15,.125,.095])); out('insul',g)
    g=Reg(None,.4,.4,1280); wl=lum(g.scan(ACG('Fabric030','Color'),.2)); g.c=np.broadcast_to(A([.17,.17,.125],f32),g.c.shape)*(wl/wl.mean()*(1+.25*(g.n(.1)-.5)))[...,None]; g.r[:]=.9; dirt(g,.1+.5*g.n(.1)*g.n(.2),A([.10,.085,.06])); out('canvas',g,nscan(ACG('Fabric030','NormalGL'),g,.2,1.)*A([1,1,0]))
    g=Reg(None,.25,.25,1024); one=np.ones((g.H,g.W),f32); P=np.abs(np.mod(g.x*one*64,1)-.5)+np.abs(np.mod(g.y*one*64,1)-.5); g.c=np.broadcast_to(A([.80,.76,.62],f32),g.c.shape)*(.78+.22*P)[...,None]; g.r[:]=.4; g.h+=.6*P; dirt(g,.10+.5*g.n(.05,5)*g.n(.1)+.6*(g.n(.006,2)>.93),A([.16,.11,.06])); save('diff',g.c,g.normal(),np.stack([g.ao,g.r,g.m],-1))
    g=Reg(None,1.25,1.25,819.2); g.c=np.broadcast_to(WHITE*.62,g.c.shape)*(1+.12*(g.n(.4)-.5))[...,None]; g.r=.55+.2*g.n(.2); g.h+=1.2*(g.n(.4,3)-.5); paint_weather(g,np.clip(.05+.42*ss(.7,.95,g.n(.35)),0,.75)); dirt(g,.38+.5*g.n(.25),A([.085,.075,.062])); out('roof',g)
# ------------------------------------------------ NOSE (car B crush zone): the intact paint re-sampled, then destroyed along the real fold lines
@lru_cache(4)
def done(n): I=lambda e,m='RGB':np.asarray(Image.open('work/train/tex/'+n+e).convert(m)).astype(f32)/255; return I('_c.jpg'),I('_n.jpg'),I('_orm.jpg')
def resample(img,name,u,v):
    from layout import R as R0,SIZE as S0
    a,x,y,w,h,p=R0[name]; k=img.shape[0]/S0[a]; X=(x+np.clip(u,.004,w-.004)*p)*k-.5; Y=(y+(h-np.clip(v,.004,h-.004))*p)*k-.5; return np.stack([ND.map_coordinates(img[...,c],[Y,X],order=1,mode='nearest') for c in range(img.shape[2])],-1)
def up(f,g,q=4):
    """evaluate an expensive field at 1/q resolution"""
    x=g.x[:,::q]; y=g.y[::q]; r=f(x*np.ones_like(y),y*np.ones_like(x)).astype(f32); return np.asarray(Image.fromarray(r).resize((g.W,g.H),Image.BICUBIC))
def wreckpaint(g,k,a,b,dt,zz,hot):
    """k crush 0..1, (a,b) fold coordinates, dt metres to the torn edge, zz height, hot soot 0..1"""
    import nosefield as F
    ph=F.phases(a,b); cr=[F.creased(p,l) for p,(_,l,_) in zip(ph,F.FAM)]; K_=k*ss(.0,.35,k)
    # fine buckles live in the normal map only
    g.h+=K_*(3.2*np.abs(F.tri(ph[2]))*ss(.45,.75,g.n(.25,3))+7.*(g.n(.12,3)-.5)+3.2*(g.n(.045,4)-.5))
    near=np.minimum(np.minimum(cr[0],cr[1]),cr[3]*1.3); fine=cr[2]
    wob=g.n(.05,4); w=.012+.050*g.n(.13,4)**1.5; e1=np.exp(-(near/w)**1.4)*(.62+.75*wob); e2=np.exp(-(fine/.006)**1.5)*ss(.58,.82,g.n(.16,4))*.6; e3=np.exp(-np.maximum(dt,0)/(.030+.07*g.n(.10,4)))
    big=ss(.50,.74,g.n(.30,5)*.7+.35*g.n(.09,4)); pot=np.clip(K_*(.20+.62*np.maximum(np.maximum(e1,e2),e3)+.30*big),0,.95)
    pr=chips(g,pot,.42); ru=chips(g,np.clip(pot*.96-.01+.14*e1+.16*e3+.05*hot,0,1)*ss(.02,.2,pot),.42); lift=np.clip(blur(pr,1.4)-pr,0,1)
    g.lay(np.clip(blur(pr,g.ppm*.007)*1.2,0,.75)*(1-pr),g.c*A([.50,.40,.32],f32),.8)                                  # stained rim of the paint
    g.lay(pr,A([.335,.305,.270],f32)*(.60+.5*g.n(.03,4))[...,None],.86,0.); g.h-=.35*pr; g.h+=.30*lift
    rc=mix(g.scan(ACG('Rust004','Color'),.8),g.scan(ACG('Rust006','Color'),1.1),g.n(.2)); rc=mix(rc,lum(rc)[...,None]*A([1.12,.95,.82],f32),.68)*(.62+.85*g.n(.06,4)*(.55+.9*g.n(.22,4)))[...,None]*A([1.08,.98,.90],f32); g.lay(ru,rc,.90,.10); g.h+=ru*.7*(lum(rc)-.2)
    # bare, scraped steel on crests and along the rips
    sc=g.scan(ACG('Scratches002','Opacity'),1.5,True); crest=np.exp(-(near/.0045)**2)*ss(.50,.70,g.n(.035,4)); rip=np.exp(-np.maximum(dt,0)/.006)*np.exp(np.minimum(dt,0)/.05)*ss(.35,.6,g.n(.045,3)); drag=ss(.35,.75,sc*1.3)*ss(.60,.76,g.n(.22,4)); bm=np.clip(np.maximum(np.maximum(crest,rip),drag*.10)*K_,0,1)
    g.lay(bm,A([.50,.49,.47],f32)*(.75+.4*g.n(.01,3))[...,None],.36,.95)
    # gravity: rust weeps from the creases, soot film from above
    st=g.n(.012,4,30.); weep=ND.uniform_filter1d(np.pad(ru*ss(.45,.8,st),((int(.22*g.ppm),0),(0,0))),int(.22*g.ppm),axis=0)[:g.H]; g.lay(np.clip(weep*1.5*K_,0,.55)*(1-bm),A([.25,.155,.10]),.88)
    so=np.clip(K_*(.02+.48*g.n(.28,5)**1.4+.18*hot)+.26*K_*np.exp(-np.maximum(dt,0)/.12),0,.90)*(1-.72*bm); g.lay(so,A([.150,.132,.118]),.93); g.m*=1-.55*so
    dirt(g,K_*(.10+.38*g.n(.11,5)*g.n(.35)+.22*streaks(g,.7)),A([.17,.145,.115]),.94); g.ao*=1-.40*K_*np.exp(-(near/.018)**2)*(F.tri(ph[0])<0)
def nose_side(i):
    import nosefield as F
    g=Reg(f'nose{i}'); g.W0=0; Y=lambda x:(F.Y0+x) if i==0 else (F.Y0+1.86-x); Sf=lambda v:v if i==0 else 2*F.STOP-v; one=np.ones((g.H,g.W),f32); u=g.x*one; v=g.y*one; ub=(Y(u)-4) if i==0 else (8-Y(u))
    c,n,o=done('ext'); side='side1' if i==0 else 'side0'; C_=resample(c,side,ub,v); N=resample(n,side,ub,v)*2-1; O=resample(o,side,ub,v); rc=load('work/train/tex/roof_c.jpg',int(1.25*g.ppm)); m=rc.shape[0]; rf=rc[np.arange(g.H)%m][:,np.arange(g.W)%m]; t=ss(2.165,2.18,v); g.c=mix(C_,rf,t); g.r=O[...,1]*(1-t)+.7*t; g.m=O[...,2]*(1-t); g.ao=O[...,0]*(1-t)+t; N=N*(1-t)[...,None]
    fy=lambda f:up(lambda x,y:f(Y(x),np.clip(Sf(y),0,2*F.STOP)),g); k=np.clip(fy(lambda a,b:F.sst(5.72,6.7,a+.35*F.noise(a,b,.7,12,3))),0,1); a,b=Y(u),Sf(v); z=fy(lambda a,b:F.skin(b)[1]); wreckpaint(g,k,a,b,fy(F.tear_skin),z,ss(1.2,2.4,z)); return g,N*A([1,1,0])
def nose_front():
    import nosefield as F
    g=Reg('nosef'); one=np.ones((g.H,g.W),f32); u=g.x*one; v=g.y*one; c,n,o=done('ext2'); g.c=resample(c,'front',u,v); N=resample(n,'front',u,v)*2-1; O=resample(o,'front',u,v); g.r,g.m,g.ao=O[...,1].copy(),O[...,2].copy(),O[...,0].copy(); x=1.21-u; z=v-.22
    P=F.PROF; q=np.r_[P,P[::-1][1:]*[-1,1]]; from scipy.spatial import cKDTree
    t=cKDTree(np.concatenate([q[:-1]+(q[1:]-q[:-1])*w for w in(0,.25,.5,.75)])); ed=lambda x,z:t.query(np.c_[x.ravel(),z.ravel()])[0].reshape(x.shape); dt=up(lambda x_,y_:F.tear_front(1.21-x_,y_-.22,ed(1.21-x_,y_-.22)),g); k=np.clip(.80+.25*ss(.2,1.2,z)+.25*(g.n(.5,3)-.5),0,1); wreckpaint(g,k,z,x+4.,dt,z,ss(.9,2.2,z)); return g,N*A([1,1,0])
JOBS={'nose':{f'nose{i}':(nose_side,i) for i in(0,1)},'nosef':{'nosef':(nose_front,)},'ext':{f'side{h}':(ext_side,h) for h in(0,1)},'ext2':{'front':(ext_front,),'end':(ext_front,True),**{f'door{i}':(ext_door,i) for i in range(4)},**{f'doorin{i}':(ext_door,i,True) for i in range(2)}},'int':{f'wall{k}':(int_wall,k) for k in range(2)},'floor':{'floor0':(floor_,0),'ceil':(int_ceil,)}}
def job(q):
    global rng; at,nm=q; rng=np.random.default_rng(abs(hash_(nm))); f,*a=JOBS[at][nm]; r=f(*a); g,ex=r if isinstance(r,tuple) else (r,None); return at,nm,{k:getattr(g,k).astype(np.float16) for k in('c','r','m','h','ao')},g.ppm,None if ex is None else ex.astype(np.float16)
def hash_(s): return sum((i+3)*ord(c)*131 for i,c in enumerate(s))
class G2: normal=Reg.normal
def atlases(names,only=None):
    from multiprocessing import get_context
    qs=[(a,n) for a in names for n in JOBS[a]]; qs.sort(key=lambda q:-LR[q[1]][3]*LR[q[1]][4]); at={}; left={a:len(JOBS[a]) for a in names}
    with get_context('spawn').Pool(2) as P:
        for a,n,d,ppm,ex in P.imap_unordered(job,qs):
            g=G2(); g.ppm=ppm; [setattr(g,k,v.astype(f32)) for k,v in d.items()]; g.H,g.W=g.r.shape; at.setdefault(a,Atlas(a)).put(n,g,None if ex is None else ex.astype(f32)); left[a]-=1
            if not left[a]: at.pop(a).save()
if __name__=='__main__':
    ks=sys.argv[1:] or ['tiles','trim','glass','seat','dec','ext','ext2','int','floor']; big=[k for k in ks if k in JOBS]
    for k in ks:
        if k not in big: rng=np.random.default_rng(5); dict(dec=dec,seat=seat,trim=trim,glass=glass,tiles=tiles)[k]()
    if big: atlases(big)
