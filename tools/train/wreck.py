"""Damage for Car B: plastic crush simulation of the nose shell + analytic dents, torn sheets, ripped roof.
Everything works in car-local blender axes (nose at +y). deform(P) accepts any (n,3) array, so visuals and collision agree."""
import numpy as np, os, math
from meshlib import nrm, fillet, rotm
from scipy.spatial import cKDTree
A=np.array; CACHE='work/train/crush.npz'
sst=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def _n(P,k,s):
    r=np.random.default_rng(s); v=np.zeros(len(P))
    for i in range(5): d=nrm(r.normal(size=3))*k*(1.6**i); v+=np.sin(P@d+r.uniform(0,6.28))/1.45**i
    return v/2.4
def simulate():
    """Axial crush of a thin-walled tube, solved kinematically: a local shortening density e(y,s) is integrated along y, and the sheet keeps its length by
    folding sideways (slope = sqrt(1-(1-e)^2)) with a diamond (Yoshimura) phase around the perimeter, so creases land where real skins crease."""
    from car import PROF,PS,ycab,STOP
    ny,ns=150,200; y0,y1=3.9,7.46; ys=np.linspace(y0,y1,ny); ss=np.linspace(0,2*STOP,ns); dy=ys[1]-ys[0]; S,Y=np.meshgrid(ss,ys); q=np.where(S<=STOP,S,2*STOP-S); x=np.interp(q,PS,PROF[:,0]); z=np.interp(q,PS,PROF[:,1]); x=np.where(S<=STOP,x,-x); P=np.stack([x,Y,z],-1); F=P.reshape(-1,3)
    n1=_n(F*[1,.5,1],1.6,61).reshape(Y.shape); n2=_n(F,3.4,62).reshape(Y.shape); left=np.clip(.5-x/2.4,0,1); lowz=np.clip(1.2-z/2.4,.55,1.1); k=sst(4.5,7.0,Y+.5*(left-.5)+.25*n1); zone=(.5+.5*np.sin(Y*2*np.pi/1.05+2.2*n1+x*.9))**1.6
    e=np.clip(k*(.20+.24*left)*lowz*(.35+1.35*zone)*(1+.35*n2),0,.62); lam=.47+.17*n1+.07*n2; ph=np.cumsum(dy/np.clip(lam,.24,.8),0)+.5*np.abs(np.mod(S/.62+.35*n1,2)-1)*1.0+.42*n2+.25*n1; tri=np.tanh(np.sin(2*np.pi*ph)*3.2); th=np.sqrt(np.clip(1-(1-e)**2,0,1)); r=np.cumsum(tri*th*dy,0); r-=np.stack([np.convolve(np.pad(r[:,c],20,'edge'),np.ones(41)/41,'valid') for c in range(ns)],1)*.85; r+=k*(.095*n1+.06*n2+.015)
    r=np.clip(r,-.15,.17); Y2=y0+np.cumsum((1-e)*dy,0)-dy; nn=np.stack([np.gradient(z,axis=1),-np.gradient(x,axis=1)],-1); nn=nrm(nn); out=np.where((nn[...,0]*x+nn[...,1]*(z-1.1))<0,-1,1)[...,None]; nn=nn*out
    D=np.stack([nn[...,0]*r,Y2-Y+k*.10*n2,nn[...,1]*r],-1); D[:3]=0; D_=D.reshape(-1,3); np.savez(CACHE,p0=F,D=D_); print('crush: max',np.abs(D_).max(0).round(2),'nose y',Y2[-1].min().round(2),Y2[-1].max().round(2)); return F,D_
_T=None
def field(P):
    """shell displacement interpolated to any point; interior points inherit the nearest skin, damped by distance"""
    global _T
    if _T is None:
        if os.path.exists(CACHE): z=np.load(CACHE); p0,D=z['p0'],z['D']
        else: p0,D=simulate()
        _T=(cKDTree(p0),D)
    t,D=_T; d,i=t.query(P,k=5); w=1/(d+.012)**2; w/=w.sum(1,keepdims=True); o=(D[i]*w[...,None]).sum(1); near=np.exp(-(np.maximum(0,d[:,0]-.10)/.30)**2)[:,None]; g=sst(3.95,4.3,P[:,1])[:,None]
    ax=np.stack([o[:,0]*near[:,0],o[:,1],o[:,2]*near[:,0]],1); return ax*g
