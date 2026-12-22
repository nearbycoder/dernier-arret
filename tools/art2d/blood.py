"""Blood: droplet flight + impact-angle ellipses, gravity runs, contact smears. Colour from Beer-Lambert film thickness."""
from lib import *
KR,KG,KB=1.15,7.0,8.6
def film(T,dry=0.,bgref=.30,g=None):
    """thickness (arb. ~0..4) -> albedo, alpha. dry 0..1 shifts to brown matte"""
    kr,kg,kb=KR*(1+1.1*dry),KG*(1-.45*dry),KB*(1+.1*dry); t=[np.exp(-k*np.maximum(T,0)) for k in(kr,kg,kb)]
    a=1-np.minimum(t[1],t[2]); sc=mix(np.array([.040,.0022,.0018],f32),np.array([.032,.0105,.0060],f32),dry)
    rgb=np.dstack([np.clip((t[i]-(1-a))*bgref/np.maximum(a,1e-3),0,1) for i in range(3)])+sc
    if g is not None: rgb=rgb*(1+.12*np.clip(g,-2,2))[...,None]
    return rgb.astype(f32),a.astype(f32)
@nb.njit(cache=True,fastmath=True)
def drops(T,D,A):
    """D rows: x,y,b(semi-minor px),ang(direction of travel),el(length ratio),t(thickness),tail(len/b),seedidx. A: noise table (k,32)"""
    H,W=T.shape
    for q in range(D.shape[0]):
        x0,y0,b,an,el,t,tail,sd=D[q]; ca,sa=np.cos(an),np.sin(an); aL=b*el; ext=aL+b*tail+3+b*.6; sd=int(sd)
        for y in range(max(0,int(y0-ext)),min(H,int(y0+ext)+1)):
            for x in range(max(0,int(x0-ext)),min(W,int(x0+ext)+1)):
                dx,dy=x-x0,y-y0; u=dx*ca+dy*sa; v=-dx*sa+dy*ca; th=np.arctan2(v,u/el); w=(th/6.2831853%1.)*32; j=int(w); f=w-j; f=f*f*(3-2*f); nz=A[sd,j%32]*(1-f)+A[sd,(j+1)%32]*f
                r=np.sqrt((u/aL)**2+(v/b)**2); amp=min(.15,b/160.); rb=1+(nz*.6+.9*max(0.,nz-.35))*amp; e=(rb-r)*b
                cov=min(1.,max(0.,e+.5)); val=0.
                if cov>0:
                    s=min(1.,r/rb); val=cov*t*(.55+.45*np.sqrt(max(0.,1-s*s))+.35*np.exp(-((s-.9)/.09)**2)*min(1.,b/6.))
                if tail>0 and u>0:
                    L=aL+b*tail; s=u/L
                    if s<1.: 
                        wd=b*.62*(1-s)**1.25+.25; wob=v-b*.12*np.sin(s*7+sd); c=min(1.,max(0.,wd-abs(wob)+.5)); val=max(val,c*t*.62*(1-.4*s))
                    dl=np.sqrt((u-L*1.02)**2+v*v); rd=b*.16
                    if rd>.35: c=min(1.,max(0.,rd-dl+.5)); val=max(val,c*t*.7)
                if val>T[y,x]: T[y,x]=val+.18*T[y,x] if T[y,x]>.05 else val
@nb.njit(cache=True,fastmath=True)
def run(T,x,y,w,L,t,sd,ppm):
    """gravity run: wandering rivulet with bead at the end"""
    np.random.seed(sd); H,W=T.shape; vx=0.; n=int(L); xs=x
    for i in range(n):
        s=i/max(1,n-1); vx=vx*.94+np.random.normal(0,.055); xs+=vx*.35
        ww=w*(1-.42*s)*(1+.10*np.sin(i*.03+sd)); 
        if s>1-w*2.6/max(n,1): q=(s-(1-w*2.6/n))/(w*2.6/n); ww=w*(.62+.62*np.sqrt(max(0.,1-(2*q-1)**2))) if q>.5 else w*(.58+.66*q)
        yy=int(y+i)
        if yy>=H-2: break
        for xx in range(max(0,int(xs-ww-2)),min(W,int(xs+ww+3))):
            d=abs(xx-xs)/ww; c=min(1.,max(0.,(1-d)*ww+.5))
            if c>0:
                v=c*t*(.42+.35*s*s+.35*np.exp(-((d-.85)/.16)**2)+(.5*max(0.,s-.93)/.07)*(1-d*d*.6)); 
                if v>T[yy,xx]: T[yy,xx]=v
