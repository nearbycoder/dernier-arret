"""anim.py [ids…] — second build stage: work/weapons/raw/<id>.glb (from build.py) → work/weapons/<id>.glb + public/assets/weapons/<id>.json.
Re-grips the hands from tools/weapons/grips.json, re-solves the arms, fixes the slide logic, authors the check clips, extends the sleeves.
Everything works on local TRS tracks at 60 fps. Spaces as in build.py (root: metres, -Z barrel, +Y up)."""
import sys,os,json,struct; sys.path.insert(0,os.path.dirname(__file__)); from hand import *
FPS=60; ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((np.asarray(x,float)-a)/(b-a),0,1))
def q2R(q): x,y,z,w=q; return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def slerp(a,b,t):
    a=np.asarray(a,float); b=np.asarray(b,float); d=a@b; b=-b if d<0 else b; d=abs(d)
    if d>.9995: q=a+(b-a)*t; return q/np.linalg.norm(q)
    o=np.arccos(d); return (np.sin((1-t)*o)*a+np.sin(t*o)*b)/np.sin(o)
def mixM(A,B,t): return T4(q2R(slerp(m2q(A[:3,:3]),m2q(B[:3,:3]),t)),A[:3,3]*(1-t)+B[:3,3]*t)
class Clips:
    """locals per clip: list (frames) of {node index: 4x4}"""
    def __init__(s,rig): s.r=rig; s.c={}; s.anim=[i for i,n in enumerate(rig.g.names) if n not in('root','arms','muzzle','eject','light','sight','mag_well','lamp','dot')]
    def load(s,name,dur): n=int(round(dur*FPS))+1; s.c[name]=[s.r.clip(name,(i+.01)/FPS) for i in range(n)]; return s.c[name]
    def world(s,L): return s.r.fk(L)
    def setworld(s,W): return s.r.locals_from(W)
def sleeves(r,ext=.34):
    """extrude the open ends of both sleeves so that no camera angle or FOV shows a hole"""
    P=r.P; w=np.unique(P.round(5),axis=0,return_inverse=True)[1].ravel(); E=np.stack([w[r.F],np.roll(w[r.F],-1,1)],-1).reshape(-1,2); key=np.sort(E,1); ue,inv,c=np.unique(key,axis=0,return_inverse=True,return_counts=True); inv=inv.ravel(); first=np.zeros(w.max()+1,int); first[w]=np.arange(len(w)); o=dict(P=[r.P],N=[r.N],uv=[r.uv],J=[r.J],Wt=[r.Wt],src=[np.arange(len(P))]); F=[r.F]; n=len(P)
    for sd in 'LR':
        ed=E[(c[inv]==1)&(r.dom[first[E[:,0]]]==sd+'_arm')&(r.dom[first[E[:,1]]]==sd+'_arm')]; nx={a:b for a,b in ed}; st=ed[0,0]; loop=[st]
        while nx[loop[-1]]!=st: loop.append(nx[loop[-1]])
        v=first[np.array(loop)]; m=len(v); B=r.B; ax=un(B[sd+'_arm'][:3,3]-B[sd+'_elbow'][:3,3]); ctr=P[v].mean(0); down=np.array([(-1 if sd=='L' else 1)*.2,-.75,.65]); ring=[v]; near=np.where(r.dom==sd+'_arm')[0]; j=r.jn.index(sd+'_arm'); pos=ctr.copy(); d=ax.copy()
        for k in range(1,7):
            d=un(ax*max(0,1-k/3)+down*min(1,k/3)); pos=pos+d*ext/6; R=between(ax,d); Q=(P[v]-ctr)@R.T*(1+.03*k)+pos; N=(r.N[v])@R.T; uv=r.uv[near[((P[v]-ax*(k*ext/6*.8))[:,None]-P[near][None]).__pow__(2).sum(2).argmin(1)]]; o['P'].append(Q); o['N'].append(N); o['uv'].append(uv); J=np.zeros((m,4),int); J[:,0]=j; W=np.zeros((m,4)); W[:,0]=1; o['J'].append(J); o['Wt'].append(W); o['src'].append(v); ring.append(np.arange(n,n+m)); n+=m
        for a,b in zip(ring[:-1],ring[1:]): i=np.arange(m); k=(i+1)%m; F+= [np.stack([a[k],a[i],b[i]],1),np.stack([a[k],b[i],b[k]],1)]
    return {k:np.concatenate(v) for k,v in o.items()},np.concatenate(F)
