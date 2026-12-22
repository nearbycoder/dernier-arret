"""mocap — BVH parsing, retarget to the shared identity-rest skeleton, contacts, IK, looping, layering."""
import sys; sys.path.insert(0,__file__.rsplit('/',1)[0])
from zcore import *
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation as Ro, Slerp
def RA(ax,a,deg=False):
    a=np.asarray(a,float); return Ro.from_euler(ax,a if a.ndim==0 else a[...,None],degrees=deg).as_matrix()
SRC=W+'/src'; SP,SE=shared(); NJ=len(J)
def parse(path):
    L=open(path).read().split('\n'); names=[];par=[];off=[];chs=[];st=[];i=0;last=None;ends={}
    while i<len(L):
        p=L[i].split()
        if not p: i+=1; continue
        if p[0] in('ROOT','JOINT'): names.append(p[1]); par.append(st[-1] if st else -1); off.append(None); chs.append(None); last=len(names)-1
        elif p[0]=='End': last=('e',st[-1])
        elif p[0]=='{': st.append(last if not isinstance(last,tuple) else last)
        elif p[0]=='}': st.pop()
        elif p[0]=='OFFSET':
            o=[float(x) for x in p[1:4]]
            if isinstance(st[-1],tuple): ends[st[-1][1]]=o
            else: off[st[-1]]=o
        elif p[0]=='CHANNELS': chs[st[-1]]=p[2:]
        elif p[0]=='MOTION': break
        i+=1
    n=int(L[i+1].split()[1]); ft=float(L[i+2].split()[-1]); D=np.array(' '.join(L[i+3:i+3+n]).split(),dtype=np.float64).reshape(n,-1); return names,par,np.array(off),chs,ends,ft,D
_c={}
def load(path,fps=30):
    """→ dict(names, par, off(m scale unknown), G (T,j,3,3) global rot, P (T,j,3) global pos) resampled to fps"""
    if path in _c: return _c[path]
    ca=W+'/cache/bvh_'+os.path.basename(path)+'.npz'
    if os.path.exists(ca): z=np.load(ca,allow_pickle=True); d={k:z[k] for k in('par','off','G','P')}; d['names']=list(z['names']); _c[path]=d; return d
    nm,par,off,chs,ends,ft,D=parse(path); st=max(1,int(round(1/ft/fps))); D=D[::st]; T=len(D); G=np.zeros((T,len(nm),3,3));P=np.zeros((T,len(nm),3)); c=0
    for j in range(len(nm)):
        rot=np.tile(np.eye(3),(T,1,1)); t=np.tile(off[j],(T,1)); ax='';an=[]
        for ch in chs[j]:
            v=D[:,c]; c+=1
            if ch.endswith('position'): k='XYZ'.index(ch[0]); t[:,k]=v if par[j]<0 else t[:,k]*0+v+0
            else: ax+=ch[0]; an.append(v)
        if ax: rot=Ro.from_euler(ax,np.stack(an,1),degrees=True).as_matrix()
        if par[j]<0: G[:,j]=rot; P[:,j]=t
        else: G[:,j]=G[:,par[j]]@rot; P[:,j]=P[:,par[j]]+np.einsum('tab,b->ta',G[:,par[j]],off[j])
    np.savez(ca,names=np.array(nm),par=par,off=off,G=G,P=P); d={'names':nm,'par':np.array(par),'off':off,'G':G,'P':P}; _c[path]=d; return d
MAPS={'style':{'hips':'Hips','spine':'Chest','spine1':'Chest2','spine2':'Chest4','neck':'Neck','head':'Head',**{a+k:b+v for a,b in(('l_','Left'),('r_','Right')) for k,v in dict(shoulder='Collar',arm='Shoulder',forearm='Elbow',hand='Wrist',upleg='Hip',leg='Knee',foot='Ankle',toe='Toe').items()}},
 'cmu':{'hips':'Hips','spine':'LowerBack','spine1':'Spine','spine2':'Spine1','neck':'Neck1','head':'Head',**{a+k:b+v for a,b in(('l_','Left'),('r_','Right')) for k,v in dict(shoulder='Shoulder',arm='Arm',forearm='ForeArm',hand='Hand',upleg='UpLeg',leg='Leg',foot='Foot',toe='ToeBase').items()}}}
