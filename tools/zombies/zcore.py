"""zcore — MakeHuman base mesh, shared skeleton, conform, clothes fitting, UV rasteriser, GLB writer (numpy only).
Space: metres, +Y up, character faces +Z, left = +X (same as glTF output)."""
import numpy as np, gzip, json, os, re, struct, io, zipfile, functools
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
R=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W=R+'/work/zombies'; MP=W+'/src/mpfb/repo/src/mpfb/data'; MH=W+'/src/mh'
f32=np.float32
def nrm(a,ax=-1): return a/np.maximum(np.linalg.norm(a,axis=ax,keepdims=True),1e-9)
# ───────── base mesh ─────────
@functools.lru_cache(None)
def base():
    c=W+'/cache/base.npz'
    if not os.path.exists(c):
        V=[];T=[];F=[];FT=[];G=[];g=None;gs={}
        for l in open(MP+'/3dobjs/base.obj'):
            p=l.split()
            if not p: continue
            if p[0]=='v': V.append([float(x) for x in p[1:4]])
            elif p[0]=='vt': T.append([float(x) for x in p[1:3]])
            elif p[0]=='g': g=gs.setdefault(p[1],len(gs))
            elif p[0]=='f': q=[x.split('/') for x in p[1:]]; F.append([int(x[0])-1 for x in q]); FT.append([int(x[1])-1 for x in q]); G.append(g)
        F=[f if len(f)==4 else f+[f[2]] for f in F]; FT=[f if len(f)==4 else f+[f[2]] for f in FT]
        np.savez(c,V=np.array(V,f32),T=np.array(T,f32),F=np.array(F,np.int32),FT=np.array(FT,np.int32),G=np.array(G),names=np.array(sorted(gs,key=gs.get)))
    z=np.load(c); return {k:z[k] for k in z.files}
@functools.lru_cache(None)
def group_verts(name): b=base(); i=list(b['names']).index(name); return np.unique(b['F'][b['G']==i])
@functools.lru_cache(None)
def target(rel):
    p=f'{MP}/targets/{rel}.target.gz'
    I=[];D=[]
    for l in gzip.open(p,'rt'):
        if l[0]=='#' or not l.strip(): continue
        a=l.split(); I.append(int(a[0])); D.append([float(x) for x in a[1:4]])
    return np.array(I,np.int32),np.array(D,f32).reshape(-1,3)
def macro(gender=1.,age=.5,muscle=.5,weight=.5,height=.5,race=(0,0,1),prop=.5,cup=.5,firm=.5):
    """returns {target:weight} like MakeHuman macro modifiers"""
    def two(v,lo,mid,hi): return [(lo,1-v*2),(mid,v*2)] if v<.5 else [(mid,2-2*v),(hi,v*2-1)]
    g=[('female',1-gender),('male',gender)]; a=[('child',1-(age-.1875)/.3125),('young',(age-.1875)/.3125)] if age<.5 else [('young',2-2*age),('old',2*age-1)]
    m=two(muscle,'minmuscle','averagemuscle','maxmuscle'); w=two(weight,'minweight','averageweight','maxweight')
    h=[('minheight',max(0,1-2*height)),('maxheight',max(0,2*height-1))]; pr=[('uncommonproportions',max(0,1-2*prop)),('idealproportions',max(0,2*prop-1))]
    out={}; r=dict(zip(('african','asian','caucasian'),race))
    for G,gw in g:
        for A,aw in a:
            for k,rw in r.items(): out[f'macrodetails/{k}-{G}-{A}']=rw*gw*aw
            for M_,mw in m:
                for W_,ww in w:
                    b=gw*aw*mw*ww; out[f'macrodetails/universal-{G}-{A}-{M_}-{W_}']=b
                    for H,hw in h: out[f'macrodetails/height/{G}-{A}-{M_}-{W_}-{H}']=b*hw
                    for P,pw in pr: out[f'macrodetails/proportions/{G}-{A}-{M_}-{W_}-{P}']=b*pw
                    if G=='female':
                        for C,cw in two(cup,'mincup','averagecup','maxcup'):
                            for Fm,fw in two(firm,'minfirmness','averagefirmness','maxfirmness'): out[f'breast/{G}-{A}-{M_}-{W_}-{C}-{Fm}']=b*cw*fw
    return {k:v for k,v in out.items() if v>1e-4}
