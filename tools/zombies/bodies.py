"""bodies.py id[,id…] [--q 1|.5] [--nopack] — builds infected bodies → public/assets/zombies/<id>.glb + _lod1.glb. Specs in cast.py"""
import sys; sys.path.insert(0,__file__.rsplit('/',1)[0])
from zbody import *
import time, subprocess
T0=time.time(); log=lambda *a:print(f'[{time.time()-T0:5.1f}]',*a,flush=True)
G=lambda P,f,o=4,g=.5,s=0,r=False:fast.fbm(P,f,o,g,s,r)
def G2(P,f,o,g,s,sc):  return fast.fbm(np.asarray(P*C(*sc),f32),f,o,g,s)
FRESH,DRY,CLOT=C(.215,.020,.016),C(.135,.050,.036),C(.070,.018,.015)
def bloodcol(P,s): return mix(mix(np.broadcast_to(FRESH,P.shape),DRY,ss(-.25,.35,G(P,22,3,.5,s))),CLOT,ss(.12,.5,G(P,60,3,.6,s+1))*.8)
# ───────── sculpt ─────────
def sculpt(S):
    t=macro(**S['macro']); t.update(S.get('targets',{})); V=conform(morph(t),S.get('girth',1.)); L=landmarks(V); g=S.get('gaunt',1.); X=weights_mh(); hw=X[:,JI['head']]+X[:,JI['jaw']]
    F,_=tri_quads(base()['F'],base()['FT']); N=vnormals(V,F); D=np.zeros_like(V)
    for q,e in((1,L['el']),(-1,L['er'])):
        D+=gauss(V,e+C(0,0,.012),(.020,.016,.03))[:,None]*C(0,-.0004,-.0058)*g            # eyes sink with lids
        D-=(gauss(V,e+C(q*.004,-.019,.012),(.017,.0075,.02))*.0042*g)[:,None]*N          # tear trough
        D-=(gauss(V,e+C(q*.036,.014,-.03),(.016,.022,.022))*.0062*g)[:,None]*N           # temple
        D-=(gauss(V,C(q*.047,L['lip'][1]+.013,L['zface']-.052),(.017,.021,.024))*.0115*g)[:,None]*N   # cheek hollow
        D+=(gauss(V,C(q*.055,e[1]-.026,L['zface']-.036),(.016,.006,.02))*.0025*g)[:,None]*N   # zygomatic edge
        D-=(gauss(V,C(q*.03,L['chin'][1]-.035,L['zface']-.065),(.02,.014,.03))*.005*g)[:,None]*N   # under jaw
    D+=(gauss(V,C(0,L['lip'][1]-.045,L['zface']-.115),(.006,.02,.02))*.003*g)[:,None]*N       # larynx
    V=V+D*np.clip(hw+X[:,JI['neck']],0,1)[:,None]
    if S.get('ribs'):
        b=(X[:,JI['spine1']]+X[:,JI['spine2']]+.4*X[:,JI['spine']])>.4; th=np.arctan2(V[:,0],V[:,2]-.02); V=V-(gauss(V,C(0,1.03,.09),(.10,.06,.06))*.030*S['ribs'])[:,None]*N*b[:,None]-(gauss(np.abs(V)*C(1,1,0),C(.10,1.39,0),(.05,.012,9))*.008)[:,None]*N   # hollow belly, supraclavicular
    f=S.get('sculptx'); V=f(V,N,X,L) if f else V
    return V.astype(f32),L
def ribfield(P):
    """rib relief on a bare torso, -1..1"""
    a=np.abs(np.arctan2(P[:,0],P[:,2]-.01)); y=P[:,1]+.060*np.sin(np.clip(a,0,2.0)*1.05)-.035*ss(1.7,3.1,a)+.006*fast.fbm(P,9,2,.5,77); arch=1.095+.115*np.exp(-(a/.42)**2); w=ss(arch,arch+.035,P[:,1])*(1-ss(1.27,1.345,P[:,1]))*(1-.92*np.exp(-(a/.20)**2))*(1-.55*np.exp(-((a-1.05)/.35)**2)*ss(1.2,1.3,P[:,1]))*(1-.8*ss(2.5,3.0,a))*(.75+.6*fast.fbm(P,7,2,.5,78)); s_=np.sin(y*2*np.pi/.0385); return (np.maximum(s_,-.55)+.1)*w
