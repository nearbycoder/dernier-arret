"""zbody — infected body construction: sculpt, wounds, clothes, atlas, bake. Used by bodies.py / gore.py.
All positions are rest-pose metres (+Y up, faces +Z). Colours are sRGB floats unless noted."""
import sys; sys.path.insert(0,__file__.rsplit('/',1)[0])
from zcore import *
import fast, cv2, trimesh; cv2.setNumThreads(2)
from scipy.spatial import cKDTree
from scipy.ndimage import map_coordinates
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
SP,SE=shared()
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def mix(a,b,t):
    t=np.asarray(t); return a+(np.asarray(b)-a)*(t[...,None] if np.ndim(a)>t.ndim or (np.ndim(b)>t.ndim) else t)
def gauss(P,c,s): d=(P-np.asarray(c))/np.asarray(s); return np.exp(-.5*(d*d).sum(-1))
def C(*a): return np.array(a,f32)
luma=lambda c:c@C(.3,.59,.11)
# ───────── landmarks ─────────
def landmarks(V):
    g=lambda n:V[group_verts('joint-'+n)].mean(0); L={'el':g('l-eye'),'er':g('r-eye'),'mouth':g('mouth')}
    b=V[:13380]; h=b[(b[:,1]>L['mouth'][1]-.02)&(np.abs(b[:,0])<.012)]; L['nose']=h[(h[:,1]>L['mouth'][1]+.005)&(h[:,1]<L['el'][1])]; L['nose']=L['nose'][L['nose'][:,2].argmax()]
    m=b[(np.abs(b[:,0])<.006)&(b[:,1]<L['nose'][1]-.012)&(b[:,1]>L['nose'][1]-.06)&(b[:,2]>L['nose'][2]-.05)]; L['zface']=m[:,2].max(); L['lip']=C(0,L['nose'][1]-.036,L['zface']); L['chin']=C(0,L['nose'][1]-.085,L['zface']-.01); return L
# ───────── local refinement ─────────
def refine(M,c,r,h,it=5):
    """split edges longer than h inside sphere (c,r); conforming; M: V,X,F,T,FT (+extra per-vertex arrays in M['va'])"""
    for _ in range(it):
        V,F,FT=M['V'],M['F'],M['FT']; e=np.stack([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]],1); a=V[e[...,0]];b=V[e[...,1]]; mk=(np.linalg.norm(a-b,axis=-1)>h)&(np.linalg.norm((a+b)/2-c,axis=-1)<r)
        if not mk.any(): break
        def mid(E,arrs):
            k=np.sort(E[mk],1); u,i=np.unique(k,axis=0,return_inverse=True); ids=np.full(mk.shape,-1); ids[mk]=len(arrs[0])+i.reshape(-1); return ids,[np.concatenate([A,A[u].mean(1).astype(A.dtype)]) for A in arrs]
        va=M.get('va',[]); im,o=mid(e,[V,M['X'],*va]); et=np.stack([FT[:,[0,1]],FT[:,[1,2]],FT[:,[2,0]]],1); it_,(T,)=mid(et,[M['T']]); M['V'],M['X']=o[:2]; M['va']=o[2:]; M['T']=T
        n=mk.sum(1); NF=[F[n==0]];NT=[FT[n==0]]; G=[np.where(n==0)[0]]
        for k in(1,2,3):
            s=np.where(n==k)[0]
            if not len(s): continue
            # rotate so that: k=1 → edge0 marked; k=2 → edge 2 unmarked
            sh=np.zeros(len(s),int) if k==3 else (mk[s].argmax(1) if k==1 else ((~mk[s]).argmax(1)+1)%3); ix=(np.arange(3)[None]+sh[:,None])%3
            for A,I,O in((F,im,NF),(FT,it_,NT)):
                f=np.take_along_axis(A[s],ix,1); m=np.take_along_axis(I[s],ix,1); a,b,c_=f.T; p,q,w=m.T
                O.append(np.concatenate({1:[np.stack(x,1) for x in((a,p,c_),(p,b,c_))],2:[np.stack(x,1) for x in((p,b,q),(a,p,q),(a,q,c_))],3:[np.stack(x,1) for x in((a,p,w),(p,b,q),(w,q,c_),(p,q,w))]}[k]))
            G.append(np.tile(s,{1:2,2:3,3:4}[k]))
        M['F']=np.concatenate(NF).astype(np.int32); M['FT']=np.concatenate(NT).astype(np.int32); g=np.concatenate(G)
        if 'fa' in M: M['fa']=M['fa'][g]
    return M