def morph(targets):
    V=base()['V'].copy()
    for k,w in targets.items():
        try: i,d=target(k)
        except FileNotFoundError:
            if 'averagecup-averagefirmness' not in k: print('missing target',k)
            continue
        V[i]+=d*w
    return V
# ───────── skeleton ─────────
J=['root','hips','spine','spine1','spine2','neck','head','jaw']+[s+n for s in('l_','r_') for n in('shoulder','arm','forearm','hand','thumb1','thumb2','index1','index2','mid1','mid2')]+[s+n for s in('l_','r_') for n in('upleg','leg','foot','toe')]
JI={n:i for i,n in enumerate(J)}
PAR={'root':None,'hips':'root','spine':'hips','spine1':'spine','spine2':'spine1','neck':'spine2','head':'neck','jaw':'head'}
for s in('l_','r_'): PAR.update({s+'shoulder':'spine2',s+'arm':s+'shoulder',s+'forearm':s+'arm',s+'hand':s+'forearm',s+'thumb1':s+'hand',s+'thumb2':s+'thumb1',s+'index1':s+'hand',s+'index2':s+'index1',s+'mid1':s+'hand',s+'mid2':s+'mid1',s+'upleg':'hips',s+'leg':s+'upleg',s+'foot':s+'leg',s+'toe':s+'foot'})
PI=np.array([-1 if PAR[n] is None else JI[PAR[n]] for n in J])
CUBE={'hips':'pelvis','spine':'spine-4','spine1':'spine-3','spine2':'spine-2','neck':'neck','head':'head'}
for s in'lr': CUBE.update({f'{s}_shoulder':f'{s}-clavicle',f'{s}_arm':f'{s}-shoulder',f'{s}_forearm':f'{s}-elbow',f'{s}_hand':f'{s}-hand',f'{s}_thumb1':f'{s}-finger-1-1',f'{s}_thumb2':f'{s}-finger-1-2',f'{s}_index1':f'{s}-finger-2-1',f'{s}_index2':f'{s}-finger-2-2',f'{s}_mid1':f'{s}-finger-3-1',f'{s}_mid2':f'{s}-finger-3-2',f'{s}_upleg':f'{s}-upper-leg',f'{s}_leg':f'{s}-knee',f'{s}_foot':f'{s}-ankle',f'{s}_toe':f'{s}-foot-1'})
TIPC={'head':'head-2'}
for s in'lr': TIPC.update({f'{s}_thumb2':f'{s}-finger-1-4',f'{s}_index2':f'{s}-finger-2-4',f'{s}_mid2':f'{s}-finger-3-4',f'{s}_toe':f'{s}-toe-2-4'})
def cube(V,n): return V[group_verts('joint-'+n)].mean(0)
def joints(V):
    P=np.zeros((len(J),3),f32)
    for n,c in CUBE.items(): P[JI[n]]=cube(V,c)
    P[JI['root']]=[0,V[group_verts('joint-ground')].mean(0)[1],0]
    P[JI['jaw']]=cube(V,'mouth')*[0,1,1]   # TMJ: just in front of the ear canal
    T={n:cube(V,c) for n,c in TIPC.items()}
    return P,T
CHILD={'hips':'spine','spine':'spine1','spine1':'spine2','spine2':'neck','neck':'head'}
for s in('l_','r_'): CHILD.update({s+'shoulder':s+'arm',s+'arm':s+'forearm',s+'forearm':s+'hand',s+'hand':s+'mid1',s+'thumb1':s+'thumb2',s+'index1':s+'index2',s+'mid1':s+'mid2',s+'upleg':s+'leg',s+'leg':s+'foot',s+'foot':s+'toe'})
def tails(P,T):
    E=P.copy()
    for n in J:
        if n in CHILD: E[JI[n]]=P[JI[CHILD[n]]]
        elif n in T: E[JI[n]]=T[n]
    E[JI['jaw']]=P[JI['jaw']]+[0,-.05*(P[JI['head'],1]-P[JI['neck'],1])/.1,.07]; E[JI['root']]=P[JI['root']]+[0,.1,0]
    return E
