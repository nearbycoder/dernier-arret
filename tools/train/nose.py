"""Car B's crushed nose: kinked sheet (mesh split exactly on the fold lines), ragged torn front edge with curled teeth and strips, exposed frame.
Everything happens on top of wreck.deform(), which stays untouched: collision, nav and the lightmap bake were made with it."""
import numpy as np, math, os
from meshlib import *
import nosefield as F
from layout import uv as LU, R as LR, SIZE
from car import ycab, xofz, edged, RC, PROF, PS, STOP
A=np.array; sst=F.sst; Y0=F.Y0; DV='work/train/nose_vis.npz'
def inv(reg,uv): a,x,y,w,h,p=LR[reg]; S=SIZE[a]; return (uv[:,0]*S-x)/p, h-((1-uv[:,1])*S-y)/p
def ys_uv(Y,S):
    pos=S<=STOP; q=np.where(pos,S,2*STOP-S); a=np.stack(LU('nose0',Y-Y0,q),-1); b=np.stack(LU('nose1',1.86-(Y-Y0),q),-1); return np.where(pos[...,None],a,b)
def uv_ys(uv):
    r=uv[:,0]*SIZE['nose']>1024; u0,q0=inv('nose0',uv); u1,q1=inv('nose1',uv); return np.where(r,Y0+1.86-u1,Y0+u0),np.where(r,2*STOP-q1,q0)
# ---- kinematic crush, sharp-creased variant of wreck.simulate on a regular (Y,S) grid, bilinear lookup
def vis():
    import wreck
    p0=wreck.field(A([[0,7.,2.4]])); d=np.load(wreck.CACHE); ny,ns=150,200; ys=np.linspace(3.9,7.46,ny); D=d['D'].reshape(ny,ns,3); return ys,D
_V=None
def field_vis(Y,S):
    global _V
    if _V is None:
        ys,D=vis(); from scipy.ndimage import gaussian_filter
        L=np.stack([gaussian_filter(D[...,k],(5,7),mode='nearest') for k in range(3)],-1)   # keep the large shape, drop the soft waves: kinks replace them
        _V=(ys,.45*D+.55*L)
    ys,D=_V; ny,ns=D.shape[:2]; a=np.clip((Y-ys[0])/(ys[1]-ys[0]),0,ny-1.001); b=np.clip(S/(2*STOP)*(ns-1),0,ns-1.001); i,j=a.astype(int),b.astype(int); a,b=(a-i)[:,None],(b-j)[:,None]
    return D[i,j]*(1-a)*(1-b)+D[i+1,j]*a*(1-b)+D[i,j+1]*(1-a)*b+D[i+1,j+1]*a*b
# ---- mesh surgery
def weld(p,at):
    K=np.round(np.c_[p.v*2e4,p.uv*2e5]).astype(np.int64); _,f,i=np.unique(K,axis=0,return_index=True,return_inverse=True); i=i.ravel(); p.v,p.uv,p.m,at=p.v[f],p.uv[f],p.m[f],at[f]; t=i[p.t]; t=t[(t[:,0]!=t[:,1])&(t[:,1]!=t[:,2])&(t[:,0]!=t[:,2])]; p.t=t; return at
def cut(p,at,f):
    """conforming split of every triangle on f=0, keeping both sides"""
    f=np.where(np.abs(f)<.02,.02*np.where(f<0,-1,1),f); t=p.t; pos=f[t]>0; n=pos.sum(1); q=(n==1)|(n==2)
    if not q.any(): return at
    s=t[q]; ps=pos[q]; one=n[q]==1; k=np.where(one,np.argmax(ps,1),np.argmin(ps,1)); r=np.arange(len(s)); a,b,c=s[r,k],s[r,(k+1)%3],s[r,(k+2)%3]
    X=np.c_[p.v,p.uv,p.m,at]; o=len(X)
    def mid(i,j): w=(f[i]/(f[i]-f[j]))[:,None]; return X[i]+(X[j]-X[i])*w
    M=np.concatenate([X,mid(a,b),mid(a,c)]); ab=o+np.arange(len(s)); ac=ab+len(s); p.t=np.concatenate([t[~q],np.stack([a,ab,ac],1),np.stack([ab,b,c],1),np.stack([ab,c,ac],1)]); p.v,p.uv,p.m,at=M[:,:3],M[:,3:5],M[:,5:8],M[:,8:]; return weld(p,at)