def subset(M,k): return {**M,'F':M['F'][k],'FT':M['FT'][k],**({'fa':M['fa'][k]} if 'fa' in M else {})}
def tidy(M):
    u,i=np.unique(M['F'],return_inverse=True); t,j=np.unique(M['FT'],return_inverse=True); return {**M,'V':M['V'][u],'X':M['X'][u],'va':[a[u] for a in M.get('va',[])],'F':i.reshape(-1,3).astype(np.int32),'T':M['T'][t],'FT':j.reshape(-1,3).astype(np.int32)}
# ───────── decimation (Blender collapse, keeps UV seams; weights re-sampled) ─────────
def decimate(M,ratio,protect=None):
    """protect: per-vertex 0..1, 1 = keep"""
    import bpy
    if ratio>=.995: return M
    M=tidy(M) if protect is None else M; me=bpy.data.meshes.new('d'); F=M['F']; me.vertices.add(len(M['V'])); me.vertices.foreach_set('co',M['V'].astype(f32).ravel()); me.loops.add(F.size); me.loops.foreach_set('vertex_index',F.ravel()); me.polygons.add(len(F)); me.polygons.foreach_set('loop_start',np.arange(len(F))*3); me.update(calc_edges=True); uv=me.uv_layers.new(name='u'); uv.data.foreach_set('uv',M['T'][M['FT']].astype(f32).ravel())
    ob=bpy.data.objects.new('d',me); bpy.context.scene.collection.objects.link(ob); md=ob.modifiers.new('d','DECIMATE'); md.ratio=ratio; md.use_collapse_triangulate=True
    if protect is not None:
        g=ob.vertex_groups.new(name='p'); q=np.round(1-protect,1)
        for v in np.unique(q):
            if v>0: g.add(np.where(q==v)[0].tolist(),float(v),'REPLACE')
        md.vertex_group='p'; md.vertex_group_factor=10
    dg=bpy.context.evaluated_depsgraph_get(); e=ob.evaluated_get(dg).to_mesh(); e.calc_loop_triangles(); n=len(e.vertices); V=np.empty(n*3,f32); e.vertices.foreach_get('co',V); V=V.reshape(-1,3); nl=len(e.loops); lv=np.empty(nl,np.int32); e.loops.foreach_get('vertex_index',lv); lu=np.empty(nl*2,f32); e.uv_layers[0].data.foreach_get('uv',lu); lu=lu.reshape(-1,2); nt=len(e.loop_triangles); tl=np.empty(nt*3,np.int32); e.loop_triangles.foreach_get('loops',tl); tl=tl.reshape(-1,3)
    ob.evaluated_get(dg).to_mesh_clear(); bpy.data.objects.remove(ob); bpy.data.meshes.remove(me)
    k=np.concatenate([lv[:,None],np.round(lu*16384).astype(np.int64)],1); u,i=np.unique(k,axis=0,return_inverse=True); T=np.zeros((len(u),2),f32); T[i.reshape(-1)]=lu; d,q=cKDTree(M['V']).query(V,k=4); w=1/(d+1e-5)**2; w/=w.sum(1,keepdims=True); O={**M,'V':V,'F':lv[tl],'T':T,'FT':i.reshape(-1)[tl].astype(np.int32),'X':(M['X'][q]*w[...,None]).sum(1).astype(f32),'va':[(a[q]*w[...,None]).sum(1).astype(f32) for a in M.get('va',[])]}
    if 'fa' in M: c=M['V'][M['F']].mean(1); O['fa']=M['fa'][cKDTree(c).query(V[O['F']].mean(1))[1]]
    return O