def coalesce(T,s=5,k=.5):
    m=blur((T>.12).astype(f32),s); c=sm(k-.10,k+.10,m); t=blur(T,s*.8)/np.maximum(m,.12); return c*np.maximum(np.minimum(T,3)*.35+t*.75,.35)
def ntab(r): 
    a=r.standard_normal((64,32)).astype(np.float64); return a/2.2
def spatter(r,N,M,ppm,src,dirv,spread,n,vmin,vmax,dmed,dsig,wallz=0.,grav=9.81,thick=1.,tailk=1.):
    """src (x,y,z m; y down), droplets fly with velocity cone and hit plane z=0. returns drop table"""
    d=np.exp(r.normal(np.log(dmed),dsig,n)); v=r.uniform(vmin,vmax,n)*(1+.25*(d<dmed)); dv=np.array(dirv,float); dv/=np.linalg.norm(dv)
    q=r.normal(0,spread,(n,3)); V=(dv+q); V/=np.linalg.norm(V,axis=1,keepdims=True); V*=v[:,None]; V=V[V[:,2]<-.02]; d=d[:len(V)]; n=len(V)
    drag=np.clip(.0011/d,0,1.2); t=src[2]/-V[:,2]; t=t*(1+drag*.25); px=src[0]+V[:,0]*t*(1-drag*.12); py=src[1]+V[:,1]*t*(1-drag*.12)+.5*grav*t*t; vy=V[:,1]+grav*t
    vv=np.sqrt(V[:,0]**2+vy**2+V[:,2]**2); sinA=np.clip(-V[:,2]/vv,.13,1); el=1/sinA; ang=np.arctan2(vy,V[:,0]); We=1060*vv**2*d/.056; sp=1+.42*np.clip(We/400,0,3.0)**.3; b=d*sp*ppm/2
    tail=np.where(el>1.35,np.clip((el-1.2)*1.1*r.uniform(.4,1.5,n),0,5)*tailk,0); 
    D=np.c_[px*ppm+N/2,py*ppm+M/2,b,ang,np.minimum(el,6),thick*np.clip(d*420,.35,2.4)*r.uniform(.8,1.15,n),tail,r.integers(0,64,n)]; k=(D[:,2]>.3)&(D[:,0]>-20)&(D[:,0]<N+20)&(D[:,1]>-20)&(D[:,1]<M+20); return D[k]
def edgefade(s,n=10):
    H,W=s; x=np.minimum(np.arange(W),W-1-np.arange(W)); y=np.minimum(np.arange(H),H-1-np.arange(H)); return (np.clip(x/n,0,1)[None]*np.clip(y/n,0,1)[:,None]).astype(f32)
def fin(name,size,T,ppm,r,dry=0.,ss=2,pool=False,tex_=None,rough=None,extra_a=None,hk=1.,bg=.30,crop=None,px=None):
    T=np.asarray(T,f32)
    if crop: size,(T,)=crop_sq(size,1-np.exp(-3*T),[T],crop); T=T*edgefade(T.shape)
    if px: k=px*ss/max(T.shape); T=cv2.resize(T,(int(round(T.shape[1]*k/8))*8,int(round(T.shape[0]*k/8))*8),interpolation=cv2.INTER_AREA if k<1 else cv2.INTER_CUBIC).clip(0); ppm=T.shape[1]/size[0]
    H,W=T.shape; g=fbm(r,H,W,.02*ppm,5,.6); rgb,a=film(T,dry,bg*(1-.45*dry),g=g); hh=np.tanh(T*.7)*.00075*hk*(1-.5*dry); hh=blur(hh,1.0)
    if dry>0: # drying cracks + matte variation
        hh=hh+fbm(r,H,W,.0025*ppm,3)*.00004*dry*sm(.2,1.2,T)
    m=normal_from_h(hh,ppm); ro=mix(.07+.05*np.clip(g,0,2)+.30*np.exp(-T*3.),.70+.08*g,dry) if rough is None else rough
    save(name,size,rgb,a*(1 if extra_a is None else extra_a),n=m,rough=ro,na=np.clip(a*1.05,0,1)*np.clip(T*3,0,1),ss=ss)