def crease_split(p,q,k,fams=(0,1,3),kmin=.06):
    """q(p)->(a,b) fold coords; k(a,b)->fold strength"""
    a,b=q(p); at=np.stack(F.phases(a,b),1)
    for i in fams:
        lo,hi=int(np.floor(2*at[:,i].min())),int(np.ceil(2*at[:,i].max()))
        for l in range(lo,hi+1):
            f=2*at[:,i]-l; a,b=q(p); K=k(a,b); f=np.where(K>kmin*(3 if i==2 else 1),f,np.where(f<0,-1,1)*np.maximum(np.abs(f),.02)); T=(K[p.t]>kmin*(3 if i==2 else 1)).any(1)
            keep=p.t[~T]; p.t=p.t[T]; n=len(p.v)
            if not len(p.t): p.t=keep; continue
            old=(p.v,p.uv,p.m,at); z=Part(); z.v,z.uv,z.m,z.t=p.v,p.uv,p.m,p.t; z_at=cut(z,at,f)
            p.v,p.uv,p.m=np.r_[old[0],z.v],np.r_[old[1],z.uv],np.r_[old[2],z.m]; p.t=np.r_[keep,z.t+n]; at=weld(p,np.r_[old[3],z_at])
    return at
def compact(p): u,i=np.unique(p.t,return_inverse=True); p.v,p.uv,p.m=p.v[u],p.uv[u],p.m[u]; p.t=i.reshape(-1,3)
def newpart(p,t,mat): q=Part(); q.v,q.uv,q.m,q.t=p.v.copy(),p.uv.copy(),p.m.copy(),t; q.mat=mat; q.smooth=p.smooth; q.rigid=False; q.grp=p.grp; q.uvs=None; q.nose=None; compact(q); return q
def split_nose(c,p):
    """cut the shell at Y0; the front piece gets its own unrolled atlas"""
    f=p.v[:,1]-Y0; at=np.zeros((len(p.v),1))
    if p.v[:,1].max()<=Y0: return None
    for _ in range(1): cut(p,at,f)
    m=p.v[p.t][:,:,1].mean(1)>Y0; q=newpart(p,p.t[m],'nose'); p.t=p.t[~m]; compact(p)
    x,z=q.v[:,0],q.v[:,2]; zz=np.interp(PS,PS,PROF[:,1]); from scipy.spatial import cKDTree
    s=np.linspace(0,STOP,6000); T=cKDTree(np.c_[np.interp(s,PS,PROF[:,0]),np.interp(s,PS,PROF[:,1])]); S=s[T.query(np.c_[np.abs(x),z])[1]]; neg=x[q.t].mean(1).mean()<0; S=2*STOP-S if neg else S; q.uv=ys_uv(q.v[:,1],np.where(neg,np.maximum(S,STOP+1e-6),np.minimum(S,STOP))); q.smooth=16; c.parts.append(q); return q
# ---- final positions
def curl(n,d,a,s):
    w=np.clip(1-d/.17,0,1)**1.7; r=F.noise(a,0*a,2.1,s,3); r=np.where(r>0,.45*r,1.1*r); return n*(w*(-.012+.085*r))[:,None]
def pos_skin(p):
    import wreck
    Y,S=uv_ys(p.uv); x,z,nx,nz=F.skin(S); P=np.stack([x,Y,z],1); o=p.v-P; k=F.kskin(Y,S); b=sst(Y0,Y0+.45,Y)[:,None]; fs=wreck.field(P); D=wreck.deform(P,F=fs*(1-b)+field_vis(Y,S)*b); N=np.stack([nx,.0*nx,nz],1); d=np.maximum(F.tear_skin(Y,S),0)
    V=D+o+N*(F.kink(Y,S)*k)[:,None]+curl(N,d,S,51)*(k>.02)[:,None]; V[:,1]+=k*.5*F.kink(Y+3.1,S+1.7); return V+N*p.off if hasattr(p,'off') else V