# ───────── wounds ─────────
class Wound:
    """kind: bite|gash|hole|scalp|gouge|slash ; at: approx position (snapped to surface)"""
    def __init__(s,kind,at,r,depth=.012,ax=(1,1,1),seed=0,drip=.22,bone=0.,up=None): s.kind=kind; s.at=np.array(at,float); s.r=r; s.depth=depth; s.ax=np.array(ax,float); s.seed=seed; s.drip=drip; s.bone=bone; s.c=None; s.n=None
    def snap(s,V,N,mask=None):
        i=np.arange(len(V)) if mask is None else np.where(mask)[0]; j=i[np.linalg.norm(V[i]-s.at,axis=1).argmin()]; s.c=V[j].astype(float); k=i[np.linalg.norm(V[i]-s.c,axis=1)<s.r*1.2]; s.n=nrm(N[k].sum(0)) if len(k) else N[j]; return s
    def rho(s,P):
        d=(P-s.c)/s.ax; r=np.linalg.norm(d,axis=-1)/s.r; near=r<3.2; o=r.astype(f32).copy(); q=np.asarray(P,f32)[near]; o[near]*=1+.42*fast.fbm(q,.9/s.r,4,.55,s.seed)+.14*fast.fbm(q,4.5/s.r,3,.6,s.seed+5); return np.maximum(o,0)
    def disp(s,V):
        """vertex displacement (vector field)"""
        p=s.rho(V); q=np.asarray(V,f32); a=1-ss(.45,.92,p); n1=fast.fbm(q,2.2/s.r,4,.55,s.seed+9); d=-s.depth*a*(.8+.55*n1); d+=s.depth*.2*np.exp(-((p-1.03)/.13)**2)*(1+.9*fast.fbm(q,3.4/s.r,2,.5,s.seed+3)); return (d[...,None]*s.n).astype(f32)
def boundary(F):
    e=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); k=np.sort(e,1); u,i,c=np.unique(k,axis=0,return_index=True,return_counts=True); return e[i[c==1]]
def rim(M,c,r,depth,n,shrink=.12,avoid=()):
    """give the open edge around (c,r) thickness: extrude boundary inward along -n; same UVs"""
    w=boundary(M['F']); wt=boundary_t(M); V=M['V']; k=(np.linalg.norm(V[w].mean(1)-c,axis=1)<r)
    for e in avoid: k&=np.linalg.norm(V[w].mean(1)-e,axis=1)>.026   # never extrude the eyelid edge
    w=w[k]; wt=wt[k]
    if not len(w): return M
    u,i=np.unique(w,return_inverse=True); i=i.reshape(-1,2)+len(V); nv=V[u]-np.asarray(n)*depth+(c-V[u])*shrink; f=np.concatenate([np.stack([w[:,1],w[:,0],i[:,0]],1),np.stack([w[:,1],i[:,0],i[:,1]],1)]); ft=np.concatenate([np.stack([wt[:,1],wt[:,0],wt[:,0]],1),np.stack([wt[:,1],wt[:,0],wt[:,1]],1)])
    # tiny uv offset so that tangents are finite
    M['V']=np.concatenate([V,nv.astype(f32)]); M['X']=np.concatenate([M['X'],M['X'][u]]); M['va']=[np.concatenate([a,a[u]]) for a in M.get('va',[])]; M['F']=np.concatenate([M['F'],f]).astype(np.int32); M['FT']=np.concatenate([M['FT'],ft]).astype(np.int32)
    if 'fa' in M: M['fa']=np.concatenate([M['fa'],np.full(len(f),M['fa'].max())])
    return M
def boundary_t(M):
    F,FT=M['F'],M['FT']; e=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); et=np.concatenate([FT[:,[0,1]],FT[:,[1,2]],FT[:,[2,0]]]); k=np.sort(e,1); u,i,c=np.unique(k,axis=0,return_index=True,return_counts=True); return et[i[c==1]]
