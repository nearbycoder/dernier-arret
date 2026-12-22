#!/usr/bin/env python3
"""build.py [ids...] — source takes → work/weapons/raw/<id>.glb (standard GLB, embedded PNG) + .json. Second stage: anim.py.
Then tools/pack.py turns it into public/assets/weapons/<id>.glb.  Run: work/venv/bin/python tools/weapons/build.py && work/venv/bin/python tools/weapons/anim.py && tools/weapons/pack.sh
Space of the output ("root"): metres, origin = trigger centre in the idle pose, barrel = -Z, up = +Y (glTF).
Nodes: root > gun > (slide|bolt|mag|pump|...) + empties muzzle/eject/light/sight/laser; root > L_arm.. / R_arm.. skeleton; arms (skinned)."""
import sys,os,re,json,struct,io; sys.path.insert(0,os.path.dirname(__file__))
from glbio import *; from rast import tangents
nrmv=lambda v:v/np.maximum(1e-9,np.linalg.norm(v,axis=-1,keepdims=True))
S=.0085; G=np.diag([-S,S,-S,1.]); FPS=60
RY=np.diag([-1.,1,-1,1])
clean=lambda n:re.sub(r'_\d+$','',n)
JN=[f'{s}_{b}' for s in 'LR' for b in ['arm','elbow','wrist','thumb1','thumb2','thumb3','point1','point2','point3','middle1','middle2','middle3','palm','ring1','ring2','ring3','pink1','pink2','pink3']]
PAR={}
for s in 'LR':
    PAR[f'{s}_arm']=None; PAR[f'{s}_elbow']=f'{s}_arm'; PAR[f'{s}_wrist']=f'{s}_elbow'; PAR[f'{s}_palm']=f'{s}_wrist'
    for b in ['thumb','point','middle','ring','pink']:
        PAR[f'{s}_{b}1']=f'{s}_palm' if b in('ring','pink') else f'{s}_wrist'; PAR[f'{s}_{b}2']=f'{s}_{b}1'; PAR[f'{s}_{b}3']=f'{s}_{b}2'
# source key, rigid parts to keep, clips (name:(start,end[,opts])) in 30 fps source frames, events in source frames
CFG={
 'pistol':dict(src='pA',parts=['slide','clip','bullet','bullet2','slidecatch','trigger','hammer'],
   clips=dict(fire=(0,8),reload_tac=(98,150),reload_full=(14,85),hide=(150,162),draw=(164,194),rack=(164,194),ambient=(194,220),melee=(220,248)),
   ev=dict(reload_tac=dict(magOut=109,magIn=136),reload_full=dict(magOut=24.5,magIn=52,bolt=75),draw=dict(bolt=183),rack=dict(bolt=183))),
 'shotgun':dict(src='sA',parts=['pump','slug','lid','trigger'],
   clips=dict(pump=(13,34),shell_start=(34,48),shell_loop=(48,74),shell_end=(74,88),hide=(88,101),draw=(103,128),ambient=(128,160),melee=(160,180)),
   ev=dict(pump=dict(pump=20,pumpFwd=29),shell_loop=dict(shellIn=57.5),draw=dict(pump=112,pumpFwd=119))),
 'smg':dict(src='mB',parts=['mag','bullet','bolt','release','trigger'],static=['scope','lens','grip'],
   clips=dict(fire=(0,6),reload_full=(6,78),reload_tac=(78,132),hide=(132,143),draw=(143,178),ambient=(178,204),melee=(204,221)),
   ev=dict(reload_full=dict(magOut=19,magIn=43.5,bolt=67),reload_tac=dict(magOut=91,magIn=115.5),draw=dict(bolt=167))),
 'rifle':dict(src='rA',parts=['mag','bullet','bolt','release','trigger'],
   clips=dict(fire=(0,8),reload_full=(8,98),reload_tac=(98,152),hide=(152,163),draw=(163,198),ambient=(198,222),melee=(222,243)),
   ev=dict(reload_full=dict(magOut=23,magIn=49.5,bolt=79),reload_tac=dict(magOut=113,magIn=139.5),draw=dict(bolt=185))),
}
def gauss(x,s):
    """x: (T,...) smooth along time, replicate edges"""
    if s<=0 or len(x)<3: return x
    r=int(np.ceil(s*3)); k=np.exp(-.5*(np.arange(-r,r+1)/s)**2); k/=k.sum(); p=np.concatenate([np.repeat(x[:1],r,0),x,np.repeat(x[-1:],r,0)]); return np.stack([np.tensordot(k,p[i:i+2*r+1],(0,0)) for i in range(len(x))])