def pos_front(p):
    import wreck
    x,z=fxz(p.uv); D=wreck.deform(p.v); k=.45+.55*sst(.2,.9,z); d=np.maximum(F.tear_front(x,z,edged(np.c_[x,z])),0); N=np.tile(A([0,1.,0]),(len(x),1)); e=sst(.16,.02,edged(np.c_[x,z])); K=F.kink(z,x+4.)*k; V=D+N*(1.25*K)[:,None]+curl(N,d,x+z,52); V[:,0]+=np.sign(x)*e*K*.9; V[:,2]+=e*sst(1.9,2.3,z)*K*.8; return V
def fxz(uv): u,v=inv('nosef',uv); return 1.21-u,v-.22
# ---- thickness: raw edge band + rusty back sheet
def backed(c,p,near,mat='rust',th=.0028):
    """p already final-positioned lazily: build back+edge from the same uv so they follow every fold"""
    fn=p.nose; t=p.t; E=np.concatenate([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]); key=np.sort(E,1); u,i,n=np.unique(key,axis=0,return_inverse=True,return_counts=True); be=E[n[i.ravel()]==1]; be=be[near[be].all(1)&(p.d[be].max(1)<.03)]
    def vn(q,V):
        fnn=np.cross(V[t[:,1]]-V[t[:,0]],V[t[:,2]]-V[t[:,0]]); N=np.zeros_like(V)
        for k in range(3):
            for e in range(3): N[:,e]+=np.bincount(t[:,k],fnn[:,e],len(V))
        return nrm(N)
    tb=t[near[t].any(1)]; B=newpart(p,tb,mat); ids=np.unique(tb); full=p
    def bpos(q): V=fn(full); return (V-vn(q,V)*th)[ids]
    B.t=B.t[:,::-1]; B.nose=bpos; V0=p.v[ids]; B.uv=np.c_[V0[:,1]*1.,V0[:,0]*.7+V0[:,2]*.7]; B.m[:,0]=.2; c.parts.append(B)
    if len(be):
        a=be.ravel(); Q=Part(); m=len(be); Q.v=np.r_[p.v[a],p.v[a]]; Q.uv=np.r_[np.c_[np.arange(2*m)*.031,np.zeros(2*m)],np.c_[np.arange(2*m)*.031,np.full(2*m,.006)]]; Q.m=np.zeros((4*m,3)); Q.m[:,0]=.25; i=np.arange(m)*2; Q.t=np.r_[np.c_[i+1,i,i+2*m],np.c_[i+1,i+2*m,i+2*m+1]]; Q.mat='steel'; Q.smooth=10; Q.rigid=False; Q.grp=p.grp; Q.uvs=None
        def epos(q): V=fn(full); W=V-vn(q,V)*th; return np.r_[V[a],W[a]]
        Q.nose=epos; c.parts.append(Q)