# ───────── atlas ─────────
def charts(F,FT,region):
    """connected UV charts restricted to one region per chart → chart id per face"""
    n=FT.max()+1; id=np.zeros(len(F),int); b=0
    for r in np.unique(region):
        k=np.where(region==r)[0]; f=FT[k]; g=coo_matrix((np.ones(len(f)*2),(np.r_[f[:,0],f[:,1]],np.r_[f[:,1],f[:,2]])),(n,n)); _,l=connected_components(g,False); u,i=np.unique(l[f[:,0]],return_inverse=True); id[k]=b+i; b+=len(u)
    return id
def atlas(M,cid,scale,size,pad=6,src=2048):
    """pack charts: scale per chart (relative to src texels) → new T (px), FT ; returns M with 'Ta','FTa' and src uv kept"""
    T,FT=M['T']*[src,-src]+[0,src],M['FT']; ch=[]
    for c in np.unique(cid): t=T[np.unique(FT[cid==c])]; lo,hi=t.min(0),t.max(0); ch.append((c,lo,hi-lo,scale[c]))
    def place(k):
        R=[]
        for c,lo,wh,s in ch: w,h=np.ceil(wh*s*k).astype(int)+2*pad; r=h>w; R.append((c,lo,s*k,(h,w) if r else (w,h),r))   # wide side down
        R.sort(key=lambda x:-x[3][1]); sky=[(0,0,size)]; out={}
        for c,lo,s,(w,h),r in R:
            best=None
            for a in range(len(sky)):
                x=sky[a][0]
                if x+w>size: continue
                y=0; b=a;
                while b<len(sky) and sky[b][0]<x+w: y=max(y,sky[b][1]); b+=1
                if y+h<=size and (best is None or (y+h,x)<best[:2]): best=(y+h,x,y)
            if best is None: return None
            _,x,y=best; out[c]=(lo,s,(x+pad,y+pad),r,(w,h)); ns=[]
            for a,b,w_ in sky:
                e=a+w_
                if e<=x or a>=x+w: ns.append((a,b,w_)); continue
                if a<x: ns.append((a,b,x-a))
                if e>x+w: ns.append((x+w,b,e-x-w))
            ns.append((x,y+h,w)); sky=sorted(ns)
        return out
    lo,hi=.02,4.
    for _ in range(18):
        m=(lo+hi)/2
        if place(m): lo=m
        else: hi=m
    O=place(lo); nt=[];nf=np.zeros_like(FT); b=0
    for c,(o,s,xy,r,wh) in O.items():
        k=cid==c; u,i=np.unique(FT[k],return_inverse=True); t=(T[u]-o)*s
        if r: t=np.stack([wh[0]-2*pad-t[:,1],t[:,0]],1)
        nt.append(t+xy); nf[k]=b+i.reshape(-1,3); b+=len(u)
    M['Ta']=np.concatenate(nt).astype(f32); M['FTa']=nf.astype(np.int32); M['ascale']=lo; return M
def texels(M,N,size,Ta=None,FTa=None):
    """rasterise atlas → dict(mask idx, P, N, uv(src), px size)"""
    Ta=M['Ta'] if Ta is None else Ta; FTa=M['FTa'] if FTa is None else FTa; id,ba,zb=fast.raster(Ta[FTa],np.zeros((len(FTa),3),f32),size,size,0.); i2,b2,_=fast.raster(Ta[FTa],np.zeros((len(FTa),3),f32),size,size,.7); e=id<0; id[e]=i2[e]; ba[e]=b2[e]; ix=np.where(id.ravel()>=0)[0]; f=id.ravel()[ix]; b=ba.reshape(-1,2)[ix]; b=np.clip(np.stack([b[:,0],b[:,1],1-b[:,0]-b[:,1]],1),-.05,1.05).astype(f32); at=lambda A,I:(A[I[f]]*b[...,None]).sum(1).astype(f32)
    return {'ix':ix,'f':f,'P':at(M['V'],M['F']),'N':nrm(at(N,M['F'])),'uv':at(M['T'],M['FT']),'va':[at(a if a.ndim>1 else a[:,None],M['F']) for a in M.get('va',[])],'size':size}