def pin(x,x0):  # keep exact end points after smoothing (clips must start/end on the idle pose)
    n=len(x); w=np.linspace(0,1,n); d0=x0[0]-x[0]; d1=x0[-1]-x[-1]; f0=np.clip(1-np.arange(n)/5,0,1); f1=f0[::-1]; sh=(n,)+(1,)*(x.ndim-1); return x+d0*f0.reshape(sh)+d1*f1.reshape(sh)
def qseq(Ms):
    q=np.array([m2q(ortho(m)) for m in Ms])
    for i in range(1,len(q)):
        if q[i]@q[i-1]<0: q[i]*=-1
    return q
def q2M(q,t): M=trs(t,q,[1,1,1]); return M
def smooth_mats(Ms,s,keep=True):
    q=qseq(Ms); t=np.array([m[:3,3] for m in Ms]); q2=gauss(q,s); t2=gauss(t,s)
    if keep: q2=pin(q2,q); t2=pin(t2,t)
    q2/=np.linalg.norm(q2,axis=1,keepdims=True); return [q2M(a,b) for a,b in zip(q2,t2)]
HELD=('mag','bullet2','slug','clip')
def cuts(Ms,T=14.):
    """frames after which a held prop teleports (hidden swap in the source take)"""
    t=np.array([m[:3,3] for m in Ms]); return [i+1 for i in np.nonzero(np.linalg.norm(np.diff(t,axis=0),axis=1)>T)[0]]
def smooth_cut(Ms,s,cs): e=[0,*cs,len(Ms)]; return [m for a,b in zip(e[:-1],e[1:]) for m in smooth_mats(Ms[a:b],s)]
def up_cut(Ms,t60,cs):
    e=[0,*cs,len(Ms)]; t60=np.asarray(t60); o=[]
    for a,b in zip(e[:-1],e[1:]):
        w=t60[(t60>=a-(1e-6 if a==0 else .999))&(t60<=b-1+(1e-6 if b==len(Ms) else 1e-6))] if a==0 else t60[(t60>a-1+1e-6)&(t60<=b-1+1e-6)]
        o.append(up2(Ms[a:b],np.clip(w-a,0,b-a-1),b-a-1) if b-a>1 else np.repeat(np.concatenate([Ms[a][:3,3],qseq(Ms[a:b])[0]])[None],len(w),0))
    r=np.concatenate(o); assert len(r)==len(t60),(len(r),len(t60),cs); return r
def up2(Ms,t60,n):
    """cubic (catmull) resample of matrix list from 30fps grid to FPS"""
    q=qseq(Ms); t=np.array([m[:3,3] for m in Ms]); X=np.concatenate([t,q],1); out=[]
    for u in t60:
        i=int(min(np.floor(u),n-1)); i=min(i,len(X)-2) if len(X)>1 else 0; f=u-i; P=lambda j:X[min(max(j,0),len(X)-1)]; a,b,c,d=P(i-1),P(i),P(i+1),P(i+2)
        x=.5*((2*b)+(-a+c)*f+(2*a-5*b+4*c-d)*f*f+(-a+3*b-3*c+d)*f**3); q_=x[3:]/np.linalg.norm(x[3:]); out.append(np.concatenate([x[:3],q_]))
    return np.array(out)