class Out:
    """rewrites a GLB: keeps meshes, materials, images; replaces animations, node rest poses and the arm mesh"""
    def __init__(s,g): s.g=g; s.j=json.loads(json.dumps(g.j)); s.b=bytearray(); s.bvs=[]; s.accs=[]; s.map={}
    def bv(s,d): s.b+=b'\0'*((-len(s.b))%4); s.bvs.append(dict(buffer=0,byteOffset=len(s.b),byteLength=len(d))); s.b+=d; return len(s.bvs)-1
    def acc(s,a,ty,mm=False):
        a=np.ascontiguousarray(a); ct={'float32':5126,'uint32':5125,'uint16':5123}[a.dtype.name]; d=dict(bufferView=s.bv(a.tobytes()),componentType=ct,count=len(a),type=ty)
        if mm: f=a.reshape(len(a),-1); d['min']=[float(x) for x in f.min(0)]; d['max']=[float(x) for x in f.max(0)]
        s.accs.append(d); return len(s.accs)-1
    def keep(s,i):
        if i not in s.map:
            a=dict(s.j['accessors'][i]); v=s.g.acc(i); d=dict(a); d.pop('byteOffset',None); d['bufferView']=s.bv(v.tobytes()); s.accs.append(d); s.map[i]=len(s.accs)-1
        return s.map[i]
    def write(s,f,clips,arms,rest):
        j=s.j; g=s.g; am=g.nodes[g.names.index('arms')]['mesh']
        for mi,m in enumerate(j['meshes']):
            for p in m['primitives']:
                if mi==am:
                    A,F=arms; src=A['src']; a=p['attributes']; o={}
                    for k,i in a.items():
                        if k=='POSITION': o[k]=s.acc(A['P'].astype(np.float32),'VEC3',True)
                        elif k=='NORMAL': o[k]=s.acc(A['N'].astype(np.float32),'VEC3')
                        elif k=='TEXCOORD_0': o[k]=s.acc(A['uv'].astype(np.float32),'VEC2')
                        elif k=='JOINTS_0': o[k]=s.acc(A['J'].astype(np.uint16),'VEC4')
                        elif k=='WEIGHTS_0': o[k]=s.acc(A['Wt'].astype(np.float32),'VEC4')
                        else: o[k]=s.acc(g.acc(i)[src].astype(np.float32),j['accessors'][i]['type'])
                    p['attributes']=o; p['indices']=s.acc(F.astype(np.uint32).ravel(),'SCALAR')
                else: p['attributes']={k:s.keep(i) for k,i in p['attributes'].items()}; p['indices']=s.keep(p['indices'])
        for sk in j['skins']: sk['inverseBindMatrices']=s.keep(sk['inverseBindMatrices'])
        for im in j.get('images',[]): v=g.j['bufferViews'][im['bufferView']]; o=v.get('byteOffset',0); im['bufferView']=s.bv(g.bin[o:o+v['byteLength']])
        for i,M in rest.items(): j['nodes'][i]['translation']=[float(x) for x in M[:3,3]]; j['nodes'][i]['rotation']=[float(x) for x in m2q(M[:3,:3])]
        j['animations']=[]; times={}
        def T(n):
            if n not in times: times[n]=s.acc((np.arange(n)/FPS).astype(np.float32),'SCALAR',True)
            return times[n]
        for name,L in clips.items():
            an=dict(name=name,channels=[],samplers=[]); n=len(L)
            for i in L[0]:
                if i not in rest: continue
                t=np.array([x[i][:3,3] for x in L]); q=np.array([m2q(x[i][:3,:3]) for x in L])
                for k in range(1,n):
                    if q[k]@q[k-1]<0: q[k]*=-1
                r0=rest[i]; q0=m2q(r0[:3,:3]); q0=q0 if q0@q[0]>0 else -q0
                if name=='fire' and (g.names[i]=='gun' or g.names[i][:2] in('L_','R_')): continue
                for path,v,b,ty in (('translation',t,r0[:3,3],'VEC3'),('rotation',q,q0,'VEC4')):
                    if np.abs(v-v[:1]).max()<1e-5: v=v[:1]
                    an['samplers'].append(dict(input=T(len(v)),output=s.acc(v.astype(np.float32),ty),interpolation='LINEAR')); an['channels'].append(dict(sampler=len(an['samplers'])-1,target=dict(node=i,path=path)))
            j['animations'].append(an)
        j['accessors']=s.accs; j['bufferViews']=s.bvs; s.b+=b'\0'*((-len(s.b))%4); j['buffers']=[dict(byteLength=len(s.b))]; js=json.dumps(j,separators=(',',':')).encode(); js+=b' '*((-len(js))%4)
        open(f,'wb').write(struct.pack('<4sII',b'glTF',2,28+len(js)+len(s.b))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(s.b),b'BIN\0')+bytes(s.b))
