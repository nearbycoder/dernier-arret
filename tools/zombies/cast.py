"""cast.py — the infected cast (specs consumed by bodies.py). Every identity is synthetic (MakeHuman morphs)."""
from zbody import *
CAST={}
def who(f): CAST[f.__name__]=f; return f
def sym(**k): return {f'{d}/{s}-{n}':v for q,v in k.items() for d,n in [q.split('__')] for s in 'lr' for n in [n.replace('_','-')]}
def gaunt(k=1.,**x):
    t={**sym(cheek__cheek_volume_decr=.9*k,cheek__cheek_inner_decr=.6*k,cheek__cheek_bones_incr=.55*k,eyes__eye_push1_in=.35*k),'head/head-fat-decr':.75*k,'head/head-age-incr':.35*k,'expression/units/caucasian/mouth-open':.30,'expression/units/caucasian/mouth-upward-retraction':.35,'expression/units/caucasian/mouth-depression-retraction':.30,'expression/units/caucasian/nose-left-elevation':.4,'expression/units/caucasian/nose-right-elevation':.3,'expression/units/caucasian/eyebrows-left-down':.5,'expression/units/caucasian/eyebrows-right-down':.35}; t.update(x); return t
@who
def commuter():
    return dict(kinds=['walker'],seed=11,macro=dict(gender=1.,age=.68,muscle=.42,weight=.36,height=.5),targets=gaunt(1.,**{'nose/nose-hump-incr':.4,'head/head-oval':.4}),gaunt=1.1,
      skin=r'middleage_lightskinned_male_diffuse.png',tone=(.62,.565,.495),sat=.36,mottle=1.,blood=1.05,bloodhands=.6,
      cloth=[dict(re=r'male_elegantsuit01.mhclo',px=1.,dec=.5,sat=.8,gain=.50,rough=.86,hem=.022,hp=.002),dict(re=r'clothes/shoes04/shoes04.mhclo',px=.6,dec=.3,rough=.5,soak=.4,fold=0,mud=.9)],
      rips=[dict(at=(.27,1.17,.03),r=.045,ax=(1,1.5,1)),dict(at=(-.13,.52,.07),r=.042,ax=(1,1.2,1)),dict(at=(-.205,1.40,.0),r=.062,ax=(1.4,1.,1.5))],
      wounds=[Wound('tear',(.040,1.592,.105),.021,ax=(1.25,.8,1.2),seed=1,drip=.12),Wound('bite',(-.052,1.505,.035),.030,.013,seed=2,drip=.25),Wound('gash',(-.045,1.735,.115),.022,.004,ax=(1.4,.7,1),seed=3,bone=.9,drip=.12),Wound('bite',(.27,1.17,.03),.030,.010,seed=4)],
      hair=r'hair/short02/.*mhclo',haircol=(.115,.092,.072),hairloss=.22,cards=dict(n=330,length=.066,width=.021,seg=3,lift=.0045,fringe=.9),scale=[.97,1.05])