class Src:
    def __init__(s,k):
        s.g=g=Glb(srcpath(k)); s.n={}; [s.n.setdefault(clean(n) if n not in('bullet_1',) else n,i) for i,n in enumerate(g.names)]
        s.ix={n:i for i,n in enumerate(g.names)}; s.cache={}
        sk=g.j['skins'][0]; s.jn=[clean(g.names[i]) for i in sk['joints']]; s.jnode={n:i for n,i in zip(s.jn,sk['joints'])}
        ibm=g.acc(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1); s.bind={n:np.linalg.inv(m) for n,m in zip(s.jn,ibm)}
    def W(s,f):
        if f not in s.cache: s.cache[f]=s.g.world(f/30)
        return s.cache[f]
    def part(s,f,n): return s.W(f)[s.ix[n]]
    def joint(s,f,n): return s.W(f)[s.jnode[n]]
def rig(M): R=np.eye(4); R[:3,:3]=ortho(M); R[:3,3]=M[:3,3]; return R
def toroot(M,O):  # source world → root space rigid
    X=np.eye(4); X[:3,:3]=RY[:3,:3]@ortho(M); X[:3,3]=(G@M)[:3,3]-O; return X
def mesh_arrays(g,name,space):
    """all prims of mesh nodes below node `name`, vertices transformed by `space`(source world rest → node local, 4x4)"""
    out=[]
    for i,n in enumerate(g.nodes):
        if 'mesh' in n and g.names[i].startswith(name+'_') and g.names[g.parent[i]]==name:
            for p in g.j['meshes'][n['mesh']]['primitives']:
                A=p['attributes']; P=g.acc(A['POSITION']).astype(float); N=g.acc(A['NORMAL']).astype(float); M=space@g.W0[i]; P=P@M[:3,:3].T+M[:3,3]; L=np.linalg.inv(M[:3,:3]).T; N=N@L.T; N/=np.maximum(1e-9,np.linalg.norm(N,axis=1,keepdims=True))
                I=g.acc(p['indices']).ravel().astype(np.uint32)
                out.append(dict(P=P,N=N,uv=g.acc(A['TEXCOORD_0']).astype(float),I=I,mat=g.j['materials'][p['material']]['name']))
    return out