def splat(k):
    r=rgen(f'bs{k}'); hero=k<4; S=[1.3,1.1,1.2,1.0,.8,.7,.8,.65,.75,.9,.6,.8][k]; N=(2048 if hero else 1024); ppm=N/S; T=np.zeros((N,N),f32); A=ntab(r)
    P=[ # src, dir, spread, n, v, dmed, dsig
     ((0,-.02,.35),(0,-.05,-1),.36,2600,(3,9),.0011,.75),((-.32,.12,.30),(.75,-.25,-1),.24,2600,(4,12),.0011,.75),((.1,.2,.30),(-.2,-.75,-1),.26,2400,(4,11),.0012,.72),((0,0,.18),(0,0,-1),.55,1800,(2,7),.0013,.8),
     ((0,0,.3),(0,0,-1),.24,1100,(3,9),.0010,.7),((-.22,0,.2),(.9,.05,-1),.2,900,(4,10),.0011,.7),((.2,-.1,.2),(-.8,.4,-1),.22,900,(4,10),.0012,.7),((0,0,.15),(0,0,-1),.5,700,(2,6),.0014,.75),((0,.22,.2),(.05,-1.,-1),.2,900,(4,10),.0011,.7),((0,0,.6),(0,0,-1),.17,5200,(8,20),.0017,.6),((0,0,.1),(.2,0,-1),.6,350,(1,4),.0022,.7),((-.28,-.06,.16),(1.6,.1,-1),.16,1000,(5,14),.0010,.75)][k]
    D=spatter(r,N,N,ppm,P[0],P[1],P[2],P[3],*P[4],P[5],P[6]); drops(T,D,A)
    dn=np.array(P[1],float); cx=P[0][0]+dn[0]*P[0][2]; cy=P[0][1]+dn[1]*P[0][2]
    if k not in(9,): # satellite mid-size drops then coalesced core
        m=[420,340,380,520,160,170,170,260,170,0,150,190][k]; sp0=S*.115; qq=np.c_[r.normal(0,1,m),r.normal(0,1,m)]*np.abs(r.normal(0,1,m))[:,None]*sp0; e0=np.hypot(dn[0],dn[1]); aa=np.arctan2(dn[1],dn[0]); f_=np.abs(qq[:,0])*(1.9 if e0>.4 else 1)+(S*.03 if e0>.4 else 0); qq=qq if e0<.4 else np.c_[f_*np.cos(aa)-qq[:,1]*np.sin(aa),f_*np.sin(aa)+qq[:,1]*np.cos(aa)]; di=np.hypot(qq[:,0],qq[:,1])/sp0
        D2=np.c_[(cx+qq[:,0])*ppm+N/2,(cy+qq[:,1])*ppm+N/2,np.exp(r.normal(np.log(S*.0036),.55,m))*np.clip(1.5-di*.28,.35,1.5)*ppm,np.arctan2(qq[:,1],qq[:,0]),1+np.clip(di*.38,0,2.2)*r.uniform(.6,1.2,m),r.uniform(.5,1.5,m),np.clip(di-.6,0,4)*r.uniform(0,1.6,m),r.integers(0,64,m)]; drops(T,D2,A)
        n=[70,44,50,80,34,26,28,50,28,0,40,18][k]; el=min(3.5,np.hypot(np.hypot(dn[0],dn[1]),1)); an=np.arctan2(dn[1],dn[0]) if np.hypot(dn[0],dn[1])>.1 else 0; sp=S*.055*(1.5 if k==3 else 1)
        q=r.normal(0,sp,(n,2)); q[:,0]*=el**.8; ca,sa=np.cos(an),np.sin(an); q=q@np.array([[ca,sa],[-sa,ca]]); bb=np.minimum(np.exp(r.normal(np.log(S*.0105),.6,n)),S*.021)*ppm; aa=np.where(np.hypot(dn[0],dn[1])>.1,an+r.normal(0,.2,n),np.arctan2(q[:,1],q[:,0]))
        C=np.c_[(cx+q[:,0])*ppm+N/2,(cy+q[:,1])*ppm+N/2,bb,aa,1+(el-1)*r.uniform(.4,1.,n)+.1,r.uniform(.8,2.3,n),r.uniform(0,3.5,n)*(r.random(n)<.7),r.integers(0,64,n)]; Q=np.zeros_like(T); drops(Q,C,A); T=np.maximum(T,coalesce(Q,S*.0016*ppm)); D=np.r_[D,C]
    if k in(0,1,3,7,10): # gravity runs from biggest deposits
        o=np.argsort(-D[:,2]*D[:,5])[:[10,7,0,12,0,0,0,5,0,0,4][k]]
        for q in o: run(T,D[q,0]+r.normal(0,D[q,2]*.4),D[q,1],r.uniform(.0014,.0030)*ppm,r.uniform(.05,.36)*S*ppm*.9,r.uniform(.9,1.7),int(r.integers(1,1e6)),ppm)
    fin('blood_splat'+(f'_{k}' if k else ''),(S,S),T,ppm,r,crop=.985,px=1024 if hero else 512)