# ───────── garment painters ─────────
def hivis(base=(.665,.338,.178),bands=((1.02,.055),(1.22,.055)),leg=((.42,.05),(.30,.05)),arm=(.40,.055)):
    """worn hi-vis workwear (values are sRGB; base = linear .40/.094/.027, the brightest it ever gets): sun-faded, oily, sooty, stitched"""
    def f(P,N,uv,c):
        n=len(P); F=lambda f,o,s,g=.58:fast.fbm(P,f,o,g,s); o3=lambda *v:np.broadcast_to(C(*v),(n,3)); l=luma(c); l=np.clip(l/max(.02,float(np.median(l))),.35,1.08); x=np.abs(P[:,0]); y=P[:,1]; arm_=x>.24; band=np.zeros(n,bool)
        n1=F(90,3,31); n3=F(26,4,32); n8=F(7,4,33); st=fast.fbm((P*C(1,.16,1)).astype(f32),44,4,.6,34)
        a=C(*base)*(l*(.93+.10*n8))[:,None]
        fade=np.clip(gauss(P,(.10,.50,.09),(.07,.09,.09))+gauss(P,(-.10,.50,.09),(.07,.09,.09))+gauss(P,(0,.93,-.13),(.16,.10,.09))+.6*gauss(P,(0,1.42,0),(.24,.05,.12)),0,1)*(.75+.5*n3); a=mix(a,o3(.60,.42,.31)*(.90+.12*n1)[:,None],np.clip(fade,0,1)*.72)       # knees, seat, shoulders rubbed pale
        soot=ss(-.12,.34,n8+.55*n3+.35*st)*(.45+.35*ss(1.0,.2,y)); a=a*mix(np.ones((n,3),f32),C(.42,.44,.50),np.clip(soot,0,1))
        oil=ss(.16,.36,F(12,4,35)+.22*n3)*ss(1.35,.75,y+.2*n8); a=mix(a,o3(.125,.100,.082),oil*.78); a=a*(1-.22*ss(.05,.4,st))[:,None]
        ln=lambda d,w=.0016:np.exp(-(d/w)**2); front=N[:,2]>.15; sd=np.abs(N[:,0])>.55
        seam=ln(np.abs(P[:,2])-.0,.0020)*sd*~arm_+ln(P[:,0],.0018)*(y<1.3)+ln(y-.985,.002)*~arm_; bx=lambda cx,cy,hx,hy:ln(np.maximum(np.abs(x-cx)-hx,np.abs(y-cy)-hy),.0016)
        seam=seam+bx(.105,.505,.062,.062)*(P[:,2]>.0)*(y<.7)+bx(.085,1.13,.045,.045)*front*~arm_+bx(.150,.70,.040,.075)*(y<.85)*sd; seam=np.clip(seam,0,1); a=a*(1-.62*seam)[:,None]
        for y_,w in bands: band|=(np.abs(y-y_)<w/2)&~arm_
        for y_,w in leg: band|=(np.abs(y-y_)<w/2)&(y<.75)
        band|=arm_&(np.abs(x-arm[0])<arm[1]/2); navy=(y<.14)|((y>.92)&(y<.965)&~arm_); a[navy]=(C(.15,.155,.18)*np.clip(l,.4,1.2)[:,None])[navy]
        hx=np.sin(P[:,0]*2200)*np.sin(y*2200); tape=C(.47,.47,.45)*(.80+.22*n3+.08*hx)[:,None]*(1-.55*ss(-.05,.35,n8+.6*st))[:,None]; crack=ss(.20,.34,F(70,3,36)+.2*n3); tape=mix(tape,o3(.24,.22,.20),crack*.7); a[band]=tape[band]
        return a,dict(r=np.where(band,.42+.3*crack,.90-.22*oil),h=np.where(band,.0009-.0005*crack,-.0010*seam+.0002*n1))
    return f
def dye(col,sat=.12,g=1.):
    def f(P,N,uv,c): l=luma(c); l=np.clip(l/max(.03,float(np.median(l))),.2,2.); return C(*col)*(l**g)[:,None],{}
    return f
def nologo(col):
    """shirt front repainted from its own luminance baseline so that no print survives"""
    def f(P,N,uv,c): return C(*col)*(1+.10*fast.fbm(P,35,4,.55,9)+.06*np.sin(P[:,1]*5200)*np.sin(P[:,0]*5200))[:,None],{}
    return f