def rot_between(a,b):
    a=nrm(a);b=nrm(b);v=np.cross(a,b);c=float(a@b)
    if c<-.9999: return -np.eye(3)
    K=np.array([[0,-v[2],v[1]],[v[2],0,-v[0]],[-v[1],v[0],0]]); return np.eye(3)+K+K@K/(1+c)
@functools.lru_cache(None)
def shared():
    """shared rest joints & bone ends in metres"""
    V=morph(macro(gender=.75,age=.5,muscle=.55,weight=.45,height=.5)); P,T=joints(V); top=V[:13380,1].max(); g=V[:13380,1].min(); s=1.78/(top-g)
    P=P.copy(); E=tails(P,T); o=np.array([0,g,P[JI['hips'],2]]); P=(P-o)*s; E=(E-o)*s
    for A in(P,E):   # perfect symmetry
        for n in J:
            if n[:2]=='l_': i,j=JI[n],JI['r_'+n[2:]]; m=(A[i]+A[j]*[-1,1,1])/2; A[i]=m; A[j]=m*[-1,1,1]
            elif n[:2]!='r_': A[JI[n],0]=0
    P[0]=0
    return P.astype(f32),E.astype(f32)
@functools.lru_cache(None)
def weights_mh():
    """(nv_total,36) dense weights on base mesh verts, mapped to the shared skeleton"""
    g=json.load(open(MP+'/rigs/standard/weights.game_engine.json'))['weights']; d=json.load(open(MP+'/rigs/standard/weights.default.json'))['weights']
    N=len(base()['V']); X=np.zeros((N,len(J)),f32)
    def add(j,l,k=1.):
        if l: a=np.array(l); np.add.at(X[:,JI[j]],a[:,0].astype(int),a[:,1]*k)
    m={'Root':'root','pelvis':'hips','spine_01':'spine','spine_02':'spine1','spine_03':'spine2','neck_01':'neck','head':'head'}
    for s in'lr': m.update({f'clavicle_{s}':f'{s}_shoulder',f'upperarm_{s}':f'{s}_arm',f'lowerarm_{s}':f'{s}_forearm',f'hand_{s}':f'{s}_hand',f'thumb_01_{s}':f'{s}_thumb1',f'thumb_02_{s}':f'{s}_thumb2',f'thumb_03_{s}':f'{s}_thumb2',f'index_01_{s}':f'{s}_index1',f'index_02_{s}':f'{s}_index2',f'index_03_{s}':f'{s}_index2',f'thigh_{s}':f'{s}_upleg',f'calf_{s}':f'{s}_leg',f'foot_{s}':f'{s}_foot',f'ball_{s}':f'{s}_toe'}); [m.update({f'{q}_01_{s}':f'{s}_mid1',f'{q}_02_{s}':f'{s}_mid2',f'{q}_03_{s}':f'{s}_mid2'}) for q in('middle','ring','pinky')]
    for k,l in g.items(): add(m[k],l)
    jw=np.zeros(N,f32)
    for k,w in {'jaw':1,'oris05':1,'oris06':1,'oris06.L':1,'oris06.R':1,'oris07.L':.75,'oris07.R':.75,'risorius03.L':.5,'risorius03.R':.5,'special04':1,**{t:1 for t in d if t.startswith('tongue')}}.items():
        if d.get(k): a=np.array(d[k]); np.add.at(jw,a[:,0].astype(int),a[:,1]*w)
    jw=np.clip(jw,0,1); h=JI['head']; mv=np.minimum(jw,X[:,h]+0); X[:,JI['jaw']]=mv; X[:,h]-=mv
    X/=np.maximum(X.sum(1,keepdims=True),1e-6); return X
