"""hand.py — pose lab for the arms: FK + skinning on work/weapons/<id>.glb, gun distance field, contact energy, quick CPU renders.
Pose of a hand = wrist 4x4 (root space) + angles per finger joint (deg): flex (closes the hand), spread, twist, measured from the bind pose."""
import sys,os; sys.path.insert(0,os.path.dirname(__file__)); import numpy as np; from glbio import *; from rast import rast,interp,look
from scipy.ndimage import distance_transform_edt as edt,map_coordinates; from scipy.spatial import cKDTree
FN=['thumb','point','middle','ring','pink']; un=lambda v:v/np.maximum(1e-12,np.linalg.norm(v,axis=-1,keepdims=True))
def rv(v):
    a=np.linalg.norm(v); 
    if a<1e-12: return np.eye(3)
    k=v/a; K=np.array([[0,-k[2],k[1]],[k[2],0,-k[0]],[-k[1],k[0],0]]); return np.eye(3)+np.sin(a)*K+(1-np.cos(a))*K@K
def T4(R,t): M=np.eye(4); M[:3,:3]=R; M[:3,3]=t; return M
class Rig:
    def __init__(s,wid,path=None):
        s.g=g=Glb(path or f'work/weapons/{wid}.glb'); s.wid=wid; s.ix={n:i for i,n in enumerate(g.names)}; s.L={i:trs(n.get('translation',[0,0,0]),n.get('rotation',[0,0,0,1]),n.get('scale',[1,1,1])) for i,n in enumerate(g.nodes)}; s.W0=s.fk(s.L)
        a=g.j['meshes'][g.nodes[s.ix['arms']]['mesh']]['primitives'][0]['attributes']; pr=g.j['meshes'][g.nodes[s.ix['arms']]['mesh']]['primitives'][0]; s.P=g.acc(a['POSITION']).astype(float); s.N=g.acc(a['NORMAL']).astype(float); s.F=g.acc(pr['indices']).reshape(-1,3).astype(int); s.J=g.acc(a['JOINTS_0']).astype(int); s.Wt=g.acc(a['WEIGHTS_0']).astype(float); s.uv=g.acc(a['TEXCOORD_0'])
        sk=g.j['skins'][0]; s.jn=[g.names[i] for i in sk['joints']]; s.jid=sk['joints']; s.ibm=g.acc(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1).astype(float); s.B={n:np.linalg.inv(m) for n,m in zip(s.jn,s.ibm)}
        dom=s.J[np.arange(len(s.J)),s.Wt.argmax(1)]; s.dom=np.array(s.jn)[dom]; s.side=np.array([n[0] for n in s.dom]); s.axes={}
        for sd in 'LR':
            p=lambda n:s.B[f'{sd}_{n}'][:3,3]; f=un(p('middle1')-p('wrist')); x=p('point1')-p('pink1'); x=un(x-f*(x@f)); y=np.cross(x,f) if sd=='L' else np.cross(f,x) # x thumb side, y out of the back of the hand
            # back of hand: the curl of the bind fingers bends away from it
            s.axes[sd]=(x,y,f)
        s.jax={}
        for sd in 'LR':
            x,y,f=s.axes[sd]
            for fn in FN:
                for k in(1,2,3):
                    n=f'{sd}_{fn}{k}'; a=s.B[n][:3,3]; b=s.B[f'{sd}_{fn}{k+1}'][:3,3] if k<3 else None
                    if b is None: v=s.P[(s.dom==n)]; b=v[np.argmax((v-a)@un(a-s.B[f'{sd}_{fn}{k-1}'][:3,3]))]
                    d=un(b-a); lat=un(x-d*(x@d)) if fn!='thumb' else None
                    if fn=='thumb': # flexion swings the tip across the palm toward the index base
                        tgt=s.B[f'{sd}_middle1'][:3,3]+.0*y-y*.02-a; q=np.cross(d,un(tgt)); lat=-un(q)
                    if sd=='R': lat=-lat
                    s.jax[n]=(lat,un(np.cross(d,lat)),d)  # flex axis (+flex = close, rotation -flex about it), spread axis, twist axis; bind/world space
    def fk(s,L):
        g=s.g; W={}
        for i in g.order: W[i]=L[i] if g.parent[i]<0 else W[g.parent[i]]@L[i]
        return W
    def locals_from(s,W): return {i:W[i] if s.g.parent[i]<0 else np.linalg.inv(W[s.g.parent[i]])@W[i] for i in W}
    def clip(s,name,t,L=None):
        """locals at time t of a clip"""
        g=s.g; L=dict(L or s.L); a=[x for x in g.j['animations'] if x['name']==name][0]; T={}
        if not hasattr(s,'_c'): s._c={}
        if name not in s._c: s._c[name]=[(c['target']['node'],c['target']['path'],g.acc(a['samplers'][c['sampler']]['input']).ravel(),g.acc(a['samplers'][c['sampler']]['output'])) for c in a['channels']]
        for nd,p,tt,v in s._c[name]:
            k=int(np.clip(np.searchsorted(tt,t+1e-6)-1,0,len(tt)-1)); T.setdefault(nd,[None,None])[0 if p=='translation' else 1]=v[k].astype(float)
        for nd,(t_,q) in T.items(): L[nd]=trs(t_,q,[1,1,1])
        return L
    def skin(s,W,mask=None):
        M=np.array([W[j]@b for j,b in zip(s.jid,s.ibm)]); m=slice(None) if mask is None else mask; P=s.P[m]; J=s.J[m]; w=s.Wt[m]; w=w/w.sum(1,keepdims=True); Q=np.einsum('ij,ijkl->ikl',w,M[J]); return np.einsum('ikl,il->ik',Q[:,:3,:3],P)+Q[:,:3,3],un(np.einsum('ikl,il->ik',Q[:,:3,:3],s.N[m]))
    def part(s,names,W):
        P=[];F=[];n=0
        for nm in names:
            nd=s.g.nodes[s.ix[nm]]
            if 'mesh' not in nd: continue
            for p in s.g.j['meshes'][nd['mesh']]['primitives']:
                A=s.g.acc(p['attributes']['POSITION']).astype(float); M=W[s.ix[nm]]; P.append(A@M[:3,:3].T+M[:3,3]); F.append(s.g.acc(p['indices']).reshape(-1,3).astype(int)+n); n+=len(A)
        return np.concatenate(P),np.concatenate(F)
    # ── hand pose ↔ angles
    def fingers(s,W,sd,ang):
        """replace the finger joints of side sd: ang[joint short name]=(flex,spread,twist) deg from bind"""
        W=dict(W); ch=[f'{sd}_palm']+[f'{sd}_{f}{k}' for f in FN for k in(1,2,3)]; Bw=s.B[f'{sd}_wrist']
        for n in ch:
            par=s.g.names[s.g.parent[s.ix[n]]]; loc=np.linalg.inv(s.B[par])@s.B[n]; R=np.eye(3)
            if n[2:] in ang:
                fl,sp,tw=ang[n[2:]]; a,b,c=s.jax[n]; Ri=s.B[n][:3,:3].T; R=rv(Ri@b*np.radians(sp))@rv(Ri@c*np.radians(tw))@rv(-(Ri@a)*np.radians(fl))
            W[s.ix[n]]=W[s.ix[par]]@loc@T4(R,[0,0,0])
        return W
    def angles(s,W,sd):
        """rotation vectors (deg) of every finger joint relative to bind, expressed on (flex,spread,twist)"""
        o={}
        for f in FN:
            for k in(1,2,3):
                n=f'{sd}_{f}{k}'; par=s.g.names[s.g.parent[s.ix[n]]]; loc=np.linalg.inv(s.B[par])@s.B[n]; D=np.linalg.inv(loc)@np.linalg.inv(W[s.ix[par]])@W[s.ix[n]]; q=m2q(ortho(D)); a=2*np.arctan2(np.linalg.norm(q[:3]),q[3]); v=q[:3]/max(1e-9,np.linalg.norm(q[:3]))*np.degrees(a); w=s.B[n][:3,:3]@v; A=s.jax[n]; o[n[2:]]=tuple(round(float(x),1) for x in (-w@A[0],w@A[1],w@A[2]))
        return o