def shell(V,L,y0=.98,y1=1.47,off=.024,hole=.185):
    """vest: torso surface pushed out, thickness closed at the edges"""
    b=base(); bi=b['G']==list(b['names']).index('body'); F,FT=tri_quads(b['F'][bi],b['FT'][bi]); X=weights_mh(); N=vnormals(V,F); c=V[F].mean(1); w=X[F][:,:,[JI[k] for k in('spine','spine1','spine2','hips','l_shoulder','r_shoulder','neck')]].sum(2).mean(1); nk=np.hypot(c[:,0],(c[:,2]-.01))<.082; k=(c[:,1]>y0)&(c[:,1]<y1)&(w>.62)&(np.abs(c[:,0])<hole)&~((c[:,1]>1.42)&nk); M=tidy(dict(V=V,X=X,F=F[k],T=b['T'],FT=FT[k],va=[],fa=np.zeros(k.sum(),int)))
    n=vnormals(M['V'],M['F']); 
    v=M['V']+n*off; adj=[[] for _ in v]; E=np.concatenate([M['F'][:,[0,1]],M['F'][:,[1,2]],M['F'][:,[2,0]]]); A=coo_matrix((np.ones(len(E)*2),(np.r_[E[:,0],E[:,1]],np.r_[E[:,1],E[:,0]])),(len(v),len(v))).tocsr(); A.data[:]=1; d=np.asarray(A.sum(1)).ravel()
    for _ in range(6): v=.5*v+.5*(A@v)/d[:,None]
    v=np.maximum((v-M['V'])@np.zeros(3)*0,0)[:,None]+v; gap=((v-M['V'])*n).sum(1); v+=n*np.maximum(0,off*.75-gap)[:,None]
    M['V']=v.astype(f32); o=M['V'].copy(); cc=o.mean(0); M=rim(M,cc,9.,.0,np.array([0,0,1.]),0.); m=len(o); bi_=np.arange(m,len(M['V'])); q=cKDTree(o).query(M['V'][bi_])[1]; M['V'][bi_]=o[q]-n[q]*off*.85; M['tex']={}; return M
def vestpaint(P,N,uv,c):
    """black nylon ballistic vest: quilted plates, webbing rows, no markings"""
    n=len(P); y=P[:,1]; x=P[:,0]; w=.5+.5*np.sin(P[:,1]*3600)*np.sin((P[:,0]+P[:,2])*3600); a=C(.050,.052,.056)*(.8+.4*w)[:,None]; row=np.abs(((y-1.03)/.038)%1-.5)<.32; col=np.abs((np.arctan2(P[:,0],P[:,2])/.36)%1-.5)>.42; web=(y>1.03)&(y<1.26)&row; a=np.where(web[:,None],a*1.5,a); st=web&col; a=np.where(st[:,None],a*.5,a); h=np.where(web,.0022,0.)-np.where(st,.0016,0.); sm=np.exp(-((np.abs(y-1.285))/.004)**2)+np.exp(-((np.abs(x)-.125)/.004)**2)*(y>1.28); h-=sm*.003; a=a*(1-.5*np.clip(sm,0,1))[:,None]; return a,dict(r=np.where(web,.62,.78)+.05*w,h=h+w*.00012)
JE=r'punkduck_male_classic_jeans.mhclo'
@who
def worker():
    return dict(kinds=['walker'],seed=23,macro=dict(gender=1.,age=.62,muscle=.62,weight=.60,height=.5,race=(1.,0,0)),targets=gaunt(.85,**{'nose/nose-width1-incr':.4,'head/head-square':.4}),gaunt=1.,girth=1.04,
      skin=r'mindfront_skin_male_african_middleage/skin_male_african_middleage.png',tone=(.335,.262,.215),sat=.45,mottle=.8,vein=.5,blood=.95,bloodhands=.8,necro=.8,
      cloth=[dict(re=r'male_worksuit01.mhclo',px=1.,dec=.55,paint=hivis(),hem=.02,mud=1.15),dict(re=r'mindfront_shoes_biker_boots_male.mhclo',px=.5,dec=.16,rough=.55,soak=.4,fold=.3,sat=.4,gain=1.5)],mud=1.,
      rips=[dict(at=(.0,1.24,.13),r=.060,ax=(1.4,.8,1.3)),dict(at=(-.20,1.36,.02),r=.04),dict(at=(.12,.70,.08),r=.045,ax=(1,1.5,1))],
      wounds=[Wound('bite',(.055,1.50,.045),.034,.016,seed=5,drip=.3),Wound('gouge',(0.01,1.24,.13),.042,.018,seed=6,ax=(1.3,.8,1.),bone=.7),Wound('gash',(.045,1.665,.12),.028,.006,ax=(.8,1.5,1),seed=7,drip=.15,bone=.5),Wound('bite',(-.20,1.36,.02),.028,.01,seed=8)],
      hair=r'hair/short01/.*mhclo',haircol=(.065,.055,.05),hairloss=.15,matted=.2,cards=dict(n=420,length=.022,width=.016,seg=2,lift=.004,curl=.7),scale=[.99,1.06])