def castoff(k):
    r=rgen(f'co{k}'); W,H=2048,1024; S=1.6; ppm=W/S; T=np.zeros((H,W),f32); n=[90,130][k]; t=np.sort(r.random(n)); R_=[1.5,1.1][k]; th=(t-.5)*[1.0,1.35][k]; x=np.sin(th)*R_; y=-np.cos(th)*R_+R_-.12+r.normal(0,.010,n)*(1+2*t)
    d=np.exp(r.normal(np.log(.0058),.5,n)); el=1.1+2.6*np.abs(t-.15)**1.2; D=np.c_[x*ppm+W/2,y*ppm+H/2,d*ppm*.72,th+r.normal(0,.09,n),el,r.uniform(.8,1.7,n),np.where(el>1.5,r.uniform(.3,3.2,n),0),r.integers(0,64,n)]; A=ntab(r); drops(T,D,A)
    m=520; tt=r.random(m); th=(tt-.5)*1.2; D=np.c_[(np.sin(th)*R_+r.normal(0,.03,m))*ppm+W/2,(-np.cos(th)*R_+R_-.12+r.normal(0,.05,m))*ppm+H/2,np.exp(r.normal(np.log(.0015),.45,m))*ppm*.7,th,1.2+tt*2,r.uniform(.4,1,m),tt*2,r.integers(0,64,m)]; drops(T,D,A)
    for q in range(3): j=r.integers(0,n); run(T,x[j]*ppm+W/2,y[j]*ppm+H/2,.0016*ppm,r.uniform(.04,.14)*ppm,1.2,int(r.integers(1,1e6)),ppm)
    fin('blood_castoff'+(f'_{k}' if k else ''),(S,S/2),T,ppm,r)
def drip(k):
    r=rgen(f'dr{k}'); W,H=[(1024,2048),(768,2048),(1024,2048),(512,2048)][k]; Sh=[1.5,1.3,1.8,1.1][k]; ppm=H/Sh; Sw=W/ppm; T=np.zeros((H,W),f32); A=ntab(r); n=[12,6,20,3][k]
    # deposit at the top: heavy soaked band
    m=[150,60,240,26][k]; C=np.c_[r.normal(W/2,W*.15,m),np.abs(r.normal(0,H*.04,m))+H*.045,np.exp(r.normal(np.log(.0085),.65,m))*ppm,r.random(m)*6.28,r.uniform(1,1.6,m),r.uniform(1.,2.2,m),r.uniform(0,2,m),r.integers(0,64,m)]; Q=np.zeros_like(T); drops(Q,C,A); T=np.maximum(T,coalesce(Q,.0022*ppm)); 
    for q in range(n):
        j=r.integers(0,m); w=np.exp(r.normal(np.log(.0032),.35)); L=min(.93,np.exp(r.normal(np.log(.42),.5)))*H; run(T,C[j,0]+r.normal(0,8),C[j,1],w*ppm,L,r.uniform(1.,2.1),int(r.integers(1,1e6)),ppm)
        if r.random()<.35: run(T,C[j,0]+r.normal(0,20),C[j,1],w*ppm*.6,L*r.uniform(.2,.7),1.,int(r.integers(1,1e6)),ppm)
    D=spatter(r,W,H,ppm,(0,-Sh*.42,.2),(0,.1,-1),.45,700,2,7,.0010,.7); drops(T,D,A)
    fin('blood_drip'+(f'_{k}' if k else ''),(Sw,Sh),T,ppm,r)