# ---- the build
def build(c):
    import wreck
    for p in [q for q in c.parts if q.mat=='nose']:
        refine_part(p,lambda P:np.where(P[:,1]>6.2,.27,.40),it=4)
        q=lambda p:uv_ys(p.uv); crease_split(p,q,F.kskin); d=F.tear_skin(*uv_ys(p.uv)); refine_part(p,lambda P:np.where(P[:,1]>6.75,.172,9.),it=3); d=F.tear_skin(*uv_ys(p.uv)); wreck.clip(p,d); weld(p,np.zeros((len(p.v),1))); compact(p); p.nose=pos_skin; p.d=F.tear_skin(*uv_ys(p.uv)); Y,S=uv_ys(p.uv); p.m[:]=[.08,0,0]; backed(c,p,F.tear_skin(Y,S)<.17)
    for p in [q for q in c.parts if q.mat=='ext2' and q.grp=='exterior' and q.v[:,1].min()>7. and np.ptp(q.v[:,0])>2.]:
        x,z=p.v[:,0],p.v[:,2]; p.mat='nosef'; p.uv=np.stack(LU('nosef',1.21-x,z+.22),-1); p.smooth=16; g=lambda p:(fxz(p.uv)[1],fxz(p.uv)[0]+4.); crease_split(p,g,lambda a,b:.5+0*a); refine_part(p,lambda P:.15+0*P[:,0],it=2); T=lambda:F.tear_front(*fxz(p.uv),edged(np.c_[fxz(p.uv)])); wreck.clip(p,T()); weld(p,np.zeros((len(p.v),1))); compact(p); p.nose=pos_front; p.d=T(); p.m[:]=[.08,0,0]; backed(c,p,T()<.10)
    # ragged ceiling liner
    for p in c.parts:
        if p.mat=='floor' and p.v[:,2].min()>1.9 and p.v[:,1].max()>7: refine_part(p,lambda P:np.where(P[:,1]>6.3,.10,9.),it=4); wreck.clip(p,7.02-p.v[:,1]-.42*F.teeth(p.v[:,0]/2.4+.5,13,61)-.10*F.noise(p.v[:,0],p.v[:,1],4.,62)); compact(p); p.smooth=14; y=p.v[:,1]; p.v[:,2]-=.05*sst(6.5,7.,y)*(.6+.8*F.noise(p.v[:,0],y,3.,63))*(1-sst(.85,1.05,np.abs(p.v[:,0])))+.012*F.tri(p.v[:,0]*3.1+y*4.3)*sst(6.,6.6,y)
    frame(c); ribbons(c); hang(c)
CH=[(-.018,-.022),(.018,-.022),(.018,-.018),(-.013,-.018),(-.013,.018),(.018,.018),(.018,.022),(-.018,.022)]
def frame(c):
    """roof hoops, corner posts and stringers: bent, snapped, sticking out of the torn skin"""
    c.grp='exterior'; c.at(None,None); r=np.random.default_rng(3)
    def arc(y,s0,s1,off,seed,n=12):
        s=np.linspace(s0,s1,n); x,z,nx,nz=F.skin(s); j=np.random.default_rng(seed); w=np.interp(np.linspace(0,1,n),np.linspace(0,1,6),j.uniform(-.05,.05,6)); h=np.interp(np.linspace(0,1,n),np.linspace(0,1,7),j.uniform(-.05,.0,7)); return np.c_[x+nx*(off+h),y+w,z+nz*(off+h)]
    for y,s0,s1,k in((7.17,.35,STOP-.62,1),(7.13,STOP+.05,2*STOP-.3,2),(6.86,1.9,STOP+.35,3),(6.80,STOP+.55,2*STOP-1.9,4),(6.45,2.0,2*STOP-2.0,5)): 
        P=arc(y,s0,s1,-.052,k); 
        for e,sg in((0,1),(-1,-1)):
            if k<4: P[e]+=[0,r.uniform(.02,.12),-r.uniform(.03,.12)]
        c.sweep(P,CH,'burnt',up=(0,1,0),capsok=True,smooth=25)
    for i,S in enumerate(np.r_[np.linspace(.9,STOP*2-.9,15)]):
        x,z,nx,nz=F.skin(S); L=r.uniform(-.16,.09); y=np.linspace(5.9,float(F.yedge(S))+L,7); b=r.uniform(-.13,.01); t=np.clip((y-6.7)/.6,0,1)**2; P=np.c_[x-nx*.035+nx*b*t,y,z-nz*.035+nz*b*t+(0 if z<2.2 else -.02*t)]; w=.011; c.sweep(P,[(-w,-w),(w,-w),(w,w),(-w,w)],'burnt',up=(nx,0,nz),capsok=True)