GF='tools/weapons/grips.json'
def save_grip(wid,r,W,extra=None):
    """store hand poses relative to the gun: wrist matrices, finger locals, shoulders"""
    D=json.load(open(GF)) if os.path.exists(GF) else {}; Gi=np.linalg.inv(W[r.ix['gun']]); L=r.locals_from(W); o={}
    for sd in 'LR': o[sd]=dict(wrist=(Gi@W[r.ix[sd+'_wrist']]).round(6).tolist(),fingers={n:m2q(L[r.ix[n]][:3,:3]).round(6).tolist() for n in r.jn if n[0]==sd and n[2:] not in('arm','elbow','wrist')},shoulder=W[r.ix[sd+'_arm']][:3,3].round(5).tolist(),elbow=W[r.ix[sd+'_elbow']][:3,3].round(5).tolist())
    D[wid]=o; json.dump(D,open(GF,'w'),indent=0)
def regrip(r,C,grip):
    """retarget every clip from the old idle grip to the new one; the change fades out as the support hand leaves the gun"""
    I0=r.fk(C.c['idle'][0]); g=r.ix['gun']; Gi0=np.linalg.inv(I0[g])
    for name,Ls in C.c.items():
        Ws=[r.fk(L) for L in Ls]; n=len(Ls)
        for sd in 'LR':
            w,a,e=(r.ix[f'{sd}_{x}'] for x in('wrist','arm','elbow')); G=grip[sd]; N0=np.array(G['wrist']); O0=Gi0@I0[w]; D=N0@np.linalg.inv(O0); dS=np.array(G['shoulder'])-I0[a][:3,3]; dE=np.array(G['elbow'])-I0[e][:3,3]; rel=[np.linalg.inv(W[g])@W[w] for W in Ws]
            if sd=='R': k=np.ones(n)
            else: d=np.array([np.linalg.norm(x[:3,3]-O0[:3,3]) for x in rel]); an=np.array([np.degrees(2*np.arccos(np.clip(abs(m2q(x[:3,:3])@m2q(O0[:3,:3])),0,1))) for x in rel]); k=1-ss(.012,.085,d+an*.0006)
            for i,W in enumerate(Ws):
                L=Ls[i]; Sc=W[a][:3,3]+dS; Ec=W[e][:3,3]+dE; W[w]=W[g]@mixM(np.eye(4),D,k[i])@rel[i]
                for fn,q in G['fingers'].items(): j=r.ix[fn]; M=L[j].copy(); M[:3,:3]=q2R(slerp(m2q(M[:3,:3]),q,k[i])); L[j]=M
                W2=arm(r,W,sd,Sc,Ec-Sc); 
                for x in(a,e): W[x]=W2[x]
                L[a]=W[a]; L[e]=np.linalg.inv(W[a])@W[e]; L[w]=np.linalg.inv(W[e])@W[w]
