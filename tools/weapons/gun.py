"""gun.py [keys] — hero pass on the source gun maps: 1K → 2K, engraving replaced, edge wear on convex mesh edges, carry scratches, fingerprints/oil, dust in cavities, micro normal.
→ work/weapons/up/<key>_gun_{alb,mr,nrm}.png"""
import sys,os; sys.path.insert(0,os.path.dirname(__file__)); import numpy as np; from PIL import Image,ImageDraw,ImageFont,ImageFilter
from scipy.ndimage import gaussian_filter as gf,distance_transform_edt as edt; from scipy.spatial import cKDTree
import build; from build import *; from rast import *
SZ=2048; ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1)); mix=lambda a,b,t:a+(b-a)*t
def noise(px,seed,oct=3,gain=.55,asp=(1,1)):
    o=np.zeros((SZ,SZ),np.float32); a=1.; r=np.random.default_rng(seed)
    for k in range(oct):
        g=(min(SZ,max(4,int(SZ*2**k/px/asp[1]))),min(SZ,max(4,int(SZ*2**k/px/asp[0])))); q=np.pad(r.standard_normal(g).astype(np.float32),((0,2),(0,2)),mode='wrap'); f=lambda n:(lambda p:(p.astype(int),(lambda t:t*t*(3-2*t))(p-np.floor(p))))(np.linspace(0,n,SZ,endpoint=False,dtype=np.float32)); (iy,fy),(ix,fx)=f(g[0]),f(g[1]); fy=fy[:,None]; t=q[iy]*(1-fy)+q[iy+1]*fy; o+=a*(t[:,ix]*(1-fx)+t[:,ix+1]*fx); a*=gain
    return o/o.std()