def pool(k):
    r=rgen(f'po{k}'); N=1536; S=[1.0,1.3,.8,1.1][k]; ppm=N/S; x,y=grid(N,N,1.); X,Y=x/N,y/N; n=[9,13,6,11][k]; f=np.zeros((N,N),f32); el=[1,1.4,1.1,1.8][k]
    for _ in range(n): cx,cy=r.normal(0,.105,2)*(1 if _ else 0); cx*=el**.5; cy/=el**.5; R0=r.uniform(.07,.17); f+=R0**2/((X-cx)**2+(Y-cy)**2+1e-4)
    f=f*(1+.17*fbm(r,N,N,N*.16,4,.5)); lev=np.quantile(f,1-[.30,.36,.24,.3][k]); d=ndi.distance_transform_edt(f>lev).astype(f32)-ndi.distance_transform_edt(f<=lev).astype(f32)
    edge=sm(-1.2,1.2,d+fbm(r,N,N,40,3)*.7); mm=d/ppm; T=edge*(.45+3.0*(1-np.exp(-np.maximum(mm,0)/.011)))
    dr=np.zeros_like(T); D=spatter(r,N,N,ppm,(0,0,.5),(0,0,-1),.5,420,2,5,.0013,.6); D[:,4]=1.; D[:,6]=0; drops(dr,D,ntab(r)); T=np.maximum(T,dr*(1-edge))
    dry=[0,0,0,.95][k]; hh=(1-np.exp(-np.maximum(mm,0)/.0032))*.0016*edge+np.tanh(dr)*.0006*(1-edge); g=fbm(r,N,N,N*.12,5,.55)
    if dry: # dried crackle + serum edge
        pts=r.random((420,2))*N; i,d1,d2=voronoi(r,N,N,pts); w=fbm(r,N,N,30,3)*2; c=sm(5.,1.5,d2-d1+w)*sm(.006,.02,mm); hh=hh*.35-c*.0007+fbm(r,N,N,60,4)*.00012; T=T*(1-.6*c)
    rgb,a=film(T,dry,.2,g=g*.7); ser=sm(-9,0,d)*(1-edge)*.22; a=np.maximum(a,ser*(1 if dry else .5)); rgb=mix(rgb,hexl('7a4a1c'),(ser>0)*(1-np.clip(T*2,0,1))*.8)
    skin=np.clip(.5+.5*fbm(r,N,N,N*.1,4),0,1)*sm(.5,.0,np.maximum(mm,0)/.10); ro=.035+.10*skin if not dry else .48+.12*g
    save('blood_pool'+(f'_{k}' if k else ''),(S,S),rgb,a,h=blur(hh,1.5),rough=ro,na=np.clip(np.maximum(edge,np.tanh(dr*2)),0,1),ss=2)
def bristle(r,L,W,ppm,cell=.004,dens=.55,wear=.4,stick=.05):
    """contact smear field L along x, W along y (px): streaky transfer 0..1"""
    base=fbm(r,W,L,cell*ppm,4,.75,(60,1)); mid=fbm(r,W,L,.035*ppm,4,.6,(14,1)); fine=fbm(r,W,L,.0016*ppm,2,.6,(40,1)); t=base*.55+mid*.9+fine*.3; chat=fbm(r,W,L,stick*ppm,4,.6,(1,3.5))*.25; return t+chat