# ───────── skin bake ─────────
def paint_skin(tx,S,L,W):
    hm=tx['va'][5][:,0]; P,N,uv=tx['P'],tx['N'],tx['uv']; s=S['seed']; hd,hn,ft,ao,fore=[tx['va'][k][:,0] for k in range(5)]; n=len(P)
    src=np.asarray(zimg(S['skin']).convert('RGB').resize((2048,2048)),f32)/255; sl=luma(src); hpI=np.clip(sl-cv2.GaussianBlur(sl,(0,0),14),-.25,.25); a=sample(src,uv).clip(0,1); hp=sample(hpI[...,None],uv).reshape(-1); med=np.median(src[600:1200:7,500:1000:7].reshape(-1,3),0); tone=C(*S['tone']); a=a*(tone/med); gr=(luma(a)/luma(tone))[:,None]*tone; a=mix(gr,a,np.full(n,S.get('sat',.5)))+0.; a=a.clip(.01,1)
    wp=P+.011*np.stack([G(P,30,4,.6,s+k) for k in(1,2,3)],1); n8=G(P,7,4,.55,s+4); n3=G(P,24,4,.55,s+5); n1=G(P,90,3,.6,s+6); m=S.get('mottle',1.); h=np.zeros(n,f32); r=np.full(n,.50,f32)
    # pallor / lividity / bruise layers
    a=a*(1+.07*n3+.05*n1)[:,None]; a=a*mix(np.ones((n,3),f32),C(.66,.47,.54),ss(.02,.42,n8+.35*n3)*.72*m); a=a*mix(np.ones((n,3),f32),C(.93,.85,.62),ss(.0,.4,G(P,11,4,.5,s+7))*.6*m); a=a*mix(np.ones((n,3),f32),C(.45,.27,.36),ss(.22,.5,G(P,17,5,.6,s+8)+.2*n1)*.7*m)
    lv=S.get('livid',.6); a=a*mix(np.ones((n,3),f32),C(.60,.40,.46),np.clip(hn*.8+fore*.45+ft*.9+ss(.55,.1,P[:,1])*.5,0,1)*lv*(.75+.5*n3))
    # marbled veins: zero crossings of warped noise
    vreg=np.clip(.35+.9*ss(-.1,.35,G(P,6,2,.5,s+9))+hd*.15,0,1.2)*S.get('vein',.8)
    for f,w,k in((11,.017,.76),(29,.034,.50)):
        z=G(wp,f,2,.45,s+int(f)); e=np.exp(-(z/w)**2)*ss(-.05,.3,G(P,f*1.3,3,.5,s+20)); a=a*mix(np.ones((n,3),f32),C(.52,.42,.58),np.clip(e*k*vreg,0,1)*.80); h+=e*.00022*k*vreg
    # face
    sock=0; halo=0
    for e in(L['el'],L['er']): d=np.linalg.norm((P-(e+C(0,-.003,.008)))/C(1.15,1.,1.),axis=1); sock=sock+np.exp(-(d/.0205)**4); halo=halo+np.exp(-(d/.034)**2)
    a=a*mix(np.ones((n,3),f32),C(.60,.41,.45),np.clip(halo*(.85+.4*n3),0,1)*.75); a=a*mix(np.ones((n,3),f32),C(.40,.20,.22),np.clip(sock*(.9+.5*n3),0,1)*.86)
    hol=0
    for q_ in(1,-1): hol=hol+gauss(P,C(q_*.047,L['lip'][1]+.014,L['zface']-.050),(.018,.024,.03))*.9+gauss(P,C(q_*.066,L['el'][1]+.012,L['zface']-.07),(.016,.024,.026))*.7
    a=a*mix(np.ones((n,3),f32),C(.56,.44,.47),np.clip(hol*(.8+1.2*n3),0,1)*.75); nec=ss(.16,.42,G(P,13,5,.62,s+81)+.10*n1)*hd*S.get('necro',.9); a=a*mix(np.ones((n,3),f32),C(.40,.30,.31),nec*.8); h-=nec*.0003*(1+2*n1); r+=nec*.12
    lp=L['lip']; dl=np.sqrt(((P[:,0])/.030)**2+((P[:,1]-lp[1])/.0125)**2+(np.maximum(0,lp[2]-.022-P[:,2])/.01)**2); lips=1-ss(.65,1.15,dl+.25*n1); crack=ss(.10,.0,(lambda w:w[:,1]-w[:,0])(fast.worley(P*C(1,.35,1),230,s))); a=mix(a,mix(np.broadcast_to(C(.27,.13,.125),(n,3)),C(.40,.24,.20),ss(-.2,.4,n1)),lips*.85); a=a*(1-.55*lips*crack)[:,None]; h-=lips*crack*.0005
    a=a*mix(np.ones((n,3),f32),C(.55,.36,.42),gauss(P,L['nose'],(.012,.010,.014))*.8*(.8+n3))
    r-=hd*.05*(1+n3);
    # bare scalp / stubble keep the source tone; nails + fingertips go black
    tip=np.zeros(n,f32)
    for q in('l_','r_'):
        for j in('index2','mid2','thumb2'): b,e=SP[JI[q+j]],SE[JI[q+j]]; u=((P-b)@(e-b))/((e-b)@(e-b)); tip=np.maximum(tip,ss(.45,1.05,u)*(np.linalg.norm(P-(b+np.clip(u,0,1)[:,None]*(e-b)),axis=1)<.034))
    tip*=hn; a=a*mix(np.ones((n,3),f32),C(.26,.18,.19),tip*S.get('blacktips',.85)); a=a*mix(np.ones((n,3),f32),C(.3,.2,.2),ft*ss(.10,.19,P[:,2])*.8)
    # scalp under the hair: dark roots + dried blood
    rt=ss(-.25,.25,G2(P,1,3,.6,s+70,(260,90,260))+.4*n3); hmm=ss(.22,.98,hm+.30*n3+.35*(rt-.5)); a=mix(a,a*mix(np.ones((n,3),f32),C(*S.get('haircol',(.12,.09,.07)))*S.get('scalp',.85),.80+.2*rt),hmm*.95); r+=hmm*.1
    # micro relief
    lod=2048/tx['size']; w1=fast.worley(P,760/lod**.5,s+30); pore=np.exp(-(w1[:,0]/.30)**2)*(.4+.6*w1[:,2]); h-=pore*.00007*(1+.8*hd); w2=fast.worley(P*C(1,1.,1),300,s+31); fis=np.exp(-((w2[:,1]-w2[:,0])/.07)**2); h-=fis*.00006*(1+n3); h+=hp*.0010*S.get('relief',1.); a=a*(1-.10*pore-.05*fis)[:,None]; h+=n1*.00012+n3*.0004*m
    peel=ss(.30,.42,G(P,34,4,.6,s+32)+.15*n1)*ss(-.05,.3,G(P,5,2,.5,s+33))*S.get('peel',.7); a=mix(a,a*C(.78,.47,.40)*.9,peel); h-=peel*.0004; edge=np.exp(-((G(P,34,4,.6,s+32)+.15*n1-.33)/.035)**2)*S.get('peel',.7)*ss(-.05,.3,G(P,5,2,.5,s+33)); h+=edge*.00025; a=a*(1+.15*edge)[:,None]
    if S.get('ribs'): rb=ribfield(P); h+=rb*.0036*S['ribs']*(1-hd-fore-hn).clip(0,1); a=a*(1+.07*rb*S['ribs']*(1-hd).clip(0,1))[:,None]
    # grime
    gd=np.clip(ss(.0,.5,G(P,9,5,.6,s+40)+.3*n1)*.55+(1-ao)*.75+hn*.75+ft*.5+gauss(P,C(0,1.50,0),(.12,.05,.12))*.55,0,1)*S.get('grime',.75); a=a*mix(np.ones((n,3),f32),C(.40,.31,.24),gd*.8); r+=gd*.22
    wet=np.zeros(n,f32); bl=np.zeros(n,f32)
    # blood: mouth, chin, neck streaks, hands, spatter
    B=S.get('blood',1.); st=G2(P,1,4,.55,s+50,(85,9,85)); fr=ss(-.02,.03,P[:,2]-(L['zface']-.085)); bm=(1-ss(.55,1.25,np.sqrt((P[:,0]/.040)**2+((P[:,1]-lp[1]+.016)/np.where(P[:,1]>lp[1]-.016,.017,.040))**2)+1.5*n3+1.1*n8+.35*n1+.12-.3*(B-1)))*fr; run=ss(.02,.22,st+.25-1.1*np.abs(P[:,0])/.05-(lp[1]-P[:,1])*1.1)*ss(lp[1]+.004,lp[1]-.012,P[:,1])*ss(-.05,.0,N[:,2]+.35)*(P[:,1]>1.15); bl=np.maximum(bm*min(1,B),run*min(1,B)*(P[:,2]>-.02))
    bh=S.get('bloodhands',.7); bl=np.maximum(bl,np.clip(hn*1.1+fore*ss(1.02,.86,P[:,1])*.6,0,1)*ss(.12-.5*bh,.30-.5*bh,n8*.7+n3*.8+.1)*min(1,bh*1.3)); w3=fast.worley(P,95,s+51); bl=np.maximum(bl,(w3[:,0]<.42*w3[:,2]**3)*ss(.0,.2,G(P,8,3,.5,s+52))*B*.9)
    # wounds
    wd=np.zeros(n,f32)
    for w in W:
        p=w.rho(P); k=p<3.1; q=P[k]; pp=p[k]; z=s+w.seed*13; inn=1-ss(.80,.97,pp); m_n=len(q)
        ha=(1-ss(.9,2.3,pp+.3*G(q,30,3,.5,z)))*(1-inn); a[k]=a[k]*mix(np.ones((m_n,3),f32),C(.52,.25,.30),ha*.85); yl=np.exp(-((pp-1.9)/.35)**2); a[k]=a[k]*mix(np.ones((m_n,3),f32),C(.86,.80,.55),yl*.5)
        t1=nrm(np.cross(w.n,[.3,1,.2])); t2=np.cross(w.n,t1); ax=np.stack([t1,t2,w.n]); lq=(q-w.c)@ax.T; fib=G2(lq.astype(f32),1,4,.6,z+1,(420,60,160)); lump=G(q,150,4,.6,z+2); fl=mix(np.broadcast_to(C(.36,.052,.042),(m_n,3)),C(.15,.018,.018),ss(-.35,.4,lump)); fl=mix(fl,C(.52,.17,.13),ss(.12,.5,fib)*.75); w4=fast.worley(q,230,z+3); fat=np.exp(-((pp-.86-.10*lump)/.085)**2)*ss(-.3,.15,G(q,70,2,.5,z+4)); fl=mix(fl,C(.66,.44,.25)*(1-.35*w4[:,0:1]),fat*.8); dp=1-ss(0.,.75,pp); fl=fl*(1-.45*dp*ss(-.2,.4,-lump))[:,None]
        if w.bone: bo=ss(.62,.40,pp+.32*G(q,46,3,.5,z+6))*w.bone; bc=mix(np.broadcast_to(C(.70,.60,.44),(m_n,3)),C(.38,.22,.14),ss(-.1,.45,G(q,120,4,.6,z+7))); fl=mix(fl,bc,bo); fl=fl*(1-.75*np.exp(-((bo-.5)/.22)**2)*(w.bone>0))[:,None]
        a[k]=mix(a[k],fl,inn); h[k]=h[k]*(1-inn)+inn*(.0016*fib+.0022*lump-.0006*w4[:,0]); wet[k]=np.maximum(wet[k],inn*.95); rm=np.exp(-((pp-1.0)/.09)**2); a[k]=mix(a[k],a[k]*C(.75,.42,.36),rm*.8); h[k]+=rm*.0008*lump
        bl[k]=np.maximum(bl[k]*(1-inn*.8),(1-ss(1.0,1.75,pp+.55*G(q,40,4,.55,z+8)))*(1-inn)*.9); wd[k]=np.maximum(wd[k],1-ss(.9,1.5,pp))
        if w.drip: dy=w.c[1]-P[:,1]; la=np.linalg.norm((P-w.c)-np.outer((P-w.c)@w.n,w.n)-np.outer(-dy,[0,1,0]),axis=1); sd=np.sum((N*w.n),1)>-.2; dr=ss(.0,.2,st+.42-la/(w.r*1.1)*.62-np.maximum(0,dy)/w.drip*.6)*(dy>0)*sd*(np.linalg.norm(P-w.c,axis=1)<w.drip*1.6); bl=np.maximum(bl,dr*.95)
    f=S.get('paintx')
    if f: a,h,r,bl,wet=f(P,N,a,h,r,bl,wet,ao,dict(n8=n8,n3=n3,n1=n1,hd=hd,hn=hn,fore=fore,ft=ft,st=st))
    bl=np.clip(bl,0,1); bc=bloodcol(P,s+60); thick=ss(.35,.9,bl); a=mix(a,a*C(.55,.10,.08)*.9+bc*.25,ss(.03,.4,bl)*.8); a=mix(a,bc,thick*.93); dry=ss(-.15,.35,G(P,15,3,.5,s+61)); h+=thick*(.00025+.00025*G(P,130,3,.6,s+62)); wet=np.maximum(wet,thick*(1-.75*dry)); r=mix(r,.66,thick*dry); r=r*(1-wet)+wet*(.27+.16*n1+.10*n3); r=np.maximum(r,.14)
    a=a*(.55+.45*ao)[:,None]
    return a.clip(.004,1),h,r.clip(.1,1),wet,np.maximum(wd,thick*.4),gd
