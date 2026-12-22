"""base collision (no props) → work/level/col_base.npz ; nav from final collision. Imported by assemble.py"""
import numpy as np, json, glob, os, sys
from lib import *; from layout import *
class Col:
    def __init__(s): s.t={}
    def tri(s,mat,P,F): s.t.setdefault(mat,[]).append(np.asarray(P,float)[np.asarray(F)])
    def quad(s,mat,a,b,c,d,face=None):
        P=np.array([a,b,c,d],float); F=[[0,1,2],[0,2,3]]
        if face is not None and np.cross(P[1]-P[0],P[2]-P[0])@np.asarray(face,float)<0: F=[[0,2,1],[0,3,2]]
        s.tri(mat,P,F)
    def floor(s,mat,x0,x1,z0,z1,y): s.quad(mat,(x0,y,z0),(x0,y,z1),(x1,y,z1),(x1,y,z0),(0,1,0))
    def box(s,mat,c,size,R=None):
        c,h=np.asarray(c,float),np.asarray(size,float)/2; R=np.eye(3) if R is None else R
        for ax in range(3):
            for sg in(-1,1):
                a,b=(ax+1)%3,(ax+2)%3; q=[]
                for u,v in((-1,-1),(1,-1),(1,1),(-1,1)): p=np.zeros(3); p[ax]=sg*h[ax]; p[a]=u*h[a]; p[b]=v*h[b]; q.append(R@p+c)
                n=np.zeros(3); n[ax]=sg; s.quad(mat,*q,R@n)
    def wall(s,mat,pts,z0,z1,inn):
        for p,q in zip(pts,pts[1:]):
            m=(np.asarray(p)+q)/2; s.quad(mat,(p[0],p[1],z0),(q[0],q[1],z0),(q[0],q[1],z1),(p[0],p[1],z1),(inn[0]-m[0],inn[1]-m[1],0))
    def hf(s,mat,X,Z,Y,K=None):
        h,w=X.shape; P=np.stack([X,Y,Z],-1).reshape(-1,3); i=np.arange(h*w).reshape(h,w); q=np.stack([i[:-1,:-1],i[1:,:-1],i[1:,1:],i[:-1,1:]],-1); q=q[K] if K is not None else q.reshape(-1,4); s.tri(mat,P,np.r_[q[:,[0,1,2]],q[:,[0,2,3]]])