def conform(V,girth=1.0):
    """map a morphed body (MH decimetres) so that its joints land exactly on the shared skeleton (metres)"""
    P,T=joints(V); E=tails(P,T); SP,SE=shared(); X=weights_mh(); out=np.zeros_like(V)
    hs=float(np.linalg.norm(SP[JI['head']]-SP[JI['hips']])/np.linalg.norm(P[JI['head']]-P[JI['hips']]))
    A=np.zeros((len(J),3,3)); B=np.zeros((len(J),3))
    for i,n in enumerate(J):
        a=E[i]-P[i]; b=SE[i]-SP[i]; k=np.linalg.norm(b)/np.linalg.norm(a); g=hs*girth
        if n in('head','jaw'): M=np.eye(3)*hs
        elif n in('root','hips'): M=np.diag([ (abs(SP[JI['l_upleg'],0])/abs(P[JI['l_upleg'],0]))*.5+g*.5,g,g])
        elif n.endswith('toe') or 'foot' in n: M=np.eye(3)*(k*.5+g*.5)
        else: d=nrm(a); M=rot_between(a,b)@(np.eye(3)*g+np.outer(d,d)*(k-g))
        A[i]=M; B[i]=SP[i]-M@P[i]
    # verts without weights (helpers) → nearest weighted via groups: fall back to hips
    X=X.copy(); z=X.sum(1)<.5; 
    if z.any():
        from scipy.spatial import cKDTree
        ok=np.where(~z)[0]; X[z]=X[ok[cKDTree(V[ok]).query(V[z])[1]]]
    M=np.einsum('vj,jab->vab',X,A); t=X@B
    return (np.einsum('vab,vb->va',M,V)+t).astype(f32)
# ───────── MHCLO ─────────
_zips={}
def zfind(pat):
    """find file in downloaded packs → (zip,name)"""
    r=re.compile(pat)
    for z in sorted(os.listdir(MH)):
        if z.endswith('.zip'):
            if z not in _zips:
                try: _zips[z]=zipfile.ZipFile(f'{MH}/{z}')
                except zipfile.BadZipFile: continue
            for n in _zips[z].namelist():
                if r.search(n): return _zips[z],n
    raise FileNotFoundError(pat)
def zread(pat): z,n=zfind(pat); return z.read(n)
def zimg(pat): return Image.open(io.BytesIO(zread(pat)))
def load_obj(txt):
    V=[];T=[];F=[];FT=[]
    for l in txt.splitlines():
        p=l.split()
        if not p: continue
        if p[0]=='v': V.append([float(x) for x in p[1:4]])
        elif p[0]=='vt': T.append([float(x) for x in p[1:3]])
        elif p[0]=='f':
            q=[x.split('/') for x in p[1:]]
            for k in range(1,len(q)-1): F.append([int(q[i][0])-1 for i in(0,k,k+1)]); FT.append([int(q[i][1])-1 if len(q[i])>1 and q[i][1] else 0 for i in(0,k,k+1)])
    return np.array(V,f32),np.array(T if T else [[0,0]],f32),np.array(F,np.int32),np.array(FT,np.int32)
