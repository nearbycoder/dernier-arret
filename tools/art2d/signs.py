from sk import *
BLUE='143a7a'; WHITE='eef0ea'; F='cabin'; FC='cabincondensed-bold'; L0='d8a019'
def enamel(name,c,size,seed=None,dmg=1.,holes=True,shape=None,flange=.004,age=1.,ss=1,gloss=.16,pack=True):
    """porcelain-enamel steel plate from an sRGB skia canvas: chips (ground coat → rusted steel), runs, stains, screws, bent edges"""
    A=c.arr(); H,W=A.shape[:2]; r=rgen(seed or name); ppm=W/size[0]; rgb=s2l(A[...,:3]); m=A[...,3] if shape is None else shape; g=fbm(r,H,W,.10*ppm,6,.6); f=fbm(r,H,W,.006*ppm,5,.68); lum=rgb.mean(2)
    pad=np.pad((m>.5),1); de=ndi.distance_transform_edt(pad)[1:-1,1:-1].astype(f32)/ppm
    ch=np.zeros((H,W),f32); hs=[]
    def chip(x,y,R_):
        i=int(R_*ppm*2.2+3); x0,x1,y0,y1=max(0,int(x-i)),min(W,int(x+i)),max(0,int(y-i)),min(H,int(y+i))
        if x1<=x0 or y1<=y0: return
        yy,xx=np.mgrid[y0:y1,x0:x1].astype(f32); dx,dy=xx-x,yy-y; th=np.arctan2(dy,dx); q=np.hypot(dx,dy)/(R_*ppm)*(1+.22*np.clip(ang_noise(r,th,5,4,.6),-1.8,2))+f[y0:y1,x0:x1]*.05; ch[y0:y1,x0:x1]=np.maximum(ch[y0:y1,x0:x1],np.clip(1.6-q,0,1.6))
    if holes:
        n=max(2,int(round(size[0]/.9))+1); ix=.022 if size[1]>.12 else .012; ys=[ix,size[1]-ix] if size[1]>.16 else [size[1]/2]
        for yy in ys:
            for xx in np.linspace(ix,size[0]-ix,n): hs.append((xx*ppm,yy*ppm)); chip(xx*ppm,yy*ppm,r.uniform(.007,.017)*(.6+.5*dmg))
    P=2*(size[0]+size[1])
    for _ in range(int(P*5*dmg)): # edge chips
        t=r.random()*P; e=r.uniform(-.002,.004)
        x,y=(t,e) if t<size[0] else (size[0]-e,t-size[0]) if t<size[0]+size[1] else (t-size[0]-size[1],size[1]-e) if t<2*size[0]+size[1] else (e,t-2*size[0]-size[1]); chip(x*ppm,y*ppm,min(.05,np.exp(r.normal(np.log(.0065),.65))))
    for _ in range(int(size[0]*size[1]*9*dmg*dmg)+int(dmg)): chip(r.random()*W,r.random()*H,min(.055,np.exp(r.normal(np.log(.011),.7))))
    ed=sm(.0028,.0006,de+f*.0007+.0009)*np.clip(.6+.7*g,0,1)*dmg; ch=np.maximum(ch,ed*.95)
    gc=sm(.60,.63,ch); steel=sm(.78,.84,ch+f*.03); white=sm(.60,.63,ch)*(1-sm(.68,.72,ch+f*.02)) # white cover coat rim, dark ground coat, steel
    craz=np.zeros((H,W),f32); 
    ru=mix(hexl('6d3517'),hexl('2c1509'),np.clip(.5+.4*g+.3*f,0,1)); ru=mix(ru,hexl('a45a22'),np.clip(sm(.4,1.7,fbm(r,H,W,.012*ppm,5,.65)),0,1)*.6)
    fade=np.clip(.10+.06*g,0,.3)*age; rgb=mix(rgb,rgb.mean(2,keepdims=True)*.7+.18,fade); rgb=rgb*(1+.05*g[...,None])
    col_=mix(rgb,hexl('d9d6cb'),white*(.35 if size[0]>1 else .6)); gd=gc*(1-white); col_=mix(col_,hexl('16181f'),gd); col_=mix(col_,ru,steel)
    # rust bleed runs downward from exposed steel
    src=steel*np.clip(r.random((1,W)).astype(f32)*1.3-.35,0,1); src=cv2.GaussianBlur(src,(0,0),1.2); acc=np.zeros_like(src); cur=np.zeros(W,f32); dec=np.exp(-1/(np.clip(.045+.06*fbm(r,1,W,.03*ppm,3)[0],.012,.2)*ppm))
    for i in range(H): cur=np.maximum(cur*dec,src[i]); acc[i]=cur
    runs=np.clip(cv2.GaussianBlur(acc,(0,0),1.0)*(.75+.25*f),0,1)*(1-steel); col_=mix(col_,hexl('7d451d'),np.clip(runs*1.05,0,.8)*(.5+.5*dmg)); hal=np.clip(blur(steel,.004*ppm)*1.5,0,1)*(1-steel)*.42; col_=mix(col_,hexl('8a5526'),hal)
    # soot/dirt: heavier near the top edge & streaks
    st=fbm(r,H,W,.025*ppm,5,.6,(.5,6)); y=np.linspace(0,1,H,dtype=f32)[:,None]; dirt=np.clip(.16+.13*g+.12*st+.22*np.exp(-y*H/ppm/.03)+.16*np.exp(-de/.012),0,.75)*age; col_=mix(col_,hexl('2f2719'),dirt)
    spec=sm(2.5,3.3,fbm(r,H,W,.0035*ppm,2)); col_=mix(col_,hexl('2a2114'),spec*.6)
    # screws
    h=np.zeros((H,W),f32); met=np.zeros((H,W),f32); yy,xx=np.mgrid[0:H,0:W].astype(f32)
    for (x,y_) in hs:
        R_=.0055*ppm; q=np.hypot(xx-x,yy-y_)/R_; s=sm(1.08,.94,q); an=r.random()*3; slot=sm(.17,.10,np.abs((xx-x)*np.sin(an)-(yy-y_)*np.cos(an))/R_)*(q<.9); h=np.maximum(h,s*(.0016*np.sqrt(np.clip(1-q*q*.8,0,1))-slot*.0009)); sc=mix(ru*.9,hexl('6e655a'),np.clip(.35+.3*f,0,1)); col_=mix(col_,sc*(1-.8*slot[...,None]),s); steel=np.maximum(steel,s); col_=mix(col_,hexl('0d0a07'),np.exp(-((q-1.15)/.16)**2)*.7)
    ho=np.minimum(de,flange)/flange; ho=np.sqrt(np.clip(1-(1-ho)**2,0,1))*.0022; dent=blur(g,.02*ppm)*.0009+blur(fbm(r,H,W,.35*ppm,3),4)*.0018
    let=blur(lum,1.)*.00012; h=h+ho+dent+let-gc*.00035-steel*(1-(h>0))*.00018+f*.00011*steel+fbm(r,H,W,.004*ppm,3)*.000012
    ro=np.clip(gloss+.10*np.clip(g,-1,2)*.6+dirt*.75,.08,.9); ro=mix(ro,.55,gc); ro=mix(ro,.86,steel); ro=np.maximum(ro,runs*.7*(1-steel)); ao=1-.5*np.exp(-de/.0015)
    save(name,size,col_,m,h=h,ao=ao,rough=ro,na=m,ss=ss,ns=1.,pack=pack)