def rot(ax,d): return rv(np.radians(d)*np.array(ax,float))
# ───────── authoring helpers
def track(keys,n):
    """keys: [(frame, 4x4 relative to the gun, {finger: quat} , stop?)] → per-frame (matrix, fingers). Hermite path, zero speed at 'stop' keys."""
    f=np.array([k[0] for k in keys],float); q=[m2q(k[1][:3,:3]) for k in keys]
    for i in range(1,len(q)):
        if q[i]@q[i-1]<0: q[i]=-q[i]
    X=np.array([np.r_[k[1][:3,3],b] for k,b in zip(keys,q)]); V=np.zeros_like(X)
    for i in range(1,len(X)-1):
        if not (len(keys[i])>3 and keys[i][3]): V[i]=(X[i+1]-X[i-1])/(f[i+1]-f[i-1])
    o={}
    for t in range(int(np.ceil(f[0])),min(n,int(f[-1])+1)):
        i=min(int(np.searchsorted(f,t,'right'))-1,len(f)-2); h=f[i+1]-f[i]; u=(t-f[i])/h; a,b=X[i],X[i+1]; x=(2*u**3-3*u*u+1)*a+(u**3-2*u*u+u)*h*V[i]+(-2*u**3+3*u*u)*b+(u**3-u*u)*h*V[i+1]; e=float(ss(0,1,u)); A,B=keys[i][2],keys[i+1][2]; o[t]=(T4(q2R(x[3:]/np.linalg.norm(x[3:])),x[:3]),{k:slerp(A[k],B[k],e) for k in A})
    return o
def curve(keys,x):
    """smooth scalar/vector curve through [(frame, value)]: monotone segments (smoothstep)"""
    f=[k[0] for k in keys]; v=[np.atleast_1d(np.array(k[1],float)) for k in keys]
    if x<=f[0]: return v[0]
    if x>=f[-1]: return v[-1]
    i=int(np.searchsorted(f,x,'right'))-1; e=float(ss(0,1,(x-f[i])/(f[i+1]-f[i]))); return v[i]*(1-e)+v[i+1]*e
class Ed:
    def __init__(s,r,C): s.r=r; s.C=C; s.g=r.ix['gun']; s.I=r.fk(C.c['idle'][0]); s.fn={sd:[n for n in r.jn if n[0]==sd and n[2:] not in('arm','elbow','wrist')] for sd in 'LR'}
    def rel(s,W,sd='L'): return np.linalg.inv(W[s.g])@W[s.r.ix[sd+'_wrist']]
    def fing(s,L,sd='L'): return {n:m2q(L[s.r.ix[n]][:3,:3]) for n in s.fn[sd]}
    def put(s,L,M=None,hand=None,fingers=None,shoulder=(0,0,0),pole=None):
        """one frame: move gun+both hands rigidly by M (root space), then place the left hand at `hand` (gun space), re-solve both arms from the clip's shoulders"""
        r=s.r; W=r.fk(L); L=dict(L); S={sd:W[r.ix[sd+'_arm']][:3,3].copy() for sd in 'LR'}; E={sd:W[r.ix[sd+'_elbow']][:3,3].copy() for sd in 'LR'}; M=np.eye(4) if M is None else M
        for n in('gun','L_wrist','R_wrist'): W[r.ix[n]]=M@W[r.ix[n]]
        if hand is not None: W[r.ix['L_wrist']]=W[s.g]@hand; S['L']=S['L']+np.array(shoulder)
        if fingers:
            for n,q in fingers.items(): j=r.ix[n]; X=L[j].copy(); X[:3,:3]=q2R(q); L[j]=X
        L[s.g]=W[s.g]
        for sd in 'LR':
            p=E[sd]-S[sd] if pole is None or sd=='R' else np.array(pole,float); W2=arm(r,W,sd,S[sd],p); a,e,w=(r.ix[f'{sd}_{x}'] for x in('arm','elbow','wrist')); W[a],W[e]=W2[a],W2[e]; L[a]=W[a]; L[e]=np.linalg.inv(W[a])@W[e]; L[w]=np.linalg.inv(W[e])@W[w]
        return L
    def slide(s,L,node,z):
        """action open by z metres along the bore (gun space z = back)"""
        i=s.r.ix[node]; r0=s.C.c['idle'][0][i]; X=r0.copy(); X[2,3]+=z; L[i]=X; return L
    def mix(s,A,B,t):
        """blend two poses in world space of gun/hands so that nothing swims, then re-solve"""
        if t<=0: return dict(A)
        if t>=1: return dict(B)
        return {i:mixM(A[i],B[i],t) for i in A}
    def warp(s,src,keys,n):
        """retime: keys [(out frame, source frame)], jumps between keys are cross-faded over the interval when |Δsource| says so"""
        o=[]; Ls=s.C.c[src]
        for t in range(n):
            f=float(curve([(a,b) for a,b in keys],t)[0]) if False else float(np.interp(t,[k[0] for k in keys],[k[1] for k in keys])); i=min(int(f),len(Ls)-1); j=min(i+1,len(Ls)-1); o.append(s.mix(Ls[i],Ls[j],f-i))
        return o