def deform(P,F=None):
    P=np.asarray(P,float); x,y,z=P[:,0],P[:,1],P[:,2]; ax=np.abs(x); aisle=np.clip((ax-.56)/.4,0,1); wall=sst(.75,1.1,ax); roof=sst(1.9,2.3,z); side=np.sign(x); fl=1-sst(.15,.8,z); core=(1-wall)*(1-roof)
    F=field(P) if F is None else F; k=sst(4.6,7.4,y)
    # floor pan shortens smoothly instead of folding: walkable
    Fy=F[:,1]*(1-fl)+fl*(-.55*k); dx=F[:,0]*(1-fl*.85)*np.maximum(wall,roof); dz=F[:,2]*(1-fl)*np.maximum(wall,roof)
    for (sd,cy,cz,ry,rz,d,s) in((1,-3.4,.9,1.5,1.0,.17,1),(-1,1.4,1.2,1.1,.9,.13,2),(1,3.2,.5,.9,.7,.10,3)):
        g=np.exp(-np.abs((y-cy)/ry)**2.4-np.abs((z-cz)/rz)**2.4)*(side==sd)*wall; dx=dx-sd*g*d*(1+.5*_n(P,3.2,s))
    dz=dz+roof*.045*np.sin(y*.9); dz=dz+fl*(.028*np.sin(y*2.1+x*.8)+.030*_n(P,1.1,5)*(.4+aisle)); t=np.radians(1.4)*np.sin(y/7.5*1.3)
    return np.stack([x+dx,y+Fy,z+dz+x*np.sin(t)*.6],1)
def part_deform(p):
    v=p.v
    if getattr(p,'nose',None): return p.nose(p)
    if not p.rigid: return deform(v)
    c=v.mean(0); e=.06; D=deform(A([c,c+[e,0,0],c+[0,e,0],c+[0,0,e]])); J=(D[1:]-D[0]).T/e; U,_,V=np.linalg.svd(J); R=U@np.diag([1,1,np.sign(np.linalg.det(U@V))])@V; return (v-c)@R.T+D[0]
FAC={'ext':1.05,'ext2':1.75,'roof':2.1,'dec':1.,'int':1.7,'floor':3.1,'glass':6.,'under':11.,'rubber':3.6,'steel':4.6,'rust':5.}
def refineL(P,f=1.): k=sst(4.4,5.8,P[:,1]); lo=.5 if f<2 else 2.4; return lo-(lo-min(.40,.112*f))*k**.7
# ---- tearing: smooth base hole + long teeth; the sheet is clipped exactly on the iso-line and the teeth curl
def teeth(a,n,s):
    """sharp triangular flaps around an angle/arclength coordinate"""
    r=np.random.default_rng(s); ph=np.sort(r.uniform(0,1,n)); am=r.uniform(.25,1.,n); w=r.uniform(.25,.55,n)/n*1.6; t=np.mod(a[:,None]-ph[None]+.5,1)-.5; return (am*np.clip(1-np.abs(t)/w,0,1)).max(1)
