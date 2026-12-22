from lib import *; from blood import run,drops,ntab,coalesce,edgefade
A_='ABCDEFG'
def photo(name,src,size,px,crop=None,tint=None,amul=1.,rough=None,k=1.,nk=1.,agam=1.):
    c=s2l(tex(src,'_Color.',px,crop)); a=tex(src,'Opacity',px,crop); a=a if a.ndim==2 else a[...,0]; n=tex(src,'NormalGL',px,crop)*2-1; n[...,:2]*=nk; n/=np.linalg.norm(n,axis=2,keepdims=True); ro=tex(src,'Roughness',px,crop); ro=ro if ro.ndim==2 else ro[...,0]
    if tint is not None: c=c*np.array(tint,f32)
    a=np.clip(a**agam*amul,0,1)*edgefade(a.shape,6); save(name,size,np.clip(c*k,0,1),a,n=n,rough=ro if rough is None else rough,na=a)
def photos():
    photo('leak_moss',   'Leaking001',(2.,1.),(1024,512)); photo('leak_moss_1','Leaking003',(2.,1.),(1024,512)); photo('leak_grime','Leaking005',(2.,1.),(1024,512),amul=1.2)
    photo('rust_run','Leaking006',(.28,1.12),(256,1024),tint=(.85,.62,.45)); photo('base_moss','Leaking007',(2.,.5),(1024,256)); photo('base_moss_1','Leaking008',(2.,.5),(1024,256)); photo('base_moss_2','Leaking009',(2.,.5),(1024,256))
    photo('leak_hole','Leaking010A',(.8,.8),(512,512)); photo('leak_hole_1','Leaking011B',(.8,.8),(512,512))
    photo('gum','ChewingGum001',(1.,1.),(1024,1024),crop=(0,0,1024,1024),k=.55); photo('gum_1','ChewingGum002',(1.,1.),(1024,1024),crop=(900,900,1024,1024),k=.35)