def plate(txt,w,h,ppm,bg=BLUE,fg=WHITE,border=.012,cap=.52,font=F,wght=700,ls=.02,radius=.012,fit=.92):
    c=C(w,h,ppm); c.rect(0,0,w,h,bg,r=radius)
    if border: b=border; c.rect(b*1.1,b*1.1,w-2.2*b,h-2.2*b,fg,r=max(0,radius-b*.6),stroke=b*.55)
    sz=h*cap/.70; c.text(txt,w/2,h/2+h*cap/2,font,sz,fg,'c',ls=sz*ls,wght=wght,fit=w*fit); return c
def station():
    enamel('plate_station_large',plate('CROIX-NOIRE',3.2,.8,640,cap=.50,border=.030,radius=.02,ls=.03),(3.2,.8),dmg=1.)
    enamel('plate_station_large_1',plate('CROIX-NOIRE',3.2,.8,640,cap=.50,border=.030,radius=.02,ls=.03),(3.2,.8),dmg=2.1,age=1.6)
def station_s():
    for k,d in((0,.9),(1,2.)): enamel('plate_station'+(f'_{k}' if k else ''),plate('CROIX-NOIRE',1.28,.32,1000,border=.013,cap=.46),(1.28,.32),seed=f'ps{k}',dmg=d,age=1+.4*k)