def frame(p,s): p=nrm(p); s=nrm(s-p*(s@p)); return np.stack([p,s,np.cross(p,s)],1)
def dirs_mine(n):
    s=n[:2]; k=n[2:]; b=lambda q:SE[JI[s+q]]-SP[JI[s+q]]
    if k in('arm','forearm'): return b(k),np.cross(b('arm'),b('forearm'))
    if k=='hand': return b(k),SP[JI[s+'index1']]-SP[JI[s+'mid1']]
    if k in('upleg','leg'): return b(k),np.array([1.,0,0])
def retarget(path,a=None,b=None,kind='style'):
    """→ R (T,36,3,3) global rots, H (T,3) hips pos in metres (world), src joint pos for reference"""
    d=load(path); m=MAPS[kind]; ix={k:d['names'].index(v) for k,v in m.items()}; s=slice(a,b); G=d['G'][s]; P=d['P'][s]; T=len(G); R=np.tile(np.eye(3),(T,NJ,1,1))
    for n in J:
        if n in ix:
            g=G[:,ix[n]]; k=n[2:]; A=np.eye(3)
            if n[:2] in('l_','r_') and k in('arm','forearm','hand','upleg','leg'):
                sg=1 if n[0]=='l' else -1; p,h=dirs_mine(n)
                if k in('arm','forearm'): sp=np.array([sg,0,0.]); sh=np.cross(sp,[0,0,1.])
                elif k=='hand': sp=np.array([sg,0,0.]); sh=np.array([0,0,1.])
                else: j=ix[n]; c=ix[n[:2]+('leg' if k=='upleg' else 'foot')]; sp=d['off'][c]; sh=np.array([1.,0,0])
                A=frame(sp,sh)@frame(p,h).T
            R[:,JI[n]]=g@A
    ll=lambda P_:np.linalg.norm(P_[:,ix['l_upleg']]-P_[:,ix['l_leg']],axis=1).mean()+np.linalg.norm(P_[:,ix['l_leg']]-P_[:,ix['l_foot']],axis=1).mean()
    my=np.linalg.norm(SP[JI['l_upleg']]-SP[JI['l_leg']])+np.linalg.norm(SP[JI['l_leg']]-SP[JI['l_foot']]); sc=my/ll(P)
    hj=(P[:,ix['l_upleg']]+P[:,ix['r_upleg']])/2*sc; mid=(SP[JI['l_upleg']]+SP[JI['r_upleg']])/2-SP[JI['hips']]; H=hj-np.einsum('tab,b->ta',R[:,1],mid)
    # feet: calibrate so the average planted orientation is flat
    foot={}
    for q in('l_','r_'):
        F=P[:,ix[q+'foot']]*sc; To=P[:,ix[q+'toe']]*sc; vs=np.linalg.norm(np.gradient(To,axis=0),axis=1)*30; hh=To[:,1]; lo=np.percentile(hh,8); pl=(vs<np.percentile(vs,35)+.05)&(hh<lo+.03); pl=pl if pl.sum()>4 else hh<=np.percentile(hh,20)
        g=G[:,ix[q+'foot']]; fd=To-F; yaw=np.arctan2(fd[:,0],fd[:,2])
        Y=RA('y',yaw); C=np.einsum('tba,tbc->tac',g,Y)[pl]; U,_,Vt=np.linalg.svd(C.mean(0)); Af=U@Vt; 
        if np.linalg.det(Af)<0: Af=U@np.diag([1,1,-1])@Vt
        my=SE[JI[q+'foot']]-SP[JI[q+'foot']]; my=np.arctan2(my[0],my[2]); Af=Af@RA('y',-my)
        foot[q]=Af; R[:,JI[q+'foot']]=g@Af; tg=G[:,ix[q+'toe']]; C=np.einsum('tba,tbc->tac',tg,R[:,JI[q+'foot']])[pl]; U,_,Vt=np.linalg.svd(C.mean(0)); R[:,JI[q+'toe']]=tg@(U@Vt)
    return {'R':R,'H':H,'T':T}
def g2l(R): L=R.copy(); L[:,1:]=np.einsum('tjba,tjbc->tjac',R[:,PI[1:]],R[:,1:]); return L
def l2g(L):
    R=L.copy()
    for j in range(1,NJ): R[:,j]=R[:,PI[j]]@L[:,j]
    return R
OFF=np.array([SP[i]-SP[PI[i]] if PI[i]>=0 else SP[i] for i in range(NJ)],np.float64)
def fk(R,H):
    P=np.zeros((len(R),NJ,3)); P[:,1]=H
    for j in range(2,NJ): P[:,j]=P[:,PI[j]]+np.einsum('tab,b->ta',R[:,PI[j]],OFF[j])
    return P
