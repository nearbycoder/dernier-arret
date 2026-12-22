"""Small parametric mesh kit: parts are (verts, tris, uv, masks) numpy soups; normals are area-weighted with a crease angle at the end."""
import numpy as np, math
from mathutils.geometry import delaunay_2d_cdt
from mathutils import Vector
A=np.array
def nrm(v): v=np.asarray(v,float); return v/np.maximum(1e-12,np.linalg.norm(v,axis=-1,keepdims=True))
def rotm(axis,deg):
    a=nrm(axis); t=math.radians(deg); K=A([[0,-a[2],a[1]],[a[2],0,-a[0]],[-a[1],a[0],0]]); return np.eye(3)+math.sin(t)*K+(1-math.cos(t))*K@K
def rrect(cx,cy,w,h,r,seg=5):
    """CCW rounded rectangle loop"""
    p=[]
    for (sx,sy,a0) in((1,-1,-90),(1,1,0),(-1,1,90),(-1,-1,180)):
        for i in range(seg+1):
            a=math.radians(a0+90*i/seg); p.append((cx+sx*(w/2-r)+r*math.cos(a),cy+sy*(h/2-r)+r*math.sin(a)))
    return A(p)
def rect(x0,y0,x1,y1): return A([(x0,y0),(x1,y0),(x1,y1),(x0,y1)],float)
def densify(loop,L,closed=True):
    o=[]; n=len(loop)
    for i in range(n if closed else n-1):
        a,b=loop[i],loop[(i+1)%n]; k=max(1,int(math.ceil(np.linalg.norm(b-a)/L))); o+= [a+(b-a)*j/k for j in range(k)]
    if not closed: o.append(loop[-1])
    return A(o)
def inset(loop,d):
    """move CCW loop inward by d"""
    n=len(loop); e=nrm(np.roll(loop,-1,0)-loop); m=np.stack([-e[:,1],e[:,0]],1); mp=np.roll(m,1,0); c=1+(m*mp).sum(1); return loop+d*(m+mp)/np.maximum(.35,c)[:,None]
def inpoly(P,loop):
    x,y=P[:,0],P[:,1]; r=np.zeros(len(P),bool); b=np.roll(loop,-1,0)
    for (x0,y0),(x1,y1) in zip(loop,b):
        if y0==y1: continue
        c=(y0>y)!=(y1>y); r^=c&(x<(x1-x0)*(y-y0)/(y1-y0)+x0)
    return r
def fillet(pts,r,seg=5):
    pts=[A(p,float) for p in pts]; o=[pts[0]]
    for i in range(1,len(pts)-1):
        a,b,c=pts[i-1],pts[i],pts[i+1]; u=nrm(a-b); v=nrm(c-b); ang=math.acos(max(-1,min(1,u@v)))
        if ang>math.pi-.02: o.append(b); continue
        t=min(r/math.tan(ang/2),.49*np.linalg.norm(a-b),.49*np.linalg.norm(c-b)); p,q=b+u*t,b+v*t
        for k in range(seg+1): s=k/seg; o.append((1-s)**2*p+2*s*(1-s)*b+s*s*q)
    o.append(pts[-1]); return A(o)
class Part:
    __slots__=('v','t','uv','mat','m','smooth','rigid','grp','uvs','nose','off','d')