RIB=[ # S, width, length, bend radius (sign = outwards), twist; mostly folded in and down, two short ones peel out
 (STOP-.66,.085,.40,-.20,.4),(STOP-.28,.05,.26,-.12,-.6),(STOP+.30,.10,.30,-.26,.25),(STOP+.98,.06,.34,-.15,.7),(1.62,.075,.34,-.18,-.4),(1.02,.05,.22,.20,.6),(2*STOP-1.52,.09,.40,.34,-.3),(2*STOP-1.0,.05,.26,-.14,.5)]
def ribbons(c):
    """long peeled strips of skin: true circular bends, painted outside, rusty inside"""
    c.grp='exterior'
    for i,(S,w,L,R_,tw) in enumerate(RIB):
        n=11; t=np.linspace(0,L,n); dS=np.linspace(-.5,.5,3)[None]*w*(1-(t/L)**2.2)[:,None]+.03*np.sin(t*9+i)[:,None]; back=.0; lo,hi=6.4,float(F.yedge(S)); yy=np.linspace(lo,hi,300); dd=F.tear_skin(yy,np.full(300,S)); b=yy[dd>.05].max() if (dd>.05).any() else 6.6
        Y=np.full(n,b-.03); K=np.abs(R_); th=t/K*np.clip(t/L*1.6,.15,1.); q=np.concatenate([[0],np.cumsum(np.diff(t)*np.sin((th[1:]+th[:-1])/2))]); a=np.concatenate([[0],np.cumsum(np.diff(t)*np.cos((th[1:]+th[:-1])/2))])
        Sg=S+dS; Yb=np.broadcast_to(Y[:,None],Sg.shape); x,z,nx,nz=F.skin(Sg.ravel()); base=ys_uv(np.minimum((Yb+t[:,None]*.6).ravel(),7.48),Sg.ravel()); of=(q[:,None]*np.sign(R_)+dS*np.tanh(tw*t[:,None]*4)*.8).ravel(); al=np.broadcast_to(a[:,None],Sg.shape).ravel()
        for sg,mat in((1,'nose'),(-1,'rust')):
            m=n*3; ii=np.arange(m).reshape(n,3); T=np.concatenate([np.stack([ii[:-1,:-1],ii[1:,:-1],ii[1:,1:]],-1).reshape(-1,3),np.stack([ii[:-1,:-1],ii[1:,1:],ii[:-1,1:]],-1).reshape(-1,3)])
            V=np.stack([x,Yb.ravel(),z],1); p=c.add(V,T,mat,uv=base if sg>0 else np.c_[V[:,1]+al,Sg.ravel()],smooth=30,dirv=lambda q:np.c_[q[:,0],0*q[:,0],q[:,2]-1.1]*sg,masks=np.tile([.08,0,0],(m,1)))
            def pos(p,x=x,z=z,nx=nx,nz=nz,Yb=Yb,Sg=Sg,of=of,al=al,sg=sg):
                import wreck; P=np.stack([x,Yb.ravel(),z],1); D=wreck.deform(P,F=field_vis(P[:,1],Sg.ravel())); N=np.stack([nx,0*nx,nz],1); return D+N*(F.kink(P[:,1],Sg.ravel())*F.kskin(P[:,1],Sg.ravel())+of+(.0015 if sg>0 else -.0012))[:,None]+al[:,None]*A([0,1.,0])-A([0,0,.10])*(al**2)[:,None]/L*1.6
            p.nose=pos