@who
def medic():
    return dict(kinds=['walker'],seed=37,macro=dict(gender=0.,age=.55,muscle=.45,weight=.40,height=.5,race=(0,.75,.25)),targets=gaunt(.9,**{'eyes/l-eye-epicanthus-in':.5,'eyes/r-eye-epicanthus-in':.5,'head/head-oval':.5}),gaunt=1.05,
      skin=r'middleage_lightskinned_female_diffuse2.png',tone=(.60,.545,.475),sat=.38,mottle=1.15,vein=1.1,blood=1.25,bloodhands=.95,
      cloth=[dict(re=r'elvs_male_shirt_untucked_bd1.mhclo',px=1.,dec=.75,paint=dye((.125,.175,.185)),hem=.016,mud=.5),dict(re=r'toigo_wool_pants.mhclo',px=.9,paint=dye((.12,.165,.175),g=.35),hem=.03,mud=.8),dict(re=r'punkduck_comfortable_sneakers.mhclo',px=.5,dec=.8,rough=.6,fold=0,paint=dye((.52,.50,.46),g=.6))],
      rips=[dict(at=(.09,1.08,.10),r=.062,ax=(1.1,1.2,1.2)),dict(at=(.30,1.22,-.01),r=.05,ax=(1.6,1,1.3)),dict(at=(-.10,.50,.06),r=.045)],
      wounds=[Wound('bite',(.09,1.08,.10),.048,.024,seed=9,drip=.4),Wound('bite',(.30,1.22,.0),.032,.012,seed=10),Wound('tear',(-.030,1.588,.118),.022,ax=(1.2,.95,1.2),seed=11,drip=.14),Wound('slash',(.05,1.51,.05),.026,.008,ax=(1.7,.6,1),seed=12,drip=.3)],
      hair=r'hair/bob01/.*mhclo',haircol=(.075,.06,.05),hairloss=.04,cards=dict(n=290,length=.155,width=.026,seg=5,grav=.9,lift=.007,fringe=.35,curl=.18),scale=[.92,.97])
@who
def coat():
    return dict(kinds=['walker'],seed=41,macro=dict(gender=0.,age=.72,muscle=.4,weight=.42,height=.5),targets=gaunt(1.05,**{'nose/nose-scale-vert-incr':.3}),gaunt=1.2,
      skin=r'skins/middleage_caucasian_female/middleage_lightskinned_female_diffuse.png',tone=(.64,.59,.53),sat=.32,mottle=1.2,vein=1.3,blood=.8,bloodhands=.5,
      cloth=[dict(re=r'mindfront_cardigan_long_open_front.mhclo',px=.5,dec=.62,paint=dye((.088,.104,.082),g=.7),puff=.007,hem=.03,open=1,mud=1.1,hp=.0015),dict(re=r'mindfront_knitted_sweater_01.mhclo',px=.6,dec=.45,paint=dye((.33,.31,.28)),hem=.012),dict(re=r'punkduck_female_tight_jeans.mhclo',px=.8,dec=.6,sat=.4,gain=.7,hem=.012),dict(re=r'mindfront_shoes_oxford_female.mhclo',px=.6,dec=.3,rough=.5,soak=.3,fold=0,paint=dye((.075,.055,.045),g=.8))],
      rips=[dict(at=(.115,.52,.07),r=.05,ax=(1,1.3,1)),dict(at=(-.09,.74,.08),r=.04,ax=(1,1.5,1))],
      wounds=[Wound('bite',(.050,1.500,.04),.036,.018,seed=13,drip=.35),Wound('scalp',(-.055,1.735,.06),.034,.005,seed=14,ax=(1.,1.2,1.4),bone=1.,drip=.2),Wound('gouge',(-.045,1.622,.105),.020,.006,seed=15,drip=.1)],
      hair=r'hair/long01/.*mhclo',haircol=(.15,.118,.085),hairloss=.3,cards=dict(n=200,length=.27,width=.030,seg=6,grav=1.,lift=.008,fringe=.1,curl=.16),scale=[.93,.99])