class Builder:
    def __init__(s,seed=0): s.parts=[]; s.rng=np.random.default_rng(seed); s.grp='interior'; s.mask=(0.,0.,0.); s.xf=None; s.scale={}; s.rigid=False; s.diet=False
    # ---- core
    def add(s,v,polys,mat,uv=None,smooth=40,dirv=None,closed=False,masks=None,rigid=None,flip=False,uvper=None):
        """polys: list/array of tri/quads. uv: per-vertex (n,2) or None=box projection. dirv: vector or point-fn to orient open surfaces"""
        v=np.asarray(v,float).reshape(-1,3); T=[]
        if isinstance(polys,np.ndarray) and polys.shape[1]==3: T=polys
        else:
            for p in polys:
                for k in range(1,len(p)-1): T.append((p[0],p[k],p[k+1]))
        T=np.asarray(T,int).reshape(-1,3)
        if not len(T): return None
        a,b,c=v[T[:,0]],v[T[:,1]],v[T[:,2]]; fn=np.cross(b-a,c-a); keep=np.linalg.norm(fn,axis=1)>1e-11; T,fn,a,b,c=T[keep],fn[keep],a[keep],b[keep],c[keep]
        if closed: flip^=(np.einsum('ij,ij->i',a-v.mean(0),fn).sum()<0)
        elif dirv is not None:
            d=dirv((a+b+c)/3) if callable(dirv) else np.broadcast_to(A(dirv,float),fn.shape); flip^=(np.einsum('ij,ij->i',fn,d).sum()<0)
        if flip: T=T[:,::-1]
        p=Part(); p.mat=mat; p.smooth=smooth; p.rigid=s.rigid if rigid is None else rigid; p.grp=s.grp; p.v=v; p.t=T; p.uv=None if uv is None else np.asarray(uv,float)
        p.m=np.tile(A(s.mask,float),(len(v),1)) if masks is None else np.asarray(masks,float); p.uvs=None
        if s.xf is not None:
            R,t=s.xf; p.v=p.v@R.T+t
            if np.linalg.det(R)<0: p.t=p.t[:,::-1]
        if p.uv is None: s.boxuv(p)
        s.parts.append(p); return p
    def boxuv(s,p):
        """box projection in metres, unwelding verts per dominant axis; grain (u) runs along the part's longest axis"""
        sc=1/s.scale.get(p.mat,1.); v,T=p.v,p.t; L0=v
        if s.xf is not None: L0=(v-s.xf[1])@s.xf[0]
        a,b,c=L0[T[:,0]],L0[T[:,1]],L0[T[:,2]]; ax=np.argmax(np.abs(np.cross(b-a,c-a)),1)
        ext=np.ptp(L0,axis=0); off=s.rng.random(2)*7; key=T+ax[:,None]*len(v); u,inv=np.unique(key.ravel(),return_inverse=True); vi=u%len(v); axv=u//len(v); w=L0[vi]
        o=[]; 
        for k in range(3):
            r=[q for q in range(3) if q!=k]; r.sort(key=lambda q:-ext[q]); o.append(r)
        o=A(o); i=np.arange(len(vi)); uv=np.stack([w[i,o[axv,0]],w[i,o[axv,1]]],1)*sc+off
        p.v=v[vi]; p.m=p.m[vi]; p.t=inv.reshape(-1,3); p.uv=uv
    def at(s,R=None,t=(0,0,0)): s.xf=None if R is None and t is None else ((np.eye(3) if R is None else R),A(t,float)); return s
    # ---- primitives
    def box(s,c,size,mat,b=.004,R=None,**k):
        """chamfered box: 24 verts, area-weighted normals read as a rounded edge"""
        h=A(size,float)/2; b=min(b,h.min()*.8); V=[]; idx={}
        if s.diet and (h.min()<.02 or b<.0045):
            g=A([(a,q,r) for a in(-1,1) for q in(-1,1) for r in(-1,1)])*h; V=g if R is None else g@A(R).T; return s.add(V+A(c,float),[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)],mat,smooth=20,**k)
        for sx in(-1,1):
            for sy in(-1,1):
                for sz in(-1,1):
                    g=A([sx,sy,sz])
                    for ax in range(3):
                        q=g*(h-b); q[ax]=g[ax]*h[ax]; idx[(sx,sy,sz,ax)]=len(V); V.append(q)
        F=[]
        for ax in range(3):
            o=[q for q in range(3) if q!=ax]
            for sg in(-1,1):
                f=[]
                for a,bb in((-1,-1),(1,-1),(1,1),(-1,1)):
                    g=[0,0,0]; g[ax]=sg; g[o[0]]=a; g[o[1]]=bb; f.append(idx[(*g,ax)])
                F.append(f if (sg>0)^(ax==1) else f[::-1])
        for ax in range(3):
            o=[q for q in range(3) if q!=ax]
            for a in(-1,1):
                for bb in(-1,1):
                    def k_(e,w): g=[0,0,0]; g[ax]=e; g[o[0]]=a; g[o[1]]=bb; return idx[(*g,w)]
                    f=[k_(-1,o[0]),k_(1,o[0]),k_(1,o[1]),k_(-1,o[1])]; F.append(f)
        for sx in(-1,1):
            for sy in(-1,1):
                for sz in(-1,1): F.append([idx[(sx,sy,sz,q)] for q in range(3)])
        V=A(V)
        # orient every face outward
        F=[f if np.cross(V[f[1]]-V[f[0]],V[f[2]]-V[f[0]])@V[f].mean(0)>0 else f[::-1] for f in F]
        if R is not None: V=V@R.T
        return s.add(V+A(c,float),F,mat,smooth=95,**k)
    def grid(s,P,mat,uv=None,closeu=False,closev=False,**k):
        """P (m,n,3) → quads"""
        m,n=P.shape[:2]; i=np.arange(m*n).reshape(m,n); a=i if closeu else i[:-1]; b=np.roll(i,-1,0) if closeu else i[1:]
        if closev: q=np.stack([a,b,np.roll(b,-1,1),np.roll(a,-1,1)],-1)
        else: q=np.stack([a[:,:-1],b[:,:-1],b[:,1:],a[:,1:]],-1)
        q=q.reshape(-1,4); T=np.concatenate([q[:,[0,1,2]],q[:,[0,2,3]]]); return s.add(P.reshape(-1,3),T,mat,uv=None if uv is None else uv.reshape(-1,2),**k)
    def frames(s,path,closed=False,up=None):
        path=np.asarray(path,float); n=len(path); T=nrm(np.roll(path,-1,0)-np.roll(path,1,0)) if closed else nrm(np.gradient(path,axis=0)); N=np.zeros_like(T)
        if up is not None: B=nrm(np.cross(T,up)); return T,np.cross(B,T),B
        r=A([0,0,1.]) if abs(T[0][2])<.9 else A([1.,0,0]); N[0]=nrm(np.cross(np.cross(T[0],r),T[0]))
        for i in range(1,n): q=N[i-1]-T[i]*(N[i-1]@T[i]); N[i]=nrm(q)
        return T,N,np.cross(T,N)
    def tube(s,path,r,mat,n=10,caps=True,closed=False,metres=None,**k):
        path=np.asarray(path,float); n=max(5,int(n*.65)) if s.diet else n; T,N,B=s.frames(path,closed); a=np.linspace(0,2*np.pi,n+1); r=np.broadcast_to(r,(len(path),))
        P=path[:,None]+r[:,None,None]*(np.cos(a)[None,:,None]*N[:,None]+np.sin(a)[None,:,None]*B[:,None])
        L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]; sc=1/s.scale.get(mat,1.); circ=max(1,round(2*np.pi*r.max()*sc*1000)/1000)
        uv=np.stack(np.broadcast_arrays((L*sc)[:,None]+s.rng.random(),a[None]/(2*np.pi)*2*np.pi*r.max()*sc+s.rng.random()),-1)
        c=path.mean(0); p=s.grid(P,mat,uv=uv,dirv=None,**k)
        # orientation: outward from path
        fc=p.v[p.t].mean(1); 
        fn=np.cross(p.v[p.t[:,1]]-p.v[p.t[:,0]],p.v[p.t[:,2]]-p.v[p.t[:,0]])[:n]; ref=path[0] if s.xf is None else s.xf[0]@path[0]+s.xf[1]
        if (fn*(fc[:n]-ref)).sum()<0: p.t=p.t[:,::-1]
        if caps and not closed:
            for e,d in((0,-1),(-1,1)):
                s.add(np.r_[P[e][:-1],path[e][None]+T[e]*d*r[e]*.25],[(i,(i+1)%n,n) for i in range(n)],mat,dirv=T[e]*d,**k)
        return p
    def sweep(s,path,prof,mat,closed=False,up=None,capsok=False,smooth=50,**k):
        """prof: closed CCW 2D loop in (N,B). up fixes N≈up"""
        path=np.asarray(path,float); T,N,B=s.frames(path,closed,up); prof=np.asarray(prof,float)
        if closed or True:  # mitre
            d=nrm(np.roll(path,-1,0)-path) if closed else nrm(np.diff(path,axis=0,append=path[-1:]*2-path[-2:-1])); 
        P=path[:,None]+prof[None,:,0:1]*N[:,None]+prof[None,:,1:2]*B[:,None]
        P=np.concatenate([P,P[:,:1]],1); sc=1/s.scale.get(mat,1.)
        LL=np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.r_[path,path[:1]] if closed else path,axis=0),axis=1))]; pl=np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.r_[prof,prof[:1]],axis=0),axis=1))]
        if closed: P=np.concatenate([P,P[:1]],0)
        o=s.rng.random(2)*5; uv=np.stack(np.broadcast_arrays(LL[:,None]*sc+o[0],pl[None]*sc+o[1]),-1)
        m0=P.shape[1]; p=s.grid(P,mat,uv=uv,smooth=smooth,**k)
        cen=np.repeat(path.mean(0)[None],1,0); pc=np.concatenate([path,path[:1]]) if closed else path; pm=(prof.mean(0)[0]*np.r_[N,N[:1]]+prof.mean(0)[1]*np.r_[B,B[:1]])[:len(pc)]+pc
        if s.xf is not None: pm=pm@s.xf[0].T+s.xf[1]
        idx=np.minimum(p.t.min(1)//m0,len(pm)-1); fn=np.cross(p.v[p.t[:,1]]-p.v[p.t[:,0]],p.v[p.t[:,2]]-p.v[p.t[:,0]])
        if (fn*(p.v[p.t].mean(1)-pm[idx])).sum()<0: p.t=p.t[:,::-1]
        if capsok and not closed:
            for e,d in((0,-1),(-1,1)): s.add(P[e][:-1],[list(range(len(prof)))],mat,dirv=T[e]*d,**k)
        return p
    def lathe(s,prof,mat,c=(0,0,0),axis=(0,0,1),n=24,**k):
        """prof [(r,h)] revolved about axis"""
        n=max(7,int(n*.55)) if s.diet else n; ax=nrm(axis); r=A([0,0,1.]) if abs(ax[2])<.9 else A([1.,0,0]); u=nrm(np.cross(r,ax)); w=np.cross(ax,u); a=np.linspace(0,2*np.pi,n+1); pr=np.asarray(prof,float)
        P=A(c,float)+pr[:,None,1:2]*ax+pr[:,None,0:1]*(np.cos(a)[None,:,None]*u+np.sin(a)[None,:,None]*w); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pr,axis=0),axis=1))]; sc=1/s.scale.get(mat,1.)
        uv=np.stack(np.broadcast_arrays(a[None]/6.2832*2*np.pi*max(.02,pr[:,0].max())*sc,L[:,None]*sc),-1)+s.rng.random(2)
        k.setdefault('smooth',35); return s.grid(P,mat,uv=uv,closed=True,**k)
    def cdt(s,outer,holes,L=None,steiner=None):
        """triangulate polygon-with-holes; returns pts, tris"""
        pts=[*outer]; edges=[(i,(i+1)%len(outer)) for i in range(len(outer))]
        for h in holes: o=len(pts); pts+=[*h]; edges+=[(o+i,o+(i+1)%len(h)) for i in range(len(h))]
        st=[]
        if L is not None:
            lo,hi=outer.min(0),outer.max(0); lx,ly=(L,L) if np.isscalar(L) else L; nx,ny=max(1,int(round((hi[0]-lo[0])/lx))),max(1,int(round((hi[1]-lo[1])/ly)))
            gx,gy=np.meshgrid(lo[0]+(hi[0]-lo[0])*np.arange(1,nx)/nx,lo[1]+(hi[1]-lo[1])*np.arange(1,ny)/ny); st=np.stack([gx.ravel(),gy.ravel()],1)
        if steiner is not None: st=np.concatenate([st,steiner]) if len(st) else steiner
        if len(st):
            st=st[inpoly(st,outer)]; allb=A(pts)
            for h in holes: st=st[~inpoly(st,h)]
            if len(st):
                # keep clear of boundaries
                keep=np.ones(len(st),bool)
                for h in [outer,*holes]:
                    a=h; b=np.roll(h,-1,0); d=b-a; t=np.clip(((st[:,None]-a[None])*d[None]).sum(-1)/np.maximum(1e-12,(d*d).sum(-1)),0,1); keep&=np.linalg.norm(st[:,None]-(a[None]+t[...,None]*d[None]),axis=-1).min(1)>.012
                pts=pts+[*st[keep]]
        r=delaunay_2d_cdt([Vector((float(p[0]),float(p[1]))) for p in pts],edges,[],0,1e-6); V=A([tuple(x) for x in r[0]]); F=A([f for f in r[2] if len(f)==3],int); c=V[F].mean(1); k=inpoly(c,outer)
        for h in holes: k&=~inpoly(c,h)
        return V,F[k]
    def surf(s,fn,outer,holes,mat,uvfn=None,L=None,steiner=None,maskfn=None,**k):
        V,F=s.cdt(outer,holes,L,steiner); P=fn(V); return s.add(P,F,mat,uv=None if uvfn is None else uvfn(V),masks=None if maskfn is None else maskfn(V,P),**k)
    def plate(s,fn,outer,holes,th,mats,uvfn=None,uvback=None,L=None,b=.003,out=(1,0,0),**k):
        """solid sheet. fn(V,d)->3D at depth d behind the front face. mats=(front,rim,back)"""
        o=outer; O=inset(o,b); H=[inset(h[::-1],b)[::-1]*1 for h in holes]
        H=[h+(h-inset(h,b)) for h in holes]  # grow holes on the faces
        out=A(out,float)
        s.surf(lambda V:fn(V,0),O,H,mats[0],uvfn,L,dirv=out,**k)
        if mats[2]: s.surf(lambda V:fn(V,th),O,H,mats[2],uvback,L,dirv=-out,**k)
        for loop,face in [(o,O)]+list(zip(holes,H)):
            P=np.stack([fn(face,0),fn(loop,b),fn(loop,th-b),fn(face,th)]); P=np.concatenate([P,P[:,:1]],1); cen=fn(loop.mean(0)[None],th/2)[0]; hole=loop is not o; sg=-1 if hole else 1
            s.grid(P,mats[1],dirv=lambda c,cen=cen,sg=sg:(c-cen)*sg,smooth=60,**{q:w for q,w in k.items() if q in('masks','rigid')})
    # ---- finalise
    def finish(s,deform=None,refine=None):
        """→ {grp:{mat:(v,n,uv,col,t)}}"""
        out={}
        for p in s.parts:
            if refine is not None and not p.rigid: refine_part(p,refine)
            if deform is not None: p.v=deform(p)
            n,vi,t=normals(p.v,p.t,p.smooth); uv=p.uv[vi]; g=out.setdefault(p.grp,{}).setdefault(p.mat,[]); g.append((p.v[vi],n,uv,np.c_[np.clip(p.m[vi],0,1),np.ones(len(vi))],t))
        r={}
        for g,ms in out.items():
            for m,L in ms.items():
                o=0; T=[]
                for q in L: T.append(q[4]+o); o+=len(q[0])
                r.setdefault(g,{})[m]=[np.concatenate([q[i] for q in L]) for i in range(4)]+[np.concatenate(T)]
        return r