def h_roof(P): x,y=P[:,0]+.08,P[:,1]-2.05; return np.hypot(x/.68,y/1.40)-1+.10*_n(P*[1,1,0],3.,20), np.arctan2(x/.68,y/1.40)/6.2832
def h_flank(P): y,z=P[:,1]+3.35,P[:,2]-.80-.12*np.sin(P[:,1]*2.); return np.hypot(y/1.10,z/.17)-1+.16*_n(P,4.,31),np.arctan2(z/.17,y/1.10)/6.2832
def h_corner(P): y,z=P[:,1]-6.55-.16*np.sin(P[:,2]*3.1),P[:,2]-.75; return np.hypot(y/.11,z/.80)-1+.22*_n(P,6.,41),np.arctan2(z/.8,y/.11)/6.2832
def h_corner2(P): y,z=P[:,1]-5.0-.10*np.sin(P[:,2]*4),P[:,2]-1.95; return np.hypot(y/.62,z/.09)-1+.2*_n(P,5.,43),np.arctan2(z/.09,y/.62)/6.2832
def clip(p,d):
    v,t=p.v,p.t; D=d[t]; pos=D>0; n=pos.sum(1); T=[t[n==3]]; NV,NU,NM=[],[],[]; o=len(v)
    def cutv(i,j):
        nonlocal o
        q=(d[i]/(d[i]-d[j]))[:,None]; NV.append(v[i]+(v[j]-v[i])*q); NU.append(p.uv[i]+(p.uv[j]-p.uv[i])*q); NM.append(p.m[i]+(p.m[j]-p.m[i])*q); r=np.arange(o,o+len(i)); o+=len(i); return r
    for k in range(3):
        a,b,c=t[:,k],t[:,(k+1)%3],t[:,(k+2)%3]; q=(n==1)&pos[:,k]; ab,ac=cutv(a[q],b[q]),cutv(a[q],c[q]); T.append(np.stack([a[q],ab,ac],1)); q=(n==2)&~pos[:,k]; ba,ca=cutv(b[q],a[q]),cutv(c[q],a[q]); T.append(np.stack([ba,b[q],c[q]],1)); T.append(np.stack([ba,c[q],ca],1))
    p.v=np.concatenate([v,*NV]); p.uv=np.concatenate([p.uv,*NU]); p.m=np.concatenate([p.m,*NM]); p.t=np.concatenate(T); return np.concatenate([np.zeros(len(v)),np.ones(o-len(v))])
def tear(c,p,H,sel,curl,n,seed,grow=0.,amp=.42,L=.088,back='rust',lift=.34):
    """returns nothing; edits p and appends the raw-metal underside"""
    from meshlib import refine_part, Part
    refine_part(p,lambda q:np.where(np.abs(H(q)[0]-grow+.12)<.50,L,.7),it=7); b,a=H(p.v); m=sel(p.v); d=np.where(m,b-grow+amp*teeth(a,n,seed)+.05*_n(p.v,15.,seed+1),1.); 
    if (d>0).all(): return
    clip(p,d); b,a=H(p.v); m=sel(p.v)
    dep=sst(.42,-.55,b-grow)*m; near=sst(.9,.0,b-grow)*m; w=np.sin(a*n*6.28*1.0+seed)*.35+1.; p.v=p.v+curl(p.v,b)*(lift*dep**1.6*w+.035*near*_n(p.v,6.,seed+2))[:,None]; p.m[:,2]=np.maximum(p.m[:,2],near)
    f=p.t[(near[p.t]>.34).any(1)]
    if back and len(f):
        q=Part(); u,inv=np.unique(f,return_inverse=True); q.v=p.v[u].copy(); q.t=inv.reshape(-1,3)[:,::-1]; fn=np.cross(q.v[q.t[:,1]]-q.v[q.t[:,0]],q.v[q.t[:,2]]-q.v[q.t[:,0]]); N=np.zeros_like(q.v)
        for k in range(3):
            for e in range(3): N[:,e]+=np.bincount(q.t[:,k],fn[:,e],len(q.v))
        q.v+=nrm(N)*.0022; q.uv=np.stack([q.v[:,1],q.v[:,0]+q.v[:,2]],1); q.mat=back; q.m=p.m[u].copy(); q.smooth=p.smooth; q.rigid=False; q.grp=p.grp; q.uvs=None; c.parts.append(q)