@who
def teen():
    return dict(kinds=['runner','walker'],seed=53,macro=dict(gender=1.,age=.48,muscle=.42,weight=.32,height=.5),targets=gaunt(.8,**{'nose/nose-point-up':.3}),gaunt=1.05,
      skin=r'young_lightskinned_male_diffuse.png',tone=(.635,.565,.505),sat=.42,mottle=1.1,vein=1.2,blood=1.2,bloodhands=.85,
      cloth=[dict(re=r'elvs_hooded_sweat_jacket1.mhclo',px=1.6,dec=.45,paint=dye((.105,.125,.115)),hem=.012,mud=1.),dict(re=JE,px=.9,dec=.7,sat=.5,gain=1.5,hem=.02),dict(re=r'punkduck_tennis_shoes.mhclo',px=.5,dec=.7,rough=.65,fold=0,paint=dye((.42,.40,.37),g=.5))],
      rips=[dict(at=(-.12,.52,.07),r=.06,ax=(1.2,1.2,1.2)),dict(at=(.12,.50,.07),r=.045),dict(at=(.33,1.21,-.01),r=.05,ax=(1.5,1,1.4))],
      wounds=[Wound('tear',(-.036,1.594,.108),.026,ax=(1.35,.75,1.2),seed=17,drip=.14),Wound('bite',(.33,1.21,.0),.034,.013,seed=18),Wound('gash',(.02,1.725,.135),.026,.005,ax=(.7,1.5,1),seed=19,bone=.9,drip=.16),Wound('bite',(-.12,.52,.07),.036,.012,seed=20)],
      hair=r'hair/short04/.*mhclo',haircol=(.13,.10,.075),hairloss=.12,cards=dict(n=330,length=.085,width=.022,fringe=1.1,seg=3),scale=[.93,.98],clips={'run':['run_1','run_3']})
@who
def brute():
    return dict(kinds=['brute'],seed=61,macro=dict(gender=1.,age=.6,muscle=.95,weight=.82,height=.5),targets=gaunt(.35,**{'head/head-square':.7,'neck/neck-scale-horiz-incr':.8,'chin/chin-jaw-drop-incr':.3}),gaunt=.7,girth=1.16,
      skin=r'mindfront_aksel_skin/Aksel_Skin_diffuse.png',tone=(.60,.53,.475),sat=.42,mottle=1.4,vein=1.1,blood=1.3,bloodhands=1.,necro=1.2,
      cloth=[dict(make=lambda V,L:shell(V,L),px=1.1,paint=vestpaint,mud=.6,fold=.2,soak=.8),dict(re=r'elvs_crude_t-shirt_male.mhclo',px=.7,dec=.6,paint=nologo((.085,.095,.115)),hem=.014),dict(re=r'mindfront_male_trousers_2.mhclo',px=.8,dec=.3,paint=dye((.075,.085,.105)),hem=.018),dict(re=r'mindfront_shoes_biker_boots_male.mhclo',px=.5,dec=.16,rough=.5,soak=.4,fold=.3,sat=.3,gain=1.3)],
      rips=[dict(at=(-.14,.55,.08),r=.06,ax=(1.1,1.4,1.2),g=[2])],
      wounds=[Wound('bite',(-.34,1.20,.03),.052,.022,seed=21,drip=.35,bone=.4),Wound('tear',(.040,1.590,.105),.030,ax=(1.3,.9,1.3),seed=22,drip=.16),Wound('scalp',(.045,1.745,.05),.042,.006,seed=23,ax=(1,1.1,1.3),bone=1.,drip=.22),Wound('gouge',(.33,1.18,.03),.034,.014,seed=24),Wound('bite',(-.14,.55,.08),.042,.014,seed=25)],
      hair=r'hair/short01/.*mhclo',haircol=(.11,.09,.075),hairloss=.75,scalp=2.,matted=.2,cards=dict(n=200,length=.018,width=.014,seg=2,lift=.003,curl=.8),scale=[1.12,1.18],inset=.008)