def arrow(c,x,y,s,d,colr): # d: 0 right 180 left -90 up
    with c.rot(d,x,y): c.poly([(x-s,y-s*.17),(x+s*.25,y-s*.17),(x-.02*s,y-s*.62),(x+s*.34,y-s*.62),(x+s*.96,y),(x+s*.34,y+s*.62),(x-.02*s,y+s*.62),(x+s*.25,y+s*.17),(x-s,y+s*.17)],colr)
def sortie():
    enamel('sign_sortie',plate('SORTIE',.96,.24,1067,cap=.50,border=.011),(.96,.24),dmg=1.)
    for k,d in((1,0),(2,180)):
        w,h=1.2,.24; c=C(w,h,960); c.rect(0,0,w,h,BLUE,r=.012); c.rect(.012,.012,w-.024,h-.024,WHITE,r=.006,stroke=.006); c.text('SORTIE',w/2+(-.10 if d==0 else .10),h/2+.06,F,.171,WHITE,'c',ls=.004,wght=700); arrow(c,w-.15 if d==0 else .15,h/2,.085,d,WHITE); enamel(f'sign_sortie_{k}',c,(w,h),dmg=.8+k*.5)
def direction():
    for k,(t,d) in enumerate((('PORTE DES CENDRES',180),('VAL-DES-ORMES',0),('PORTE DES CENDRES',0),('VAL-DES-ORMES',180))):
        w,h=1.6,.30; c=C(w,h,860); c.rect(0,0,w,h,WHITE,r=.012); c.rect(.0,.0,w,.075,BLUE,r=.0); c.text('DIRECTION',.10 if d==0 else w-.10,.057,F,.055,WHITE,'l' if d==0 else 'r',ls=.004,wght=600); x=.17 if d==180 else w-.17
        arrow(c,x,.188,.075,d,'1a1a1c'); bx=.36 if d==180 else w-.36; c.circ(bx,.188,.072,L0); c.text('0',bx,.188+.042,F,.118,'161616','c',wght=700); c.text(t,.47 if d==180 else w-.47,.188+.045,F,.128,'17243f','l' if d==180 else 'r',wght=700,fit=1.06,ls=.001); enamel('sign_direction'+(f'_{k}' if k else ''),c,(w,h),dmg=[.8,1.,1.7,.6][k])
def bullet():
    w=.36; c=C(w,w,1067); c.circ(w/2,w/2,w/2*.985,L0); c.circ(w/2,w/2,w/2*.93,'f4efe0',stroke=.006); c.text('0',w/2,w/2+.095,F,.265,'141414','c',wght=700); enamel('sign_line0',c,(w,w),dmg=1.1,holes=False)