def finish(c):
    Z=lambda v:np.zeros(len(v)); O=lambda v:np.ones(len(v))
    import nose; nose.cull(c)
    for p in list(c.parts):
        e=np.ptp(p.v,axis=0); x,z=p.v[:,0],p.v[:,2]
        if p.mat in('ext','roof') and p.v[:,1].max()>7.2: q=nose.split_nose(c,p); q is not None and q.v[:,0].max()<0 and q.mat=='nose' and tear(c,q,h_corner,lambda v:(v[:,2]<1.75)&(v[:,0]<-.9),lambda v,b:np.stack([-1.*O(v),.8*np.sign(v[:,1]-6.55),Z(v)],1),9,15,amp=.8,lift=.16); x,z=p.v[:,0],p.v[:,2]
        if e.max()<.42 or (p.grp=='under' and p.v[:,1].max()<4.5): p.rigid=True
        if p.mat=='roof' and z.max()>2.2 and e[1]>3: tear(c,p,h_roof,lambda v:v[:,2]>2.0,lambda v,b:np.stack([-(v[:,0]+.08)*.5,(v[:,1]-2.05)*-.12,-1.0*O(v)],1),11,3)
        elif p.mat=='floor' and z.min()>1.9: tear(c,p,h_roof,lambda v:v[:,2]>2.03,lambda v,b:np.stack([Z(v),Z(v),-1.25*O(v)],1),9,6,grow=-.18,lift=.26)
        elif p.mat=='ext' and x.min()>.9 and p.v[:,1].max()<1: tear(c,p,h_flank,lambda v:(v[:,2]<1.25)&(v[:,2]>.25),lambda v,b:np.stack([O(v),Z(v),-.7*np.sign(v[:,2]-.80)],1),13,12,amp=.7,lift=.22)
        elif p.mat=='ext' and x.min()>.9 and p.v[:,1].min()>3: tear(c,p,h_corner2,lambda v:v[:,2]>1.84,lambda v,b:np.stack([O(v),Z(v),-.8*O(v)],1),8,17,amp=.7,lift=.18)
    ripped(c); nose.build(c)
    from meshlib import refine_part
    for p in c.parts:
        if not p.rigid and p.mat not in('nose','nosef') and not getattr(p,'nose',None): f=FAC.get(p.mat,2.6); refine_part(p,lambda q,f=f:refineL(q,f),it=6)
        if p.mat in('floor','rust','insul','roof') and p.v[:,2].max()>2: v=p.v; q=(np.abs(v[:,0])<.62)&(v[:,2]<2.02)&(v[:,2]>1.3)&(np.abs(v[:,1]-2.1)<1.9); v[q,2]=2.02-(2.02-v[q,2])*.12
    nose.soot(c); return c.finish(deform=part_deform)