class SDF:
    """gun solid: every (y,z) column filled between its outermost surfaces along x (fine for a flat, symmetric object); metres, + outside"""
    def __init__(s,P,F,h=.0014,pad=.03,lo=None,hi=None):
        import hashlib; key=f'work/weapons/bin/sdf_{hashlib.md5(P.round(5).tobytes()+F.tobytes()+repr((h,pad,lo,hi)).encode()).hexdigest()[:12]}.npz'
        if os.path.exists(key): z=np.load(key); s.d,s.lo,s.h=z['d'],z['lo'],float(z['h']); return
        lo=np.maximum(P.min(0)-pad,-9 if lo is None else lo); hi=np.minimum(P.max(0)+pad,9 if hi is None else hi); n=np.ceil((hi-lo)/h).astype(int); X=np.stack([(P[:,2]-lo[2])/h,(P[:,1]-lo[1])/h,P[:,0]-lo[0]+1],1); id,u,v,z0=rast(X,F,int(n[2]),int(n[1])); X2=X.copy(); X2[:,2]=-(P[:,0]-lo[0])+10; id2,_,_,z1=rast(X2,F,int(n[2]),int(n[1]))
        a=np.where(id>=0,z0-1,9); b=np.where(id2>=0,10-z1,-9); xs=(np.arange(n[0])+.5)*h; occ=(xs[None,None]>=a[...,None])&(xs[None,None]<=b[...,None]); s.d=((edt(~occ)-edt(occ))*h).astype(np.float32); s.lo=lo; s.h=h; os.makedirs('work/weapons/bin',exist_ok=True); np.savez(key,d=s.d,lo=lo,h=h)
    def __call__(s,p): q=(p-s.lo)/s.h-.5; return map_coordinates(s.d,[q[:,1],q[:,2],q[:,0]],order=1,mode='nearest')
