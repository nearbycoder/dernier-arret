"""Geometry kernel for the station. Everything is authored in GAME coords (Y up, metres). Pure numpy: no bpy here.
Builder collects patches per (group, material). A patch owns one lightmap chart (rectangle in metres) or none (probe-lit)."""
import numpy as np, json, struct, os
np.seterr(over='ignore')
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); W=f'{ROOT}/work/level'
A=lambda *x:np.array(x,dtype=np.float64)
def norm(v): return v/np.maximum(1e-9,np.linalg.norm(v,axis=-1,keepdims=True))
# ── noise ───────────────────────────────────────────────────────────────
def _h(i,j,k,s):
    n=(np.asarray(i,np.int64)*73856093)^(j.astype(np.int64)*19349663)^(k.astype(np.int64)*83492791)^(int(s)*2654435761&0x7fffffffffff)
    n=(n^(n>>13))*1274126177; n&=0x7fffffff; n=(n^(n>>16)); return (n&0xffff)/65535.
def vnoise(P,seed=0):
    P=np.asarray(P,float); f=np.floor(P); i=f.astype(np.int64); t=P-f; t=t*t*t*(t*(t*6-15)+10); r=0
    for a in(0,1):
        for b in(0,1):
            for c in(0,1):
                w=(t[...,0] if a else 1-t[...,0])*(t[...,1] if b else 1-t[...,1])*(t[...,2] if c else 1-t[...,2])
                r=r+w*_h(i[...,0]+a,i[...,1]+b,i[...,2]+c,seed)
    return r  # 0..1
def fbm(P,scale=1.,oct=4,seed=0,gain=.5):
    P=np.asarray(P,float)*scale; r=0; a=1; s=0
    for o in range(oct): r=r+a*vnoise(P*2**o+o*17.3,seed+o); s+=a; a*=gain
    return r/s