def ripped(c):
    """exposed structure inside the rips: hoops, stringers, glass-wool blankets, dangling looms"""
    from car import PROF,PS,STOP,xofz,CE
    r=np.random.default_rng(8); c.grp='interior'; c.at(None,None)
    for y in(.95,1.55,2.15,2.75,3.35):
        q=PROF[122::5]*[.965,.985]; q=np.r_[q,q[::-1][1:]*[-1,1]]; sag=.10*math.exp(-((y-2.1)/.6)**2); path=np.c_[q[:,0],np.full(len(q),y)+.04*np.sin(q[:,0]*3+y*5),q[:,1]-sag*np.clip(1-np.abs(q[:,0]),0,1)]; c.sweep(path,[(-.018,-.02),(.018,-.02),(.018,.02),(.013,.02),(.013,-.015),(-.013,-.015),(-.013,.02),(-.018,.02)],'rust',up=(0,1,0),capsok=True)
    for x in(-.72,-.3,.18,.6):
        z=float(np.interp(abs(x),PROF[::-1,0],PROF[::-1,1]))-.05; yy=np.linspace(.6,3.6,12); path=np.c_[np.full(12,x)+.03*np.sin(yy*3),yy,z-.07*np.exp(-((yy-2.1)/.6)**2)*(1.3 if x<.3 else .3)]; c.sweep(path,[(-.015,-.012),(.015,-.012),(.015,.012),(-.015,.012)],'rust',up=(0,0,1),capsok=True)
    for i in range(9): # blankets of glass wool, sagging
        x0,y0,w,l=r.uniform(-.75,.45),r.uniform(1.0,2.9),r.uniform(.25,.45),r.uniform(.3,.6); drop=r.uniform(.05,.34) if i<6 else .02; u=np.linspace(0,1,12); v=np.linspace(0,1,10); U,V=np.meshgrid(u,v,indexing='ij'); X=x0+w*(U-.5)+.03*np.sin(V*7+i); Y=y0+l*(V-.5); Z=2.31-drop*V**2.2-.07*(U-.5)**2*4*.5; P=np.stack([X,Y,Z],-1); N=_n(P.reshape(-1,3),16,i).reshape(U.shape); N2=_n(P.reshape(-1,3),45,i+40).reshape(U.shape); T=.035*np.minimum(1,np.minimum(np.minimum(U,1-U),np.minimum(V,1-V))/.12)**.5
        for sg in(1,-1): Q=P.copy(); Q[...,2]+=sg*T+.022*N+.010*N2; c.grid(Q,'insul',uv=np.stack([U*w*2,V*l*2],-1),dirv=(0,0,sg),smooth=80)
    for i in range(16): # cable looms
        a=A([r.uniform(-.7,.6),r.uniform(1.0,3.3),2.27]); mat=['cable','cable','rubber','cable'][i%4]; rad=[.004,.0065,.010,.003][i%4]
        if i<7: b=a+[r.uniform(-.25,.25),r.uniform(.4,1.2)*r.choice([-1,1]),0]; s=np.linspace(0,1,16)[:,None]; sg=r.uniform(.12,.30); P=a*(1-s)+b*s-A([0,0,1])*sg*4*s*(1-s)+.012*np.sin(s*9+i)
        else:
            L=r.uniform(.2,.62) if abs(a[0])<.5 else r.uniform(.4,1.0); s=np.linspace(0,1,14)[:,None]; P=a+s*A([r.uniform(-.12,.12),r.uniform(-.12,.12),-L])+.03*np.sin(s*r.uniform(4,8)+i)*s*A([1,.6,0])
        c.tube(P,rad,mat,n=6)
        if i>=7 and i%2: c.tube([P[-1],P[-1]+[.004,.002,-.03]],rad*.45,'copper',n=5)
    # ribs behind the flank gash
    for y in(-4.2,-3.7,-3.2,-2.7): zz=np.linspace(.35,1.2,6); c.sweep(np.c_[xofz(zz)-.045,np.full(6,y),zz],[(-.02,-.02),(.02,-.02),(.02,.02),(-.02,.02)],'rust',up=(1,0,0),capsok=True)
    from layout import uv as LU
    for (x,y,w,l,ang,sd) in((-.80,-1.15,.50,1.15,62,-1),(.82,4.35,.46,1.0,70,1),(.80,-.2,.44,.8,48,1),(-.82,5.0,.42,.9,75,-1)): # ceiling sheets hinged at the cantrail
        u=np.linspace(0,1,9); v=np.linspace(-1,1,11); U,V=np.meshgrid(u,v,indexing='ij'); a=np.radians(ang*(1-.35*U)); X=x-sd*(w*U*np.cos(a)-.18); Zz=2.12-w*U*np.sin(a)*1.25+.025*np.sin(V*4+x)*U; Y=y+V*l/2+.04*U*np.sin(V*3); P=np.stack([X,Y,Zz],-1); UV=np.stack(LU('ceil',np.abs(V)*l*.5+.3,.45+U*w),-1); c.grid(P,'floor',uv=UV,dirv=(sd*.3,0,-1)); c.grid(P+[sd*.002,0,.003],'rust',dirv=(-sd*.3,0,1))
    # torn seats and sheets on the floor along the walls
    for (x,y,rz,rx,ry) in((.80,4.02,6,-40,5),(-.82,2.65,-70,80,12)):
        R=rotm((0,0,1),rz)@rotm((1,0,0),rx)@rotm((0,1,0),ry); c.at(R,(x-.2,y,.30)); c.seat(.50,3); c.at(None,None)
    for i in range(13):
        sd=r.choice([-1,1]); y=r.uniform(-6.6,5.6); w,l=r.uniform(.10,.24),r.uniform(.15,.42); u=np.linspace(-1,1,8); U,V=np.meshgrid(u,u,indexing='ij'); a=r.uniform(0,6.28); X=U*w/2*(1+.25*np.sin(V*5+i)); Y=V*l/2*(1+.2*np.sin(U*7+i)); Z=.02+.045*np.abs(np.sin(U*1.6+V*1.2+i))+.02*np.sin(V*4); P=np.stack([X*math.cos(a)-Y*math.sin(a)+sd*r.uniform(.72,.98),X*math.sin(a)+Y*math.cos(a)+y,Z],-1); u0,v0=r.uniform(.5,5),r.uniform(.3,1.4)
        from layout import uv as LU
        UV=np.stack(LU('side0',.3+u0*.5+(U+1)*w/2,v0+(V+1)*l/2),-1); c.grid(P,'ext',uv=UV,dirv=(0,0,1)); c.grid(P-[0,0,.003],'rust',dirv=(0,0,-1))
if __name__=='__main__': simulate()