def smear(k):
    r=rgen(f'sm{k}'); W,H,Sw=[(2048,768,1.5),(2048,768,1.3),(1536,768,.9),(2048,512,1.1)][k]; ppm=W/Sw; x,y=grid(H,W,1.); u=(x/W+.5); bow=[.10,-.06,.05,.0][k]; yy=y/H+bow*np.sin(u*3.0); t=bristle(r,W,H,ppm)
    env=sm(.02,.15,u+t*.022)*np.clip(1.25-u*[1.05,.9,1.2,1.0][k],0,1)**.8; wd=.26*(1-.35*u)*[1,1.1,1.15,.9][k]; prof=1-sm(wd*.75,wd*1.15,np.abs(yy)+t*.018); v=sm(.35,1.6,t*.62+env*2.7-.35)*prof*env
    T=v*(.12+1.0*env**2); edge=np.exp(-((np.abs(yy)-wd)/.02)**2)*sm(-.3,.8,t)*env*.8; T=np.maximum(T,edge*.8)
    A=ntab(r); m=26; C=np.c_[W*(.09+np.abs(r.normal(0,.05,m))),H/2+r.normal(0,H*.10,m),np.exp(r.normal(np.log(.010),.5,m))*ppm,r.normal(0,.5,m),r.uniform(1,2,m),r.uniform(.8,1.8,m),r.uniform(0,3,m),r.integers(0,64,m)]; Q=np.zeros_like(T); drops(Q,C,A); T=np.maximum(T,Q*(.55+.45*np.clip(t*.5+.6,0,1)))
    if k in(0,2):
        for _ in range(7): q=r.integers(0,W*.5); run(T,q+W*.05,H*.5+r.uniform(0,.2)*H,.0017*ppm,r.uniform(.04,.2)*ppm,1.1,int(r.integers(1,1e6)),ppm)
    fin('blood_smear'+(f'_{k}' if k else ''),(Sw,Sw*H/W),T,ppm,r,bg=.22)