def P3(x,y=0,z=0): return np.stack(np.broadcast_arrays(np.asarray(x,float),np.asarray(y,float),np.asarray(z,float)),-1)
def sstep(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def rotY(a): c,s=np.cos(a),np.sin(a); return A([c,0,s],[0,1,0],[-s,0,c])
def rotX(a): c,s=np.cos(a),np.sin(a); return A([1,0,0],[0,c,-s],[0,s,c])
def rotZ(a): c,s=np.cos(a),np.sin(a); return A([c,-s,0],[s,c,0],[0,0,1])
def quat(R):
    from scipy.spatial.transform import Rotation; return [float(x) for x in Rotation.from_matrix(R).as_quat()]
class Builder:
    def __init__(s): s.p=[]; s.xf=None; s.group='misc'; s.lm=True; s.dens=1.; s.mask=None
    def raw(s,mat,P,F,UV,LM=None,wh=None,N=None,M=None,dens=None,group=None,surf=None,share=None):
        """P n×3, F m×3, UV n×2, LM n×2 metres in own chart, wh chart size"""
        P=np.asarray(P,float).reshape(-1,3); F=np.asarray(F,np.int64).reshape(-1,3); UV=np.asarray(UV,float).reshape(-1,2)
        if len(F)==0: return
        if s.xf is not None: R,t=s.xf; P=P@R.T+t; N=None if N is None else N@R.T
        gN=N is not None
        if N is None:
            fn=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]); N=np.zeros_like(P)
            for c in range(3): np.add.at(N,F[:,c],fn)
            N=norm(N)
        N=np.asarray(N,float).reshape(-1,3); fn=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]); bad=(fn*N[F].sum(1)).sum(1)<0
        if gN: F=F.copy(); F[bad]=F[bad][:,::-1]
        use=s.lm and LM is not None
        s.p.append(dict(g=group or s.group,m=mat,P=P,F=F,UV=UV,LM=np.asarray(LM,float).reshape(-1,2) if use else None,wh=tuple(wh) if use and share is None else None,N=np.asarray(N,float).reshape(-1,3),M=M if M is not None else None,d=(dens or s.dens),mk=s.mask,sh=share)); return s.p[-1]
    def grid(s,mat,P,UV,flip=False,keep=None,**k):
        """P h×w×3. chart from edge lengths. keep: (h-1)×(w-1) bool"""
        P=np.asarray(P,float); h,w=P.shape[:2]
        du=np.linalg.norm(np.diff(P,axis=1),axis=-1).mean(0); dv=np.linalg.norm(np.diff(P,axis=0),axis=-1).mean(1)
        u=np.r_[0,np.cumsum(du)]; v=np.r_[0,np.cumsum(dv)]; LM=np.stack(np.meshgrid(u,v),-1)
        i=np.arange(h*w).reshape(h,w); q=np.stack([i[:-1,:-1],i[:-1,1:],i[1:,1:],i[1:,:-1]],-1)
        if keep is not None: q=q[keep]
        q=q.reshape(-1,4); F=np.r_[q[:,[0,1,2]],q[:,[0,2,3]]]
        if flip: F=F[:,::-1]
        M=k.pop('M',None)
        if M is not None: M=np.asarray(M).reshape(-1,3)
        if keep is not None:
            us=np.unique(F); mp=np.full(h*w,-1); mp[us]=np.arange(len(us)); F=mp[F]; P=P.reshape(-1,3)[us]; UV=np.asarray(UV).reshape(-1,2)[us]; LM=LM.reshape(-1,2)[us]
            if M is not None: M=M[us]
            if len(us)==0: return
            LM=LM-LM.min(0); u=[LM[:,0].max()]; v=[LM[:,1].max()]
        s.raw(mat,P,F,UV,LM,(u[-1],v[-1]),M=M,**k)
    def plane(s,mat,o,eu,ev,nu=1,nv=1,uvs=1.,uvo=(0,0),**k):
        """rectangle origin o, edges eu,ev ; normal = eu×ev"""
        o,eu,ev=map(lambda q:np.asarray(q,float),(o,eu,ev)); a,b=np.meshgrid(np.linspace(0,1,nu+1),np.linspace(0,1,nv+1))
        P=o+a[...,None]*eu+b[...,None]*ev; UV=np.stack([a*np.linalg.norm(eu)/uvs+uvo[0],b*np.linalg.norm(ev)/uvs+uvo[1]],-1); s.grid(mat,P,UV,**k)
    def box(s,mat,c,size,R=None,bev=.004,uvs=1.,uvo=None,skip='',**k):
        """bevelled box, 6 charts (chamfers belong to two of the faces). skip: subset of 'xXyYzZ' (lower = negative side)"""
        c=np.asarray(c,float); h=np.asarray(size,float)/2; R=np.eye(3) if R is None else R; b=min(bev,*(h*.45)); rng=np.random.default_rng(int(abs(c.sum()*1e4))%2**32); uo=rng.random(2) if uvo is None else uvo
        for ax in range(3):
            for sg in(-1,1):
                if 'xyz'[ax] in skip and sg<0 or 'XYZ'[ax] in skip and sg>0: continue
                a1,a2=(ax+1)%3,(ax+2)%3
                g=[]; n=[]
                for v in(-1,-.999,.999,1):
                    for u in(-1,-.999,.999,1):
                        p=np.zeros(3); nn=np.zeros(3); eu,ev=abs(u)==1,abs(v)==1
                        p[ax]=sg*(h[ax]-(b*.5 if (eu or ev) else 0)); p[a1]=np.sign(u)*(h[a1]-(b*.5 if eu else b)); p[a2]=np.sign(v)*(h[a2]-(b*.5 if ev else b))
                        nn[ax]=sg; nn[a1]=np.sign(u)*eu; nn[a2]=np.sign(v)*ev; g.append(p); n.append(nn/np.linalg.norm(nn))
                g=np.array(g).reshape(4,4,3); n=np.array(n).reshape(4,4,3)
                uv=np.stack([g[...,a1],g[...,a2]] if a1!=1 else [g[...,a2],g[...,a1]],-1)/uvs+uo
                s.grid(mat,g@R.T+c,uv,flip=sg<0,N=n.reshape(-1,3)@R.T,**k)
    def sweep(s,mat,prof,path,ups=None,closed=False,uvs=1.,uvo=(0,0),sharp=40,flip=False,uvx=None,cap=False,**k):
        """prof k×2 (side,up) swept on path n×3. split at sharp angles. ups: up vector(s)"""
        prof=np.asarray(prof,float); path=np.asarray(path,float); n=len(path)
        T=np.gradient(path,axis=0) if n>2 else np.repeat((path[-1]-path[0])[None],n,0); T=norm(T); U=np.broadcast_to(np.asarray(A(0,1,0) if ups is None else ups,float),(n,3)).copy()
        S=norm(np.cross(T,U)); U=norm(np.cross(S,T)); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
        if closed: prof=np.r_[prof,prof[:1]]
        d=norm(np.diff(prof,axis=0)); pl=np.r_[0,np.cumsum(np.linalg.norm(np.diff(prof,axis=0),axis=1))]
        cuts=[0]+[i for i in range(1,len(prof)-1) if np.degrees(np.arccos(np.clip(d[i-1]@d[i],-1,1)))>sharp]+[len(prof)-1]
        for a,b in zip(cuts,cuts[1:]):
            q=prof[a:b+1]; P=path[None]+q[:,0][:,None,None]*S[None]+q[:,1][:,None,None]*U[None]
            v=(pl[a:b+1] if uvx is None else np.asarray(uvx)[a:b+1]*uvs); UV=np.stack([np.broadcast_to(L/uvs+uvo[0],P.shape[:2]),np.broadcast_to(v[:,None]/uvs+uvo[1],P.shape[:2])],-1); s.grid(mat,P,UV,flip=flip,**k)
        if cap:
            for e,fl in((0,False),(n-1,True)):
                P=path[e]+prof[:,:1]*S[e]+prof[:,1:]*U[e]; c=P.mean(0); m=len(prof)-(1 if closed else 0); Q=np.r_[P[:m],c[None]]; F=np.array([[i,(i+1)%m,m] for i in range(m)]); F=F[:,::-1] if fl^flip else F
                l=np.r_[prof[:m],prof[:m].mean(0)[None]]; l=l-l.min(0); s.raw(mat,Q,F,l/uvs,l,l.max(0)+1e-3,**k)
    def tube(s,mat,path,r,sides=8,uvs=.5,**k):
        a=np.linspace(0,2*np.pi,sides+1)[:-1]; s.sweep(mat,np.stack([np.cos(a)*r,np.sin(a)*r],-1),path,closed=True,sharp=180,uvs=uvs,flip=k.pop('flip',False),**k)
    def cyl(s,mat,a,b,r,sides=12,cap=True,**k):
        a,b=map(lambda q:np.asarray(q,float),(a,b)); d=norm(b-a); up=A(1,0,0) if abs(d[1])>.9 else A(0,1,0); s.tube(mat,np.stack([a,b]),r,sides,ups=up,cap=cap,**k)
    def scan(s,mat,P,F,UV,lm=True,N=None,density_m=None,**k):
        """arbitrary mesh, chart by xatlas"""
        if not(lm and s.lm): s.raw(mat,P,F,UV,N=N,**k); return
        import xatlas
        at=xatlas.Atlas(); at.add_mesh(np.asarray(P,np.float32),np.asarray(F,np.uint32)); co=xatlas.ChartOptions(); co.max_iterations=1; co.max_cost=4.; po=xatlas.PackOptions(); po.padding=3; po.texels_per_unit=48*s.dens; po.bruteForce=False; at.generate(co,po)
        vm,ix,uv=at[0]; wh=A(at.width,at.height)/48/s.dens; s.raw(mat,np.asarray(P)[vm],ix.astype(np.int64),np.asarray(UV)[vm],uv*wh,wh,N=None if N is None else np.asarray(N)[vm],**k)