def sample(img,uv):
    """bilinear; img HxWxC float, uv in MH convention (v up)"""
    h,w=img.shape[:2]; x=(uv[:,0]%1*w-.5).astype(f32); y=((1-uv[:,1])%1*h-.5).astype(f32); n=len(x); W_=4096; pad=(-n)%W_; x=np.pad(x,(0,pad)).reshape(-1,W_); y=np.pad(y,(0,pad)).reshape(-1,W_); o=cv2.remap(img,x,y,cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP); return o.reshape(-1,*o.shape[2:])[:n]
def toimg(tx,a,fill=0.,dil=10):
    s=tx['size']; a=np.asarray(a,f32); I=np.full((s*s,)+a.shape[1:],fill,f32); I[tx['ix']]=a; m=np.zeros(s*s,np.uint8); m[tx['ix']]=1; return fast.dilate(I.reshape((s,s)+a.shape[1:]),m.reshape(s,s),dil)[0]
def normalmap(tx,h,M,extra=None,strength=1.):
    """height (m) per texel → tangent normal map (OpenGL, green up). uses true texel size from rest positions"""
    s=tx['size']; H=toimg(tx,h); P=toimg(tx,tx['P']); m=np.zeros(s*s,bool); m[tx['ix']]=1; m=m.reshape(s,s); dx=lambda A:(np.roll(A,-1,1)-np.roll(A,1,1))/2; dy=lambda A:(np.roll(A,-1,0)-np.roll(A,1,0))/2; lx=np.maximum(np.linalg.norm(dx(P),axis=-1),1e-5); ly=np.maximum(np.linalg.norm(dy(P),axis=-1),1e-5); med=np.median(lx[m]); lx=np.clip(lx,med*.35,med*6); ly=np.clip(ly,med*.35,med*6)
    nx=-dx(H)/lx*strength; ny=dy(H)/ly*strength; e=cv2.erode(m.astype(np.uint8),np.ones((3,3),np.uint8))>0; nx[~e]=0; ny[~e]=0; k=np.clip(1/np.maximum(np.hypot(nx,ny)/1.6,1),0,1); nx*=k; ny*=k
    if extra is not None: nx=nx+extra[...,0]; ny=ny+extra[...,1]
    n=nrm(np.stack([nx,ny,np.ones_like(nx)],-1)); n[~m]=C(0,0,1); n=fast.dilate(n.astype(f32),e.astype(np.uint8),10)[0]; return nrm(n)*.5+.5
def ambient(V,N,occ,n=40,dist=.35,seed=1):
    """vertex AO against (V,F) occluders"""
    F=np.concatenate([o[1]+k for o,k in zip(occ,np.cumsum([0]+[len(o[0]) for o in occ[:-1]]))]); A=np.concatenate([o[0] for o in occ]); tm=trimesh.Trimesh(A,F,process=False); r=np.random.default_rng(seed); d=nrm(r.normal(size=(n,3))); acc=np.zeros(len(V)); q=trimesh.ray.ray_pyembree.RayMeshIntersector(tm)
    for x in d:
        v=nrm(N+x*.98); h=q.intersects_first(V+N*.0015,v); loc=h>=0;
        # distance falloff via second query on hits only
        if loc.any(): c=A[F[h[loc]]].mean(1); dd=np.linalg.norm(c-V[loc],axis=1); acc[loc]+=1-ss(dist*.4,dist,dd)
    return (1-acc/n).astype(f32)