def render(parts,eye,at,W=560,H=420,fov=34,up=(0,1,0)):
    """parts: [(P,F,rgb)] → uint8 image, 3 lights, flat colours"""
    P=np.concatenate([p for p,_,_ in parts]); n=0; F=[];C=[]
    for p,f,c in parts: F.append(f+n); C.append(np.tile(np.array(c,float),(len(p),1))); n+=len(p)
    F=np.concatenate(F); C=np.concatenate(C); fn=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]); w=np.unique(P.round(5),axis=0,return_inverse=True)[1].ravel(); N=np.zeros((w.max()+1,3)); [np.add.at(N,w[F[:,k]],fn) for k in range(3)]; N=un(N)[w]
    ss=2; W2,H2=W*ss,H*ss; R=look(eye,at,up); c=(P-np.array(eye))@R.T; s=H2/2/np.tan(np.radians(fov)/2); X=np.c_[c[:,0]/np.maximum(c[:,2],1e-4)*s+W2/2,-c[:,1]/np.maximum(c[:,2],1e-4)*s+H2/2,c[:,2]]; ok=(c[:,2][F]>.02).all(1); id,u,v,z=rast(X,F[ok],W2,H2,True); m=id>=0; nn=un(interp(N,F[ok],id,u,v)[m]); co=interp(C,F[ok],id,u,v)[m]; V=-R[2]
    nn=np.where((nn@V)[:,None]<0,-nn,nn); l=.12+.75*np.clip(nn@un(V+.6*R[1]-.5*R[0]),0,1)+.25*np.clip(nn@un(R[0]-.3*R[1]),0,1); im=np.full((H2,W2,3),.12); im[m]=np.clip(co*l[:,None],0,1)**(1/2.2); 
    dz=np.abs(np.diff(z,axis=1,prepend=z[:,:1]))+np.abs(np.diff(z,axis=0,prepend=z[:1])); im[(dz>.006)&m]*=.45; return (im.reshape(H,ss,W,ss,3).mean((1,3))*255).astype(np.uint8)