# ── chart packing (skyline) ──────────────────────────────────────────────
def pack(patches,size=4096,tpm=48.,pad=3,shrink=.985):
    ps=[p for p in patches if p['LM'] is not None and p['sh'] is None]
    while True:
        r=[]
        for i,p in enumerate(ps):
            t=tpm*p['d']; w,h=max(2,np.ceil(p['wh'][0]*t)+1),max(2,np.ceil(p['wh'][1]*t)+1); rot=w<h; r.append((int(max(w,h))+2*pad,int(min(w,h))+2*pad,rot,i))
        r.sort(key=lambda x:(-x[1],-x[0])); ok=max(x[0] for x in r)<=size; sky=np.zeros(size,int); pos={}
        # shelf packing w/ best-fit; charts are mostly long rectangles
        shelves=[]; y=0
        if ok:
            for w,h,rot,i in r:
                best=None
                for sh in reversed(shelves[-400:]):
                    if sh[2]+w<=size and h<=sh[1] and (best is None or sh[1]-h<best[1]-h): best=sh
                if best is None or (best[1]-h>best[1]*.35 and y+h<=size):
                    if y+h>size:
                        if best is None: ok=False; break
                    else: best=[y,h,0]; shelves.append(best); y+=h
                pos[i]=(best[2],best[0],w,h,rot); best[2]+=w
        if ok: break
        tpm*=shrink
    for i,(x,y0,w,h,rot) in pos.items():
        p=ps[i]; p['_x']=(tpm*p['d'],rot,x,y0)
    for p in patches:
        if p['LM'] is None: continue
        t,rot,x,y0=(p['sh'] or p)['_x']; l=p['LM']*t; l=l[:,::-1] if rot else l; p['UV2']=(l+[x+pad+.75,y0+pad+.75])/size
    print(f'lightmap pack: {len(ps)} charts, {tpm:.1f} texel/m = {100/tpm:.2f} cm, fill {sum(a*b for a,b,_,_ in r)/size**2:.2f}'); return tpm