def about(p,R,t=(0,0,0)): return T4(R,np.array(p,float)+np.array(t,float)-R@np.array(p,float))
def pistol(r,C,E,meta):
    P=json.load(open(GF)); idle=C.c['idle'][0]; hold=(np.array(P['pistol']['L']['wrist']),{k:np.array(v) for k,v in P['pistol']['L']['fingers'].items()}); grab=(np.array(P['pistol_grab']['L']['wrist']),{k:np.array(v) for k,v in P['pistol_grab']['L']['fingers'].items()}); Z=.0435
    off=lambda M,t,R=None: T4((np.eye(3) if R is None else R)@M[:3,:3],M[:3,3]+np.array(t)); bindq={n:m2q((np.linalg.inv(r.B[r.g.names[r.g.parent[r.ix[n]]]])@r.B[n])[:3,:3]) for n in grab[1]}; loose={k:slerp(grab[1][k],bindq[k],.75) for k in grab[1]}
    # slide state: a chambered pistol reloads closed, an empty one stays locked back until released
    for L in C.c['reload_tac']: E.slide(L,'slide',0); 
    for L in C.c['hide']: E.slide(L,'slide',0)
    # empty reload: same magazine change, then the support thumb sweeps the slide stop and the slide slams home in plain view of the chest camera
    tac=C.c['reload_tac']; full=[dict(L) for L in C.c['reload_full'][:80]]; N=128; REL=108; W=r.fk(idle); th=r.ix['L_thumb1']; pr=W[r.ix[r.g.names[r.g.parent[th]]]][:3,:3]
    def thumb(L,up,push):
        """raise the support thumb (deg) onto the slide stop / press it down; rest of the hand stays in the grip"""
        o=dict(L); w=r.fk(L); p=w[r.g.parent[th]][:3,:3]; R=rot((1,0,0),up)@rot((0,1,0),push); M=np.array(L[th],float).copy(); M[:3,:3]=p.T@R@p@M[:3,:3]; o[th]=M; return o
    for f in range(76,N): L=dict(tac[min(f,len(tac)-1)]); full[f:f+1]=[E.mix(full[f],L,float(ss(76,80,f))) if f<80 else L]
    for f in range(80,N):
        u=float(ss(82,96,f)*(1-ss(REL+3,N-3,f))); a=f-REL; slam=float(np.exp(-((a-3)/2.4)**2)) if a>0 else 0.; press=float(np.exp(-((a+1)/3.)**2))
        L=E.put(full[f],about((0,-.02,.09),rot((0,1,0),-5*u)@rot((1,0,0),11*u-3.2*slam+1.2*press)@rot((0,0,1),17*u+2*slam),(-.022*u,.030*u,.010*u-.007*slam))); up=float(ss(REL-13,REL-4,f)*(1-ss(REL,REL+7,f))); full[f]=thumb(L,15*up-7*press,-4*up)
    for f,L in enumerate(full): z=Z*(1-float(np.clip((f-REL)/2.2,0,1))**1.5) if f>REL else Z; E.slide(L,'slide',z)
    C.c['reload_full']=full; m=meta['clips']['reload_full']; m['duration']=round((N-1)/60,4); m['events']['bolt']=round(REL/60,4)
    # press-check: support hand cups light and slide ahead of the ejection port, slide back 11 mm, a look, slide home
    F=(np.array(P['pistol_front']['L']['wrist']),{k:np.array(v) for k,v in P['pistol_front']['L']['fingers'].items()}); n=86; Ls=[]
    pose=lambda f:curve([(0,[0,0,0,0,0,0]),(20,[-.030,.040,.022,20,-6,34]),(38,[-.034,.048,.020,24,-8,42]),(56,[-.034,.046,.020,23,-8,41]),(84,[0,0,0,0,0,0])],f); sl=lambda f:float(curve([(27,0),(34,.0115),(54,.0108),(58,0)],f)[0]); G=lambda z:off(F[0],(0,0,z)); lo2={k:slerp(F[1][k],bindq[k],.7) for k in F[1]}
    A=track([(0,*hold,True),(9,off(hold[0],(-.040,-.012,-.020)),lo2),(17,off(F[0],(-.022,-.030,.004)),lo2),(25,G(0),F[1],True)],n); B=track([(60,G(0),F[1],True),(68,off(F[0],(-.026,-.030,.010)),lo2),(74,off(hold[0],(-.040,-.012,-.016)),lo2),(82,*hold,True)],n)
    for f in range(n):
        x=pose(f)+np.array([0,0,.004*np.exp(-((f-35)/3)**2)-.005*np.exp(-((f-58)/2.5)**2),1.2*np.exp(-((f-58)/3)**2),0,0]); M=about((0,-.02,.09),rot((0,1,0),x[4])@rot((1,0,0),x[3])@rot((0,0,1),x[5]),x[:3]); h,q=A[f] if f<=25 else (G(sl(f)),F[1]) if f<=60 else B[f] if f<=82 else hold; L=E.put(idle,M,h,q); Ls.append(E.slide(L,'slide',sl(f)))
    C.c['check']=Ls; meta['clips']['check']=dict(duration=round((n-1)/60,4),events={'checkOpen':.5,'checkClose':.95})
    # first draw: up from the holster, straight into a look at the chamber
    h=[E.slide(dict(x),'slide',0) for x in C.c['hide'][::-1]]; m=len(h)-1; C.c['draw']=h[:m-6]+[E.mix(h[min(m-6+f,m)],Ls[f],float(ss(0,6,f))) for f in range(len(Ls))]; meta['clips']['draw']=dict(duration=round((len(C.c['draw'])-1)/60,4),events={'checkOpen':round((m-6)/60+.5,4),'checkClose':round((m-6)/60+.95,4)}); C.c.pop('rack',None); meta['clips'].pop('rack',None)