STOPS=['Porte des Cendres','Fort-Rouge','Canal Saint-Aubin','Les Tanneries','Rue des Vignerons','Belvédère','Moulin-Vert','Place du Guet','Hôtel-Vieux','Croix-Noire','Quai aux Fleurs','Arcades','Saint-Éloi','Observance','Jardin des Muettes','Rue Cassel','Les Glacières','Abattoirs','Pont-Neuilly-le-Bas','Cité Lumen','Grand-Orme','Val-des-Ormes']
CORR={1:['7b4fa0'],4:['2f7d4f','c23b32'],7:['2a6fb0'],9:['c23b32'],11:['e07b2a','2a6fb0','2f7d4f'],13:['7b4fa0'],16:['8a5a36'],19:['2a6fb0']}
def linemap():
    for nm,w,h,ppm,pl in(('line_map',2.56,.24,800,0),('line_map_platform',2.4,.56,800,1)):
        c=C(w,h,ppm); c.rect(0,0,w,h,'f2efe4',r=.004); y=h*(.76 if not pl else .70); x0=.22; x1=w-.10; c.circ(.085,h*.5 if not pl else .13,.055 if not pl else .075,L0); c.text('0',.085,(h*.5+.031) if not pl else .13+.043,F,.088 if not pl else .12,'141414','c',wght=700)
        if pl: c.text('Ligne 0',.20,.115,F,.075,'17243f',wght=700); c.text('Porte des Cendres  ↔  Val-des-Ormes'.replace('↔','–'),.20,.17,F,.042,'17243f',wght=500); c.line(0,.222,w,.222,'17243f',.004); c.text('Premier départ 5 h 32   —   Dernier départ 0 h 41',w-.08,.115,F,.036,'17243f','r',wght=500); c.text('Vous êtes ici : CROIX-NOIRE',w-.08,.17,F,.040,'b3261e','r',wght=700)
        c.line(x0,y,x1,y,L0,.017 if not pl else .024,cap=True); n=len(STOPS); 
        for i,s in enumerate(STOPS):
            x=x0+(x1-x0)*i/(n-1); big=i in(0,n-1); here=s=='Croix-Noire'; rr=(.0095 if not pl else .014)*(1.25 if i in CORR or big else .85)
            if i in CORR or big: c.circ(x,y,rr,'151515'); c.circ(x,y,rr*.68,'ffffff')
            else: c.circ(x,y,rr*.8,'151515' if not here else 'b3261e')
            for j,q in enumerate(CORR.get(i,[])): c.circ(x+(j-(len(CORR[i])-1)/2)*(.021 if not pl else .03),y+(.030 if not pl else .055),.0085 if not pl else .013,q)
            with c.rot(-38 if not pl else -40,x,y-.018): c.text(s,x+.004,y-(.018 if not pl else .028),F,.021 if not pl else .033,'b3261e' if here else '20242c',wght=700 if big or here else 500)
        paper_like(nm,c,(w,h),wear=.55,sticker=False)
def paper_like(name,c,size,wear=1.,rough=.38,sticker=True,**k):
    """laminated / adhesive film: yellowed, scratched, edge-lifted"""
    A=c.arr(); H,W=A.shape[:2]; r=rgen(name); ppm=W/size[0]; rgb=s2l(A[...,:3]); m=A[...,3]; g=fbm(r,H,W,.12*ppm,6,.6); f=fbm(r,H,W,.004*ppm,4,.7); de=ndi.distance_transform_edt(np.pad(m>.5,1))[1:-1,1:-1].astype(f32)/ppm
    rgb=rgb*mix(np.ones(3,f32),hexl('d8c592')/hexl('e8e2d0'),np.clip(.5+.35*g,0,1)); segs=[]
    for _ in range(int(60*wear*max(.3,size[0]*size[1]*8))): p=np.array([r.random()*W,r.random()*H]); th=r.normal(0,.5)+(r.random()<.3)*1.57; L_=np.exp(r.normal(np.log(.03),.8))*ppm; segs.append((np.array([p,p+L_*np.array([np.cos(th),np.sin(th)])*.5+r.normal(0,2,2),p+L_*np.array([np.cos(th),np.sin(th)])]),r.uniform(.3,1.3),.3))
    s=lines(H,W,segs); rgb=mix(rgb,hexl('e9e6dc')*.8,s*.55); tear=sm(.0,.0012,de-.0045*np.clip(g*1.0+.5*f-1.05,0,2)*wear-.0002); 
    peel=sm(1.25,1.32,fbm(r,H,W,.07*ppm,5,.55)+.45*np.exp(-de/.015)*wear+f*.03); m2=m*tear*(1-peel*(1 if sticker else 0)); glue=m*(1-m2)*np.clip(.4+.3*g,0,.7); rgb=mix(rgb,hexl('f0ead9')*.85,np.exp(-((peel-.5)/.35)**2)*.8*peel*(1-peel)*4); d=np.clip(.12+.12*g+.18*np.exp(-de/.01),0,.6)*wear; rgb=mix(rgb,hexl('3a301e'),d); rgb=mix(rgb,hexl('8d7c58'),(glue>m2)*1.)
    a=np.maximum(m2,glue*.55); h=m2*.00022+blur(g,.01*ppm)*.00012*m2-s*.00005+np.exp(-de/.004)*.0004*np.clip(g,0,2)*m2; save(name,size,rgb,a,h=h,rough=np.clip(mix(.8,rough+.15*np.clip(g,-1,2)+d*.4+s*.2,m2),.1,1),na=a,ns=1.,**k)