class Writer:
    def __init__(s): s.b=bytearray(); s.j=dict(asset=dict(version='2.0',generator='dernier-arret weapons'),scene=0,scenes=[dict(nodes=[0])],nodes=[],meshes=[],materials=[],textures=[],images=[],accessors=[],bufferViews=[],animations=[],skins=[])
    def bv(s,d):
        s.b+=b'\0'*((-len(s.b))%4); s.j['bufferViews'].append(dict(buffer=0,byteOffset=len(s.b),byteLength=len(d))); s.b+=d; return len(s.j['bufferViews'])-1
    def acc(s,a,ty,mm=False):
        a=np.ascontiguousarray(a); ct={'float32':5126,'uint32':5125,'uint16':5123,'uint8':5121}[a.dtype.name]; d=dict(bufferView=s.bv(a.tobytes()),componentType=ct,count=len(a),type=ty)
        if mm: f=a.reshape(len(a),-1); d['min']=[float(x) for x in f.min(0)]; d['max']=[float(x) for x in f.max(0)]
        s.j['accessors'].append(d); return len(s.j['accessors'])-1
    def tex(s,path):
        for i,im in enumerate(s.j['images']):
            if im['name']==path: return i
        s.j['images'].append(dict(bufferView=s.bv(open(path,'rb').read()),mimeType='image/png' if path.endswith('png') else 'image/jpeg',name=path)); s.j['textures'].append(dict(source=len(s.j['images'])-1)); return len(s.j['textures'])-1
    def mat(s,name,alb=None,mr=None,nrm=None,occ=None,em=None,extras=None,**k):
        p=dict(metallicFactor=k.get('metal',1.0),roughnessFactor=k.get('rough',1.0),baseColorFactor=k.get('color',[1,1,1,1])); m=dict(name=name,pbrMetallicRoughness=p,extras=extras or {})
        if alb: p['baseColorTexture']=dict(index=s.tex(alb))
        if mr: p['metallicRoughnessTexture']=dict(index=s.tex(mr))
        if nrm: m['normalTexture']=dict(index=s.tex(nrm),scale=k.get('nscale',1.0))
        if occ: m['occlusionTexture']=dict(index=s.tex(occ))
        if em: m['emissiveTexture']=dict(index=s.tex(em))
        if 'emissive' in k:
            e=np.array(k['emissive'],float); st=max(1,e.max()); m['emissiveFactor']=[float(x) for x in e/st]
            if st>1: m['extensions']={'KHR_materials_emissive_strength':dict(emissiveStrength=float(st))}; s.j.setdefault('extensionsUsed',['KHR_materials_emissive_strength'])
        if 'alphaMode' in k: m['alphaMode']=k['alphaMode']
        if k.get('double'): m['doubleSided']=True
        s.j['materials'].append(m); return len(s.j['materials'])-1
    def mesh(s,name,prims,mats):
        L=[]
        for p in prims:
            A=dict(POSITION=s.acc(p['P'].astype(np.float32),'VEC3',True),NORMAL=s.acc(p['N'].astype(np.float32),'VEC3'),TEXCOORD_0=s.acc(p['uv'].astype(np.float32),'VEC2'))
            if 'T' not in p: p['T']=tangents(p['P'].astype(float),p['N'].astype(float),p['uv'].astype(float),p['I'].reshape(-1,3).astype(int)); bad=np.linalg.norm(p['T'][:,:3],axis=1)<.5; p['T'][bad,:3]=nrmv(np.cross(p['N'][bad],[.31,.2,.93]))
            if 'T' in p: A['TANGENT']=s.acc(p['T'].astype(np.float32),'VEC4')
            if 'C' in p: A['COLOR_0']=s.acc(p['C'].astype(np.float32),'VEC4')
            if 'J' in p: A['JOINTS_0']=s.acc(p['J'].astype(np.uint16),'VEC4'); A['WEIGHTS_0']=s.acc(p['Wt'].astype(np.float32),'VEC4')
            L.append(dict(attributes=A,indices=s.acc(p['I'].astype(np.uint32),'SCALAR'),material=mats[p['mat']]))
        s.j['meshes'].append(dict(name=name,primitives=L)); return len(s.j['meshes'])-1
    def node(s,name,parent=None,M=None,**k):
        n=dict(name=name,**k)
        if M is not None: n['translation']=[float(x) for x in M[:3,3]]; n['rotation']=[float(x) for x in m2q(M[:3,:3])]
        s.j['nodes'].append(n); i=len(s.j['nodes'])-1
        if parent is not None: s.j['nodes'][parent].setdefault('children',[]).append(i)
        return i
    def save(s,f):
        s.j={k:v for k,v in s.j.items() if v!=[]}; s.b+=b'\0'*((-len(s.b))%4); s.j['buffers']=[dict(byteLength=len(s.b))]; js=json.dumps(s.j,separators=(',',':')).encode(); js+=b' '*((-len(js))%4)
        open(f,'wb').write(struct.pack('<4sII',b'glTF',2,28+len(js)+len(s.b))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(s.b),b'BIN\0')+bytes(s.b))
def load_arms(src,raw=False):
    f='work/weapons/arms.npz'
    if os.path.exists(f) and not raw: z=np.load(f); return [dict(P=z['P'],N=z['N'],uv=z['uv'],I=z['I'],J=z['J'],Wt=z['W'],C=z['C'],mat='arms')]
    g=src.g; p=[n for n in g.nodes if 'skin' in n][0]; p=g.j['meshes'][p['mesh']]['primitives'][0]; A=p['attributes']; J=g.acc(A['JOINTS_0']); W=g.acc(A['WEIGHTS_0']).astype(float); mp=np.array([JN.index(n) if n in JN else 0 for n in src.jn]); J=mp[J]; W/=W.sum(1,keepdims=True)
    P=g.acc(A['POSITION']).astype(float); return [dict(P=P,N=g.acc(A['NORMAL']).astype(float),uv=g.acc(A['TEXCOORD_0']).astype(float),I=g.acc(p['indices']).ravel(),J=J,Wt=W,mat='arms')]