def longcheck(r,C,E,meta,wid):
    """partial pull of the action with the hand that really works it, taken from the artist's own racking motion"""
    act,src,ret,gb,op,n,M_={'smg':('bolt','reload_full',(143,127),103.5,106.6,84,(-.004,.012,.0,2,5,9)),'rifle':('bolt','reload_full',(179,160),None,None,96,(0,0,0,0,0,0)),'shotgun':('pump','pump',(0,2),3,12,76,(-.02,.024,.02,6,11,24))}[wid]
    Ls=C.c[src]; z=np.array([np.linalg.norm(L[r.ix[act]][:3,3]-C.c['idle'][0][r.ix[act]][:3,3]) for L in Ls]); i0=len(Ls)//2 if wid!='shotgun' else 0
    if gb is None: gb=i0+int(np.argmax(z[i0:]>.002))-1.; op=i0+np.interp(.030,z[i0:][:int(np.argmax(z[i0:]))+1],np.arange(int(np.argmax(z[i0:]))+1))
    print('  check',wid,'grab f%.1f open f%.1f'%(gb,op),'travel mm',np.round(np.interp(op,np.arange(len(z)),z)*1e3,1))
    if wid=='shotgun': seq=E.warp(src,[(0,0),(14,2),(24,gb),(33,op),(52,op),(59,gb),(66,1),(n-1,0)],n)
    else:
        a,b=ret; app=E.warp(src,[(0,a),(24,b)],25); pul=E.warp(src,[(0,gb),(9,op),(26,op),(33,gb)],34); bk=E.warp(src,[(0,b),(n-1-24-33,a)],n-24-33); seq=[]
        for f in range(n):
            if f<=24: L=app[f]; w=float(ss(14,24,f)); L=E.mix(L,pul[0],w)
            elif f<=57: L=pul[f-24]
            else: w=float(ss(57,67,f)); L=E.mix(pul[-1],bk[min(f-57,len(bk)-1)],w)
            seq.append(L)
    out=[]
    for f,L in enumerate(seq): u=float(ss(2,22,f)*(1-ss(n-26,n-3,f))); m=np.array(M_)*u; out.append(E.put(L,about((0,-.03,.05),rot((0,1,0),m[4])@rot((1,0,0),m[3])@rot((0,0,1),m[5]),m[:3])) if u>0 else dict(L))
    for k in (0,-1): out[k]=dict(C.c['idle'][0])
    C.c['check']=out; meta['clips']['check']=dict(duration=round((n-1)/60,4),events={'checkOpen':.5,'checkClose':.93})