def normals(v,t,ang):
    """area-weighted corner normals with crease angle, unwelds as needed"""
    q=np.round(v*20000).astype(np.int64); _,w=np.unique(q,axis=0,return_inverse=True); w=w.ravel(); tw=w[t]; fn=np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]); un=nrm(fn); nf=len(t)
    c=tw.ravel(); f=np.repeat(np.arange(nf),3); order=np.argsort(c,kind='stable'); cs=c[order]; st=np.r_[0,np.flatnonzero(np.diff(cs))+1]; cnt=np.diff(np.r_[st,len(cs)]); 
    # pair expansion
    rep=np.repeat(cnt,cnt); a=np.repeat(np.arange(len(cs)),rep); s0=np.repeat(st,cnt); off=np.arange(len(a))-np.repeat(np.cumsum(rep)-rep,rep); b=np.repeat(s0,rep)+off
    fa,fb=f[order][a],f[order][b]; ok=(un[fa]*un[fb]).sum(1)>math.cos(math.radians(ang)); N=np.zeros((len(cs),3)); 
    for k in range(3): N[:,k]=np.bincount(a[ok],weights=fn[fb[ok],k],minlength=len(cs))
    nc=np.zeros_like(N); nc[order]=nrm(N); vi=t.ravel(); key=np.c_[vi,np.round(nc*200).astype(int)]; u,first,inv=np.unique(key,axis=0,return_index=True,return_inverse=True); return nc[first],vi[first],inv.reshape(-1,3)