def drag(k):
    """long body-drag trails; travel along +x(u). start/mid tile end-to-end, end fades"""
    r=rgen(f'dg{k}'); nm=['blood_drag_start','blood_drag_mid','blood_drag_mid_1','blood_drag_end','blood_drag_dry'][k]; W,H=2048,640; Sw=2.4; ppm=W/Sw; x,y=grid(H,W,1.); u=x/W+.5; yy=y/H; t=bristle(r,W,H,ppm,.006,stick=.07)
    env={0:1.15*sm(.0,.12,u),1:.95+0*u,2:.8+0*u,3:np.clip(1.0-u*1.08,0,1)**.7*.9,4:.8*np.clip(1.05-u,0,1)**.5}[k]
    wv=.03*np.sin(u*6.283*(1 if k in(1,2) else 1.3)+k); T=np.zeros((H,W),f32)
    for c,w,g in((-.13,.115,1.),(.12,.10,.9),(.0,.23,.55)): # two heel/hip tracks inside a wide faint wipe
        q=np.abs(yy+wv-c); p=1-sm(w*.6,w*1.1,q+t*.016); v=sm(.2,1.7,t*.75+env*1.7*g-.35)*p*env; T=np.maximum(T,v*(.10+.95*g*env*np.clip(.6+.4*t,0,1.3)))
    uf=u+t*.03; fade=np.minimum(sm(.01,.16,uf),sm(.99,.84,uf)) if k in(1,2) else (sm(.99,.84,uf) if k==0 else sm(.01,.16,uf)); T*=.0+fade
    D=np.c_[r.random(160)*W,H/2+r.normal(0,H*.17,160),np.exp(r.normal(np.log(.0022),.6,160))*ppm,r.normal(0,.5,160),r.uniform(1,1.8,160),r.uniform(.5,1.4,160),r.uniform(0,2,160),r.integers(0,64,160)]; D=D[r.random(160)<np.interp(D[:,0]/W,np.linspace(0,1,50),np.broadcast_to(env,(H,W))[H//2,::W//50][:50])]; drops(T,D,ntab(r))
    if k==0: 
        m=60; C=np.c_[W*.15+r.normal(0,W*.045,m),H/2+r.normal(0,H*.12,m),np.exp(r.normal(np.log(.022),.5,m))*ppm,r.normal(0,1,m),r.uniform(1,1.6,m),r.uniform(1.4,2.6,m),0*r.random(m),r.integers(0,64,m)]; Q=np.zeros_like(T); drops(Q,C,ntab(r)); T=np.maximum(T,blur(Q,3)*np.clip(.75+.2*t,.35,1))
    fin(nm,(Sw,Sw*H/W),T,ppm,r,dry=.6 if k==4 else 0.,bg=.17)
def capsule(X,Y,a,b,ra,rb):
    a,b=np.array(a),np.array(b); d=b-a; t=np.clip(((X-a[0])*d[0]+(Y-a[1])*d[1])/(d@d),0,1); return np.hypot(X-a[0]-t*d[0],Y-a[1]-t*d[1])-(ra+(rb-ra)*t)
def hand(k):
    r=rgen(f'ha{k}'); drag_=[0,0,.42,.25,0,.55][k]; W=768; Sw=.26; ppm=W/Sw; H=int(W*(1.15+drag_/Sw*.8)//4*4); Sh=H/ppm; x,y=grid(H,W,ppm); y=y+Sh/2-.155; mir=1 if k%2 else -1; x=x*mir; rot=r.normal(0,.12); X=x*np.cos(rot)-y*np.sin(rot); Y=x*np.sin(rot)+y*np.cos(rot); nz=fbm(r,H,W,.012*ppm,5,.6); X=X+nz*.0006;Y=Y+fbm(r,H,W,.02*ppm,4)*.0006
    fs=[] # finger pads per phalanx (contact areas), metres
    F=[((-.030,-.036),(-.046,-.103),.0088),((-.009,-.044),(-.013,-.124),.0092),((.013,-.041),(.017,-.117),.0088),((.033,-.030),(.045,-.090),.0076)]
    for a,b,w in F:
        a,b=np.array(a),np.array(b)*(1+r.normal(0,.04)); 
        for s0,s1,g in((.12,.38,.9),(.47,.68,.95),(.79,1.,1.05)): fs.append(capsule(X,Y,a+(b-a)*s0,a+(b-a)*s1,w*g,w*g*.96)+r.uniform(-.0008,.0026))
    fs.append(capsule(X,Y,(-.047,.012),(-.066,-.012),.0125,.011)); fs.append(capsule(X,Y,(-.074,-.024),(-.083,-.043),.0108,.0098)); 
    palm=np.minimum(np.minimum(capsule(X,Y,(-.030,-.018),(.031,-.013),.0135,.0125),capsule(X,Y,(-.030,.012),(-.018,.047),.022,.019)),capsule(X,Y,(.027,.004),(.021,.048),.0165,.0165)); hollow=capsule(X,Y,(.003,.010),(.005,.030),.007,.004); palm=np.maximum(palm,-hollow+.001+nz*.002); fs.append(palm)
    d=np.minimum.reduce(fs); c=sm(.0009,-.0008,d+nz*.0007); press=np.clip(-d/.010,0,1); ridge=np.sin((Y*1.0+X*.35+blur(nz,4)*.0018)*2*np.pi/.0011)*.5+.5
    T=c*(.20+.42*np.exp(-press*3.0)+.30*np.clip(nz,-1,1.5)*.6+.22*(1-press))*(.72+.28*ridge); holes=sm(.55,1.1,fbm(r,H,W,.006*ppm,4,.7)); T*=1-.75*holes
    if drag_: # fingers slide downwards: directional smear of the contact mask
        n=int(drag_*ppm); src=(c*(1-.55*holes)).copy(); acc=src.copy(); st=fbm(r,H,W,.0022*ppm,3,.7,(1,90))
        k_=np.exp(-3.2/n)
        for i in range(1,H): acc[i]=np.maximum(src[i],acc[i-1]*k_)
        T=np.maximum(T,acc*sm(-.5,1.5,st+acc*1.7-.3)*.42*np.clip(acc*1.4,0,1))
    T=np.maximum(T,0); A=ntab(r)
    if k in(1,3,4):
        for _ in range(4): q=np.argwhere(c>.8); q=q[r.integers(0,len(q))]; run(T,float(q[1]),float(q[0]),.0014*ppm,min(r.uniform(.02,.10)*ppm,H-q[0]-6),1.,int(r.integers(1,1e6)),ppm)
    D=np.c_[r.random(14)*W,r.random(14)*H*.7,np.exp(r.normal(np.log(.0009),.5,14))*ppm,r.random(14)*6,r.uniform(1,1.5,14),r.uniform(.5,1.2,14),0*r.random(14),r.integers(0,64,14)]; drops(T,D,A)
    fin('blood_hand'+(f'_{k}' if k else ''),(Sw,Sh),T,ppm,r,ss=2,dry=.8 if k==4 else 0)
def foot(k):
    r=rgen(f'fo{k}'); W,H=512,1152; Sw=.15; ppm=W/Sw; Sh=H/ppm; x,y=grid(H,W,ppm); L=1 if k%2 else -1; x=x*L; nz=fbm(r,H,W,.02*ppm,5,.6); X=x+nz*.0005
    if k<3: # shoe sole
        ax=.006*np.sin((y+.05)*14); fore=((X-ax-.002)/.047)**2+((y+.062)/.082)**2; heel=((X-ax+.004)/.034)**2+((y-.098)/.043)**2; body=np.minimum(fore,heel)-1; waist=np.maximum(np.abs(X-ax+.012)-.017,np.abs(y-.03)-.05)/.03
        o=np.minimum(body,waist+.0) if k==1 else body
        if k==0: tr=np.sin((y+np.abs(X)*.75)*2*np.pi/.0105)>-.12
        elif k==1: tr=((np.floor(X/.011)+np.floor(y/.011))%2>0)|(np.abs(np.hypot(X,y+.06)-.026)<.0035)
        else: tr=np.sin(y*2*np.pi/.0062)>-.35
        c=sm(.04,-.04,o+nz*.03)*blur(tr.astype(f32),1.2); c=np.where((o>-.13)&(o<0)&(k!=1),np.maximum(c,sm(.04,-.04,o+nz*.03)),c)
    else: # bare foot
        P=[capsule(X,y,(.004,-.062),(-.014,-.055),.030,.024),capsule(X,y,(.020,-.03),(.014,.06),.018,.017),capsule(X,y,(.004,.088),(.003,.098),.025,.024)]+[capsule(X,y,p,(p[0],p[1]-.004),q,q) for p,q in(((-.029,-.110),.0125),((-.007,-.119),.0085),((.009,-.115),.0078),((.022,-.107),.0072),((.033,-.096),.0066))]; d=np.minimum.reduce(P); c=sm(.001,-.001,d+nz*.001)
    fade=np.clip(.75+.5*fbm(r,H,W,.06*ppm,3),.1,1.1); T=c*(.18+.35*np.clip(nz+.3,0,1.5))*fade; e=c-blur(c,.0012*ppm); T=T+np.clip(e,0,1)*.45*fade
    fin('blood_foot'+(f'_{k}' if k else ''),(Sw,Sh),T,ppm,r,dry=.55 if k==2 else .15)
def drysplat(k):
    r=rgen(f'ds{k}'); N=1536; S=[1.2,1.0][k]; ppm=N/S; T=np.zeros((N,N),f32); A=ntab(r); D=spatter(r,N,N,ppm,(0,.05,.3),((.1,-.2,-1),(-.6,-.1,-1))[k],.32,2200,3,9,.0012,.75); drops(T,D,A)
    n=60; C=np.c_[N/2+r.normal(0,N*.07,n),N/2+r.normal(0,N*.06,n),np.exp(r.normal(np.log(S*.012),.6,n))*ppm,r.random(n)*6.28,r.uniform(1,1.8,n),r.uniform(.8,2,n),r.uniform(0,3,n),r.integers(0,64,n)]; Q=np.zeros_like(T); drops(Q,C,A); T=np.maximum(T,coalesce(Q,S*.0016*ppm)); m=300; q_=r.normal(0,N*.12,(m,2)); C2=np.c_[N/2+q_[:,0],N/2+q_[:,1],np.exp(r.normal(np.log(S*.0032),.6,m))*ppm,np.arctan2(q_[:,1],q_[:,0]),r.uniform(1,2,m),r.uniform(.5,1.4,m),r.uniform(0,2,m),r.integers(0,64,m)]; drops(T,C2,A)
    for q in range(9): run(T,C[q,0],C[q,1],r.uniform(.0016,.003)*ppm,r.uniform(.06,.4)*N*.9,1.4,int(r.integers(1,1e6)),ppm)
    fin('blood_dry'+(f'_{k}' if k else ''),(S,S),T*np.clip(.9+.25*fbm(r,N,N,60,4),.2,1.3),ppm,r,dry=.95,crop=.985,px=768)
for f,n in((splat,12),(castoff,2),(drip,4),(pool,4),(smear,4),(drag,5),(hand,6),(foot,4),(drysplat,2)):
    for k in range(n): g=(lambda f,k:lambda:f(k))(f,k); g.__name__=f'{f.__name__}{k}'; globals()[g.__name__]=g; JOBS[g.__name__]=(g,(),())
if __name__=='__main__': main('blood')
