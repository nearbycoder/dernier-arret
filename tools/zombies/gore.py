"""gore.py [--nopack] — stump caps, gibs, severed parts → public/assets/zombies/gore/*.glb + gore.json
One shared 1K flesh atlas (4 quadrants: 0 torn muscle, 1 bone, 2 skin rim, 3 brain/viscera), so all parts cost one texture set."""
import sys; sys.path.insert(0,__file__.rsplit('/',1)[0])
from bodies import *
OUTD=W_+'/build/gore'; os.makedirs(OUTD,exist_ok=True)
def flesh_atlas(sz=1024):
    h=sz//2; yy,xx=np.mgrid[0:h,0:h].astype(f32)/h; p=np.stack([xx*.12,yy*.12,0*xx],-1); G_=lambda f,o=4,g=.55,s=0,sc=(1,1,1):fast.fbm((p*C(*sc)).astype(f32),f,o,g,s); one=lambda c:np.broadcast_to(C(*c),(h,h,3)); Cq=[];Hq=[];Rq=[]
    # 0 torn muscle: fibre bundles, fascia, clots
    wp=p+.004*np.stack([G_(40,2,.5,1),G_(40,2,.5,2),0*xx],-1); fib=fast.fbm((wp*C(1,.10,1)).astype(f32),330,4,.6,3); bun=fast.worley((wp*C(1,.22,1)).astype(f32),95,4); fas=np.exp(-((bun[...,1]-bun[...,0])/.09)**2); lum=G_(55,4,.6,5); c=mix(one((.30,.042,.034)),one((.13,.016,.016)),ss(-.3,.4,lum)); c=mix(c,one((.46,.135,.10)),ss(.05,.5,fib)*.7); c=mix(c,one((.60,.40,.30)),fas*.45*ss(-.1,.3,G_(24,3,.5,6))); w=fast.worley(p,260,7); fat=ss(.18,.42,G_(26,4,.55,8)); c=mix(c,one((.62,.42,.22))*(1-.4*w[...,:1]),fat*.75); cl=ss(.15,.45,G_(34,4,.6,9)); c=mix(c,one((.06,.012,.012)),cl*.85); Cq.append(c); Hq.append(fib*.0010+fas*-.0010+lum*.0022+fat*(1-w[...,0])*.0014+cl*.001); Rq.append(.30+.12*lum-.08*cl)
    # 1 bone
    b=G_(30,5,.6,20); pit=fast.worley(p,420,21)[...,0]; c=mix(one((.66,.56,.41)),one((.42,.27,.17)),ss(-.15,.45,b)); c=mix(c,one((.20,.028,.022)),ss(.05,.4,G_(22,4,.6,22))*.8); c=c*(1-.4*ss(.35,.1,pit)*ss(-.1,.3,b))[...,None]; Cq.append(c); Hq.append(b*.0006+np.minimum(pit,.35)*.0009+G_(200,3,.5,23,(1,.15,1))*.0004); Rq.append(.46+.2*b)
    # 2 skin edge
    s=G_(28,4,.55,30); c=mix(one((.56,.45,.38)),one((.33,.20,.21)),ss(-.2,.35,s)); c=mix(c,one((.17,.022,.018)),ss(-.05,.3,G_(30,4,.6,31)+(yy-.5)*.7)*.92); po=fast.worley(p,800,32); Cq.append(c); Hq.append(s*.0008-np.exp(-(po[...,0]/.3)**2)*.0001); Rq.append(.45+.1*s)
    # 3 brain / viscera: folded gyri
    z=fast.fbm((p+.010*np.stack([G_(36,2,.5,40),G_(36,2,.5,41),0*xx],-1)).astype(f32),62,2,.4,42); g=np.exp(-(z/.075)**2); v=np.exp(-(G_(80,3,.5,43)/.05)**2); c=mix(one((.55,.33,.29)),one((.24,.05,.05)),g*.9); c=mix(c,one((.36,.05,.05)),v*.45); c=mix(c,one((.13,.015,.015)),ss(.02,.35,G_(26,4,.6,44))*.8); Cq.append(c); Hq.append(-g*.0024+G_(150,3,.5,45)*.0003); Rq.append(.24+.1*z)
    q=lambda a:np.concatenate([np.concatenate([a[0],a[1]],1),np.concatenate([a[2],a[3]],1)]); I=q(Cq); H=q(Hq); px=.12/h; nx=-(np.roll(H,-1,1)-np.roll(H,1,1))/2/px; ny=(np.roll(H,-1,0)-np.roll(H,1,0))/2/px; k=1/np.maximum(np.hypot(nx,ny)/1.8,1); N=nrm(np.stack([nx*k,ny*k,np.ones_like(nx)],-1)); ao=np.clip(1+H*110,.35,1); return np.clip(I,.004,1).astype(f32),(N*.5+.5).astype(f32),np.stack([ao,np.clip(q(Rq),.16,1),0*ao],-1).astype(f32)