def merge(patches):
    out={}
    for p in patches: out.setdefault((p['g'],p['m']),[]).append(p)
    res={}
    for k,ps in out.items():
        o=0; F=[]
        for p in ps: F.append(p['F']+o); o+=len(p['P'])
        c=lambda q:np.concatenate([p[q] for p in ps])
        r=dict(P=c('P'),N=c('N'),UV=c('UV'),F=np.concatenate(F)); r['M']=np.concatenate([p['M'] if p['M'] is not None else np.zeros((len(p['P']),3)) for p in ps])
        r['UV2']=c('UV2') if all('UV2' in p for p in ps) else None; res[k]=r
    return res
def tangents(P,N,UV,F):
    e1,e2=P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]; d1,d2=UV[F[:,1]]-UV[F[:,0]],UV[F[:,2]]-UV[F[:,0]]; r=d1[:,0]*d2[:,1]-d2[:,0]*d1[:,1]; r=np.where(abs(r)<1e-12,1e-12,r)[:,None]
    ft=norm((e1*d2[:,1:]-e2*d1[:,1:])/r); fb=norm((e2*d1[:,:1]-e1*d2[:,:1])/r); T=np.zeros_like(P); B=np.zeros_like(P)
    for c in range(3): np.add.at(T,F[:,c],ft); np.add.at(B,F[:,c],fb)
    T=T-N*(N*T).sum(-1,keepdims=True); bad=np.linalg.norm(T,axis=-1)<1e-5; T[bad]=np.cross(N[bad],A(.3,.5,.8)); T=norm(T); w=np.where((np.cross(N,T)*B).sum(-1)<0,-1.,1.)
    return np.c_[T,w]