def build(wid):
    r=Rig(wid,f'work/weapons/raw/{wid}.glb'); meta=json.load(open(f'work/weapons/raw/{wid}.json')); C=Clips(r); [C.load(k,v['duration']) for k,v in meta['clips'].items()]; D=json.load(open(GF)) if os.path.exists(GF) else {}
    C.c['idle']=[C.c['idle'][0]]*2
    if wid in D: regrip(r,C,D[wid])
    E=Ed(r,C)
    if wid=='pistol': pistol(r,C,E,meta)
    else: longcheck(r,C,E,meta,wid)
    # quick raise without racking: the holstering motion backwards
    h=C.c['hide']; C.c['raise']=[dict(x) for x in h[::-1]]; meta['clips']['raise']=dict(duration=meta['clips']['hide']['duration'],events={})
    C.c.pop('ambient',None); meta['clips'].pop('ambient',None)
    if wid!='shotgun': # empty magazine as a loose rigid body: centre, long axis, radius, half length in magazine space
        W=r.fk(C.c['idle'][0]); p=np.asarray(r.part(['mag'],W)[0]); Mi=np.linalg.inv(W[r.ix['mag']]); p=p@Mi[:3,:3].T+Mi[:3,3]; c=(p.min(0)+p.max(0))/2; u,sv,vt=np.linalg.svd(p-p.mean(0),full_matrices=False); q=(p-c)@vt.T; h=np.percentile(np.abs(q),97,axis=0); rad=float(max(.009,h[2])); meta['mag']=dict(c=[round(float(x),4) for x in c],z=[round(float(x),4) for x in vt[0]],r=round(rad,4),half=round(float(h[0]-rad),4)); print('  mag',meta['mag'],np.round(h,3))
        dr={'pistol':('reload_tac reload_full',30),'smg':('reload_full',45),'rifle':('reload_full',58)}[wid]
        for k in dr[0].split(): meta['clips'][k]['events']['magDrop']=round(dr[1]/60,4)
    rest={i:C.c['idle'][0][i] for i in C.anim}; o=Out(r.g); o.write(f'work/weapons/{wid}.glb',C.c,sleeves(r),rest); json.dump(meta,open(f'public/assets/weapons/{wid}.json','w'),indent=1); print(wid,{k:v['duration'] for k,v in meta['clips'].items()})
if __name__=='__main__':
    for i in sys.argv[1:] or ['pistol','shotgun','smg','rifle']: build(i)