def take(src,cfg,a,b):
    """→ dict name→list of root-space rigid matrices at 30fps for frames a..b (O added later)"""
    fr=list(range(a,b+1)); d={'gun':[rig(src.part(f,'base')) for f in fr]}
    for p in cfg['parts']: d[p]=[rig(src.part(f,p)) for f in fr]
    for j in JN: d[j]=[rig(src.joint(f,j)) for f in fr]
    return fr,d
def build(wid):
    cfg=CFG[wid]; src=Src(cfg['src']); g=src.g; g.W0=g.world(0); idle=0
    graft=None
    if wid=='pistol':
        B=Src('pB'); B.g.W0=B.g.world(0); graft=B
    tr=np.mean(np.concatenate([m['P'] for m in mesh_arrays(g,'trigger',np.eye(4))]),0); O=(G@np.r_[tr,1])[:3]; bz=np.concatenate([m['P'] for m in mesh_arrays(g,'base',np.eye(4))]); tip=bz[bz[:,2]>bz[:,2].max()-1.]; O[0]=-S*(tip[:,0].min()+tip[:,0].max())/2
    fix=np.eye(4)
    if graft:
        # gun B placed in hand A exactly as it sits in hand B; then level the barrel by rotating the whole assembly about the grip
        gs=cfg.get('gscale',.0076/S); rel=np.linalg.inv(rig(B.joint(0,'R_wrist')))@rig(B.part(0,'base')); newgun=rig(src.joint(0,'R_wrist'))@rel; cfg['rel']=rel
        fwd=newgun[:3,2]; a=np.array([0,0,1.]); v=np.cross(fwd,a); c=fwd@a; K=np.array([[0,-v[2],v[1]],[v[2],0,-v[0]],[-v[1],v[0],0]]); R=np.eye(3)+K+K@K/(1+c); fix[:3,:3]=R; piv=src.joint(0,'R_wrist')[:3,3]; fix[:3,3]=piv-R@piv
        tb=mesh_arrays(B.g,'base',np.eye(4)); PB=np.concatenate([m['P'] for m in tb]); X=fix@newgun@np.diag([gs,gs,gs,1.])@np.linalg.inv(rig(B.part(0,'base'))); PB=PB@X[:3,:3].T+X[:3,3]; tip=PB[PB[:,2]>PB[:,2].max()-.6]; O[0]=-S*(tip[:,0].min()+tip[:,0].max())/2; TB=np.concatenate([m['P'] for m in mesh_arrays(B.g,'trigger',np.eye(4))])@X[:3,:3].T+X[:3,3]; O[1:]=[S*TB[:,1].mean(),-S*TB[:,2].mean()]; print('  graft: barrel off by',np.degrees(np.arccos(c)).round(1),'deg')
    parts=list(cfg['parts']); clips={}
    def process(name,a,b,keepends=True):
        fr,d=take(src,cfg,a,b); n=len(fr)
        if graft:
            d={k:[fix@m for m in v] for k,v in d.items()}; A0gun=fix@rig(src.part(0,'base')); oldmag0=fix@rig(src.part(0,'clip')); newgun0=fix@rig(src.joint(0,'R_wrist'))@cfg['rel']
            bl=lambda p:np.linalg.inv(rig(B.part(0,'base')))@rig(B.part(0,p))
            def bls(p): M=bl(p); M=M.copy(); M[:3,3]*=gs; return M
            ng=[w@cfg['rel'] for w in d['R_wrist']]; sl=[]
            for i,f in enumerate(fr):
                r=np.linalg.inv(rig(src.part(f,'base')))@rig(src.part(f,'slide')); r0=np.linalg.inv(rig(src.part(0,'base')))@rig(src.part(0,'slide')); sl.append(np.linalg.norm(r[:3,3]-r0[:3,3])/9.3)
            K=np.linalg.inv(oldmag0)@newgun0@bls('clip'); new={'gun':ng}
            mg=[m@K for m in d['clip']]; dist=np.array([np.linalg.norm((np.linalg.inv(x)@y)[:3,3]-(np.linalg.inv(newgun0)@oldmag0)[:3,3]) for x,y in zip(ng,d['clip'])])
            new['mag']=[m if q>.5 else x@bls('clip') for m,x,q in zip(mg,ng,dist)]
            m2b=np.linalg.inv(bls('clip'))@bls('bullet_1'); new['bullet2']=[m@m2b for m in new['mag']]
            new['bullet']=[x@bls('bullet') for x in ng]
            def shift(M,z): M=M.copy(); M[2,3]-=z; return M
            new['slide']=[x@shift(bls('slide'),s*5.2) for x,s in zip(ng,sl)]
            for p in ('lid','slidecatch','trigger','muzzlebreak'):
                if p=='lid': new[p]=[x@shift(bls(p),s*5.2) for x,s in zip(ng,sl)]
                else: new[p]=[x@bls(p) for x in ng]
            for j in JN: new[j]=d[j]
            # right-hand fingers/thumb: pose from hand B so they wrap this grip
            for j in JN:
                if j.startswith('R_') and j not in('R_arm','R_elbow','R_wrist'):
                    r=np.linalg.inv(rig(B.joint(0,PAR[j])))@rig(B.joint(0,j)); new[j]=[p@r for p in new[PAR[j]]]
            d=new
        # locals
        crisp={'slide','bolt','trigger','lid','slidecatch','release','bullet','pump','hammer'}; loc={}
        for k,v in d.items():
            if k=='gun': par=None
            elif k in PAR: par=PAR[k]
            else: par='gun'
            loc[k]=[np.linalg.inv(p)@m for p,m in zip(d[par],v)] if par else v
        sg=cfg.get('smooth',.85); sm={}
        CU={k:cuts(loc[k]) if k in HELD else [] for k in loc}
        for k,v in loc.items(): sm[k]=v if k in crisp else smooth_cut(v,sg,CU[k])
        # held magazines / shells follow the smoothed left hand instead of drifting
        wl=lambda D,i,j:D[j][i] if PAR[j] is None else wl(D,i,PAR[j])@D[j][i]
        for k in ('mag','bullet2','slug','clip'):
            if k in d:
                rel=[np.linalg.inv(d['L_wrist'][i])@d[k][i] for i in range(n)]; rs=smooth_cut(rel,sg,CU[k]); r0=loc[k][0] if k!='slug' else None
                rest=np.linalg.inv(rig(src.part(0,'base')))@rig(src.part(0,k)) if not graft else (bls('clip') if k=='mag' else bls('clip')@m2b)
                for i in range(n):
                    q=np.linalg.norm(loc[k][i][:3,3]-rest[:3,3]); w=np.clip((q-1.)/3,0,1); w=w*w*(3-2*w)
                    if w>0:
                        H=np.linalg.inv(sm['gun'][i])@wl(sm,i,'L_wrist')@rs[i]; A_=sm[k][i]; qa,qb=m2q(A_[:3,:3]),m2q(H[:3,:3]); qb=qb if qa@qb>0 else -qb; q_=qa*(1-w)+qb*w; sm[k][i]=q2M(q_/np.linalg.norm(q_),A_[:3,3]*(1-w)+H[:3,3]*w)
        N60=(n-1)*FPS//30+1; t60=np.arange(N60)*30/FPS; out={}
        for k,v in sm.items(): out[k]=up_cut(v,t60,CU[k]) if CU[k] else up2(v,t60,n-1) if k not in crisp else up_lin(v,t60)
        if any(CU.values()): print('   ',name,'prop swaps',{k:v for k,v in CU.items() if v})
        return out,N60
    def up_lin(v,t60):
        q=qseq(v); t=np.array([m[:3,3] for m in v]); X=np.concatenate([t,q],1); r=[]
        for u in t60: i=min(int(u),len(X)-2) if len(X)>1 else 0; f=u-i; x=X[i]*(1-f)+X[min(i+1,len(X)-1)]*f; x[3:]/=np.linalg.norm(x[3:]); r.append(x)
        return np.array(r)
    names=None
    for c,(a,b) in {'idle':(0,1),**cfg['clips']}.items():
        if c=='idle':
            o,nf=process(c,0,1); o={k:np.repeat(v[:1],2,0) for k,v in o.items()}; nf=2
        else: o,nf=process(c,a,b)
        clips[c]=(o,nf); names=list(o)
    # → root space: G is a rotation (Y180)·scale; local child transforms only need: conj by RY & scale of translation
    RYq=np.array([0,1.,0,0])
    def conv(X,isroot):
        X=X.copy(); t,q=X[:,:3],X[:,3:]
        # M' = G M G^-1-ish: rotate basis. root-space node frame = RY·M·RY (so node axes follow the same flip)
        t2=t*np.array([-S,S,-S]); q2=np.stack([-q[:,0],q[:,1],-q[:,2],q[:,3]],1)
        if isroot: t2=t2-O
        return np.concatenate([t2,q2],1)
    for c,(o,nf) in clips.items():
        for k in o: o[k]=conv(o[k],k=='gun' or (k in PAR and PAR[k] is None))
    w=Writer(); Mx=lambda x:q2M(x[3:],x[:3]); rest={k:Mx(v[0]) for k,v in clips['idle'][0].items()}
    root=w.node('root'); nid={'root':root}; nid['gun']=w.node('gun',root,rest['gun'])
    F=np.diag([-1.,1,-1,1]); SF=np.diag([-S,S,-S,1.])
    mats={}
    tx=lambda k,kind,t:(f'work/weapons/up/{k}_{kind}_{t}.png' if os.path.exists(f'work/weapons/up/{k}_{kind}_{t}.png') else f'work/weapons/tex/{k}_{kind}_{t}.png')
    gk='pB' if graft else cfg['src']; GX=B.g if graft else g; GS=B if graft else src; gsc=gs if graft else 1
    if os.path.exists('work/weapons/up/arms_alb.png'): mats['arms']=w.mat('arms','work/weapons/up/arms_alb.png','work/weapons/up/arms_mr.png','work/weapons/up/arms_nrm.png','work/weapons/up/arms_mr.png',extras=dict(surface='cloth',kind='cloth',detail=False,wetness=.15,viewmodel=1))
    else: mats['arms']=w.mat('arms','work/weapons/tex/rA_arms_alb.png','work/weapons/tex/rA_arms_mr.png','work/weapons/tex/rA_arms_nrm.png','work/weapons/tex/rA_arms_mr.png',extras=dict(surface='cloth',kind='cloth',detail=False,wetness=.1))
    mats['gun']=w.mat('gun',tx(gk,'gun','alb'),tx(gk,'gun','mr'),tx(gk,'gun','nrm'),tx(gk,'gun','mr'),extras=dict(surface='metal',kind='default',detail=False,wetness=.1))
    def addpart(node,srcname):
        if srcname not in GS.ix: return None
        Rp=rig(GX.W0[GS.ix[srcname]]); sp=np.diag([gsc,gsc,gsc,1.])@np.linalg.inv(Rp); pr=mesh_arrays(GX,srcname,SF@sp)
        for p in pr: p['mat']='gun'
        return pr
    ren={'clip':'mag','bullet_1':'bullet2'} 
    pr=addpart('gun','base')
    for s_ in cfg.get('static',[]):
        if s_=='lens': continue
        rel=np.linalg.inv(rig(GX.W0[GS.ix['base']]))@rig(GX.W0[GS.ix[s_]]); q=mesh_arrays(GX,s_,SF@np.linalg.inv(rig(GX.W0[GS.ix['base']])))
        for p in q: p['mat']='gun'
        pr+=q
    ex=f'work/weapons/extras_{wid}.npz'; empt={}
    hook=None
    if os.path.exists('tools/weapons/attach.py'):
        import attach; hook,kids,mroot,dot=attach.apply(wid,w,mats,pr,rest,O)   # adds light/optic meshes, returns empties {name:4x4 in gun space}, plus arms extras
    from shapes import merge
    gr={}
    for p in pr:
        if 'C' not in p: p['C']=np.tile([.3,0,.15,1.],(len(p['P']),1))
        gr.setdefault(p['mat'],[]).append(p)
    w.j['nodes'][nid['gun']]['mesh']=w.mesh('gun',[merge(v) for v in gr.values()],mats)
    for k in names:
        if k=='gun' or k in PAR: continue
        sn={'mag':'clip','bullet2':'bullet_1'}.get(k,k) if graft else k
        if sn=='muzzlebreak': continue
        m=addpart(k,sn); nid[k]=w.node('mag' if k=='clip' else k,nid['gun'],rest[k]); 
        if m: w.j['nodes'][nid[k]]['mesh']=w.mesh(k,m,mats)
    for j in JN: nid[j]=w.node(j,nid[PAR[j]] if PAR[j] else root,rest[j])
    if hook:
        for n_,M in hook.items(): w.node(n_,nid['gun'],M)
        for n_,p_,M in kids: w.node(n_,nid['gun'],M,mesh=w.mesh(n_,[p_],mats))
    # skin: joint frames in root space, bind = conv(bind)
    bindr={}
    for j in JN:
        M=rig(src.bind[j]); X=np.eye(4); X[:3,:3]=F[:3,:3]@M[:3,:3]@F[:3,:3]; X[:3,3]=(SF@M)[:3,3]; bindr[j]=X
    ibm=np.array([np.linalg.inv(bindr[j]).T for j in JN],np.float32).reshape(-1,16)
    am=load_arms(src)
    for p in am: p['P']=p['P']@SF[:3,:3].T; p['N']=p['N']@F[:3,:3].T
    w.j['skins']=[dict(name='arms',joints=[nid[j] for j in JN],inverseBindMatrices=w.acc(ibm,'MAT4'))]
    nid['arms']=w.node('arms',root,mesh=w.mesh('arms',am,mats),skin=0)
    # animations
    meta=dict(id=wid,clips={},nodes={},scale=S)
    for c,(o,nf) in clips.items():
        an=dict(name=c,channels=[],samplers=[]); tacc=w.acc((np.arange(nf)/FPS).astype(np.float32),'SCALAR',True); t0=None
        for k,X in o.items():
            if k=='muzzlebreak': continue
            r0=clips['idle'][0][k][0]
            if c=='fire' and (k=='gun' or k in PAR): continue
            for path,sl_,ty in (('translation',slice(0,3),'VEC3'),('rotation',slice(3,7),'VEC4')):
                v=X[:,sl_]
                if c!='idle' and np.abs(v-r0[sl_]).max()<1e-5: v=v[:1]; ta=t0 if t0 is not None else w.acc(np.zeros(1,np.float32),'SCALAR',True); t0=ta
                else: ta=tacc
                an['samplers'].append(dict(input=ta,output=w.acc(v.astype(np.float32),ty),interpolation='LINEAR')); an['channels'].append(dict(sampler=len(an['samplers'])-1,target=dict(node=nid[k],path=path)))
        w.j['animations'].append(an); a=cfg['clips'].get(c,(0,1))[0]
        meta['clips'][c]=dict(duration=(nf-1)/FPS,events={e:round((f-a)/30,4) for e,f in cfg['ev'].get(c,{}).items()})
    if hook: meta['nodes']=mroot; meta['gunNodes']={k:[round(float(x),5) for x in M[:3,3]] for k,M in hook.items()}; meta['dot']=dot
    P=np.concatenate([p['P'] for p in pr]); meta['gunBounds']=[P.min(0).round(4).tolist(),P.max(0).round(4).tolist()]
    meta['restGun']=[round(float(x),5) for x in clips['idle'][0]['gun'][0]]
    for c in list(clips):
        if c in('reload_full','reload_tac','shell_loop'):  # contact check: held mag vs left hand drift
            pass
    os.makedirs('public/assets/weapons',exist_ok=True); os.makedirs('work/weapons/raw',exist_ok=True); w.save(f'work/weapons/raw/{wid}.glb'); json.dump(meta,open(f'work/weapons/raw/{wid}.json','w'),indent=1); print(wid,'nodes',len(w.j['nodes']),'bounds',meta['gunBounds'],{k:round(v['duration'],2) for k,v in meta['clips'].items()})
if __name__=='__main__':
    for i in (sys.argv[1:] or list(CFG)): build(i)