def fit(pack_dir,V,X=None):
    """fit a MHCLO asset (path regex of its .mhclo) to conformed body V. returns dict mesh"""
    z,n=zfind(pack_dir); L=z.read(n).decode('utf8','replace').splitlines(); d=os.path.dirname(n); X=weights_mh() if X is None else X
    sc=[None]*3; rows=[]; mode=None; objf=None; dele=[]; zd=50
    for l in L:
        p=l.split()
        if not p: continue
        if p[0]=='obj_file': objf=p[1]
        elif p[0]in('x_scale','y_scale','z_scale'): sc['xyz'.index(p[0][0])]=(int(p[1]),int(p[2]),float(p[3]))
        elif p[0]=='z_depth': zd=int(p[1])
        elif p[0]=='verts' and len(p)<=2: mode='v'
        elif p[0]=='delete_verts': mode='d'
        elif p[0]in('weights','material','name','uuid','tag') or p[0].startswith('#'): mode=mode if p[0].startswith('#') else (mode if mode=='v' and p[0]!='weights' else None)
        elif mode=='v':
            if len(p)==1: i=int(p[0]); rows.append([i,i,i,1,0,0,0,0,0])
            elif len(p)>=9: rows.append([float(x) for x in p[:9]])
        elif mode=='d':
            k=0
            while k<len(p):
                if k+2<len(p) and p[k+1]=='-': dele+=list(range(int(p[k]),int(p[k+2])+1)); k+=3
                else: dele.append(int(p[k])); k+=1
    q=np.array(rows,np.float64); I=q[:,:3].astype(int); w=q[:,3:6]; o=q[:,6:9]
    s=np.array([abs(V[a,k]-V[b,k])/c if (a,b,c)!=(None,)*3 else .1 for k,(a,b,c) in enumerate([x or (None,)*3 for x in sc])]) if all(sc) else np.full(3,.1)
    P=(V[I]*w[...,None]).sum(1)+o*s; wx=np.clip((X[I]*w[...,None]).sum(1),0,None); wx/=np.maximum(wx.sum(1,keepdims=True),1e-6)
    ob=[m for m in z.namelist() if m.startswith(d+'/') and os.path.basename(m).lower()==(objf or '').lower()] or [m for m in z.namelist() if m.startswith(d+'/') and m.endswith('.obj')]
    _,T,F,FT=load_obj(z.read(ob[0]).decode('utf8','replace')); m={'V':P.astype(f32),'T':T,'F':F,'FT':FT,'X':wx.astype(f32),'delete':np.array(dele,int),'dir':d,'zip':z,'src':I}
    tx={}
    for f in [m_ for m_ in z.namelist() if m_.startswith(d+'/') and m_.endswith('.mhmat')][:1]:
        for l in z.read(f).decode('utf8','replace').splitlines():
            p=l.split()
            if len(p)>1 and p[0].endswith('Texture'):
                c=[x for x in z.namelist() if x.startswith(d+'/') and os.path.basename(x)==os.path.basename(p[1])]
                if c: tx[p[0]]=c[0]
    m['tex']=tx; return m
def teximg(m,k): return Image.open(io.BytesIO(m['zip'].read(m['tex'][k]))) if k in m['tex'] else None
# ───────── mesh utils ─────────
def tri(F): return np.concatenate([F[:,[0,1,2]],F[:,[0,2,3]]])
def tri_quads(F,FT):
    a=tri(F); b=tri(FT); k=(a[:,0]!=a[:,1])&(a[:,1]!=a[:,2])&(a[:,0]!=a[:,2]); return a[k],b[k]
def vnormals(V,F):
    n=np.zeros_like(V,dtype=np.float64); c=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]])
    for k in range(3): np.add.at(n,F[:,k],c)
    return nrm(n).astype(f32)
def compact(V,F,*att):
    u,i=np.unique(F,return_inverse=True); return (V[u],i.reshape(F.shape).astype(np.int32),*[a[u] for a in att])
def unweld(V,T,F,FT,N,*att):
    """split verts at uv seams; keeps smooth normals"""
    k=F.astype(np.int64)*(len(T)+1)+FT; u,i=np.unique(k,return_inverse=True); v=u//(len(T)+1); t=u%(len(T)+1); return V[v],T[t],i.reshape(F.shape).astype(np.uint32),N[v],*[a[v] for a in att]