def smooth(R,s):
    q=Ro.from_matrix(R.reshape(-1,3,3)).as_quat().reshape(*R.shape[:2],4)
    for t in range(1,len(q)): f=(q[t]*q[t-1]).sum(-1)<0; q[t][f]*=-1
    q=nrm(gaussian_filter1d(q,s,axis=0,mode='nearest')); return Ro.from_quat(q.reshape(-1,4)).as_matrix().reshape(R.shape)
def qblend(A,B,w):
    """slerp arrays of (…,3,3) with weights broadcastable to batch"""
    r=Ro.from_matrix(np.einsum('...ba,...bc->...ac',A,B).reshape(-1,3,3)).as_rotvec().reshape(A.shape[:-2]+(3,)); w=np.broadcast_to(np.asarray(w,float),A.shape[:-2])[...,None]
    return np.einsum('...ab,...bc->...ac',A,Ro.from_rotvec((r*w).reshape(-1,3)).as_matrix().reshape(A.shape))
def ik2(R,H,a,b,c,tgt,w=None,minbend=.06):
    """two-bone IK on global rotations: joint c of chain a-b-c reaches tgt (T,3). keeps bend plane."""
    P=fk(R,H); A=P[:,a]; B=P[:,b]; C=P[:,c]; l1=np.linalg.norm(OFF[b]); l2=np.linalg.norm(OFF[c]); D=tgt if w is None else C+(tgt-C)*np.asarray(w)[:,None]
    d=D-A; L=np.clip(np.linalg.norm(d,axis=1),abs(l1-l2)+.02,l1+l2-minbend*.05); dn=nrm(d); pole=(B-A)-dn*((B-A)*dn).sum(1,keepdims=True); bad=np.linalg.norm(pole,axis=1)<1e-4; pole[bad]=R[bad,a]@np.array([0,0,1.]); pole=nrm(pole-dn*(pole*dn).sum(1,keepdims=True))
    ca=np.clip((l1*l1+L*L-l2*l2)/(2*l1*L),-1,1); sa=np.sqrt(1-ca*ca); nB=A+(dn*ca[:,None]+pole*sa[:,None])*l1; nC=A+dn*L[:,None]
    def arc(u,v):
        u=nrm(u);v=nrm(v);x=np.cross(u,v);c_=(u*v).sum(1); K=np.zeros((len(u),3,3)); K[:,0,1]=-x[:,2];K[:,0,2]=x[:,1];K[:,1,0]=x[:,2];K[:,1,2]=-x[:,0];K[:,2,0]=-x[:,1];K[:,2,1]=x[:,0]; return np.eye(3)+K+K@K/(1+np.maximum(c_,-.999))[:,None,None]
    o={j:R[:,j].copy() for j in range(NJ)}; Rn=R.copy(); Rn[:,a]=arc(B-A,nB-A)@R[:,a]; Rn[:,b]=arc(np.einsum('tab,b->ta',R[:,b],OFF[c]),nC-nB)@R[:,b]; return Rn,nC
def contacts(P,q,vth=.35,hth=.05):
    """ground contact mask per frame for foot q from ankle & toe speed/height"""
    f=P[:,JI[q+'foot']]; t=P[:,JI[q+'toe']]; v=np.minimum(np.linalg.norm(np.gradient(f,axis=0)[:,[0,2]],axis=1),np.linalg.norm(np.gradient(t,axis=0)[:,[0,2]],axis=1))*30; hf=np.percentile(f[:,1],10); ht=np.percentile(t[:,1],10)
    m=(v<vth)&((f[:,1]<hf+hth)|(t[:,1]<ht+hth*.6)); 
    m=gaussian_filter1d(m.astype(float),1.0)>.5; return m
def runs(m):
    o=[];s=None
    for i,x in enumerate(m):
        if x and s is None: s=i
        if not x and s is not None: o.append((s,i-1)); s=None
    if s is not None: o.append((s,len(m)-1))
    return o