def clock():
    w=.52; c=C(w,w,985); o=w/2; c.circ(o,o,o*.985,'23262b'); c.circ(o,o,o*.90,'f1eddc')
    for i in range(60):
        a=i*np.pi/30; L_=.032 if i%5==0 else .012; r0=o*.86; c.line(o+np.sin(a)*r0,o-np.cos(a)*r0,o+np.sin(a)*(r0-L_),o-np.cos(a)*(r0-L_),'16181b',.0085 if i%5==0 else .003,cap=False)
    for i in range(1,13): a=i*np.pi/6; c.text(str(i),o+np.sin(a)*o*.63,o-np.cos(a)*o*.63+.0165,F,.047,'16181b','c',wght=600)
    c.text('BRISSET & FILS',o,o+.075,F,.014,'3a3d42','c',ls=.002,wght=500); c.text('PARIS',o,o+.093,F,.010,'3a3d42','c',ls=.002,wght=500)
    for a,L_,ww in(((11+47/60)*np.pi/6,.115,.013),(47*np.pi/30,.175,.009)): c.line(o-np.sin(a)*.03,o+np.cos(a)*.03,o+np.sin(a)*L_,o-np.cos(a)*L_,'101113',ww)
    c.circ(o,o,.011,'101113'); enamel('clock_face',c,(w,w),dmg=.35,holes=False,gloss=.10,flange=.02)
BOLT=[(.10,-1),(-.62,.12),(-.06,.12),(-.28,1),(.62,-.22),(.08,-.22),(.42,-1)]
def tri(c,x,y,s,f='f2c21a',o='141414'): 
    q=[(x,y-s),(x+s*.95,y+s*.68),(x-s*.95,y+s*.68)]; c.poly(q,o,stroke=s*.22); c.poly(q,o); q=[(x,y-s*.80),(x+s*.77,y+s*.57),(x-s*.77,y+s*.57)]; c.poly(q,f)