# ───────── clothes ─────────
def load_cloth(S,V,L):
    out=[]; allm=[]
    for gi,g in enumerate(S['cloth']):
        if 'make' in g: m=g['make'](V,L)
        else: m=fit(g['re'],V);
        m['va']=[]; M={k:m[k] for k in('V','F','T','FT','X','va')}
        if 'keep' in g: c=M['V'][M['F']].mean(1); k=g['keep'](c,M['T'][M['FT']].mean(1)); M=tidy(subset(M,k))
        if 'puff' in g: M['V']=M['V']+vnormals(M['V'],M['F'])*(g['puff'](M['V'])[:,None] if callable(g['puff']) else g['puff'])
        if g.get('dec',1)<1: M=decimate(M,g['dec'])
        if 'shape' in g: M['V']=g['shape'](M['V'],vnormals(M['V'],M['F'])).astype(f32)
        w=np.unique(boundary(M['F'])); bd=cKDTree(M['V'][w]).query(M['V'])[0] if len(w) and g.get('hem',0) else np.full(len(M['V']),1.); N=vnormals(M['V'],M['F'])
        bot=np.zeros(len(M['V'])) ; M['va']=[bd.astype(f32)[:,None]]; M['fa']=np.full(len(M['F']),gi); im=g.get('img') or teximg(m,'diffuseTexture'); g['_im']=np.asarray((im or Image.new('RGB',(64,64),(128,128,128))).convert('RGBA'),f32)/255; nm=teximg(m,'normalmapTexture') if g.get('usenrm',1) and 'tex' in m else None; g['_nm']=np.asarray(nm.convert('RGB').resize((1024,1024)),f32)/255*2-1 if nm else None; g['_n']=len(M['F']); out.append((g,M))
    return out
def merge(Ms):
    b=0;t=0;o={k:[] for k in('V','X','F','T','FT','fa')}; va=[]
    for M in Ms:
        for k in('V','X','T'): o[k].append(M[k])
        o['F'].append(M['F']+b); o['FT'].append(M['FT']+t); o['fa'].append(M['fa']); va.append(M['va']); b+=len(M['V']); t+=len(M['T'])
    r={k:np.concatenate(v) for k,v in o.items()}; r['va']=[np.concatenate([v[i] for v in va]) for i in range(len(va[0]))]; return r
def riprho(P,rp,s):
    at,r,ax=np.array(rp['at'],float),rp['r'],np.array(rp.get('ax',(1,1,1)),float); d=np.linalg.norm((P-at)/ax,axis=1)/r; o=d.astype(f32); k=d<3; o[k]+=.45*G(P[k],.8/r,4,.6,s)+.10*G2(P[k],1,2,.6,s+1,(900,120,900)); return o