AT=None
def quad(uv,k): return (np.clip(uv,0.015,.985)*.5+[(k%2)*.5,(k//2)*.5]).astype(f32)
def tri_uv(V,F,k,scale=.12,seed=0):
    """box projection into quadrant k, mirrored repeat; per-face corners (unwelded)"""
    n=np.abs(np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]])).argmax(1); P=V[F]; ax=np.array([[2,1],[0,2],[0,1]])[n]; uv=np.take_along_axis(P,ax[:,None,:].repeat(3,1),2)/scale+.37*seed+.5; c=np.floor(uv.mean(1,keepdims=True)); u=uv-c; u=1-np.abs(1-np.mod(uv,2)); return quad(u.reshape(-1,2),k)
class Part:
    def __init__(s): s.V=[];s.F=[];s.N=[];s.T=[];s.b=0
    def add(s,V,F,k,scale=.12,seed=0,flip=False):
        F=F[:,::-1] if flip else F; N=vnormals(V.astype(f32),F); T=tri_uv(V,F,k,scale,seed); s.V.append(V[F].reshape(-1,3)); s.N.append(N[F].reshape(-1,3)); s.T.append(T); s.F.append(np.arange(len(F)*3).reshape(-1,3)+s.b); s.b+=len(F)*3; return s
    def get(s): return np.concatenate(s.V).astype(f32),np.concatenate(s.F).astype(np.int32),np.concatenate(s.N).astype(f32),np.concatenate(s.T)
def save(name,P,extra=None):
    g=Glb(skeleton=False); m=g.material('gore_flesh',color=AT[0],normal=AT[1],orm=AT[2],extras={'kind':'skin','surface':'flesh','wetness':.85}); V,F,N,T=P.get(); k=np.concatenate([np.round(V*1e5),np.round(N*200),np.round(T*8192)],1).astype(np.int64); _,i,inv=np.unique(k,axis=0,return_index=True,return_inverse=True); V,N,T=V[i],N[i],T[i]; F=inv.reshape(-1)[F]; c=np.zeros((len(V),4),f32); c[:,1]=.8; c[:,3]=1; g.mesh(name,[g.prim(V,F,N,T,m,None,c)],skinned=False)
    if extra: extra(g)
    g.save(f'{OUTD}/{name}.glb'); return len(F)
def frame(d): d=nrm(np.array(d,float)); a=nrm(np.cross(d,[.31,.2,.9])); return a,np.cross(d,a),d
def grid(nr,ns):
    F=[]
    for i in range(nr-1):
        for j in range(ns): a=i*ns+j; b=i*ns+(j+1)%ns; F+=[[a,b,a+ns],[b,b+ns,a+ns]]
    return np.array(F,np.int32)
def bone(P,o,d,r,ln,seed,hollow=True):
    """broken shaft from o along d with jagged end"""
    a,b,d=frame(d); ns=12; th=np.arange(ns)/ns*2*np.pi; R_=np.random.default_rng(seed); jag=R_.uniform(-.35,.35,ns)*r*2.2; rows=[(1.12,-.02),(1.,ln*.5),(.97,ln),(.60,ln*.96),(.5,ln*.35)]; V=[]
    for k,(q,t) in enumerate(rows): V.append(np.asarray(o)+np.outer(np.cos(th)*r*q,a)+np.outer(np.sin(th)*r*q,b)+np.outer(t+(jag if k in(2,3) else 0*jag),d))
    P.add(np.concatenate(V),grid(len(rows),ns),1,.07,seed)
    c=np.asarray(o)+d*ln*.35; V=np.concatenate([np.array(V[-1]),c[None]]); P.add(V,np.array([[j,(j+1)%ns,ns] for j in range(ns)]),0,.06,seed)