def refine_part(p,Lfn,it=5):
    """conforming edge split until edge length < Lfn(mid)"""
    for _ in range(it):
        v,t=p.v,p.t; E=np.sort(np.concatenate([t[:,[0,1]],t[:,[1,2]],t[:,[2,0]]]),1); u,inv=np.unique(E,axis=0,return_inverse=True); inv=inv.ravel(); a,b=v[u[:,0]],v[u[:,1]]
        # decide on welded geometry so duplicated seam verts split alike
        mid=(a+b)/2; sp=np.linalg.norm(a-b,axis=1)>Lfn(mid)
        if not sp.any(): return
        nid=np.full(len(u),-1); nid[sp]=len(v)+np.arange(sp.sum()); p.v=np.concatenate([v,mid[sp]]); p.uv=np.concatenate([p.uv,(p.uv[u[sp,0]]+p.uv[u[sp,1]])/2]); p.m=np.concatenate([p.m,(p.m[u[sp,0]]+p.m[u[sp,1]])/2])
        n=len(t); m=np.stack([nid[inv[:n]],nid[inv[n:2*n]],nid[inv[2*n:]]],1); T=[]; k=(m>=0).sum(1); T.append(t[k==0])
        q=k==3; T+= [np.stack([t[q,0],m[q,0],m[q,2]],1),np.stack([m[q,0],t[q,1],m[q,1]],1),np.stack([m[q,2],m[q,1],t[q,2]],1),m[q]]
        for r in range(3):
            A0,B0,C0=t[:,r],t[:,(r+1)%3],t[:,(r+2)%3]; ab,bc,ca=m[:,r],m[:,(r+1)%3],m[:,(r+2)%3]
            q=(k==1)&(ab>=0); T+=[np.stack([A0[q],ab[q],C0[q]],1),np.stack([ab[q],B0[q],C0[q]],1)]
            q=(k==2)&(ab<0); T+=[np.stack([ca[q],bc[q],C0[q]],1),np.stack([A0[q],B0[q],bc[q]],1),np.stack([A0[q],bc[q],ca[q]],1)]
        p.t=np.concatenate(T)