def paint_cloth(tx,S,L,M,W):
    P,N,uv=tx['P'],tx['N'],tx['uv']; s=S['seed']+500; bd,ao=[tx['va'][k][:,0] for k in range(2)]; n=len(P); gi=M['fa'][tx['f']]; a=np.zeros((n,3),f32); al=np.ones(n,f32); h=np.zeros(n,f32); r=np.full(n,.88,f32); nx=np.zeros((n,2),f32); mud=np.zeros(n,f32); soak=np.full(n,1.,f32); hem=np.zeros(n,f32); fold=np.zeros(n,f32); met=np.zeros(n,f32)
    for i,g in enumerate(S['cloth']):
        k=gi==i
        if not k.any(): continue
        rs=g.get('px',1.)*M['ascale']*2048/g['_im'].shape[1]
        if rs<.8 and 'texres' not in g: g['texres']=1; w_=max(16,int(g['_im'].shape[1]*rs*1.1)); g['_im']=cv2.resize(g['_im'],(w_,max(16,int(g['_im'].shape[0]*rs*1.1))),interpolation=cv2.INTER_AREA)
        c=sample(g['_im'],uv[k]).clip(0,1); al[k]=np.where(g.get('texalpha'),c[:,3],1); c=c[:,:3]; q=P[k]
        lI=luma(g['_im'][...,:3]); hpI=lI-cv2.GaussianBlur(lI,(0,0),lI.shape[0]/170); h[k]+=sample(hpI[...,None],uv[k]).reshape(-1)*g.get('hp',.0012)
        if 'tint' in g: l=luma(c); med=max(.02,float(np.median(l))); c=mix((l/med)[:,None]*C(*g['tint']),c*(luma(C(*g['tint']))/med),np.full(len(c),g.get('sat',.15)))
        else: c=mix(np.repeat(luma(c)[:,None],3,1),c,np.full(len(c),g.get('sat',.75)))*g.get('gain',1.)
        if 'paint' in g: c,ex=g['paint'](q,N[k],uv[k],c); r[k]=ex.get('r',np.full(len(q),g.get('rough',.88))); met[k]=ex.get('m',0); h[k]+=ex.get('h',0)
        else: r[k]=g.get('rough',.88)
        c=np.maximum(c,.28*c.max(1,keepdims=True))   # no neon: in a dark tunnel a near-zero channel reads as glowing
        a[k]=c; mud[k]=g.get('mud',1.); soak[k]=g.get('soak',1.); hem[k]=g.get('hem',0)*((q[:,1]<1.08)|(np.abs(q[:,0])>.40)); fold[k]=g.get('fold',1.)
        if g['_nm'] is not None: nx[k]=sample(g['_nm'][...,:2],uv[k])
    n8=G(P,8,4,.55,s); n3=G(P,28,4,.55,s+1); n1=G(P,110,3,.6,s+2); st=G2(P,1,4,.55,s+3,(70,9,70))
    q=P+.02*np.stack([n8,n3,-n8],1); fd=G2(q,1,3,.5,s+4,(26,11,26)); fd2=G2(q+.3,1,3,.5,s+5,(13,34,13)); ex=np.abs(P[:,0]); jn=np.exp(-((P[:,1]-.50)/.09)**2)+np.exp(-((P[:,1]-.93)/.05)**2)+np.exp(-((P[:,1]-1.12)/.08)**2)*(ex>.2); h+=fold*(.0036*(1-np.abs(fd)*2)+.0040*(1-np.abs(fd2)*2.2)*jn); fsh=fold*np.clip(np.abs(fd)*1.3-.25,-.3,.3)
    a=a*(1+.10*n8+.10*n3+.08*n1-.42*fsh)[:,None]
    # wear, dust, mud
    lt=ss(.45,.85,luma(a)); a=a*mix(np.ones((n,3),f32),C(.62,.54,.42),lt*(.55+.9*n8+.5*n3).clip(0,1)*S.get('mud',.8))
    wear=ss(.15,.5,n3+.4*n1)*.25; a=mix(a,a*.6+.16*C(1,.93,.82),wear*mud); md=np.clip(ss(.66,.10,P[:,1]+.26*n8+.12*n3)*1.15+np.exp(-((P[:,1]-.50)/.08)**2)*(N[:,2]>0)*.55*ss(-.2,.3,n3)+ss(.25,.55,G(P,5,5,.6,s+6))*.65+(1-ao)*.35,0,1)*mud*S.get('mud',.8); a=mix(a,mix(np.broadcast_to(C(.235,.185,.135),(n,3)),C(.13,.10,.075),ss(-.2,.3,n1+n3)),md*.78); r=mix(r,.93,md); h+=md*.0004*n1
    # rips
    rag=np.zeros(n,f32)
    for j,rp in enumerate(S.get('rips',[])):
        z=riprho(P,rp,s+20+j); k=(z<3)&((rp.get('g') is None)|np.isin(gi,rp.get('g',[]))); al[k]=np.minimum(al[k],(z[k]>1).astype(f32)); th=(z>.86)&(z<=1)&k&(np.sin(P[:,1]*2600+3*n1)>.72); al[th]=1; rag=np.maximum(rag,np.where(k,np.exp(-((z-1.08)/.10)**2),0))
    k=hem>0
    if k.any(): e=hem*(.12+1.25*np.clip(n8+.6*n3+.18,0,1)); th=np.sin(P[:,0]*1500+P[:,2]*1500+4*n1)*.5+.5; cut=k&(bd<e*(.72+.5*(th<.6))); al[cut]=0; rag=np.maximum(rag,np.where(k,np.exp(-np.maximum(bd-e,0)/.006),0))
    a=mix(a,a*1.18+.05,rag*.5*(n1>-.1)); h+=rag*.0008*n1
    # blood
    B=S.get('blood',1.); lp=L['lip']; fr=ss(-.1,.3,N[:,2]); d=np.sqrt((P[:,0]/.12)**2+((P[:,1]-1.36)/.17)**2); b=ss(.05,.45,.72-.62*d+.55*n8+.30*n3)*fr*(P[:,1]>.9)*B; b=np.maximum(b,ss(.05,.25,st+.30-np.abs(P[:,0])/.16-(1.35-P[:,1])*1.2)*fr*(P[:,1]<1.42)*B)
    for w in W:
        z=np.linalg.norm(P-w.c,axis=1)/w.r; b=np.maximum(b,1-ss(1.2,3.6,z+1.3*n3+1.*n8)); dy=w.c[1]-P[:,1]; la=np.linalg.norm((P-w.c)*C(1,0,1),axis=1); b=np.maximum(b,ss(.0,.25,st+.45-la/(w.r*1.8)*.6-dy/(w.drip*1.7+.01)*.6)*(dy>0)*(la<w.r*3))
    b=np.maximum(b,ss(.40,.55,G(P,12,4,.55,s+7)+.15*n1)*.8*B); w3=fast.worley(P,70,s+8); b=np.maximum(b,(w3[:,0]<.45*w3[:,2]**3)*ss(.0,.2,n8)*.85); b=np.clip(b*soak,0,1); bc=bloodcol(P,s+9)*(.90*np.clip(.62+2.6*luma(a),.62,1.))[:,None]*C(1.05,.62,.58); a=mix(a,a*C(.34,.055,.045)+bc*.45,ss(.05,.42,b)*.94); a=mix(a,bc,ss(.45,.9,b)*.7); wet=ss(.4,.95,b)*ss(-.1,.4,n8+.3)*.8; r=r*(1-wet)+wet*(.80+.12*n1)
    f=S.get('clothx')
    if f: a,al,r,wet=f(P,N,a,al,r,wet,dict(n8=n8,n3=n3,n1=n1,gi=gi,bd=bd))
    a=a*(.32+.68*np.clip(ao,0,1)**1.3)[:,None]; return a.clip(.003,1),al,h,r.clip(.15,1),met,nx,wet,md