def plant(R,H,cm=None,vth=.35,blend=4,minlen=3,ground=True):
    """lock feet in world while in contact, keep above ground; returns R,H,contacts"""
    P=fk(R,H); T=len(R); C={}
    if ground: # drop / raise so that lowest planted toe rests at rest height
        rt=SP[JI['l_toe'],1]; low=np.minimum(P[:,JI['l_toe'],1],P[:,JI['r_toe'],1]); g=np.percentile(low,12)-rt; H=H-[0,g,0]; P=fk(R,H)
    for q in('l_','r_'):
        m=contacts(P,q,vth) if cm is None else cm[q]; rr=[r for r in runs(m) if r[1]-r[0]>=minlen]; C[q]=rr; f=P[:,JI[q+'foot']]; tgt=f.copy(); w=np.zeros(T); dl=np.zeros((T,3)); 
        for s,e in rr:
            seg=f[s:e+1]; mid=np.median(P[s:e+1,JI[q+'toe']],0) ; # lock the toe point: ankle target = toe lock − foot vector
            vec=f[s:e+1]-P[s:e+1,JI[q+'toe']]; lock=mid.copy(); lock[1]=SP[JI[q+'toe'],1]+max(0,min(.02,lock[1]-SP[JI[q+'toe'],1]))*.3; dl[s:e+1]=(lock+vec)-seg; w[s:e+1]=1
        # interpolate the correction outside contacts so there is no pop
        if rr:
            k=np.where(w>0)[0]; full=np.stack([np.interp(np.arange(T),k,dl[k,c]) for c in range(3)],1); dist=np.min(np.abs(np.arange(T)[:,None]-k[None]),1); fall=np.clip(1-dist/ (blend*3),0,1); fall=fall*fall*(3-2*fall); dl=np.where(w[:,None]>0,dl,full*fall[:,None])
        tgt=f+dl; toe=tgt+np.einsum('tab,b->ta',R[:,JI[q+'foot']],OFF[JI[q+'toe']]); tgt[:,1]+=np.maximum(0,SP[JI[q+'toe'],1]-.002-toe[:,1]); tgt[:,1]=np.maximum(tgt[:,1],SP[JI[q+'foot'],1]-.012)
        R,_=ik2(R,H,JI[q+'upleg'],JI[q+'leg'],JI[q+'foot'],tgt)
    return R,H,C
def heading(R): f=R[:,1,:,2]+R[:,JI['spine2'],:,2]; return np.unwrap(np.arctan2(f[:,0],f[:,2]))
def yawrot(R,H,y,o=(0,0,0)):
    Y=RA('y',y); return np.einsum('ab,tjbc->tjac',Y,R),(H-o)@Y.T
def find_loop(R,H,lo=60,hi=170,straight=.25,sp=None,skip=0):
    """best looping windows: returns list of (cost,s,e)"""
    P=fk(R,H); hd=gaussian_filter1d(np.unwrap(np.arctan2(*np.gradient(gaussian_filter1d(H,12,axis=0),axis=0)[:,[0,2]].T)),10); hy=gaussian_filter1d(heading(R),8); T=len(R)
    Y=RA('y',-hy); Q=np.einsum('tab,tjb->tja',Y,P-P[:,1:2]*[1,0,1]); k=[JI[x] for x in('hips','spine2','head','l_hand','r_hand','l_forearm','r_forearm','l_leg','r_leg','l_foot','r_foot','l_toe','r_toe')]; Q=Q[:,k]; V=np.gradient(Q,axis=0)*6; X=np.concatenate([Q.reshape(T,-1),V.reshape(T,-1)],1); o=[]
    for L in range(lo,min(hi,T-10),2):
        s=np.arange(skip,T-L,3); c=np.sqrt(((X[s]-X[s+L])**2).sum(1)); dy=np.abs(hy[s+L]-hy[s])+np.array([np.ptp(hd[a:a+L]) for a in s]); c=c+np.maximum(0,dy-straight)*3+np.maximum(0,(sp or 0)-np.linalg.norm((H[s+L]-H[s])[:,[0,2]],axis=1)/L*30)*4; i=np.argmin(c); o.append((c[i],s[i],s[i]+L))
    o.sort(); return o