def warp(f,r,amp,cell): H,W=f.shape; x,y=np.meshgrid(np.arange(W,dtype=f32),np.arange(H,dtype=f32)); return cv2.remap(f,x+fbm(r,H,W,cell,4)*amp,y+fbm(r,H,W,cell,4)*amp,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
def puddle(k):
    r=rgen(f'pud{k}'); N=1024; S=[2.2,1.6,1.2,2.6,.9,1.8][k]; ppm=N/S; asp=[1,1.5,1.1,2.4,1,1.9][k]; H=int(N/asp)//8*8; x,y=grid(H,N,1.); X,Y=x/N*2,y/H*2; g=fbm(r,H,N,N*.28,7,.48); base=1.02-np.sqrt((X*1.12)**2+(Y*1.16)**2)**1.7+g*.30
    base=base*sm(1.,.88,np.maximum(np.abs(X),np.abs(Y)))-sm(.86,1.,np.maximum(np.abs(X),np.abs(Y)))*.5; lv=.42; dd=(base-lv)/.30
    fine=fbm(r,H,N,.03*ppm,5,.6); q=dd+fine*.045; water=sm(.0,.09,q); damp=sm(-.62,.02,q+fine*.10+.04*fbm(r,H,N,.012*ppm,4)); depth=np.clip(q,0,1.6)
    silt=mix(hexl('211d17'),hexl('3a3327'),np.clip(.5+.35*g,0,1)); rgb=mix(hexl('17140f'),silt,np.clip(1-depth,0,1)*.6)
    a=np.maximum(damp*.40*(1-water),water*(.50+.22*np.clip(depth,0,1))); men=np.exp(-((q-.03)/.05)**2)
    # floating dust film + specks near margins
    film_=np.clip(sm(.5,1.6,fbm(r,H,N,.10*ppm,6,.62))*sm(.0,.3,q)*(1-sm(.3,1.3,q))*.5,0,1); sp=(sm(2.6,3.2,fbm(r,H,N,.004*ppm,2,.5))*water)
    rgb=mix(rgb,hexl('6a6152'),np.clip(film_*.35+sp*.7,0,1)); ro=mix(.42,.018,water); ro=ro+film_*.16*water+sp*.4; hh=men*.0005*0+water*0
    n=normal_from_h(blur(water,3)*.0011+sp*.0004,ppm); save('puddle'+(f'_{k}' if k else ''),(S,S*H/N),rgb,a,n=n,rough=ro,na=np.maximum(water,damp*.72),ss=1 if k not in(4,) else 2)
def damp(k):
    r=rgen(f'dmp{k}'); W,H=[(768,768),(1024,512)][k]; S=[1.8,2.4][k]; ppm=W/S; x,y=grid(H,W,1.); X,Y=x/W*2,y/H*2; g=fbm(r,H,W,W*.3,7,.5); q=1-np.sqrt(X**2+Y**2)**1.5*1.15+g*.34-.3; q*=1; ed=sm(1.,.8,np.maximum(np.abs(X),np.abs(Y))); inn=sm(0,.25,q)*ed; rings=np.zeros_like(q)
    for l,w,o in((.02,.035,1.),(.22,.03,.55),(.5,.04,.4)): rings=np.maximum(rings,np.exp(-((q-l+.02*fbm(r,H,W,20,3))/w)**2)*o*ed)
    rgb=mix(hexl('2c251a'),hexl('5d4a2b'),np.clip(rings,0,1)); salt=sm(.6,1.9,fbm(r,H,W,14,5,.7))*np.exp(-((q+.06)/.10)**2)*ed; rgb=mix(rgb,hexl('d8d2c2'),salt); a=np.maximum(inn*(.34+.09*g),np.maximum(rings*.5,salt*.75)); save('damp'+(f'_{k}' if k else ''),(S,S*H/W),rgb,a,h=salt*.0008,rough=mix(.42,.95,np.clip(salt+rings*.4,0,1)),na=np.maximum(inn*.6,salt))
def soot(k):
    r=rgen(f'soot{k}'); W,H=[(1024,1024),(1024,768),(1024,512)][k]; S=[2.6,2.4,3.][k]; ppm=W/S; x,y=grid(H,W,1.); X,Y=x/W*2,y/H*2
    if k==0: t=(1-Y)/2; w=.18+.62*t; d=np.exp(-(X/w)**2*1.6)*sm(-.02,.12,1-t)*0+np.exp(-(X/w)**2*1.6)*sm(1.,.86,np.abs(Y))*np.clip(1.15-.75*t,0,1) # plume rising from bottom
    elif k==1: d=np.exp(-(X**2+Y**2)*2.6)
    else: d=sm(1,.55,np.abs(X))*np.exp(-((Y+1)/.95)**2*1.4)
    d=warp(d.astype(f32),r,W*.035,W*.22); g=fbm(r,H,W,W*.16,7,.55); ed=sm(1.,.82,np.maximum(np.abs(X),np.abs(Y) if k!=2 else np.where(Y<0,0,Y))); a=np.clip(d*1.15+g*.13*np.sqrt(np.clip(d,0,1))-.05,0,.96)*ed; st=fbm(r,H,W,26,5,.6); a=np.clip(a*(1+.10*st),0,.96)
    a=a*.80; rgb=mix(hexl('14120f'),hexl('352d23'),np.clip(.5-.5*a+.15*g,0,1)); save('soot'+(f'_{k}' if k else ''),(S,S*H/W),rgb,a,rough=.96,na=a*.75)
def scorch(k):
    r=rgen(f'sc{k}'); N=1024; S=[1.8,1.2,2.6][k]; ppm=N/S; x,y=grid(N,N,1.); rr=np.hypot(x,y)/N*2; th=np.arctan2(y,x); an=ang_noise(r,th,7,4,.55); g=fbm(r,N,N,N*.12,7,.58); f=fbm(r,N,N,.012*ppm,5,.65); q=np.maximum(rr*(1-.15*an*sm(.1,.7,rr))+g*.085,0); blk=np.exp(-(q/.42)**2.2)+.42*np.exp(-(q/.78)**3)*np.clip(.6+.5*an,0,1.4); a=np.clip(blk*(1+.12*f),0,.97)*sm(1,.86,rr)
    ash=sm(.20,.06,q)*np.clip(.5+.5*f,0,1); rgb=mix(hexl('0b0a09'),hexl('37291c'),np.clip(q*1.2-.25,0,1)*.8); rgb=mix(rgb,hexl('6a645b'),ash*.45); h=(-np.exp(-(q/.16)**2)*.006+f*.0006*sm(.55,.1,q)); save('scorch'+(f'_{k}' if k else ''),(S,S),rgb,a,h=h,rough=mix(.95,.8,ash),na=a*sm(.8,.3,q)+a*.4*(1-sm(.8,.3,q)))
def lime(k):
    r=rgen(f'lime{k}'); W,H=[(1024,1536),(1536,1024),(512,1536)][k]; Sh=[1.8,1.1,1.6][k]; ppm=H/Sh; x,y=grid(H,W,1.); v=y/H+.5; u=x/W*2; T=np.zeros((H,W),f32); n=[46,80,16][k]
    ln=.020*H if k!=2 else 0
    for _ in range(n): x0=r.uniform(.12,.88)*W if k!=2 else W/2+r.normal(0,W*.10); run(T,x0,H*r.uniform(.015,.05),np.exp(r.normal(np.log(.006),.6))*ppm,H*min(.93,np.exp(r.normal(np.log(.38),.55))),r.uniform(.4,1.2),int(r.integers(1,1e6)),ppm)
    T=cv2.GaussianBlur(T,(0,0),2.2,sigmaY=9); br=fbm(r,H,W,.05*ppm,5,.6,(.45,2.5)); wide=np.exp(-v*3.4)*np.clip(.55+.5*br,0,1)*sm(1,.72,np.abs(u))*sm(.0,.03,v+.012*fbm(r,H,W,30,3)); f=np.clip(T*.8+wide*.95,0,1.6); por=fbm(r,H,W,.006*ppm,5,.7); f=f*np.clip(.86+.26*por,.2,1.3)
    a=np.clip(sm(.05,.75,f)*.95,0,1)*edgefade((H,W),8); rip=np.sin(v*H/ppm*2*np.pi/.0085+fbm(r,H,W,.05*ppm,3)*2.2)*.5+.5; h=blur(f,1.5)*.0042+por*.00035*f+rip*.0006*sm(.4,1.,f)
    rgb=mix(hexl('75674a'),hexl('d9d2c0'),np.clip(sm(.18,.85,f)+.15*por,0,1)); rgb=mix(rgb,hexl('9a7646'),np.clip(sm(.5,1.8,fbm(r,H,W,.09*ppm,5,.6,(.5,2.5)))*.5,0,1)); rgb=mix(rgb,hexl('4a5238'),np.clip(sm(1.,2.2,fbm(r,H,W,.05*ppm,5,.6,(.6,2))),0,1)*.55)
    wetc=sm(.45,1.0,f)*np.clip(.5+.4*br,0,1); save('limescale'+(f'_{k}' if k else ''),(W/ppm,Sh),rgb,a,h=h,rough=mix(.72,.20,wetc),na=a,ss=2)
def wet(k):
    r=rgen(f'wet{k}'); W,H=[(1024,2048),(768,2048),(1536,2048)][k]; Sh=2.2; ppm=H/Sh; T=np.zeros((H,W),f32); n=[26,10,50][k]
    for _ in range(n): run(T,r.uniform(.1,.9)*W,-2+H*r.uniform(0,.03),np.exp(r.normal(np.log(.0075),.55))*ppm,H*r.uniform(.45,1.05),r.uniform(.5,1.2),int(r.integers(1,1e6)),ppm)
    x,y=grid(H,W,1.); v=y/H+.5; u=x/W*2; br=fbm(r,H,W,.09*ppm,5,.6,(.5,3.2)); sheet=np.clip(np.exp(-v*1.1)*(.62+.55*br),0,1)*sm(1,.7,np.abs(u))*sm(1,.72,v); f=np.maximum(np.clip(T,0,1),sheet*.75)*sm(1.,.9,v)*sm(1,.9,np.abs(u)); a=f*.40; rgb=mix(hexl('1c1a14'),hexl('39301f'),np.clip(.5+.4*br,0,1)); h=blur(T,2.2)*.0009
    save('wet_streak'+(f'_{k}' if k else ''),(W/ppm,Sh),rgb,a,h=h,rough=.06+.10*(1-f),na=np.clip(f*1.1,0,.95),ss=2)
def rust(k):
    r=rgen(f'rst{k}'); W,H=[(1024,1536),(512,1536),(1536,1024)][k]; Sh=[1.2,1.4,.8][k]; ppm=H/Sh; T=np.zeros((H,W),f32); n=[30,12,70][k]; x,y=grid(H,W,1.); v=y/H+.5; u=x/W*2
    for _ in range(n): run(T,W/2+r.normal(0,W*[.12,.08,.2][k]) if k<2 else r.uniform(.08,.92)*W,H*r.uniform(.02,.05),np.exp(r.normal(np.log(.0045),.7))*ppm,H*min(.94,np.exp(r.normal(np.log(.4),.6))),r.uniform(.3,1.1),int(r.integers(1,1e6)),ppm)
    T=cv2.GaussianBlur(T,(0,0),3,sigmaY=14); br=fbm(r,H,W,.03*ppm,6,.65,(.5,4.)); por=fbm(r,H,W,.004*ppm,4,.7); f=np.clip(T*(.75+.35*br)+np.exp(-v*6)*np.clip(.5+.5*br,0,1)*sm(.9,.35,np.abs(u))*.6*sm(0,.04,v),0,1.3); a=np.clip(f*.88*(1+.14*por),0,.95)*edgefade((H,W),8); rgb=mix(hexl('8a5a2b'),hexl('4a2410'),np.clip(f*.9+.18*por,0,1)); rgb=mix(rgb,hexl('b4702a'),np.clip(sm(.6,1.8,fbm(r,H,W,.02*ppm,5,.6,(.6,3))),0,1)*.5); save('rust_streak'+(f'_{k}' if k else ''),(W/ppm,Sh),rgb,a,h=f*.0004+por*.00006,rough=.82,na=a*.8,ss=2)
def mould(k):
    r=rgen(f'mld{k}'); W,H=[(1024,1024),(1536,768)][k]; S=[1.1,1.8][k]; ppm=W/S; m=np.zeros((H,W),f32); g=fbm(r,H,W,W*.25,4,.5); x,y=grid(H,W,1.); X,Y=x/W*2,y/H*2; pr=np.clip(sm(-.3,1.1,g+.8-1.5*(X**2+Y**2)),0,1); n=2600
    for _ in range(n):
        cx,cy=int(r.random()*W),int(r.random()*H)
        if r.random()>pr[cy,cx]**1.5: continue
        R=np.exp(r.normal(np.log(.0065),.6))*ppm; R=min(R,.03*ppm); i=int(R*1.5+2); y0,y1,x0,x1=max(0,cy-i),min(H,cy+i),max(0,cx-i),min(W,cx+i); yy,xx=np.mgrid[y0:y1,x0:x1]; d=np.hypot(xx-cx,yy-cy)/R; v=np.exp(-d**2*1.6)*(.55+.45*np.exp(-((d-.75)/.2)**2))*r.uniform(.3,1.); m[y0:y1,x0:x1]=np.maximum(m[y0:y1,x0:x1],v)
    f=fbm(r,H,W,.004*ppm,4,.75); m=np.clip(m*(.8+.35*f)+pr*.12,0,1)*edgefade((H,W),30); rgb=mix(hexl('3c4132'),hexl('13150f'),np.clip(m*1.2,0,1)); save('mould'+(f'_{k}' if k else ''),(S,S*H/W),rgb,m*.92,h=m*.0006,rough=.93,na=m*.8,ss=2)
def oil(k):
    r=rgen(f'oil{k}'); N=1024; S=[1.2,.8][k]; ppm=N/S; x,y=grid(N,N,1.); X,Y=x/N*2,y/N*2; g=fbm(r,N,N,N*.25,6,.5); q=.62-np.sqrt(X**2+Y**2)+g*.13; m=sm(0,.02,q); hal=sm(-.25,.02,q)*.4; D=np.c_[N/2+r.normal(0,N*.21,60),N/2+r.normal(0,N*.21,60),np.exp(r.normal(np.log(.006),.6,60))*ppm,r.random(60)*6,r.uniform(1,1.3,60),r.uniform(.6,1.2,60),0*r.random(60),r.integers(0,64,60)]; T=np.zeros((N,N),f32); drops(T,D,ntab(r)); m=np.maximum(m,sm(.1,.5,T)); a=np.maximum(m*(.80+.05*g),hal*(1-m))*sm(1,.9,np.maximum(np.abs(X),np.abs(Y))); rgb=mix(hexl('0b0906'),hexl('1d160d'),np.clip(.4+.4*g,0,1)); save('oil'+(f'_{k}' if k else ''),(S,S),rgb,a,h=blur(m,2)*.0006,rough=mix(.75,.13+.08*np.clip(g,0,1),m),na=np.maximum(m*.9,hal),ss=2)
def crack(k):
    r=rgen(f'crk{k}'); W,H=[(1536,2048),(2048,1536),(2048,2048),(2048,1024)][k]; S=[1.2,1.6,1.8,2.][k]; ppm=W/S; segs=[]; fl=k>=2
    def walk(p,th,l,w,dp):
        pts=[p]; t=0; th0=th
        while t<l:
            s=.007*ppm*r.uniform(.5,2); th+=r.normal(0,.42); th=th0+(th-th0)*.82; p=p+s*np.array([np.cos(th),np.sin(th)]); pts.append(p); t+=s
            if dp<3 and r.random()<.045: walk(p,th+r.choice([-1,1])*r.uniform(.5,1.2),(l-t)*r.uniform(.25,.75),w*.62,dp+1)
        segs.append((np.array(pts),w,max(.5,w*.25)))
    if k==0: walk(np.array([W*.45,H*.03]),1.55,H*.92,7,0)
    elif k==1: walk(np.array([W*.04,H*.3]),.12,W*.9,6,0); walk(np.array([W*.5,H*.32]),1.4,H*.6,4,1)
    else:
        c=np.array([W*.5,H*.5]); n=6 if k==2 else 4
        for q in range(n): walk(c+r.normal(0,8,2),q/n*6.28+r.normal(0,.3),W*r.uniform(.3,.46)*(H/W if abs(np.sin(q/n*6.28))>.6 else 1),7,0)
    c=lines(H,W,segs); wob=fbm(r,H,W,.012*ppm,5,.6); sp=np.zeros_like(c)
    # spalled plaster chips along the crack
    near=blur((c>.3).astype(f32),.012*ppm); chip=sm(.03,.06,near*(1+.9*fbm(r,H,W,.03*ppm,4,.55))-.035)*(1-fl*.5); h=-c*.0028-chip*.0016+wob*.00022*chip+blur(chip,3)*0; hal=np.clip(near*2.2,0,1)*.30; rgb=mix(hexl('2a251e'),mix(hexl('a69a86'),hexl('7a705f'),np.clip(.5+.4*wob,0,1)) if not fl else hexl('6e675c'),chip); rgb=mix(rgb,hexl('0d0b09'),c); a=np.maximum(np.maximum(c*.96,chip*.95),hal*(1-chip)); ao=ao_from_h(h,ppm,.004,1.)
    save('crack'+(f'_{k}' if k else ''),(S,S*H/W),rgb*(.4+.6*ao[...,None]),a,h=h,ao=ao,rough=.92,na=np.maximum(c,chip),ss=2)
def missing(k):
    """patches of lost faience: tile-grid-shaped hole showing mortar combing, brick or bisque stubs"""
    r=rgen(f'mis{k}'); tw,th=.15,.075; nx,ny=[(7,10),(9,8),(5,8),(12,14)][k]; Sx,Sy=nx*tw,ny*th; ppm=[1000,900,1100,640][k]*1.6; W,H=int(Sx*ppm)//8*8,int(Sy*ppm)//8*8; y,x=np.mgrid[0:H,0:W].astype(f32); x/=ppm;y/=ppm; ro_=np.floor(y/th).astype(int); xo=x+(ro_%2)*tw/2; co=np.floor(xo/tw).astype(int); fx=np.minimum(xo%tw,tw-xo%tw); fy=np.minimum(y%th,th-y%th); d=np.minimum(fx,fy)
    st=np.zeros((ny+1,nx+2),int); g=r.normal(0,.22,(ny+1,nx+2))
    for j in range(ny+1):
        for i in range(nx+2): q=np.hypot((i+.5-(j%2)*.5-nx/2)/(nx/2),(j+.5-ny/2)/(ny/2))+g[j,i]; st[j,i]=1 if q<.72 else (2 if q<.95 and r.random()<.75 else (3 if q<1.02 and r.random()<.8 else 0)) # 1 gone,2 broken tile,3 cracked/chipped
    st[-1]=0; s=st[np.clip(ro_,0,ny),np.clip(co,0,nx+1)]; rn=r.random((ny+1,nx+2)); an=r.random((ny+1,nx+2))*6.28; R_,A_2=rn[np.clip(ro_,0,ny),np.clip(co,0,nx+1)],an[np.clip(ro_,0,ny),np.clip(co,0,nx+1)]
    lx,ly=(xo%tw-tw/2),(y%th-th/2); nz=fbm(r,H,W,.015*ppm,6,.6); nf=fbm(r,H,W,.004*ppm,4,.7); cut=lx*np.cos(A_2)+ly*np.sin(A_2)*1.4+nz*.0025+(R_-.5)*.05
    border=(x<tw*.45)|(x>Sx-tw*.45)|(y<th*.9)|(y>Sy-th*.9)
    gone=((s==1)|((s==2)&(cut>0)))&~border; gs=sm(.42,.58,blur(gone.astype(f32),1.)); eds=np.exp(-np.maximum(ndi.distance_transform_edt(~gone)/ppm-0,0)/.0016)*(~gone)
    chipm=((s==3)&(np.hypot(lx-np.sign(np.cos(A_2))*tw/2,ly-np.sign(np.sin(A_2))*th/2)<.018+.02*R_+nz*.002)&~border); 
    comb=np.sin((x*.25+y+nz*.0015)*2*np.pi/.009)*.5+.5; bed=nz*.0012+nf*.0005+comb*.0011*sm(-.4,.8,fbm(r,H,W,.09*ppm,3)); depth=-.0095
    brick=sm(.25,.5,fbm(r,H,W,.22*ppm,5,.5)+(-.1 if k!=1 else .5)); bw,bh=.22,.065; by=np.floor(y/bh); bx=x+(by%2)*bw/2; bd=np.minimum(np.minimum(bx%bw,bw-bx%bw),np.minimum(y%bh,bh-y%bh)); joint=sm(.007,.004,bd+nz*.0012); bh_=-.022-.005*joint+nf*.0006+nz*.0008
    hh=mix(depth+bed,bh_,brick); h=hh*gs-chipm*.0014-eds*.0005; mort=mix(hexl('9b9283'),hexl('6f675a'),np.clip(.5+.32*nz+.2*nf,0,1)); mort=mix(mort,hexl('c4bcab'),comb*.18); bk=mix(hexl('7d4630'),hexl('54301f'),np.clip(.5+.35*nz,0,1))*(.75+.5*r.random(4000)[(by*37+np.floor(bx/bw)).astype(int)%4000][...,None]); bk=mix(bk,hexl('8d8472'),joint); rgb=mix(mort,bk,brick); rgb=mix(rgb,hexl('2a251d'),np.clip(sm(.6,1.9,fbm(r,H,W,.12*ppm,5,.6)),0,1)*.55)
    ao=ao_from_h(blur(h,1.2),ppm,.010,.55); bisq=mix(hexl('c2a582'),hexl('97795a'),np.clip(.5+.35*nf,0,1)); rgb=mix(rgb,bisq,np.clip(chipm+eds*1.2,0,1)); a=np.maximum(np.maximum(gs,chipm),np.clip(eds*1.3,0,1)); dirt=np.exp(-np.maximum(ndi.distance_transform_edt(~gone)/ppm,0)/.02)*np.clip(.5+.4*nz,0,1)*.45*(1-a); rgb=mix(rgb,hexl('3a3226'),(dirt>0)*(1-np.clip(a*20,0,1))); 
    save('tiles_missing'+(f'_{k}' if k else ''),(W/ppm,H/ppm),rgb*(.35+.65*ao[...,None])*1.1,np.maximum(a,dirt),h=h,ao=ao,rough=.94,na=a,ss=2)
def dust(k):
    r=rgen(f'dst{k}'); W,H=[(1024,512),(1024,1024),(1024,384)][k]; S=[1.6,1.3,2.][k]; ppm=W/S; src=['rough_plaster_broken','concrete_wall_007','rough_plaster_broken'][k]; x,y=grid(H,W,1.); X,Y=x/W*2,y/H*2; g=fbm(r,H,W,W*.2,7,.58); base=(1-np.sqrt((X*1.05)**2+(Y*1.05)**2)**1.6 if k==1 else sm(1.,.55,np.abs(X))*np.clip((Y+1)/2*1.25,0,1)-.1)+g*.17; f=fbm(r,H,W,.02*ppm,6,.7)
    m=sm(.12,.75,base+f*.05); pts=r.random((5200,2))*[W,H]; i,d1,d2=voronoi(r,H,W,pts); sz=np.exp(r.normal(np.log(.0034),.62,5200))*ppm; sz=np.minimum(sz,.02*ppm); on=(r.random(5200)<np.clip(base[np.clip(pts[:,1].astype(int),0,H-1),np.clip(pts[:,0].astype(int),0,W-1)]*.55,0,.5)); y_,x_=np.mgrid[0:H,0:W]; th=np.arctan2(y_-pts[i,1],x_-pts[i,0]); pol=1+.22*np.cos(th*3+i)+.15*np.cos(th*5+i*2.3); q=d1*pol/sz[i]; peb=sm(1.,.86,q)*on[i]; hh=m*.006*np.clip(base,0,1.2)+peb*np.sqrt(np.clip(1-q*q*.8,0,1))*sz[i]/ppm*.75+f*.0004; col=mix(hexl('8d8371'),hexl('6a6152'),np.clip(.5+.4*f,0,1)); pc=np.array([hexl(c) for c in('8f8675','a89e8b','7d7466','7a5a48','978d7a','665f54')])[r.integers(0,6,5200)][i]; sh=blur(peb,.004*ppm); col=mix(col*(1-.5*np.clip(sh-peb,0,1))[...,None],pc,peb); a=np.maximum(m*np.clip(.70+.2*f,0,.95),peb)*edgefade((H,W),12)*(sm(1.,.9,Y+.03*g) if k!=1 else 1); save('dust_pile'+(f'_{k}' if k else ''),(S,S*H/W),col,a,h=hh,rough=.95,ao=1-.5*np.clip(sh-peb,0,1),na=a)
def leaves(k):
    r=rgen(f'lvs{k}'); N=1024; S=[1.1,1.5,.8][k]; ppm=N/S; rgb=np.zeros((N,N,3),f32); a=np.zeros((N,N),f32); n=np.zeros((N,N,3),f32); n[...,2]=1; hs=np.zeros((N,N),f32); L=[]
    for src in('LeafSet005','LeafSet010','LeafSet024'):
        c,o,nn=tex(src,'_Color.'),tex(src,'Opacity'),tex(src,'NormalGL')*2-1; o=o if o.ndim==2 else o[...,0]; lb,m=ndi.label(o>.5)
        for sl in ndi.find_objects(lb):
            if (sl[0].stop-sl[0].start)*(sl[1].stop-sl[1].start)>40000: L.append((s2l(c[sl]),o[sl],nn[sl]))
    m=[46,70,18][k]
    for _ in range(m):
        c,o,nn=L[r.integers(len(L))]; sz=r.uniform(.055,.11)*ppm; s=sz/max(o.shape); cx,cy=N/2+r.normal(0,N*.19),N/2+r.normal(0,N*.19); th=r.random()*6.28; ca,sa=np.cos(th)*s,np.sin(th)*s; M=np.array([[ca,sa,0],[-sa,ca,0]]); M[:,2]=[cx,cy]-M[:,:2]@np.array([o.shape[1]/2,o.shape[0]/2]); wp=lambda q:cv2.warpAffine(cv2.GaussianBlur(q,(0,0),max(.01,.35/s)),M,(N,N),flags=cv2.INTER_LINEAR)
        oo=wp(o); lum=wp(c).mean(2,keepdims=True); t=r.random(); pal=mix(hexl('6b4a22'),hexl('33230f'),t) if r.random()<.75 else mix(hexl('70551f'),hexl('4c3f1b'),t); cc=lum/.13*pal*.9; cc*=(1-.5*np.clip(fbm(r,N,N,40,4)-.5,0,1))[...,None]; sh=blur(oo,.004*ppm); rgb=rgb*(1-.55*np.clip(sh-oo,0,1))[...,None]; a=np.maximum(a,np.clip(sh-oo,0,1)*.45); rgb=mix(rgb,cc,oo); a=np.maximum(a,oo); q=wp(nn); q=np.dstack([ca/s*q[...,0]-sa/s*q[...,1],sa/s*q[...,0]+ca/s*q[...,1],np.maximum(q[...,2],.2)]); n=mix(n,q,oo)
    save('leaves'+(f'_{k}' if k else ''),(S,S),rgb,a*edgefade((N,N),10),n=n/np.linalg.norm(n,axis=2,keepdims=True),rough=.38+.2*np.clip(fbm(r,N,N,120,4),0,1),na=a)
def scuff(k):
    r=rgen(f'scf{k}'); W,H=1024,[512,1024][k]; S=[1.8,1.4][k]; ppm=W/S; x,y=grid(H,W,1.); X,Y=x/W*2,y/H*2; g=fbm(r,H,W,W*.22,7,.6); segs=[]
    for _ in range(90): p=np.array([r.random()*W,r.random()*H]); th=r.normal(0,.5) if k==0 else r.random()*6.28; pts=[p]; [pts.append(pts[-1]+np.array([np.cos(th+j*r.normal(0,.05)),np.sin(th+j*r.normal(0,.05))])*ppm*.02) for j in range(r.integers(2,12))]; segs.append((np.array(pts),r.uniform(.7,3),.5))
    s=blur(lines(H,W,segs),1.)*np.clip(.6+.5*fbm(r,H,W,30,4),0,1); ed=sm(1,.6,np.abs(X))*sm(1,.6,np.abs(Y)); f=fbm(r,H,W,8,4,.7); d=np.clip(.30+.22*g+.07*f,0,.75)*ed; a=np.maximum(d,s*.55*ed); rgb=mix(hexl('2d271e'),hexl('14110d'),s); save('grime_scuff'+(f'_{k}' if k else ''),(S,S*H/W),rgb,a,rough=mix(.78,.6,s),na=a*.9)
def corner(k):
    """grime gradient hugging an edge (bottom of the decal = floor/wall junction)"""
    r=rgen(f'cor{k}'); W,H=1024,[256,384][k]; S=[2.4,2.0][k]; ppm=W/S; x,y=grid(H,W,1.); v=.5-y/H; u=np.abs(x/W*2); g=fbm(r,H,W,.35*ppm,7,.58); f=fbm(r,H,W,.012*ppm,4,.7); st=fbm(r,H,W,.03*ppm,4,.6,(.6,5)); q=np.exp(-v*3.1*(1-.25*g))*(1+.16*f+.14*st)*sm(1,.8,u)*sm(1.,.75,v)*sm(0,.02,v+.02); a=np.clip(q*[.86,.78][k],0,.95); rgb=mix(hexl('1a1610'),hexl('3f3626'),np.clip(v*1.4+.15*g,0,1)); save('grime_edge'+(f'_{k}' if k else ''),(S,S*H/W),rgb,a,rough=.88,na=a*.8,h=f*.0002*a)
for f,n in((puddle,6),(damp,2),(soot,3),(scorch,3),(lime,3),(wet,3),(rust,3),(mould,2),(oil,2),(crack,4),(missing,4),(dust,3),(leaves,3),(scuff,2),(corner,2)):
    for k in range(n): g=(lambda f,k:lambda:f(k))(f,k); g.__name__=f'{f.__name__}{k}'; globals()[g.__name__]=g; JOBS[g.__name__]=(g,(),())
def tactile(k):
    """podotactile strip: staggered domes in cream resin, worn through, dirt between the domes, chunks missing"""
    r=rgen(f'tac{k}'); W,H=2048,432; S=2.; ppm=W/S; Y,X=np.mgrid[0:H,0:W].astype(f32)/ppm; HH=H/ppm; p=.0525
    row=np.floor(Y/p+.5); xo=X-(row%2)*p/2; cx=np.round(xo/p); d=np.hypot(xo-cx*p,Y-row*p); inside=(row>0)&(row*p<HH-.02); idx=(cx.astype(int)*31+row.astype(int)*977)%4096; wr=r.random(4096).astype(f32)[idx]
    g=fbm(r,H,W,.35*ppm,6,.55); f=fbm(r,H,W,.012*ppm,5,.68); lane=np.clip(.5+.55*g,0,1.2); gone=(wr<.05+.12*(g>.9))&inside
    dome=np.sqrt(np.clip(1-(d/.0132)**2,0,1))*np.clip(1-lane*.45*(.5+wr),.25,1)*inside*(~gone); dome=blur(dome.astype(f32),1.2)
    ed=np.minimum(np.minimum(Y,HH-Y),9.); joint=np.minimum(np.abs((X+.21)%.42-.21),9.); brk=np.minimum(ed,.02)-.010-.012*np.clip(fbm(r,H,W,.10*ppm,6,.62)-.7,0,2)*1.6; brk=np.minimum(brk,joint-.0012-.010*np.clip(fbm(r,H,W,.05*ppm,5,.6)-1.0,0,2)); hole=(1.75-fbm(r,H,W,.16*ppm,6,.6))*.02; a=sm(-.0006,.0008,np.minimum(brk,hole)+f*.0006)
    dirt=np.clip(.42+.28*g+.16*f+.45*np.exp(-((d-.0150)/.0035)**2)*inside-.55*dome+.3*np.exp(-joint/.006),0,1); rub=sm(.35,.95,dome)*np.clip(lane,0,1); rgb=mix(hexl('b7a77c'),hexl('8d7f5f'),np.clip(.5+.4*g,0,1)); rgb=mix(rgb,hexl('2a251c'),dirt*.86); rgb=mix(rgb,hexl('6f6a60'),rub*.75); rgb=mix(rgb,hexl('4d4740'),(gone&(d<.0125))*.8)
    st=np.clip(sm(1.2,1.9,fbm(r,H,W,.05*ppm,4,.55)),0,1); rgb=mix(rgb,hexl('15120e'),st*.6); h=dome*.0048+a*.0022+f*.00012-(gone&(d<.012))*.0008
    save('tactile_wear'+(f'_{k}' if k else ''),(S,HH),rgb,a*.98,h=blur(h.astype(f32),.8),rough=np.clip(.82-.38*rub+.06*f,.25,1),na=a)
JOBS['tactile0']=((lambda:tactile(0)),(),()); JOBS['tactile1']=((lambda:tactile(1)),(),()); tactile0=JOBS['tactile0'][0]; tactile1=JOBS['tactile1'][0]
JOBS['photos']=(photos,(),())
if __name__=='__main__': main('grime')