# ───────── hair cards ─────────
def strand_sheet(sz,cols,rgb,seed,n=64,matted=.6):
    """RGBA strand clumps, root at top. cols variants side by side; returns (h=.75*sz, w=sz)"""
    r=np.random.default_rng(seed); H=int(sz*.75); k=2; w=sz*k; h=H*k; A=np.zeros((h,w),np.uint8); L_=np.full((h,w),128,np.uint8); cw=w/cols
    for c in range(cols):
        nc=int(r.integers(4,8)); cc=np.sort(r.uniform(.16,.84,nc)); tl=r.uniform(.6,1.,nc)
        for i in range(n):
            u0=r.uniform(.07,.93); j=np.abs(cc-u0).argmin(); ln=np.clip(tl[j]*r.uniform(.72,1.02),.3,1.); t=np.linspace(0,1,26); pull=matted*t**1.3*r.uniform(.6,1.05); u=u0*(1-pull)+(cc[j]+r.normal(0,.018))*pull+.030*np.sin(t*r.uniform(3,9)+r.uniform(0,6))*t+r.normal(0,.05)*t*t*(r.random()<.25); y=t*ln*(h-4)
            pts=np.round(np.stack([(c+np.clip(u,.02,.98))*cw,y],1)*16).astype(np.int32); v=int(np.clip(r.normal(128,34),40,235))
            for a in range(25): th=max(1,int(round((3.4 if matted>.3 else 2.6)*k*sz/1024*(1-.75*t[a])*(.7+.6*r.random()*0+.3)))); cv2.line(A,tuple(pts[a]),tuple(pts[a+1]),255,th,cv2.LINE_AA,4); cv2.line(L_,tuple(pts[a]),tuple(pts[a+1]),v,th,cv2.LINE_AA,4)
    A=cv2.resize(A,(sz,H),interpolation=cv2.INTER_AREA).astype(f32)/255; L_=cv2.resize(L_,(sz,H),interpolation=cv2.INTER_AREA).astype(f32)/128; yy=np.linspace(0,1,H)[:,None]; c=np.array(rgb,f32)*(L_*(.34+.72*ss(0,.5,yy)))[...,None]; A=A*np.clip((yy*1.0)/.20+r.random((1,sz)).astype(f32)*.45-.05,0,1); return np.dstack([c,A]).astype(f32),L_
