"""What people left behind: tempered-glass crumble and shards, newspapers, bags, a bottle, cans. Origin = car local (cab +y)."""
import numpy as np, math, os
from meshlib import *
from layout import uv as LU
U_=lambda P:P
def crumbs(c,x,y,sx,sy,n,z=0.,seed=0,big=.25):
    """dice of tempered glass + a few long slivers"""
    r=np.random.default_rng(seed); g=c.grp; c.grp='glass'; V=[];T=[]; B=[(0,1,2),(0,2,3),(4,6,5),(4,7,6),(0,4,5),(0,5,1),(1,5,6),(1,6,2),(2,6,7),(2,7,3),(3,7,4),(3,4,0)]
    for i in range(n):
        px,py=x+r.normal(0,sx),y+r.normal(0,sy)
        if abs(px)>1.08: continue
        s=r.uniform(.004,.009) if r.random()>big*.3 else r.uniform(.015,.045); a=r.uniform(0,6.28); q=A([(-1,-1),(1,-1),(1,1),(-1,1)])*[s,s*r.uniform(.35,1.)]*(1+r.uniform(-.35,.35,(4,2))); q=q@A([[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]]); t=.005; tl=r.normal(0,.15,2); zz=z+.0015+abs(q@tl).max()
        b=np.c_[q+[px,py],zz+q@tl]; o=len(V)*1; V+=[*b,*(b+[0,0,t])]; T+=[(o+k[0],o+k[1],o+k[2]) for k in B]
    if V: c.add(A(V),np.array(T)[:,::-1] if 0 else A(T),'glass_edge',smooth=10)
    c.grp=g
    p=c.parts[-1]; vv=p.v[p.t]; 
def fix_out(c,k0):
    """orient each disconnected dice outward (12 tris each)"""
    for p in c.parts[k0:]:
        if p.mat!='glass_edge' or len(p.t)%12: continue
        T=p.t.reshape(-1,12,3); V=p.v[T]; ce=V.reshape(len(T),-1,3).mean(1); fn=np.cross(V[:,:,1]-V[:,:,0],V[:,:,2]-V[:,:,0]); s=(fn*(V.mean(2)-ce[:,None])).sum(-1)<0; T=np.where(s[...,None],T[...,::-1],T); p.t=T.reshape(-1,3)
def paper(c,x,y,rot,z=.004,seed=0,crumple=.02,reg='news',sc=1.):
    r=np.random.default_rng(seed); u=np.linspace(0,1,11); U,V=np.meshgrid(u,u,indexing='ij'); w,h=.38*sc,.28*sc; P=np.stack([(U-.5)*w,(V-.5)*h,0*U],-1); f=r.uniform(3,7,4); Z=crumple*(np.sin(U*f[0]+V*f[1]+r.uniform(0,6))*.5+np.abs(np.sin(U*f[2]*1.5-V*f[3]))*.7)+.10*crumple/.02*np.clip(U-.8,0,1)**1.4*r.uniform(0,.9)+.06*np.clip(.18-V,0,1)*r.uniform(0,2); P[...,2]=Z-Z.min(); a=math.radians(rot); R=A([[math.cos(a),-math.sin(a),0],[math.sin(a),math.cos(a),0],[0,0,1]]); P=P@R.T+[x,y,z]; from layout import R as LR; rr=LR[reg]
    c.grid(P,'paper',uv=np.stack(LU(reg,U*rr[3],V*rr[4]),-1),dirv=(0,0,1),smooth=60)
_BAG={}
def bag(c,k,x,y,z,rot,h,tip=0.,roll=0.):
    if k not in _BAG: _BAG[k]=dict(np.load(f'work/train/{k}.npz'))
    b=_BAG[k]; v=b['v']*h; R=rotm((0,0,1),rot)@rotm((1,0,0),tip)@rotm((0,1,0),roll); v=v@R.T; v[:,2]-=v[:,2].min(); c.add(v+[x,y,z],b['t'],k,uv=b['uv'],smooth=70,masks=np.tile([.35,0,.1],(len(v),1)),rigid=True)
def bottle(c,x,y,rot,z=0.):
    a=math.radians(rot); c.lathe([(0,.0),(.030,.0),(.034,.006),(.034,.17),(.028,.20),(.014,.235),(.0125,.285),(.0155,.287),(.0155,.30),(.011,.30),(.010,.24)],'bottle',(x,y,z+.034),(math.cos(a),math.sin(a),0),18)
def can(c,x,y,rot,z=0.):
    a=math.radians(rot); c.lathe([(0,.004),(.022,.004),(.026,.0),(.0325,.010),(.0325,.105),(.027,.114),(.025,.111),(0,.109)],'can',(x,y,z+.0325),(math.cos(a),math.sin(a),0),18)
def dress(c):
    r=np.random.default_rng(77); c.grp='interior'; k0=len(c.parts); W=c.wreck
    for w in c.info['windows']:
        if w['state'] in('broken','shards'): crumbs(c,w['side']*.82,w['y'],.20,.40,70 if not W else 22,seed=int(r.integers(9e6))); crumbs(c,w['side']*.85,w['y'],.08,.35,14,z=.432,seed=int(r.integers(9e6)))
    if W: [crumbs(c,r.uniform(-.7,.7),r.uniform(-6.5,6.2),0.3,.5,24,seed=i) for i in range(7)]
    else: crumbs(c,-.45,6.35,.16,.2,60,seed=5); crumbs(c,.2,-7.0,.3,.2,40,seed=6)
    fix_out(c,k0)
    N=[(.12,.85,20,.018),(-.35,-1.55,115,.03),(.55,2.35,-35,.02),(-.5,4.75,70,.02),(.3,-4.4,160,.012),(-.1,-6.2,40,.03),(.62,-2.2,8,.035)]
    for i,(x,y,a,q) in enumerate(N): paper(c,x,y,a,seed=i,crumple=q*(1.5 if W else 1),reg='news' if i%3 else 'poster0',sc=1 if i%3 else .55)
    if not W: paper(c,.78,-3.62,95,z=.47,seed=21,crumple=.012); paper(c,-.80,-4.3,80,z=.47,seed=22,crumple=.02)
    if os.path.exists('work/train/bag1.npz'):
        if not W: bag(c,'bag1',-.80,3.45,.448,200,.40,-8); bag(c,'bag2',.66,-.95,.0,35,.27); bag(c,'bag2',-.74,-5.35,.0,250,.26,-78); bag(c,'bag1',.90,5.10,.0,80,.42,80,10)
        else: bag(c,'bag1',-.78,.35,.02,150,.42,75); bag(c,'bag2',.80,-1.6,.02,20,.27,-80)
    bottle(c,.66,-5.9,35); can(c,-.62,1.55,80); can(c,.72,3.0,200); bottle(c,-.93,-2.5,100)