def make_loop(R,H,s,e,bl=10):
    """cut [s,e), cross-fade tail into frames before s so that frame e == frame s; in place. returns R,H,speed"""
    hy=gaussian_filter1d(heading(R),8); L=e-s; tr=H[e]-H[s]; y=np.arctan2(tr[0],tr[2]); R,H=yawrot(R,H,-y,H[s]*[1,0,1]); tr=H[e]-H[s]; v=tr[2]/L; lat=tr[0]/L
    t=np.arange(len(H))-s; H=H-np.stack([t*lat,t*0,t*v],1); RR=R[s:e+1].copy(); HH=H[s:e+1].copy()
    if s-bl>=0:
        for i in range(bl+1): w=(i/bl); w=w*w*(3-2*w); k=L-bl+i; RR[k]=qblend(R[s+k],R[s-bl+i],w); HH[k]=H[s+k]*(1-w)+H[s-bl+i]*w
    else:
        for i in range(bl+1): w=(i/bl); w=w*w*(3-2*w); k=L-bl+i; RR[k]=qblend(R[s+k],R[s],w); HH[k]=H[s+k]*(1-w)+H[s]*w
    RR[-1]=RR[0]; HH[-1]=HH[0]; return RR,HH,v*30
# ───────── layering in local space ─────────
def rx(a): return RA('x',a,True)
def eul(x=0,y=0,z=0): return Ro.from_euler('YXZ',np.stack(np.broadcast_arrays(y,x,z),-1),degrees=True).as_matrix()
def noise(T,seed,per=30,loop=True,oct=2):
    """smooth −1..1 noise, periodic over T-1 frames when loop"""
    r=np.random.default_rng(int(seed)+1000); n=T-1; o=np.zeros(T); a=1.;s=0
    for k in range(oct):
        c=max(2,int(round(n/per*2**k))); pts=r.uniform(-1,1,c+1); 
        if loop: pts[-1]=pts[0]
        x=np.linspace(0,c,T); 
        if loop: xs=np.arange(-2,c+3); ys=pts[:-1][xs%c]
        else: xs=np.arange(-2,c+3); ys=pts[np.clip(xs,0,c)]
        from scipy.interpolate import CubicSpline
        o+=a*CubicSpline(xs,ys)(x); s+=a; a*=.45
    return o/s
def fingers(L,l=.5,r=.5,seed=0,loop=True,claw=.5):
    """procedural finger pose: curl 0..1 per hand (arrays ok)"""
    T=len(L)
    for q,c in(('l_',l),('r_',r)):
        sg=1 if q=='l_' else -1; u=SE[JI[q+'index1']]-SP[JI[q+'index1']]; th=SP[JI[q+'index1']]-SP[JI[q+'mid1']]; h=nrm(SE[JI[q+'hand']]-SP[JI[q+'hand']]); ax=nrm(th-h*(th@h))*sg*-1   # curl axis = thumb-side direction
        pal=nrm(np.cross(h,ax)); c=np.clip(np.broadcast_to(np.asarray(c,float),(T,))+noise(T,seed+sg*3,24,loop)*.12,0,1.2)
        test=Ro.from_rotvec(ax*.5).apply(u); 
        for n,k,o in(('index1',.55,0),('index2',1.05,.1),('mid1',.75,.05),('mid2',1.15,.12)):
            a=(c*1.15*k+claw*(.35 if n.endswith('2') else -.18)+noise(T,seed+7+len(n)+ord(n[0])%7+ord(n[-1])%5,18,loop)*.05); L[:,JI[q+n]]=Ro.from_rotvec(CURL[q]*a[:,None]).as_matrix()
        for n,k in(('thumb1',.25),('thumb2',.6)): L[:,JI[q+n]]=Ro.from_rotvec(CURLT[q]*(c*k)[:,None]).as_matrix()
    return L
def _curl():
    o={};t={}
    for q in('l_','r_'):
        i=SP[JI[q+'index1']];m=SP[JI[q+'mid1']];h=SP[JI[q+'hand']]; hd=nrm(m-h); side=nrm((i-m)-hd*((i-m)@hd)); n=np.cross(hd,side); f=SE[JI[q+'mid2']]-SP[JI[q+'mid1']]   # fingers already droop towards the palm
        pal=n if n@f>0 else -n; ax=nrm(np.cross(hd,pal)); o[q]=ax; td=nrm(SE[JI[q+'thumb2']]-SP[JI[q+'thumb1']]); t[q]=nrm(np.cross(td,nrm(m+pal*.03-SP[JI[q+'thumb1']])))
    return o,t
CURL,CURLT=_curl()
def quats(L):
    q=Ro.from_matrix(L.reshape(-1,3,3)).as_quat().reshape(*L.shape[:2],4)
    for t in range(1,len(q)): f=(q[t]*q[t-1]).sum(-1)<0; q[t][f]*=-1
    return q.astype(f32)