def hair_cards(V,F,N,region,L,seed,n=340,length=.06,width=.017,cols=6,seg=4,grav=.35,lift=.006,part=0.,loss=.3,curl=.25,crown=(0,.0,-.045),fringe=1.,rlen=None,veil=.08,coll=None):
    """cards rooted on head surface where region(points,normals)->bool. returns mesh dict with Nv + Tg (0..1, .75) """
    r=np.random.default_rng(seed); a,b,c=V[F].transpose(1,0,2); ar=np.linalg.norm(np.cross(b-a,c-a),axis=1); q=r.choice(len(F),60000,p=ar/ar.sum()); u=r.random((60000,2)); k=u.sum(1)>1; u[k]=1-u[k]; w=np.stack([1-u.sum(1),u[:,0],u[:,1]],1)[...,None]; P=(V[F[q]]*w).sum(1); Nn=nrm((N[F[q]]*w).sum(1)); kd=cKDTree(P); ok=region(P,Nn); ls=fast.fbm(P.astype(f32),13,3,.6,seed); ok&=ls>-.55+loss*.9-.1*r.random(len(P)); I=np.where(ok)[0]; r.shuffle(I)
    P2,N2=(P,Nn) if coll is None else (np.concatenate([P[::3],coll[0]]),np.concatenate([Nn[::3],coll[1]])); kd=cKDTree(P2); avoid=length>.1
    # blue-noise-ish pick
    pick=[]; rad=np.sqrt(max(1,len(I))/60000*ar.sum()/n)*.75; g={}
    for i in I:
        key=tuple((P[i]/rad).astype(int)); 
        if any(np.linalg.norm(P[i]-P[j])<rad for dx in(-1,0,1) for dy in(-1,0,1) for dz in(-1,0,1) for j in g.get((key[0]+dx,key[1]+dy,key[2]+dz),())): continue
        g.setdefault(key,[]).append(i); pick.append(i)
        if len(pick)>=n: break
    I=np.array(pick); m=len(I); free=r.random(m)<veil; top=P[P[:,1].argmax()]; cr=np.array([crown[0]+part,top[1]+crown[1],top[2]+crown[2]]); p=P[I].copy(); nn=Nn[I]; rad_=p-cr; d=rad_-nn*(rad_*nn).sum(1,keepdims=True); d=nrm(nrm(d)+r.normal(0,curl,(m,3))+np.array([0,0,-.25*(1-fringe)])); fb=ss(L['zface']-.13,L['zface']-.05,p[:,2])*np.clip((length-.05)/.08,0,1); d=nrm(d+np.stack([np.sign(p[:,0]+r.normal(0,.006,m)-.008)*fb*1.7,0*fb,-.25*fb],1)); d=nrm(d-nn*(d*nn).sum(1,keepdims=True)); ln=length*r.uniform(.65,1.25,m)*(1 if avoid else 1-.35*ss(L['zface']-.10,L['zface']-.05,p[:,2]))*(rlen(p) if rlen else 1); lf=lift*r.uniform(.25,1.5,m); pts=[p-nn*.002]; ns=[nn]; wd=[]; cur=p+nn*lf[:,None]*.4
    for s in range(seg):
        dn=nrm(d+np.array([0,-grav*(s+1)/seg*1.6,0])+r.normal(0,curl*.35,(m,3))); cur=cur+dn*(ln/seg)[:,None]; _,j=kd.query(cur); sd=((cur-P2[j])*N2[j]).sum(1); need=lf*(1+.5*s)*.8; push=np.maximum(0,need-sd); push=np.where(np.linalg.norm(cur-P2[j],axis=1)<.06,push,0); cur=cur+N2[j]*push[:,None]; fz=(cur[:,2]>L['zface']-.062)&(cur[:,1]<L['el'][1]+.022)&(cur[:,1]>L['lip'][1]-.075)&(np.abs(cur[:,0])<.060)&~free&avoid; sx=np.where(np.abs(cur[:,0])<.004,np.where(r.random(m)<.5,-1,1),np.sign(cur[:,0])); tgx=sx*(.056+.012*r.random(m)); bk=np.clip((L['el'][1]+.045-cur[:,1])/.05,0,1); cur[:,0]=np.where(fz,cur[:,0]+(tgx-cur[:,0])*.5,cur[:,0]); cur[:,2]=np.where(fz,cur[:,2]-.012*bk,cur[:,2]); d=nrm(cur-pts[-1]); pts.append(cur.copy()); ns.append(nrm(N2[j]+.35*r.normal(0,1,(m,3))*(s>1)*.3))
    pts=np.stack(pts,1); ns=np.stack(ns,1); dd=np.gradient(pts,axis=1); wv=nrm(np.cross(dd,ns)); wt=width*r.uniform(.7,1.3,m)[:,None]*np.linspace(1.,.8,seg+1)[None]; tw=r.normal(0,.35,m)[:,None,None]*np.linspace(0,1,seg+1)[None,:,None]; wv=nrm(wv+tw*ns)
    A=pts-wv*wt[...,None]/2; B=pts+wv*wt[...,None]/2; Vv=np.stack([A,B],2).reshape(-1,3); Nv=np.repeat(ns,2,axis=1).reshape(-1,3); col=r.integers(0,cols,m); fl=r.random(m)<.5; t=np.linspace(0,1,seg+1)*.985+.005; u0=(col+.02)/cols; u1=(col+.98)/cols; u0,u1=np.where(fl,u1,u0),np.where(fl,u0,u1); T=np.stack([np.stack([np.repeat(u0[:,None],seg+1,1),np.repeat(u1[:,None],seg+1,1)],2),np.repeat(np.tile(t*.75,(m,1))[...,None],2,2)],-1).reshape(-1,2)
    b=(np.arange(m)[:,None]*(seg+1)*2+np.arange(seg)[None]*2).reshape(-1,1); F_=np.concatenate([b+[0,2,1],b+[1,2,3]]).astype(np.int32); X=np.zeros((len(Vv),len(J)),f32); X[:,JI['head']]=1; low=np.clip((SP[JI['neck'],1]+.05-Vv[:,1])/.10,0,.8); X[:,JI['neck']]=low; X[:,JI['head']]=1-low
    return dict(V=Vv.astype(f32),F=F_,T=T.astype(f32),FT=F_,X=X,Tg=T.astype(f32),Nv=Nv.astype(f32),va=[],fa=np.zeros(len(F_),int))