def tangents(V,T,F,N):
    e1=V[F[:,1]]-V[F[:,0]];e2=V[F[:,2]]-V[F[:,0]];d1=T[F[:,1]]-T[F[:,0]];d2=T[F[:,2]]-T[F[:,0]]; r=d1[:,0]*d2[:,1]-d2[:,0]*d1[:,1]; r=np.where(np.abs(r)<1e-12,1e-12,r)[:,None]
    t=(e1*d2[:,1:]-e2*d1[:,1:])/r; b=(e2*d1[:,:1]-e1*d2[:,:1])/r; TT=np.zeros_like(V,dtype=np.float64);BB=TT.copy()
    ar=np.linalg.norm(np.cross(e1,e2),axis=1,keepdims=True); t=nrm(t)*ar; b=nrm(b)*ar
    for k in range(3): np.add.at(TT,F[:,k],t); np.add.at(BB,F[:,k],b)
    TT=TT-N*(TT*N).sum(1,keepdims=True); bad=np.linalg.norm(TT,axis=1)<1e-9; TT[bad]=np.cross(N[bad],[0,1,.01]); TT=nrm(TT); h=np.where((np.cross(N,TT)*BB).sum(1)<0,1,-1); return np.concatenate([TT,h[:,None]],1).astype(f32)