@who
def runner():
    return dict(kinds=['runner'],seed=71,macro=dict(gender=1.,age=.5,muscle=.50,weight=.05,height=.5),targets=gaunt(1.25,**{'torso/torso-scale-depth-decr':.35}),gaunt=1.5,ribs=1.3,
      skin=r'jartur69_middleage_slavic.*lighter.png',tone=(.60,.555,.50),sat=.34,mottle=1.35,vein=1.2,blood=1.35,bloodhands=1.,peel=1.,livid=.8,
      cloth=[dict(re=r'mindfront_male_trousers_1.mhclo',px=1.6,sat=.5,gain=.85,hem=.05,mud=1.2)],
      rips=[dict(at=(-.12,.50,.07),r=.07,ax=(1.2,1.3,1.3)),dict(at=(.13,.68,.08),r=.055,ax=(1,1.6,1.2)),dict(at=(.12,.30,.0),r=.06,ax=(1.4,1.2,1.4))],
      wounds=[Wound('gouge',(.095,1.205,.115),.050,.017,seed=26,ax=(1.1,1.35,1),drip=.45,bone=.85),Wound('bite',(-.105,1.36,.09),.038,.013,seed=27,drip=.35),Wound('bite',(.33,1.19,.02),.032,.011,seed=28),Wound('tear',(.036,1.592,.108),.027,ax=(1.4,.8,1.2),seed=29,drip=.15),Wound('slash',(-.02,1.08,.12),.045,.009,ax=(1.7,.45,1),seed=30,drip=.3),Wound('gouge',(.0,1.28,-.15),.045,.014,seed=31,ax=(.9,1.4,1),bone=.8,drip=.4)],
      hair=r'hair/short02/.*mhclo',haircol=(.10,.08,.065),hairloss=.62,cards=dict(n=280,length=.07,width=.014,fringe=1.,seg=3),scale=[.97,1.03])
# ───────── special infected ─────────
def charred(P,N,a,h,r,bl,wet,ao,q):
    """4th-degree burns: patchy carbon crust, cooked leather, open fissures and raw red dermis (irregular on purpose: no visible cell pattern)"""
    n=len(P); F=lambda f,o,s,g=.55:fast.fbm(P,f,o,g,s); W=np.stack([F(8,2,k) for k in(1,2,3)],1)*.045+np.stack([F(34,3,k) for k in(4,5,6)],1)*.013; wp=(P+W).astype(f32); o3=lambda *c:np.broadcast_to(C(*c),(n,3))
    m=F(6,4,7); dry=ss(-.08,.22,F(9,3,10)+.3*m); rd=np.abs(fast.fbm(wp,13,4,.6,21)); rd2=np.abs(fast.fbm(wp,37,3,.6,22)); wd=.018+.05*ss(-.1,.35,F(17,3,23)); fis=np.exp(-(rd/wd)**2)*ss(-.26,.10,F(12,3,24)); hair=np.exp(-(rd2/.035)**2)*dry
    w=fast.worley((wp*C(1,.75,1)).astype(f32),62,5); cel=np.exp(-((w[:,1]-w[:,0])/.07)**2)*dry*ss(.0,.25,F(15,3,25)); cr=np.maximum(fis,cel*.8)
    raw=ss(.10,.26,m+.16*q['n3']+.08*q['n1']); edge=np.exp(-((m+.16*q['n3']+.08*q['n1']-.10)/.045)**2); ash=ss(.05,.35,F(26,5,8,.62)+.3*F(5,2,26)); cook=ss(-.05,.25,F(7,3,27)-.3*m)
    crust=mix(o3(.040,.032,.029),o3(.155,.082,.055),cook*.75); crust=mix(crust,o3(.215,.195,.18),ash*(1-cook*.6)*.62)*(1-.5*hair)[:,None]*(1+.35*q['n1'])[:,None]
    red=mix(o3(.36,.065,.042),o3(.15,.028,.022),ss(-.3,.3,q['n1']+q['n3'])); red=mix(red,o3(.56,.36,.20),ss(.12,.4,fast.fbm(P,55,3,.6,9))*.6); red=mix(red,o3(.50,.30,.17),edge*.55)
    k=np.clip(cr*.9+raw*.95,0,1); a=mix(crust,red,k); lip=np.exp(-((m-.075)/.03)**2)*(1-raw); wr=np.abs(fast.fbm(wp*C(1,2.2,1),60,3,.6,28))
    h=(1-cr)*.0030*(1-raw)+lip*.0016-hair*.0005*(1-raw)-np.exp(-(wr/.05)**2)*.0003*(1-raw)+q['n1']*.0011+q['n3']*.0018; r=np.where(k>.5,.34,.84-.10*cook)+.08*q['n1']; return a,h,r,bl*.12,np.maximum(wet*.6,k*.5)