def hang(c):
    """glass wool, looms and window rubber left hanging in the mouth (kept above 1.95 m over the aisle)"""
    r=np.random.default_rng(12); c.grp='exterior'
    for i,x0 in enumerate((-.82,-.55,-.2,.12,.42,.78,.6,-.35)):
        w,l=r.uniform(.20,.38),r.uniform(.25,.42); side=abs(x0)>.6; dr=r.uniform(.25,.45) if side else r.uniform(.06,.15); u=np.linspace(0,1,8); v=np.linspace(0,1,7); U,V=np.meshgrid(u,v,indexing='ij'); X=x0+w*(U-.5)*(1-.35*V)+.03*np.sin(V*6+i); Y=6.98+.16*V+l*(V-1)*.9; Zt=2.27-.10*np.abs(X)**2; ed=np.minimum(np.minimum(U,1-U)*4,(1-V)*3); T=.034*np.clip(ed,0,1)**.5+.002; Z=Zt-dr*V**2.5*(.7+.6*F.noise(X,Y,3.,i)); Z=np.where(np.abs(X)<.6,np.maximum(Z,2.02),Z)
        for sg in(1,-1): P=np.stack([X,Y,Z+sg*T+.018*F.noise(X,Y,9.,40+i)],-1); c.grid(P,'insul',uv=np.stack([U*w*2,V*l*2],-1),dirv=(0,0,sg),smooth=70)
    for i,(x,y,L,rad) in enumerate(((-.74,7.08,.95,.007),(-.68,7.0,.62,.0045),(.70,7.1,1.05,.009),(.80,6.95,.7,.005),(.64,7.12,.45,.004),(-.25,7.08,.24,.006),(.22,7.0,.20,.004),(-.9,7.15,1.2,.006))):
        s=np.linspace(0,1,9)[:,None]; P=A([x,y,2.24])+s*A([r.uniform(-.06,.06),r.uniform(-.02,.10),-L])+.035*np.sin(s*r.uniform(4,8)+i)*s*A([.8,.8,0]); c.tube(P,rad,['cable','rubber'][i%3==0],n=5)
        c.tube([P[-1],P[-1]+[.004,.003,-.03]],rad*.45,'copper',n=4)
    a=np.linspace(0,1,14)[:,None]; P=A([-.72,7.05,2.2])*(1-a)+A([.68,7.1,2.21])*a-A([0,0,.18])*4*a*(1-a)*.95; c.tube(P,.008,'cable',n=5)
    # windscreen rubber: torn out of its groove, sagging down both sides
    for sg,L in((1,.95),(-1,.55)):
        t=np.linspace(0,1,14); P=np.c_[sg*(.66+.16*np.sin(t*2.6)-.05*t),7.30+.10*np.sin(t*3.1)+.05*t,2.02-L*t+.05*np.sin(t*9)*t]; c.sweep(P,[(-.013,-.008),(.013,-.008),(.013,.004),(.004,.008),(-.013,.006)],'rubber',up=(0,1,0),capsok=True)
def soot(c):
    for p in c.parts:
        if p.grp in('exterior','interior','glass') and p.mat not in('nose','nosef'):
            k=sst(5.3,6.9,p.v[:,1]); hi=.65+.35*sst(.4,2.,p.v[:,2]); p.m[:,0]=np.maximum(p.m[:,0],.95*k*hi)
            if p.mat=='floor' and p.v[:,2].min()>1.6: p.m[:,0]=np.maximum(p.m[:,0],sst(6.0,6.8,p.v[:,1]))
            if p.mat=='grp' and p.v[:,1].min()>6.2: p.mat='grp_burnt'
            if p.mat=='rust' and p.v[:,1].min()>5.6: p.mat='burnt'
            if p.mat=='burnt': p.m[:,0]=.25
            if p.mat in('ext2','ext','steel'): p.m[:,2]=np.maximum(p.m[:,2],.62*k)
# ---- triangle diet: what the player cannot see
def cull(c):
    out=[]
    for p in c.parts:
        e=np.ptp(p.v,axis=0); m=p.v.mean(0)
        if p.mat=='steel' and e.max()<.02: continue                                                    # screw heads
        if p.grp=='exterior' and p.mat=='rubber' and abs(m[1]-7.03)<.1 and e[2]<1.: p.t=p.t[F.noise(p.v[p.t].mean(1)[:,1],p.v[p.t].mean(1)[:,2],1.2,77)>-.1]; compact(p)
        if len(p.t): out.append(p)
    c.parts=out