BARN,BARS=-42.0,42.0  # tunnel barriers
def base(mound):
    C=Col(); C.floor('concrete',-7.6,-PX,-38,38,0); C.floor('concrete',PX,7.6,-38,38,0)
    for x,n in((-PX,1),(PX,-1)): C.quad('concrete',(x,BED-.1,-38),(x,0,-38),(x,0,38),(x,BED-.1,38),(n,0,0))
    C.floor('dirt',-PX,PX,-38,38,BED+.05)
    ys=np.array([0,.9,1.8,2.6,3.3,3.9,4.5,5.0]); W_=[(-float(vx(y)),y) for y in ys]+[(0,5.3)]+[(float(vx(y)),y) for y in ys[::-1]]; zs=sorted({-38.,38.,-31.,-25.}|{z for o in OPEN for z in o[1:3]}); W_=np.array(W_)
    for a,b in zip(zs,zs[1:]):
        m=(a+b)/2; sd={o[0]:o for o in OPEN if o[1]<m<o[2]}; hole=-31<m<-25; w,e=W_[:9].copy(),W_[8:].copy()
        if 'W' in sd: yc=sd['W'][4]; w=np.r_[[[-float(vx(yc)),yc]],w[w[:,1]>yc]]
        if 'E' in sd: yc=sd['E'][4]; e=np.r_[e[e[:,1]>yc],[[float(vx(yc)),yc]]]
        if hole: w=np.r_[w[w[:,0]<-2.7],[[-2.6,5.05]]]; e=np.r_[[[3.1,4.95]],e[e[:,0]>3.2]]
        C.wall('tile',w,a,b,(0,1.5)); C.wall('tile',e,a,b,(0,1.5))
    for x in(-2.6,3.1): C.quad('concrete',(x,5,-31),(x,6.8,-31),(x,6.8,-25),(x,5,-25))
    for z in(-31,-25): C.quad('concrete',(-2.6,5,z),(-2.6,6.8,z),(3.1,6.8,z),(3.1,5,z))
    def passage(x0,x1,z0,z1,h,y=0,floor='concrete'):
        C.floor(floor,min(x0,x1),max(x0,x1),z0,z1,y); C.quad('tile',(x0,h,z0),(x1,h,z0),(x1,h,z1),(x0,h,z1),(0,-1,0))
        for z,n in((z0,1),(z1,-1)): C.quad('tile',(x0,y,z),(x0,h,z),(x1,h,z),(x1,y,z),(0,0,n))
    passage(CX1,-7.2,10.5,13.5,2.55); passage(CX1,-7.2,-15.3,-12.75,2.55); C.floor('concrete',CX0,CX1,CZ0,CZ1,0); C.quad('tile',(CX0,2.65,CZ0),(CX1,2.65,CZ0),(CX1,2.65,CZ1),(CX0,2.65,CZ1),(0,-1,0))
    for z,n in((CZ0,1),(CZ1,-1)): C.quad('tile',(CX0,0,z),(CX1,0,z),(CX1,2.7,z),(CX0,2.7,z),(0,0,n))
    for x,n,gaps in((CX1,-1,[(-15.3,-12.75),(10.5,13.5)]),(CX0,1,[(-1.2,1.2)])):
        z=CZ0
        for a,b in gaps+[(CZ1,CZ1)]:
            if a>z+.01: C.quad('tile',(x,0,z),(x,2.7,z),(x,2.7,a),(x,0,a),(n,0,0))
            if b>a: C.quad('tile',(x,2.3,a),(x,2.7,a),(x,2.7,b),(x,2.3,b),(n,0,0))
            z=b
    # stairs: ramps
    def ramp(x0,x1,xs,xe,ye,z0,z1,top,zdir):
        C.floor('concrete',min(x0,xs),max(x0,xs),z0,z1,0); C.quad('concrete',(xs,0,z0),(xe,ye,z0),(xe,ye,z1),(xs,0,z1),(0,1,0)); C.floor('concrete',min(xe,x1),max(xe,x1),z0,z1,ye)
        for z,n in((z0,1),(z1,-1)): C.quad('tile',(x0,0,z),(x0,top,z),(x1,top,z),(x1,0,z),(0,0,n))
        C.quad('tile',(x1,ye,z0),(x1,top,z0),(x1,top,z1),(x1,ye,z1)); C.quad('tile',(x0,2.3,z0),(x1,top,z0),(x1,top,z1),(x0,2.3,z1),(0,-1,0))
    ramp(CX0,-21.8,-16.0,-20.6,2.55,-1.2,1.2,4.9,-1); ramp(7.3,12.8,9.1,11.6,1.36,-19.05,-16.95,3.8,1)
    C.box('metal',(-18.25,2.6,0),(.08,3.2,2.4)); C.box('metal',(9.0,1.25,-18),(.08,2.5,2.1))   # grilles
    passage(7.2,10.5,-6,-1.05,2.6,floor='wood'); C.quad('tile',(10.5,0,-6),(10.5,2.6,-6),(10.5,2.6,-1.05),(10.5,0,-1.05),(-1,0,0)); passage(7.2,11,20.1,27,2.65); C.quad('tile',(11,0,20.1),(11,2.65,20.1),(11,2.65,27),(11,0,27),(-1,0,0))
    C.box('metal',(7.4,.52,-4.03),(.32,1.04,3.94)); C.box('glass',(7.4,1.8,-4.03),(.03,.8,3.86)); C.box('metal',(7.4,2.4,-3.5),(.06,.36,4.95))
    X,Z=np.meshgrid(np.linspace(-6.4,6.4,37),np.linspace(-35,-21,41)); Y=mound(X,Z); bs=np.where(np.abs(X)>PX+.02,0.,BED+.05); K=(Y>bs-.12); C.hf('dirt',X,Z,np.maximum(Y,bs-.12),K[:-1,:-1]|K[1:,1:]|K[1:,:-1]|K[:-1,1:])
    for x,z,s in((-PX,30,1),(PX,26,-1),(-PX,-18,1)):
        for k in range(3): h=BED+(k+1)*(-BED)/4; C.box('concrete',(x+s*(.8-(k+.5)*.8/3),(BED+h)/2-.05,z),(.8/3,h-BED+.1,1.0))
    for sg in(-1,1):
        a=np.linspace(np.pi+.30,-.30,13); bp=np.stack([3.5*np.cos(a),BED+1.45+3.5*np.sin(a)],-1); dd=np.linspace(0,25,6)
        for d0,d1 in zip(dd,dd[1:]):
            x0,x1=tunnel_x(d0,sg),tunnel_x(d1,sg); z0,z1=sg*(38+d0),sg*(38+d1); C.quad('dirt',(x0-3.5,BED+.05,z0),(x0+3.5,BED+.05,z0),(x1+3.5,BED+.05,z1),(x1-3.5,BED+.05,z1),(0,1,0))
            for p,q in zip(bp,bp[1:]): C.quad('concrete',(p[0]+x0,p[1],z0),(q[0]+x0,q[1],z0),(q[0]+x1,q[1],z1),(p[0]+x1,p[1],z1),(-(p[0]+q[0]),2*.3-(p[1]+q[1]),0))
        x1=tunnel_x(25,sg); C.quad('concrete',(x1-3.6,-1.2,sg*63),(x1+3.6,-1.2,sg*63),(x1+3.6,4,sg*63),(x1-3.6,4,sg*63),(0,0,-sg))
        # portal wall
        z=sg*38.; V_=np.array([[-7.5,0],[-7.65,.9],[-7.2,2.4],[-6,3.6],[-4,4.7],[0,5.3],[4,4.7],[6,3.6],[7.2,2.4],[7.65,.9],[7.5,0]]); B_=np.stack([3.5*np.cos(np.linspace(np.pi+.3,-.3,11)),BED+1.45+3.5*np.sin(np.linspace(np.pi+.3,-.3,11))],-1); 
        for i in range(10): C.quad('concrete',(*V_[i],z),(*V_[i+1],z),(*B_[i+1],z),(*B_[i],z),(0,0,-sg))
        for sx in(-1,1): C.quad('concrete',(sx*3.2,-1.2,z),(sx*7.7,-1.2,z),(sx*7.7,.9,z),(sx*3.4,.9,z),(0,0,-sg))
    return C