def scorched(P,N,a,al,r,wet,q):
    m=ss(-.15,.25,q['n8']+.4*q['n3']); a=mix(a*.35,C(.035,.030,.028),m*.85); z=q['n8']*.9+.6*q['n3']+.25*q['n1']; al=np.where((z>.20)&(P[:,1]>.16),0,al); ed=np.exp(-((z-.20)/.05)**2); a=mix(a,C(.16,.07,.03),ed*.35); return a,al,np.full(len(P),.93,f32),wet*.2
def burntsculpt(V,N,X,L):
    d=fast.fbm(V,34,4,.6,3)*.0035+fast.fbm(V,90,3,.6,4)*.0014; h=X[:,JI['head']]+X[:,JI['jaw']]; ear=gauss(np.abs(V)*C(1,0,0)+V*C(0,1,1),(.082,L['el'][1]-.012,.02),(.014,.034,.026)); V=V+N*d[:,None]; V=V-(ear*.55)[:,None]*(V-C(0,V[:,1].mean(),0))*C(.22,0,0)*np.sign(1.); ns=gauss(V,L['nose'],(.013,.012,.012)); return V-(ns*.012)[:,None]*C(0,0,1)
@who
def burnt():
    return dict(kinds=['burning'],keepskin=1,inset=.007,seed=83,macro=dict(gender=1.,age=.55,muscle=.5,weight=.22,height=.5),targets=gaunt(1.2,**{'expression/units/caucasian/mouth-open':.55,'expression/units/caucasian/mouth-upward-retraction':.7,'expression/units/caucasian/mouth-depression-retraction':.6}),gaunt=1.4,ribs=.6,sculptx=burntsculpt,paintx=charred,clothx=scorched,
      skin=r'young_lightskinned_male_diffuse.png',tone=(.50,.42,.36),blood=.3,bloodhands=0.,grime=.2,peel=0,eye='grey_eye',cloud=1.05,bloodshot=.9,
      cloth=[dict(re=r'mindfront_male_trousers_1.mhclo',px=1.,sat=.3,gain=.6,hem=.07),dict(re=r'elvs_male_athletic_tank1.mhclo',px=.7,dec=.6,paint=dye((.10,.09,.08)),hem=.05)],
      wounds=[Wound('gouge',(.09,1.20,.11),.05,.014,seed=33,ax=(1.1,1.3,1),bone=.8,drip=0),Wound('tear',(-.038,1.592,.106),.030,ax=(1.4,.9,1.2),seed=34,drip=0),Wound('scalp',(.03,1.755,.05),.050,.006,seed=35,ax=(1,1,1.3),bone=1.,drip=0),Wound('gouge',(-.33,1.19,.02),.036,.012,seed=36,bone=.6,drip=0)],hair=None,scale=[.96,1.03])