VIEWS={'left':((-.5,0,.02),(0,-.03,.03)),'right':((.5,.02,0),(0,-.03,.03)),'front':((-.1,.02,-.55),(0,-.03,0)),'top':((0,.5,.1),(0,-.03,.03)),'back34':((-.2,.16,.34),(0,-.03,0)),'under':((-.22,-.4,.1),(0,-.03,.03)),'ads':((0,.055,.33),(0,.03,-1)),'hip':((-.075,.085,.31),(-.05,.0,-.4))}
FOVS={'back34':40,'ads':50,'hip':60}
def sheet(rig,W,out,views='left right front top back34 under ads hip',guns=('gun','slide','mag','trigger'),cols=4,sdf=None):
    from PIL import Image,ImageDraw
    A,_=rig.skin(W); L=rig.side[rig.F[:,0]]=='L'; G=[]
    for k,c in zip(guns,[(.32,.34,.36),(.5,.52,.55),(.55,.5,.3),(.7,.3,.2)]):
        if k in rig.ix: 
            try: p,f=rig.part([k],W); G.append((p,f,c))
            except ValueError: pass
    parts=[(A,rig.F[L],(.35,.55,.75)),(A,rig.F[~L],(.75,.52,.36))]+G; vs=views.split(); ims=[render(parts,*VIEWS[v],fov=FOVS.get(v,34),up=(0,0,-1) if v=='top' else (0,1,0)) for v in vs]; h,w=ims[0].shape[:2]; S=Image.new('RGB',(cols*w,-(-len(ims)//cols)*h))
    for i,im in enumerate(ims): S.paste(Image.fromarray(im),((i%cols)*w,i//cols*h)); ImageDraw.Draw(S).text((i%cols*w+6,i//cols*h+4),vs[i],fill=(255,180,90))
    S.save(out,quality=90)
# ───────── contact solver
from scipy.optimize import least_squares
VARS=[(f,1,0) for f in FN]+[(f,1,1) for f in FN]+[('thumb',1,2)]+[(f,k,0) for f in FN for k in(2,3)]
class Grip:
    """fits one hand to the gun (and to the other hand): contact patches pulled to distance 0, everything else kept outside, joints near a prior"""
    def __init__(s,rig,W,sd,sdf,other=True,step=5):
        s.r=rig; s.W=W; s.sd=sd; s.sdf=sdf; hv=np.array([n[2:] not in('arm','elbow') for n in rig.dom])&(rig.side==sd); s.hand=np.nonzero(hv)[0]; s.sub=s.hand[::step]
        x,y,f=rig.axes[sd]; W1=rig.fingers({**rig.fk(rig.L)},sd,{}) ; a=rig.fingers(W1,sd,{'middle1':(8,0,0)}); Rw=W1[rig.ix[sd+'_wrist']][:3,:3]@rig.B[sd+'_wrist'][:3,:3].T; d=Rw.T@(a[rig.ix[sd+'_middle3']][:3,3]-W1[rig.ix[sd+'_middle3']][:3,3]); s.palm=un(d-f*(d@f)); s.x,s.f=x,f
        nb=rig.N@s.palm; s.patch={}
        for fn in FN:
            for k in(1,2,3):
                n=f'{sd}_{fn}{k}'; ax=rig.jax[n]; pd=un(np.cross(ax[0],ax[2])); pd=pd if pd@(s.palm if fn!='thumb' else rig.B[f'{sd}_middle1'][:3,3]-rig.B[n][:3,3])>0 else -pd; m=(rig.dom==n)&(rig.N@pd>.8); s.patch[fn+str(k)]=np.nonzero(m)[0][::3]
        w=rig.B[sd+'_wrist'][:3,3]; q=(rig.P-w); u=q@f; v=q@x; pm=np.isin(rig.dom,[f'{sd}_wrist',f'{sd}_palm',f'{sd}_thumb1'])&(nb>.6); s.patch['heel']=np.nonzero(pm&(u>.012)&(u<.045))[0][::3]; s.patch['palm']=np.nonzero(pm&(u>.045)&(u<.09))[0][::3]; s.patch['web']=np.nonzero((rig.dom!=f'{sd}_elbow')&(rig.side==sd)&(u>.035)&(u<.075)&(v>.02)&(np.abs(nb)<.5)&np.isin(rig.dom,[f'{sd}_wrist',f'{sd}_thumb1',f'{sd}_point1']))[0][::2]
        s.tree=None
        if other:
            P,N=rig.skin(W); o=np.array([n[2:] not in('arm',) for n in rig.dom])&(rig.side!=sd); s.op=P[o]; s.on=N[o]; s.tree=cKDTree(s.op)
        s.H0=W[rig.ix[sd+'_wrist']].copy(); s.piv=s.H0[:3,3]+s.H0[:3,:3]@rig.B[sd+'_wrist'][:3,:3].T@(f*.06)
    def dist(s,p):
        d=s.sdf(p)
        if s.tree is not None: _,i=s.tree.query(p,k=3); e=(((p[:,None]-s.op[i])*s.on[i]).sum(2)).mean(1); r=np.linalg.norm(p-s.op[i[:,0]],axis=1); e=np.where(r>.012,r,e); d=np.minimum(d,e)
        return d
    def unpack(s,v):
        H=T4(rv(v[3:6]*.0174533)@s.H0[:3,:3],[0,0,0]); o=s.H0[:3,3]-s.piv; H[:3,3]=s.piv+rv(v[3:6]*.0174533)@o+v[:3]*.001; ang={}
        for (fn,k,c),a in zip(VARS,v[6:]): ang.setdefault(f'{fn}{k}',[0,0,0])[c]=a
        W=dict(s.W); W[s.r.ix[s.sd+'_wrist']]=H; return s.r.fingers(W,s.sd,ang)
    def solve(s,x0,contact,points,prior,keep=(1.,.35),pen=9.,it=60,free=None,verbose=0):
        """contact {patch: weight or (weight, offset m)} · points [(vertex patch or joint, target xyz, weight)] · prior 21 angles · keep = stiffness of wrist translation(mm)/rotation(deg)"""
        r=s.r; idx=np.unique(np.concatenate([s.sub]+[s.patch[k] for k in contact]+[s.patch[p] for p,_,_ in points if p in s.patch])); at={k:np.searchsorted(idx,s.patch[k]) for k in s.patch if k in contact or any(k==p for p,_,_ in points)}; sb=np.searchsorted(idx,s.sub); lim=np.array([0 if False else 1. for _ in VARS])
        def res(v):
            W=s.unpack(v); P,_=r.skin(W,idx); d=s.dist(P); e=[pen*1e3*np.minimum(0,d[sb]+.0012)/np.sqrt(len(sb))*3]
            for k,w in contact.items(): w,o=w if isinstance(w,tuple) else (w,0); q=(d[at[k]]-o)*1e3; e.append(w*np.clip(q,-9,25)/np.sqrt(len(at[k])))
            for p,t,w in points: c=P[at[p]].mean(0) if p in s.patch else W[r.ix[s.sd+'_'+p]][:3,3]; t=np.array([np.nan if q is None else q for q in t],float); e.append(np.nan_to_num(w*(c-t)*1e3))
            a=v[6:]; e.append((a-prior)*.06); lo=np.array([-45. if f=='thumb' else -25. if k==1 else -8. for f,k,_ in VARS]); hi=np.array([45. if f=='thumb' else 70. if c==0 else 18. for f,k,c in VARS]); e.append(np.maximum(0,a-hi)*.5); e.append(np.minimum(0,a-lo)*.5)
            e.append(v[:3]*keep[0]*.1); e.append(v[3:6]*keep[1]*.1); return np.concatenate(e)
        o=least_squares(res,x0,x_scale=np.r_[np.full(3,4.),np.full(3,5.),np.full(len(VARS),8.)],max_nfev=it,diff_step=1e-3 if False else None,method='trf'); s.last=o; W=s.unpack(o.x); P,_=r.skin(W,s.hand); d=s.dist(P)*1e3; print('  cost %.2f nfev %d  deepest %.1f mm  >2mm: %.1f%%'%(o.cost,o.nfev,d.min(),100*(d<-2).mean()),{k:round(float(np.mean(s.dist(r.skin(W,s.patch[k])[0]))*1e3),1) for k in contact}); return o.x,W
def prior_from(rig,W,sd):
    a=rig.angles(W,sd); return np.array([a[f'{f}{k}'][c] for f,k,c in VARS],float)
def move(W,rig,sd,t=(0,0,0),R=np.eye(3),piv=None):
    """rigidly move a hand (wrist and everything below)"""
    n=rig.ix[sd+'_wrist']; W=dict(W); p=W[n][:3,3] if piv is None else np.array(piv); M=T4(R,p+np.array(t)-R@p)
    def rec(i):
        W[i]=M@W[i]; [rec(c) for c in rig.g.nodes[i].get('children',[])]
    rec(n); return W
def between(a,b):
    v=np.cross(a,b); c=a@b
    if c<-.9999: return rv(np.pi*un(np.cross(a,[1,0,.01])))
    K=np.array([[0,-v[2],v[1]],[v[2],0,-v[0]],[-v[1],v[0],0]]); return np.eye(3)+K+K@K/(1+c)
def arm(rig,W,sd,S,pole,roll=.5):
    """two-bone IK with an absolute shoulder and elbow pole direction; the forearm takes `roll` of the hand's twist"""
    W=dict(W); a,e,w=(rig.ix[f'{sd}_{n}'] for n in('arm','elbow','wrist')); B=[rig.B[f'{sd}_{n}'] for n in('arm','elbow','wrist')]; l1=np.linalg.norm(B[1][:3,3]-B[0][:3,3]); l2=np.linalg.norm(B[2][:3,3]-B[1][:3,3]); S=np.array(S,float); T=W[w][:3,3]; d=np.linalg.norm(T-S); mx=(l1+l2)*.995
    if d>mx: S=T+(S-T)*mx/d; d=mx
    D=un(T-S); x=(l1*l1-l2*l2+d*d)/(2*d); h=np.sqrt(max(0,l1*l1-x*x)); p=np.array(pole,float); p=un(p-D*(p@D)); E=S+D*x+p*h
    # hand frame decides the forearm roll: carry the bind forearm rigidly with the hand, then swing it onto the elbow→wrist line
    Rh=W[w][:3,:3]@B[2][:3,:3].T; f0=Rh@un(B[2][:3,3]-B[1][:3,3]); Re=between(f0,un(T-E))@Rh; u0=Re@un(B[1][:3,3]-B[0][:3,3]); Ra=between(u0,un(E-S))@Re
    W[e]=T4(Re@B[1][:3,:3],E); W[a]=T4(Ra@B[0][:3,:3],S); f=un(T-E); hd=Rh@rig.axes[sd][2]; rig.bend={**getattr(rig,'bend',{}),sd:float(np.degrees(np.arccos(np.clip(f@hd,-1,1))))}; return W