# ── NAV ──────────────────────────────────────────────────────────────────
VAULT=[((0,BED,BARS+1.9),(0,BED,BARS-1.9),'vault'),((-1.6,BED,BARS+1.9),(-1.6,BED,BARS-1.9),'vault'),((0,BED,BARN-1.9),(0,BED,BARN+1.9),'vault'),((1.6,BED,BARN-1.9),(1.6,BED,BARN+1.9),'vault'),((-19.6,2.,0),(-17.2,.7,0),'gate'),((10.2,.5,-18.),(8.2,0,-18.),'gate'),((8.2,0,-4.6),(6.6,0,-4.6),'window')]
SEEDS=[(-5.4,0,6),(5.4,0,0),(1.7,0,11.5),(0,0,-4),(1.7,BED,33),(-1.7,BED,20),(-14,0,0),(9,0,-3),(9.2,0,23.5),(0,BED,50),(0,BED,-50),(-1.7,BED,-14),(0,.4,-28),(-20,2.3,0),(-21.2,2.55,0),(8.2,0,-18),(12.,1.36,-18)]
def nav(tris,out,cell=.25,x0=-22.5,x1=13.,z0=-63.,z1=63.,headroom=1.65,rad=.27):
    from embreex.rtcore_scene import EmbreeScene; from embreex.mesh_construction import TriangleMesh
    from scipy import ndimage as nd
    sc=EmbreeScene(); TriangleMesh(sc,tris.astype(np.float32)); fn=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]); fn=norm(fn); nx,nz=int(round((x1-x0)/cell)),int(round((z1-z0)/cell)); X,Z=np.meshgrid(x0+(np.arange(nx)+.5)*cell,z0+(np.arange(nz)+.5)*cell); n=nx*nz; ps=np.stack([X.ravel(),np.full(n,20.),Z.ravel()],-1)
    D=lambda o,d:sc.run(o.astype(np.float32),np.broadcast_to(np.asarray(d,np.float32),o.shape).copy(),output=1)
    lay=[]; y=np.full(n,20.); act=np.ones(n,bool)
    for k in range(9):
        o=ps.copy(); o[:,1]=y; r=D(o,(0,-1,0)); hit=(r['primID']>=0)&act; h=y-r['tfar']; up=np.where(hit,np.abs(fn[np.maximum(r['primID'],0)][:,1]),0); q=np.stack([ps[:,0],h+.05,ps[:,2]],-1); hd=D(q,(0,1,0)); free=(hd['primID']<0)|(hd['tfar']>headroom); lay.append(np.where(hit&free&(up>.68),h,-999.)); y=np.where(hit,h-.02,y); act=hit
    L=np.stack(lay); # nlay×n ; body radius test
    ok=L>-900
    for hh in(.45,1.1):
        for a in np.linspace(0,2*np.pi,13)[:-1]:
            i=np.where(ok); o=np.stack([ps[i[1],0],L[i]+hh,ps[i[1],2]],-1); r=D(o,(np.cos(a),0,np.sin(a))); ok[i]&=~((r['primID']>=0)&(r['tfar']<rad))
    H=np.where(ok,L,-999.).reshape(len(L),nz,nx); G=np.full((nz,nx),-999.,np.float32); reg=np.zeros((nz,nx),np.uint8)
    for si,(sx,sy,sz) in enumerate(SEEDS):
        ix,iz=int((sx-x0)/cell),int((sz-z0)/cell); best=None
        for dz in range(-3,4):
            for dx in range(-3,4):
                a,b=iz+dz,ix+dx
                if 0<=a<nz and 0<=b<nx:
                    for l in range(len(H)):
                        if H[l,a,b]>-900 and abs(H[l,a,b]-sy)<.5: q=(abs(dx)+abs(dz),l,a,b); best=q if best is None or q<best else best
        if best is None: print('  nav seed unreachable',SEEDS[si]); continue
        _,l,a,b=best
        if G[a,b]>-900: continue
        st=[(a,b,H[l,a,b])]; G[a,b]=H[l,a,b]; reg[a,b]=si+1
        while st:
            a,b,h=st.pop()
            for da,db in((0,1),(1,0),(0,-1),(-1,0)):
                p,q=a+da,b+db
                if 0<=p<nz and 0<=q<nx and G[p,q]<-900:
                    c=H[:,p,q]; m=np.abs(c-h); i=m.argmin()
                    if m[i]<=.36: G[p,q]=c[i]; reg[p,q]=si+1; st.append((p,q,c[i]))
    walk=G>-900; clr=np.clip(nd.distance_transform_edt(np.pad(walk,1))[1:-1,1:-1]*cell*10,0,255).astype(np.uint8)
    # fuse regions connected; links between height-separated neighbours
    links=[]; used=set()
    for da,db in((0,1),(0,-1),(1,0),(-1,0)):
        for s in range(1,7):
            a=np.arange(nz)[:,None]; b=np.arange(nx)[None]; p,q=np.broadcast_arrays(a+da*s,b+db*s); v=(p>=0)&(p<nz)&(q>=0)&(q<nx); g2=np.where(v,G[np.clip(p,0,nz-1),np.clip(q,0,nx-1)],-999.); mid=np.ones_like(walk)
            for k in range(1,s): pp,qq=np.clip(a+da*k,0,nz-1),np.clip(b+db*k,0,nx-1); mid&=~np.broadcast_to(walk[pp,qq],walk.shape)
            c=walk&(g2>-900)&mid&(g2-G>.36)&(g2-G<1.5)
            for i,j in zip(*np.where(c)):
                t=(i//4,j//4,da,db)
                if t in used: continue
                A_=np.array([X[i,j],G[i,j],Z[i,j]]); B_=np.array([X[i,j]+db*s*cell,g2[i,j],Z[i,j]+da*s*cell]); o=np.array([[B_[0],B_[1]+.7,B_[2]]]); d=norm((A_-B_)*[1,0,1]); r=D(o,d)
                if r['primID'][0]>=0 and r['tfar'][0]<s*cell: continue
                used.add(t); links.append((A_,B_,'climb')); links.append((B_,A_,'drop'))
    snap=lambda p:min(((abs(X[i,j]-p[0])+abs(Z[i,j]-p[2])+abs(G[i,j]-p[1]),i,j) for i in range(max(0,int((p[2]-z0)/cell)-5),min(nz,int((p[2]-z0)/cell)+6)) for j in range(max(0,int((p[0]-x0)/cell)-5),min(nx,int((p[0]-x0)/cell)+6)) if walk[i,j]),default=None)
    for a,b,k in VAULT:
        sa,sb=snap(a),snap(b)
        if sa is None or sb is None: print('  link dropped',k,a,b); continue
        links.append((np.array([X[sa[1:]],G[sa[1:]],Z[sa[1:]]]),np.array([X[sb[1:]],G[sb[1:]],Z[sb[1:]]]),k))
    cost=dict(climb=2.2,drop=.6,vault=3.,gate=2.5,window=2.)
    open(f'{out}/nav.bin','wb').write(G.astype('<f4').tobytes()+clr.tobytes()+reg.tobytes()); json.dump(dict(version=1,cell=cell,origin=[x0,z0],dims=[nx,nz],url='/assets/level/nav.bin',blocked=-999,layout='f32 height[nz*nx] (index iz*nx+ix), u8 clearance[nz*nx] (0.1 m), u8 region[nz*nx]',links=[dict(kind=k,a=[round(float(v),3) for v in a],b=[round(float(v),3) for v in b],cost=cost[k]) for a,b,k in links]),open(f'{out}/nav.json','w'))
    print(f'  nav {nx}x{nz} walkable {walk.sum()} cells ({walk.sum()*cell**2:.0f} m²), {len(links)} links, regions {dict(zip(*map(lambda v:v.tolist(),np.unique(reg,return_counts=True))))}'); return G,links,(x0,z0,cell),reg