@who
def screamer():
    return dict(kinds=['screamer'],seed=97,macro=dict(gender=0.,age=.58,muscle=.45,weight=.04,height=.5),targets=gaunt(1.3,**{'expression/units/caucasian/mouth-open':.95,'expression/units/caucasian/mouth-upward-retraction':.6,'expression/units/caucasian/mouth-depression-retraction':.6,'expression/units/caucasian/eyebrows-left-inner-up':.6,'expression/units/caucasian/eyebrows-right-inner-up':.6,'mouth/mouth-scale-horiz-incr':.6,'neck/neck-scale-vert-incr':.2}),gaunt=1.7,
      skin=r'old_lightskinned_female_diffuse.png',tone=(.70,.675,.63),sat=.22,mottle=1.1,vein=1.5,blood=1.5,bloodhands=.7,livid=1.,
      cloth=[dict(re=r'toigo_camisole_dress_with_full_skirt.mhclo',px=1.,dec=.8,paint=dye((.44,.42,.375),g=.5),hem=.075,mud=1.5)],
      rips=[dict(at=(.10,1.05,.10),r=.06,ax=(1.1,1.5,1.2)),dict(at=(-.13,.80,.09),r=.07,ax=(1,1.8,1.4))],
      wounds=[Wound('tear',(.042,1.590,.106),.036,ax=(1.5,.75,1.3),seed=37,drip=.2),Wound('tear',(-.042,1.590,.106),.034,ax=(1.5,.75,1.3),seed=38,drip=.2),Wound('slash',(-.02,1.50,.055),.030,.010,ax=(1.8,.7,1),seed=39,drip=.4),Wound('bite',(.10,1.05,.10),.045,.018,seed=40,drip=.4),Wound('scalp',(-.05,1.755,.02),.040,.004,seed=41,ax=(1,1,1.4),bone=.7,drip=.2)],
      hair=r'hair/long01/.*mhclo',haircol=(.055,.05,.047),hairloss=.52,matted=.8,cards=dict(n=170,length=.40,width=.028,seg=7,grav=1.1,lift=.007,fringe=0.,curl=.14,veil=.14),scale=[.97,1.03])
CUT=.66
def legless(c,dom): u=np.array(['leg' in J[d] or 'foot' in J[d] or 'toe' in J[d] for d in range(len(J))])[dom]; return u&(c[:,1]<CUT+.05*fast.fbm(c.astype(f32),9,3,.6,5)-.10*(c[:,0]<0))
@who
def crawler():
    return dict(kinds=['crawler'],seed=101,budget=16000,macro=dict(gender=1.,age=.6,muscle=.5,weight=.25,height=.5,race=(.35,0,.65)),targets=gaunt(1.1),gaunt=1.25,drop=legless,stumps=1,
      skin=r'middleage_lightskinned_male_diffuse.png',tone=(.54,.485,.43),sat=.35,mottle=1.4,vein=1.4,blood=1.4,bloodhands=1.,grime=1.,peel=1.,
      cloth=[dict(re=r'elvs_male_athletic_tank1.mhclo',px=.9,dec=.7,paint=nologo((.42,.40,.36)),hem=.045,mud=1.4),dict(re=JE,px=.8,dec=.8,sat=.5,gain=1.1,hem=.05,mud=1.3)],
      rips=[dict(at=(.06,1.08,.10),r=.075,ax=(1.4,1,1.2))],
      wounds=[Wound('gouge',(.05,1.08,.10),.060,.026,seed=42,ax=(1.4,.9,1),drip=.3),Wound('bite',(-.10,1.42,.03),.042,.016,seed=43,bone=.8,drip=.3),Wound('gouge',(.04,1.655,.115),.030,.008,seed=44,ax=(1,1.3,1),bone=.6,drip=.14),Wound('bite',(.33,1.20,.0),.036,.013,seed=45)],
      hair=r'hair/short02/.*mhclo',haircol=(.09,.075,.06),hairloss=.45,cards=dict(n=280,length=.075,width=.017,seg=3,fringe=.8),scale=[.98,1.05],girth=1.)