# ───────── head parts / hair ─────────
def head_parts(S,V,L,q):
    sz=int(512*q); s=S['seed']; I=np.zeros((2*sz,2*sz,3),f32); R_=np.full((2*sz,2*sz),.3,f32); Ms=[]
    yy,xx=np.mgrid[0:sz,0:sz].astype(f32)/sz; p=np.stack([xx,yy,0*xx],-1)
    e=np.asarray(zimg(r'eyes/materials/%s.png'%S.get('eye','grey_eye')).convert('RGB').resize((sz,sz),3),f32)/255; g=luma(e)[...,None]; e=g*C(1.0,.93,.80)*.80*.6+e*.4*C(.95,.85,.72); cl=S.get('cloud',.75)
    for cx,cy in((.707,.298),(.292,.702)):
        d=np.hypot(xx-cx,yy-cy)/.118; ir=1-ss(.85,1.12,d); mil=C(.60,.62,.60)*(.82+.25*fast.fbm(p,14,4,.55,s)[...,None]); e=mix(e,mil,(ir*cl*(.80+.4*fast.fbm(p+3,9,3,.5,s)))[...]); e=e*mix(np.ones_like(e),C(.55,.5,.5),np.exp(-((d-1.03)/.10)**2)*.6); an=np.arctan2(yy-cy,xx-cx); z=fast.fbm(np.stack([an*2.2,d*1.3,0*d],-1),2.2,4,.6,s+2); v=np.exp(-(z/.035)**2)*ss(1.05,1.9,d)*(d<3.); e=mix(e,np.broadcast_to(C(.42,.05,.04),e.shape),v*.85); e=mix(e,np.broadcast_to(C(.36,.07,.05),e.shape),(ss(1.25,2.1,d+.6*fast.fbm(p,8,3,.5,s+4))*(d<3.2))*S.get('bloodshot',.65))
    I[:sz,:sz]=e; R_[:sz,:sz]=.16
    t=np.asarray(zimg(r'teeth/teeth_base/teeth.png').convert('RGB').resize((sz,sz),3),f32)/255; red=ss(.08,.3,t[...,0]-t[...,1]); nn=fast.fbm(p,22,4,.6,s+6); n2=fast.fbm(p,60,3,.6,s+7); tooth=t*C(.74,.60,.38)*(.92+.25*nn[...,None]); tooth=mix(tooth,np.broadcast_to(C(.20,.11,.06),t.shape),ss(.05,.45,nn+.3*n2)*.65); tooth=mix(tooth,np.broadcast_to(C(.24,.02,.018),t.shape),ss(.0,.35,fast.fbm(p,12,4,.6,s+8)+.12*n2)*.8); gum=t*C(.50,.36,.36)*(.8+.5*nn[...,None]); gum=mix(gum,np.broadcast_to(C(.12,.02,.025),t.shape),ss(.0,.4,n2)*.6); I[:sz,sz:]=mix(tooth,gum,red); R_[:sz,sz:]=.24
    g=np.asarray(zimg(r'tongue01_diffuse.png').convert('RGB').resize((sz,sz),3),f32)/255; I[sz:,:sz]=mix(g*C(.42,.24,.26),np.broadcast_to(C(.14,.02,.02),g.shape),ss(-.1,.4,fast.fbm(p,9,4,.6,s+9))*.8); I[sz:,sz:]=C(.05,.01,.01)
    for re_,of,dec in((r'eyes/high-poly/high-poly.mhclo',(0,0),.42),(r'teeth/%s.mhclo'%S.get('teeth','teeth_base/teeth_base'),(.5,0),.17),(r'tongue01.mhclo',(0,.5),.35)):
        m=fit(re_,V); M={k:m[k] for k in('V','F','T','FT','X')}; M['va']=[]; tc=M['T'][M['FT']].mean(1); M=tidy(subset(M,~((tc[:,0]>.86)&(tc[:,1]<.14)))) if 'eyes' in re_ else M; M=decimate(M,dec);
        if 'teeth' in re_ or 'tongue' in re_: X=np.zeros_like(M['X']); lo=M['V'][:,1]<L['lip'][1]-.002 if 'teeth' in re_ else np.ones(len(X),bool); jw=M['X'][:,JI['jaw']]>.3; low=jw if 'teeth' in re_ and jw.any() and not jw.all() else lo; X[low,JI['jaw']]=1; X[~low,JI['head']]=1; M['X']=X
        else: M['X']=np.eye(len(J),dtype=f32)[np.full(len(M['V']),JI['head'])]; M['V']=M['V']-C(0,0,S.get('eyeback',.0006))
        M['Tg']=((M['T']*[1,-1]+[0,1]).clip(0,1)*.5+of).astype(f32); M['fa']=np.zeros(len(M['F']),int); Ms.append(M)
    n=fast.fbm(np.dstack([np.tile(xx,(2,2)),np.tile(yy,(2,2)),0*np.tile(yy,(2,2))]).astype(f32),70,3,.6,s); hh=n*.6; nm=nrm(np.stack([-(np.roll(hh,-1,1)-hh)*1.2,(np.roll(hh,-1,0)-hh)*1.2,np.ones_like(hh)],-1)); nm[:sz,:sz]=C(0,0,1); orm=np.stack([np.ones_like(R_),(R_+.08*n).clip(.08,1),0*R_],-1); return Ms,I.clip(.003,1),nm*.5+.5,orm
def hairregion(S,V,L):
    m=fit(S['hair'],V); q_=trimesh.ray.ray_pyembree.RayMeshIntersector(trimesh.Trimesh(m['V'],m['F'],process=False)); ys=S.get('hairline',0.)
    def region(P,Nn): h=q_.intersects_any(P-Nn*.014,Nn); fc=(P[:,2]>L['zface']-.055)&(P[:,1]<L['el'][1]+.045+ys); ear=(P[:,1]<L['el'][1]+.018)&(P[:,2]>-.022); return h&~fc&~ear
    return region
_fitV=[None]
def hairmask(S,V,N,L):
    if not S.get('hair'): return np.zeros(len(V))
    k=V[:,1]>1.5; o=np.zeros(len(V)); o[k]=hairregion(S,_fitV[0],L)(V[k],N[k]); return o