def run(k):
    s=Src(k); g=s.g; g.W0=g.world(0); gs=.0076 if k=='pB' else S; P=[];N=[];U=[];F=[];n=0
    for i,nd in enumerate(g.nodes):
        if 'mesh' in nd and 'skin' not in nd:
            for p in g.j['meshes'][nd['mesh']]['primitives']:
                A=p['attributes']; M=g.W0[i]; q=g.acc(A['POSITION'])@M[:3,:3].T+M[:3,3]; m=g.acc(A['NORMAL'])@M[:3,:3].T; I=g.acc(p['indices']).ravel().astype(int).reshape(-1,3); P.append(q);N.append(m);U.append(g.acc(A['TEXCOORD_0']));F.append(I+n); n+=len(q)
    P,N,U,F=[np.concatenate(x) for x in(P,N,U,F)]; P=P*gs*1000; N=nrmv(N)     # mm
    w=np.unique(P.round(2),axis=0,return_inverse=True)[1].ravel(); G=w[F]; Pw=np.zeros((w.max()+1,3)); Pw[w]=P; fn=nrmv(np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]])); fc=P[F].mean(1)
    E=np.sort(np.stack([G,np.roll(G,-1,1)],-1).reshape(-1,2),1); fi=np.repeat(np.arange(len(F)),3); o=np.lexsort((E[:,1],E[:,0])); E,fi=E[o],fi[o]; pr=np.nonzero((E[1:]==E[:-1]).all(1))[0]; a,b=fi[pr],fi[pr+1]; cx=(fn[a]*(fc[b]-fc[a])).sum(1)<-.01; sharp=((fn[a]*fn[b]).sum(1)<np.cos(np.radians(24)))&cx; e=E[pr][sharp]
    T=[]
    for i,j in e: l=np.linalg.norm(Pw[i]-Pw[j]); c=max(2,int(l/.35)); t=(np.arange(c)/c)[:,None]; T.append(Pw[i]+(Pw[j]-Pw[i])*t)
    T=np.concatenate(T); id,u,v,_=rast(np.c_[U*SZ,np.zeros(len(U))],F,SZ,SZ); cov=id>=0; X=interp(P.astype(np.float32),F,id,u,v); d=np.full((SZ,SZ),9.,np.float32); d[cov]=cKDTree(T).query(X[cov],distance_upper_bound=4.,workers=2)[0]; d=np.minimum(d,9); ix=edt(~cov,return_distances=False,return_indices=True); d=d[ix[0],ix[1]]
    up=lambda t:np.asarray(Image.open(f'work/weapons/tex/{k}_gun_{t}.png').convert('RGB').resize((SZ,SZ),Image.LANCZOS),np.float32)/255
    A,MR,NR=up('alb'),up('mr'),up('nrm')*2-1; AO,R,Me=[MR[...,i].copy() for i in range(3)]; eng=np.zeros((SZ,SZ),np.float32)
    if k=='pB': # third-party marking on the slide → our own fictional one
        q=SZ//1024; y0,y1,x0,x1=480*q,510*q,120*q,300*q
        for Z in(A,NR): Z[y0:y1,x0:x1]=Z[y0-32*q:y1-32*q,x0:x1]
        for Z in(AO,R,Me): Z[y0:y1,x0:x1]=Z[y0-32*q:y1-32*q,x0:x1]
        im=Image.new('L',(x1-x0,y1-y0)); dr=ImageDraw.Draw(im); dr.text(((x1-x0)/2,(y1-y0)/2),'P-15   CAL. 9 mm',font=ImageFont.truetype('/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf',15*q),fill=255,anchor='mm'); eng[y0:y1,x0:x1]=np.asarray(im.transpose(Image.FLIP_LEFT_RIGHT).filter(ImageFilter.GaussianBlur(.7)),np.float32)/255
    sd=sum(map(ord,k)); n0,n1,n2,n3=noise(700,sd),noise(160,sd+1),noise(34,sd+2),noise(5,sd+3,2); lin=A**2.2; lum=lin.mean(-1)
    skip=ss(.10,.2,lin.max(-1)-lin.min(-1))+ss(.35,.5,lum)       # brass / shells / tips keep their own finish
    metal=ss(.35,.7,Me); wz=.42+.32*np.clip(n1+.6*n0,-1,1.6); edge=ss(1.,.25,d/np.maximum(.12,wz+.16*n2))*ss(-1.3,.3,n1+.6*n0+.3*n2); halo=ss(2.8,.4,d+.4*n2)*.35
    rng=np.random.default_rng(sd); im=Image.new('L',(SZ,SZ)); dr=ImageDraw.Draw(im)
    for _ in range(1500): x,y=rng.uniform(0,SZ,2); t=rng.choice([0,np.pi/2])+rng.normal(0,.35); l=min(150,rng.exponential(22)); c=rng.normal(0,.1); q=[(x+l*z*np.cos(t+c*z),y+l*z*np.sin(t+c*z)) for z in np.linspace(0,1,5)]; dr.line(q,fill=int(rng.uniform(40,210)),width=1)
    scr=np.asarray(im.filter(ImageFilter.GaussianBlur(.5)),np.float32)/255*ss(-1.,.9,n1+n0*.5)
    fp=Image.new('L',(SZ,SZ)); arr=np.zeros((SZ,SZ),np.float32); yy,xx=np.mgrid[-60:60,-46:46].astype(np.float32)
    for _ in range(46): # skin/glove oil prints: whorled ridges, 0.45 mm pitch
        x,y=rng.integers(60,SZ-60,2); a=rng.uniform(0,6.28); X_,Y_=xx*np.cos(a)-yy*np.sin(a),xx*np.sin(a)+yy*np.cos(a); r=np.hypot(X_,Y_*.72-6)+2.2*np.sin(X_*.07+Y_*.05); rid=.5+.5*np.sin(r*1.25); mk=ss(1,.65,np.hypot(X_/40,Y_/54))*rng.uniform(.35,1); arr[y-60:y+60,x-46:x+46]=np.maximum(arr[y-60:y+60,x-46:x+46],mk*(.35+.65*rid))
    k1=(1-np.clip(skip,0,1)); steel=np.where(metal[...,None]>.3,np.array([.40,.385,.365]),np.array([.115,.112,.107])); lin=lin*(1+.10*n1+.05*n2)[...,None]
    lin=mix(lin,lin*1.6+.012,(halo*k1)[...,None]); lin=mix(lin,steel*(1+.08*n3[...,None]),(edge*k1*.85)[...,None]); lin=mix(lin,lin*1.7+.03*metal[...,None]+.012,(scr*k1*.75)[...,None]); Me=np.where(metal>.3,mix(Me,1.,edge*k1),Me); R=mix(R,np.where(metal>.3,.33,.5),edge*k1*.8); R=R+.05*n1+.035*n2-.06*halo-.10*scr
    cav=np.clip(1-AO,0,1); dust=np.clip(.55*cav+.16*ss(0,1.6,n0+.5*n1),0,.6)*ss(-1.6,1.,n2+.5*n3); lin=mix(lin,np.array([.15,.135,.115]),(dust*.42)[...,None]); R=mix(R,.88,dust*.7); Me*=1-.6*dust; pr_=arr*ss(-.5,.8,n1)*(R<.75); R=R-.13*pr_; lin*=(1-.10*pr_)[...,None]; lin*=(1-.45*eng)[...,None]; R=R+.2*eng
    h=.012*n3*(1-.5*edge)+.03*n2*(metal<.3)-.10*scr-.55*eng; gx=(np.roll(h,-1,1)-np.roll(h,1,1))*.5*3; gy=(np.roll(h,-1,0)-np.roll(h,1,0))*.5*3; z=np.maximum(.25,NR[...,2]); nn=nrmv(np.stack([NR[...,0]/z-gx,NR[...,1]/z+gy,np.ones_like(z)],-1))
    q=lambda x,t:Image.fromarray((np.clip(x,0,1)*255+.5).astype(np.uint8)).save(f'work/weapons/up/{k}_gun_{t}.png',compress_level=1); os.makedirs('work/weapons/up',exist_ok=True); q(np.maximum(lin,.002)**(1/2.2),'alb'); q(np.stack([AO,np.clip(R,.18,1),Me],-1),'mr'); q(nn*.5+.5,'nrm'); print(k,'convex edges',len(e),flush=True)
if __name__=='__main__': [run(k) for k in(sys.argv[1:] or['pB','sA','mB','rA'])]