def write_glb(path,meshes,materials,extras=None):
    """meshes: {matname: merged dict} (one node per call entry list [(nodename,{mat:mesh})]); UV given with v up → flipped to glTF"""
    B=bytearray(); bv=[]; ac=[]; J=dict(asset=dict(version='2.0',generator='dernier-arret level'),scene=0,scenes=[dict(nodes=[])],nodes=[],meshes=[],materials=[],textures=[],images=[],samplers=[dict(magFilter=9729,minFilter=9987,wrapS=10497,wrapT=10497)],bufferViews=bv,accessors=ac,buffers=[]); mi={}; ii={}
    def acc(a,typ,ct,target,mm=False):
        while len(B)%4: B.append(0)
        bv.append(dict(buffer=0,byteOffset=len(B),byteLength=a.nbytes,target=target)); B.extend(a.tobytes()); d=dict(bufferView=len(bv)-1,componentType=ct,count=len(a),type=typ)
        if mm: d['min']=a.min(0).tolist(); d['max']=a.max(0).tolist()
        ac.append(d); return len(ac)-1
    def tex(u):
        if u not in ii: ii[u]=len(J['images']); J['images'].append(dict(uri=os.path.relpath(u,os.path.dirname(path)),name=os.path.basename(u))); J['textures'].append(dict(source=ii[u],sampler=0))
        return dict(index=ii[u])
    def mat(n):
        if n in mi: return mi[n]
        m=materials[n]; pb=dict(baseColorFactor=list(m.get('color',(1,1,1)))+[m.get('alpha',1.)],roughnessFactor=m.get('rough',1.),metallicFactor=m.get('metal',1. if m.get('arm') else 0.)); o=dict(name=n,pbrMetallicRoughness=pb,extras=dict(surface=m.get('surface','concrete'),kind=m.get('kind','arch'),detail=m.get('detail',True),wetness=m.get('wet',0.),grime=m.get('grime',0.),**m.get('extras',{})))
        if m.get('diff'): pb['baseColorTexture']=tex(m['diff'])
        if m.get('arm'): pb['metallicRoughnessTexture']=tex(m['arm']); o['occlusionTexture']=tex(m['arm'])
        if m.get('nor'): o['normalTexture']=dict(tex(m['nor']),scale=m.get('nscale',1.))
        if m.get('emit'): o['emissiveFactor']=[min(1.,c/max(m['emit'])) for c in m['emit']]; o['extensions']={'KHR_materials_emissive_strength':dict(emissiveStrength=float(max(m['emit'])))}; J['extensionsUsed']=['KHR_materials_emissive_strength']
        if m.get('emit') and m.get('emitTex'): o['emissiveTexture']=tex(m['emitTex'])
        if m.get('mode'): o['alphaMode']=m['mode']; o.update(alphaCutoff=.5) if m['mode']=='MASK' else None
        if m.get('two'): o['doubleSided']=True
        mi[n]=len(J['materials']); J['materials'].append(o); return mi[n]
    for name,ms in meshes:
        pr=[]
        for mn,m in ms.items():
            P=m['P'].astype(np.float32); T=tangents(m['P'],m['N'],m['UV'],m['F']); uv=m['UV'].copy(); uv-=np.floor(uv.min(0)); uv[:,1]=1-uv[:,1]
            at=dict(POSITION=acc(P,'VEC3',5126,34962,True),NORMAL=acc(m['N'].astype(np.float32),'VEC3',5126,34962),TANGENT=acc(T.astype(np.float32),'VEC4',5126,34962),TEXCOORD_0=acc(uv.astype(np.float32),'VEC2',5126,34962))
            if m.get('UV2') is not None: at['TEXCOORD_1']=acc(m['UV2'].astype(np.float32),'VEC2',5126,34962)
            c=(np.clip(np.c_[m['M'],np.ones(len(P))],0,1)*255+.5).astype(np.uint8); at['COLOR_0']=acc(c,'VEC4',5121,34962); ac[-1]['normalized']=True
            pr.append(dict(attributes=at,indices=acc(m['F'].astype(np.uint32).ravel(),'SCALAR',5125,34963),material=mat(mn)))
        J['meshes'].append(dict(name=name,primitives=pr)); J['nodes'].append(dict(name=name,mesh=len(J['meshes'])-1)); J['scenes'][0]['nodes'].append(len(J['nodes'])-1)
    if not J['images']: [J.pop(k) for k in('images','textures')]
    while len(B)%4: B.append(0)
    J['buffers']=[dict(byteLength=len(B))]; js=json.dumps(J,separators=(',',':')).encode(); js+=b' '*((-len(js))%4); os.makedirs(os.path.dirname(path),exist_ok=True)
    open(path,'wb').write(struct.pack('<4sII',b'glTF',2,28+len(js)+len(B))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(B),b'BIN\0')+B)