def stump(o,d,ru,rv,bones,seed,back=.035,fwd=.018,ax=None):
    """torn stump: skin collar → ragged rim → bulging muscle; o centre, d outward, ru/rv radii"""
    a,b,d=frame(d) if ax is None else ax; P=Part(); ns=40; th=np.arange(ns)/ns*2*np.pi; u=np.stack([np.cos(th),np.sin(th),0*th],1).astype(f32); n1=fast.fbm(u*1.0+seed,2.3,4,.65,seed); n2=fast.fbm(u+seed,6,3,.6,seed+1); rim=fwd*(.1+1.7*n1+.9*n2)
    ring=lambda q,t:o+np.outer(np.cos(th)*ru*q,a)+np.outer(np.sin(th)*rv*q,b)+np.outer(t,d)
    col=[ring(1.05,np.full(ns,-back)),ring(1.09,rim*.5-back*.4),ring(1.10+.05*n2,rim),ring(1.0+.05*n2,rim+.001)]; P.add(np.concatenate(col),grid(4,ns),2,.12,seed)
    ins=[col[3]]; 
    for i,q in enumerate((.90,.76,.60,.44,.28,.12)): w=(u*q*3+seed).astype(f32); z=fast.fbm(w,1.6,4,.6,seed+2); ins.append(ring(q*(1+.06*n2),fwd*(-.55+1.6*(1-q)**.7*.8+1.9*z)))
    V=np.concatenate(ins+[(o+d*fwd*.8)[None]]); F=np.concatenate([grid(len(ins),ns),np.array([[(len(ins)-1)*ns+j,(len(ins)-1)*ns+(j+1)%ns,len(V)-1] for j in range(ns)])]); P.add(V,F,0,.12,seed)
    r=np.random.default_rng(seed+9)
    for k in range(7): # hanging shreds of skin / tendon
        j=r.integers(ns); p0=col[2][j]; dr=nrm(d*.8+np.array([0,-.8,0])+r.normal(0,.35,3)+nrm(p0-o)*.4); ln=r.uniform(.018,.055); w=r.uniform(.003,.008); s_=nrm(np.cross(dr,p0-o)); t=np.linspace(0,1,4)[:,None]; c=p0+dr*ln*t+np.array([0,-1,0])*ln*.35*t**2; hw=w*(1-t*.8); V=np.concatenate([c-s_*hw,c+s_*hw]); F=np.array([[i,i+1,i+4] for i in range(3)]+[[i+1,i+5,i+4] for i in range(3)]); P.add(V,F,0 if k%2 else 2,.10,k); P.add(V,F,0,.10,k,True)
    for k,(du,dv,rb,ln) in enumerate(bones): bone(P,o+a*du+b*dv-d*.01,d+a*r.normal(0,.05),rb,ln,seed+k)
    return P
def ico(n=3): m=trimesh.creation.icosphere(subdivisions=n); return np.asarray(m.vertices),np.asarray(m.faces)
def blob(size,seed,k=0,rough=.55,n=3,ridge=0):
    v,f=ico(n); w=(v*1.1+seed*3.1).astype(f32); d=1+rough*fast.fbm(w,1.1,4,.6,seed)*1.5+.25*rough*fast.fbm(w,4,3,.6,seed+1); 
    if ridge: z=fast.fbm((v*C(*size)/size[0]+.12*np.stack([fast.fbm(w,2,2,.5,seed+q) for q in(5,6,7)],1)).astype(f32),ridge,2,.4,seed+3); d-=.16*np.exp(-(z/.09)**2)
    return v*d[:,None]*np.array(size),f