def warn():
    w,h=.30,.42; c=C(w,h,1220); c.rect(0,0,w,h,'f1c01b',r=.01); c.rect(.008,.008,w-.016,h-.016,'151515',r=.006,stroke=.005); tri(c,.15,.145,.085); c.poly([(.15+x*.045,.155+y*.052) for x,y in BOLT],'141414'); c.text('DANGER',.15,.275,FC,.066,'151515','c',fit=.26); c.text('DE MORT',.15,.338,FC,.066,'151515','c',fit=.26); c.text('TROISIÈME RAIL — 750 V',.15,.375,F,.0185,'151515','c',wght=700); c.text('NE PAS DESCENDRE SUR LA VOIE',.15,.396,F,.0135,'151515','c',wght=600); enamel('warn_danger_mort',c,(w,h),dmg=1.1)
    w,h=.8,.2; c=C(w,h,1000); c.rect(0,0,w,h,'b8231c',r=.008); c.rect(.008,.008,w-.016,h-.016,WHITE,r=.005,stroke=.004); c.text('DANGER DE MORT',w/2,.112,FC,.105,WHITE,'c',ls=.003,fit=.7); c.text('PASSAGE INTERDIT AU PUBLIC AU-DELÀ DE CETTE LIMITE',w/2,.158,F,.023,WHITE,'c',wght=600); enamel('warn_danger_mort_1',c,(w,h),dmg=1.4)
    w,h=.28,.28; c=C(w,h,1140); c.rect(0,0,w,h,'b8231c',r=.008); c.circ(.14,.105,.07,WHITE,stroke=.008); [c.circ(.14,.105,q,WHITE,stroke=.006) for q in(.05,.033,.016)]; c.poly([(.205,.10),(.245,.13),(.245,.15),(.20,.125)],WHITE); c.text("ROBINET D'INCENDIE",.14,.215,FC,.028,WHITE,'c',fit=.24); c.text('ARMÉ N° 07',.14,.248,FC,.028,WHITE,'c'); enamel('sign_ria',c,(w,h),dmg=.9)
    w,h=.20,.30; c=C(w,h,1280); c.rect(0,0,w,h,'b8231c',r=.006); c.rect(.075,.06,.05,.13,WHITE,r=.012); c.rect(.09,.038,.02,.025,WHITE); c.line(.10,.045,.065,.055,WHITE,.008); c.line(.065,.055,.058,.12,WHITE,.007); c.text('EXTINCTEUR',.10,.235,FC,.032,WHITE,'c',fit=.18); c.text('À EAU PULVÉRISÉE — 6 L',.10,.262,F,.0135,WHITE,'c',wght=600); enamel('sign_extincteur',c,(w,h),dmg=.7)
    w,h=.5,.25; c=C(w,h,1024); c.rect(0,0,w,h,'0e7a45',r=.006); man(c,.12,.125,.095,WHITE); arrow(c,.25,.125,.045,180 if False else 0,WHITE); c.rect(.33,.045,.10,.16,WHITE); c.text('SORTIE',.38,.225,FC,.0,WHITE); man(c,.37,.13,.0,WHITE); c.text('ISSUE',.38,.118,FC,.034,'0e7a45','c'); c.text('SECOURS',.38,.155,FC,.029,'0e7a45','c',fit=.09); enamel('sign_secours',c,(w,h),dmg=.6)
    for k,(t,s,bg,fg) in enumerate((('ACCÈS INTERDIT AU PUBLIC','Tout contrevenant sera poursuivi',WHITE,'b8231c'),('CHEF DE STATION','Bureau — Renseignements — Objets trouvés',BLUE,WHITE),('CRACHER EST INTERDIT','Loi sur la santé publique',BLUE,WHITE),('TÉLÉPHONE D’ALARME','Tout abus sera puni','b8231c',WHITE),('NE PAS TRAVERSER LES VOIES','Empruntez le passage souterrain',WHITE,'151515'))):
        w,h=.6,.15; c=C(w,h,1067); c.rect(0,0,w,h,bg,r=.006); c.rect(.006,.006,w-.012,h-.012,fg,r=.004,stroke=.003); c.text(t,w/2,.080,F,.052,fg,'c',wght=700,fit=.54,ls=.001); c.text(s,w/2,.120,F,.022,fg,'c',wght=500,fit=.52); enamel('sign_notice'+(f'_{k}' if k else ''),c,(w,h),dmg=.7+.35*(k%3))
    for k,t in enumerate(('1','2')): 
        w=.24; c=C(w,w,1200); c.rect(0,0,w,w,BLUE,r=.008); c.text('VOIE',.12,.075,F,.052,WHITE,'c',wght=700); c.text(t,.12,.205,F,.155,WHITE,'c',wght=700); enamel('sign_voie'+(f'_{k}' if k else ''),c,(w,w),dmg=1.1)