def verts_uv2(path):
    """(position, TEXCOORD_1) of every vertex, world space (statics have at most a node TRS from quantisation)"""
    b=open(path,'rb').read(); jl=struct.unpack_from('<I',b,12)[0]; j=json.loads(b[20:20+jl]); bn=b[20+jl+8:]; CT={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5126:'<f4'}; NC=dict(VEC2=2,VEC3=3); P=[]; U=[]
    def ga(i):
        a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; dt=np.dtype(CT[a['componentType']]); n=NC[a['type']]; st=v.get('byteStride') or dt.itemsize*n; r=np.ndarray((a['count'],n),dt,bn,v.get('byteOffset',0)+a.get('byteOffset',0),(st,dt.itemsize)).astype(float); return r/np.iinfo(dt).max if a.get('normalized') else r
    for n in j['nodes']:
        if 'mesh' not in n: continue
        assert 'rotation' not in n and 'matrix' not in n
        for p in j['meshes'][n['mesh']]['primitives']:
            if 'TEXCOORD_1' in p['attributes']: P.append(ga(p['attributes']['POSITION'])*np.array(n.get('scale',[1,1,1.]))+np.array(n.get('translation',[0,0,0.]))); U.append(ga(p['attributes']['TEXCOORD_1']))
    return (np.concatenate(P),np.concatenate(U)) if P else (np.zeros((0,3)),np.zeros((0,2)))
def uv2_print(path):
    import hashlib; P,U=verts_uv2(path); return hashlib.sha1(np.c_[P,U].astype('<f4').tobytes()).hexdigest()[:16]
def read_glb(path):
    """minimal loader → list of (matname,P,N,UV,F) world space, + image bytes per material {mat:{diff,nor,arm}}"""
    b=open(path,'rb').read(); jl=struct.unpack_from('<I',b,12)[0]; j=json.loads(b[20:20+jl]); bn=b[20+jl+8:]; CT={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}; NC=dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4,MAT4=16)
    def ga(i):
        a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; o=v.get('byteOffset',0)+a.get('byteOffset',0); dt=np.dtype(CT[a['componentType']]); n=NC[a['type']]; st=v.get('byteStride') or dt.itemsize*n
        return np.ndarray((a['count'],n),dt,bn,o,(st,dt.itemsize)).copy()
    out=[]
    def mt(n):
        if 'matrix' in n: return np.array(n['matrix'],float).reshape(4,4).T
        from scipy.spatial.transform import Rotation; M=np.eye(4); M[:3,:3]=Rotation.from_quat(n.get('rotation',[0,0,0,1])).as_matrix()*np.array(n.get('scale',[1,1,1.])); M[:3,3]=n.get('translation',[0,0,0]); return M
    def go(i,M):
        n=j['nodes'][i]; M=M@mt(n)
        if 'mesh' in n:
            for p in j['meshes'][n['mesh']]['primitives']:
                at=p['attributes']; P=ga(at['POSITION']).astype(float); N=ga(at['NORMAL']).astype(float) if 'NORMAL' in at else None; uv=ga(at['TEXCOORD_0']).astype(float) if 'TEXCOORD_0' in at else np.zeros((len(P),2)); F=ga(p['indices']).reshape(-1,3).astype(np.int64) if 'indices' in p else np.arange(len(P)).reshape(-1,3)
                uv=np.c_[uv[:,0],1-uv[:,1]]; mn=j['materials'][p['material']]['name'] if 'material' in p else 'none'
                out.append((mn,P@M[:3,:3].T+M[:3,3],None if N is None else norm(N@np.linalg.inv(M[:3,:3])),uv,F))
        for c in n.get('children',[]): go(c,M)
    for r in j['scenes'][j.get('scene',0)]['nodes']: go(r,np.eye(4))
    return out,j,bn