# ───────── GLB writer ─────────
class Glb:
    def __init__(s,skeleton=True,extras=None):
        s.b=bytearray(); s.j={'asset':{'version':'2.0','generator':'dernier-arret zombies'},'scene':0,'scenes':[{'nodes':[]}],'nodes':[],'meshes':[],'accessors':[],'bufferViews':[],'buffers':[{}],'materials':[],'textures':[],'images':[],'samplers':[{'wrapS':10497,'wrapT':10497}]}; s.skel=skeleton; s.ic={}
        if skeleton:
            P,_=shared(); L=P.copy()
            for i,n in enumerate(J):
                if PI[i]>=0: L[i]=P[i]-P[PI[i]]
                nd={'name':n,'translation':[round(float(x),6) for x in L[i]]}; c=[k for k in range(len(J)) if PI[k]==i]
                if c: nd['children']=c
                s.j['nodes'].append(nd)
            ib=np.tile(np.eye(4,dtype=f32),(len(J),1,1)); ib[:,3,:3]=-P; a=s.acc(ib.reshape(-1,16),'MAT4'); s.j['skins']=[{'name':'zombie','joints':list(range(len(J))),'inverseBindMatrices':a,'skeleton':0}]; s.j['scenes'][0]['nodes'].append(0)
    def bv(s,d,t=None):
        s.b+=b'\0'*((-len(s.b))%4); v={'buffer':0,'byteOffset':len(s.b),'byteLength':len(d)}; 
        if t: v['target']=t
        s.b+=d; s.j['bufferViews'].append(v); return len(s.j['bufferViews'])-1
    def acc(s,a,ty,t=None,mm=False,norm=False):
        ct={'float32':5126,'uint32':5125,'uint16':5123,'uint8':5121}[a.dtype.name]; d={'bufferView':s.bv(np.ascontiguousarray(a).tobytes(),t),'componentType':ct,'count':len(a),'type':ty}
        if mm: d['min']=[float(x) for x in np.atleast_1d(a.min(0))]; d['max']=[float(x) for x in np.atleast_1d(a.max(0))]
        if norm: d['normalized']=True
        s.j['accessors'].append(d); return len(s.j['accessors'])-1
    def tex(s,im,q=93):
        if im is None: return None
        if isinstance(im,np.ndarray): im=Image.fromarray((np.clip(im,0,1)*255+.5).astype(np.uint8))
        b=io.BytesIO(); im.save(b,'PNG',compress_level=1); d=b.getvalue(); k=hash(d)
        if k in s.ic: return {'index':s.ic[k]}
        s.j['images'].append({'bufferView':s.bv(d),'mimeType':'image/png','name':'img%d'%len(s.j['images'])}); s.j['textures'].append({'source':len(s.j['images'])-1,'sampler':0}); s.ic[k]=len(s.j['textures'])-1; return {'index':s.ic[k]}
    def material(s,name,color=None,normal=None,orm=None,emis=None,base=(1,1,1,1),rough=1.,metal=0.,alpha='OPAQUE',cut=.5,double=False,extras=None,emf=None):
        m={'name':name,'pbrMetallicRoughness':{'baseColorFactor':list(base),'roughnessFactor':rough,'metallicFactor':1. if orm is not None else metal},'extras':extras or {}}
        t=s.tex(color); 
        if t: m['pbrMetallicRoughness']['baseColorTexture']=t
        t=s.tex(orm)
        if t: m['pbrMetallicRoughness']['metallicRoughnessTexture']=t; m['occlusionTexture']=dict(t)
        t=s.tex(normal)
        if t: m['normalTexture']=t
        t=s.tex(emis)
        if t: m['emissiveTexture']=t; m['emissiveFactor']=list(emf or (1,1,1))
        if alpha!='OPAQUE': m['alphaMode']=alpha
        if alpha=='MASK': m['alphaCutoff']=cut
        if double: m['doubleSided']=True
        s.j['materials'].append(m); return len(s.j['materials'])-1
    def prim(s,V,F,N,T,mat,X=None,C=None):
        """T in glTF uv convention (v down)"""
        A={'POSITION':s.acc(V.astype(f32),'VEC3',34962,True),'NORMAL':s.acc(N.astype(f32),'VEC3',34962),'TEXCOORD_0':s.acc(T.astype(f32),'VEC2',34962),'TANGENT':s.acc(tangents(V,T,F,N),'VEC4',34962)}
        if C is not None: A['COLOR_0']=s.acc((np.clip(C,0,1)*255).astype(np.uint8),'VEC4',34962,norm=True)
        if X is not None:
            o=np.argsort(-X,1)[:,:4]; w=np.take_along_axis(X,o,1); w=w/w.sum(1,keepdims=True); o=np.where(w<=1e-4,0,o); w=np.where(w<=1e-4,0,w); w/=w.sum(1,keepdims=True)
            A['JOINTS_0']=s.acc(o.astype(np.uint8),'VEC4',34962); A['WEIGHTS_0']=s.acc(w.astype(f32),'VEC4',34962)
        return {'attributes':A,'indices':s.acc(F.astype(np.uint32).reshape(-1),'SCALAR',34963),'material':mat}
    def mesh(s,name,prims,skinned=True,parent=None,t=None):
        s.j['meshes'].append({'name':name,'primitives':prims}); n={'name':name,'mesh':len(s.j['meshes'])-1}
        if skinned: n['skin']=0
        if t is not None: n['translation']=list(map(float,t))
        s.j['nodes'].append(n); k=len(s.j['nodes'])-1; (s.j['scenes'][0]['nodes'] if parent is None else s.j['nodes'][parent].setdefault('children',[])).append(k); return k
    def anim(s,name,rot,pos,fps=30):
        """rot (T,36,4 xyzw) local; pos: (T,3) hips local translation; root pos optional via dict"""
        n=len(rot); ta=s.acc((np.arange(n)/fps).astype(f32),'SCALAR',mm=True); ch=[];sa=[]
        def add(node,path,v):
            v=v.astype(f32)
            if np.abs(v-v[0]).max()<1e-5: v=v[[0,-1]]; tt=s._two(n,fps)
            else: tt=ta
            sa.append({'input':tt,'output':s.acc(v,'VEC4' if path=='rotation' else 'VEC3'),'interpolation':'LINEAR'}); ch.append({'sampler':len(sa)-1,'target':{'node':node,'path':path}})
        for j in range(1,len(J)): add(j,'rotation',rot[:,j])
        add(JI['hips'],'translation',pos); s.j.setdefault('animations',[]).append({'name':name,'channels':ch,'samplers':sa})
    def _two(s,n,fps):
        k=('two',n)
        if k not in s.ic: s.ic[k]=s.acc(np.array([0,(n-1)/fps],f32),'SCALAR',mm=True)
        return s.ic[k]
    def save(s,p):
        for k in('images','textures','materials','meshes'): 
            if not s.j[k]: del s.j[k]
        s.b+=b'\0'*((-len(s.b))%4); s.j['buffers'][0]['byteLength']=len(s.b); js=json.dumps(s.j,separators=(',',':')).encode(); js+=b' '*((-len(js))%4)
        os.makedirs(os.path.dirname(os.path.abspath(p)),exist_ok=True); open(p,'wb').write(struct.pack('<4sII',b'glTF',2,28+len(js)+len(s.b))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(s.b),b'BIN\0')+s.b)