def hair(S,V,L,q):
    """scalp cards (region = where the MakeHuman hair asset covers the head) + brows/lashes. returns (meshes, lod meshes, rgba, normal, orm)"""
    s=S['seed']; sz=int(1024*q); st=sz//4; H=sz*3//4; col=S.get('haircol',(.12,.09,.07)); Ms=[];Lo=[]; hc=S.get('cards',{}); I=np.zeros((sz,sz,4),f32); lum=np.ones((sz,sz),f32); yy,xx=np.mgrid[0:sz,0:sz].astype(f32)/sz; p=np.stack([xx,yy,0*xx],-1)
    if S.get('hair'):
        sh,l=strand_sheet(sz,6,col,s,matted=S.get('matted',.6)); I[:H]=sh; lum[:H]=l; b=base(); bi=b['G']==list(b['names']).index('body'); F,_=tri_quads(b['F'][bi],b['FT'][bi]); N=vnormals(V,F); X=weights_mh(); hf=F[(X[F][:,:,JI['head']].mean(1)>.6)&(V[F][:,:,1].mean(1)>L['lip'][1])]; region=hairregion(S,V,L)
        cf=F[V[F][:,:,1].mean(1)>1.27]; cc_=V[cf].mean(1); cn=nrm(N[cf].mean(1)); cc_=cc_+cn*(.012*(cc_[:,1]<1.52))[:,None]; hc={**hc,'coll':(cc_,cn)}
        K=hair_cards(V,hf,N,region,L,s,loss=S.get('hairloss',.2),**hc); Ms.append(K); lg=hc.get('length',.06)>.1; h2={**hc,'n':int(min(hc.get('n',340)*(.62 if lg else .42),1050/2/3)),'width':hc.get('width',.017)*(1.9 if lg else 1.6),'seg':3}; S['_lo2']=[hair_cards(V,hf,N,region,L,s,loss=S.get('hairloss',.2),**{**hc,'n':70,'width':hc.get('width',.017)*2.9,'seg':3})] if lg else []; Lo.append(hair_cards(V,hf,N,region,L,s,loss=S.get('hairloss',.2),**h2))
    b=np.asarray(zimg(r'eyebrows/eyebrow010/eyebrow010.png').convert('RGBA').resize((sz//2,st),3),f32)/255; la=np.asarray(zimg(r'eyelashes/eyelashes01/eyelashes01.png').convert('RGBA').resize((sz//2,st),3),f32)/255; I[H:]=np.concatenate([b,la],1); I[H:,:,:3]=C(*col)*.8
    for re_,u in((r'eyebrow010.mhclo',0),):
        m=fit(re_,V); K={k:m[k] for k in('V','F','T','FT','X')}; K['va']=[]; K['Tg']=((K['T']*[1,-1]+[0,1]).clip(0.004,.996)*[.5,.25]+[u,.75]).astype(f32); K['Nv']=vnormals(K['V'],K['F']); K['fa']=np.zeros(len(K['F']),int); K['X']=np.eye(len(J),dtype=f32)[np.full(len(K['V']),JI['head'])]; Ms.append(K)
    gb=ss(.05,.35,fast.fbm(p*C(3,1,1),4,3,.6,s)); I[:H,:,:3]=mix(I[:H,:,:3],C(.085,.016,.012)*lum[:H,:,None],gb[:H]*S.get('hairblood',.6)); hh=lum*.5; nm=nrm(np.stack([-(np.roll(hh,-1,1)-np.roll(hh,1,1))*.9,0*hh,np.ones_like(hh)],-1))*.5+.5; orm=np.stack([.55+.45*np.clip(yy*2.2,0,1),(.60-.22*gb).astype(f32),0*hh],-1); return Ms,Lo,I.clip(0,1).astype(f32),nm.astype(f32),orm.astype(f32)
# ───────── assemble ─────────
def hidden(V,N,cl,rips,far=.055,back=.012):
    """body verts covered by cloth (3 tilted rays all hit)"""
    F=np.concatenate([m['F']+k for m,k in zip(cl,np.cumsum([0]+[len(m['V']) for m in cl[:-1]]))]); A=np.concatenate([m['V'] for m in cl]); q=trimesh.ray.ray_pyembree.RayMeshIntersector(trimesh.Trimesh(A,F,process=False)); ok=np.ones(len(V),bool); up=np.array([0,1,0.])
    for t in(0,.55,-.55):
        for ax in(up,np.cross(N,up)):
            d=nrm(N+t*ax); o=V-N*back; h=q.intersects_first(o,d); g=h>=0; c=np.full(len(V),9.); c[g]=np.linalg.norm(A[F[h[g]]].mean(1)-V[g],axis=1); ok&=g&(c<far+.03)
    for r in rips: ok&=np.linalg.norm((V-np.array(r['at']))/np.array(r.get('ax',(1,1,1))),axis=1)>r['r']*1.45
    return ok
def build(S,q=1.,out=None):
    log('build',S['id']); V,L=sculpt(S); _fitV[0]=V; b=base(); bi=b['G']==list(b['names']).index('body'); F,FT=tri_quads(b['F'][bi],b['FT'][bi]); X=weights_mh(); M=dict(V=V,X=X,F=F,T=b['T'],FT=FT,va=[],fa=np.zeros(len(F),int)); N=vnormals(V,F); fd=charts(F,FT,np.zeros(len(F),int)); cnt=np.bincount(fd);
    # interior liners: eye sockets removed, mouth bag pulled inside the hollowed cheeks
    uvc=np.array([b['T'][FT[fd==c]].reshape(-1,2).mean(0) for c in range(len(cnt))]); sockets=np.isin(fd,np.where((uvc[:,0]<.2)&(uvc[:,1]>.5)&(cnt<1500))[0]); bag=np.where((uvc[:,0]>.7)&(uvc[:,1]<.16)&(cnt>60))[0]; bf=np.isin(fd,bag); bv=np.unique(F[bf]); ov=np.unique(F[~bf]); sh_=np.intersect1d(bv,ov); dq=cKDTree(V[sh_]).query(V[bv])[0]; w_=ss(.001,.012,dq)[:,None]; cc=C(0,L['lip'][1]-.004,L['zface']-.045); V[bv]+=((V[bv]-cc)*C(.66,.62,.80)+cc-V[bv])*w_; log('liner verts',len(bv),'sockets',int(sockets.sum())); M=subset(M,~sockets); F=F[~sockets]; FT=FT[~sockets]; N=vnormals(V,F)
    W=[w.snap(V[:13380],N[:13380]) for w in S.get('wounds',[])]
    cl=load_cloth(S,V,L) if S.get('cloth') else []; log('cloth tris',[g['_n'] for g,_ in cl])
    for k_ in range(1,len(cl)):
        g,m=cl[k_]; 
        if g.get('noclip'): continue
        ou=[o for _,o in cl[:k_]]; n0=len(m['F']); nn=vnormals(m['V'],m['F']); hh=hidden(m['V'],nn,ou,S.get('rips',[]),back=.030); A_=trimesh.Trimesh(np.concatenate([o['V'] for o in ou]),np.concatenate([o['F']+b_ for o,b_ in zip(ou,np.cumsum([0]+[len(o['V']) for o in ou[:-1]]))]),process=False); q0=trimesh.ray.ray_pyembree.RayMeshIntersector(A_); o_=m['V']-nn*.030; hi=q0.intersects_first(o_,nn); g1=hi>=0; dd=np.full(len(nn),9.); fa=A_.triangles[hi[g1]]; fn=np.cross(fa[:,1]-fa[:,0],fa[:,2]-fa[:,0]); dd[g1]=((fa[:,0]-o_[g1])*fn).sum(1)/np.where(np.abs((nn[g1]*fn).sum(1))<1e-12,1e-12,(nn[g1]*fn).sum(1)); push=np.where(g1&(dd<.034),np.clip(.034-dd,0,.028),0); m['V']=(m['V']-nn*push[:,None]).astype(f32); kp=~hh[m['F']].all(1); m.update(tidy(subset(m,kp))); g['_n']=len(m['F'])
    if len(cl)>1: log('after layering',[len(m['F']) for _,m in cl])
    drop=S.get('drop')  # function(centroid,dominant joint name array)->bool remove (legless etc.)
    if cl:
        H=hidden(V[:13380],N[:13380],[m for g,m in cl if not g.get('open')],S.get('rips',[])); H=np.r_[H,np.zeros(len(V)-13380,bool)]
        for g,m in cl:   # hems are torn by alpha: keep the skin wherever a tear can open a view inside
            w=np.unique(boundary(m['F'])); hm_=g.get('hem',0)
            if hm_ and len(w): H[:13380]&=~((cKDTree(m['V'][w]).query(V[:13380])[0]<hm_*1.7+.012)&((V[:13380,1]<1.10)|(np.abs(V[:13380,0])>.38)))
        if S.get('keepskin'): H&=V[:,1]<.0   # garments full of holes: hide nothing
        h2=H.copy(); # erode one ring
        bad=~H[F].all(1); h2[np.unique(F[bad])]=False; M=subset(M,~(h2[F].all(1)))
        # inset near-cloth skin to avoid poke-through
        q_=trimesh.ray.ray_pyembree.RayMeshIntersector(trimesh.Trimesh(np.concatenate([m['V'] for _,m in cl]),np.concatenate([m['F']+k for (_,m),k in zip(cl,np.cumsum([0]+[len(m['V']) for _,m in cl[:-1]]))]),process=False)); o_=V[:13380]-N[:13380]*.012; hl,ry,_=q_.intersects_location(o_,N[:13380],multiple_hits=False); hi=np.zeros(13380,bool); hi[ry[np.linalg.norm(hl-o_[ry],axis=1)<.05]]=True; hi&=~np.any([np.linalg.norm(V[:13380]-e_,axis=1)<.04 for e_ in(L['el'],L['er'])],0); M['V']=V.copy(); M['V'][:13380]-=N[:13380]*(hi*S.get('inset',.004))[:,None]
    if drop is not None:
        for K in [M]+[m for _,m in cl]: dom=K['X'][K['F'][:,0]].argmax(1); k=~drop(K['V'][K['F']].mean(1),dom); K.update(subset(K,k))
    for w in W: M=refine(M,w.c,w.r*(1.35 if w.kind!='tear' else 1.5),max(w.r/5.5,.0028))
    D=np.zeros_like(M['V'])
    for w in W:
        if w.kind!='tear': D+=w.disp(M['V'])
    M['V']=M['V']+D
    for w in W:
        if w.kind=='tear': c=M['V'][M['F']].mean(1); M=subset(M,w.rho(c)>.80); M=rim(M,w.c,w.r*1.9,.0045,w.n,avoid=(L['el'],L['er']))
    BUD=S.get('budget',16900); nc=sum(len(m['F']) for _,m in cl); ct=min(nc,int(BUD*S.get('clothshare',.46))) if cl else 0
    if cl and nc>ct:
        for g,m in cl: m.update(decimate(m,max(.12,ct/nc)))
    M=tidy(M); bt=BUD-ct; X=M['X']; fg=X[:,[JI[a+c] for a in('l_','r_') for c in('hand','thumb1','thumb2','index1','index2','mid1','mid2','toe','foot')]].sum(1); hd_=X[:,JI['head']]+X[:,JI['jaw']]; fc=hd_*ss(L['zface']-.13,L['zface']-.07,M['V'][:,2]); pr=np.clip(.35*(1-fg)+.45*fc,0,.9)
    for e_ in(L['el'],L['er']): pr=np.maximum(pr,1.*(np.linalg.norm(M['V']-e_-C(0,0,.01),axis=1)<.024))
    pr=np.maximum(pr,.8*(np.linalg.norm((M['V']-L['lip'])*C(.8,1.3,.7),axis=1)<.026))
    for w in W: pr=np.maximum(pr,.72*(np.linalg.norm(M['V']-w.c,axis=1)<w.r*1.2))
    if len(M['F'])>bt: M=decimate(M,bt/len(M['F']),pr)
    M=tidy(M); X=M['X']; gx=lambda *n:X[:,[JI[k] for k in n]].sum(1); N=vnormals(M['V'],M['F'])
    allc=[(m['V'],m['F']) for _,m in cl]; ao=ambient(M['V'],N,[(M['V'],M['F'])]+allc,36); hd=gx('head','jaw'); hn=gx(*[s+k for s in('l_','r_') for k in('hand','thumb1','thumb2','index1','index2','mid1','mid2')]); M['va']=[a[:,None].astype(f32) for a in(hd,hn,gx('l_foot','r_foot','l_toe','r_toe'),ao,gx('l_forearm','r_forearm'),hairmask(S,M['V'],N,L))]
    dom=X[M['F'][:,0]].argmax(1); nm=[J[d] for d in dom]; rg=np.array([1 if k in('head','jaw') else 2 if ('arm' in k) and k[0]=='l' else 3 if 'arm' in k else 4 if k in('l_upleg','l_leg') else 5 if k in('r_upleg','r_leg') else 6 if k in('neck',) else 0 for k in nm]); cid=charts(M['F'],M['FT'],np.where(np.isin(rg,[1,6]),1,rg)); sc=[]
    for c in range(cid.max()+1): k=cid==c; u=np.bincount(rg[k]).argmax(); mv=M['V'][M['F'][k]].reshape(-1,3); f_=np.mean([J[d] in('l_foot','r_foot','l_toe','r_toe') for d in dom[k]]); h_=X[M['F'][k]][:,:,[JI[a+c_] for a in('l_','r_') for c_ in('hand','mid1','mid2','index2','thumb2')]].sum(2).mean(); inner=u==1 and k.sum()<700; sc.append(.45 if inner else 1.75 if u==1 else 1.35 if h_>.4 else .45 if f_>.5 and cl else 1.)
    size=int(2048*q); M=atlas(M,cid,sc,size); log('body tris',len(M['F']),'atlas scale',round(M['ascale'],2)); tx=texels(M,N,size); a,h,r,wet,dmg,gd=paint_skin(tx,S,L,W); log('skin painted',len(tx['P'])); col=toimg(tx,a,.2,12); nrmI=normalmap(tx,h,M); aoI=toimg(tx,np.clip(tx['va'][3],0,1),1.)[...,0]; orm=np.stack([aoI,toimg(tx,r,.5),0*aoI],-1)
    vc=lambda K,wt,dm,gr,tx_:None
    glb=Glb(extras={}); lod=Glb(); lod2=Glb(); mats={}
    def addmat(nm_,**k):
        for g_ in(glb,lod,lod2): mats[(id(g_),nm_)]=g_.material(nm_,**k)
    addmat('skin',color=col,normal=nrmI,orm=orm,extras={'kind':'skin','wetness':.15,'surface':'flesh'})
    parts=[('body','skin',M,M['Ta']/size,M['FTa'],[a_[:,0] for a_ in M['va']])]
    if cl:
        for g,m in cl: m['va']=m['va'][:1]
        K=merge([m for _,m in cl]); Nk=vnormals(K['V'],K['F']); K['va'].append(np.minimum(1,ambient(K['V'],Nk,[(M['V'],M['F'])]+allc,30)*1.12)[:,None]); cid=charts(K['F'],K['FT'],K['fa']); sc=[S['cloth'][K['fa'][cid==c][0]].get('px',1.) * 2048/ S['cloth'][K['fa'][cid==c][0]]['_im'].shape[1]*S['cloth'][K['fa'][cid==c][0]]['_im'].shape[1]/2048 for c in range(cid.max()+1)]
        K=atlas(K,cid,sc,size,4); tx=texels(K,Nk,size); a,al,h,r,met,nx,wet,md=paint_cloth(tx,S,L,K,W); log('cloth painted',len(K['F']),'scale',round(K['ascale'],2)); a_=toimg(tx,a,.1,8); A_=toimg(tx,al,1.,4); orm=np.stack([toimg(tx,np.clip(tx['va'][1],0,1),1.)[...,0],toimg(tx,r,.9),toimg(tx,met,0.)],-1); addmat('cloth',color=np.dstack([a_,A_]),normal=normalmap(tx,h,K,toimg(tx,nx)),orm=orm,alpha='MASK',cut=.5,double=True,extras={'kind':'cloth','surface':'flesh','wetness':0.}); parts.append(('cloth','cloth',K,K['Ta']/size,K['FTa'],None))
    if not S.get('noparts'):
        Ms,I,nm_,orm=head_parts(S,V,L,q); addmat('eyes_teeth',color=I,normal=nm_,orm=orm,extras={'kind':'default','surface':'flesh','wetness':.6}); K=merge([{**m,'T':m['Tg'],'fa':m['fa']} for m in Ms]); parts.append(('head_parts','eyes_teeth',K,K['T'],K['FT'],None))
    hr=hair(S,V,L,q)
    if hr: Ms,Lo,I,nm_,orm=hr; addmat('hair',color=I,normal=nm_,orm=orm,alpha='MASK',cut=.38,double=True,extras={'kind':'hair','surface':'flesh'}); mg=lambda Z:{**merge([{**m,'T':m['Tg'],'va':[m['Nv']]} for m in Z])}; K=mg(Ms); K['lod']=mg(Lo) if Lo else None; K['lod2']=mg(S['_lo2']) if S.get('_lo2') else None; parts.append(('hair','hair',K,K['T'],K['FT'],None))
    if S.get('stumps'):
        import gore; gore.AT=gore.AT or gore.flesh_atlas(); addmat('gore_flesh',color=gore.AT[0],normal=gore.AT[1],orm=gore.AT[2],extras={'kind':'skin','surface':'flesh','wetness':.85}); Vs=[];Fs=[];Ns=[];Ts=[];Xs=[];k_=0
        for q_,sg in(('l_upleg',1),('r_upleg',-1)):
            y=.655 if sg>0 else .75; a0=SP[JI[q_]]; b0=SP[JI[q_[:2]+'leg']]; t_=(a0[1]-y)/(a0[1]-b0[1]); o_=(a0+(b0-a0)*t_).astype(float); d_=nrm(b0-a0).astype(float); c_=gore.crosssec(V[:13380],None,o_,d_); c_=c_[np.linalg.norm(c_,axis=1)<.12]; a_=nrm(np.array([1.,0,0])-d_*d_[0]); b_=np.cross(d_,a_); pu,pv=c_@a_,c_@b_; mid=lambda x:(np.percentile(x,97)+np.percentile(x,3))/2; ra=lambda x:(np.percentile(x,97)-np.percentile(x,3))/2; Pt=gore.stump(o_+a_*mid(pu)+b_*mid(pv),d_,ra(pu)*.97,ra(pv)*.97,[(0,0,.0175,.085 if sg>0 else .055)],140+sg,back=.05,fwd=.030,ax=(a_,b_,d_)); v,f,nn,t=Pt.get(); Vs.append(v);Fs.append(f+k_);Ns.append(nn);Ts.append(t); x=np.zeros((len(v),len(J)),f32); x[:,JI[q_]]=1; Xs.append(x); k_+=len(v)
        v,f,nn,t,x=[np.concatenate(z) for z in(Vs,Fs,Ns,Ts,Xs)]; c=np.zeros((len(v),4),f32); c[:,1]=.8; c[:,3]=1
        for g_,rt_ in((glb,.6),(lod,.25)):
            D_=decimate(dict(V=v.astype(f32),X=x,F=f.astype(np.int32),T=(t*[1,-1]+[0,1]).astype(f32),FT=f.astype(np.int32),va=[]),rt_); n_=vnormals(D_['V'],D_['F']); v2,t2,f2,nn2,x2=unweld(D_['V'],D_['T'],D_['F'],D_['FT'],n_,D_['X']); c2=np.zeros((len(v2),4),f32); c2[:,1]=.8; c2[:,3]=1; print('stumps',len(f),'->',len(f2))
            g_.mesh('stumps',[g_.prim(v2,f2,nn2,t2*[1,-1]+[0,1],mats[(id(g_),'gore_flesh')],x2,c2)])
    tris={}
    tg={1:{'body':2700,'cloth':2700,'head_parts':420,'hair':0},2:{'body':1150,'cloth':1100,'head_parts':110,'hair':0}}
    if not cl: tg={1:{**tg[1],'body':5200},2:{**tg[2],'body':2100}}
    for g_,rt in((glb,None),(lod,1),(lod2,2)):
        n=0
        for nm_,mt,K,T,Ft,_ in parts:
            if nm_=='hair' and rt:
                K=K['lod' if rt==1 else 'lod2']
                if K is None: continue
                K=K; T=K['T']; Ft=K['FT']
            Q=dict(V=K['V'],X=K['X'],F=K['F'],T=(T*[1,-1]+[0,1]).astype(f32),FT=Ft,va=[])
            if rt and nm_!='hair': pr=None; Q=decimate(Q,min(1.,tg[rt][nm_]/len(Q['F'])))
            n_=vnormals(Q['V'],Q['F']) if nm_!='hair' else K['va'][0]; v,t,f,nn,x=unweld(Q['V'],Q['T'],Q['F'],Q['FT'],n_,Q['X']); c=np.zeros((len(v),4),f32); c[:,0]=.15; c[:,3]=1; g_.mesh(nm_,[g_.prim(v,f,nn,t*[1,-1]+[0,1],mats[(id(g_),mt)],x,c)]); n+=len(f)
        tris['lod%d'%(rt or 0)]=n
    os.makedirs(f'{W_}/build',exist_ok=True); o=out or f'{W_}/build/{S["id"]}'; glb.save(o+'.glb'); lod.save(o+'_lod1.glb'); lod2.save(o+'_lod2.glb'); log('saved',o,tris); return tris
W_=W if isinstance(globals().get('W'),str) else R+'/work/zombies'
if __name__=='__main__':
    import cast
    a=sys.argv[1:]; q=1.; pk='--nopack' not in a
    if '--q' in a: i=a.index('--q'); q=float(a[i+1]); del a[i:i+2]
    for n in a[0].split(','):
        S=cast.CAST[n](); S['id']=n; t=build(S,q); json.dump({'tris':t,'kinds':S['kinds'],'scale':S.get('scale',[.96,1.04]),'girth':S.get('girth',1.),'clips':S.get('clips',{})},open(f'{W_}/build/{n}.json','w'))
        if pk:
            for x in(n,n+'_lod1'): p=subprocess.run([sys.executable,'-I',R+'/tools/pack.py',f'{W_}/build/{x}.glb',f'{R}/public/assets/zombies/{x}.glb','--max','2048'],capture_output=True,text=True); log(p.stdout.strip()[-160:],p.stderr[-300:])