def man(c,x,y,s,q):
    if s<=0: return
    c.circ(x+.18*s,y-.78*s,.17*s,q); w=.17*s
    for p in([(.08,-.5),(-.06,.02)],[(-.06,.02),(.30,.34),(.22,.86)],[(-.06,.02),(-.24,.44),(-.72,.52)],[(.08,-.48),(.46,-.22),(.70,-.36)],[(.06,-.48),(-.36,-.40),(-.50,-.06)]): c.poly([(x+a*s,y+b*s) for a,b in p],q,close=False,stroke=w)
    c.line(x+.06*s,y-.45*s,x-.04*s,y,q,.27*s)
def stickers():
    w=.18; c=C(w,w,1420); c.circ(.09,.09,.088,'f4f1e8'); c.circ(.09,.09,.078,'c2261f',stroke=.013); c.rect(.045,.083,.062,.014,'171717'); c.rect(.109,.083,.012,.014,'c9772a'); c.poly([(.118,.08),(.112,.066),(.122,.058),(.116,.046)],'171717',close=False,stroke=.004); c.line(.036,.036,.144,.144,'c2261f',.013); paper_like('sticker_nosmoking',c,(w,w))
    w,h=.16,.22; c=C(w,h,1450); c.rect(0,0,w,h,'f0bf1a',r=.01); tri(c,.08,.082,.055,'f4f1e8','c2261f'); c.rect(.099,.05,.004,.058,'171717')
    for i in range(4): c.rect(.050+.0*i,.066+i*.0105,.042-.004*abs(i-1),.0085,'171717',r=.004)
    c.rect(.040,.064,.022,.042,'171717',r=.006); c.text('ATTENTION',.08,.152,FC,.027,'171717','c'); c.text('À VOS MAINS',.08,.176,FC,.023,'171717','c'); c.text('Fermeture automatique',.08,.196,F,.0125,'171717','c',wght=600); paper_like('sticker_mains',c,(w,h))
    w,h=.34,.11; c=C(w,h,1130); c.rect(0,0,w,h,'f4f1e8',r=.006); c.rect(0,0,.10,h,'1f4f94',r=.006); c.circ(.05,.034,.0095,'f4f1e8'); c.line(.05,.05,.05,.075,'f4f1e8',.017); c.line(.05,.075,.072,.078,'f4f1e8',.012); c.line(.072,.078,.074,.098,'f4f1e8',.010); c.line(.030,.045,.030,.098,'f4f1e8',.005); c.text('Places réservées',.112,.038,F,.026,'1f4f94',wght=700); c.para('aux mutilés, invalides, femmes enceintes et personnes accompagnées d’enfants',.112,.060,.215,F,.0135,'20242c',1.2,wght=500); paper_like('sticker_places',c,(w,h))
    w,h=.42,.085; c=C(w,h,1067); c.rect(0,0,w,h,'f4f1e8',r=.004); c.text('Défense d’ouvrir les portes',.21,.036,F,.030,'b3261e','c',wght=700); c.text('avant l’arrêt complet du train',.21,.066,F,.025,'b3261e','c',wght=600); paper_like('sticker_portes',c,(w,h))
    w,h=.22,.07; c=C(w,h,1160); c.rect(0,0,w,h,'b3261e',r=.004); c.text('SIGNAL D’ALARME',.11,.034,FC,.029,'f4f1e8','c',fit=.2); c.text('Tirer la poignée — Tout abus sera puni',.11,.054,F,.0115,'f4f1e8','c',wght=600); paper_like('sticker_alarme',c,(w,h),wear=.6)
    w,h=.30,.14; c=C(w,h,1067); c.text('A 0147',.15,.105,'barlowcondensed-semibold',.12,'f0ecdf','c',ls=.004); paper_like('door_number',c,(w,h),wear=.6)
for f in(station,station_s,sortie,direction,bullet,linemap,clock,warn,stickers): JOBS[f.__name__]=(f,(),())
if __name__=='__main__': main('signs')