def crosssec(V,j,o,d):
    k=(np.abs((V-o)@d)<.022)&(np.linalg.norm(V-o,axis=1)<.22); q=V[k]-o; q=q-np.outer(q@d,d); return q
def main():
    global AT
    AT=flesh_atlas(); log('atlas'); Image.fromarray((AT[0]*255).astype(np.uint8)).save(W_+'/cache/gore_atlas.png'); V=conform(morph(macro(gender=1.,age=.6,muscle=.48,weight=.42)))[:13380]; X=weights_mh()[:13380].argmax(1); caps={}; tri={}; mir={}
    spec={'head':(JI['neck'],.000,[(0,-.012,.017,.022)]),'neck':(JI['neck'],0,[(0,-.012,.019,.02)])}
    for s in('l_','r_'): spec.update({s+'arm':(None,.0,[(0,0,.0135,.040)]),s+'forearm':(None,0,[(-.013,0,.0095,.034),(.015,0,.0075,.022)]),s+'hand':(None,0,[(-.010,0,.008,.020),(.012,0,.006,.014)]),s+'upleg':(None,.0,[(.0,0,.018,.045)]),s+'leg':(None,0,[(0,.006,.017,.034),(.024,-.008,.0075,.020)]),s+'foot':(None,0,[(0,0,.013,.022),(.018,0,.007,.012)])})
    for q,(jn,_,bones) in spec.items():
        j=JI[q]; o=SP[j].astype(float); d=nrm(SP[j]-SP[PI[j]]).astype(float) if q not in('head',) else nrm(np.array([0,1,.22]))
        if q.endswith('upleg'): d=nrm(np.array([.12*(1 if q[0]=='l' else -1),-1,0]))
        if q.endswith('_arm'): d=nrm(SP[JI[q[:2]+'forearm']]-o).astype(float)
        if q=='neck': d=nrm(np.array([0,1,.15]))
        sd=q[0]=='r' and q[1]=='_'; base_=o-d*(.022 if q=='head' else .012 if q!='neck' else 0); c=crosssec(V,j,base_,d); c=c[np.linalg.norm(c,axis=1)<(.075 if q in('head','neck') else .12 if 'upleg' in q else .075 if '_arm' in q else .07)]
        a,b,d=frame(d); a=nrm(np.array([1.,0,0])-d*d[0]); b=np.cross(d,a); pu=c@a; pv=c@b; cu,cv=[(np.percentile(x,97)+np.percentile(x,3))/2 for x in(pu,pv)]; ru,rv=[(np.percentile(x,97)-np.percentile(x,3))/2+.002 for x in(pu,pv)]; mn_=max(ru,rv)*.72; ru,rv=max(ru,mn_),max(rv,mn_); oo=base_+a*cu+b*cv; P=stump(oo,d,ru,rv,bones,31+j,ax=(a,b,d)); 
        for v in P.V: v-=o
        if sd: # exact mirror of the left cap
            P=mir[q[2:]]
        elif q[1]=='_': import copy; M_=copy.deepcopy(P); [v.__imul__(np.array([-1.,1,1])) for v in M_.V]; [v.__imul__(np.array([-1.,1,1])) for v in M_.N]; M_.F=[f[:,::-1] for f in M_.F]; mir[q[2:]]=M_
        tri[q]=save('cap_'+q,P); caps[q]={'url':f'gore/cap_{q}.glb','offset':[0,0,0],'scale':1}; print(q,'radii',np.round([ru,rv],3),'tris',tri[q])
    gibs=[]
    for i,(sz,k,rg) in enumerate([((.030,.022,.018),0,0),((.045,.020,.016),0,0),((.022,.020,.026),0,0),((.055,.014,.013),0,0),((.036,.030,.016),0,0),((.034,.028,.024),3,4.2),((.026,.018,.020),3,4.5)]):
        P=Part(); v,f=blob(sz,50+i,k,ridge=rg,n=3); P.add(v,f,k,.10,i)
        if i in(1,3,4): bone(P,np.array([sz[0]*.3,0,0]),(1,.2,.1*i),.0075,.028,i)
        if i in(0,4): v2=v.copy(); v2=v2[np.unique(f)]; k_=v[f].mean(1)[:,1]>sz[1]*.35; P.add(v*1.035,f[k_],2,.10,i)
        save(f'gib_{i}',P); gibs.append({'url':f'gore/gib_{i}.glb','scale':1})
    for i in range(3): # skull chunks: curved plate, bone inside+out, skin outside
        v,f=ico(4); w=(v*1.3+i*2.7).astype(f32); m=v[:,1]+.35*fast.fbm(w,1.5,4,.65,70+i)>(.62,.55,.70)[i]; k_=m[f].all(1); P=Part(); sc=np.array([.078,.095,.092]); h=fast.fbm(w,5,3,.6,80+i)[:,None]; P.add(v*sc*(1+.012*h),f[k_],2,.12,i); vi=v*(sc-.009)*(1+.02*h); P.add(vi,f[k_],1,.10,i,True); e=boundary(f[k_]); A=v*sc*(1+.012*h); q=np.concatenate([A[e[:,0]],A[e[:,1]],vi[e[:,0]],vi[e[:,1]]]); n=len(e); r_=np.arange(n); P.add(q,np.concatenate([np.stack([r_,r_+2*n,r_+n],1),np.stack([r_+n,r_+2*n,r_+3*n],1)]),1,.05,i); 
        for v_ in P.V: v_-=np.array([0,.085,0])
        save(f'skull_{i}',P); gibs.append({'url':f'gore/skull_{i}.glb','scale':1})
    P=Part() # rib + gut chunk
    for i in range(4):
        t=np.linspace(-.9,1.,14); a=t*1.5; c=np.stack([.10*np.sin(a),-.030*i-.02*t+.05,.085*np.cos(a)-.06],1); tn=nrm(np.gradient(c,axis=0)); u=nrm(np.cross(tn,[0,1,0])); w=np.cross(tn,u); th=np.arange(8)/8*2*np.pi; V_=np.concatenate([c[j]+np.outer(np.cos(th)*.0045,u[j])+np.outer(np.sin(th)*.0085,w[j]) for j in range(14)]); P.add(V_,grid(14,8)[:,::-1],1,.08,i)
    v,f=blob((.095,.055,.018),95,0,.4,4); a=v[:,0]*12; V_=np.stack([.088*np.sin(a*.95),v[:,1]*1.1,.075*np.cos(a*.95)-.062+v[:,2]*.8],1); P.add(V_,f,0,.12,3)
    c=np.stack([.035*np.sin(np.linspace(0,11,60)),-.06-.045*np.linspace(0,1,60)+.012*np.cos(np.linspace(0,17,60)),.02*np.cos(np.linspace(0,9,60))],1); tn=nrm(np.gradient(c,axis=0)); u=nrm(np.cross(tn,[.2,1,.1])); w=np.cross(tn,u); th=np.arange(8)/8*2*np.pi; rr=.0105*(1+.18*np.sin(np.arange(60)*1.3)); P.add(np.concatenate([c[j]+rr[j]*(np.outer(np.cos(th),u[j])+np.outer(np.sin(th),w[j])) for j in range(60)]),grid(60,8)[:,::-1],3,.12,5); tri['ribs']=save('ribs',P)
    sev={'ribs':{'url':'gore/ribs.glb'}}; json.dump({'caps':caps,'gibs':gibs,'severed':sev},open(OUTD+'/gore.json','w')); log(tri)
if __name__=='__main__':
    main()
    if '--nopack' not in sys.argv:
        o=R+'/public/assets/zombies/gore'; os.makedirs(o,exist_ok=True)
        for f in sorted(os.listdir(OUTD)):
            if f.endswith('.glb'): p=subprocess.run([sys.executable,'-I',R+'/tools/pack.py',f'{OUTD}/{f}',f'{o}/{f}','--max','1024'],capture_output=True,text=True); p.returncode and print(f,p.stderr[-300:])
        import shutil; shutil.copy(OUTD+'/gore.json',R+'/public/assets/zombies/gore.json'); log('packed',len(os.listdir(o)))
